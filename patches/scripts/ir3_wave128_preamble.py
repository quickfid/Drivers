#!/usr/bin/env python3
"""
Wave128 Early-Preamble Hoisting for A7xx Fragment & Compute Shaders.

In ir3_nir_opt_preamble.c, instr_cost() assumes wave64 (with an upstream
TODO: "assume wave128 on fragment/compute shaders?"). On A7xx (Adreno 730)
with hardware early_preamble, fragment and compute shaders typically run at
wave128 (2x fibers per wave), so hoisting uniform ALU/cat4/UBO computations
out of the per-pixel/per-thread main shader into the scalar early preamble
saves significantly more execution cycles than wave64 accounting predicts.

Scaling instr_cost() by 1.5x for FS/CS on gen >= 7 with has_early_preamble
breaks benefit==0 ties on uniform expressions while keeping cost==0 ops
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

static float
instr_cost(nir_instr *instr, const void *data)
{
   const struct ir3_shader_variant *v = data;
   float cost = base_instr_cost(instr, data);
   if (cost > 0.0f && v && v->compiler->gen >= 7 &&
       v->compiler->info->props.has_early_preamble &&
       (v->type == MESA_SHADER_FRAGMENT ||
        mesa_shader_stage_is_compute(v->type))) {
      cost *= 1.5f;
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
        (ANCHOR_2, REPLACE_2, "add wave128 early_preamble instr_cost wrapper"),
    ]:
        c = text.count(old)
        if c != 1:
            raise SystemExit(f"ERROR: {label} in {p}: expected 1 match, found {c}")
        text = text.replace(old, new, 1)
        print(f"Patched {label} in {p}")
    p.write_text(text)


if __name__ == "__main__":
    main()
