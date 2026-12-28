#!/usr/bin/env python3
"""Add Android-safe LLVM PGO profile flushing (active ONLY when -DTU_PGO_GENERATE is set).

Calls __llvm_profile_reset_counters() immediately after __llvm_profile_write_file()
so LLVM's %m online-merge mode accumulates counts linearly instead of doubling
existing counters exponentially on every periodic flush.
"""
from pathlib import Path

# 1) tu_device.cc: flush + reset on tu_DestroyDevice
dev_path = Path("src/freedreno/vulkan/tu_device.cc")
dev_src = dev_path.read_text()
anchor_dev = """VKAPI_ATTR void VKAPI_CALL
tu_DestroyDevice(VkDevice _device, const VkAllocationCallbacks *pAllocator)
{
   VK_FROM_HANDLE(tu_device, device, _device);

   if (!device)
      return;"""

replacement_dev = """#ifdef TU_PGO_GENERATE
extern "C" int __llvm_profile_write_file(void);
extern "C" void __llvm_profile_reset_counters(void);
#endif

""" + anchor_dev + """

#ifdef TU_PGO_GENERATE
   __llvm_profile_write_file();
   __llvm_profile_reset_counters();
#endif"""

assert anchor_dev in dev_src, "tu_DestroyDevice anchor not found"
if "TU_PGO_GENERATE" not in dev_src:
    dev_path.write_text(dev_src.replace(anchor_dev, replacement_dev, 1))
    print("Patched src/freedreno/vulkan/tu_device.cc for PGO flush+reset")

# 2) tu_knl_kgsl.cc: periodic flush+reset every 30,000 submits (~45s gameplay)
kgsl_path = Path("src/freedreno/vulkan/tu_knl_kgsl.cc")
kgsl_src = kgsl_path.read_text()
anchor_kgsl = """static VkResult
kgsl_queue_submit(struct tu_queue *queue, void *_submit,
                  struct vk_sync_wait *waits, uint32_t wait_count,
                  struct vk_sync_signal *signals, uint32_t signal_count,
                  struct tu_u_trace_submission_data *u_trace_submission_data)
{
   struct tu_kgsl_queue_submit *submit =
      static_cast<struct tu_kgsl_queue_submit *>(_submit);"""

replacement_kgsl = """#ifdef TU_PGO_GENERATE
extern "C" int __llvm_profile_write_file(void);
extern "C" void __llvm_profile_reset_counters(void);

static __attribute__((noinline)) void
tu_pgo_on_submit(void)
{
   static uint32_t tu_pgo_submit_cnt = 0;
   static volatile int tu_pgo_flushing = 0;
   if ((__atomic_add_fetch(&tu_pgo_submit_cnt, 1, __ATOMIC_RELAXED) % 30000u) == 0u) {
      if (!__atomic_exchange_n(&tu_pgo_flushing, 1, __ATOMIC_ACQUIRE)) {
         __llvm_profile_write_file();
         __llvm_profile_reset_counters();
         __atomic_store_n(&tu_pgo_flushing, 0, __ATOMIC_RELEASE);
      }
   }
}
#endif

""" + anchor_kgsl + """

#ifdef TU_PGO_GENERATE
   tu_pgo_on_submit();
#endif"""

assert anchor_kgsl in kgsl_src, "kgsl_queue_submit anchor not found"
if "TU_PGO_GENERATE" not in kgsl_src:
    kgsl_path.write_text(kgsl_src.replace(anchor_kgsl, replacement_kgsl, 1))
    print("Patched src/freedreno/vulkan/tu_knl_kgsl.cc for periodic PGO flush+reset")
