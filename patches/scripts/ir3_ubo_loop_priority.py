#!/usr/bin/env python3
"""
Loop-First & Static-First Constfile UBO / Global-Const Promotion (v2) for Adreno 7xx.

In ir3_nir_analyze_ubo_ranges.c, both ir3_nir_lower_const_global_loads() and
ir3_nir_analyze_ubo_ranges() allocate scarce constfile upload slots in naive
top-down source order (first-come, first-served). Conditional if-branches or
large dynamic arrays (e.g. skinning bone palettes) near the top of a shader can
exhaust `upload_remaining`, forcing hot static 1-vec4 loads and loop constants
to fall back to high-latency UCHE ldc/ldg instructions.

Prioritizing candidates across 12 buckets (4 control-flow tiers x 3 size/access
sub-tiers), tracked via a 1-pass active bitmask so simple shaders do zero extra
iterations:
  Control-flow tiers:
    0: nested loops (loop_depth >= 2)
    1: single loops (loop_depth == 1)
    2: unconditional body (loop_depth == 0, if_depth == 0)
    3: conditional if-branches (loop_depth == 0, if_depth > 0)
  Sub-tiers within each control-flow tier:
    0: static constant-offset loads (1 vec4, 100% hit rate, highest bang-for-byte)
    1: small dynamic-offset ranges (<= 256 bytes, e.g. shadow cascades / 4x4 matrices)
    2: large dynamic-offset ranges (> 256 bytes, e.g. skinning palettes)

100% bit-exact FP32 output, zero extra register pressure, zero heap allocations.
"""
from pathlib import Path

ANCHOR_HELPER = """static uint32_t
const_align_vec4(struct ir3_compiler *compiler)"""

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

static unsigned
ubo_instr_subpriority(const nir_intrinsic_instr *intrin)
{
   if (nir_src_is_const(intrin->src[1]))
      return 0;
   uint32_t range = nir_intrinsic_has_range(intrin) ? nir_intrinsic_range(intrin) : ~0u;
   if (range <= 256u)
      return 1;
   return 2;
}

static uint32_t
const_align_vec4(struct ir3_compiler *compiler)"""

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

REPLACE_GLOBAL = """   uint32_t global_buckets = 0;
   nir_foreach_function (function, nir) {
      if (function->impl && !function->is_preamble) {
         nir_foreach_block (block, function->impl) {
            unsigned bprio = ubo_block_priority(block);
            nir_foreach_instr (instr, block) {
               if (instr_is_load_const(instr) &&
                   ir3_def_is_rematerializable_for_preamble(nir_instr_as_intrinsic(instr)->src[0].ssa, NULL)) {
                  unsigned sub = ubo_instr_subpriority(nir_instr_as_intrinsic(instr));
                  global_buckets |= 1u << (bprio * 3u + sub);
               }
            }
         }
      }
   }

   for (unsigned bucket = 0; bucket < 12u && upload_remaining > 0; bucket++) {
      if (!(global_buckets & (1u << bucket)))
         continue;
      unsigned target_prio = bucket / 3u;
      unsigned target_sub = bucket % 3u;
      nir_foreach_function (function, nir) {
         if (function->impl && !function->is_preamble) {
            nir_foreach_block (block, function->impl) {
               if (ubo_block_priority(block) != target_prio)
                  continue;
               nir_foreach_instr (instr, block) {
                  if (instr_is_load_const(instr)) {
                     nir_intrinsic_instr *intrin = nir_instr_as_intrinsic(instr);
                     if (ubo_instr_subpriority(intrin) == target_sub &&
                         ir3_def_is_rematerializable_for_preamble(intrin->src[0].ssa, NULL))
                        gather_ubo_ranges(nir, intrin, &state,
                                          align_vec4,
                                          &upload_remaining);
                  }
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

REPLACE_UBO = """   uint32_t ubo_buckets = 0;
   nir_foreach_function (function, nir) {
      if (function->impl && (!push_ubos || !function->is_preamble)) {
         nir_foreach_block (block, function->impl) {
            unsigned bprio = ubo_block_priority(block);
            nir_foreach_instr (instr, block) {
               if (instr_is_load_ubo(instr)) {
                  unsigned sub = ubo_instr_subpriority(nir_instr_as_intrinsic(instr));
                  ubo_buckets |= 1u << (bprio * 3u + sub);
               }
            }
         }
      }
   }

   for (unsigned bucket = 0; bucket < 12u && upload_remaining > 0; bucket++) {
      if (!(ubo_buckets & (1u << bucket)))
         continue;
      unsigned target_prio = bucket / 3u;
      unsigned target_sub = bucket % 3u;
      nir_foreach_function (function, nir) {
         if (function->impl && (!push_ubos || !function->is_preamble)) {
            nir_foreach_block (block, function->impl) {
               if (ubo_block_priority(block) != target_prio)
                  continue;
               nir_foreach_instr (instr, block) {
                  if (instr_is_load_ubo(instr)) {
                     nir_intrinsic_instr *intrin = nir_instr_as_intrinsic(instr);
                     if (ubo_instr_subpriority(intrin) == target_sub)
                        gather_ubo_ranges(nir, intrin, state,
                                          align_vec4,
                                          &upload_remaining);
                  }
               }
            }
         }
      }
   }"""


def main() -> None:
    p = Path("src/freedreno/ir3/ir3_nir_analyze_ubo_ranges.c")
    text = p.read_text()
    for old, new, label in [
        (ANCHOR_HELPER, REPLACE_HELPER, "add ubo_block_priority + ubo_instr_subpriority helpers"),
        (ANCHOR_GLOBAL, REPLACE_GLOBAL, "12-bucket priority in ir3_nir_lower_const_global_loads"),
        (ANCHOR_UBO, REPLACE_UBO, "12-bucket priority in ir3_nir_analyze_ubo_ranges"),
    ]:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {p}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
