#!/usr/bin/env python3
"""
Adreno 7xx Adaptive Wave128 Heuristic (Small-WG Compute Fix + Preamble/Divergence/EFU Scoring).

1. Small Compute Workgroups (local_size <= 64, e.g. 8x8x1 / 64x1x1 / 32x1x1):
   Mesa's ir3.c documents that Wave128 wastes half the wave on small compute
   workgroups, yet never checked v->local_size. On Adreno 7xx, running a <=64
   thread workgroup in Wave128 leaves the upper 64 lanes permanently idle while
   doubling register footprint and halving FP32 ALU issue rate (2 cycles vs 1).
   Returning Wave64 for fixed local_size <= threadsize_base (when the API did
   not force IR3_DOUBLE_ONLY) eliminates that 50% ALU waste and doubles the
   register budget in calc_cs_barrier_reg_budget().

2. Adaptive FP32 Wave128 Thresholds on Adreno 7xx (reg_size_vec4=96):
   - <= 12 vec4 (<= 48 regs, >= 8 waves/SP): always Wave128 (fast exit).
   - 13..16 vec4 (52..64 regs, >= 6 waves/SP): Wave128 unless the shader has
     heavy per-pixel divergence (divergent_branches > 2) or is EFU-heavy
     (efu_ops * 6 > alu_ops), in which case Wave64 avoids stalls.
   - 17..24 vec4 (68..96 regs, >= 4 waves/SP): Wave128 ONLY when there is zero
     per-pixel divergence (divergent_branches == 0), low EFU ratio
     (efu_ops * 8 <= alu_ops), sufficient compute shared_mem occupancy
     (>= 4 waves/SP), AND significant SHPS preamble / IR3_REG_SHARED work
     (>= 8 ops and >= ~14% of body ops) so 2x preamble amortization + reduced
     iCache pressure outweigh fewer concurrent waves.
   - > 24 vec4 (> 96 regs): always Wave64 (fast exit).

Uses block->divergent_condition (ready before ir3_ra) instead of v->branchstack
(computed after ir3_ra), guaranteeing identical, monotonic decisions across
ir3_ra (calc_target_full_pressure) and final assembly. 100% bit-exact FP32.
"""
from pathlib import Path

ANCHOR_1 = """   return full < (half * 4);
}"""

REPLACE_1 = """   return full < (half * 4);
}

static bool
a7xx_small_compute_wg(const struct ir3_shader_variant *v)
{
   if (!mesa_shader_stage_is_compute(v->type))
      return false;
   if (v->local_size_variable)
      return false;
   uint32_t wg_threads = (uint32_t)v->local_size[0] *
                         (uint32_t)v->local_size[1] *
                         (uint32_t)v->local_size[2];
   return wg_threads > 0 && wg_threads <= v->compiler->info->threadsize_base;
}

static bool
a7xx_should_double_fp32(struct ir3_shader_variant *v, unsigned regs_count)
{
   const struct ir3_compiler *compiler = v->compiler;

   /* Fast exits keep compilation overhead at zero and guarantee monotonicity. */
   if (regs_count * 2 <= compiler->reg_size_vec4 / 4)
      return true;
   if (regs_count * 2 > compiler->reg_size_vec4 / 2)
      return false;

   /* Safe compute shared-memory occupancy guard (no exit(1)). */
   if (mesa_shader_stage_is_compute(v->type) && !v->local_size_variable) {
      unsigned shared_per_wg = ALIGN_POT(v->shared_size, 1024);
      if (shared_per_wg > 0) {
         unsigned wgs_per_core = compiler->info->cs_shared_mem_size / shared_per_wg;
         uint32_t wg_threads = (uint32_t)v->local_size[0] *
                               (uint32_t)v->local_size[1] *
                               (uint32_t)v->local_size[2];
         unsigned waves_per_wg = DIV_ROUND_UP(wg_threads, compiler->info->threadsize_base * 2);
         if (waves_per_wg * wgs_per_core < 4)
            return false;
      }
   }

   struct ir3_block *after_preamble = ir3_after_preamble(v->ir);
   bool in_preamble = (ir3_start_block(v->ir) != after_preamble);
   uint32_t divergent_branches = 0;
   uint32_t alu_ops = 0;
   uint32_t efu_ops = 0;
   uint32_t shared_or_preamble_ops = 0;
   uint32_t total_body_ops = 0;
   bool has_kill = v->has_kill;

   foreach_block (block, &v->ir->block_list) {
      if (block == after_preamble)
         in_preamble = false;

      if (!in_preamble && block->divergent_condition && block->successors[1] != NULL)
         divergent_branches++;

      foreach_instr (instr, &block->instr_list) {
         if (is_meta(instr))
            continue;
         if (instr->opc == OPC_KILL)
            has_kill = true;
         if (in_preamble) {
            shared_or_preamble_ops++;
            continue;
         }
         total_body_ops++;
         unsigned cat = opc_cat(instr->opc);
         if (cat == 4) {
            efu_ops++;
            alu_ops++;
         } else if (cat <= 3) {
            alu_ops++;
         }
         if (instr->dsts_count > 0 && (instr->dsts[0]->flags & IR3_REG_SHARED))
            shared_or_preamble_ops++;
      }
   }

   /* Tier 1 (13..16 vec4, >= 6 waves/SP): Wave128 unless heavy divergence or EFU-bound. */
   if (regs_count * 2 <= compiler->reg_size_vec4 / 3)
      return divergent_branches <= 2 && efu_ops * 6 <= alu_ops;

   /* Tier 2 (17..24 vec4, >= 4 waves/SP): Wave128 only for non-divergent, low-EFU
    * shaders with substantial SHPS preamble / shared scalar work. */
   return !has_kill &&
          divergent_branches == 0 &&
          efu_ops * 8 <= alu_ops &&
          shared_or_preamble_ops >= 8 &&
          shared_or_preamble_ops * 7 >= total_body_ops;
}"""

ANCHOR_2 = """      if (!v->ir || uses_significant_16bit_alu(v)) {
         /* Check that doubling the threadsize wouldn't exceed the regfile size */
         return regs_count * 2 <= compiler->reg_size_vec4;
      } else {
         return regs_count * 2 <= compiler->reg_size_vec4 / 4;
      }"""

REPLACE_2 = """      if (compiler->gen == 7 && a7xx_small_compute_wg(v))
         return false;

      if (!v->ir || uses_significant_16bit_alu(v)) {
         /* Check that doubling the threadsize wouldn't exceed the regfile size */
         return regs_count * 2 <= compiler->reg_size_vec4;
      } else if (compiler->gen == 7) {
         return a7xx_should_double_fp32(v, regs_count);
      } else {
         return regs_count * 2 <= compiler->reg_size_vec4 / 4;
      }"""


def main() -> None:
    p = Path("src/freedreno/ir3/ir3.c")
    text = p.read_text()
    for old, new, label in [
        (ANCHOR_1, REPLACE_1, "add a7xx_small_compute_wg + a7xx_should_double_fp32 helpers"),
        (ANCHOR_2, REPLACE_2, "wire adaptive A7xx Wave128 heuristic in ir3_should_double_threadsize"),
    ]:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {p}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
