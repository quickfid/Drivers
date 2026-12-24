from mesa_edit import replace

# 1. Add atomic last_mode (hysteresis) and sample_counter (1-in-8 sampling throttle after warmup) to bandwidth_algo.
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

# 2. Add should_sample() helper right after update().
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
    'Add 1-in-8 autotune sampling throttle after 8-frame warmup',
)

# 3. Remove +10% GMEM penalty (11 -> 10) and add 15% switching hysteresis.
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '''         gmem_bandwidth = (gmem_bandwidth * 11 + total_draw_call_bandwidth) / 10;

         bool select_sysmem = sysmem_bandwidth <= gmem_bandwidth;
         render_mode mode = select_sysmem ? render_mode::SYSMEM : render_mode::GMEM;''',
    '''         gmem_bandwidth = (gmem_bandwidth * 10 + total_draw_call_bandwidth) / 10;

         int8_t prev = last_mode.load(std::memory_order_relaxed);
         bool select_sysmem;
         if (prev == 0) {
            /* Currently GMEM: switch to SYSMEM only when SYSMEM is at least 15% cheaper. */
            select_sysmem = (sysmem_bandwidth * 100) <= (gmem_bandwidth * 85);
         } else if (prev == 1) {
            /* Currently SYSMEM: switch back to GMEM when GMEM is at least 15% cheaper. */
            select_sysmem = (gmem_bandwidth * 100) >= (sysmem_bandwidth * 85);
         } else {
            select_sysmem = sysmem_bandwidth <= gmem_bandwidth;
         }
         last_mode.store(select_sysmem ? 1 : 0, std::memory_order_relaxed);
         render_mode mode = select_sysmem ? render_mode::SYSMEM : render_mode::GMEM;''',
    'GMEM bandwidth 11->10 + 15% hysteresis in bandwidth_algo',
)

# 4. Lower small-RP threshold from 5 to 3 draws.
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    'bool ignore_small_rp = !config.test(mod_flag::TUNE_SMALL) && rp_state->drawcall_count < 5 &&',
    'bool ignore_small_rp = !config.test(mod_flag::TUNE_SMALL) && rp_state->drawcall_count < 3 &&',
    'Lower ignore_small_rp threshold from 5 to 3 draws',
)

# 5. Skip attaching rp_entry (BO suballoc + ZPASS_DONE events) on 7 of 8 frames in steady-state BANDWIDTH mode.
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '   *rp_ctx = cb_ctx.attach_rp_entry(device, std::move(history_handle), config, rp_state->drawcall_count);',
    '''   bool skip_sample = config.is_enabled(algorithm::BANDWIDTH) &&
                      !config.test(mod_flag::PREEMPT_OPTIMIZE) &&
                      !early_return_mode &&
                      !history.bandwidth.should_sample();
   if (!skip_sample)
      *rp_ctx = cb_ctx.attach_rp_entry(device, std::move(history_handle), config, rp_state->drawcall_count);''',
    'Throttle steady-state BANDWIDTH autotune GPU sampling to 1-in-8 frames',
)
