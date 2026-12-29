#!/usr/bin/env python3
"""
Skip re-emitting identical bound compute program state IB (PGO-safe).

Caches the last emitted compute shader state IB iova and size on
tu_cmd_state, invalidating on tu_reset_cmd_buffer() and non-render-pass
tu_CmdExecuteCommands().

To preserve 100% of the LLVM IR PGO CFG hash of tu_CmdBindPipeline() (where
static inline tu_cs_emit_state_ib() is pre-inlined), the deduplication check
lives in a noinline helper tu_dedup_compute_state() that returns a zero-sized
tu_draw_state when the bound compute state matches the cached one.

Origin: davdxpx/peanuts-turnip (0001-compute-state-dedup.patch).
"""
from pathlib import Path

HDR_ANCHOR = """   struct tu_draw_state desc_sets;
   struct tu_draw_state load_state;
   struct tu_draw_state compute_load_state;
   struct tu_draw_state prim_order_gmem;"""

HDR_REPLACE = """   struct tu_draw_state desc_sets;
   struct tu_draw_state load_state;
   struct tu_draw_state compute_load_state;
   uint64_t last_compute_state_iova;
   uint16_t last_compute_state_size;
   struct tu_draw_state prim_order_gmem;"""

RESET_ANCHOR = """   tu_cs_reset(&cmd_buffer->pre_chain.draw_cs);
   tu_cs_reset(&cmd_buffer->pre_chain.draw_epilogue_cs);

   cmd_buffer->autotune_ctx.reset(*cmd_buffer->device->autotune);"""

RESET_REPLACE = """   tu_cs_reset(&cmd_buffer->pre_chain.draw_cs);
   tu_cs_reset(&cmd_buffer->pre_chain.draw_epilogue_cs);

   cmd_buffer->state.last_compute_state_iova = 0;
   cmd_buffer->state.last_compute_state_size = 0;
   cmd_buffer->autotune_ctx.reset(*cmd_buffer->device->autotune);"""

BIND_ANCHOR = """VKAPI_ATTR void VKAPI_CALL
tu_CmdBindPipeline(VkCommandBuffer commandBuffer,
                   VkPipelineBindPoint pipelineBindPoint,
                   VkPipeline _pipeline)
{
   VK_FROM_HANDLE(tu_cmd_buffer, cmd, commandBuffer);
   VK_FROM_HANDLE(tu_pipeline, pipeline, _pipeline);

   if (pipelineBindPoint == VK_PIPELINE_BIND_POINT_COMPUTE) {
      cmd->state.shaders[MESA_SHADER_COMPUTE] =
         pipeline->shaders[MESA_SHADER_COMPUTE];
      tu_cs_emit_state_ib(&cmd->cs,
                          pipeline->shaders[MESA_SHADER_COMPUTE]->state);
      cmd->state.compute_load_state = pipeline->load_state;
      return;
   }"""

BIND_REPLACE = """static __attribute__((noinline)) struct tu_draw_state
tu_dedup_compute_state(struct tu_cmd_buffer *cmd, struct tu_draw_state state)
{
   if (state.size == 0 ||
       (state.iova == cmd->state.last_compute_state_iova &&
        state.size == cmd->state.last_compute_state_size)) {
      state.size = 0;
      return state;
   }
   cmd->state.last_compute_state_iova = state.iova;
   cmd->state.last_compute_state_size = state.size;
   return state;
}

VKAPI_ATTR void VKAPI_CALL
tu_CmdBindPipeline(VkCommandBuffer commandBuffer,
                   VkPipelineBindPoint pipelineBindPoint,
                   VkPipeline _pipeline)
{
   VK_FROM_HANDLE(tu_cmd_buffer, cmd, commandBuffer);
   VK_FROM_HANDLE(tu_pipeline, pipeline, _pipeline);

   if (pipelineBindPoint == VK_PIPELINE_BIND_POINT_COMPUTE) {
      cmd->state.shaders[MESA_SHADER_COMPUTE] =
         pipeline->shaders[MESA_SHADER_COMPUTE];
      tu_cs_emit_state_ib(
         &cmd->cs,
         tu_dedup_compute_state(cmd, pipeline->shaders[MESA_SHADER_COMPUTE]->state));
      cmd->state.compute_load_state = pipeline->load_state;
      return;
   }"""

EXEC_ANCHOR = """         util_dynarray_append_dynarray(&cmd->fdm_bin_patchpoints,
                                       &secondary->fdm_bin_patchpoints);
      } else {
         struct tu_cs *cs = &cmd->cs;"""

EXEC_REPLACE = """         util_dynarray_append_dynarray(&cmd->fdm_bin_patchpoints,
                                       &secondary->fdm_bin_patchpoints);
      } else {
         struct tu_cs *cs = &cmd->cs;
         cmd->state.last_compute_state_iova = 0;
         cmd->state.last_compute_state_size = 0;"""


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
        (HDR_ANCHOR, HDR_REPLACE, "last_compute_state tracking fields in tu_cmd_state"),
    ])
    patch_file(Path("src/freedreno/vulkan/tu_cmd_buffer.cc"), [
        (RESET_ANCHOR, RESET_REPLACE, "reset last_compute_state in tu_reset_cmd_buffer"),
        (BIND_ANCHOR, BIND_REPLACE, "PGO-safe compute state IB dedup in tu_CmdBindPipeline"),
        (EXEC_ANCHOR, EXEC_REPLACE, "invalidate last_compute_state in tu_CmdExecuteCommands"),
    ])


if __name__ == "__main__":
    main()
