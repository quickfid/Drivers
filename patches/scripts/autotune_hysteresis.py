from mesa_edit import replace

# 1. Add atomic last_mode field to bandwidth_algo for GMEM/SYSMEM hysteresis.
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    '''   struct bandwidth_algo {
    private:
      exponential_average<uint32_t> mean_samples_passed;''',
    '''   struct bandwidth_algo {
    private:
      exponential_average<uint32_t> mean_samples_passed;
      std::atomic<int8_t> last_mode { -1 };''',
    'Add last_mode state for GMEM/SYSMEM hysteresis',
)

# 2. Remove +10% GMEM penalty (11 -> 10) and add 15% switching hysteresis to stop frame-to-frame mode flapping.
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

# 3. Allow small render passes with 3-4 draws to be tuned instead of blindly forced to SYSMEM.
replace(
    'src/freedreno/vulkan/tu_autotune.cc',
    'bool ignore_small_rp = !config.test(mod_flag::TUNE_SMALL) && rp_state->drawcall_count < 5 &&',
    'bool ignore_small_rp = !config.test(mod_flag::TUNE_SMALL) && rp_state->drawcall_count < 3 &&',
    'Lower ignore_small_rp threshold from 5 to 3 draws',
)
