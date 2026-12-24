#!/usr/bin/env python3
"""
Opt-in fragment shader FP16 arithmetic lowering (TU_FORCE_FP16=1|2).

When TU_FORCE_FP16 is unset or 0 (default), this pass is a complete no-op.
- TU_FORCE_FP16=1 (balanced): lowers safe 32-bit float ALU ops in fragment
  shaders to native 16-bit half-float (fadd, fsub, fmul, ffma, flrp, fmin,
  fmax, fsat, fneg, fabs, ffract, ffloor, fceil, ftrunc, fround_even).
  Mesa's own ir3_optimize_loop, nir_opt_phi_precision, nir_lower_mediump_io,
  and nir_opt_16bit_tex_image then automatically eliminate redundant
  conversions, lower FS color outputs to half-regs, and lower color texture
  fetches to sam.f16.
- TU_FORCE_FP16=2 (aggressive): also lowers transcendentals (frcp, frsq,
  fsqrt, fexp2, flog2, fsin, fcos) in fragment shaders.

Safety guards:
- Fragment shaders only (VS/TCS/TES/GS/CS remain 100% FP32).
- Never lowers ops reading gl_FragCoord / sample_pos / barycentrics.
- Never lowers ops feeding texture coords/shadow comparator/LOD/derivatives
  or gl_FragDepth outputs.
- Mixes TU_FORCE_FP16 into tu_device_get_cache_uuid() so toggling the env
  var uses an isolated shader/pipeline cache.
"""
from pathlib import Path

IR3_NIR_HELPERS = """static int
ir3_get_force_fp16_mode(void)
{
   static int mode = -1;
   if (mode == -1)
      mode = (int)debug_get_num_option("TU_FORCE_FP16", 0);
   return mode;
}

static bool
ir3_force_fp16_is_unsafe_src(nir_def *def)
{
   if (!nir_def_is_intrinsic(def))
      return false;

   nir_intrinsic_instr *intr = nir_def_as_intrinsic(def);
   switch (intr->intrinsic) {
   case nir_intrinsic_load_frag_coord:
   case nir_intrinsic_load_sample_pos:
   case nir_intrinsic_load_barycentric_pixel:
   case nir_intrinsic_load_barycentric_centroid:
   case nir_intrinsic_load_barycentric_sample:
   case nir_intrinsic_load_barycentric_at_offset:
   case nir_intrinsic_load_barycentric_at_sample:
      return true;
   default:
      return false;
   }
}

static bool
ir3_force_fp16_has_unsafe_use(nir_def *def)
{
   nir_foreach_use(use, def) {
      nir_instr *user = nir_src_use_instr(use);
      if (user->type == nir_instr_type_tex) {
         nir_tex_instr *tex = nir_instr_as_tex(user);
         for (unsigned i = 0; i < tex->num_srcs; i++) {
            if (&tex->src[i].src == use) {
               switch (tex->src[i].src_type) {
               case nir_tex_src_coord:
               case nir_tex_src_comparator:
               case nir_tex_src_ddx:
               case nir_tex_src_ddy:
               case nir_tex_src_lod:
               case nir_tex_src_bias:
               case nir_tex_src_min_lod:
                  return true;
               default:
                  break;
               }
            }
         }
      } else if (user->type == nir_instr_type_intrinsic) {
         nir_intrinsic_instr *intr = nir_instr_as_intrinsic(user);
         if ((intr->intrinsic == nir_intrinsic_store_output ||
              intr->intrinsic == nir_intrinsic_store_per_view_output) &&
             nir_intrinsic_io_semantics(intr).location == FRAG_RESULT_DEPTH) {
            return true;
         }
      } else if (user->type == nir_instr_type_alu) {
         nir_alu_instr *alu = nir_instr_as_alu(user);
         switch (alu->op) {
         case nir_op_fddx:
         case nir_op_fddy:
         case nir_op_fddx_coarse:
         case nir_op_fddy_coarse:
         case nir_op_fddx_fine:
         case nir_op_fddy_fine:
            return true;
         default:
            break;
         }
      }
   }
   return false;
}

static bool
ir3_force_fp16_op_allowed(nir_op op, int mode)
{
   switch (op) {
   case nir_op_fadd:
   case nir_op_fsub:
   case nir_op_fmul:
   case nir_op_ffma:
   case nir_op_flrp:
   case nir_op_fmin:
   case nir_op_fmax:
   case nir_op_fsat:
   case nir_op_fneg:
   case nir_op_fabs:
   case nir_op_ffract:
   case nir_op_ffloor:
   case nir_op_fceil:
   case nir_op_ftrunc:
   case nir_op_fround_even:
      return true;
   case nir_op_frcp:
   case nir_op_frsq:
   case nir_op_fsqrt:
   case nir_op_fexp2:
   case nir_op_flog2:
   case nir_op_fsin:
   case nir_op_fcos:
      return mode >= 2;
   default:
      return false;
   }
}

static bool
ir3_nir_force_fp16_instr(nir_builder *b, nir_instr *instr, void *data)
{
   if (instr->type != nir_instr_type_alu)
      return false;

   int mode = *(int *)data;
   nir_alu_instr *alu = nir_instr_as_alu(instr);
   if (alu->def.bit_size != 32 || alu->def.num_components > 4)
      return false;

   if (!ir3_force_fp16_op_allowed(alu->op, mode))
      return false;

   if (ir3_force_fp16_has_unsafe_use(&alu->def))
      return false;

   unsigned num_srcs = nir_op_infos[alu->op].num_inputs;
   if (num_srcs == 0 || num_srcs > 4)
      return false;

   for (unsigned i = 0; i < num_srcs; i++) {
      if (alu->src[i].src.ssa->bit_size != 32)
         return false;
      if (ir3_force_fp16_is_unsafe_src(alu->src[i].src.ssa))
         return false;
   }

   b->cursor = nir_before_instr(&alu->instr);
   nir_def *srcs16[4];
   for (unsigned i = 0; i < num_srcs; i++) {
      nir_def *s32 = nir_ssa_for_alu_src(b, alu, i);
      srcs16[i] = nir_f2f16(b, s32);
   }

   nir_def *res16 = nir_build_alu_src_arr(b, alu->op, srcs16);
   nir_def *res32 = nir_f2f32(b, res16);
   nir_def_replace(&alu->def, res32);
   return true;
}

static bool
ir3_nir_force_fp16_fs(nir_shader *s, int mode)
{
   return nir_shader_instructions_pass(s, ir3_nir_force_fp16_instr,
                                       nir_metadata_control_flow, &mode);
}

/**
 * Late passes that need to be done after pscreen->finalize_nir()
 */
void
ir3_nir_post_finalize(struct ir3_shader *shader)"""

IR3_NIR_ANCHOR_1 = """/**
 * Late passes that need to be done after pscreen->finalize_nir()
 */
void
ir3_nir_post_finalize(struct ir3_shader *shader)"""

IR3_NIR_ANCHOR_2 = """   if (compiler->gen >= 6 && s->info.stage == MESA_SHADER_FRAGMENT &&
       !(ir3_shader_debug & IR3_DBG_NOFP16)) {"""

IR3_NIR_REPLACE_2 = """   if (compiler->gen >= 6 && s->info.stage == MESA_SHADER_FRAGMENT &&
       !(ir3_shader_debug & IR3_DBG_NOFP16)) {
      int force_fp16 = ir3_get_force_fp16_mode();
      if (force_fp16 > 0 && OPT(s, ir3_nir_force_fp16_fs, force_fp16)) {
         struct ir3_optimize_options fp16_opt = {};
         ir3_optimize_loop(compiler, &fp16_opt, s);
      }"""

TU_DEVICE_ANCHOR = """   _mesa_blake3_update(&ctx, &device->compiler_options,
                       sizeof(device->compiler_options));
   _mesa_blake3_final(&ctx, blake3);"""

TU_DEVICE_REPLACE = """   _mesa_blake3_update(&ctx, &device->compiler_options,
                       sizeof(device->compiler_options));
   {
      const char *fp16_env = getenv("TU_FORCE_FP16");
      uint32_t fp16_mode = fp16_env ? (uint32_t)atoi(fp16_env) : 0;
      _mesa_blake3_update(&ctx, &fp16_mode, sizeof(fp16_mode));
   }
   _mesa_blake3_final(&ctx, blake3);"""


def patch_file(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text()
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"ERROR: {label} in {path}: expected 1 match, found {count}")
    path.write_text(text.replace(old, new, 1))
    print(f"Patched {label} in {path}")


def main() -> None:
    ir3_nir = Path("src/freedreno/ir3/ir3_nir.c")
    tu_dev = Path("src/freedreno/vulkan/tu_device.cc")
    patch_file(ir3_nir, IR3_NIR_ANCHOR_1, IR3_NIR_HELPERS, "ir3_nir_force_fp16 helpers")
    patch_file(ir3_nir, IR3_NIR_ANCHOR_2, IR3_NIR_REPLACE_2, "ir3_nir_post_finalize hook")
    patch_file(tu_dev, TU_DEVICE_ANCHOR, TU_DEVICE_REPLACE, "tu_device_get_cache_uuid FP16 key")


if __name__ == "__main__":
    main()
