# Turnip A730

👉 **[Download Latest Release — Turnip A730 v1.0.60](https://github.com/quickfid/Drivers/releases/latest)**

<details open>
<summary><b>🇷🇺 Русский</b></summary>

Vulkan-драйвер **Mesa Turnip** на базе **[DD-Turnip](https://github.com/Droid-Deck/Drivers)** и **Mesa `main` (`37685b9c3e`)** для **Adreno 730 / 725** (Android 15+).

### Почему Turnip A730

- **100% честная графика (`FP32`):** никаких даунгрейдов точности, отключённых эффектов или спидхаков — нативная картинка во всей библиотеке Nintendo Switch, хоумбрю, DXVK и VKD3D.
- **Быстрее стоковых и сторонних сборок Turnip:** в реальных замерах на POCO F5 Pro обходит `Turnip_A6xx_A7xx_P1-Fix` по барьерам CPU (**`-52%`**), рендер-пассам (**`-27%`**), `vkQueueSubmit` (**`-33%`**) и времени GPU/кадра (**`-1.7 мс`**).
- **Минимальная нагрузка на CPU-энкодер:** глубокая переработка горячего пути `tu_cmd_buffer` и `tu_descriptor_set` (ленивые input-аттачменты, переиспользование `push_set` без `malloc/free`, снятие лишних мьютексов и пустых draw-state).
- **Чистый мульти-игровой PGO без регрессий:** линейный профиль по реальным прогонам *BotW* (30 к/с, 45%) и *Super Mario Odyssey* (60 к/с, 55%) с **`0` промахов хэша** в горячих функциях энкодера.
- **Проверенная стабильность в долгих сессиях:** в 33-минутном тесте *BotW* драйвер **82.8%** времени держал рабочие частоты без жёсткого троттлинга (`1440 МГц` всего `0.5%`), прошёл **21.5 минуты подряд без единого дропа** и не допустил утечек ОЗУ (`2577 → 2173 МБ`).

### Выбор файла и совместимость

| Файл | LTO | PGO | Для каких устройств и задач |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.0.60.zip`** | Да | Да | **Основной** для **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** — максимум плавности и минимум нагрева *(PGO: BotW + Mario)* |
| **`Turnip-A730-v1.0.60-noPGO.zip`** | Да | Нет | **Универсальный** для любых игр и совместимых **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.0.60-noLTO.zip`** | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| **`Turnip-A730-v1.0.60-noLTO-noPGO.zip`** | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

> Не поддерживаются: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(нет `ARMv8.5-A`)* и **SD 8 Elite** *(Adreno 830)*.

### Результаты тестов

*POCO F5 Pro (Snapdragon 8+ Gen 1 / Adreno 730, Android 15), Peanuts Native, 1.0x + SGSR1, стандартный `chunk=150/150`, режим полёта, яркость 80%.*

**The Legend of Zelda: Breath of the Wild** *(30 к/с, тяжёлый маршрут)*

| Показатель | `v1.0.45` | `v1.0.56` | **Новая (`v1.0.60`)** |
| :--- | :--- | :--- | :--- |
| **Средний FPS** | `30.20` к/с | `30.16` к/с | **`30.13` к/с** *(1% Low `26.85`)* |
| **Статтеры / пропуски** | `3` за 10 мин | `6` за 17 мин | **`4` за 9.7 мин** *(6+ мин подряд 0 кадров >45 мс)* |
| **Сумма CPU Vulkan (`TOTAL Vk`)** | — | `6.38 мс` | **`6.10 мс` (-4.4%)** |
| **Отправка чанков (`part submits`)** | — | `1.41 мс` *(25.6 мкс)* | **`1.28 мс` *(24.0 мкс, -6.5%; при 2342 МГц -17.8%)*** |
| **Рендер-пассы (`passes`)** | `5168` такт/пасс | `0.97 мс` *(2.51 мкс)* | **`0.92 мс` *(2.40 мкс, -4.4%; при 1996 МГц -8.5%)*** |
| **Вызовы `draws` (CPU)** | `876` такт/вызов | `0.46 мкс/вызов` | **`0.46 мкс/вызов`** *(100% PGO сохранено)* |
| **Барьеры драйвера (CPU)** | `0.52 мкс` | `0.23 мкс` | **`0.23 мкс` (-60% к `v1.0.45`, -52% к `P1-Fix`)** |
| **Очередь энкодера (`drain`)** | — | `0.45 мс` | **`0.38 мс` (-15.5%)** |
| **Ожидание ядра (`waitCore R/E`)** | — | `0.43 / 2.17 мс` | **`0.36 / 1.99 мс`** |
| **Среднее потребление** | `~4.2 Вт` | `4.26–4.46 Вт` | **`4.46 Вт`** *(пик SoC `76 °C`, `0%` троттлинга `1440 МГц`)* |
| **Прогрев кэша (2-й запуск)** | `0.4 с` | `0.4 с` | **`0.4 с`** *(0 ошибок)* |

**Super Mario Odyssey** *(60 к/с, 10 мин)*

| Показатель | `v1.0.45` | **Новая (`v1.0.60`)** |
| :--- | :--- | :--- |
| **Средний FPS** | `60.2–60.3` к/с | **`60.22` к/с** *(1% Low `49.38`)* |
| **Пропуски кадров** | `28–48` | **`19` (-32…60%)** |
| **Нагрузка GPU (`p50`)** | `8.05–9.40 мс` | **`7.80 мс`** |
| **Нагрузка GPU (`p90`)** | `10.15–10.40 мс` | **`9.50 мс` (-0.65…0.90 мс)** |
| **Полный цикл кадра (`p90`)** | `16.30–16.95 мс` | **`15.80 мс` (-0.50…1.15 мс)** |
| **Рендер-пассы (CPU)** | `3519–3544` такт/пасс | **`3345` такт/пасс (-5%)** |
| **Барьеры драйвера (CPU)** | `0.47–0.49 мкс` | **`0.33 мкс` (-33%)** |
| **Среднее потребление** | — | **`3.28 Вт`** *(~6 ч от заряда)* |
| **Пиковая температура SoC** | — | **`64 °C`** *(0% троттлинга)* |

### Собственные доработки

- **CPU-энкодер, рендер-пассы и сброс команд (`tu_cmd_buffer` / `tu_descriptor_set`):**
  - *Новое в `v1.0.60`:* ленивые input-аттачменты dynamic rendering (убирает ~774 лишние сборки таблиц и ~200 КБ патчинга/кадр в *BotW*, с PGO-безопасным `__attribute__((noinline))` хелпером; полная поддержка `VkRenderPass`, `custom_resolve`, secondary CB и `resuming`).
  - *Новое в `v1.0.60`:* zero-realloc переиспользование `push_set.mapped_ptr` (минус ~55 пар `vk_free`/`vk_realloc` за кадр с соблюдением `RELEASE_RESOURCES_BIT`) и условный захват глобального мьютекса `vis_stream_suballocator_mtx` (минус ~55 блокировок/кадр).
  - CPU-энкодер v3: точный dirty-фильтр `tu_emit_draw_state` (минус ~3000 холостых вызовов/кадр), `dyn_dirty` fast-path, слияние двойного `CP_SET_DRAW_STATE`, пропуск пустых `HS/DS/GS/fs_params` и неактивных стадий констант, ленивый FDM `patchpoints_ctx` (0 аллокаций/пасс), ускоренный `Push Descriptors`, пропуск повторных `BindVertexBuffers2`.
- **Компилятор `ir3` и GPU Adreno 730:**
  - Адаптивный `Wave128` v2 (`≤64` compute → `Wave64` + скоринг по `SHPS`-преамбуле, дивергенции, `EFU` и `OPC_KILL`, 100% FP32).
  - Полное 2.0x масштабирование `Wave128` для `Early-Preamble` (`SHPS`) + 4-уровневый приоритет `constfile` (*вложенные циклы → циклы → безусловный код → ветки*).
  - Опциональный фикс `TU_UBO_SUBVEC4_LDC=1` *(по умолчанию выкл; исправляет артефакты «8-рядной лесенки» на волосах в Pokémon S/V без нагрузки на остальные игры)*.
- **KGSL и 2 МБ GMEM:**
  - Lock-free userspace-кэш завершённых GPU timestamps (убирает лишние `ioctl` при опросе fence/timeline), zero-alloc TLS `vkQueueSubmit`, 0/1-wait fast-path в `kgsl_syncobj_merge`, приоритет KGSL 5 + `PWR_CONSTRAINT`, стартовый чанк CS 64 КБ.
  - Тюнинг автотюнера под 2 МБ GMEM Adreno 730: убран искусственный штраф `+10%` на GMEM, добавлен 15% гистерезис GMEM/SYSMEM и прореживание замеров 1 из 8 кадров (`-87%` лишних `ZPASS_DONE` и блокировок).
- **Сборка и профилирование:**
  - Full LTO (`ARMv8.5-A` / `Cortex-A710`) + `Machine Function Splitting` + чистый линейный мульти-игровой PGO (*BotW* 45% + *Mario Odyssey* 55%, `0` горячих mismatch) и безопасный Android-хук сброса профиля.

### Взятые патчи (Mesa MRs и сообщество)

- **Mesa MRs (новые и ещё не влитые в upstream):**
  - **`!47224`** — упаковка `umad16 / mad32.u16` (`-2.07%` инструкций и `-9.95%` спиллов регистров на 9.42% шейдеров).
  - **`!47708`** — расширение аппаратного сжатия UBWC без потерь на 7 пропущенных семейств форматов (`A2B10G10R10`, `R16`, `R16G16B16A16` и др.).
  - **`!45752`** и **`!46556`** — фиксы A7xx gen1 и защита аппаратного `early_preamble` + `scalar_predicates` от скрытого сброса в медленный `late preamble`.
  - **`!37924`** *(Igalia)* — проход `ir3_opt_absneg` (вклейка `-x` / `|x|` в модификаторы ALU).
  - **`!47680`**, **`!47716`**, **`!47185`**, **`!47665`** — планировщик `ir3` без ложных зависимостей, чтение SSBO через `ldib` (UCHE), бинарный поиск `ir3_def_live_after`, компактный спиллер.
  - **`!47740`**, **`!47572`**, **`!43714`**, **`!47371`**, **`!47732`** *(Qualcomm)*, **`!47479`** — общее состояние констант (размер `tu_graphics_pipeline` снижен в 4.2x), пул субаллокаторов пайплайнов с обрезкой, пропуск лишнего sysmem flush, LRZ на sparse MRT, порядок типов кэшированной памяти, `sparseResidencyImage2D`.
- **[DD-Turnip](https://github.com/Droid-Deck/Drivers) & Leb-Sun:**
  - База Android NDK-сборки, `PR #64` (резерв 1/8 ОЗУ для системы — защита от вылетов LMKD), `IMapper5` + `UBWC swapchain`, сжатый (сериализованный) retained NIR, выделенный тип памяти `DEVICE_LOCAL-only`, `FD_DEV_FEATURES` в ключе кэша, детектор UBWC без устаревшего `gmsm`.
- **ARMSX2 Turnip (Brian Degenhardt):**
  - `Early-Z` при безопасном тесте глубины без LRZ, кэш `/proc/meminfo` (100 мс), освобождение раздутых CS BO при сбросе, повторная отправка draw-state после статического пайплайна.
- **[faux123](https://github.com/faux123/turnip-faux123-driver):**
  - Идея и адаптация пропуска uniform-преамбулы для вершинных шейдеров (VS) на Adreno 7xx (как в закрытом драйвере Qualcomm).

### Установка (Peanuts Native)
1. Скачайте `.zip` (не распаковывая) → **Settings → Graphics → GPU driver → From a file**.
2. В **Extra environment** ничего дополнительно прописывать не нужно — стандартный режим Peanuts (`chunk=150/150`) даёт лучшую плавность и стабильность в долгих сессиях. Для *Pokémon S/V* (фикс лесенок): добавьте `TU_UBO_SUBVEC4_LDC=1`.
3. Оценивайте плавность со 2-го запуска (после пересборки кэша шейдеров).

</details>

<details>
<summary><b>🇬🇧 English</b></summary>

Custom **Mesa Turnip** Vulkan driver based on **[DD-Turnip](https://github.com/Droid-Deck/Drivers)** and **Mesa `main` (`37685b9c3e`)** for **Adreno 730 / 725** (Android 15+).

### Why Turnip A730

- **100% Native `FP32` Accuracy:** Zero precision downgrades, disabled effects, or visual hacks — full compatibility across the entire Nintendo Switch library, homebrew, DXVK, and VKD3D.
- **Faster than stock & third-party Turnip builds:** On POCO F5 Pro, beats `Turnip_A6xx_A7xx_P1-Fix` in CPU barriers (**`-52%`**), render passes (**`-27%`**), `vkQueueSubmit` (**`-33%`**), and GPU/frame latency (**`-1.7 ms`**).
- **Ultra-low CPU encoder overhead:** Deep hot-path tuning in `tu_cmd_buffer` and `tu_descriptor_set` (lazy dynamic rendering input attachments, zero-realloc `push_set` reuse, guarded mutexes, and dead draw-state elision).
- **Clean Multi-Game PGO with zero regressions:** Linear profile blended from real *BotW* (30 fps, 45%) and *Super Mario Odyssey* (60 fps, 55%) runs with **`0` hot CFG hash mismatches**.
- **Proven long-session endurance:** In a 33-minute *BotW* run, held target clocks **82.8%** of the session (`1440 MHz` throttling only `0.5%`), ran **21.5 straight minutes with 0 drops**, and showed zero RAM leaks (`2577 → 2173 MiB`).

### File Selection & Compatibility

| File | LTO | PGO | Best For |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.0.60.zip`** | Yes | Yes | **Primary** for **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** — best smoothness/thermal balance *(PGO: BotW + Mario)* |
| **`Turnip-A730-v1.0.60-noPGO.zip`** | Yes | No | **Universal** for any game and compatible **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.0.60-noLTO.zip`** | No | Yes | PGO fallback if a specific game dislikes Full LTO |
| **`Turnip-A730-v1.0.60-noLTO-noPGO.zip`** | No | No | Clean fallback build with all driver patches |

> Not supported: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(no `ARMv8.5-A`)* and **SD 8 Elite** *(Adreno 830)*.

### Benchmark Results

*POCO F5 Pro (Snapdragon 8+ Gen 1 / Adreno 730, Android 15), Peanuts Native, 1.0x + SGSR1, default `chunk=150/150`, Airplane mode, 80% brightness.*

**The Legend of Zelda: Breath of the Wild** *(30 fps, heavy route)*

| Metric | `v1.0.45` | `v1.0.56` | **New (`v1.0.60`)** |
| :--- | :--- | :--- | :--- |
| **Average FPS** | `30.20` fps | `30.16` fps | **`30.13` fps** *(1% Low `26.85`)* |
| **Stutters / drops** | `3` in 10 min | `6` in 17 min | **`4` in 9.7 min** *(6+ straight min with 0 frames >45 ms)* |
| **Total CPU Vulkan (`TOTAL Vk`)** | — | `6.38 ms` | **`6.10 ms` (-4.4%)** |
| **Chunk submits (`part submits`)** | — | `1.41 ms` *(25.6 us)* | **`1.28 ms` *(24.0 us, -6.5%; at 2342 MHz -17.8%)*** |
| **Render passes (`passes`)** | `5168` cyc/pass | `0.97 ms` *(2.51 us)* | **`0.92 ms` *(2.40 us, -4.4%; at 1996 MHz -8.5%)*** |
| **CPU `draws` cost** | `876` cyc/call | `0.46 us/call` | **`0.46 us/call`** *(100% PGO preserved)* |
| **CPU driver barriers** | `0.52 us` | `0.23 us` | **`0.23 us` (-60% vs `v1.0.45`, -52% vs `P1-Fix`)** |
| **Encoder queue (`drain`)** | — | `0.45 ms` | **`0.38 ms` (-15.5%)** |
| **Core wait (`waitCore R/E`)** | — | `0.43 / 2.17 ms` | **`0.36 / 1.99 ms`** |
| **Average power draw** | `~4.2 W` | `4.26–4.46 W` | **`4.46 W`** *(SoC peak `76 °C`, `0%` `1440 MHz` throttling)* |
| **Cache warm-up (2nd launch)** | `0.4 s` | `0.4 s` | **`0.4 s`** *(0 errors)* |

**Super Mario Odyssey** *(60 fps, 10 min)*

| Metric | `v1.0.45` | **New (`v1.0.60`)** |
| :--- | :--- | :--- |
| **Average FPS** | `60.2–60.3` fps | **`60.22` fps** *(1% Low `49.38`)* |
| **Dropped frames** | `28–48` | **`19` (-32–60%)** |
| **GPU busy (`p50`)** | `8.05–9.40 ms` | **`7.80 ms`** |
| **GPU busy (`p90`)** | `10.15–10.40 ms` | **`9.50 ms` (-0.65–0.90 ms)** |
| **Full frame pipeline (`p90`)** | `16.30–16.95 ms` | **`15.80 ms` (-0.50–1.15 ms)** |
| **CPU render passes** | `3519–3544` cyc/pass | **`3345` cyc/pass (-5%)** |
| **CPU driver barriers** | `0.47–0.49 us` | **`0.33 us` (-33%)** |
| **Average power draw** | — | **`3.28 W`** *(~6 h on battery)* |
| **Peak SoC temperature** | — | **`64 °C`** *(0% throttling)* |

### Original Work

- **CPU Encoder, Render Passes & Command-Buffer Reset (`tu_cmd_buffer` / `tu_descriptor_set`):**
  - *New in `v1.0.60`:* Lazy dynamic rendering input-attachment draw states (eliminates ~774 redundant table builds & ~200 KB descriptor patching/frame in *BotW*, using a PGO-safe `__attribute__((noinline))` helper; full support for `VkRenderPass`, `custom_resolve`, secondary CBs, and `resuming`).
  - *New in `v1.0.60`:* Zero-realloc `push_set.mapped_ptr` reuse (~55 fewer `vk_free`/`vk_realloc` pairs/frame, respecting `RELEASE_RESOURCES_BIT`) and guarded global `vis_stream_suballocator_mtx` lock (~55 fewer locks/frame).
  - CPU Encoder v3: exact `tu_emit_draw_state` dirty gate (~3000 dead calls/frame removed), `dyn_dirty` fast-path, merged `CP_SET_DRAW_STATE`, empty `HS/DS/GS/fs_params` & inactive const stage elision, lazy FDM `patchpoints_ctx` (0 allocs/pass), inline `Push Descriptors`, redundant `BindVertexBuffers2` skip.
- **`ir3` Compiler & Adreno 730 GPU:**
  - Adaptive `Wave128` v2 (`≤64` compute → `Wave64` + `SHPS`-preamble, divergence, `EFU`, and `OPC_KILL` scoring, 100% FP32).
  - Full 2.0x `Wave128` `Early-Preamble` (`SHPS`) cost scaling + 4-tier loop-first `constfile` priority (*nested loops → loops → unconditional → branches*).
  - Opt-in `TU_UBO_SUBVEC4_LDC=1` *(default off; fixes "8-row staircase" hair corruption in Pokémon S/V with zero overhead when disabled)*.
- **KGSL & 2 MB GMEM:**
  - Lock-free userspace retired-timestamp cache (skips redundant fence/timeline `ioctl`s), zero-alloc TLS `vkQueueSubmit`, 0/1-wait `kgsl_syncobj_merge` fast-path, KGSL priority 5 + `PWR_CONSTRAINT`, 64 KiB initial CS chunk.
  - 2 MB GMEM autotuner tuning for Adreno 730: removed arbitrary `+10%` GMEM penalty, added 15% GMEM/SYSMEM hysteresis and 1-in-8 steady-state sampling (`-87%` fewer `ZPASS_DONE` & suballocator locks).
- **Build & Profiling:**
  - Full LTO (`ARMv8.5-A` / `Cortex-A710`) + `Machine Function Splitting` + clean linear multi-game PGO (*BotW* 45% + *Mario Odyssey* 55%, `0` hot mismatches) with an Android-safe PGO flush hook.

### Upstream & Community Patches

- **Mesa MRs (pending / upstream):**
  - **`!47224`** — `umad16 / mad32.u16` packing (`-2.07%` instrs & `-9.95%` register spills across 9.42% of shaders).
  - **`!47708`** — lossless UBWC compression across 7 extra format families (`A2B10G10R10`, `R16`, `R16G16B16A16`, etc.).
  - **`!45752`** & **`!46556`** — A7xx gen1 fixes and protection for hardware `early_preamble` + `scalar_predicates` against silent demotion to slow `late preamble`.
  - **`!37924`** *(Igalia)* — `ir3_opt_absneg` pass folding `-x` / `|x|` into ALU source modifiers.
  - **`!47680`**, **`!47716`**, **`!47185`**, **`!47665`** — `ir3` scheduler false-dep removal, uniform read-only SSBO via `ldib` (UCHE), binary search `ir3_def_live_after`, compact spiller next-use packing.
  - **`!47740`**, **`!47572`**, **`!43714`**, **`!47371`**, **`!47732`** *(Qualcomm)*, **`!47479`** — shared shader constant state (4.2x smaller `tu_graphics_pipeline`), trimmed pipeline memory suballocator pool, skip redundant sysmem flush, LRZ on sparse MRT, cached memory type ordering, `sparseResidencyImage2D`.
- **[DD-Turnip](https://github.com/Droid-Deck/Drivers) & Leb-Sun:**
  - Android NDK build foundation, `PR #64` (1/8 RAM system reserve against Android LMKD kills), `IMapper5` + `UBWC swapchain`, serialized retained NIR, dedicated `DEVICE_LOCAL-only` memory type, `FD_DEV_FEATURES` shader cache key, legacy-free UBWC gralloc detection.
- **ARMSX2 Turnip (Brian Degenhardt):**
  - `Early-Z` for safe depth directions without LRZ, 100 ms `/proc/meminfo` cache, oversized CS BO release on reset, re-emit draw state after static pipeline.
- **[faux123](https://github.com/faux123/turnip-faux123-driver):**
  - Skip uniform-math preamble on Vertex Shaders (VS) for Adreno 7xx (matching Qualcomm proprietary driver).

### Installation (Peanuts Native)
1. Download the `.zip` (do not extract) → **Settings → Graphics → GPU driver → From a file**.
2. No extra environment variables are needed — Peanuts default (`chunk=150/150`) gives the best smoothness and thermal stability in long sessions. For *Pokémon S/V* staircase fix, add `TU_UBO_SUBVEC4_LDC=1`.
3. Evaluate smoothness from the 2nd launch onward (after shader cache rebuild).

</details>

---

**Credits:** [Droid-Deck/Drivers (DD-Turnip)](https://github.com/Droid-Deck/Drivers) · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Mesa / Freedreno / Turnip / Qualcomm / Igalia
