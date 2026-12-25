#!/usr/bin/env python3
"""
Adreno 7xx (2 MB GMEM) Bandwidth Autotuner Drawcall Overhead Tuning.

Builds cleanly on top of autotune_hysteresis.py: on Adreno 7xx (2 MB on-chip
GMEM — 2x larger than A6xx 1 MB GMEM), tile count and per-tile state-switch
overhead are halved while LPDDR5 DRAM bandwidth dominates GPU power draw.
Halving the drawcall GMEM penalty (total_draw_call_bandwidth / 20 instead of / 10)
on chip >= 7 keeps borderline multi-draw passes (>= 5 draws) in on-chip GMEM
while preserving hysteresis and keeping small passes (< 5 draws) in SYSMEM.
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

ANCHOR_2 = """         gmem_bandwidth = (gmem_bandwidth * 10 + total_draw_call_bandwidth) / 10;"""

REPLACE_2 = """         if (is_a7xx) {
            gmem_bandwidth = gmem_bandwidth + total_draw_call_bandwidth / 20;
         } else {
            gmem_bandwidth = (gmem_bandwidth * 10 + total_draw_call_bandwidth) / 10;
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
        (ANCHOR_2, REPLACE_2, "halve GMEM drawcall penalty for A7xx 2 MB GMEM"),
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
