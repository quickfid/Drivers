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

# 2. Lock-free userspace retired timestamp cache per KGSL context_id (avoids redundant ioctls on fence/timeline polls).
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''static void
kgsl_submitqueue_close(struct tu_device *dev, struct tu_queue *queue)
{
   struct kgsl_drawctxt_destroy req = {
      .drawctxt_id = queue->msm_queue_id,
   };

   safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_DESTROY, &req);
}''',
    '''struct kgsl_retired_ts_entry {
   std::atomic<uint32_t> ctx_id { 0 };
   std::atomic<uint32_t> retired_ts { 0 };
   std::atomic<uint8_t> valid { 0 };
};

static kgsl_retired_ts_entry g_kgsl_retired_cache[16];

static inline bool
kgsl_ts_ge(uint32_t a, uint32_t b)
{
   return static_cast<int32_t>(a - b) >= 0;
}

static inline bool
kgsl_retired_cache_check(uint32_t ctx_id, uint32_t ts)
{
   auto &slot = g_kgsl_retired_cache[ctx_id & 15u];
   if (slot.valid.load(std::memory_order_acquire) &&
       slot.ctx_id.load(std::memory_order_relaxed) == ctx_id) {
      return kgsl_ts_ge(slot.retired_ts.load(std::memory_order_relaxed), ts);
   }
   return false;
}

static inline void
kgsl_retired_cache_update(uint32_t ctx_id, uint32_t ts)
{
   auto &slot = g_kgsl_retired_cache[ctx_id & 15u];
   uint32_t cur_ctx = slot.ctx_id.load(std::memory_order_relaxed);
   if (cur_ctx != ctx_id || !slot.valid.load(std::memory_order_relaxed)) {
      slot.valid.store(0, std::memory_order_relaxed);
      slot.ctx_id.store(ctx_id, std::memory_order_relaxed);
      slot.retired_ts.store(ts, std::memory_order_relaxed);
      slot.valid.store(1, std::memory_order_release);
      return;
   }
   uint32_t cur = slot.retired_ts.load(std::memory_order_relaxed);
   while (!kgsl_ts_ge(cur, ts)) {
      if (slot.retired_ts.compare_exchange_weak(cur, ts, std::memory_order_relaxed))
         break;
   }
}

static inline void
kgsl_retired_cache_invalidate(uint32_t ctx_id)
{
   auto &slot = g_kgsl_retired_cache[ctx_id & 15u];
   if (slot.ctx_id.load(std::memory_order_relaxed) == ctx_id)
      slot.valid.store(0, std::memory_order_release);
}

static void
kgsl_submitqueue_close(struct tu_device *dev, struct tu_queue *queue)
{
   kgsl_retired_cache_invalidate(queue->msm_queue_id);
   struct kgsl_drawctxt_destroy req = {
      .drawctxt_id = queue->msm_queue_id,
   };

   safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_DESTROY, &req);
}''',
    'Add lock-free userspace retired timestamp cache and invalidate on queue close',
)

replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''static VkResult
kgsl_poll_timestamp(struct tu_device *device, unsigned int context_id, unsigned int timestamp)
{
   struct kgsl_cmdstream_readtimestamp_ctxtid read = {
      .context_id = context_id,
      .type = KGSL_TIMESTAMP_RETIRED,
   };

   if (safe_ioctl(device->fd, IOCTL_KGSL_CMDSTREAM_READTIMESTAMP_CTXTID, &read))
      return vk_errorf(device, VK_ERROR_UNKNOWN, "KGSL timestamp read failed: context %u, timestamp %u, errno %d (%s)",
                       context_id, timestamp, errno, strerror(errno));

   return timestamp_cmp(read.timestamp, timestamp) ? VK_SUCCESS : VK_TIMEOUT;
}

/* safe_ioctl is not enough as restarted waits would not adjust the timeout
 * which could lead to waiting substantially longer than requested
 */
static VkResult
wait_timestamp_safe(struct tu_device *device, unsigned int context_id, unsigned int timestamp, uint64_t abs_timeout_ns)
{
   struct kgsl_device_waittimestamp_ctxtid wait = {
      .context_id = context_id,
      .timestamp = timestamp,
   };

   while (true) {
      int timeout_ms = get_relative_ms(abs_timeout_ns);
      if (timeout_ms == 0)
         return kgsl_poll_timestamp(device, context_id, timestamp);

      wait.timeout = timeout_ms;
      int ret = ioctl(device->fd, IOCTL_KGSL_DEVICE_WAITTIMESTAMP_CTXTID, &wait);
      if (ret == 0)
         return VK_SUCCESS;''',
    '''static VkResult
kgsl_poll_timestamp(struct tu_device *device, unsigned int context_id, unsigned int timestamp)
{
   if (kgsl_retired_cache_check(context_id, timestamp))
      return VK_SUCCESS;

   struct kgsl_cmdstream_readtimestamp_ctxtid read = {
      .context_id = context_id,
      .type = KGSL_TIMESTAMP_RETIRED,
   };

   if (safe_ioctl(device->fd, IOCTL_KGSL_CMDSTREAM_READTIMESTAMP_CTXTID, &read))
      return vk_errorf(device, VK_ERROR_UNKNOWN, "KGSL timestamp read failed: context %u, timestamp %u, errno %d (%s)",
                       context_id, timestamp, errno, strerror(errno));

   kgsl_retired_cache_update(context_id, read.timestamp);
   return timestamp_cmp(read.timestamp, timestamp) ? VK_SUCCESS : VK_TIMEOUT;
}

/* safe_ioctl is not enough as restarted waits would not adjust the timeout
 * which could lead to waiting substantially longer than requested
 */
static VkResult
wait_timestamp_safe(struct tu_device *device, unsigned int context_id, unsigned int timestamp, uint64_t abs_timeout_ns)
{
   if (kgsl_retired_cache_check(context_id, timestamp))
      return VK_SUCCESS;

   struct kgsl_device_waittimestamp_ctxtid wait = {
      .context_id = context_id,
      .timestamp = timestamp,
   };

   while (true) {
      int timeout_ms = get_relative_ms(abs_timeout_ns);
      if (timeout_ms == 0)
         return kgsl_poll_timestamp(device, context_id, timestamp);

      wait.timeout = timeout_ms;
      int ret = ioctl(device->fd, IOCTL_KGSL_DEVICE_WAITTIMESTAMP_CTXTID, &wait);
      if (ret == 0) {
         kgsl_retired_cache_update(context_id, timestamp);
         return VK_SUCCESS;
      }''',
    'Use lock-free userspace retired timestamp cache in kgsl_poll_timestamp and wait_timestamp_safe',
)

replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''   case KGSL_SYNCOBJ_STATE_TS: {
      return wait_timestamp_safe(device, s->queue->msm_queue_id, s->timestamp, abs_timeout_ns);
   }''',
    '''   case KGSL_SYNCOBJ_STATE_TS: {
      VkResult res = wait_timestamp_safe(device, s->queue->msm_queue_id, s->timestamp, abs_timeout_ns);
      if (res == VK_SUCCESS)
         s->state = KGSL_SYNCOBJ_STATE_SIGNALED;
      return res;
   }''',
    'Promote completed KGSL TS syncobj to SIGNALED to skip future waits',
)

# 3. Zero-alloc thread-local submit slot in kgsl_submit_create / kgsl_submit_finish.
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

# 4. Set KGSL_CMDBATCH_PWR_CONSTRAINT on GPU command batch submit.
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''      struct kgsl_gpu_command req = {
         .flags = KGSL_CMDBATCH_SUBMIT_IB_LIST,''',
    '''      struct kgsl_gpu_command req = {
         .flags = KGSL_CMDBATCH_SUBMIT_IB_LIST | KGSL_CMDBATCH_PWR_CONSTRAINT,''',
    'Set KGSL_CMDBATCH_PWR_CONSTRAINT on GPU command batch submit',
)
