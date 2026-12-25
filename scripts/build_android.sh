#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
mesa=$(cd "$1" && pwd)
target=${2:-android}
ndk="${ANDROID_NDK_HOME:?set ANDROID_NDK_HOME to an Android NDK}/toolchains/llvm/prebuilt/linux-x86_64/bin"
api=31
variant=$target
lto=()
# Mesa refuses LTO because it hides bugs, so packages built with it need one without it next to them.
lto_cflags=""
lto_ldflags=""
if [[ "${LTO:-0}" == 1 ]]; then
  variant="$target-lto"
  lto=(-Db_lto=true -Db_lto_mode=default -Dallow-broken-lto=true)
  lto_cflags="-flto=full -fwhole-program-vtables"
  lto_ldflags="-flto=full"
fi
work="$root/work/$variant"
out="$root/out/$variant"
rm -rf "$work" "$out"
mkdir -p "$work" "$out"
git -c advice.detachedHead=false clone -q --shared "$mesa" "$work/mesa"
python3 "$root/scripts/apply_patches.py" "$target" "$work/mesa" 2>&1 | tee "$work/patch.log"

cat > "$work/cross.ini" <<INI
[binaries]
ar = '$ndk/llvm-ar'
c = ['$ndk/aarch64-linux-android$api-clang']
cpp = ['$ndk/aarch64-linux-android$api-clang++', '-fno-exceptions', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables', '--start-no-unused-arguments', '-static-libstdc++', '--end-no-unused-arguments']
c_ld = '$ndk/ld.lld'
cpp_ld = '$ndk/ld.lld'
strip = '$ndk/llvm-strip'
pkg-config = ['env', 'PKG_CONFIG_LIBDIR=$ndk/pkg-config', '/usr/bin/pkg-config']

[host_machine]
system = 'android'
cpu_family = 'aarch64'
cpu = 'armv8'
endian = 'little'
INI

cat > "$work/native.ini" <<INI
[binaries]
c = '$ndk/clang'
cpp = '$ndk/clang++'
ar = '$ndk/llvm-ar'
strip = '$ndk/llvm-strip'
c_ld = '$ndk/ld.lld'
cpp_ld = '$ndk/ld.lld'
INI

pgo_cflags=""
pgo_ldflags=""
if [[ "${PGO_MODE:-none}" == "generate" ]]; then
  pgo_dir="${PGO_OUT_DIR:-/storage/emulated/0/Download/turnip_pgo}"
  pgo_cflags="-DTU_PGO_GENERATE -fprofile-generate=${pgo_dir}"
  pgo_ldflags="-fprofile-generate=${pgo_dir}"
elif [[ "${PGO_MODE:-none}" == "use" ]]; then
  : "${PGO_PROFILE:?set PGO_PROFILE to a .profdata file when PGO_MODE=use}"
  pgo_cflags="-fprofile-use=${PGO_PROFILE} -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date -fsplit-machine-functions"
  if [[ "${LTO:-1}" == "1" ]]; then
    pgo_ldflags="-Wl,-mllvm,-split-machine-functions"
  fi
fi
cflags="-D__ANDROID__ -O3 -march=armv8.5-a+fp16+dotprod+crypto+crc -mtune=cortex-a710 ${lto_cflags} ${pgo_cflags} -fno-plt -fno-math-errno -fno-trapping-math -ffunction-sections -fdata-sections -fomit-frame-pointer -fmerge-all-constants -Wno-error -Wno-deprecated-declarations -Wno-incompatible-pointer-types-discards-qualifiers -Wno-incompatible-pointer-types"
ldflags="${lto_ldflags} ${pgo_ldflags} -Wl,-O3,--lto-O3,-Bsymbolic-functions,--icf=safe,--gc-sections,--as-needed"
CFLAGS="$cflags" CXXFLAGS="$cflags -fno-rtti" LDFLAGS="$ldflags" meson setup "$work/build" "$work/mesa" \
  --cross-file "$work/cross.ini" --native-file "$work/native.ini" --prefix "$work/install" \
  -Dbuildtype=release -Db_ndebug=true -Dstrip=true "${lto[@]}" \
  -Dplatforms=android -Dplatform-sdk-version=36 -Dandroid-stub=true \
  -Dandroid-libbacktrace=disabled -Dgallium-drivers= -Dvulkan-drivers=freedreno -Dvulkan-beta=true \
  -Dfreedreno-kmds=kgsl -Degl=disabled -Dvideo-codecs= -Dperfetto=false -Dgpuvis=false -Dlibunwind=disabled -Dvalgrind=disabled
ninja -C "$work/build" -j "${BUILD_JOBS:-$(nproc)}" install
cp "$work/install/lib/libvulkan_freedreno.so" "$out/"
git -C "$work/mesa" rev-parse HEAD > "$out/mesa-commit"
