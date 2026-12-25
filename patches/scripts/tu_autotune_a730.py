#!/usr/bin/env python3
"""
Adreno 7xx (2 MB GMEM) Bandwidth Autotuner Heuristic Tuning.

In tu_autotune.cc (bandwidth_algo::get_optimal_mode), Turnip applies a hardcoded
`(gmem_bandwidth * 11 + total_draw_call_bandwidth) / 10` formula (commented in
upstream Mesa as "The magic numbers of 11 and 10 are randomly chosen").
On Adreno 730 (2 MB on-chip GMEM — 2x larger than A6xx 1 MB GMEM), tile count
and per-tile state-switch overhead are halved, while LPDDR5 DRAM bandwidth is
the primary source of GPU/SoC power draw.

Removing the arbitrary +10% GMEM penalty and halving the drawcall GMEM penalty
on chip >= 7 keeps borderline multi-draw passes (>= 5 draws) in on-chip GMEM
instead of spilling to DRAM, while small passes (< 5 draws) still go straight
to SYSMEM. 100% bit-exact rendering.
"""
from pathlib import Path

ANCHOR_1 = """      render_mode get_optimal_mode(rp_history &history,
                                   const struct tu_cmd_state *cmd_state,
                                   const struct tu_render_pass *pass,
                                   const struct tu_framebuffer *framebuffer,
                                   const struct tu_render_pass_state *rp_state)"""

REPLACE_1 = """      render_mode get_optimal_mode(rp_history &history,
                                   const struct tu_cmd_state *cmd_state,
                                   const struct tu_render_pass *pass,
                                   const struct tu_framebuffer *framebuffer,
                                   const struct tu_render_pass_state *rp_state,
                                   bool is_a7xx)"""

ANCHOR_2 = """         /* Drawcalls access GMEM in GMEM rendering, but we do not want to ignore them completely.  The state changes
          * between tiles also have an overhead.  The magic numbers of 11 and 10 are randomly chosen.
          */
         gmem_bandwidth = (gmem_bandwidth * 11 + total_draw_call_bandwidth) / 10;"""

REPLACE_2 = """         /* Drawcalls access GMEM in GMEM rendering, but we do not want to ignore them completely.  The state changes
          * between tiles also have an overhead.  On Adreno 7xx (2 MB GMEM), tile count is halved vs A6xx and DRAM
          * bandwidth dominates power draw, so drop the arbitrary 10% GMEM penalty and halve drawcall overhead.
          */
         if (is_a7xx) {
            gmem_bandwidth = gmem_bandwidth + total_draw_call_bandwidth / 20;
         } else {
            gmem_bandwidth = (gmem_bandwidth * 11 + total_draw_call_bandwidth) / 10;
         }"""

ANCHOR_3 = """   if (config.is_enabled(algorithm::BANDWIDTH))
      return history.bandwidth.get_optimal_mode(history, cmd_state, pass, framebuffer, rp_state);"""

REPLACE_3 = """   if (config.is_enabled(algorithm::BANDWIDTH))
      return history.bandwidth.get_optimal_mode(history, cmd_state, pass, framebuffer, rp_state,
                                                device->physical_device->info->chip >= 7);"""


def main() -> None:
    p = Path("src/freedreno/vulkan/tu_autotune.cc")
    text = p.read_text()
    for old, new, label in [
        (ANCHOR_1, REPLACE_1, "add is_a7xx param to bandwidth_algo::get_optimal_mode"),
        (ANCHOR_2, REPLACE_2, "tune GMEM bandwidth penalty for A7xx 2 MB GMEM"),
        (ANCHOR_3, REPLACE_3, "pass chip >= 7 to bandwidth_algo::get_optimal_mode"),
    ]:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {p}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
