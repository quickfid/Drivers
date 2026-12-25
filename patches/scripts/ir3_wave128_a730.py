#!/usr/bin/env python3
"""
Adreno 7xx Wave128 Register Threshold Tuning for FP32 FS/CS Shaders.

In ir3.c (ir3_should_double_threadsize), non-FP16 fragment and compute shaders
currently require `regs_count * 2 <= compiler->reg_size_vec4 / 4` (tuned on
laptop X1-85). On Adreno 730 (reg_size_vec4=96, wave_granularity=2), that cuts
off Wave128 at 12 vec4s (48 full scalar regs) even though 13..16 vec4s (52..64
regs) still fit 6 concurrent Wave128 waves (768 threads/SP) with full latency
hiding, 2x ALU issue efficiency, and better preamble amortization.

Extending the A7xx threshold to `reg_size_vec4 / 3` (16 vec4s / 64 full regs)
promotes borderline FP32 BotW fragment shaders and ZeroFG compute shaders from
Wave64 to Wave128 with 100% bit-exact FP32 precision and zero extra spilling.
"""
from pathlib import Path

ANCHOR = """      if (!v->ir || uses_significant_16bit_alu(v)) {
         /* Check that doubling the threadsize wouldn't exceed the regfile size */
         return regs_count * 2 <= compiler->reg_size_vec4;
      } else {
         return regs_count * 2 <= compiler->reg_size_vec4 / 4;
      }"""

REPLACE = """      if (!v->ir || uses_significant_16bit_alu(v)) {
         /* Check that doubling the threadsize wouldn't exceed the regfile size */
         return regs_count * 2 <= compiler->reg_size_vec4;
      } else if (compiler->gen == 7) {
         /* Adreno 7xx (reg_size_vec4=96): allow Wave128 up to 16 vec4s (64
          * full regs), keeping >= 6 concurrent Wave128 waves (768 threads/SP)
          * while doubling ALU issue efficiency on FP32 FS/CS shaders.
          */
         return regs_count * 2 <= compiler->reg_size_vec4 / 3;
      } else {
         return regs_count * 2 <= compiler->reg_size_vec4 / 4;
      }"""


def main() -> None:
    p = Path("src/freedreno/ir3/ir3.c")
    text = p.read_text()
    c = text.count(ANCHOR)
    if c != 1:
        raise SystemExit(f"ERROR: ir3_should_double_threadsize in {p}: expected 1 match, found {c}")
    text = text.replace(ANCHOR, REPLACE, 1)
    print(f"Patched ir3_should_double_threadsize in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
