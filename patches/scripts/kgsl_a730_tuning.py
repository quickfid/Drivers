from mesa_edit import replace

# 1. Context creation: add KGSL_CONTEXT_PWR_CONSTRAINT, high game priority (5), and VK context type, with safe fallback.
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''   struct kgsl_drawctxt_create req = {
      .flags = KGSL_CONTEXT_SAVE_GMEM |
              KGSL_CONTEXT_NO_GMEM_ALLOC |
              KGSL_CONTEXT_PREAMBLE,
   };

   int ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
   if (ret)
      return ret;''',
    '''   const uint32_t base_flags = KGSL_CONTEXT_SAVE_GMEM |
                               KGSL_CONTEXT_NO_GMEM_ALLOC |
                               KGSL_CONTEXT_PREAMBLE;
   struct kgsl_drawctxt_create req = {
      .flags = base_flags |
               KGSL_CONTEXT_PWR_CONSTRAINT |
               (5u << KGSL_CONTEXT_PRIORITY_SHIFT) |
               (KGSL_CONTEXT_TYPE_VK << KGSL_CONTEXT_TYPE_SHIFT),
   };

   int ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
   if (ret) {
      req.flags = base_flags | KGSL_CONTEXT_PWR_CONSTRAINT;
      ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
      if (ret) {
         req.flags = base_flags;
         ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
         if (ret)
            return ret;
      }
   }''',
    'KGSL context: enable PWR_CONSTRAINT, game priority (5), and VK type with fallback',
)

# 2. Zero-alloc thread-local submit slot in kgsl_submit_create / kgsl_submit_finish.
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''static void *
kgsl_submit_create(struct tu_device *device)
{
   return vk_zalloc(&device->vk.alloc, sizeof(struct tu_kgsl_queue_submit), 8,
                    VK_SYSTEM_ALLOCATION_SCOPE_DEVICE);
}

static void
kgsl_submit_finish(struct tu_device *device,
                   void *_submit)
{
   struct tu_kgsl_queue_submit *submit =
      static_cast<struct tu_kgsl_queue_submit *>(_submit);

   util_dynarray_fini(&submit->commands);
   util_dynarray_fini(&submit->ranges);
   util_dynarray_fini(&submit->bind_cmds);
   vk_free(&device->vk.alloc, submit);
}''',
    '''struct kgsl_submit_tls_slot {
   struct tu_kgsl_queue_submit submit {};
   bool in_use = false;

   ~kgsl_submit_tls_slot()
   {
      util_dynarray_fini(&submit.commands);
      util_dynarray_fini(&submit.ranges);
      util_dynarray_fini(&submit.bind_cmds);
   }
};

static thread_local kgsl_submit_tls_slot tls_kgsl_submit;

static void *
kgsl_submit_create(struct tu_device *device)
{
   if (!tls_kgsl_submit.in_use) {
      tls_kgsl_submit.in_use = true;
      struct tu_kgsl_queue_submit *s = &tls_kgsl_submit.submit;
      util_dynarray_clear(&s->commands);
      util_dynarray_clear(&s->ranges);
      util_dynarray_clear(&s->bind_cmds);
      s->cur_vma = NULL;
      s->cur_vma_range_start = 0;
      return s;
   }
   return vk_zalloc(&device->vk.alloc, sizeof(struct tu_kgsl_queue_submit), 8,
                    VK_SYSTEM_ALLOCATION_SCOPE_DEVICE);
}

static void
kgsl_submit_finish(struct tu_device *device,
                   void *_submit)
{
   struct tu_kgsl_queue_submit *submit =
      static_cast<struct tu_kgsl_queue_submit *>(_submit);

   if (submit == &tls_kgsl_submit.submit) {
      if (submit->commands.capacity > 65536)
         util_dynarray_fini(&submit->commands);
      if (submit->ranges.capacity > 65536)
         util_dynarray_fini(&submit->ranges);
      if (submit->bind_cmds.capacity > 65536)
         util_dynarray_fini(&submit->bind_cmds);
      tls_kgsl_submit.in_use = false;
      return;
   }

   util_dynarray_fini(&submit->commands);
   util_dynarray_fini(&submit->ranges);
   util_dynarray_fini(&submit->bind_cmds);
   vk_free(&device->vk.alloc, submit);
}''',
    'Zero-alloc thread-local submit slot in kgsl_submit_create/finish',
)

# 3. Also set KGSL_CMDBATCH_PWR_CONSTRAINT on normal IB submissions for gen7 host-DCVS kernels.
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''      struct kgsl_gpu_command req = {
         .flags = KGSL_CMDBATCH_SUBMIT_IB_LIST,''',
    '''      struct kgsl_gpu_command req = {
         .flags = KGSL_CMDBATCH_SUBMIT_IB_LIST | KGSL_CMDBATCH_PWR_CONSTRAINT,''',
    'Set KGSL_CMDBATCH_PWR_CONSTRAINT on GPU command batch submit',
)
