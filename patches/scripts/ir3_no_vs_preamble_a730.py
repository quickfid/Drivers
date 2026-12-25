#!/usr/bin/env python3
"""Skip ir3_nir_opt_preamble on MESA_SHADER_VERTEX (Adreno 730 / A7xx).

On small-draw-heavy workloads (e.g. BotW ~3,900 draws/frame), running uniform
math in a single-thread vertex shader preamble before every draw adds latency
overhead that outweighs the ALU savings. Matches Qualcomm proprietary driver
behavior (and faux123 v1.3.1), while keeping preambles enabled for Fragment
and Compute shaders where thousands/millions of invocations amortize the cost.
100% bit-exact FP32 safe.
"""
from pathlib import Path

p = Path("src/freedreno/ir3/ir3_nir.c")
src = p.read_text()

old = """   if (so->compiler->has_preamble &&
       !(ir3_shader_debug & IR3_DBG_NOPREAMBLE))
      progress |= OPT(s, ir3_nir_opt_preamble, so);"""

new = """   if (so->compiler->has_preamble &&
       s->info.stage != MESA_SHADER_VERTEX &&
       !(ir3_shader_debug & IR3_DBG_NOPREAMBLE))
      progress |= OPT(s, ir3_nir_opt_preamble, so);"""

assert old in src, "ir3_nir_opt_preamble call anchor not found in ir3_nir.c"
p.write_text(src.replace(old, new, 1))
print("Patched src/freedreno/ir3/ir3_nir.c: skip preamble on MESA_SHADER_VERTEX")
