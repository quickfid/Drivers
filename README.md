# DroidDeck Turnip Drivers

Turnip (Mesa freedreno Vulkan) for DroidDeck. Every build fetches the latest Mesa main, applies the patch set in
`patches/`, and builds two drivers from that one Mesa commit: an Android driver (Adrenotools-style) and a Linux
ARM64 driver. Both ship in one bundle per release.

## Bundle

Each release publishes `DD-Turnip-vX.Y.Z.zip`, its `.sha256`, and `DD-Turnip-vX.Y.Z-source.tar.xz`:

```
manifest.json
android/libvulkan_freedreno.so
android/meta.json
linux/libvulkan_freedreno.so
linux/meta.json
NOTICE
LICENSES/GPL-3.0.txt
LICENSES/mesa/…
```

The patch set is distributed under GPL-3.0, so every release carries its Corresponding Source beside the
drivers: `-source.tar.xz` holds Mesa at the built commit (`mesa/`) and this repository at the commit that
built it (`drivers/`). `NOTICE` in the zip says where it is and which licenses apply.

| Path | Driver |
|---|---|
| `android/` | Android, bionic libc, NDK r26d, KGSL. `meta.json` is the Adrenotools format, so the directory loads as-is. |
| `linux/` | Linux ARM64, glibc, KGSL + MSM, Wayland/X11 WSI. `meta.json` records platform, libc, Mesa commit and library SHA-256. |

`manifest.json` indexes both drivers, so a loader picks one by platform:

```json
{
  "schemaVersion": 1,
  "package": "DD-Turnip",
  "version": "0.1.0",
  "tag": "DD-Turnip-v0.1.0",
  "mesa": { "version": "26.3.0-devel", "commit": "…", "source": "https://gitlab.freedesktop.org/mesa/mesa" },
  "drivers": {
    "android": { "path": "android", "library": "android/libvulkan_freedreno.so", "meta": "android/meta.json", "architecture": "aarch64", "libc": "bionic", "sha256": "…" },
    "linux":   { "path": "linux",   "library": "linux/libvulkan_freedreno.so",   "meta": "linux/meta.json",   "architecture": "aarch64", "libc": "glibc",  "sha256": "…" }
  }
}
```

Packaging refuses a bundle unless both libraries are AArch64, link the right libc, carry their platform markers
(IMapper5 gralloc on Android, Wayland and XCB WSI on Linux), and were built from the same Mesa commit. The
Android `minApi` is read from the library: the highest bionic symbol version it links (`LIBC_R` is Android 11,
API 30), never lower than 29, and packaging fails on any glibc symbol version.

## DD-Turnip-Emu

Each release also carries `DD-Turnip-Emu-vX.Y.Z.zip` and its `.sha256`, with the same version: the `android/`
driver from the bundle, byte for byte, packaged alone for Android emulators that install Adrenotools driver
packages (Switch emulators and other Android emulators with a custom driver picker).

```
meta.json
libvulkan_freedreno.so
NOTICE
LICENSE-GPL-3.0.txt
LICENSE-mesa-…
```

Every file sits at the zip root: some emulators' driver importers copy each entry into one folder without creating
subfolders, so a nested path makes the whole import fail.

```json
{
  "schemaVersion": 1,
  "name": "DD-Turnip-Emu v1.0.0",
  "description": "DroidDeck Turnip for Android emulators, Mesa 26.3.0-devel (…)",
  "author": "DroidDeck",
  "packageVersion": "1",
  "vendor": "Mesa",
  "driverVersion": "1.0.0",
  "minApi": 30,
  "libraryName": "libvulkan_freedreno.so"
}
```

It is published on this repository's release only, never on Drivers-CI, so DroidDeck never lists it. Its
Corresponding Source is the release's `DD-Turnip-vX.Y.Z-source.tar.xz`. The package layout and `meta.json`
fields follow the Adrenotools driver package format by [bylaws](https://github.com/bylaws/libadrenotools)
(`tools/ADPKG.md`) and the `meta.json` fields emulator driver installers read.

## DD-Turnip-A730

A separate Android build for Adreno 730 (Snapdragon 8 and 8+ Gen 1), made for Peanuts Native. It does not follow Mesa
main: `patches/a730/mesa-commit` pins the Mesa commit of Turnip 27.0.0-R2, because Peanuts Native reports striped
pictures on Adreno 7xx with the later 27.0.0-R3. `patches/a730/series.json` lists its patches: upstream fixes that matter
on A7xx gen1, backported, plus the parts of the main patch set this GPU needs.

`a730.yml` builds it on manual dispatch and publishes the pre-release `DD-Turnip-A730-v1.0.N` with two driver zips from
the same code. `DD-Turnip-A730-v1.0.N.zip` is built with link-time optimization, `DD-Turnip-A730-v1.0.N-noLTO.zip`
without. Mesa does not support LTO builds because their bugs are hard to trace, so if the first one crashes or draws
wrong, try the second before looking for a cause in the patches. `-f publish=false` only builds.

`scripts/a730_notes.py` writes the release notes: `patches/a730/release-notes.md`, then every patch of the series from its
`ru` text. Patches with the newest `added_after` version are listed as new.

The series leaves the choice between GMEM and sysmem to Mesa's autotuner: no bandwidth multiplier, and no generic clear,
which v1.0.4 had. A pass that samples what it draws is the exception, it must not use GMEM.

Some patches come from [Turnip Duo](https://github.com/chendo24/turnip-adreno722-duo) (Adreno 722, MIT license), ported
to this Mesa. Their headers name the original file.

Three patches come from Mesa MR 45752, which is not merged upstream yet: they fix GPU faults and wrong rendering its
author found on Adreno 725, the same generation. Drop them when `mesa-commit` moves to a Mesa that has them.

Early preamble stays off by default, as in the main series. `FD_DEV_FEATURES=has_early_preamble=1` turns it on for
testing only: it has corrupted rendering on this generation, and no one has checked it on Adreno 730. The shader cache is
keyed on that variable.

```sh
gh workflow run a730.yml
```

## Patch set

`patches/series.json` lists every patch in order, with its targets and a summary. The same file drives the
build and the release notes.

| Patch | Android | Linux |
|---|:-:|:-:|
| `scripts/gralloc_ubwc_detect.py` | ✓ | |
| `scripts/fix_a8xx_dev_info.py` | ✓ | ✓ |
| `scripts/apply_a8xx_gpus.py` | ✓ | ✓ |
| `scripts/apply_a8xx_cat4_rpt.py` | ✓ | ✓ |
| `scripts/apply_a850_tex_query_half.py` | ✓ | ✓ |
| `scripts/apply_a850_mova_delay.py` | ✓ | ✓ |
| `scripts/apply_a850_dpacc_delay.py` | ✓ | ✓ |
| `scripts/apply_a850_cs_linear_subgroups.py` | ✓ | ✓ |
| `scripts/apply_a850_single_sample_interp.py` | ✓ | ✓ |
| `scripts/apply_a7xx_gen1_quirks.py` | ✓ | ✓ |
| `scripts/add_aimapper_gralloc.py` + `aimapper/u_gralloc_aimapper.c` | ✓ | |
| `scripts/add_ubwc_swapchain_usage.py` | ✓ | |
| `scripts/a8xx_resolve_cr_cntl.py` | ✓ | ✓ |
| `scripts/a8xx_sp_hysteresis.py` | ✓ | ✓ |
| `scripts/a8xx_lrz_color_mask.py` | ✓ | ✓ |
| `scripts/autotune_bandwidth.py` | ✓ | ✓ |
| `scripts/android_ndk_compat.py` | ✓ | |
| `scripts/linux_kgsl_wsi.py` | | ✓ |
| `linux/0001` … `linux/0006` (mesh shaders, half-wave subgroups, A8XX cube, bindless and IB fixes, subgroup shuffle broadcast) | | ✓ |
| `lrz/0001` (A8XX LRZ flush before the next render pass) | ✓ | ✓ |
| `nir/0001` (32-bit SSBO offset wrap with pre-shifted strides, UE5 Nanite) | ✓ | ✓ |
| `tu/0001` (flushes before a render pass chain split across command buffers, UE5 indirect draws) | ✓ | ✓ |
| `scripts/tu_serialized_retained_nir.py` + `tu/0002` (retained link-time optimization NIR kept serialized, CS2 pipeline pre-warm) | ✓ | ✓ |
| `tu/0003` (oversized command stream BOs released on reset) | ✓ | ✓ |
| `tu/0004` (pipeline layout sets mapped to hardware slots, empty sets take none) | ✓ | ✓ |
| `linux/0007` (optional producer acquire fence for nested Wayland) | | ✓ |
| `scripts/apply_a850_draw_params.py` (A850 base vertex, base instance and draw index from VS input registers, register 0xa00a, multi-draw opcodes 0x9 / 0xa) | ✓ | ✓ |
| `tu/0005` (A8XX A2B10G10R10 alpha precision under KGSL) | ✓ | ✓ |
| `tu/0006` (device-local-only memory type for native Vulkan, off for translation layers) | ✓ | ✓ |
| `scripts/apply_a830_indexed_draw_split.py` (A830 / A831 Cyberpunk 2077 hang: long indexed draws split into chunks; skips itself once Mesa carries the fix) | ✓ | ✓ |
| `tu/0007` + `tu/0008` + `linux/0009` (VK_EXT_descriptor_heap and its 64-byte SSBO descriptors, both only with `TU_EXPERIMENTAL=descriptor_heap`) | ✓ | ✓ |
| `tu/0009` … `tu/0011` (draw state re-emitted after a static pipeline, early depth test for safe depth writes without LRZ, memory budget read at most every 100 ms) | ✓ | ✓ |

A script whose anchor no longer matches Mesa main exits non-zero and a `.patch` that no longer applies fails
`git apply`, so upstream drift fails the build instead of shipping a driver without the fix. The `Check`
workflow applies the whole set to the current Mesa main on every push.

The RedMagic UBWC swapchain and IMapper5 gralloc work is by [Leb-Sun](https://github.com/Leb-Sun). The A8XX resolve, hysteresis and LRZ color-mask
register patches are adapted from [Vauzi-17/710](https://github.com/Vauzi-17/710). The A845 / A850 category-4
repeat workaround is by [misakayuuki](https://github.com/misakayuuki). The A850 texture query fix (16-bit getsize / getinfo / getlod destinations) is by
[DeadmanDog](https://github.com/DeadmanDog). The SSBO offset wrap and render pass chain
flush fixes are by [K11MCH1](https://github.com/K11MCH1). The A8XX buffer descriptor size fix by
[airidosas252](https://github.com/airidosas252) is now in Mesa main
([`5b2db4b8`](https://gitlab.freedesktop.org/mesa/mesa/-/commit/5b2db4b8)) and no longer carried here. The A8XX A2 alpha precision fix is adapted from Igalia's
[Mesa MR 45973](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/45973), enabled for every program
instead of only DXVK and VKD3D. The A850 draw-parameter fix (vertex-shader input registers through register
0xa00a and the multi-draw opcodes, read from a recording of the proprietary driver) is by
[The412Banner](https://github.com/The412Banner) from [Banners-Turnip](https://github.com/The412Banner/Banners-Turnip); the A850
microcode limitation it covers was found by [maxjivi05](https://github.com/maxjivi05) (#49). The A830 / A831 Cyberpunk 2077 hang workaround (indexed draws split into 6144-index chunks) is by Artem Peshkov
([Hugo223](https://gitlab.freedesktop.org/Hugo223), [`c5f5d6f0`](https://gitlab.freedesktop.org/Hugo223/mesa/-/commit/c5f5d6f055e1de648bbf0e2707d4d763ecc33703),
[Mesa issue #17166](https://gitlab.freedesktop.org/mesa/mesa/-/work_items/17166)), carried here until Mesa merges it. VK_EXT_descriptor_heap is Connor Abbott's
[Mesa MR 45146](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/45146), rebased onto this patch set and carried here until Mesa merges it. The draw-state, early depth and memory budget fixes are by Brian Degenhardt ([bmdhacks](https://github.com/bmdhacks)) from [armsx2-turnip](https://github.com/bmdhacks/armsx2-turnip).

## Nested Wayland acquire fence

The Linux WSI can attach a real producer sync file to the current Wayland buffer when the session explicitly
opts in and the compositor advertises `droiddeck_game_frame_acquire_v1`. Standard Wayland syncobj still wins
when both sides support it. Without opt-in, negotiation, or a transferable sync file, presentation follows the
existing path; this extension does not change buffer release. The Android driver and ordinary X11 are unchanged.

The Linux acquire-fence PR check cross-builds the DD-Turnip v1.2.0 Mesa pin and uploads a Linux-only test
artifact. It runs the wire and descriptor-lifetime checks against the patched source. It does not publish a
release or activate the feature on a device. The v1.1.0 Thor results in the
[DroidDeck investigation](https://github.com/Droid-Deck/DroidDeck/pull/3636) are a prototype baseline, not
hardware validation of this v1.2.0 producer.

## Versioning

Tags are `DD-Turnip-vX.Y.Z`. The next version comes from the highest published (non-draft, non-prerelease)
`DD-Turnip-v*` release:

| Trigger | Rule | Examples |
|---|---|---|
| No release yet | `0.1.0` | → `0.1.0` |
| Weekly schedule, or manual run without Hotfix | minor + 1, patch reset; minor 9 rolls into the next major | `0.1.0` → `0.2.0`, `0.1.5` → `0.2.0`, `0.9.0` → `1.0.0`, `1.9.3` → `2.0.0` |
| Manual run with Hotfix | patch + 1 | `0.1.0` → `0.1.1` → `0.1.2`, `0.9.0` → `0.9.1` |

An unpromoted prerelease does not count, so the next build with the same version replaces it.

## Release notes

- `0.1.0` lists the Turnip, Vulkan runtime and gralloc commits merged into Mesa main in the 30 days up to the
  build commit.
- Later releases read the previous release's Mesa commit from its notes and list every upstream commit between
  the two builds, with the Turnip, Vulkan runtime and gralloc commits called out and a GitLab compare link.
- Every release lists the patches applied, per target.

## Workflows

- `release.yml` runs every Wednesday at 12:00 UTC and on manual dispatch (`Hotfix` and `Prerelease` checkboxes).
  A scheduled run only builds when Mesa main has Turnip, Vulkan runtime or gralloc commits since the last release
  or prerelease, or this repository changed (`scripts/turnip_changed.py`). When a scheduled run fails, usually
  because a patch no longer applies, it opens an issue (or comments on the open one), and the next scheduled
  build closes it. A successful scheduled or manual run publishes straight to Drivers-CI as the latest release.
  `Prerelease` runs publish a prerelease here only, which DroidDeck never sees; `promote.yml` publishes an
  approved prerelease to Drivers-CI and marks it latest. It resolves the
  version and the Mesa main commit, builds Android and Linux in parallel from that commit, packages and verifies
  the bundle, and publishes the release here and to the public
  [Droid-Deck/Drivers-CI](https://github.com/Droid-Deck/Drivers-CI), which carries only the release assets
  (bundle, `.sha256`, source archive) and is where DroidDeck downloads drivers from. `DD-Turnip-Emu` stays on this repository's release. Publishing there needs the `DRIVERS_CI_TOKEN` secret:
  a fine-grained token with Contents read and write on Drivers-CI.
- `Publish` off runs the whole build and packaging and keeps `dist/` and the notes as a run artifact, without
  creating a release or touching Drivers-CI.
- `promote.yml` runs on manual dispatch with the prerelease tag, copies its assets and notes to Drivers-CI and
  marks it the latest release in both repositories.
- `check.yml` runs the version tests and applies the patch set to Mesa main on every push and pull request.

```sh
gh workflow run release.yml
gh workflow run release.yml -f hotfix=true
gh workflow run release.yml -f prerelease=true
gh workflow run release.yml -f publish=false
gh workflow run promote.yml -f tag=DD-Turnip-v0.4.0
```

## Local build

```sh
./build.sh 0.1.0
```

Fetches Mesa main (`MESA_REF` selects another ref), builds both drivers under `work/` and writes
`dist/DD-Turnip-v0.1.0.zip` and `dist/DD-Turnip-Emu-v0.1.0.zip` with their `.sha256` and the source archive. Requirements: meson ≥ 1.5, ninja, Python with mako and PyYAML, flex, bison,
`ANDROID_NDK_HOME` pointing at an Android NDK, and `aarch64-linux-gnu-gcc`/`g++`/binutils with a host
`wayland-scanner` for the Linux cross build. The Linux sysroot is assembled from Ubuntu 24.04 arm64 packages
without root (`scripts/linux_sysroot.sh`); set `LINUX_SYSROOT` to reuse one.

## License

GPL-3.0, see `LICENSE`.
