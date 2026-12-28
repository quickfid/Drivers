from mesa_edit import replace

# 1. Start growable command streams (TU_CS_MODE_GROW) with at least 64 KiB (16384 dwords)
#    and align cs->initial_size with the same 64 KiB floor so tu/0003 does not free and
#    re-allocate the 64 KiB BO on every light partial command buffer reset, while still
#    releasing genuinely oversized BOs (> 64 KiB: 128 KiB, 256 KiB, 1 MiB, ...).
replace(
    'src/freedreno/vulkan/tu_cs.cc',
    '''   cs->initial_size = initial_size;
   cs->next_bo_size = initial_size;''',
    '''   uint32_t eff_size = (mode == TU_CS_MODE_GROW) ? MAX2(initial_size, 16384u) : initial_size;
   cs->initial_size = eff_size;
   cs->next_bo_size = eff_size;''',
    'Use 64 KiB minimum initial/reset floor for growable command streams',
)

# 2. Fast-path in kgsl_syncobj_merge() for 0 or 1 wait semaphore (~95% of Peanuts Native submits).
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''static VkResult
kgsl_syncobj_merge(struct tu_device *device,
                   const struct kgsl_syncobj **syncobjs,
                   uint32_t count,
                   struct kgsl_syncobj *out)
{
   struct kgsl_syncobj ret;''',
    '''static VkResult
kgsl_syncobj_merge(struct tu_device *device,
                   const struct kgsl_syncobj **syncobjs,
                   uint32_t count,
                   struct kgsl_syncobj *out)
{
   if (count == 0) {
      kgsl_syncobj_init(out, true);
      return VK_SUCCESS;
   }
   if (count == 1) {
      const struct kgsl_syncobj *sync = syncobjs[0];
      if (sync->state == KGSL_SYNCOBJ_STATE_SIGNALED) {
         kgsl_syncobj_init(out, true);
         return VK_SUCCESS;
      }
      if (sync->state == KGSL_SYNCOBJ_STATE_UNSIGNALED) {
         kgsl_syncobj_init(out, false);
         return VK_SUCCESS;
      }
      if (sync->state == KGSL_SYNCOBJ_STATE_TS) {
         *out = *sync;
         return VK_SUCCESS;
      }
   }

   struct kgsl_syncobj ret;''',
    'Add 0/1-semaphore fast-path to kgsl_syncobj_merge()',
)
