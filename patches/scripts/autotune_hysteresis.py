from mesa_edit import replace

# 1. Default to PROFILED (Energy-Aware) unless user overrides TU_AUTOTUNE_ALGO.
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '      algorithm algo = algorithm::DEFAULT;',
    '      algorithm algo = algorithm::PROFILED;',
    'Default to Energy-Aware PROFILED autotuner',
)

# 2. Keep BANDWIDTH hysteresis + 1-in-8 sampling if user explicitly selects TU_AUTOTUNE_ALGO=bandwidth.
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '''   struct bandwidth_algo {
    private:
      exponential_average<uint32_t> mean_samples_passed;''',
    '''   struct bandwidth_algo {
    private:
      exponential_average<uint32_t> mean_samples_passed;
      std::atomic<int8_t> last_mode { -1 };
      std::atomic<uint32_t> sample_counter { 0 };''',
    'Add last_mode and sample_counter to bandwidth_algo',
)

replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '''      void update(uint32_t samples)
      {
         mean_samples_passed.add(samples);
      }''',
    '''      void update(uint32_t samples)
      {
         mean_samples_passed.add(samples);
      }

      bool should_sample()
      {
         uint32_t c = sample_counter.fetch_add(1, std::memory_order_relaxed);
         return c < 8 || (c & 7u) == 0;
      }''',
    'Add 1-in-8 sampling throttle to bandwidth_algo',
)

replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '''         gmem_bandwidth = (gmem_bandwidth * 11 + total_draw_call_bandwidth) / 10;

         bool select_sysmem = sysmem_bandwidth <= gmem_bandwidth;
         render_mode mode = select_sysmem ? render_mode::SYSMEM : render_mode::GMEM;''',
    '''         gmem_bandwidth = (gmem_bandwidth * 10 + total_draw_call_bandwidth) / 10;

         int8_t prev = last_mode.load(std::memory_order_relaxed);
         bool select_sysmem;
         if (prev == 0) {
            select_sysmem = (sysmem_bandwidth * 100) <= (gmem_bandwidth * 85);
         } else if (prev == 1) {
            select_sysmem = (gmem_bandwidth * 100) >= (sysmem_bandwidth * 85);
         } else {
            select_sysmem = sysmem_bandwidth <= gmem_bandwidth;
         }
         last_mode.store(select_sysmem ? 1 : 0, std::memory_order_relaxed);
         render_mode mode = select_sysmem ? render_mode::SYSMEM : render_mode::GMEM;''',
    'GMEM bandwidth 11->10 + 15% hysteresis in bandwidth_algo',
)

# 3. Make profiled_algo.locked atomic and add fast deterministic Energy-Aware profiling (2 GMEM + 2 SYSMEM -> lock with +8% GMEM energy preference).
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '''      std::atomic<uint32_t> sysmem_probability = PROBABILITY_MID;
      bool should_reset = false; /* If true, will reset sysmem_probability before next update. */
      bool locked = false;       /* If true, the probability will no longer be updated. */''',
    '''      std::atomic<uint32_t> sysmem_probability { 0 };
      bool should_reset = false; /* If true, will reset sysmem_probability before next update. */
      std::atomic<bool> locked { false }; /* Lock-free check to skip GPU sampling once locked. */''',
    'Make profiled_algo.locked atomic and start probing with GMEM',
)

replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '''      void update(rp_history &history, bool immediate)
      {
         if (locked)
            return;

         auto &sysmem_ema = history.sysmem_rp_average;
         auto &gmem_ema = history.gmem_rp_average;
         uint32_t sysmem_prob = sysmem_probability.load(std::memory_order_relaxed);
         if (immediate) {
            /* Try to immediately resolve the probability, this is useful for CI running a single trace of frames where
             * the probabilites aren't expected to change from run to run. This environment also gives us a best case
             * scenario for autotune performance, since we know the optimal decisions.
             */

            if (sysmem_ema.count < 1) {
               sysmem_prob = PROBABILITY_MAX;
            } else if (gmem_ema.count < 1) {
               sysmem_prob = 0;
            } else {
               sysmem_prob = gmem_ema.get() < sysmem_ema.get() ? 0 : PROBABILITY_MAX;
               locked = true;
            }
         } else {
            if (sysmem_ema.count < MIN_PROFILE_DURATION_COUNT || gmem_ema.count < MIN_PROFILE_DURATION_COUNT) {
               /* Not enough data to make a decision, bias towards least used. */
               sysmem_prob = sysmem_ema.count < gmem_ema.count ? PROBABILITY_PREFER_SYSMEM : PROBABILITY_PREFER_GMEM;
               should_reset = true;
            } else {
               if (should_reset) {
                  sysmem_prob = PROBABILITY_MID;
                  should_reset = false;
               }

               /* Adjust probability based on timing results. */
               constexpr uint32_t FAST_STEP_DELTA = 5, FAST_MIN_PROBABILITY = 5, FAST_MAX_PROBABILITY = 95;
               constexpr uint32_t SLOW_STEP_DELTA = 1, SLOW_MIN_PROBABILITY = 1, SLOW_MAX_PROBABILITY = 99;

               uint64_t avg_sysmem = sysmem_ema.get();
               uint64_t avg_gmem = gmem_ema.get();

               if (avg_gmem < avg_sysmem) {
                  if (sysmem_prob > FAST_MIN_PROBABILITY && sysmem_prob <= FAST_MAX_PROBABILITY)
                     sysmem_prob = MAX2(sysmem_prob - FAST_STEP_DELTA, FAST_MIN_PROBABILITY);
                  else if (sysmem_prob > SLOW_MIN_PROBABILITY)
                     sysmem_prob = MAX2(sysmem_prob - SLOW_STEP_DELTA, SLOW_MIN_PROBABILITY);
               } else if (avg_sysmem < avg_gmem) {
                  if (sysmem_prob >= FAST_MIN_PROBABILITY && sysmem_prob < FAST_MAX_PROBABILITY)
                     sysmem_prob = MIN2(sysmem_prob + FAST_STEP_DELTA, FAST_MAX_PROBABILITY);
                  else if (sysmem_prob < SLOW_MAX_PROBABILITY)
                     sysmem_prob = MIN2(sysmem_prob + SLOW_STEP_DELTA, SLOW_MAX_PROBABILITY);
               }

               /* If the RP duration exceeds a certain minimum duration threshold (i.e. has a large impact on frametime)
                * and the percentage difference between the modes is large enough, we lock into the optimal mode. This
                * avoids performance hazards from switching to an extremely suboptimal mode even if done very rarely.
                * Note: Due to the potentially huge negative impact of a bad lock, this is a very conservative check.
                */
               constexpr uint32_t MIN_LOCK_DURATION_COUNT = 15;
               constexpr uint64_t MIN_LOCK_THRESHOLD = GPU_TICKS_PER_US * 1'000; /* 1ms */
               constexpr uint32_t LOCK_PERCENT_DIFF = 30;
               constexpr uint64_t LOCK_TIME_WINDOW_NS = 30'000'000'000; /* 30s */

               uint64_t now = os_time_get_nano();
               bool current_sysmem_winning = avg_sysmem < avg_gmem;

               if (winning_since_ts == 0 || current_sysmem_winning != is_sysmem_winning) {
                  winning_since_ts = now;
                  is_sysmem_winning = current_sysmem_winning;
               }

               bool has_resolved = sysmem_prob == SLOW_MAX_PROBABILITY || sysmem_prob == SLOW_MIN_PROBABILITY;
               bool enough_samples =
                  sysmem_ema.count >= MIN_LOCK_DURATION_COUNT && gmem_ema.count >= MIN_LOCK_DURATION_COUNT;
               uint64_t min_avg = MIN2(avg_sysmem, avg_gmem);
               uint64_t max_avg = MAX2(avg_sysmem, avg_gmem);
               uint64_t percent_diff = (100 * (max_avg - min_avg)) / min_avg;

               if (has_resolved && enough_samples && max_avg >= MIN_LOCK_THRESHOLD &&
                   percent_diff >= LOCK_PERCENT_DIFF && (now - winning_since_ts) >= LOCK_TIME_WINDOW_NS) {
                  if (avg_gmem < avg_sysmem)
                     sysmem_prob = 0;
                  else
                     sysmem_prob = 100;
                  locked = true;
               }
            }
         }

         sysmem_probability.store(sysmem_prob, std::memory_order_relaxed);

         at_log_profiled_h("update%s avg_gmem: %" PRIu64 " us (%" PRIu64 " samples) avg_sysmem: %" PRIu64
                           " us (%" PRIu64 " samples) = sysmem_probability: %" PRIu32 " locked: %u",
                           history.hash, immediate ? "-imm" : "", ticks_to_us(gmem_ema.get()), gmem_ema.count,
                           ticks_to_us(sysmem_ema.get()), sysmem_ema.count, sysmem_prob, locked);
      }''',
    '''      bool is_locked() const
      {
         return locked.load(std::memory_order_relaxed);
      }

      void update(rp_history &history, bool immediate)
      {
         if (locked.load(std::memory_order_relaxed))
            return;

         auto &sysmem_ema = history.sysmem_rp_average;
         auto &gmem_ema = history.gmem_rp_average;
         uint32_t sysmem_prob = sysmem_probability.load(std::memory_order_relaxed);
         const uint32_t target_samples = immediate ? 1u : 2u;

         if (gmem_ema.count < target_samples) {
            sysmem_prob = 0;
         } else if (sysmem_ema.count < target_samples) {
            sysmem_prob = PROBABILITY_MAX;
         } else {
            uint64_t avg_gmem = gmem_ema.get();
            uint64_t avg_sysmem = sysmem_ema.get();
            /* Energy-Aware preference: pick GMEM unless SYSMEM is >8% faster in real GPU time,
             * because on-chip GMEM avoids DDR bandwidth and lowers SoC wattage/heat. */
            if (avg_gmem * 100 <= avg_sysmem * 108)
               sysmem_prob = 0;
            else
               sysmem_prob = PROBABILITY_MAX;
            locked.store(true, std::memory_order_relaxed);
         }

         sysmem_probability.store(sysmem_prob, std::memory_order_relaxed);

         at_log_profiled_h("update%s avg_gmem: %" PRIu64 " us (%" PRIu64 " samples) avg_sysmem: %" PRIu64
                           " us (%" PRIu64 " samples) = sysmem_probability: %" PRIu32 " locked: %u",
                           history.hash, immediate ? "-imm" : "", ticks_to_us(gmem_ema.get()), gmem_ema.count,
                           ticks_to_us(sysmem_ema.get()), sysmem_ema.count, sysmem_prob,
                           static_cast<unsigned>(locked.load(std::memory_order_relaxed)));
      }''',
    'Implement fast deterministic Energy-Aware Autotuner (2 GMEM + 2 SYSMEM -> +8% GMEM bias -> instant lock)',
)

# 4. Lower small-RP threshold from 5 to 3 draws.
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    'bool ignore_small_rp = !config.test(mod_flag::TUNE_SMALL) && rp_state->drawcall_count < 5 &&',
    'bool ignore_small_rp = !config.test(mod_flag::TUNE_SMALL) && rp_state->drawcall_count < 3 &&',
    'Lower ignore_small_rp threshold from 5 to 3 draws',
)

# 5. Skip attaching rp_entry completely once Energy-Aware profiled_algo is locked (0 BO alloc, 0 mutex, 0 GPU timestamps!).
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '   *rp_ctx = cb_ctx.attach_rp_entry(device, std::move(history_handle), config, rp_state->drawcall_count);',
    '''   bool skip_sample = false;
   if (!config.test(mod_flag::PREEMPT_OPTIMIZE) && !early_return_mode) {
      if ((config.is_enabled(algorithm::PROFILED) || config.is_enabled(algorithm::PROFILED_IMM)) &&
          history.profiled.is_locked()) {
         skip_sample = true;
      } else if (config.is_enabled(algorithm::BANDWIDTH) && !history.bandwidth.should_sample()) {
         skip_sample = true;
      }
   }
   if (!skip_sample)
      *rp_ctx = cb_ctx.attach_rp_entry(device, std::move(history_handle), config, rp_state->drawcall_count);''',
    'Skip GPU timestamp & BO allocation once Energy-Aware autotuner locks RP mode',
)
