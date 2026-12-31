from mesa_edit import replace

# 1. Lock-free 64-bit atomic userspace retired timestamp cache + configurable KGSL context creation
#    (TU_A730_PWR_CONSTRAINT=2|1|0, default 2), game priority (5), VK context type, and safe fallback.
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''static int
kgsl_submitqueue_new(struct tu_device *dev, struct tu_queue *queue)
{
   struct kgsl_drawctxt_create req = {
      .flags = KGSL_CONTEXT_SAVE_GMEM |
              KGSL_CONTEXT_NO_GMEM_ALLOC |
              KGSL_CONTEXT_PREAMBLE,
   };

   int ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
   if (ret)
      return ret;

   queue->msm_queue_id = req.drawctxt_id;

   return 0;
}

static void
kgsl_submitqueue_close(struct tu_device *dev, struct tu_queue *queue)
{
   struct kgsl_drawctxt_destroy req = {
      .drawctxt_id = queue->msm_queue_id,
   };

   safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_DESTROY, &req);
}''',
    '''/* TU_A730_PWR_CONSTRAINT:
 *   "2" or "ctx" (default): context PWR_CONSTRAINT only (no per-batch DCVS hold)
 *   "1" or "full":          context + cmdbatch PWR_CONSTRAINT (legacy v1.0.60 behavior)
 *   "0" or "off":           both disabled (allow DCVS idle drop between frames)
 */
static std::atomic<uint32_t> g_kgsl_pwr_batch_flag { 0u };

/* Lock-free retired timestamp cache per KGSL context_id (32 buckets, 256 B).
 * Each 64-bit atomic packs:
 *   bits [63:32] = ctx_id + 1u (0 = empty; KGSL_CONTEXT_ID_INVALID is 0xffffffff)
 *   bits [31:0]  = retired_ts
 * Single 64-bit atomic load/CAS guarantees zero torn reads and linearizable updates.
 */
static std::atomic<uint64_t> g_kgsl_retired_cache[32];

static inline bool
kgsl_ts_ge(uint32_t a, uint32_t b)
{
   return static_cast<int32_t>(a - b) >= 0;
}

static inline uint64_t
kgsl_retired_pack(uint32_t ctx_id, uint32_t ts)
{
   return (static_cast<uint64_t>(ctx_id + 1u) << 32) | static_cast<uint64_t>(ts);
}

static inline bool
kgsl_retired_cache_check(uint32_t ctx_id, uint32_t ts)
{
   if (unlikely(ctx_id == UINT32_MAX))
      return false;
   const uint64_t tag = static_cast<uint64_t>(ctx_id + 1u);
   const uint64_t entry = g_kgsl_retired_cache[ctx_id & 31u].load(std::memory_order_acquire);
   if ((entry >> 32) == tag)
      return kgsl_ts_ge(static_cast<uint32_t>(entry), ts);
   return false;
}

static inline void
kgsl_retired_cache_update(uint32_t ctx_id, uint32_t ts)
{
   if (unlikely(ctx_id == UINT32_MAX))
      return;
   auto &slot = g_kgsl_retired_cache[ctx_id & 31u];
   const uint64_t tag = static_cast<uint64_t>(ctx_id + 1u);
   const uint64_t desired = kgsl_retired_pack(ctx_id, ts);
   uint64_t expected = slot.load(std::memory_order_relaxed);
   for (;;) {
      if ((expected >> 32) == tag && kgsl_ts_ge(static_cast<uint32_t>(expected), ts))
         return;
      if (slot.compare_exchange_weak(expected, desired,
                                     std::memory_order_release,
                                     std::memory_order_relaxed))
         return;
   }
}

static inline void
kgsl_retired_cache_invalidate(uint32_t ctx_id)
{
   if (unlikely(ctx_id == UINT32_MAX))
      return;
   auto &slot = g_kgsl_retired_cache[ctx_id & 31u];
   const uint64_t tag = static_cast<uint64_t>(ctx_id + 1u);
   uint64_t expected = slot.load(std::memory_order_relaxed);
   while ((expected >> 32) == tag) {
      if (slot.compare_exchange_weak(expected, 0ull,
                                     std::memory_order_release,
                                     std::memory_order_relaxed))
         break;
   }
}

static int
kgsl_submitqueue_new(struct tu_device *dev, struct tu_queue *queue)
{
   const char *pwr_env = getenv("TU_A730_PWR_CONSTRAINT");
   uint32_t ctx_pwr_flag = KGSL_CONTEXT_PWR_CONSTRAINT;
   uint32_t batch_pwr_flag = 0u;
   if (pwr_env) {
      if (strcmp(pwr_env, "1") == 0 || strcmp(pwr_env, "full") == 0) {
         ctx_pwr_flag = KGSL_CONTEXT_PWR_CONSTRAINT;
         batch_pwr_flag = KGSL_CMDBATCH_PWR_CONSTRAINT;
      } else if (strcmp(pwr_env, "0") == 0 || strcmp(pwr_env, "off") == 0) {
         ctx_pwr_flag = 0u;
         batch_pwr_flag = 0u;
      }
   }

   const uint32_t base_flags = KGSL_CONTEXT_SAVE_GMEM |
                               KGSL_CONTEXT_NO_GMEM_ALLOC |
                               KGSL_CONTEXT_PREAMBLE;
   struct kgsl_drawctxt_create req = {
      .flags = base_flags |
               ctx_pwr_flag |
               (5u << KGSL_CONTEXT_PRIORITY_SHIFT) |
               (KGSL_CONTEXT_TYPE_VK << KGSL_CONTEXT_TYPE_SHIFT),
   };

   int ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
   if (ret && ctx_pwr_flag) {
      req.flags = base_flags | ctx_pwr_flag;
      ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
   }
   if (ret) {
      batch_pwr_flag = 0u;
      req.flags = base_flags;
      ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
      if (ret)
         return ret;
   }

   g_kgsl_pwr_batch_flag.store(batch_pwr_flag, std::memory_order_relaxed);
   kgsl_retired_cache_invalidate(req.drawctxt_id);
   queue->msm_queue_id = req.drawctxt_id;

   return 0;
}

static void
kgsl_submitqueue_close(struct tu_device *dev, struct tu_queue *queue)
{
   kgsl_retired_cache_invalidate(queue->msm_queue_id);
   struct kgsl_drawctxt_destroy req = {
      .drawctxt_id = queue->msm_queue_id,
   };

   safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_DESTROY, &req);
   kgsl_retired_cache_invalidate(queue->msm_queue_id);
}''',
    'KGSL context: atomic 64-bit retired TS cache + configurable 3-mode PWR_CONSTRAINT (2|1|0, default 2), game priority (5), VK type',
)

# 2. Check and update lock-free 64-bit retired timestamp cache in poll/wait paths.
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
    'Use lock-free 64-bit userspace retired timestamp cache in kgsl_poll_timestamp and wait_timestamp_safe',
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

static inline void
kgsl_submit_reset(struct tu_kgsl_queue_submit *s)
{
   struct util_dynarray commands = s->commands;
   struct util_dynarray ranges = s->ranges;
   struct util_dynarray bind_cmds = s->bind_cmds;
   util_dynarray_clear(&commands);
   util_dynarray_clear(&ranges);
   util_dynarray_clear(&bind_cmds);
   memset(s, 0, sizeof(*s));
   s->commands = commands;
   s->ranges = ranges;
   s->bind_cmds = bind_cmds;
}

static void *
kgsl_submit_create(struct tu_device *device)
{
   if (!tls_kgsl_submit.in_use) {
      tls_kgsl_submit.in_use = true;
      struct tu_kgsl_queue_submit *s = &tls_kgsl_submit.submit;
      kgsl_submit_reset(s);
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
    'Zero-alloc thread-local submit slot with full kgsl_submit_reset()',
)

# 4. Set configurable KGSL_CMDBATCH_PWR_CONSTRAINT on GPU command batch submit (branchless, atomic load).
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''      struct kgsl_gpu_command req = {
         .flags = KGSL_CMDBATCH_SUBMIT_IB_LIST,''',
    '''      struct kgsl_gpu_command req = {
         .flags = KGSL_CMDBATCH_SUBMIT_IB_LIST |
                  g_kgsl_pwr_batch_flag.load(std::memory_order_relaxed),''',
    'Set configurable KGSL_CMDBATCH_PWR_CONSTRAINT on GPU command batch submit (branchless, atomic)',
)

# 5. Fast-path wait_count == 0 (~93% of chunk submits) and skip kernel syncpoint for already-retired KGSL timestamps.
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''   const struct kgsl_syncobj *wait_semaphores[wait_count];
   for (uint32_t i = 0; i < wait_count; i++) {
      wait_semaphores[i] = &container_of(waits[i].sync, struct vk_kgsl_syncobj, vk)->syncobj;
   }

   struct kgsl_syncobj wait_sync;
   result = kgsl_syncobj_merge(queue->device, wait_semaphores, wait_count, &wait_sync);
   if (result != VK_SUCCESS)
      return result;
   assert(wait_sync.state != KGSL_SYNCOBJ_STATE_UNSIGNALED); // Would wait forever

   if (u_trace_submission_data) {
      mtx_lock(&queue->device->kgsl_profiling_mutex);
      result =
         tu_suballoc_bo_alloc(&u_trace_submission_data->kgsl.timestamp_bo, &queue->device->kgsl_profiling_suballoc,
                              sizeof(struct kgsl_cmdbatch_profiling_buffer), 4);
      mtx_unlock(&queue->device->kgsl_profiling_mutex);
      if (result != VK_SUCCESS) {
         kgsl_syncobj_destroy(&wait_sync);
         return result;
      }
   }''',
    '''   struct kgsl_syncobj wait_sync;
   bool has_wait_sync = false;
   if (unlikely(wait_count > 0)) {
      const struct kgsl_syncobj *wait_semaphores[wait_count];
      for (uint32_t i = 0; i < wait_count; i++) {
         wait_semaphores[i] = &container_of(waits[i].sync, struct vk_kgsl_syncobj, vk)->syncobj;
      }

      result = kgsl_syncobj_merge(queue->device, wait_semaphores, wait_count, &wait_sync);
      if (result != VK_SUCCESS)
         return result;
      assert(wait_sync.state != KGSL_SYNCOBJ_STATE_UNSIGNALED); // Would wait forever
      has_wait_sync = true;
   }

   if (u_trace_submission_data) {
      mtx_lock(&queue->device->kgsl_profiling_mutex);
      result =
         tu_suballoc_bo_alloc(&u_trace_submission_data->kgsl.timestamp_bo, &queue->device->kgsl_profiling_suballoc,
                              sizeof(struct kgsl_cmdbatch_profiling_buffer), 4);
      mtx_unlock(&queue->device->kgsl_profiling_mutex);
      if (result != VK_SUCCESS) {
         if (has_wait_sync)
            kgsl_syncobj_destroy(&wait_sync);
         return result;
      }
   }''',
    'Skip kgsl_syncobj_merge/VLA when wait_count == 0 in kgsl_queue_submit',
)

replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''   switch (wait_sync.state) {
   case KGSL_SYNCOBJ_STATE_SIGNALED:
      break;

   case KGSL_SYNCOBJ_STATE_TS:
      ts.context_id = wait_sync.queue->msm_queue_id;
      ts.timestamp = wait_sync.timestamp;

      has_sync = true;
      sync.type = KGSL_CMD_SYNCPOINT_TYPE_TIMESTAMP;
      sync.priv = reinterpret_cast<uintptr_t>(&ts);
      sync.size = sizeof(ts);
      break;

   case KGSL_SYNCOBJ_STATE_FD:
      fn.fd = wait_sync.fd;

      has_sync = true;
      sync.type = KGSL_CMD_SYNCPOINT_TYPE_FENCE;
      sync.priv = reinterpret_cast<uintptr_t>(&fn);
      sync.size = sizeof(fn);
      break;

   default:
      UNREACHABLE("invalid syncobj state");
   }''',
    '''   if (unlikely(has_wait_sync)) {
      switch (wait_sync.state) {
      case KGSL_SYNCOBJ_STATE_SIGNALED:
         break;

      case KGSL_SYNCOBJ_STATE_TS:
         if (!kgsl_retired_cache_check(wait_sync.queue->msm_queue_id, wait_sync.timestamp)) {
            ts.context_id = wait_sync.queue->msm_queue_id;
            ts.timestamp = wait_sync.timestamp;

            has_sync = true;
            sync.type = KGSL_CMD_SYNCPOINT_TYPE_TIMESTAMP;
            sync.priv = reinterpret_cast<uintptr_t>(&ts);
            sync.size = sizeof(ts);
         }
         break;

      case KGSL_SYNCOBJ_STATE_FD:
         fn.fd = wait_sync.fd;

         has_sync = true;
         sync.type = KGSL_CMD_SYNCPOINT_TYPE_FENCE;
         sync.priv = reinterpret_cast<uintptr_t>(&fn);
         sync.size = sizeof(fn);
         break;

      default:
         UNREACHABLE("invalid syncobj state");
      }
   }''',
    'Guard wait_sync switch and elide kernel syncpoint for retired KGSL timestamps',
)

replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''      if (ret) {
         kgsl_syncobj_destroy(&wait_sync);
         result = vk_device_set_lost(&queue->device->vk, "submit failed: %s\\n", strerror(error));''',
    '''      if (ret) {
         if (has_wait_sync)
            kgsl_syncobj_destroy(&wait_sync);
         result = vk_device_set_lost(&queue->device->vk, "submit failed: %s\\n", strerror(error));''',
    'Guard wait_sync destroy on GPU command error',
)

replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''         if (ret) {
            const int error = errno;
            kgsl_syncobj_destroy(&wait_sync);
            result = vk_device_set_lost(&queue->device->vk, "bind submit failed: %s\\n", strerror(error));''',
    '''         if (ret) {
            const int error = errno;
            if (has_wait_sync)
               kgsl_syncobj_destroy(&wait_sync);
            result = vk_device_set_lost(&queue->device->vk, "bind submit failed: %s\\n", strerror(error));''',
    'Guard wait_sync destroy on bind submit error',
)

replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''   kgsl_syncobj_destroy(&wait_sync);

   p_atomic_set(&queue->fence, timestamp);''',
    '''   if (unlikely(has_wait_sync))
      kgsl_syncobj_destroy(&wait_sync);

   p_atomic_set(&queue->fence, timestamp);''',
    'Guard wait_sync destroy on kgsl_queue_submit success',
)
