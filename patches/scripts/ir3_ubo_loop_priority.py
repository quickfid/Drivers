#!/usr/bin/env python3
"""
Loop-First & Unconditional-First Constfile UBO / Global-Const Promotion for Adreno 7xx.

In ir3_nir_analyze_ubo_ranges.c, both ir3_nir_lower_global_to_const() and
ir3_nir_analyze_ubo_ranges() allocate scarce constfile upload slots in naive
top-down source order (first-come, first-served). Conditional if-branches or
one-shot loads near the top of a shader can exhaust `upload_remaining`, forcing
hot UBO / bufferDeviceAddress loads inside loops (lighting, shadow cascades,
volumetrics, skinning) to fall back to high-latency UCHE ldc/ldg instructions.

Prioritizing blocks in 4 strict tiers:
  0: nested loops (loop_depth >= 2)
  1: single loops (loop_depth == 1)
  2: unconditional body (loop_depth == 0, if_depth == 0)
  3: conditional if-branches (loop_depth == 0, if_depth > 0)
ensures the hottest constant loads get 1-cycle constfile access first, with
100% bit-exact FP32 output and zero extra register pressure.
"""
from pathlib import Path

ANCHOR_HELPER = """static uint32_t
const_align_vec4(const struct ir3_compiler *compiler)"""

REPLACE_HELPER = """static unsigned
ubo_block_priority(const nir_block *block)
{
   unsigned loop_depth = 0;
   unsigned if_depth = 0;
   for (const nir_cf_node *node = block->cf_node.parent; node; node = node->parent) {
      if (node->type == nir_cf_node_loop)
         loop_depth++;
      else if (node->type == nir_cf_node_if)
         if_depth++;
   }
   if (loop_depth >= 2)
      return 0;
   if (loop_depth == 1)
      return 1;
   if (if_depth == 0)
      return 2;
   return 3;
}

static uint32_t
const_align_vec4(const struct ir3_compiler *compiler)"""

ANCHOR_GLOBAL = """   nir_foreach_function (function, nir) {
      if (function->impl && !function->is_preamble) {
         nir_foreach_block (block, function->impl) {
            nir_foreach_instr (instr, block) {
               if (instr_is_load_const(instr) &&
                   ir3_def_is_rematerializable_for_preamble(nir_instr_as_intrinsic(instr)->src[0].ssa, NULL))
                  gather_ubo_ranges(nir, nir_instr_as_intrinsic(instr), &state,
                                    align_vec4,
                                    &upload_remaining);
            }
         }
      }
   }"""

REPLACE_GLOBAL = """   for (unsigned prio = 0; prio < 4 && upload_remaining > 0; prio++) {
      nir_foreach_function (function, nir) {
         if (function->impl && !function->is_preamble) {
            nir_foreach_block (block, function->impl) {
               if (ubo_block_priority(block) != prio)
                  continue;
               nir_foreach_instr (instr, block) {
                  if (instr_is_load_const(instr) &&
                      ir3_def_is_rematerializable_for_preamble(nir_instr_as_intrinsic(instr)->src[0].ssa, NULL))
                     gather_ubo_ranges(nir, nir_instr_as_intrinsic(instr), &state,
                                       align_vec4,
                                       &upload_remaining);
               }
            }
         }
      }
   }"""

ANCHOR_UBO = """   nir_foreach_function (function, nir) {
      if (function->impl && (!push_ubos || !function->is_preamble)) {
         nir_foreach_block (block, function->impl) {
            nir_foreach_instr (instr, block) {
               if (instr_is_load_ubo(instr))
                  gather_ubo_ranges(nir, nir_instr_as_intrinsic(instr), state,
                                    align_vec4,
                                    &upload_remaining);
            }
         }
      }
   }"""

REPLACE_UBO = """   for (unsigned prio = 0; prio < 4 && upload_remaining > 0; prio++) {
      nir_foreach_function (function, nir) {
         if (function->impl && (!push_ubos || !function->is_preamble)) {
            nir_foreach_block (block, function->impl) {
               if (ubo_block_priority(block) != prio)
                  continue;
               nir_foreach_instr (instr, block) {
                  if (instr_is_load_ubo(instr))
                     gather_ubo_ranges(nir, nir_instr_as_intrinsic(instr), state,
                                       align_vec4,
                                       &upload_remaining);
               }
            }
         }
      }
   }"""


def main() -> None:
    p = Path("src/freedreno/ir3/ir3_nir_analyze_ubo_ranges.c")
    text = p.read_text()
    for old, new, label in [
        (ANCHOR_HELPER, REPLACE_HELPER, "add ubo_block_priority helper"),
        (ANCHOR_GLOBAL, REPLACE_GLOBAL, "4-tier priority in ir3_nir_lower_global_to_const"),
        (ANCHOR_UBO, REPLACE_UBO, "4-tier priority in ir3_nir_analyze_ubo_ranges"),
    ]:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {p}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
