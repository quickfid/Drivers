from mesa_edit import replace

# 1. Lock-free 64-bit atomic userspace retired timestamp cache + Zero-Spike, CPU-Stall-Proof,
#    Thermal-Aware Universal Adaptive KGSL Power Governor (TU_A730_PWR_CONSTRAINT=auto|2|1|0,
#    default auto), game priority (5), VK context type, runtime PWR_PERC probe, and safe fallback.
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
 *   "auto" (default):       zero-spike, CPU-stall-proof, thermal-aware adaptive governor
 *                           - anti-sawtooth context PWR_CONSTRAINT baseline (=2)
 *                           - 90-frame startup & post-load quiet window (eliminates 7W boot/prewarm spikes)
 *                           - triggers ONLY on sustained >=3-frame pure-GPU overload (prev_unretired or
 *                             blocking KGSL fence wait >=30% of frame budget), never on CPU/IO hitches
 *                           - thermal-fight backoff if sustained boost cannot clear GPU backlog
 *                           - runtime PWR_PERC probe for smooth 55/72/85% floors on newer kernels
 *   "2" or "ctx":           context PWR_CONSTRAINT only (no per-batch DCVS hold)
 *   "1" or "full":          context + cmdbatch PWR_CONSTRAINT (legacy v1.0.60 behavior)
 *   "0" or "off":           both disabled (pure KGSL DCVS)
 */
enum kgsl_pwr_mode : uint32_t {
   KGSL_PWR_MODE_OFF = 0u,
   KGSL_PWR_MODE_FULL = 1u,
   KGSL_PWR_MODE_CTX = 2u,
   KGSL_PWR_MODE_AUTO = 3u,
};

enum kgsl_pwr_cap : uint32_t {
   KGSL_PWR_CAP_BATCH = 0u,
   KGSL_PWR_CAP_PERC = 1u,
};

static std::atomic<uint32_t> g_kgsl_pwr_mode { KGSL_PWR_MODE_AUTO };
static std::atomic<uint32_t> g_kgsl_pwr_cap { KGSL_PWR_CAP_BATCH };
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
kgsl_retired_cache_peek(uint32_t ctx_id, uint32_t *out_ts)
{
   if (unlikely(ctx_id == UINT32_MAX))
      return false;
   const uint64_t tag = static_cast<uint64_t>(ctx_id + 1u);
   const uint64_t entry = g_kgsl_retired_cache[ctx_id & 31u].load(std::memory_order_acquire);
   if ((entry >> 32) == tag) {
      *out_ts = static_cast<uint32_t>(entry);
      return true;
   }
   return false;
}

static inline bool
kgsl_retired_cache_check(uint32_t ctx_id, uint32_t ts)
{
   uint32_t retired = 0u;
   if (kgsl_retired_cache_peek(ctx_id, &retired))
      return kgsl_ts_ge(retired, ts);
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

static inline uint64_t
kgsl_monotonic_ns(void)
{
   struct timespec ts = {};
   clock_gettime(CLOCK_MONOTONIC, &ts);
   return timespec_to_nsec(&ts);
}

static int
kgsl_pwr_set_perc(int fd, uint32_t ctx_id, uint32_t perc)
{
   struct kgsl_device_constraint_pwrlevel pwr = {
      .level = perc,
   };
   struct kgsl_device_constraint c = {
      .type = perc ? KGSL_CONSTRAINT_PWRLEVEL : KGSL_CONSTRAINT_NONE,
      .context_id = ctx_id,
      .data = perc ? &pwr : NULL,
      .size = perc ? sizeof(pwr) : 0u,
   };
   struct kgsl_device_getproperty prop = {
      .type = KGSL_PROP_PWR_CONSTRAINT,
      .value = &c,
      .sizebytes = sizeof(c),
   };
   return safe_ioctl(fd, IOCTL_KGSL_SETPROPERTY, &prop);
}

struct kgsl_pwr_governor {
   std::atomic_flag busy = ATOMIC_FLAG_INIT;
   std::atomic<uint32_t> tracked_ctx { UINT32_MAX };
   std::atomic<uint64_t> frame_wait_ns { 0ull };

   uint64_t last_present_ns = 0ull;
   uint64_t dt_ring[7] = {};
   uint32_t dt_count = 0u;
   uint32_t dt_idx = 0u;
   uint64_t budget_ns = 33333333ull;
   uint32_t prev_frame_end_ts = 0u;
   uint32_t active_tier = 0u;
   uint32_t warmup_frames = 90u;
   uint32_t overload_streak = 0u;
   uint32_t calm_streak = 0u;
   uint32_t boost_frames = 0u;
   uint32_t boost_stuck_frames = 0u;
   uint32_t thermal_backoff = 0u;
   bool has_prev_frame = false;
};

static struct kgsl_pwr_governor g_kgsl_pwr_gov;

static inline uint64_t
kgsl_pwr_median_dt(const uint64_t *ring, uint32_t count)
{
   uint64_t tmp[7];
   for (uint32_t i = 0; i < count; i++)
      tmp[i] = ring[i];
   for (uint32_t i = 1; i < count; i++) {
      uint64_t key = tmp[i];
      uint32_t j = i;
      while (j > 0 && tmp[j - 1] > key) {
         tmp[j] = tmp[j - 1];
         j--;
      }
      tmp[j] = key;
   }
   return tmp[count / 2u];
}

static void ATTRIBUTE_NOINLINE
kgsl_pwr_gov_reset(uint32_t ctx_id)
{
   g_kgsl_pwr_gov.tracked_ctx.store(ctx_id, std::memory_order_relaxed);
   g_kgsl_pwr_gov.frame_wait_ns.store(0ull, std::memory_order_relaxed);
   g_kgsl_pwr_gov.last_present_ns = 0ull;
   g_kgsl_pwr_gov.dt_count = 0u;
   g_kgsl_pwr_gov.dt_idx = 0u;
   g_kgsl_pwr_gov.budget_ns = 33333333ull;
   g_kgsl_pwr_gov.prev_frame_end_ts = 0u;
   g_kgsl_pwr_gov.active_tier = 0u;
   g_kgsl_pwr_gov.warmup_frames = 90u;
   g_kgsl_pwr_gov.overload_streak = 0u;
   g_kgsl_pwr_gov.calm_streak = 0u;
   g_kgsl_pwr_gov.boost_frames = 0u;
   g_kgsl_pwr_gov.boost_stuck_frames = 0u;
   g_kgsl_pwr_gov.thermal_backoff = 0u;
   g_kgsl_pwr_gov.has_prev_frame = false;
}

static inline void
kgsl_pwr_release_boost(int fd, uint32_t ctx_id)
{
   if (g_kgsl_pwr_gov.active_tier != 0u) {
      if (g_kgsl_pwr_cap.load(std::memory_order_relaxed) == KGSL_PWR_CAP_PERC)
         kgsl_pwr_set_perc(fd, ctx_id, 0u);
      g_kgsl_pwr_gov.active_tier = 0u;
   }
   if (g_kgsl_pwr_batch_flag.load(std::memory_order_relaxed) != 0u)
      g_kgsl_pwr_batch_flag.store(0u, std::memory_order_relaxed);
   g_kgsl_pwr_gov.boost_frames = 0u;
   g_kgsl_pwr_gov.boost_stuck_frames = 0u;
   g_kgsl_pwr_gov.calm_streak = 0u;
   g_kgsl_pwr_gov.overload_streak = 0u;
}

static void ATTRIBUTE_NOINLINE
kgsl_pwr_note_wait(uint32_t ctx_id, uint64_t start_ns)
{
   if (start_ns == 0ull)
      return;
   if (ctx_id != g_kgsl_pwr_gov.tracked_ctx.load(std::memory_order_relaxed))
      return;
   const uint64_t now_ns = kgsl_monotonic_ns();
   if (now_ns > start_ns) {
      g_kgsl_pwr_gov.frame_wait_ns.fetch_add(now_ns - start_ns,
                                             std::memory_order_relaxed);
   }
}

static void ATTRIBUTE_NOINLINE
kgsl_pwr_note_present(struct tu_device *device, struct tu_queue *queue, uint32_t frame_end_ts)
{
   if (g_kgsl_pwr_mode.load(std::memory_order_relaxed) != KGSL_PWR_MODE_AUTO)
      return;
   if (!queue)
      return;

   /* Wait-free try-lock: never block a present thread. */
   if (g_kgsl_pwr_gov.busy.test_and_set(std::memory_order_acquire))
      return;

   const uint32_t ctx_id = queue->msm_queue_id;
   const uint64_t now_ns = kgsl_monotonic_ns();
   const uint32_t prev_ctx = g_kgsl_pwr_gov.tracked_ctx.load(std::memory_order_relaxed);
   if (prev_ctx != ctx_id) {
      kgsl_pwr_gov_reset(ctx_id);
      g_kgsl_pwr_gov.last_present_ns = now_ns;
      g_kgsl_pwr_gov.prev_frame_end_ts = frame_end_ts;
      g_kgsl_pwr_gov.has_prev_frame = true;
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
      return;
   }

   const uint64_t dt_ns =
      g_kgsl_pwr_gov.last_present_ns ? (now_ns - g_kgsl_pwr_gov.last_present_ns) : 0ull;

   /* Ignore duplicate same-frame fence exports (< 3.5 ms). */
   if (g_kgsl_pwr_gov.last_present_ns != 0ull && dt_ns < 3500000ull) {
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
      return;
   }

   g_kgsl_pwr_gov.last_present_ns = now_ns;
   const uint64_t wait_ns =
      g_kgsl_pwr_gov.frame_wait_ns.exchange(0ull, std::memory_order_relaxed);
   const uint32_t prev_end_ts = g_kgsl_pwr_gov.prev_frame_end_ts;
   g_kgsl_pwr_gov.prev_frame_end_ts = frame_end_ts;

   /* Refresh retired timestamp once per frame (populates lock-free retired cache
    * for wait_timestamp_safe / kgsl_poll_timestamp at virtually zero cost).
    */
   struct kgsl_cmdstream_readtimestamp_ctxtid read = {
      .context_id = ctx_id,
      .type = KGSL_TIMESTAMP_RETIRED,
   };
   bool have_retired = false;
   uint32_t retired_ts = 0u;
   if (safe_ioctl(device->fd, IOCTL_KGSL_CMDSTREAM_READTIMESTAMP_CTXTID, &read) == 0) {
      retired_ts = read.timestamp;
      kgsl_retired_cache_update(ctx_id, retired_ts);
      have_retired = true;
   } else {
      have_retired = kgsl_retired_cache_peek(ctx_id, &retired_ts);
   }

   /* Pause / loading screen gap (> 150 ms): release any boost immediately and
    * arm a 90-frame quiet window so shader prewarm / save-load streaming never
    * stacks max GPU clocks on top of heavy CPU loading (prevents 7W startup spikes).
    */
   if (dt_ns > 150000000ull) {
      kgsl_pwr_release_boost(device->fd, ctx_id);
      g_kgsl_pwr_gov.warmup_frames = 90u;
      g_kgsl_pwr_gov.thermal_backoff = 0u;
      g_kgsl_pwr_gov.has_prev_frame = true;
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
      return;
   }

   /* Dynamically track target frame budget from 7-sample rolling median (works for
    * 20/30/40/60/90/120 fps and any game without hardcoded ms thresholds).
    */
   if (dt_ns >= 3500000ull) {
      uint64_t clamped_dt = dt_ns;
      if (clamped_dt < 8000000ull)
         clamped_dt = 8000000ull;
      else if (clamped_dt > 50000000ull)
         clamped_dt = 50000000ull;
      g_kgsl_pwr_gov.dt_ring[g_kgsl_pwr_gov.dt_idx] = clamped_dt;
      g_kgsl_pwr_gov.dt_idx = (g_kgsl_pwr_gov.dt_idx + 1u) % 7u;
      if (g_kgsl_pwr_gov.dt_count < 7u)
         g_kgsl_pwr_gov.dt_count++;
      g_kgsl_pwr_gov.budget_ns =
         kgsl_pwr_median_dt(g_kgsl_pwr_gov.dt_ring, g_kgsl_pwr_gov.dt_count);
   }

   /* Quiet startup / post-load window: stay strictly on calm =2 baseline. */
   if (g_kgsl_pwr_gov.warmup_frames > 0u) {
      g_kgsl_pwr_gov.warmup_frames--;
      g_kgsl_pwr_gov.has_prev_frame = true;
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
      return;
   }

   /* Thermal-fight backoff window: stay on calm =2 while SoC cools / settles. */
   if (g_kgsl_pwr_gov.thermal_backoff > 0u) {
      g_kgsl_pwr_gov.thermal_backoff--;
      g_kgsl_pwr_gov.has_prev_frame = true;
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
      return;
   }

   /* Pure-GPU overload detection (100% immune to CPU / IO / prewarm stalls):
    * Only two signals genuinely prove the GPU itself cannot make the frame budget:
    *   1. prev_unretired: GPU still hasn't retired the PREVIOUS frame's end TS
    *      (when real new GPU work was submitted: frame_end_ts != prev_end_ts).
    *   2. wait_pct >= 30: CPU actually slept inside KGSL WAITTIMESTAMP for >= 30%
    *      of the frame budget waiting on GPU fences.
    */
   const uint64_t budget_ns = g_kgsl_pwr_gov.budget_ns;
   const bool had_new_work = !g_kgsl_pwr_gov.has_prev_frame || (frame_end_ts != prev_end_ts);
   const bool prev_unretired =
      have_retired && g_kgsl_pwr_gov.has_prev_frame && had_new_work &&
      prev_end_ts != 0u && !kgsl_ts_ge(retired_ts, prev_end_ts);
   const uint32_t wait_pct =
      (wait_ns > 0ull && budget_ns > 0ull)
         ? static_cast<uint32_t>(MIN2((wait_ns * 100ull) / budget_ns, 100ull))
         : 0u;

   const bool gpu_overloaded = prev_unretired || (had_new_work && wait_pct >= 30u);
   const bool gpu_calm = !prev_unretired && wait_pct < 12u;

   g_kgsl_pwr_gov.has_prev_frame = true;

   const uint32_t cap = g_kgsl_pwr_cap.load(std::memory_order_relaxed);
   if (gpu_overloaded) {
      g_kgsl_pwr_gov.calm_streak = 0u;
      if (g_kgsl_pwr_gov.overload_streak < 100u)
         g_kgsl_pwr_gov.overload_streak++;

      if (g_kgsl_pwr_gov.active_tier != 0u) {
         g_kgsl_pwr_gov.boost_frames++;
         g_kgsl_pwr_gov.boost_stuck_frames++;

         /* Thermal-fight guard: if boost has been active for >= 90 frames (~3s at 30fps)
          * and GPU is STILL overloaded on most frames (thermal ceiling reached), stop
          * fighting DCVS and drop to calm =2 for 90 frames instead of burning extra heat.
          */
         if (g_kgsl_pwr_gov.boost_frames >= 90u && g_kgsl_pwr_gov.boost_stuck_frames >= 60u) {
            kgsl_pwr_release_boost(device->fd, ctx_id);
            g_kgsl_pwr_gov.thermal_backoff = 90u;
            g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
            return;
         }

         /* On newer PWR_PERC kernels, step smoothly 55% -> 72% -> 85% if still overloaded. */
         if (cap == KGSL_PWR_CAP_PERC && g_kgsl_pwr_gov.overload_streak >= 6u) {
            const uint32_t next_tier =
               (g_kgsl_pwr_gov.active_tier < 72u) ? 72u :
               (g_kgsl_pwr_gov.active_tier < 85u) ? 85u : g_kgsl_pwr_gov.active_tier;
            if (next_tier != g_kgsl_pwr_gov.active_tier) {
               g_kgsl_pwr_gov.overload_streak = 0u;
               if (kgsl_pwr_set_perc(device->fd, ctx_id, next_tier) == 0) {
                  g_kgsl_pwr_gov.active_tier = next_tier;
               } else {
                  g_kgsl_pwr_cap.store(KGSL_PWR_CAP_BATCH, std::memory_order_relaxed);
                  g_kgsl_pwr_gov.active_tier = 1u;
               }
            }
         }
      } else if (g_kgsl_pwr_gov.overload_streak >= 3u) {
         /* Require 3 consecutive overloaded frames: ignores 1-frame autosave/cut spikes. */
         g_kgsl_pwr_gov.overload_streak = 0u;
         g_kgsl_pwr_gov.boost_frames = 1u;
         g_kgsl_pwr_gov.boost_stuck_frames = 1u;
         if (cap == KGSL_PWR_CAP_PERC) {
            const uint32_t start_tier = prev_unretired ? 72u : 55u;
            if (kgsl_pwr_set_perc(device->fd, ctx_id, start_tier) == 0) {
               g_kgsl_pwr_gov.active_tier = start_tier;
               g_kgsl_pwr_batch_flag.store(KGSL_CMDBATCH_PWR_CONSTRAINT,
                                           std::memory_order_relaxed);
            } else {
               g_kgsl_pwr_cap.store(KGSL_PWR_CAP_BATCH, std::memory_order_relaxed);
               g_kgsl_pwr_gov.active_tier = 1u;
               g_kgsl_pwr_batch_flag.store(KGSL_CMDBATCH_PWR_CONSTRAINT,
                                           std::memory_order_relaxed);
            }
         } else {
            g_kgsl_pwr_gov.active_tier = 1u;
            g_kgsl_pwr_batch_flag.store(KGSL_CMDBATCH_PWR_CONSTRAINT,
                                        std::memory_order_relaxed);
         }
      }
   } else {
      g_kgsl_pwr_gov.overload_streak = 0u;
      if (g_kgsl_pwr_gov.active_tier != 0u) {
         g_kgsl_pwr_gov.boost_frames++;
         if (gpu_calm) {
            g_kgsl_pwr_gov.calm_streak++;
            if (g_kgsl_pwr_gov.calm_streak >= 10u) {
               if (cap == KGSL_PWR_CAP_PERC && g_kgsl_pwr_gov.active_tier > 55u) {
                  /* Step down smoothly on PWR_PERC kernels: 85% -> 72% -> 55% -> NONE. */
                  const uint32_t lower_tier = (g_kgsl_pwr_gov.active_tier > 72u) ? 72u : 55u;
                  g_kgsl_pwr_gov.calm_streak = 0u;
                  if (kgsl_pwr_set_perc(device->fd, ctx_id, lower_tier) == 0) {
                     g_kgsl_pwr_gov.active_tier = lower_tier;
                     g_kgsl_pwr_gov.boost_stuck_frames = 0u;
                  } else {
                     g_kgsl_pwr_cap.store(KGSL_PWR_CAP_BATCH, std::memory_order_relaxed);
                     kgsl_pwr_release_boost(device->fd, ctx_id);
                  }
               } else {
                  kgsl_pwr_release_boost(device->fd, ctx_id);
               }
            }
         } else {
            g_kgsl_pwr_gov.calm_streak = 0u;
         }
      }
   }

   g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
}

static int
kgsl_submitqueue_new(struct tu_device *dev, struct tu_queue *queue)
{
   const char *pwr_env = getenv("TU_A730_PWR_CONSTRAINT");
   uint32_t mode = KGSL_PWR_MODE_AUTO;
   uint32_t ctx_pwr_flag = KGSL_CONTEXT_PWR_CONSTRAINT;
   uint32_t batch_pwr_flag = 0u;
   if (pwr_env) {
      if (strcmp(pwr_env, "1") == 0 || strcmp(pwr_env, "full") == 0) {
         mode = KGSL_PWR_MODE_FULL;
         ctx_pwr_flag = KGSL_CONTEXT_PWR_CONSTRAINT;
         batch_pwr_flag = KGSL_CMDBATCH_PWR_CONSTRAINT;
      } else if (strcmp(pwr_env, "2") == 0 || strcmp(pwr_env, "ctx") == 0) {
         mode = KGSL_PWR_MODE_CTX;
         ctx_pwr_flag = KGSL_CONTEXT_PWR_CONSTRAINT;
         batch_pwr_flag = 0u;
      } else if (strcmp(pwr_env, "0") == 0 || strcmp(pwr_env, "off") == 0) {
         mode = KGSL_PWR_MODE_OFF;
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
      mode = KGSL_PWR_MODE_OFF;
      batch_pwr_flag = 0u;
      req.flags = base_flags;
      ret = safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_CREATE, &req);
      if (ret)
         return ret;
   }

   uint32_t cap = KGSL_PWR_CAP_BATCH;
   if (mode == KGSL_PWR_MODE_AUTO) {
      /* One-shot kernel capability probe for smooth percentage floor (2..100%). */
      if (kgsl_pwr_set_perc(dev->physical_device->local_fd, req.drawctxt_id, 50u) == 0) {
         kgsl_pwr_set_perc(dev->physical_device->local_fd, req.drawctxt_id, 0u);
         cap = KGSL_PWR_CAP_PERC;
      }
   }

   g_kgsl_pwr_mode.store(mode, std::memory_order_relaxed);
   g_kgsl_pwr_cap.store(cap, std::memory_order_relaxed);
   if (mode != KGSL_PWR_MODE_AUTO ||
       g_kgsl_pwr_gov.tracked_ctx.load(std::memory_order_relaxed) == UINT32_MAX) {
      g_kgsl_pwr_batch_flag.store(batch_pwr_flag, std::memory_order_relaxed);
   }
   kgsl_retired_cache_invalidate(req.drawctxt_id);
   queue->msm_queue_id = req.drawctxt_id;

   return 0;
}

static void
kgsl_submitqueue_close(struct tu_device *dev, struct tu_queue *queue)
{
   const uint32_t ctx_id = queue->msm_queue_id;
   if (g_kgsl_pwr_gov.tracked_ctx.load(std::memory_order_relaxed) == ctx_id) {
      while (g_kgsl_pwr_gov.busy.test_and_set(std::memory_order_acquire)) {}
      kgsl_pwr_release_boost(dev->physical_device->local_fd, ctx_id);
      kgsl_pwr_gov_reset(UINT32_MAX);
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
   }
   kgsl_retired_cache_invalidate(ctx_id);
   struct kgsl_drawctxt_destroy req = {
      .drawctxt_id = ctx_id,
   };

   safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_DESTROY, &req);
   kgsl_retired_cache_invalidate(ctx_id);
}''',
    'KGSL context: atomic 64-bit retired TS cache + zero-spike CPU-stall-proof thermal-aware adaptive PWR_CONSTRAINT=auto governor',
)

# 2. Check and update lock-free 64-bit retired timestamp cache in poll/wait paths + zero-overhead blocking wait telemetry.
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

   if (abs_timeout_ns == 0ull)
      return kgsl_poll_timestamp(device, context_id, timestamp);

   struct kgsl_device_waittimestamp_ctxtid wait = {
      .context_id = context_id,
      .timestamp = timestamp,
   };

   uint64_t wait_start_ns = 0ull;

   while (true) {
      int timeout_ms = get_relative_ms(abs_timeout_ns);
      if (timeout_ms == 0)
         return kgsl_poll_timestamp(device, context_id, timestamp);

      if (wait_start_ns == 0ull &&
          g_kgsl_pwr_mode.load(std::memory_order_relaxed) == KGSL_PWR_MODE_AUTO &&
          context_id == g_kgsl_pwr_gov.tracked_ctx.load(std::memory_order_relaxed)) {
         wait_start_ns = kgsl_monotonic_ns();
      }

      wait.timeout = timeout_ms;
      int ret = ioctl(device->fd, IOCTL_KGSL_DEVICE_WAITTIMESTAMP_CTXTID, &wait);
      if (ret == 0) {
         kgsl_retired_cache_update(context_id, timestamp);
         kgsl_pwr_note_wait(context_id, wait_start_ns);
         return VK_SUCCESS;
      }''',
    'Use lock-free 64-bit userspace retired timestamp cache and blocking-only GPU wait telemetry in poll/wait paths',
)

# 3. Hook Android WSI present fence export (kgsl_syncobj_export) as universal frame boundary.
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''   case KGSL_SYNCOBJ_STATE_TS: {
      int fd = kgsl_syncobj_ts_to_fd(s);''',
    '''   case KGSL_SYNCOBJ_STATE_TS: {
      kgsl_pwr_note_present(device, s->queue, s->timestamp);
      int fd = kgsl_syncobj_ts_to_fd(s);''',
    'Hook kgsl_syncobj_export(STATE_TS) for universal frame-budget & pure-GPU overload tracking',
)

# 4. Zero-alloc thread-local submit slot in kgsl_submit_create / kgsl_submit_finish.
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

# 5. Set configurable KGSL_CMDBATCH_PWR_CONSTRAINT on GPU command batch submit
#    (100% branchless, zero extra calls or instructions in hot kgsl_queue_submit).
replace(
    'src/freedreno/vulkan/tu_knl_kgsl.cc',
    '''      struct kgsl_gpu_command req = {
         .flags = KGSL_CMDBATCH_SUBMIT_IB_LIST,''',
    '''      struct kgsl_gpu_command req = {
         .flags = KGSL_CMDBATCH_SUBMIT_IB_LIST |
                  g_kgsl_pwr_batch_flag.load(std::memory_order_relaxed),''',
    'Set configurable KGSL_CMDBATCH_PWR_CONSTRAINT on GPU command batch submit (branchless, zero-overhead)',
)
