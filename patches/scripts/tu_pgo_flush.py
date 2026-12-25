#!/usr/bin/env python3
"""Add Android-safe LLVM PGO profile flushing (active ONLY when -DTU_PGO_GENERATE is set).

Android apps rarely call exit(0) cleanly; they stay alive or get SIGKILLed.
When TU_PGO_GENERATE is defined during a PGO instrumentation build, flush
__llvm_profile_write_file() periodically every 10,000 KGSL submits (~15-20s)
and on tu_DestroyDevice(). Compiles to zero code in normal/PGO-use builds.
"""
from pathlib import Path

# 1) tu_device.cc: flush on tu_DestroyDevice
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
#endif

""" + anchor_dev + """

#ifdef TU_PGO_GENERATE
   __llvm_profile_write_file();
#endif"""

assert anchor_dev in dev_src, "tu_DestroyDevice anchor not found"
if "TU_PGO_GENERATE" not in dev_src:
    dev_path.write_text(dev_src.replace(anchor_dev, replacement_dev, 1))
    print("Patched src/freedreno/vulkan/tu_device.cc for PGO flush")

# 2) tu_knl_kgsl.cc: periodic flush every 10,000 submits (~15-20s gameplay)
kgsl_path = Path("src/freedreno/vulkan/tu_knl_kgsl.cc")
kgsl_src = kgsl_path.read_text()
anchor_kgsl_fn = """static VkResult
kgsl_queue_submit(struct tu_queue *queue, void *_submit,"""
anchor_kgsl = """   struct tu_kgsl_queue_submit *submit =
      static_cast<struct tu_kgsl_queue_submit *>(_submit);"""

replacement_kgsl_fn = """#ifdef TU_PGO_GENERATE
extern "C" int __llvm_profile_write_file(void);
#endif

""" + anchor_kgsl_fn

replacement_kgsl = anchor_kgsl + """

#ifdef TU_PGO_GENERATE
   {
      static uint32_t tu_pgo_submit_cnt = 0;
      static volatile int tu_pgo_flushing = 0;
      if ((__atomic_add_fetch(&tu_pgo_submit_cnt, 1, __ATOMIC_RELAXED) % 10000u) == 0u) {
         if (!__atomic_exchange_n(&tu_pgo_flushing, 1, __ATOMIC_ACQUIRE)) {
            __llvm_profile_write_file();
            __atomic_store_n(&tu_pgo_flushing, 0, __ATOMIC_RELEASE);
         }
      }
   }
#endif"""

assert anchor_kgsl_fn in kgsl_src, "kgsl_queue_submit fn anchor not found"
assert anchor_kgsl in kgsl_src, "kgsl_queue_submit anchor not found"
if "TU_PGO_GENERATE" not in kgsl_src:
    kgsl_src = kgsl_src.replace(anchor_kgsl_fn, replacement_kgsl_fn, 1)
    kgsl_src = kgsl_src.replace(anchor_kgsl, replacement_kgsl, 1)
    kgsl_path.write_text(kgsl_src)
    print("Patched src/freedreno/vulkan/tu_knl_kgsl.cc for periodic PGO flush")
