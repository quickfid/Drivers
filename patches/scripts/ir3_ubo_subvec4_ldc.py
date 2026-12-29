from mesa_edit import replace

# Adreno 7xx divergent indirect sub-vec4 fragment UBO fix (TU_UBO_SUBVEC4_LDC).
# Widens divergent indirect sub-vec4 32-bit fragment-shader UBO loads to full
# vec4 ldc.offset0.4 to prevent 8-row staircase corruption on Adreno 7xx
# (e.g. hair edges in Pokemon Scarlet/Violet). Opt-in (default off) to avoid extra vec4
# fragment register pressure in unaffected games; set TU_UBO_SUBVEC4_LDC=1 to enable.
replace(
    'src/freedreno/ir3/ir3_compiler_nir.c',
    """   unsigned ncomp = intr->num_components;
   bool use_shared = !intr->def.divergent && ctx->compiler->info->props.has_scalar_alu;
   struct ir3_instruction *offset =
      ir3_get_src_shared(ctx, &intr->src[1], use_shared)[0];
   struct ir3_instruction *idx =
      ir3_get_src_shared(ctx, &intr->src[0], use_shared)[0];
   struct ir3_instruction *ldc = ir3_LDC(b, idx, 0, offset, 0);
   ldc->dsts[0]->wrmask = MASK(ncomp);
   ldc->cat6.iim_val = ncomp;
   ldc->cat6.d = nir_intrinsic_component(intr);
   ldc->cat6.type = utype_def(&intr->def);

   ir3_handle_bindless_cat6(ldc, intr->src[0]);
   if (ldc->flags & IR3_INSTR_B)
      ctx->so->bindless_ubo = true;
   ir3_handle_nonuniform(ldc, intr);

   if (use_shared) {
      ldc->dsts[0]->flags |= IR3_REG_SHARED;
      ldc->flags |= IR3_INSTR_U;
   }

   ir3_split_dest(b, dst, ldc, 0, ncomp);""",
    """   static int ubo_subvec4_ldc_opt = -1;
   int ubo_opt = __atomic_load_n(&ubo_subvec4_ldc_opt, __ATOMIC_RELAXED);
   if (unlikely(ubo_opt < 0)) {
      const char *env = getenv("TU_UBO_SUBVEC4_LDC");
      ubo_opt = (env && strcmp(env, "1") == 0) ? 1 : 0;
      __atomic_store_n(&ubo_subvec4_ldc_opt, ubo_opt, __ATOMIC_RELAXED);
   }

   unsigned ncomp = intr->num_components;
   unsigned comp = nir_intrinsic_component(intr);
   bool use_shared = !intr->def.divergent && ctx->compiler->info->props.has_scalar_alu;
   bool widen_vec4 = ubo_opt &&
                     ctx->compiler->gen == 7 &&
                     ctx->so->type == MESA_SHADER_FRAGMENT &&
                     !use_shared &&
                     !nir_src_is_const(intr->src[1]) &&
                     intr->def.bit_size == 32 &&
                     (ncomp < 4 || comp != 0) &&
                     (comp + ncomp <= 4);

   struct ir3_instruction *offset =
      ir3_get_src_shared(ctx, &intr->src[1], use_shared)[0];
   struct ir3_instruction *idx =
      ir3_get_src_shared(ctx, &intr->src[0], use_shared)[0];
   struct ir3_instruction *ldc = ir3_LDC(b, idx, 0, offset, 0);
   ldc->dsts[0]->wrmask = widen_vec4 ? MASK(4) : MASK(ncomp);
   ldc->cat6.iim_val = widen_vec4 ? 4 : ncomp;
   ldc->cat6.d = widen_vec4 ? 0 : comp;
   ldc->cat6.type = utype_def(&intr->def);

   ir3_handle_bindless_cat6(ldc, intr->src[0]);
   if (ldc->flags & IR3_INSTR_B)
      ctx->so->bindless_ubo = true;
   ir3_handle_nonuniform(ldc, intr);

   if (use_shared) {
      ldc->dsts[0]->flags |= IR3_REG_SHARED;
      ldc->flags |= IR3_INSTR_U;
   }

   ir3_split_dest(b, dst, ldc, widen_vec4 ? comp : 0, ncomp);""",
    'Adreno 7xx divergent indirect sub-vec4 fragment UBO fix (TU_UBO_SUBVEC4_LDC)',
)
