# Turnip A730

Кастомный Vulkan-драйвер **Mesa Turnip** для **Adreno 730 / 725** (Snapdragon 8 и 8+ Gen 1, `a7xx gen1`, Android 15+), оптимизированный под **Peanuts Native** и другие Vulkan-эмуляторы с упором на стабильный фреймтайм, минимальный нагрев и 100% точность картинки (полный FP32).

> **Основа:** форк и развитие **[DD-Turnip (Droid-Deck/Drivers)](https://github.com/Droid-Deck/Drivers)**, перенесённый на актуальный **Mesa `main`** (`37685b9c3e`).

## Скачать последнюю версию

👉 **[Releases — Turnip A730 v1.0.27 (Latest)](https://github.com/quickfid/Drivers/releases/latest)**

- **`Turnip-A730-v1.0.27.zip`** — основная сборка с **ThinLTO** (рекомендуется).
- **`Turnip-A730-v1.0.27-noLTO.zip`** — запасная сборка без LTO (на случай редкой несовместимости).

## Ключевые оптимизации

- **Свежий Mesa `main` (`37685b9c3e`)** + **Android NDK r28 (Clang 19)**, **ThinLTO**, `-march=armv8.2-a+fp16+dotprod -mtune=cortex-x2`.
- **Компилятор `ir3` для Adreno 730:**
  - `MR !45752` + `MR !46556` + **Wave128 Early-Preamble Hoisting** — полноценный и защищённый аппаратный `early_preamble` + `scalar_predicates` на A7xx gen1.
  - `MR !47680` — фикс планировщика `ir3` (меньше расход регистров и spilling).
  - `MR !47716` — uniform read-only SSBO через `ldib` (UCHE) вместо перегрузки TP.
  - `MR !37924` (`ir3_opt_absneg`, Igalia) — сворачивание `-x` и `|x|` в модификаторы ALU.
  - `MR !47185` + `MR !47665` — быстрее компиляция шейдеров и компактный спиллер.
- **KGSL, GMEM и синхронизация:** lock-free кэш timestamp, zero-alloc `thread_local` submit, `KGSL_CONTEXT_PWR_CONSTRAINT` с fallback, чанк CS 64 КБ, fast-path в `kgsl_syncobj_merge()`, автотюнер GMEM с 15% гистерезисом и прореживанием замеров `1/8`.
- **Пайплайны, память, LRZ и Android 15:** `MR !47740` (пайплайн в 4.2× меньше), `MR !47572` (пул субаллокаторов), `MR !47732`, `MR !47479` (`sparseResidencyImage2D`), `MR !43714`, `MR !47371` (LRZ на sparse MRT), сжатый `retained NIR`, `IMapper5`, `UBWC swapchain`, Early-Z без LRZ, кэш `MemAvailable`.

## Установка (Peanuts Native)

1. Скачайте `.zip` из раздела [Releases](https://github.com/quickfid/Drivers/releases/latest) (распаковывать не нужно).
2. Откройте **Settings › Graphics › GPU driver › From a file › Pick a zip file**.
3. Первый запуск пересоберёт кэш шейдеров; оценивайте плавность и энергопотребление со второго запуска.

## Благодарности

- **[Droid-Deck/Drivers (DD-Turnip)](https://github.com/Droid-Deck/Drivers)** — базовая инфраструктура сборки и патчи для A730/Android.
- **Mesa / Freedreno / Turnip / Igalia** — основной драйвер и открытые Merge Request'ы.
