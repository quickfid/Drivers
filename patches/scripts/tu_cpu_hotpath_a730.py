#!/usr/bin/env python3
"""
CPU Encoder Hot-Path Optimization for Adreno 730 / Peanuts Native:
1. tu_push_descriptor_set:
   Bypass vk_common_CmdBindDescriptorSets indirect dispatch table and dynamic
   offset loop on every vkCmdPushDescriptorSet call (~3,500 calls/frame in BotW),
   and skip GPU suballoc + memcpy on empty writes when layout/va are unchanged.
2. tu_CmdBindVertexBuffers2:
   Skip redundant sub_cs draw-state allocation, VFD_VERTEX_BUFFER register
   emission, and TU_CMD_DIRTY_VERTEX_BUFFERS when bound base/size are unchanged
   (~3,650 calls/frame in BotW). Dynamic strides are always updated first.
3. tu_create_cmd_buffer:
   Increase initial draw_cs (4096 -> 8192 dwords = 32 KB) and sub_cs
   (2048 -> 8192 dwords = 32 KB) chunks to eliminate mid-frame BO reallocations
   and suballocator lock contention on 4,000-draw / 3,500-push-descriptor frames.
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

VB_ANCHOR = """VKAPI_ATTR void VKAPI_CALL
tu_CmdBindVertexBuffers2(VkCommandBuffer commandBuffer,
                         uint32_t firstBinding,
                         uint32_t bindingCount,
                         const VkBuffer *pBuffers,
                         const VkDeviceSize *pOffsets,
                         const VkDeviceSize *pSizes,
                         const VkDeviceSize *pStrides)
{
   VK_FROM_HANDLE(tu_cmd_buffer, cmd, commandBuffer);
   struct tu_cs cs;

   cmd->state.max_vbs_bound = MAX2(
      cmd->state.max_vbs_bound, firstBinding + bindingCount);

   if (pStrides) {
      vk_cmd_set_vertex_binding_strides(&cmd->vk, firstBinding, bindingCount,
                                        pStrides);
   }

   cmd->state.vertex_buffers.size = 4 * cmd->state.max_vbs_bound;
   cmd->state.vertex_buffers.iova =
      tu_cs_draw_state(&cmd->sub_cs, &cs, cmd->state.vertex_buffers.size).iova;

   for (uint32_t i = 0; i < bindingCount; i++) {
      if (pBuffers[i] == VK_NULL_HANDLE) {
         cmd->state.vb[firstBinding + i].base = 0;
         cmd->state.vb[firstBinding + i].size = 0;
      } else {
         struct tu_buffer *buf = tu_buffer_from_handle(pBuffers[i]);
         cmd->state.vb[firstBinding + i].base = vk_buffer_address(&buf->vk, pOffsets[i]);
         cmd->state.vb[firstBinding + i].size =
            vk_buffer_range(&buf->vk, pOffsets[i], pSizes ? pSizes[i] : VK_WHOLE_SIZE);
      }
   }

   for (uint32_t i = 0; i < cmd->state.max_vbs_bound; i++) {
      tu_cs_emit_regs(&cs,
                      A6XX_VFD_VERTEX_BUFFER_BASE(i, .qword = cmd->state.vb[i].base),
                      A6XX_VFD_VERTEX_BUFFER_SIZE(i, cmd->state.vb[i].size));
   }

   cmd->state.dirty |= TU_CMD_DIRTY_VERTEX_BUFFERS;
}"""

VB_REPLACE = """VKAPI_ATTR void VKAPI_CALL
tu_CmdBindVertexBuffers2(VkCommandBuffer commandBuffer,
                         uint32_t firstBinding,
                         uint32_t bindingCount,
                         const VkBuffer *pBuffers,
                         const VkDeviceSize *pOffsets,
                         const VkDeviceSize *pSizes,
                         const VkDeviceSize *pStrides)
{
   VK_FROM_HANDLE(tu_cmd_buffer, cmd, commandBuffer);
   struct tu_cs cs;

   if (pStrides) {
      vk_cmd_set_vertex_binding_strides(&cmd->vk, firstBinding, bindingCount,
                                        pStrides);
   }

   const uint32_t new_max = MAX2(cmd->state.max_vbs_bound, firstBinding + bindingCount);
   bool changed = (new_max > cmd->state.max_vbs_bound) ||
                  (cmd->state.vertex_buffers.iova == 0);
   cmd->state.max_vbs_bound = new_max;

   for (uint32_t i = 0; i < bindingCount; i++) {
      uint64_t new_base = 0;
      uint32_t new_size = 0;
      if (pBuffers[i] != VK_NULL_HANDLE) {
         struct tu_buffer *buf = tu_buffer_from_handle(pBuffers[i]);
         new_base = vk_buffer_address(&buf->vk, pOffsets[i]);
         new_size = vk_buffer_range(&buf->vk, pOffsets[i],
                                    pSizes ? pSizes[i] : VK_WHOLE_SIZE);
      }
      if (cmd->state.vb[firstBinding + i].base != new_base ||
          cmd->state.vb[firstBinding + i].size != new_size) {
         cmd->state.vb[firstBinding + i].base = new_base;
         cmd->state.vb[firstBinding + i].size = new_size;
         changed = true;
      }
   }

   if (!changed)
      return;

   cmd->state.vertex_buffers.size = 4 * cmd->state.max_vbs_bound;
   cmd->state.vertex_buffers.iova =
      tu_cs_draw_state(&cmd->sub_cs, &cs, cmd->state.vertex_buffers.size).iova;

   for (uint32_t i = 0; i < cmd->state.max_vbs_bound; i++) {
      tu_cs_emit_regs(&cs,
                      A6XX_VFD_VERTEX_BUFFER_BASE(i, .qword = cmd->state.vb[i].base),
                      A6XX_VFD_VERTEX_BUFFER_SIZE(i, cmd->state.vb[i].size));
   }

   cmd->state.dirty |= TU_CMD_DIRTY_VERTEX_BUFFERS;
}"""

CS_ANCHOR = """   tu_cs_init(&cmd_buffer->draw_cs, device, TU_CS_MODE_GROW, 4096, "draw cs");
   tu_cs_init(&cmd_buffer->tile_store_cs, device, TU_CS_MODE_GROW, 2048, "tile store cs");
   tu_cs_init(&cmd_buffer->draw_epilogue_cs, device, TU_CS_MODE_GROW, 4096, "draw epilogue cs");
   tu_cs_init(&cmd_buffer->sub_cs, device, TU_CS_MODE_SUB_STREAM, 2048, "draw sub cs");"""

CS_REPLACE = """   tu_cs_init(&cmd_buffer->draw_cs, device, TU_CS_MODE_GROW, 8192, "draw cs");
   tu_cs_init(&cmd_buffer->tile_store_cs, device, TU_CS_MODE_GROW, 2048, "tile store cs");
   tu_cs_init(&cmd_buffer->draw_epilogue_cs, device, TU_CS_MODE_GROW, 4096, "draw epilogue cs");
   tu_cs_init(&cmd_buffer->sub_cs, device, TU_CS_MODE_SUB_STREAM, 8192, "draw sub cs");"""


def main() -> None:
    p = Path("src/freedreno/vulkan/tu_cmd_buffer.cc")
    text = p.read_text()
    for old, new, label in [
        (CMD_ANCHOR, CMD_REPLACE, "tu_push_descriptor_set inline fast-path"),
        (VB_ANCHOR, VB_REPLACE, "tu_CmdBindVertexBuffers2 redundant-bind elision"),
        (CS_ANCHOR, CS_REPLACE, "larger initial draw_cs/sub_cs chunks (32 KB)"),
    ]:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {p}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
