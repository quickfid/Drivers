#!/usr/bin/env python3
"""
Universal Render-Pass & Command-Buffer Reset Optimization for Adreno 730:
1. Lazy dynamic rendering input-attachment draw states (tu_cmd_buffer.h / tu_cmd_buffer.cc):
   On vkCmdBeginRendering(), Turnip unconditionally sets subpass->input_count = colorCount + 1
   and eagerly builds + emits BOTH GMEM and SYSMEM input-attachment descriptor tables via
   tu_emit_input_attachments() on every render pass (~387 passes/frame in BotW = 774 builds,
   774 sub_cs allocs, and ~200 KB of descriptor patching per frame) even when no shader reads
   any input attachment.
   Defer tu_set_input_attachments() for dynamic rendering passes until a fragment shader with
   fs.dynamic_input_attachments_used != 0 is actually drawn (inside tu_flush_dynamic_input_attachments,
   leaving tu6_draw_common untouched and preserving 100% of its PGO profile).
   Eagerly emit for classic VkRenderPass, custom_resolve subpasses, secondary command buffer
   contents (VK_RENDERING_CONTENTS_SECONDARY_COMMAND_BUFFERS_BIT), or when an FS using dynamic
   input attachments is already bound.
2. tu_reset_cmd_buffer() zero-realloc push_set + guarded vis_stream_suballocator_mtx:
   - Keep descriptors[i].push_set.mapped_ptr / host_size allocated across normal command buffer
     resets (freeing only when VK_COMMAND_BUFFER_RESET_RELEASE_RESOURCES_BIT is set or in
     tu_cmd_buffer_destroy), eliminating ~55 vk_free + vk_realloc pairs per frame.
   - Skip locking global device->vis_stream_suballocator_mtx when vis_stream_cs_bos is empty,
     eliminating ~55 unconditional global mutex lock/unlocks per frame.
"""
from pathlib import Path

HDR_RP_ANCHOR = """   /* Track whether any FS have used dynamic rendering with read-only input
    * attachments.
    */
   bool read_only_input_attachments;"""

HDR_RP_REPLACE = """   /* Track whether any FS have used dynamic rendering with read-only input
    * attachments.
    */
   bool read_only_input_attachments;

   /* Track whether dynamic rendering input attachments still need to be emitted
    * if a shader actually reads them.
    */
   bool input_attachments_pending;"""

SET_IA_ANCHOR = """template <chip CHIP>
static void
tu_set_input_attachments(struct tu_cmd_buffer *cmd, const struct tu_subpass *subpass)
{
   struct tu_cs *cs = &cmd->draw_cs;

   tu_cs_emit_pkt7(cs, CP_SET_DRAW_STATE, 6);
   tu_cs_emit_draw_state(cs, TU_DRAW_STATE_INPUT_ATTACHMENTS_GMEM,
                         tu_emit_input_attachments<CHIP>(cmd, subpass, true));
   tu_cs_emit_draw_state(cs, TU_DRAW_STATE_INPUT_ATTACHMENTS_SYSMEM,
                         tu_emit_input_attachments<CHIP>(cmd, subpass, false));
}"""

SET_IA_REPLACE = """template <chip CHIP>
static void
tu_set_input_attachments(struct tu_cmd_buffer *cmd, const struct tu_subpass *subpass)
{
   struct tu_cs *cs = &cmd->draw_cs;

   tu_cs_emit_pkt7(cs, CP_SET_DRAW_STATE, 6);
   tu_cs_emit_draw_state(cs, TU_DRAW_STATE_INPUT_ATTACHMENTS_GMEM,
                         tu_emit_input_attachments<CHIP>(cmd, subpass, true));
   tu_cs_emit_draw_state(cs, TU_DRAW_STATE_INPUT_ATTACHMENTS_SYSMEM,
                         tu_emit_input_attachments<CHIP>(cmd, subpass, false));
}

template <chip CHIP>
static inline void
tu_maybe_set_input_attachments(struct tu_cmd_buffer *cmd,
                               const struct tu_subpass *subpass,
                               bool force_emit)
{
   struct tu_shader *fs = cmd->state.shaders[MESA_SHADER_FRAGMENT];
   if (force_emit ||
       cmd->state.pass != &cmd->dynamic_pass ||
       subpass->custom_resolve ||
       (fs && fs->fs.dynamic_input_attachments_used)) {
      tu_set_input_attachments<CHIP>(cmd, subpass);
      cmd->state.rp.input_attachments_pending = false;
   } else {
      cmd->state.rp.input_attachments_pending = true;
   }
}

template <chip CHIP>
static __attribute__((noinline)) void
tu_emit_pending_input_attachments(struct tu_cmd_buffer *cmd)
{
   if (cmd->state.rp.input_attachments_pending) {
      tu_set_input_attachments<CHIP>(cmd, cmd->state.subpass);
      cmd->state.rp.input_attachments_pending = false;
   }
}"""

SUBPASS_BEGIN_ANCHOR = """   if (CHIP >= A7XX) {
      tu7_emit_subpass_shading_rate<CHIP>(cmd, cmd->state.subpass, &cmd->draw_cs);
   }

   tu_set_input_attachments<CHIP>(cmd, cmd->state.subpass);"""

SUBPASS_BEGIN_REPLACE = """   if (CHIP >= A7XX) {
      tu7_emit_subpass_shading_rate<CHIP>(cmd, cmd->state.subpass, &cmd->draw_cs);
   }

   tu_maybe_set_input_attachments<CHIP>(cmd, cmd->state.subpass, false);"""

BEGIN_REND_ANCHOR = """   if (!resuming) {
      tu_emit_subpass_begin<CHIP>(cmd);
   } else {
      /* Even resuming vkCmdBeginRendering resets RT and input attachment locations, so we have to re-emit them. */
      tu_emit_rendering_attachment_locations<CHIP>(cmd);
      tu_set_input_attachments<CHIP>(cmd, cmd->state.subpass);
   }"""

BEGIN_REND_REPLACE = """   const bool has_secondary_contents =
      (pRenderingInfo->flags & VK_RENDERING_CONTENTS_SECONDARY_COMMAND_BUFFERS_BIT) != 0;
   if (!resuming) {
      tu_emit_subpass_begin<CHIP>(cmd);
      if (has_secondary_contents && cmd->state.rp.input_attachments_pending) {
         tu_set_input_attachments<CHIP>(cmd, cmd->state.subpass);
         cmd->state.rp.input_attachments_pending = false;
      }
   } else {
      /* Even resuming vkCmdBeginRendering resets RT and input attachment locations, so we have to re-emit them. */
      tu_emit_rendering_attachment_locations<CHIP>(cmd);
      tu_maybe_set_input_attachments<CHIP>(cmd, cmd->state.subpass, has_secondary_contents);
   }"""

SET_IAL_ANCHOR = """   if (cmd->dynamic_pass.subpass_count > 1) {
      cmd->dynamic_subpasses[1].input_count = input_count;
   }

   tu_set_input_attachments<CHIP>(cmd, cmd->state.subpass);"""

SET_IAL_REPLACE = """   if (cmd->dynamic_pass.subpass_count > 1) {
      cmd->dynamic_subpasses[1].input_count = input_count;
   }

   tu_set_input_attachments<CHIP>(cmd, cmd->state.subpass);
   cmd->state.rp.input_attachments_pending = false;"""

FLUSH_IA_ANCHOR = """   if (!fs->fs.dynamic_input_attachments_used)
      return;

   /* Input attachments may read data from a load op, so we have to invalidate"""

FLUSH_IA_REPLACE = """   if (!fs->fs.dynamic_input_attachments_used)
      return;

   tu_emit_pending_input_attachments<CHIP>(cmd);

   /* Input attachments may read data from a load op, so we have to invalidate"""

RESET_CB_PUSH_ANCHOR = """   for (unsigned i = 0; i < MAX_BIND_POINTS; i++) {
      memset(&cmd_buffer->descriptors[i].sets, 0, sizeof(cmd_buffer->descriptors[i].sets));
      if (cmd_buffer->descriptors[i].push_set.layout) {
         vk_descriptor_set_layout_unref(&cmd_buffer->device->vk,
                                        &cmd_buffer->descriptors[i].push_set.layout->vk);
      }
      vk_free(&cmd_buffer->device->vk.alloc, cmd_buffer->descriptors[i].push_set.mapped_ptr);
      memset(&cmd_buffer->descriptors[i].push_set, 0, sizeof(cmd_buffer->descriptors[i].push_set));
      cmd_buffer->descriptors[i].push_set.base.type = VK_OBJECT_TYPE_DESCRIPTOR_SET;
      cmd_buffer->descriptors[i].max_sets_bound = 0;
      cmd_buffer->descriptors[i].max_dynamic_offset_size = 0;
   }"""

RESET_CB_PUSH_REPLACE = """   const bool release_resources =
      (flags & VK_COMMAND_BUFFER_RESET_RELEASE_RESOURCES_BIT) != 0;
   for (unsigned i = 0; i < MAX_BIND_POINTS; i++) {
      memset(&cmd_buffer->descriptors[i].sets, 0, sizeof(cmd_buffer->descriptors[i].sets));
      if (cmd_buffer->descriptors[i].push_set.layout) {
         vk_descriptor_set_layout_unref(&cmd_buffer->device->vk,
                                        &cmd_buffer->descriptors[i].push_set.layout->vk);
      }
      uint32_t *saved_ptr = cmd_buffer->descriptors[i].push_set.mapped_ptr;
      uint32_t saved_size = cmd_buffer->descriptors[i].push_set.host_size;
      if (release_resources || saved_size > 65536u) {
         vk_free(&cmd_buffer->device->vk.alloc, saved_ptr);
         saved_ptr = NULL;
         saved_size = 0;
      }
      memset(&cmd_buffer->descriptors[i].push_set, 0, sizeof(cmd_buffer->descriptors[i].push_set));
      cmd_buffer->descriptors[i].push_set.base.type = VK_OBJECT_TYPE_DESCRIPTOR_SET;
      cmd_buffer->descriptors[i].push_set.mapped_ptr = saved_ptr;
      cmd_buffer->descriptors[i].push_set.host_size = saved_size;
      cmd_buffer->descriptors[i].max_sets_bound = 0;
      cmd_buffer->descriptors[i].max_dynamic_offset_size = 0;
   }"""

RESET_CB_MTX_ANCHOR = """   mtx_lock(&cmd_buffer->device->vis_stream_suballocator_mtx);
   util_dynarray_foreach (&cmd_buffer->vis_stream_cs_bos,
                          struct tu_vis_stream_patchpoint_cs,
                          bo) {
      tu_suballoc_bo_free(&cmd_buffer->device->vis_stream_suballocator,
                          &bo->cs_bo);
      tu_suballoc_bo_free(&cmd_buffer->device->vis_stream_suballocator,
                          &bo->fence_bo);
   }
   mtx_unlock(&cmd_buffer->device->vis_stream_suballocator_mtx);

   util_dynarray_clear(&cmd_buffer->vis_stream_bos);"""

RESET_CB_MTX_REPLACE = """   if (cmd_buffer->vis_stream_cs_bos.size) {
      mtx_lock(&cmd_buffer->device->vis_stream_suballocator_mtx);
      util_dynarray_foreach (&cmd_buffer->vis_stream_cs_bos,
                             struct tu_vis_stream_patchpoint_cs,
                             bo) {
         tu_suballoc_bo_free(&cmd_buffer->device->vis_stream_suballocator,
                             &bo->cs_bo);
         tu_suballoc_bo_free(&cmd_buffer->device->vis_stream_suballocator,
                             &bo->fence_bo);
      }
      mtx_unlock(&cmd_buffer->device->vis_stream_suballocator_mtx);
   }

   util_dynarray_clear(&cmd_buffer->vis_stream_bos);"""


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
        (HDR_RP_ANCHOR, HDR_RP_REPLACE, "input_attachments_pending field in tu_render_pass_state"),
    ])
    patch_file(Path("src/freedreno/vulkan/tu_cmd_buffer.cc"), [
        (SET_IA_ANCHOR, SET_IA_REPLACE, "tu_maybe_set_input_attachments helper"),
        (SUBPASS_BEGIN_ANCHOR, SUBPASS_BEGIN_REPLACE, "defer input attachments in tu_emit_subpass_begin"),
        (BEGIN_REND_ANCHOR, BEGIN_REND_REPLACE, "defer input attachments in tu_CmdBeginRendering"),
        (SET_IAL_ANCHOR, SET_IAL_REPLACE, "defer input attachments in tu_CmdSetRenderingInputAttachmentIndicesKHR"),
        (FLUSH_IA_ANCHOR, FLUSH_IA_REPLACE, "lazy emit input attachments in tu_flush_dynamic_input_attachments"),
        (RESET_CB_PUSH_ANCHOR, RESET_CB_PUSH_REPLACE, "reuse push_set.mapped_ptr across tu_reset_cmd_buffer"),
        (RESET_CB_MTX_ANCHOR, RESET_CB_MTX_REPLACE, "guard vis_stream_suballocator_mtx in tu_reset_cmd_buffer"),
    ])


if __name__ == "__main__":
    main()
