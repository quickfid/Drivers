#!/usr/bin/env python3
"""
Universal CPU Encoder Hot-Path Optimization (v2) for Adreno 730:
1. tu_push_descriptor_set:
   Bypass vk_common_CmdBindDescriptorSets indirect dispatch table and dynamic
   offset loop on every vkCmdPushDescriptorSet call, and skip GPU suballoc +
   memcpy on empty writes when layout/va are unchanged.
2. tu_CmdBindVertexBuffers2:
   Skip redundant sub_cs draw-state allocation, VFD_VERTEX_BUFFER register
   emission, and TU_CMD_DIRTY_VERTEX_BUFFERS when bound base/size are unchanged.
   Dynamic strides are always updated first.
3. tu_create_cmd_buffer:
   Increase initial draw_cs (4096 -> 8192 dwords = 32 KB) and sub_cs
   (2048 -> 8192 dwords = 32 KB) chunks to reduce mid-frame BO reallocations
   and suballocator lock contention on high-draw frames.
4. tu_CmdBindPipeline / tu6_draw_common:
   Track active optional shader stages (HS/DS/GS/GS_BINNING) in a 1-byte
   padding slot of tu_cmd_state (emitted_opt_stages, zero struct growth,
   zero old-pointer derefs) and skip emitting 4 redundant empty draw states
   (48 bytes / bind) when neither the previous nor new pipeline uses them.
5. write_buffer_descriptor_addr (tu_descriptor_set.cc):
   Skip redundant 128-byte memset(dst, 0, ...) when buffer_info->address != 0,
   since fdl6_buffer_view_init() already zeroes each descriptor buffer.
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

HDR_ANCHOR = """   bool pipeline_blend_lrz, pipeline_bandwidth, pipeline_disable_fs;
   uint32_t pipeline_draw_states;"""

HDR_REPLACE = """   bool pipeline_blend_lrz, pipeline_bandwidth, pipeline_disable_fs;
   uint8_t emitted_opt_stages;
   uint32_t pipeline_draw_states;"""

BIND_PIPE_ANCHOR = """   if (!(cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
      struct tu_cs *cs = &cmd->draw_cs;

      tu_cs_emit_pkt7(cs, CP_SET_DRAW_STATE, 3 * (10 + util_bitcount(set_state_mask)));
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_PROGRAM_CONFIG, pipeline->program.config_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VS, pipeline->program.vs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VS_BINNING, pipeline->program.vs_binning_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_HS, pipeline->program.hs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DS, pipeline->program.ds_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_GS, pipeline->program.gs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_GS_BINNING, pipeline->program.gs_binning_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_FS, pipeline->program.fs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VPC, pipeline->program.vpc_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_PRIM_MODE_GMEM, pipeline->prim_order.state_gmem);

      u_foreach_bit(i, set_state_mask)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DYNAMIC + i, pipeline->dynamic_state[i]);
   }"""

BIND_PIPE_REPLACE = """   if (!(cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
      struct tu_cs *cs = &cmd->draw_cs;

      const uint8_t new_opt_stages =
         (pipeline->program.hs_state.size ? 1u : 0u) |
         (pipeline->program.ds_state.size ? 2u : 0u) |
         (pipeline->program.gs_state.size ? 4u : 0u) |
         (pipeline->program.gs_binning_state.size ? 8u : 0u);
      const uint8_t emit_opt = cmd->state.emitted_opt_stages | new_opt_stages;
      cmd->state.emitted_opt_stages = new_opt_stages;

      tu_cs_emit_pkt7(cs, CP_SET_DRAW_STATE,
                      3 * (6 + util_bitcount(emit_opt) + util_bitcount(set_state_mask)));
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_PROGRAM_CONFIG, pipeline->program.config_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VS, pipeline->program.vs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VS_BINNING, pipeline->program.vs_binning_state);
      if (emit_opt & 1u)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_HS, pipeline->program.hs_state);
      if (emit_opt & 2u)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DS, pipeline->program.ds_state);
      if (emit_opt & 4u)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_GS, pipeline->program.gs_state);
      if (emit_opt & 8u)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_GS_BINNING, pipeline->program.gs_binning_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_FS, pipeline->program.fs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VPC, pipeline->program.vpc_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_PRIM_MODE_GMEM, pipeline->prim_order.state_gmem);

      u_foreach_bit(i, set_state_mask)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DYNAMIC + i, pipeline->dynamic_state[i]);
   }"""

DRAW_COMMON_ANCHOR = """      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_HS, program->hs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DS, program->ds_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_GS, program->gs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_GS_BINNING, program->gs_binning_state);"""

DRAW_COMMON_REPLACE = """      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_HS, program->hs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DS, program->ds_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_GS, program->gs_state);
      tu_cs_emit_draw_state(cs, TU_DRAW_STATE_GS_BINNING, program->gs_binning_state);
      cmd->state.emitted_opt_stages =
         (program->hs_state.size ? 1u : 0u) |
         (program->ds_state.size ? 2u : 0u) |
         (program->gs_state.size ? 4u : 0u) |
         (program->gs_binning_state.size ? 8u : 0u);"""

DESC_ANCHOR = """   unsigned num_descriptors = 1 +
      COND(info->props.storage_16bit && !info->props.has_isam_v, 1) +
      COND(info->props.storage_8bit, 1);
   memset(dst, 0, num_descriptors * FDL6_TEX_CONST_DWORDS * sizeof(uint32_t));

   if (!buffer_info || buffer_info->address == 0)
      return;"""

DESC_REPLACE = """   if (!buffer_info || buffer_info->address == 0) {
      unsigned num_descriptors = 1 +
         COND(info->props.storage_16bit && !info->props.has_isam_v, 1) +
         COND(info->props.storage_8bit, 1);
      memset(dst, 0, num_descriptors * FDL6_TEX_CONST_DWORDS * sizeof(uint32_t));
      return;
   }"""


def patch_file(path: Path, replacements: list[tuple[str, str, str]]) -> None:
    text = path.read_text()
    for old, new, label in replacements:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {path}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {path}")
    path.write_text(text)


def main() -> None:
    patch_file(Path("src/freedreno/vulkan/tu_cmd_buffer.h"), [
        (HDR_ANCHOR, HDR_REPLACE, "emitted_opt_stages tracking field in tu_cmd_state"),
    ])
    patch_file(Path("src/freedreno/vulkan/tu_cmd_buffer.cc"), [
        (CMD_ANCHOR, CMD_REPLACE, "tu_push_descriptor_set inline fast-path"),
        (VB_ANCHOR, VB_REPLACE, "tu_CmdBindVertexBuffers2 redundant-bind elision"),
        (CS_ANCHOR, CS_REPLACE, "larger initial draw_cs/sub_cs chunks (32 KB)"),
        (BIND_PIPE_ANCHOR, BIND_PIPE_REPLACE, "skip redundant disabled HS/DS/GS draw states in tu_CmdBindPipeline"),
        (DRAW_COMMON_ANCHOR, DRAW_COMMON_REPLACE, "sync emitted_opt_stages in tu6_draw_common"),
    ])
    patch_file(Path("src/freedreno/vulkan/tu_descriptor_set.cc"), [
        (DESC_ANCHOR, DESC_REPLACE, "skip redundant memset before fdl6_buffer_view_init"),
    ])


if __name__ == "__main__":
    main()
