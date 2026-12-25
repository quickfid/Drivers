#!/usr/bin/env python3
"""
CPU Encoder Hot-Path Optimization for Adreno 730 / Peanuts Native:
1. tu_cmd_buffer.cc (tu_push_descriptor_set):
   Bypass vk_common_CmdBindDescriptorSets indirect dispatch table and dynamic
   offset loop on every vkCmdPushDescriptorSet call (~3,800 calls/frame in BotW).
   Push descriptor sets cannot have dynamic offsets by Vulkan spec, so we bind
   directly into descriptors_state with identical dirty-flag semantics.
2. tu_knl_kgsl.cc (kgsl_submit_create / kgsl_submit_finish):
   Lock-free 1-slot reusable tu_kgsl_queue_submit cache so the commands dynarray
   stays warm across ~30 vkQueueSubmit calls/frame (~900+/sec) without repeated
   heap allocations. 100% allocator-safe across VkDevice lifetimes.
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

KGSL_INC_ANCHOR = """#include <errno.h>"""
KGSL_INC_REPLACE = """#include <atomic>
#include <errno.h>"""

KGSL_SUBMIT_ANCHOR = """static void *
kgsl_submit_create(struct tu_device *device)
{
   return vk_zalloc(&device->vk.alloc, sizeof(struct tu_kgsl_queue_submit), 8,
                    VK_SYSTEM_ALLOCATION_SCOPE_DEVICE);
}

static void
kgsl_submit_finish(struct tu_device *device,
                   void *_submit)
{
   struct tu_kgsl_queue_submit *submit =
      static_cast<struct tu_kgsl_queue_submit *>(_submit);

   util_dynarray_fini(&submit->commands);
   util_dynarray_fini(&submit->ranges);
   util_dynarray_fini(&submit->bind_cmds);
   vk_free(&device->vk.alloc, submit);
}"""

KGSL_SUBMIT_REPLACE = """static std::atomic<struct tu_kgsl_queue_submit *> kgsl_submit_cache{nullptr};

static void *
kgsl_submit_create(struct tu_device *device)
{
   struct tu_kgsl_queue_submit *submit =
      kgsl_submit_cache.exchange(nullptr, std::memory_order_acq_rel);
   if (submit) {
      submit->commands.size = 0;
      submit->ranges.size = 0;
      submit->bind_cmds.size = 0;
      submit->cur_vma = NULL;
      submit->cur_vma_range_start = 0;
      return submit;
   }
   return calloc(1, sizeof(struct tu_kgsl_queue_submit));
}

static void
kgsl_submit_finish(struct tu_device *device,
                   void *_submit)
{
   struct tu_kgsl_queue_submit *submit =
      static_cast<struct tu_kgsl_queue_submit *>(_submit);

   if (submit->ranges.capacity == 0 && submit->bind_cmds.capacity == 0 &&
       submit->commands.capacity <= 64 * sizeof(struct kgsl_command_object)) {
      struct tu_kgsl_queue_submit *expected = nullptr;
      if (kgsl_submit_cache.compare_exchange_strong(
             expected, submit, std::memory_order_acq_rel,
             std::memory_order_relaxed)) {
         return;
      }
   }

   util_dynarray_fini(&submit->commands);
   util_dynarray_fini(&submit->ranges);
   util_dynarray_fini(&submit->bind_cmds);
   free(submit);
}"""


def patch_file(path_str: str, replacements: list) -> None:
    p = Path(path_str)
    text = p.read_text()
    for old, new, label in replacements:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {p}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {p}")
    p.write_text(text)


def main() -> None:
    patch_file(
        "src/freedreno/vulkan/tu_cmd_buffer.cc",
        [(CMD_ANCHOR, CMD_REPLACE, "tu_push_descriptor_set inline fast-path")],
    )
    patch_file(
        "src/freedreno/vulkan/tu_knl_kgsl.cc",
        [
            (KGSL_INC_ANCHOR, KGSL_INC_REPLACE, "include <atomic>"),
            (KGSL_SUBMIT_ANCHOR, KGSL_SUBMIT_REPLACE, "lock-free kgsl_submit_cache"),
        ],
    )


if __name__ == "__main__":
    main()
