from mesa_edit import replace

# Fast-path in kgsl_syncobj_merge() for 0 or 1 wait semaphore (~95% of Peanuts Native submits).
# (Targeted 64 KiB initial cmd->cs/draw_cs and 32 KiB sub_cs sizing is handled cleanly in
#  tu_cpu_hotpath_a730.py without conflicting with tu/0003-tu-release-oversized-cs-bos-on-reset.patch.)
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
