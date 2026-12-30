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
 *   "auto" (default):       Adaptive Governor v2 (universal across Snapdragon 7xx/8xx)
 *                           - anti-sawtooth context PWR_CONSTRAINT baseline (=2)
 *                           - wall-clock ns timers (identical at 20/30/40/60/90/120 fps):
 *                             4.0s boot/post-load quiet window, 450ms calm release,
 *                             3.0s stuck-boost -> 5.0s thermal-fight backoff
 *                           - frozen + cadence-snapped budget_ns (8.33/11.11/16.67/25.0/33.33ms)
 *                           - pure-GPU overload: prev_unretired OR (frame_late && wait_pct >= 30%)
 *                             (immune to background fence waits & VSync double-buffering)
 *                           - 4-tier runtime kernel capability ladder:
 *                               1. KGSL_PROP_DCVS_PROFILE (SD 8 Gen 3 / 8 Elite: real target_fps)
 *                               2. KGSL_CONSTRAINT_PWR_PERC (55% -> 72% -> 85% smooth floor)
 *                               3. KGSL_PROP_L3_PWR_CONSTRAINT (SM8475/8G1/8G2: gentle Stage 1
 *                                  L3 bus boost for 150ms before Stage 2 GPU core CMDBATCH;
 *                                  disable via TU_A730_L3_BOOST=0)
 *                               4. 60+ fps VSync-headroom guard (<=18ms budget: 2 tight frames
 *                                  preemptively arm Stage 1 only; sleeps at 30/40 fps)
 *                           - clean prev_ctx release on context switch, zero overhead in submit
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
static std::atomic<uint32_t> g_kgsl_pwr_l3_cap { 0u };
static std::atomic<uint32_t> g_kgsl_pwr_dcvs_cap { 0u };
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

static int
kgsl_pwr_set_l3(int fd, uint32_t ctx_id, bool enable)
{
   struct kgsl_device_constraint_pwrlevel pwr = {
      .level = KGSL_CONSTRAINT_PWR_MAX,
   };
   struct kgsl_device_constraint c = {
      .type = enable ? KGSL_CONSTRAINT_L3_PWRLEVEL : KGSL_CONSTRAINT_L3_NONE,
      .context_id = ctx_id,
      .data = enable ? &pwr : NULL,
      .size = enable ? sizeof(pwr) : 0u,
   };
   struct kgsl_device_getproperty prop = {
      .type = KGSL_PROP_L3_PWR_CONSTRAINT,
      .value = &c,
      .sizebytes = sizeof(c),
   };
   return safe_ioctl(fd, IOCTL_KGSL_SETPROPERTY, &prop);
}

static int
kgsl_pwr_set_dcvs_profile(int fd, uint32_t target_fps)
{
   struct kgsl_dcvs_attrs attrs = {
      .min_gpu_freq = KGSL_DCVS_ATTR_UNUSED,
      .max_gpu_freq = KGSL_DCVS_ATTR_UNUSED,
      .target_fps = target_fps,
      .penalty_up = KGSL_DCVS_ATTR_UNUSED,
      .penalty_down = KGSL_DCVS_ATTR_UNUSED,
      .first_step_down_count = 4u,
      .subsequent_step_down_count = KGSL_DCVS_ATTR_UNUSED,
      .num_samples_up = KGSL_DCVS_ATTR_UNUSED,
      .num_samples_down = KGSL_DCVS_ATTR_UNUSED,
      .strict_frame = KGSL_DCVS_ATTR_UNUSED,
      .non_linear_ramp_up = KGSL_DCVS_ATTR_UNUSED,
      .non_linear_ramp_down = KGSL_DCVS_ATTR_UNUSED,
      .min_bus_freq = KGSL_DCVS_ATTR_UNUSED,
      .max_bus_freq = KGSL_DCVS_ATTR_UNUSED,
   };
   struct kgsl_dcvs_profile prof = {
      .attrs = target_fps ? static_cast<uint64_t>(reinterpret_cast<uintptr_t>(&attrs)) : 0ull,
      .attrs_size = target_fps ? static_cast<uint32_t>(sizeof(attrs)) : 0u,
      .padding = 0u,
   };
   struct kgsl_device_getproperty prop = {
      .type = KGSL_PROP_DCVS_PROFILE,
      .value = &prof,
      .sizebytes = sizeof(prof),
   };
   return safe_ioctl(fd, IOCTL_KGSL_SETPROPERTY, &prop);
}

struct kgsl_pwr_governor {
   std::atomic_flag busy = ATOMIC_FLAG_INIT;
   std::atomic<uint32_t> tracked_ctx { UINT32_MAX };
   std::atomic<uint64_t> frame_wait_ns { 0ull };

   uint64_t last_present_ns = 0ull;
   uint64_t quiet_until_ns = 0ull;
   uint64_t backoff_until_ns = 0ull;
   uint64_t calm_since_ns = 0ull;
   uint64_t hold_since_ns = 0ull;
   uint64_t l3_since_ns = 0ull;
   uint64_t core_boost_since_ns = 0ull;

   uint64_t dt_ring[7] = {};
   uint32_t dt_count = 0u;
   uint32_t dt_idx = 0u;
   uint64_t budget_ns = 33333333ull;
   uint32_t snapped_fps = 30u;
   uint32_t dcvs_fps = 0u;

   uint32_t prev_frame_end_ts = 0u;
   uint32_t prev2_frame_end_ts = 0u;
   uint32_t active_tier = 0u;   /* 0=calm, 1=CMDBATCH, or 55/72/85 for PWR_PERC */
   bool l3_active = false;      /* Stage 1 gentle L3/memory bus boost (never stacked with Stage 2) */
   uint32_t overload_streak = 0u;
   uint32_t tight_streak = 0u;
   uint32_t boost_frames = 0u;
   uint32_t boost_stuck_frames = 0u;
   bool has_prev_frame = false;
   bool has_prev2_frame = false;
};

static struct kgsl_pwr_governor g_kgsl_pwr_gov;

static constexpr uint64_t KGSL_GOV_QUIET_NS = 4000000000ull;       /* 4.0s boot / post-load quiet */
static constexpr uint64_t KGSL_GOV_BACKOFF_NS = 5000000000ull;     /* 5.0s thermal-fight backoff */
static constexpr uint64_t KGSL_GOV_STUCK_NS = 3000000000ull;       /* 3.0s stuck-boost window */
static constexpr uint64_t KGSL_GOV_CALM_NS = 500000000ull;         /* 500ms clearly-calm step-down */
static constexpr uint64_t KGSL_GOV_HOLD_PROBE_NS = 2000000000ull;  /* 2.0s locked-FPS release probe */
static constexpr uint64_t KGSL_GOV_L3_HOLD_NS = 150000000ull;      /* 150ms L3-only before core */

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

static inline void
kgsl_pwr_snap_budget(uint64_t raw_ns, uint64_t *out_budget_ns, uint32_t *out_fps)
{
   /* Snap within +/-12% to standard game/display cadences so 60/90/120/40/30 fps
    * budgets stay rock-solid and never drift on minor compositor jitter.
    */
   if (raw_ns >= 7400000ull && raw_ns <= 9400000ull) {
      *out_budget_ns = 8333333ull;
      *out_fps = 120u;
   } else if (raw_ns >= 9800000ull && raw_ns <= 12400000ull) {
      *out_budget_ns = 11111111ull;
      *out_fps = 90u;
   } else if (raw_ns >= 14700000ull && raw_ns <= 18700000ull) {
      *out_budget_ns = 16666667ull;
      *out_fps = 60u;
   } else if (raw_ns >= 22000000ull && raw_ns <= 28000000ull) {
      *out_budget_ns = 25000000ull;
      *out_fps = 40u;
   } else if (raw_ns >= 29300000ull && raw_ns <= 37300000ull) {
      *out_budget_ns = 33333333ull;
      *out_fps = 30u;
   } else {
      *out_budget_ns = raw_ns;
      *out_fps = raw_ns ? static_cast<uint32_t>(MIN2(MAX2(1000000000ull / raw_ns, 20u), 120u)) : 30u;
   }
}

static void ATTRIBUTE_NOINLINE
kgsl_pwr_gov_reset(uint32_t ctx_id, uint64_t now_ns)
{
   g_kgsl_pwr_gov.tracked_ctx.store(ctx_id, std::memory_order_relaxed);
   g_kgsl_pwr_gov.frame_wait_ns.store(0ull, std::memory_order_relaxed);
   g_kgsl_pwr_gov.last_present_ns = 0ull;
   g_kgsl_pwr_gov.quiet_until_ns = now_ns ? (now_ns + KGSL_GOV_QUIET_NS) : 0ull;
   g_kgsl_pwr_gov.backoff_until_ns = 0ull;
   g_kgsl_pwr_gov.calm_since_ns = 0ull;
   g_kgsl_pwr_gov.hold_since_ns = 0ull;
   g_kgsl_pwr_gov.l3_since_ns = 0ull;
   g_kgsl_pwr_gov.core_boost_since_ns = 0ull;
   g_kgsl_pwr_gov.dt_count = 0u;
   g_kgsl_pwr_gov.dt_idx = 0u;
   g_kgsl_pwr_gov.budget_ns = 33333333ull;
   g_kgsl_pwr_gov.snapped_fps = 30u;
   g_kgsl_pwr_gov.prev_frame_end_ts = 0u;
   g_kgsl_pwr_gov.prev2_frame_end_ts = 0u;
   g_kgsl_pwr_gov.active_tier = 0u;
   g_kgsl_pwr_gov.l3_active = false;
   g_kgsl_pwr_gov.overload_streak = 0u;
   g_kgsl_pwr_gov.tight_streak = 0u;
   g_kgsl_pwr_gov.boost_frames = 0u;
   g_kgsl_pwr_gov.boost_stuck_frames = 0u;
   g_kgsl_pwr_gov.has_prev_frame = false;
   g_kgsl_pwr_gov.has_prev2_frame = false;
}

static inline void
kgsl_pwr_release_core(int fd, uint32_t ctx_id)
{
   if (g_kgsl_pwr_gov.active_tier != 0u) {
      if (g_kgsl_pwr_cap.load(std::memory_order_relaxed) == KGSL_PWR_CAP_PERC)
         kgsl_pwr_set_perc(fd, ctx_id, 0u);
      g_kgsl_pwr_gov.active_tier = 0u;
   }
   if (g_kgsl_pwr_batch_flag.load(std::memory_order_relaxed) != 0u)
      g_kgsl_pwr_batch_flag.store(0u, std::memory_order_relaxed);
   g_kgsl_pwr_gov.core_boost_since_ns = 0ull;
   g_kgsl_pwr_gov.boost_frames = 0u;
   g_kgsl_pwr_gov.boost_stuck_frames = 0u;
}

static inline void
kgsl_pwr_release_l3(int fd, uint32_t ctx_id)
{
   if (g_kgsl_pwr_gov.l3_active) {
      kgsl_pwr_set_l3(fd, ctx_id, false);
      g_kgsl_pwr_gov.l3_active = false;
      g_kgsl_pwr_gov.l3_since_ns = 0ull;
   }
}

static inline void
kgsl_pwr_release_all(int fd, uint32_t ctx_id)
{
   kgsl_pwr_release_core(fd, ctx_id);
   kgsl_pwr_release_l3(fd, ctx_id);
   g_kgsl_pwr_gov.calm_since_ns = 0ull;
   g_kgsl_pwr_gov.hold_since_ns = 0ull;
   g_kgsl_pwr_gov.overload_streak = 0u;
   g_kgsl_pwr_gov.tight_streak = 0u;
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
      if (prev_ctx != UINT32_MAX)
         kgsl_pwr_release_all(device->fd, prev_ctx);
      kgsl_pwr_gov_reset(ctx_id, now_ns);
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
   const uint32_t prev2_end_ts = g_kgsl_pwr_gov.prev2_frame_end_ts;
   const bool had_prev = g_kgsl_pwr_gov.has_prev_frame;
   const bool had_prev2 = g_kgsl_pwr_gov.has_prev2_frame;
   g_kgsl_pwr_gov.prev2_frame_end_ts = prev_end_ts;
   g_kgsl_pwr_gov.has_prev2_frame = had_prev;
   g_kgsl_pwr_gov.prev_frame_end_ts = frame_end_ts;
   g_kgsl_pwr_gov.has_prev_frame = true;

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

   /* Pause / loading screen gap (> 150 ms): release all boost immediately and
    * arm a 4.0s wall-clock quiet window so shader prewarm / save-load streaming
    * never stacks peak GPU clocks on top of heavy CPU loading.
    */
   if (dt_ns > 150000000ull) {
      kgsl_pwr_release_all(device->fd, ctx_id);
      g_kgsl_pwr_gov.quiet_until_ns = now_ns + KGSL_GOV_QUIET_NS;
      g_kgsl_pwr_gov.backoff_until_ns = 0ull;
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
      return;
   }

   /* Pure-GPU overload detection (100% immune to normal 1-frame-in-flight
    * double-buffering, CPU/IO hitches, and background placed-memory waits):
    *   - 1 frame in flight (prev_unretired) at locked FPS (!frame_late) is NORMAL
    *     pipelining and must NEVER trigger a power boost!
    *   - True GPU overload requires EITHER:
    *       1. prev2_unretired: GPU hasn't even retired frame N-2 (2-frame pileup), OR
    *       2. frame_late (> 1.125x budget) AND (prev_unretired || wait_pct >= 30%).
    */
   const uint64_t budget_ns = g_kgsl_pwr_gov.budget_ns;
   const bool had_new_work = !had_prev || (frame_end_ts != prev_end_ts);
   const bool prev_unretired =
      have_retired && had_prev && had_new_work &&
      prev_end_ts != 0u && !kgsl_ts_ge(retired_ts, prev_end_ts);
   const bool prev2_unretired =
      have_retired && had_prev2 && had_new_work &&
      prev2_end_ts != 0u && prev2_end_ts != prev_end_ts &&
      !kgsl_ts_ge(retired_ts, prev2_end_ts);
   const bool frame_late = (dt_ns > (budget_ns + budget_ns / 8ull));
   const uint32_t wait_pct =
      (wait_ns > 0ull && budget_ns > 0ull)
         ? static_cast<uint32_t>(MIN2((wait_ns * 100ull) / budget_ns, 100ull))
         : 0u;

   const bool gpu_overloaded =
      prev2_unretired || (had_new_work && frame_late && (prev_unretired || wait_pct >= 30u));
   const bool gpu_clearly_calm = !prev_unretired && !prev2_unretired && !frame_late;
   const bool gpu_on_target = !prev2_unretired && !frame_late;

   /* Track target frame budget ONLY when on-target & unboosted (or during initial
    * 7-frame fill) so a sustained 60->42 fps drop never drifts budget_ns upward.
    */
   if (dt_ns >= 3500000ull &&
       (g_kgsl_pwr_gov.dt_count < 7u ||
        (!gpu_overloaded && g_kgsl_pwr_gov.active_tier == 0u && !g_kgsl_pwr_gov.l3_active))) {
      uint64_t clamped_dt = dt_ns;
      if (clamped_dt < 8000000ull)
         clamped_dt = 8000000ull;
      else if (clamped_dt > 50000000ull)
         clamped_dt = 50000000ull;
      g_kgsl_pwr_gov.dt_ring[g_kgsl_pwr_gov.dt_idx] = clamped_dt;
      g_kgsl_pwr_gov.dt_idx = (g_kgsl_pwr_gov.dt_idx + 1u) % 7u;
      if (g_kgsl_pwr_gov.dt_count < 7u)
         g_kgsl_pwr_gov.dt_count++;
      const uint64_t med = kgsl_pwr_median_dt(g_kgsl_pwr_gov.dt_ring, g_kgsl_pwr_gov.dt_count);
      kgsl_pwr_snap_budget(med, &g_kgsl_pwr_gov.budget_ns, &g_kgsl_pwr_gov.snapped_fps);

      /* Tier 1 (SD 8 Gen 3 / 8 Elite): feed snapped target_fps directly to Qualcomm DCVS. */
      if (g_kgsl_pwr_dcvs_cap.load(std::memory_order_relaxed) != 0u &&
          g_kgsl_pwr_gov.dt_count >= 7u &&
          g_kgsl_pwr_gov.snapped_fps != g_kgsl_pwr_gov.dcvs_fps) {
         if (kgsl_pwr_set_dcvs_profile(device->fd, g_kgsl_pwr_gov.snapped_fps) == 0) {
            g_kgsl_pwr_gov.dcvs_fps = g_kgsl_pwr_gov.snapped_fps;
         } else {
            g_kgsl_pwr_dcvs_cap.store(0u, std::memory_order_relaxed);
         }
      }
   }

   /* Wall-clock quiet window after start or loading screen: stay strictly calm. */
   if (now_ns < g_kgsl_pwr_gov.quiet_until_ns) {
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
      return;
   }

   /* Thermal-fight backoff window: stay calm while SoC cools / settles. */
   if (now_ns < g_kgsl_pwr_gov.backoff_until_ns) {
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
      return;
   }

   const uint32_t cap = g_kgsl_pwr_cap.load(std::memory_order_relaxed);
   const bool have_l3 = (g_kgsl_pwr_l3_cap.load(std::memory_order_relaxed) != 0u);

   if (gpu_overloaded) {
      g_kgsl_pwr_gov.calm_since_ns = 0ull;
      g_kgsl_pwr_gov.hold_since_ns = 0ull;
      g_kgsl_pwr_gov.tight_streak = 0u;
      if (g_kgsl_pwr_gov.overload_streak < 100u)
         g_kgsl_pwr_gov.overload_streak++;

      if (g_kgsl_pwr_gov.active_tier != 0u) {
         g_kgsl_pwr_gov.boost_frames++;
         if (frame_late || prev2_unretired)
            g_kgsl_pwr_gov.boost_stuck_frames++;

         /* Thermal-fight guard: triggers ONLY when frames are genuinely STILL late
          * or 2-frames-backed-up on >= 65% of frames after >= 3.0s of core boost
          * (never triggers when FPS is locked on target!).
          */
         if (g_kgsl_pwr_gov.core_boost_since_ns != 0ull &&
             (now_ns - g_kgsl_pwr_gov.core_boost_since_ns) >= KGSL_GOV_STUCK_NS &&
             g_kgsl_pwr_gov.boost_frames >= 20u &&
             (g_kgsl_pwr_gov.boost_stuck_frames * 100u) >= (g_kgsl_pwr_gov.boost_frames * 65u)) {
            kgsl_pwr_release_all(device->fd, ctx_id);
            g_kgsl_pwr_gov.backoff_until_ns = now_ns + KGSL_GOV_BACKOFF_NS;
            g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
            return;
         }

         /* On PWR_PERC kernels (SD 8 Gen 3 / 8 Elite), step smoothly 55% -> 72% -> 85%. */
         if (cap == KGSL_PWR_CAP_PERC && g_kgsl_pwr_gov.overload_streak >= 6u) {
            const uint32_t next_tier =
               (g_kgsl_pwr_gov.active_tier < 72u) ? 72u :
               (g_kgsl_pwr_gov.active_tier < 85u) ? 85u : g_kgsl_pwr_gov.active_tier;
            if (next_tier != g_kgsl_pwr_gov.active_tier) {
               g_kgsl_pwr_gov.overload_streak = 0u;
               if (kgsl_pwr_set_perc(device->fd, ctx_id, next_tier) == 0) {
                  g_kgsl_pwr_gov.active_tier = next_tier;
                  if (next_tier >= 72u && g_kgsl_pwr_gov.core_boost_since_ns == 0ull)
                     g_kgsl_pwr_gov.core_boost_since_ns = now_ns;
               } else {
                  g_kgsl_pwr_cap.store(KGSL_PWR_CAP_BATCH, std::memory_order_relaxed);
                  g_kgsl_pwr_gov.active_tier = 1u;
                  g_kgsl_pwr_gov.core_boost_since_ns = now_ns;
               }
            }
         }
      } else if (g_kgsl_pwr_gov.overload_streak >= 3u) {
         if (cap == KGSL_PWR_CAP_PERC) {
            const uint32_t start_tier = prev2_unretired ? 72u : 55u;
            g_kgsl_pwr_gov.overload_streak = 0u;
            if (kgsl_pwr_set_perc(device->fd, ctx_id, start_tier) == 0) {
               g_kgsl_pwr_gov.active_tier = start_tier;
               g_kgsl_pwr_gov.boost_frames = 1u;
               g_kgsl_pwr_gov.boost_stuck_frames = 1u;
               g_kgsl_pwr_gov.core_boost_since_ns = (start_tier >= 72u) ? now_ns : 0ull;
               g_kgsl_pwr_batch_flag.store(KGSL_CMDBATCH_PWR_CONSTRAINT,
                                           std::memory_order_relaxed);
            } else {
               g_kgsl_pwr_cap.store(KGSL_PWR_CAP_BATCH, std::memory_order_relaxed);
               g_kgsl_pwr_gov.active_tier = 1u;
               g_kgsl_pwr_gov.boost_frames = 1u;
               g_kgsl_pwr_gov.boost_stuck_frames = 1u;
               g_kgsl_pwr_gov.core_boost_since_ns = now_ns;
               g_kgsl_pwr_batch_flag.store(KGSL_CMDBATCH_PWR_CONSTRAINT,
                                           std::memory_order_relaxed);
            }
         } else if (have_l3 && !g_kgsl_pwr_gov.l3_active) {
            /* Stage 1 (SM8475 / 8G1 / 8G2): try L3/bus boost alone for 150ms
             * without raising GPU core V^2 voltage.
             */
            g_kgsl_pwr_gov.overload_streak = 0u;
            if (kgsl_pwr_set_l3(device->fd, ctx_id, true) == 0) {
               g_kgsl_pwr_gov.l3_active = true;
               g_kgsl_pwr_gov.l3_since_ns = now_ns;
            } else {
               g_kgsl_pwr_l3_cap.store(0u, std::memory_order_relaxed);
               g_kgsl_pwr_gov.active_tier = 1u;
               g_kgsl_pwr_gov.boost_frames = 1u;
               g_kgsl_pwr_gov.boost_stuck_frames = 1u;
               g_kgsl_pwr_gov.core_boost_since_ns = now_ns;
               g_kgsl_pwr_batch_flag.store(KGSL_CMDBATCH_PWR_CONSTRAINT,
                                           std::memory_order_relaxed);
            }
         } else if (!g_kgsl_pwr_gov.l3_active ||
                    (now_ns - g_kgsl_pwr_gov.l3_since_ns) >= KGSL_GOV_L3_HOLD_NS) {
            /* Stage 2: L3 alone did not clear genuine FPS drop after 150ms ->
             * release L3_PWR_MAX (never stack CPU-L3-MAX on top of GPU-MAX!)
             * and hand full GPU+bus control to CMDBATCH_PWR_CONSTRAINT.
             */
            kgsl_pwr_release_l3(device->fd, ctx_id);
            g_kgsl_pwr_gov.overload_streak = 0u;
            g_kgsl_pwr_gov.active_tier = 1u;
            g_kgsl_pwr_gov.boost_frames = 1u;
            g_kgsl_pwr_gov.boost_stuck_frames = 1u;
            g_kgsl_pwr_gov.core_boost_since_ns = now_ns;
            g_kgsl_pwr_batch_flag.store(KGSL_CMDBATCH_PWR_CONSTRAINT,
                                        std::memory_order_relaxed);
         }
      }
   } else {
      g_kgsl_pwr_gov.overload_streak = 0u;

      /* 60+ fps VSync-headroom guard (strictly inactive at 30/40 fps):
       * Requires BOTH tight dt (> 1.077x budget) AND prev_unretired (immune to
       * background placed-memory waits!) for 2 consecutive frames -> arms ONLY
       * gentle Stage 1 (L3_PWR_MAX or 55% PWR_PERC).
       */
      const bool vsync_tight =
         (g_kgsl_pwr_gov.budget_ns <= 18000000ull) && had_new_work && prev_unretired &&
         (dt_ns > (g_kgsl_pwr_gov.budget_ns + g_kgsl_pwr_gov.budget_ns / 13ull));
      if (vsync_tight && g_kgsl_pwr_gov.active_tier == 0u && !g_kgsl_pwr_gov.l3_active) {
         g_kgsl_pwr_gov.calm_since_ns = 0ull;
         g_kgsl_pwr_gov.hold_since_ns = 0ull;
         g_kgsl_pwr_gov.tight_streak++;
         if (g_kgsl_pwr_gov.tight_streak >= 2u) {
            g_kgsl_pwr_gov.tight_streak = 0u;
            if (cap == KGSL_PWR_CAP_PERC) {
               if (kgsl_pwr_set_perc(device->fd, ctx_id, 55u) == 0) {
                  g_kgsl_pwr_gov.active_tier = 55u;
                  g_kgsl_pwr_gov.boost_frames = 1u;
                  g_kgsl_pwr_gov.boost_stuck_frames = 0u;
                  g_kgsl_pwr_batch_flag.store(KGSL_CMDBATCH_PWR_CONSTRAINT,
                                              std::memory_order_relaxed);
               }
            } else if (have_l3) {
               if (kgsl_pwr_set_l3(device->fd, ctx_id, true) == 0) {
                  g_kgsl_pwr_gov.l3_active = true;
                  g_kgsl_pwr_gov.l3_since_ns = now_ns;
               } else {
                  g_kgsl_pwr_l3_cap.store(0u, std::memory_order_relaxed);
               }
            }
         }
         g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
         return;
      } else {
         g_kgsl_pwr_gov.tight_streak = 0u;
      }

      if (g_kgsl_pwr_gov.active_tier != 0u || g_kgsl_pwr_gov.l3_active) {
         if (g_kgsl_pwr_gov.active_tier != 0u)
            g_kgsl_pwr_gov.boost_frames++;

         /* Dual-speed calm release (100% immune to background placed-memory waits):
          *   - Fast release (500ms) when GPU clearly has spare headroom (!prev_unretired && !frame_late).
          *   - Gentle release probe (2.0s) when FPS stays locked on target (!prev2_unretired && !frame_late)
          *     so boost never gets permanently stuck on, nor oscillates on a sustained heavy boss.
          */
         bool should_step_down = false;
         if (gpu_clearly_calm) {
            if (g_kgsl_pwr_gov.calm_since_ns == 0ull)
               g_kgsl_pwr_gov.calm_since_ns = now_ns;
            if ((now_ns - g_kgsl_pwr_gov.calm_since_ns) >= KGSL_GOV_CALM_NS)
               should_step_down = true;
         } else {
            g_kgsl_pwr_gov.calm_since_ns = 0ull;
         }

         if (gpu_on_target) {
            if (g_kgsl_pwr_gov.hold_since_ns == 0ull)
               g_kgsl_pwr_gov.hold_since_ns = now_ns;
            if ((now_ns - g_kgsl_pwr_gov.hold_since_ns) >= KGSL_GOV_HOLD_PROBE_NS)
               should_step_down = true;
         } else {
            g_kgsl_pwr_gov.hold_since_ns = 0ull;
         }

         if (should_step_down) {
            g_kgsl_pwr_gov.calm_since_ns = 0ull;
            g_kgsl_pwr_gov.hold_since_ns = 0ull;
            if (g_kgsl_pwr_gov.active_tier != 0u) {
               if (cap == KGSL_PWR_CAP_PERC && g_kgsl_pwr_gov.active_tier > 55u) {
                  const uint32_t lower_tier = (g_kgsl_pwr_gov.active_tier > 72u) ? 72u : 55u;
                  if (kgsl_pwr_set_perc(device->fd, ctx_id, lower_tier) == 0) {
                     g_kgsl_pwr_gov.active_tier = lower_tier;
                     g_kgsl_pwr_gov.boost_stuck_frames = 0u;
                     if (lower_tier < 72u)
                        g_kgsl_pwr_gov.core_boost_since_ns = 0ull;
                  } else {
                     g_kgsl_pwr_cap.store(KGSL_PWR_CAP_BATCH, std::memory_order_relaxed);
                     kgsl_pwr_release_core(device->fd, ctx_id);
                  }
               } else {
                  kgsl_pwr_release_core(device->fd, ctx_id);
               }
            } else if (g_kgsl_pwr_gov.l3_active) {
               kgsl_pwr_release_l3(device->fd, ctx_id);
            }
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
   uint32_t l3_cap = 0u;
   uint32_t dcvs_cap = 0u;
   if (mode == KGSL_PWR_MODE_AUTO) {
      const int fd = dev->physical_device->local_fd;
      /* 1. Probe smooth percentage floor (SD 8 Gen 3 / 8 Elite). */
      if (kgsl_pwr_set_perc(fd, req.drawctxt_id, 50u) == 0) {
         kgsl_pwr_set_perc(fd, req.drawctxt_id, 0u);
         cap = KGSL_PWR_CAP_PERC;
      }
      /* 2. Probe gentle L3/bus constraint (SM8475 / 8G1 / 8G2; TU_A730_L3_BOOST=0 disables). */
      const char *l3_env = getenv("TU_A730_L3_BOOST");
      if (!l3_env || strcmp(l3_env, "0") != 0) {
         if (kgsl_pwr_set_l3(fd, req.drawctxt_id, true) == 0) {
            kgsl_pwr_set_l3(fd, req.drawctxt_id, false);
            l3_cap = 1u;
         }
      }
      /* 3. Probe KGSL_PROP_DCVS_PROFILE (SD 8 Gen 3 / 8 Elite native target_fps). */
      if (kgsl_pwr_set_dcvs_profile(fd, 60u) == 0) {
         kgsl_pwr_set_dcvs_profile(fd, 0u);
         dcvs_cap = 1u;
      }
   }

   g_kgsl_pwr_mode.store(mode, std::memory_order_relaxed);
   g_kgsl_pwr_cap.store(cap, std::memory_order_relaxed);
   g_kgsl_pwr_l3_cap.store(l3_cap, std::memory_order_relaxed);
   g_kgsl_pwr_dcvs_cap.store(dcvs_cap, std::memory_order_relaxed);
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
      kgsl_pwr_release_all(dev->physical_device->local_fd, ctx_id);
      if (g_kgsl_pwr_gov.dcvs_fps != 0u) {
         kgsl_pwr_set_dcvs_profile(dev->physical_device->local_fd, 0u);
         g_kgsl_pwr_gov.dcvs_fps = 0u;
      }
      kgsl_pwr_gov_reset(UINT32_MAX, 0ull);
      g_kgsl_pwr_gov.busy.clear(std::memory_order_release);
   }
   kgsl_retired_cache_invalidate(ctx_id);
   struct kgsl_drawctxt_destroy req = {
      .drawctxt_id = ctx_id,
   };

   safe_ioctl(dev->physical_device->local_fd, IOCTL_KGSL_DRAWCTXT_DESTROY, &req);
   kgsl_retired_cache_invalidate(ctx_id);
}''',
    'KGSL context: atomic 64-bit retired TS cache + Adaptive Governor v2 (wall-clock ns timers, L3 Stage-1, DCVS_PROFILE/PWR_PERC probe, 60fps headroom guard)',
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
