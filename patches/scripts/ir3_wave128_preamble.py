#!/usr/bin/env python3
"""
Wave128 Early-Preamble Hoisting for A7xx Fragment & Compute Shaders.

In ir3_nir_opt_preamble.c, instr_cost() assumes wave64 (with an upstream
TODO: "assume wave128 on fragment/compute shaders?"). On A7xx (Adreno 730)
with hardware early_preamble, fragment and compute shaders run at wave128
(2x fibers per wave), so hoisting uniform ALU/cat4/UBO computations out of
the per-pixel/per-thread main shader into the scalar early preamble saves
2x the execution cycles that wave64 accounting predicts.

Scaling instr_cost() by 2.0x for FS/CS on gen >= 7 with has_early_preamble
hoists more uniform math into hardware SHPS while keeping cost==0 ops
(modifiers, movs, prefetchable const UBOs) unhoisted. 100% bit-exact FP32.
"""
from pathlib import Path

ANCHOR_1 = """static float
instr_cost(nir_instr *instr, const void *data)
{"""

REPLACE_1 = """static float
base_instr_cost(nir_instr *instr, const void *data)
{"""

ANCHOR_2 = """   default:
      return 0;
   }
}

static float
rewrite_cost(nir_def *def, const void *data)"""

REPLACE_2 = """   default:
      return 0;
   }
}

static bool
a7xx_preamble_expects_wave128(const struct ir3_shader_variant *v)
{
   if (!v || v->compiler->gen < 7 || !v->compiler->info->props.has_early_preamble)
      return false;
   if (v->shader_options.real_wavesize == IR3_SINGLE_ONLY ||
       (ir3_shader_debug & IR3_DBG_THREAD64))
      return false;
   if (v->type == MESA_SHADER_FRAGMENT)
      return true;
   if (!mesa_shader_stage_is_compute(v->type))
      return false;
   if (v->shader_options.real_wavesize != IR3_DOUBLE_ONLY && !v->local_size_variable) {
      uint32_t wg_threads = (uint32_t)v->local_size[0] *
                            (uint32_t)v->local_size[1] *
                            (uint32_t)v->local_size[2];
      if (wg_threads > 0 && wg_threads <= v->compiler->info->threadsize_base)
         return false;
   }
   return true;
}

static float
instr_cost(nir_instr *instr, const void *data)
{
   const struct ir3_shader_variant *v = data;
   float cost = base_instr_cost(instr, data);
   if (cost > 0.0f && a7xx_preamble_expects_wave128(v)) {
      cost *= 2.0f;
   }
   return cost;
}

static float
rewrite_cost(nir_def *def, const void *data)"""


def main() -> None:
    p = Path("src/freedreno/ir3/ir3_nir_opt_preamble.c")
    text = p.read_text()
    for old, new, label in [
        (ANCHOR_1, REPLACE_1, "rename instr_cost -> base_instr_cost"),
        (ANCHOR_2, REPLACE_2, "add wave128 2.0x early_preamble instr_cost wrapper"),
    ]:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {p}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
