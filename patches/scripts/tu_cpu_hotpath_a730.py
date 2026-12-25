#!/usr/bin/env python3
"""
CPU Encoder Hot-Path Optimization for Adreno 730 / Peanuts Native:
tu_cmd_buffer.cc (tu_push_descriptor_set):
Bypass vk_common_CmdBindDescriptorSets indirect dispatch table and dynamic
offset loop on every vkCmdPushDescriptorSet call (~3,800 calls/frame in BotW),
and skip GPU suballoc + memcpy on empty writes when layout/va are unchanged.
(KGSL submit zero-alloc TLS reuse is already provided by kgsl_a730_tuning.py.)
"""
from pathlib import Path

CMD_ANCHOR = """template <chip CHIP>
static void
tu_push_descriptor_set(struct tu_cmd_buffer *cmd,
                       const VkPushDescriptorSetInfoKHR *info,
                       VkPipelineBindPoint bind_point)
{
   VK_FROM_HANDLE(tu_pipeline_layout, pipe_layout, info->layout);
   struct tu_descriptor_set_layout *layout =
      pipe_layout->set[info->set].layout;
   struct tu_descriptor_set *set =
      &tu_get_descriptors_state(cmd, bind_point)->push_set;

   struct tu_cs_memory set_mem;
   VkResult result = tu_cs_alloc(&cmd->sub_cs,
                                 DIV_ROUND_UP(layout->size, FDL6_TEX_CONST_DWORDS * 4),
                                 FDL6_TEX_CONST_DWORDS, &set_mem);
   if (result != VK_SUCCESS) {
      vk_command_buffer_set_error(&cmd->vk, result);
      return;
   }

   result = tu_push_descriptor_set_update_layout(cmd->device, set, layout);
   if (result != VK_SUCCESS) {
      vk_command_buffer_set_error(&cmd->vk, result);
      return;
   }

   tu_update_descriptor_sets<CHIP>(cmd->device, tu_descriptor_set_to_handle(set),
                                   info->descriptorWriteCount,
                                   info->pDescriptorWrites, 0, NULL);

   memcpy(set_mem.map, set->mapped_ptr, layout->size);
   set->va = set_mem.iova;

   const VkDescriptorSet desc_set[] = { tu_descriptor_set_to_handle(set) };
   vk_common_CmdBindDescriptorSets(tu_cmd_buffer_to_handle(cmd), bind_point,
                                   info->layout, info->set, 1, desc_set, 0,
                                   NULL);
}"""

CMD_REPLACE = """template <chip CHIP>
static void
tu_push_descriptor_set(struct tu_cmd_buffer *cmd,
                       const VkPushDescriptorSetInfoKHR *info,
                       VkPipelineBindPoint bind_point)
{
   VK_FROM_HANDLE(tu_pipeline_layout, pipe_layout, info->layout);
   struct tu_descriptor_set_layout *layout =
      pipe_layout->set[info->set].layout;
   struct tu_descriptor_state *descriptors_state =
      tu_get_descriptors_state(cmd, bind_point);
   struct tu_descriptor_set *set = &descriptors_state->push_set;

   const bool same_layout = (set->layout == layout);
   if (!same_layout) {
      VkResult result =
         tu_push_descriptor_set_update_layout(cmd->device, set, layout);
      if (result != VK_SUCCESS) {
         vk_command_buffer_set_error(&cmd->vk, result);
         return;
      }
   }

   if (info->descriptorWriteCount > 0 || !same_layout || set->va == 0) {
      struct tu_cs_memory set_mem;
      VkResult result = tu_cs_alloc(&cmd->sub_cs,
                                    DIV_ROUND_UP(layout->size, FDL6_TEX_CONST_DWORDS * 4),
                                    FDL6_TEX_CONST_DWORDS, &set_mem);
      if (result != VK_SUCCESS) {
         vk_command_buffer_set_error(&cmd->vk, result);
         return;
      }

      if (info->descriptorWriteCount > 0) {
         tu_update_descriptor_sets<CHIP>(cmd->device, tu_descriptor_set_to_handle(set),
                                         info->descriptorWriteCount,
                                         info->pDescriptorWrites, 0, NULL);
      }

      memcpy(set_mem.map, set->mapped_ptr, layout->size);
      set->va = set_mem.iova;
   }

   /* Fast-path inline bind: push descriptor sets cannot have dynamic offsets,
    * so avoid vk_common_CmdBindDescriptorSets dispatch & dynamic offset loops.
    */
   const unsigned idx = info->set;
   descriptors_state->max_sets_bound =
      MAX2(descriptors_state->max_sets_bound, idx + 1);
   descriptors_state->sets[idx] = set;
   descriptors_state->set_iova[idx] = set->va | BINDLESS_DESCRIPTOR_64B;

   if (bind_point == VK_PIPELINE_BIND_POINT_GRAPHICS && cmd->state.program &&
       cmd->state.program->uses_bindless_base_addrs)
      cmd->state.dirty |= TU_CMD_DIRTY_SHADER_CONSTS;

   if (layout->has_inline_uniforms)
      cmd->state.dirty |= TU_CMD_DIRTY_SHADER_CONSTS;

   tu_dirty_desc_sets(cmd, bind_point);
}"""


def main() -> None:
    p = Path("src/freedreno/vulkan/tu_cmd_buffer.cc")
    text = p.read_text()
    c = text.count(CMD_ANCHOR)
    if c != 1:
        raise SystemExit(f"ERROR: tu_push_descriptor_set in {p}: expected 1 match, found {c}")
    text = text.replace(CMD_ANCHOR, CMD_REPLACE, 1)
    print(f"Patched tu_push_descriptor_set inline fast-path in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
