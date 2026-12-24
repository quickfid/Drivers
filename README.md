# Turnip A730 — Оптимизированный Vulkan-драйвер для Snapdragon 8 / 8+ Gen 1

Кастомный драйвер **Mesa Turnip** для графических ускорителей **Adreno 730 / 725** (`a7xx gen1`, Snapdragon 8 Gen 1 и 8+ Gen 1), собранный и настроенный специально под **Peanuts Native** (Android 12–15+, `minApi: 31`).

> **Основа проекта:** репозиторий создан на базе **[DD-Turnip (`Droid-Deck/Drivers`)](https://github.com/Droid-Deck/Drivers)** и переведён на свежую ветку **Mesa `main`** ([`37685b9c3e`](https://gitlab.freedesktop.org/mesa/mesa/-/commit/37685b9c3e315ed372fd2415a8270c52450d0c0a)).

👉 **[Скачать последний релиз (Turnip A730)](https://github.com/quickfid/Drivers/releases/latest)**

---

## Какой файл выбрать

| Архив | Назначение |
|---|---|
| `Turnip-A730-vX.Y.Z.zip` | **Основной (рекомендуется)** — сборка с **ThinLTO** и оптимизациями линковщика под Cortex-X2 |
| `Turnip-A730-vX.Y.Z-noLTO.zip` | **Запасной** — тот же код без LTO (если в редкой игре появятся вылеты или артефакты) |

## Установка в Peanuts Native

1. Скачайте нужный `.zip` из раздела [Releases](https://github.com/quickfid/Drivers/releases/latest) (распаковывать **не нужно**).
2. В Peanuts Native перейдите в **Settings › Graphics › GPU driver › From a file › Pick a zip file** и выберите архив.
3. Уберите старые ручные переменные `TU_AUTOTUNE_ALGO`, `TU_DEBUG` и `FD_DEV_FEATURES`, если задавали их ранее.
4. При первом запуске игры кэш шейдеров пересоберётся заново — сравнивайте FPS, фреймтайм и нагрев со второго запуска.

---

## Ключевые оптимизации и отличия от стокового Turnip

### Сборка и компилятор (под Snapdragon 8+ Gen 1 / Cortex-X2)
- **Android NDK r28 (Clang 19)** + **ThinLTO** (`-Db_lto_mode=thin`).
- Флаги под архитектуру процессора: `-O3 -march=armv8.2-a+fp16+dotprod -mtune=cortex-x2 -fno-plt -fno-math-errno -fno-trapping-math -fno-rtti -ffunction-sections -fdata-sections -fomit-frame-pointer -fmerge-all-constants`.
- Оптимизации линковщика: `-Wl,-O3,--lto-O3,-Bsymbolic-functions,--icf=safe,--gc-sections,--as-needed`.
- Облегчённая Vulkan-only KGSL сборка (`-Db_ndebug=true`, отключены `perfetto`, `gpuvis`, `libunwind`, `valgrind`, `egl`, `gallium`).

### Авторские доработки под Adreno 730 и Peanuts Native
- **Lock-free userspace-кэш завершённых GPU timestamps (`tu_knl_kgsl.cc`):** убирает лишние `ioctl`-запросы в ядро при частых опросах `vkGetFenceStatus` / `vkWaitForFences` / timeline.
- **Zero-alloc `vkQueueSubmit` (`tu_knl_kgsl.cc`):** переиспользуемый `thread_local` буфер команд вместо `malloc`/`free` на каждом сабмите.
- **Fast-path `kgsl_syncobj_merge()`:** ускоренный путь для 0–1 wait-семафоров (~95% сабмитов эмулятора).
- **Нативное управление частотой и приоритетом GPU:** включены `KGSL_CONTEXT_PWR_CONSTRAINT`, `KGSL_CMDBATCH_PWR_CONSTRAINT`, повышенный игровой приоритет очереди KGSL (`5`) и тип контекста `KGSL_CONTEXT_TYPE_VK` (с безопасным fallback).
- **Стабильный автотюнер GMEM (`tu_autotune.cc`):** снят +10% штраф GMEM (`11 → 10`), добавлен **15% гистерезис** переключения GMEM ↔ SYSMEM, снижен порог малых проходов (`5 → 3` draw calls) и включено прореживание замеров **1 из 8 кадров** после прогрева (~-87% лишних `ZPASS_DONE` и блокировок `suballoc_mutex`).
- **Стартовый чанк командного буфера 64 КБ (`tu_cs.cc`):** меньше дробления тяжёлых сцен на мелкие IB-цепочки.

### Свежие патчи из Mesa (Merge Requests) и ARMSX2 / DD-Turnip
- **[Mesa MR !45752](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/45752)** — фиксы A7xx gen1 (`QCTDD07073560`, `alias.tex`, FS-only prefetch) с вновь включёнными аппаратными **`early_preamble`** и **`scalar_predicates`**.
- **[Mesa MR !47740](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47740)** — общее состояние констант шейдеров (`tu_graphics_pipeline` уменьшен в **4.2×**, `tu_compute_pipeline` в **8.9×**).
- **[Mesa MR !47572](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47572)** — пул субаллокаторов GPU-памяти для пайплайнов.
- **[Mesa MR !47732](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47732)** *(Qualcomm)* — правильный порядок кэшированных типов памяти Vulkan.
- **[Mesa MR !47479](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47479)** — поддержка `sparseResidencyImage2D` на Adreno 725 / 730.
- **[Mesa MR !43714](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/43714)** и **[MR !47371](https://gitlab.freedesktop.org/mesa/mesa/-/merge_requests/47371)** — отмена лишнего `flush` кэша в `sysmem` без resolve и сохранение аппаратного **LRZ** на разреженных MRT.
- **ARMSX2 Turnip & DD-Turnip:** Early-Z без LRZ (`tu/0010`), кэш `/proc/meminfo` раз в 100 мс (`tu/0011`), освобождение раздутых CS BO (`tu/0003`), сжатый retained NIR (`tu/0002`), отдельный `DEVICE_LOCAL`-only тип памяти (`tu/0006`), переотправка dynamic draw state (`tu/0009`).
- **Android 15 Gralloc / UBWC:** IMapper5 SP-HAL бэкенд и UBWC swapchain (от Leb-Sun).

---

## Советы для максимально ровного фреймтайма в Peanuts Native
- При игре с ограничением **30 FPS** (например, *The Legend of Zelda: Breath of the Wild*) переключение экрана телефона в **60 Гц** убирает системную «пилу» SurfaceFlinger/HWC (25/42 мс) и даёт ровные 33.3 мс.
- Если в движении хочется ещё ниже нагрев, отключите **Use fast cores** в настройках графики и **Full vegetation** в параметрах игры.

## Благодарности и лицензия
- **[Droid-Deck (`DD-Turnip`)](https://github.com/Droid-Deck/Drivers)** — базовая инфраструктура сборки, патчей и упаковки.
- **Mesa / Freedreno / Turnip** — основной код Vulkan-драйвера (MIT).
- **Brian Degenhardt (`armsx2-turnip`)** — оптимизации Early-Z, кэша `/proc/meminfo` и CS BO.
- **Leb-Sun** — IMapper5 и UBWC swapchain для современного Android.

Сам драйвер Mesa распространяется под лицензией MIT; набор патчей и скриптов сборки — под **GPL-3.0** (`LICENSES/GPL-3.0.txt`).
