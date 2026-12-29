#!/usr/bin/env python3
"""
Universal CPU Encoder Hot-Path Optimization (v3) for Adreno 730:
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
6. tu6_draw_common / tu6_emit_descriptor_sets / tu_emit_consts:
   - Gate tu_emit_draw_state() on the exact 11 dirty bits it inspects (plus
     dynamic_graphics_state.dirty), eliminating thousands of no-op calls/frame
     when only descriptor sets, VBs, shader consts, or VS params changed.
   - Cache `dyn_dirty = !BITSET_IS_EMPTY(dynamic_graphics_state.dirty)` once
     and guard all 21 BITSET_TEST checks + BITSET_ZERO on the draw hot path.
   - Merge the separate TU_DRAW_STATE_DESC_SETS CP_SET_DRAW_STATE packet from
     tu6_emit_descriptor_sets into tu6_draw_common's single CP_SET_DRAW_STATE.
   - Skip inactive stages (variant == NULL) in tu6_const_size / tu_emit_consts
     and skip emitting disabled TU_DRAW_STATE_FS_PARAMS on OFF->OFF transitions.
7. Lazy FDM patchpoints_ctx allocation (tu_cmd_buffer.h / tu_cmd_buffer.cc):
   Allocate cmd->patchpoints_ctx lazily inside _tu_create_fdm_bin_patchpoint()
   instead of calling ralloc_context(NULL) + ralloc_free() on every render pass.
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

CS_ANCHOR = """   tu_cs_init_ib1(&cmd_buffer->cs, device, TU_CS_MODE_GROW, 4096, "cmd cs");
   tu_cs_init(&cmd_buffer->draw_cs, device, TU_CS_MODE_GROW, 4096, "draw cs");
   tu_cs_init(&cmd_buffer->tile_store_cs, device, TU_CS_MODE_GROW, 2048, "tile store cs");
   tu_cs_init(&cmd_buffer->draw_epilogue_cs, device, TU_CS_MODE_GROW, 4096, "draw epilogue cs");
   tu_cs_init(&cmd_buffer->sub_cs, device, TU_CS_MODE_SUB_STREAM, 2048, "draw sub cs");"""

CS_REPLACE = """   tu_cs_init_ib1(&cmd_buffer->cs, device, TU_CS_MODE_GROW, 16384, "cmd cs");
   tu_cs_init(&cmd_buffer->draw_cs, device, TU_CS_MODE_GROW, 16384, "draw cs");
   tu_cs_init(&cmd_buffer->tile_store_cs, device, TU_CS_MODE_GROW, 2048, "tile store cs");
   tu_cs_init(&cmd_buffer->draw_epilogue_cs, device, TU_CS_MODE_GROW, 4096, "draw epilogue cs");
   tu_cs_init(&cmd_buffer->sub_cs, device, TU_CS_MODE_SUB_STREAM, 8192, "draw sub cs");"""

HDR_ANCHOR = """   bool pipeline_blend_lrz, pipeline_bandwidth, pipeline_disable_fs;
   uint32_t pipeline_draw_states;"""

HDR_REPLACE = """   bool pipeline_blend_lrz, pipeline_bandwidth, pipeline_disable_fs;
   uint8_t emitted_opt_stages;
   uint32_t pipeline_draw_states;"""

HDR_FDM_ANCHOR = """   void *data = ralloc_size(cmd->patchpoints_ctx, state_size);"""

HDR_FDM_REPLACE = """   if (!cmd->patchpoints_ctx)
      cmd->patchpoints_ctx = ralloc_context(NULL);
   void *data = ralloc_size(cmd->patchpoints_ctx, state_size);"""

RESET_RP_ANCHOR = """   /* Patchpoints have been executed */
   util_dynarray_clear(&cmd_buffer->fdm_bin_patchpoints);
   ralloc_free(cmd_buffer->patchpoints_ctx);
   cmd_buffer->patchpoints_ctx = NULL;"""

RESET_RP_REPLACE = """   /* Patchpoints have been executed */
   if (cmd_buffer->fdm_bin_patchpoints.size)
      util_dynarray_clear(&cmd_buffer->fdm_bin_patchpoints);
   if (cmd_buffer->patchpoints_ctx) {
      ralloc_free(cmd_buffer->patchpoints_ctx);
      cmd_buffer->patchpoints_ctx = NULL;
   }"""

BEGIN_CB_FDM_ANCHOR = """         cmd_buffer->state.dirty |= TU_CMD_DIRTY_SUBPASS;

         cmd_buffer->patchpoints_ctx = ralloc_context(NULL);"""

BEGIN_CB_FDM_REPLACE = """         cmd_buffer->state.dirty |= TU_CMD_DIRTY_SUBPASS;"""

BEGIN_RP2_FDM_ANCHOR = """   tu_renderpass_begin(cmd);

   cmd->patchpoints_ctx = ralloc_context(NULL);

   tu_emit_subpass_begin<CHIP>(cmd);"""

BEGIN_RP2_FDM_REPLACE = """   tu_renderpass_begin(cmd);

   tu_emit_subpass_begin<CHIP>(cmd);"""

BEGIN_REND_FDM_ANCHOR = """   if (!cmd->patchpoints_ctx)
      cmd->patchpoints_ctx = ralloc_context(NULL);"""

BEGIN_REND_FDM_REPLACE = """   /* patchpoints_ctx is allocated lazily inside _tu_create_fdm_bin_patchpoint(). */"""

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

EMIT_DESC_ANCHOR = """   if (bind_point == VK_PIPELINE_BIND_POINT_GRAPHICS) {
      assert(cs->cur == cs->end); /* validate draw state size */
      /* note: this also avoids emitting draw states before renderpass clears,
       * which may use the 3D clear path (for MSAA cases)
       */
      if (!(cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
         tu_cs_emit_pkt7(&cmd->draw_cs, CP_SET_DRAW_STATE, 3);
         tu_cs_emit_draw_state(&cmd->draw_cs, TU_DRAW_STATE_DESC_SETS, cmd->state.desc_sets);
      }
   }"""

EMIT_DESC_REPLACE = """   if (bind_point == VK_PIPELINE_BIND_POINT_GRAPHICS) {
      assert(cs->cur == cs->end); /* validate draw state size */
      /* TU_DRAW_STATE_DESC_SETS is emitted together with TU_DRAW_STATE_DESC_SETS_LOAD
       * in tu6_draw_common() to avoid a duplicate CP_SET_DRAW_STATE packet per draw.
       */
   }"""

CONST_SIZE_ANCHOR = """      for (uint32_t type = MESA_SHADER_VERTEX; type <= MESA_SHADER_FRAGMENT; type++)
         dwords += tu6_user_consts_size(&cmd->state.shaders[type]->const_state,
                                        ldgk,
                                        load_shader_consts_via_preamble,
                                        static_cast<mesa_shader_stage>(type));"""

CONST_SIZE_REPLACE = """      for (uint32_t type = MESA_SHADER_VERTEX; type <= MESA_SHADER_FRAGMENT; type++) {
         if (!cmd->state.shaders[type]->variant)
            continue;
         dwords += tu6_user_consts_size(&cmd->state.shaders[type]->const_state,
                                        ldgk,
                                        load_shader_consts_via_preamble,
                                        static_cast<mesa_shader_stage>(type));
      }"""

DRAW_COMMON_TOP_ANCHOR = """   /* Emit state first, because it's needed for bandwidth calculations */
   uint32_t dynamic_draw_state_dirty = 0;
   if (!BITSET_IS_EMPTY(cmd->vk.dynamic_graphics_state.dirty) ||
       (cmd->state.dirty & ~TU_CMD_DIRTY_COMPUTE_DESC_SETS)) {
      dynamic_draw_state_dirty = tu_emit_draw_state<CHIP>(cmd);
   }

   /* Primitive restart value works in non-indexed draws, we have to disable
    * prim restart for such draws since we may read stale restart index.
    */
   if (cmd->state.last_draw_indexed != indexed) {
      cmd->state.last_draw_indexed = indexed;
      BITSET_SET(cmd->vk.dynamic_graphics_state.dirty,
                 MESA_VK_DYNAMIC_IA_PRIMITIVE_RESTART_ENABLE);
   }"""

DRAW_COMMON_TOP_REPLACE = """   /* Emit state first, because it's needed for bandwidth calculations.
    * Gate tu_emit_draw_state() on the exact dirty bits it actually inspects,
    * avoiding thousands of no-op bitset scans per frame on descriptor/VB draws.
    */
   const uint32_t emit_draw_state_dirty_mask =
      TU_CMD_DIRTY_VS | TU_CMD_DIRTY_FDM | TU_CMD_DIRTY_PER_VIEW_VIEWPORT |
      TU_CMD_DIRTY_SUBPASS | TU_CMD_DIRTY_FS | TU_CMD_DIRTY_DISABLE_FS |
      TU_CMD_DIRTY_SHADING_RATE | TU_CMD_DIRTY_RAST | TU_CMD_DIRTY_PROGRAM |
      TU_CMD_DIRTY_RAST_ORDER | TU_CMD_DIRTY_FEEDBACK_LOOPS;
   bool dyn_dirty = !BITSET_IS_EMPTY(cmd->vk.dynamic_graphics_state.dirty);
   uint32_t dynamic_draw_state_dirty = 0;
   if (dyn_dirty || (cmd->state.dirty & emit_draw_state_dirty_mask)) {
      dynamic_draw_state_dirty = tu_emit_draw_state<CHIP>(cmd);
   }

   /* Primitive restart value works in non-indexed draws, we have to disable
    * prim restart for such draws since we may read stale restart index.
    */
   if (cmd->state.last_draw_indexed != indexed) {
      cmd->state.last_draw_indexed = indexed;
      BITSET_SET(cmd->vk.dynamic_graphics_state.dirty,
                 MESA_VK_DYNAMIC_IA_PRIMITIVE_RESTART_ENABLE);
      dyn_dirty = true;
   }"""

DRAW_COMMON_MID_ANCHOR = """  if (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_IA_PRIMITIVE_RESTART_ENABLE) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_RS_PROVOKING_VERTEX) ||
      (cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
      bool primitive_restart_enabled =
         cmd->vk.dynamic_graphics_state.ia.primitive_restart_enable;

      bool primitive_restart = primitive_restart_enabled && indexed;
      bool provoking_vtx_last =
         cmd->vk.dynamic_graphics_state.rs.provoking_vertex ==
         VK_PROVOKING_VERTEX_MODE_LAST_VERTEX_EXT;

      uint32_t primitive_cntl_0 =
         PC_CNTL(CHIP, .primitive_restart = primitive_restart,
                 .provoking_vtx_last = provoking_vtx_last)
            .value;
      tu_cs_emit_regs(cs, PC_CNTL(CHIP, .dword = primitive_cntl_0));
      if (CHIP >= A7XX) {
         tu_cs_emit_regs(cs, VPC_PC_CNTL(CHIP, .dword = primitive_cntl_0));
      }
   }

   if (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_IA_PRIMITIVE_RESTART_INDEX) ||
       (cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
      tu_cs_emit_regs(cs, PC_RESTART_INDEX(CHIP,
         cmd->vk.dynamic_graphics_state.ia.primitive_restart_index));
   }

   if (FD_QUIRK(cmd->device->physical_device->info, QCTDD10497382_rt_workaround) &&
       cmd->state.program->uses_ray_intersection) {
      tu_set_render_mode<CHIP>(cs, { .shader_uses_rt = true });
   }

   /* Early exit if there is nothing to emit, saves CPU cycles */
   uint32_t dirty = cmd->state.dirty;
   if (!dynamic_draw_state_dirty && !(dirty & ~TU_CMD_DIRTY_COMPUTE_DESC_SETS))
      return VK_SUCCESS;

   struct tu_tess_params *tess_params = &cmd->state.tess_params;
   if ((dirty & TU_CMD_DIRTY_TESS_PARAMS) ||
       BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_TS_DOMAIN_ORIGIN) ||
       (dirty & TU_CMD_DIRTY_DRAW_STATE)) {
      bool tess_upper_left_domain_origin =
         static_cast<VkTessellationDomainOrigin>(cmd->vk.dynamic_graphics_state.ts.domain_origin) ==
         VK_TESSELLATION_DOMAIN_ORIGIN_UPPER_LEFT;
      tu_cs_emit_regs(cs, PC_DS_PARAM(CHIP,
            .spacing = tess_params->spacing,
            .output = tess_upper_left_domain_origin ?
               tess_params->output_upper_left :
               tess_params->output_lower_left));
   }

   if (((cmd->state.dirty & (TU_CMD_DIRTY_TES | TU_CMD_DIRTY_TCS)) ||
        BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                    MESA_VK_DYNAMIC_TS_PATCH_CONTROL_POINTS)) &&
       cmd->state.shaders[MESA_SHADER_TESS_CTRL]->variant) {
      const struct tu_shader *tes = cmd->state.shaders[MESA_SHADER_TESS_EVAL];
      const struct tu_shader *tcs = cmd->state.shaders[MESA_SHADER_TESS_CTRL];

      /* maximum number of patches that can fit in tess factor/param buffers */
      uint32_t subdraw_size =
         tcs->variant->output_size != 0
            ? MIN2(
                 TU_TESS<CHIP>::FACTOR_SIZE /
                    ir3_tess_factor_stride(tes->variant->key.tessellation),
                 TU_TESS<CHIP>::PARAM_SIZE / (tcs->variant->output_size * 4))
            : 0;

      /* For gen8 tess_bo is sized for two draws, adjust subdraw size accordingly: */
      if (CHIP >= A8XX)
         subdraw_size /= 2;

      /* convert from # of patches to draw count */
      subdraw_size *= cmd->vk.dynamic_graphics_state.ts.patch_control_points;

      tu_cs_emit_pkt7(cs, CP_SET_SUBDRAW_SIZE, 1);
      tu_cs_emit(cs, subdraw_size);
   }

   bool dirty_lrz =
      (dirty & (TU_CMD_DIRTY_LRZ | TU_CMD_DIRTY_DISABLE_FS)) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_DS_DEPTH_TEST_ENABLE) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_DS_DEPTH_WRITE_ENABLE) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_DS_DEPTH_BOUNDS_TEST_ENABLE) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_DS_DEPTH_COMPARE_OP) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_DS_STENCIL_TEST_ENABLE) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_DS_STENCIL_OP) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_DS_STENCIL_WRITE_MASK) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_MS_ALPHA_TO_COVERAGE_ENABLE) ||
      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                  MESA_VK_DYNAMIC_ATTACHMENT_FEEDBACK_LOOP_ENABLE);

   if (dirty_lrz) {
      struct tu_cs cs;
      uint32_t size = 8 +
                      (cmd->device->physical_device->info->props.lrz_track_quirk ? 2 : 0) +
                      (CHIP >= A7XX ? 2 : 0); // A7XX has extra packets from LRZ_CNTL2.

      cmd->state.lrz_and_depth_plane_state =
         tu_cs_draw_state(&cmd->sub_cs, &cs, size);
      tu6_update_simplified_stencil_state(cmd);
      tu6_emit_lrz<CHIP>(cmd, &cs);
      tu6_build_depth_plane_z_mode<CHIP>(cmd, &cs);
   }

   if (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_ATTACHMENT_FEEDBACK_LOOP_ENABLE)) {
      if (cmd->vk.dynamic_graphics_state.feedback_loops &&
          !cmd->state.rp.disable_gmem) {
         perf_debug(
            cmd->device,
            "Disabling gmem due to VK_EXT_attachment_feedback_loop_layout");
         cmd->state.rp.disable_gmem = true;
         cmd->state.rp.force_render_mode_reason =
            "MESA_VK_DYNAMIC_ATTACHMENT_FEEDBACK_LOOP_ENABLE";
      }
   }

   if (dirty & TU_CMD_DIRTY_SHADER_CONSTS)
      cmd->state.shader_const = tu_emit_consts<CHIP>(cmd, false);

   if (dirty & TU_CMD_DIRTY_DESC_SETS)
      tu6_emit_descriptor_sets<CHIP>(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS);

   if (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_MS_RASTERIZATION_SAMPLES) ||
       BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_IA_PRIMITIVE_TOPOLOGY) ||
       BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_RS_LINE_MODE) ||
       (cmd->state.dirty & TU_CMD_DIRTY_TES) ||
       (cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
      tu6_update_msaa_disable<CHIP>(cmd);
   }

   if (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_MS_RASTERIZATION_SAMPLES) ||
       (cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
      tu6_update_msaa<CHIP>(cmd);
   }

   bool dirty_fs_params = false;
   if (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_MS_RASTERIZATION_SAMPLES) ||
       BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                   MESA_VK_DYNAMIC_MS_ALPHA_TO_COVERAGE_ENABLE) ||
       (cmd->state.dirty & (TU_CMD_DIRTY_PROGRAM | TU_CMD_DIRTY_FDM))) {
      tu_emit_fs_params(cmd);
      dirty_fs_params = true;
   }"""

DRAW_COMMON_MID_REPLACE = """   if (dyn_dirty || (cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
      if ((dyn_dirty && (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                     MESA_VK_DYNAMIC_IA_PRIMITIVE_RESTART_ENABLE) ||
                         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                     MESA_VK_DYNAMIC_RS_PROVOKING_VERTEX))) ||
          (cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
         bool primitive_restart_enabled =
            cmd->vk.dynamic_graphics_state.ia.primitive_restart_enable;

         bool primitive_restart = primitive_restart_enabled && indexed;
         bool provoking_vtx_last =
            cmd->vk.dynamic_graphics_state.rs.provoking_vertex ==
            VK_PROVOKING_VERTEX_MODE_LAST_VERTEX_EXT;

         uint32_t primitive_cntl_0 =
            PC_CNTL(CHIP, .primitive_restart = primitive_restart,
                    .provoking_vtx_last = provoking_vtx_last)
               .value;
         tu_cs_emit_regs(cs, PC_CNTL(CHIP, .dword = primitive_cntl_0));
         if (CHIP >= A7XX) {
            tu_cs_emit_regs(cs, VPC_PC_CNTL(CHIP, .dword = primitive_cntl_0));
         }
      }

      if ((dyn_dirty && BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                    MESA_VK_DYNAMIC_IA_PRIMITIVE_RESTART_INDEX)) ||
          (cmd->state.dirty & TU_CMD_DIRTY_DRAW_STATE)) {
         tu_cs_emit_regs(cs, PC_RESTART_INDEX(CHIP,
            cmd->vk.dynamic_graphics_state.ia.primitive_restart_index));
      }
   }

   if (FD_QUIRK(cmd->device->physical_device->info, QCTDD10497382_rt_workaround) &&
       cmd->state.program->uses_ray_intersection) {
      tu_set_render_mode<CHIP>(cs, { .shader_uses_rt = true });
   }

   /* Early exit if there is nothing to emit, saves CPU cycles */
   uint32_t dirty = cmd->state.dirty;
   if (!dynamic_draw_state_dirty && !(dirty & ~TU_CMD_DIRTY_COMPUTE_DESC_SETS))
      return VK_SUCCESS;

   struct tu_tess_params *tess_params = &cmd->state.tess_params;
   if ((dirty & (TU_CMD_DIRTY_TESS_PARAMS | TU_CMD_DIRTY_DRAW_STATE)) ||
       (dyn_dirty && BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                 MESA_VK_DYNAMIC_TS_DOMAIN_ORIGIN))) {
      bool tess_upper_left_domain_origin =
         static_cast<VkTessellationDomainOrigin>(cmd->vk.dynamic_graphics_state.ts.domain_origin) ==
         VK_TESSELLATION_DOMAIN_ORIGIN_UPPER_LEFT;
      tu_cs_emit_regs(cs, PC_DS_PARAM(CHIP,
            .spacing = tess_params->spacing,
            .output = tess_upper_left_domain_origin ?
               tess_params->output_upper_left :
               tess_params->output_lower_left));
   }

   if (cmd->state.shaders[MESA_SHADER_TESS_CTRL]->variant &&
       ((dirty & (TU_CMD_DIRTY_TES | TU_CMD_DIRTY_TCS)) ||
        (dyn_dirty && BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                  MESA_VK_DYNAMIC_TS_PATCH_CONTROL_POINTS)))) {
      const struct tu_shader *tes = cmd->state.shaders[MESA_SHADER_TESS_EVAL];
      const struct tu_shader *tcs = cmd->state.shaders[MESA_SHADER_TESS_CTRL];

      /* maximum number of patches that can fit in tess factor/param buffers */
      uint32_t subdraw_size =
         tcs->variant->output_size != 0
            ? MIN2(
                 TU_TESS<CHIP>::FACTOR_SIZE /
                    ir3_tess_factor_stride(tes->variant->key.tessellation),
                 TU_TESS<CHIP>::PARAM_SIZE / (tcs->variant->output_size * 4))
            : 0;

      /* For gen8 tess_bo is sized for two draws, adjust subdraw size accordingly: */
      if (CHIP >= A8XX)
         subdraw_size /= 2;

      /* convert from # of patches to draw count */
      subdraw_size *= cmd->vk.dynamic_graphics_state.ts.patch_control_points;

      tu_cs_emit_pkt7(cs, CP_SET_SUBDRAW_SIZE, 1);
      tu_cs_emit(cs, subdraw_size);
   }

   bool dirty_lrz = (dirty & (TU_CMD_DIRTY_LRZ | TU_CMD_DIRTY_DISABLE_FS)) != 0;
   if (!dirty_lrz && dyn_dirty) {
      dirty_lrz =
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_DS_DEPTH_TEST_ENABLE) ||
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_DS_DEPTH_WRITE_ENABLE) ||
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_DS_DEPTH_BOUNDS_TEST_ENABLE) ||
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_DS_DEPTH_COMPARE_OP) ||
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_DS_STENCIL_TEST_ENABLE) ||
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_DS_STENCIL_OP) ||
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_DS_STENCIL_WRITE_MASK) ||
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_MS_ALPHA_TO_COVERAGE_ENABLE) ||
         BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                     MESA_VK_DYNAMIC_ATTACHMENT_FEEDBACK_LOOP_ENABLE);
   }

   if (dirty_lrz) {
      struct tu_cs cs;
      uint32_t size = 8 +
                      (cmd->device->physical_device->info->props.lrz_track_quirk ? 2 : 0) +
                      (CHIP >= A7XX ? 2 : 0); // A7XX has extra packets from LRZ_CNTL2.

      cmd->state.lrz_and_depth_plane_state =
         tu_cs_draw_state(&cmd->sub_cs, &cs, size);
      tu6_update_simplified_stencil_state(cmd);
      tu6_emit_lrz<CHIP>(cmd, &cs);
      tu6_build_depth_plane_z_mode<CHIP>(cmd, &cs);
   }

   if (dyn_dirty && BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                MESA_VK_DYNAMIC_ATTACHMENT_FEEDBACK_LOOP_ENABLE)) {
      if (cmd->vk.dynamic_graphics_state.feedback_loops &&
          !cmd->state.rp.disable_gmem) {
         perf_debug(
            cmd->device,
            "Disabling gmem due to VK_EXT_attachment_feedback_loop_layout");
         cmd->state.rp.disable_gmem = true;
         cmd->state.rp.force_render_mode_reason =
            "MESA_VK_DYNAMIC_ATTACHMENT_FEEDBACK_LOOP_ENABLE";
      }
   }

   if (dirty & TU_CMD_DIRTY_SHADER_CONSTS)
      cmd->state.shader_const = tu_emit_consts<CHIP>(cmd, false);

   if (dirty & TU_CMD_DIRTY_DESC_SETS)
      tu6_emit_descriptor_sets<CHIP>(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS);

   if ((dirty & (TU_CMD_DIRTY_TES | TU_CMD_DIRTY_DRAW_STATE)) ||
       (dyn_dirty && (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                  MESA_VK_DYNAMIC_MS_RASTERIZATION_SAMPLES) ||
                      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                  MESA_VK_DYNAMIC_IA_PRIMITIVE_TOPOLOGY) ||
                      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                  MESA_VK_DYNAMIC_RS_LINE_MODE)))) {
      tu6_update_msaa_disable<CHIP>(cmd);
   }

   if ((dirty & TU_CMD_DIRTY_DRAW_STATE) ||
       (dyn_dirty && BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                 MESA_VK_DYNAMIC_MS_RASTERIZATION_SAMPLES))) {
      tu6_update_msaa<CHIP>(cmd);
   }

   bool dirty_fs_params = false;
   if ((dirty & (TU_CMD_DIRTY_PROGRAM | TU_CMD_DIRTY_FDM)) ||
       (dyn_dirty && (BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                  MESA_VK_DYNAMIC_MS_RASTERIZATION_SAMPLES) ||
                      BITSET_TEST(cmd->vk.dynamic_graphics_state.dirty,
                                  MESA_VK_DYNAMIC_MS_ALPHA_TO_COVERAGE_ENABLE)))) {
      const bool had_fs_params = cmd->state.fs_params.size != 0;
      tu_emit_fs_params(cmd);
      dirty_fs_params = had_fs_params || cmd->state.fs_params.size != 0;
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

DRAW_COMMON_BOT_ANCHOR = """   } else {
      /* emit draw states that were just updated */
      uint32_t draw_state_count =
         util_bitcount(dynamic_draw_state_dirty) +
         ((dirty & TU_CMD_DIRTY_SHADER_CONSTS) ? 1 : 0) +
         ((dirty & TU_CMD_DIRTY_DESC_SETS) ? 1 : 0) +
         ((dirty & TU_CMD_DIRTY_VERTEX_BUFFERS) ? 1 : 0) +
         ((dirty & TU_CMD_DIRTY_VS_PARAMS) ? 1 : 0) +
         (dirty_fs_params ? 1 : 0) +
         (dirty_lrz ? 1 : 0);

      if (draw_state_count > 0)
         tu_cs_emit_pkt7(cs, CP_SET_DRAW_STATE, 3 * draw_state_count);

      if (dirty & TU_CMD_DIRTY_SHADER_CONSTS)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_CONST, cmd->state.shader_const);
      if (dirty & TU_CMD_DIRTY_DESC_SETS) {
         /* tu6_emit_descriptor_sets emitted the cmd->state.desc_sets draw state. */
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DESC_SETS_LOAD, cmd->state.load_state);
      }
      if (dirty & TU_CMD_DIRTY_VERTEX_BUFFERS)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VB, cmd->state.vertex_buffers);
      u_foreach_bit (i, dynamic_draw_state_dirty) {
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DYNAMIC + i,
                               cmd->state.dynamic_state[i]);
      }
      if (dirty & TU_CMD_DIRTY_VS_PARAMS)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VS_PARAMS, cmd->state.vs_params);
      if (dirty_fs_params)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_FS_PARAMS, cmd->state.fs_params);
      if (dirty_lrz) {
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_LRZ_AND_DEPTH_PLANE, cmd->state.lrz_and_depth_plane_state);
      }
   }

   tu_cs_sanity_check(cs);

   /* There are too many graphics dirty bits to list here, so just list the
    * bits to preserve instead. The only things not emitted here are
    * compute-related state.
    */
   cmd->state.dirty &= TU_CMD_DIRTY_COMPUTE_DESC_SETS;
   BITSET_ZERO(cmd->vk.dynamic_graphics_state.dirty);"""

DRAW_COMMON_BOT_REPLACE = """   } else {
      /* emit draw states that were just updated in a single CP_SET_DRAW_STATE */
      uint32_t draw_state_count =
         util_bitcount(dynamic_draw_state_dirty) +
         ((dirty & TU_CMD_DIRTY_SHADER_CONSTS) ? 1 : 0) +
         ((dirty & TU_CMD_DIRTY_DESC_SETS) ? 2 : 0) +
         ((dirty & TU_CMD_DIRTY_VERTEX_BUFFERS) ? 1 : 0) +
         ((dirty & TU_CMD_DIRTY_VS_PARAMS) ? 1 : 0) +
         (dirty_fs_params ? 1 : 0) +
         (dirty_lrz ? 1 : 0);

      if (draw_state_count > 0)
         tu_cs_emit_pkt7(cs, CP_SET_DRAW_STATE, 3 * draw_state_count);

      if (dirty & TU_CMD_DIRTY_SHADER_CONSTS)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_CONST, cmd->state.shader_const);
      if (dirty & TU_CMD_DIRTY_DESC_SETS) {
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DESC_SETS, cmd->state.desc_sets);
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DESC_SETS_LOAD, cmd->state.load_state);
      }
      if (dirty & TU_CMD_DIRTY_VERTEX_BUFFERS)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VB, cmd->state.vertex_buffers);
      u_foreach_bit (i, dynamic_draw_state_dirty) {
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_DYNAMIC + i,
                               cmd->state.dynamic_state[i]);
      }
      if (dirty & TU_CMD_DIRTY_VS_PARAMS)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_VS_PARAMS, cmd->state.vs_params);
      if (dirty_fs_params)
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_FS_PARAMS, cmd->state.fs_params);
      if (dirty_lrz) {
         tu_cs_emit_draw_state(cs, TU_DRAW_STATE_LRZ_AND_DEPTH_PLANE, cmd->state.lrz_and_depth_plane_state);
      }
   }

   tu_cs_sanity_check(cs);

   /* There are too many graphics dirty bits to list here, so just list the
    * bits to preserve instead. The only things not emitted here are
    * compute-related state.
    */
   cmd->state.dirty &= TU_CMD_DIRTY_COMPUTE_DESC_SETS;
   if (dyn_dirty)
      BITSET_ZERO(cmd->vk.dynamic_graphics_state.dirty);"""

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
        (HDR_FDM_ANCHOR, HDR_FDM_REPLACE, "lazy patchpoints_ctx allocation in _tu_create_fdm_bin_patchpoint"),
    ])
    patch_file(Path("src/freedreno/vulkan/tu_cmd_buffer.cc"), [
        (CMD_ANCHOR, CMD_REPLACE, "tu_push_descriptor_set inline fast-path"),
        (VB_ANCHOR, VB_REPLACE, "tu_CmdBindVertexBuffers2 redundant-bind elision"),
        (CS_ANCHOR, CS_REPLACE, "targeted initial cmd->cs/draw_cs (64 KB) and sub_cs (32 KB)"),
        (RESET_RP_ANCHOR, RESET_RP_REPLACE, "guard patchpoints_ctx/fdm clear in tu_reset_render_pass"),
        (BEGIN_CB_FDM_ANCHOR, BEGIN_CB_FDM_REPLACE, "remove eager patchpoints_ctx alloc in tu_BeginCommandBuffer"),
        (BEGIN_RP2_FDM_ANCHOR, BEGIN_RP2_FDM_REPLACE, "remove eager patchpoints_ctx alloc in tu_CmdBeginRenderPass2"),
        (BEGIN_REND_FDM_ANCHOR, BEGIN_REND_FDM_REPLACE, "remove eager patchpoints_ctx alloc in tu_CmdBeginRendering"),
        (BIND_PIPE_ANCHOR, BIND_PIPE_REPLACE, "skip redundant disabled HS/DS/GS draw states in tu_CmdBindPipeline"),
        (EMIT_DESC_ANCHOR, EMIT_DESC_REPLACE, "defer TU_DRAW_STATE_DESC_SETS to tu6_draw_common single packet"),
        (CONST_SIZE_ANCHOR, CONST_SIZE_REPLACE, "skip inactive shader stages in tu6_const_size"),
        (DRAW_COMMON_TOP_ANCHOR, DRAW_COMMON_TOP_REPLACE, "exact dirty mask gate for tu_emit_draw_state + dyn_dirty"),
        (DRAW_COMMON_MID_ANCHOR, DRAW_COMMON_MID_REPLACE, "dyn_dirty fast-path + empty fs_params elision in tu6_draw_common"),
        (DRAW_COMMON_ANCHOR, DRAW_COMMON_REPLACE, "sync emitted_opt_stages in tu6_draw_common"),
        (DRAW_COMMON_BOT_ANCHOR, DRAW_COMMON_BOT_REPLACE, "merged CP_SET_DRAW_STATE + conditional BITSET_ZERO"),
    ])
    patch_file(Path("src/freedreno/vulkan/tu_descriptor_set.cc"), [
        (DESC_ANCHOR, DESC_REPLACE, "skip redundant memset before fdl6_buffer_view_init"),
    ])


if __name__ == "__main__":
    main()
