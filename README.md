# Turnip A730

👉 **[Download Latest Release — Turnip A730 v1.1.16](https://github.com/quickfid/Drivers/releases/latest)**

<details open>
<summary><b>🇷🇺 Русский</b></summary>

Vulkan-драйвер **Mesa Turnip** на базе **Mesa `main` (`37685b9c3e`)** для **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2, Android 15+).

### Почему Turnip A730

- **100% честная графика (`FP32`):** никаких даунгрейдов точности, отключённых эффектов или спидхаков — нативная картинка во всей библиотеке Nintendo Switch, хоумбрю, DXVK и VKD3D.
- **Рекордная скорость CPU и GPU драйвера:** на POCO F5 Pro обходит `Turnip_A6xx_A7xx_P1-Fix` по барьерам CPU (**`-66%`**, `0.20 мкс`), `part submits` (**`-53…-65%`**, `14.70–19.56 мкс @ 2 ГГц`), `vkQueueSubmit` (**`-39%`**, `22.98 мкс @ 2 ГГц`), рендер-пассам (**`-30%`**, `2.09 мкс`) и нагрузке GPU (**`21.50 мс`** против `23.60 мс`).
- **Свежий 0-mismatch 3-игровой PGO (`20.41 млрд` счётчиков, `0` устаревших функций):** снят с нуля на сборке `v1.1.16` в *BotW* (30 FPS) + *Super Mario Odyssey* (60 FPS) + *Luigi's Mansion 3* (`7 849` функций, пик `1.09 млрд`) — покрывает все горячие пути рендера и компилятора шейдеров.
- **Чистое экономичное питание KGSL (`TU_A730_PWR_CONSTRAINT=2`):** только контекстный `KGSL_CONTEXT_PWR_CONSTRAINT` без конфликтов со встроенным `GPU clock floor` эмулятора и лишних ioctl; ручные режимы `=1` и `=0` сохранены.
- **Проверенная выносливость в длинных сессиях:** в **25.8-минутном марафоне *BotW*** `v1.1.16` показал **`4.43 Вт`**, пик SoC всего **`72 °C`** (`−2 °C` к эталону `v1.0.72`), **0 статтеров за первые 13.5 минут подряд** (`2.7` статтера / 10 мин — в **2.5× меньше**, чем у `v1.0.72`) и **0 утечек ОЗУ** (`505 → 471 MiB`).

### Выбор файла и совместимость

| Файл | LTO | PGO | Для каких устройств и задач |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.1.16.zip`** | Да | Да | **Основной** для **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** — максимум плавности и минимум нагрева *(3-игровой PGO `v1.1.16`: `20.41 млрд` счётчиков, `0` stale)* |
| **`Turnip-A730-v1.1.16-noPGO.zip`** | Да | Нет | **Универсальный** для любых игр и совместимых **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.1.16-noLTO.zip`** | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| **`Turnip-A730-v1.1.16-noLTO-noPGO.zip`** | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

> Не поддерживаются: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(нет `ARMv8.5-A`)* и **SD 8 Elite** *(Adreno 830)*.

### Результаты тестов

*POCO F5 Pro (Snapdragon 8+ Gen 1 / Adreno 730, Android 15), Peanuts Native, 1.0x (`NDSR=4`) + SGSR1, стандартный `chunk=150/150`.*

**The Legend of Zelda: Breath of the Wild** *(30 к/с — сравнение лучших проверенных версий в длинных реальных сессиях)*

| Показатель | `Turnip P1-Fix` *(6.7 мин)* | `v1.0.72` *(19.5 мин)* | `v1.1.11` *(13.8 мин)* | **`v1.1.16` *(25.8 мин — финал)*** |
| :--- | :---: | :---: | :---: | :---: |
| **Средний FPS** | `29.30` к/с | `30.15` к/с | `30.16` к/с | **`30.14` к/с** *(13.5 мин подряд 0 статтеров)* |
| **Статтеры (на 10 мин игры)** | — | `6.7 / 10м` *(13 за 19.5м)* | `4.3 / 10м` *(6 за 13.8м)* | **`2.7 / 10м`** *(7 за **25.8 мин** — лучший!)* |
| **`vkQueueSubmit` (@ 2 ГГц, 0–10м)** | `37.70 мкс` | `24.40 мкс` | `24.55 мкс` | **`22.98 мкс` (`-39%` к P1-Fix — рекорд!)** |
| **Отправка чанков `part submits` (@ 2 ГГц)** | `41.56 мкс` | `18.27 / 18.13 мкс` | `17.90 / 16.88 мкс` | **`19.56 / 14.70 мкс` (`-65%` к P1-Fix — рекорд!)** |
| **CPU-энкодер драйвера (@ 2 ГГц, 0–10м)** | — | `5.22 мс` | `4.66–5.10 мс` | **`5.01 мс`** *(без троттлинга: `5.36 мс` vs `5.86 мс`)* |
| **Рендер-пассы / барьеры (`passes / barriers`)** | `3.00 / 0.61 мкс` | `2.23 / 0.21 мкс` | `2.26 / 0.23 мкс` | **`2.09 / 0.20 мкс` (`-67%` по барьерам!)** |
| **Нагрузка GPU (`p50`, весь прогон)** | `23.60 мс` | `21.60–21.90 мс` | `21.55 мс` | **`21.50 мс` (`-2.10 мс` к P1-Fix!)** |
| **Средние частоты CPU (`c0/c1/c2`, 0–10м)** | — | `1428 / 1866 / 1446` | `1515 / 1676 / 1401` | **`1396 / 1735 / 1499`** *(10–20м: `1656 / 1407 / 1211`)* |
| **Среднее потребление (долгий прогон)** | `4.73 Вт` | `4.27–4.37 Вт` | `4.57 Вт` | **`4.43 Вт`** *(за **25.8 мин**, +37% draws на 10–20м)* |
| **Пиковая температура SoC** | `76 °C` | `74 °C` | `72 °C` | **`72 °C`** *(за 25.8 мин, `0` утечек ОЗУ)* |

**Super Mario Odyssey** *(60 к/с, 10 мин)*

| Показатель | `v1.0.45` | **Серия `v1.1` (`v1.1.2+`)** |
| :--- | :---: | :---: |
| **Средний FPS** | `60.2–60.3` к/с | **`60.22` к/с** *(1% Low `49.38`)* |
| **Пропуски кадров** | `28–48` | **`19` (−32…60%)** |
| **Нагрузка GPU (`p50 / p90`)** | `8.05–9.40 / 10.15–10.40 мс` | **`7.80 / 9.50 мс`** |
| **Полный цикл кадра (`p90`)** | `16.30–16.95 мс` | **`15.80 мс` (−0.50…1.15 мс)** |
| **Среднее потребление / пик SoC** | — | **`3.28 Вт` / `64 °C`** *(0% троттлинга)* |

**Luigi's Mansion 3** *(30 к/с, 11 мин — строго по `115` активных окон геймплея)*

| Показатель | `v1.0.72` *(12.6 мин)* | **`v1.1.16` *(10.9 мин — финал)*** |
| :--- | :---: | :---: |
| **Средний FPS / `1% Low`** | `29.82` / `21.86` к/с | **`29.86` / `22.22` к/с** |
| **Статтеры (на 10 мин игры)** | `21.5 / 10м` *(27 всего)* | **`11.9 / 10м` (−45%, почти в 2× меньше!)** |
| **GPU-просадки (`GPU ≥ 30 мс`) / `floor100`** | `19` *(пики `35.8 мс`)* / `1.7%` | **`0` (НОЛЬ!) / `0.0%`** |
| **Полный цикл `r2g` (`p50 / p90`)** | `21.60 / 24.60 мс` | **`21.40 / 24.00 мс` (−0.60 мс p90)** |
| **CPU-энкодер / `passes` / `push desc`** | `1.76 мс` / `2.01` / `0.479 мкс` | **`1.58 мс` (−10%) / `1.82` / `0.395 мкс` (−17.5%)** |
| **Среднее потребление / пик SoC** | `3.29 Вт` / `70 °C` | **`3.39 Вт` / `70 °C`** *(`0.61 Вт·ч`, на +5% draws + `learning shaders`)* |

### Что нового в `v1.1.16` («Zero-Syscall Submit, 1-in-64 Autotune Backoff, KGSL Fast-Path & 0-Mismatch 3-Game PGO»)

- **Автотюнер GMEM/SYSMEM нового поколения (`0065`, `tu_autotune.h/cc` — Turnip A730):** `reap_old_rp_histories()` вызывает `clock_gettime()` и обновляет изолированный `alignas(64) cached_now_ns` только раз в **1024 сабмита (~1.2 с)** (**−99.9% системных вызовов** в `vkQueueSubmit`, 0 false sharing с `rp_mutex`); добавлен **адаптивный 1-из-64 backoff** в `BANDWIDTH::should_sample()` после 64 стабильных кадров (с мгновенным пробуждением при скачке draw-вызовов `>2×`, **−87.5% GPU-столлов `ZPASS_DONE`**); плотная L1D-таблица проходов (`inline_hashes[16]` = 2 кэш-линии + ленивый `overflow_rps`), переиспользование несабмиченных `rp_entry_batch` и 4 фикса реальных багов Mesa (A730 preemption underflow `samples_end < samples_start`, div-by-zero в `adaptive_average::get()`, `map == nullptr`, zero-syscall `last_use_ts`).
- **Быстрый путь `kgsl_queue_submit()` (`kgsl_a730_tuning.py`, `tu_knl_kgsl.cc` — Turnip A730):** при `wait_count == 0` (~93% чанк-сабмитов) полностью пропускаются VLA, `kgsl_syncobj_merge()`, `switch` и `kgsl_syncobj_destroy()`; уже завершённые `KGSL_SYNCOBJ_STATE_TS` отсекаются через lock-free `kgsl_retired_cache_check()` без лишних ядерных `kgsl_command_syncpoint`.
- **Вырезание мёртвых varying'ов на Depth-Only / теневых проходах (`0063`, `tu_shader.cc` — Turnip A730, по идее замеров `davdxpx`):** полные (не-library, не-XFB) пайплайны без Fragment Shader (`empty_fs`) линкуются с временным `noop_fs`, чтобы `nir_opt_varyings_bulk()` + `ir3_optimize_loop()` автоматически удаляли неиспользуемые выходы VS/TES/GS и питающие их чтения вершин из LPDDR5.
- **Возврат аппаратного тайлинга `TILE6_3` для mutable-текстур (`0064`, `tu_image.cc` — Turnip A730):** `format_list_has_swaps()` больше не сбрасывает в `TILE6_LINEAR` списки с одинаковым swap (`BGRA8`, `B10G10R10A2`) и одноплоскостные 8/64/128-бит mutable-текстуры без `fmt_list` (`R8`, `RGBA16F`, `RG32F`, `RGBA32F`, BC/ASTC).
- **Свежий 0-mismatch 3-игровой PGO (`BotW + Super Mario Odyssey + Luigi's Mansion 3`, пик `1.09 млрд`, всего `20.41 млрд` счётчиков):** `0` устаревших PGO-функций по всему драйверу и компилятору шейдеров, строгий CI-гейт `HOT_STALE` по всем ключевым горячим путям.

### Ключевые удачные вехи серии `v1.1`

- **`v1.1.11` («Command Stream, Hotpath Pack & Clean KGSL Power» — Turnip A730):**
  - Чистое экономичное питание `TU_A730_PWR_CONSTRAINT=2` (только контекстный `KGSL_CONTEXT_PWR_CONSTRAINT`, 0 конфликтов с `GPU clock floor`).
  - Умный пропуск лишних `CCU_CLEAN_COLOR | DEPTH` в `tu_EndCommandBuffer()` (`0055`), ленивое запекание константного блока `tu_init_hw()` с hot/cold L1I split (`0056`), ленивый 1-layout тайлинг + `5.1 КБ` L1D TLS-кэш без `.text.unlikely` (`0057`), 2-кадровый debounce `tu_autotune` + zero-syscall `shared_lock` (`0058`), 2× ускорение `tu_render_pass_gmem_config()` (`0059`), zero-alloc `tu6_emit_vs_params()` (`0061`) и 1 КБ lock-free LUT `VkFormat` в `tu6_emit_vertex_input()` (`0062`).
- **`v1.1.5` («Shader Turbo Pack» — 4 патча):**
  - Zero-Deserialize быстрый путь кэша GPL+LTO без `nir_shader_clone()` (**Turnip A730**), точный отказ от лишней двойной компиляции `safe_const_variant` по `ir3_trim_constlen` (**Turnip A730**), структурный Fast-Skip в `ir3_optimize_loop()` (**Turnip A730**), единый смежный буфер `ir3_liveness` **Mesa MR `!47854`** (**Artem Peshkov**) + пропуск лишних `qsort()` (**Turnip A730**).
- **`v1.1.4` (26 патчей):**
  - **Память KGSL и GPU TLB:** починен `VK_EXT_external_memory_host` (`priv_len = size`, `IOCOHERENT | WRITEBACK`, SVM `USE_CPU_MAP`, `never_unmap`, кэшированные типы и учёт бюджета — **davdxpx / peanuts-turnip**, идея SVM — **Evenwake**), добавлены **64 КБ окна SMMU PTE** (`Mesa #16460` — **Artem Peshkov**) и **большие страницы GPU TLB (`64 КБ` / `1 МБ`)** (**chendo24 / Turnip Duo**).
  - **GPU LRZ / Early-Z, Compute и барьеры:** 4 патча сохранения LRZ/Early-Z (`vkCmdClearAttachments` до draw — **davdxpx**, stencil без depth write — **chendo24 / davdxpx**, branchless `VK_COMPARE_OP_EQUAL` — **davdxpx**, FS side-effects без depth write — **davdxpx**), монотонный `SP_PS_INSTR_SIZE` для compute (**Boboetto / TLOU2-ARM-Launcher**), UBWC-тайлы 2D dispatch (**davdxpx**) и пропуск лишнего сброса кэша на барьерах без `sparseResidencyAliased` (**chendo24 / Turnip Duo**).
  - **Компилятор и корректность:** пропуск лишнего `safe_const_variant` для VS (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**, `opt_jump`), **Mesa MR `!46065`** (**Aras Pranckevicius**, `−0.7 МБ`), фикс UBWC `!47708` (**rusmitkov**, **davdxpx**), `ubwc_coherency_quirk` для A735 (**Sangeetha Pokala / Qualcomm**, `!47689`), защита `early_preamble` (`!47042` **Ali Milhim**, `!42153` **Connor Abbott**), helper-лейны и `DEVICE_LOST` (**chendo24**), бэкпорты Mesa: `504d7481`/`a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532`/`!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).
- **`v1.1.3` (`davdxpx / peanuts-turnip`):** zero-submit present (`copy_sync_payloads`), `VK_EXT_external_memory_host`, батчинг `TU_OQ_WFI=2` + быстрый 32-битный OQ copy (`supportsQueryWaitSkip` / `supportsHostPtrImport`), дедупликация compute-состояния и BR-only защита RB-регистров A7xx.
- **`v1.1.2` и `v1.0.60`:** стартовые `64 КБ` для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`), укреплённый `ir3_opt_absneg` (`!37924`), 64-битный lock-free кэш GPU timestamps, резерв бюджета кучи (`6bdce2d3`, **Birk Skyum**), `ir3/ra` MR `!47634`, `ir3_merge_regs` MR `!46706` (**Ali Milhim**), CPU-энкодер v3, адаптивный `Wave128` v2, 2.0x `Early-Preamble` (`SHPS`), 4-уровневый приоритет `constfile`, опциональный `TU_UBO_SUBVEC4_LDC=1` и полный набор базовых Mesa MRs (`!47224`, `!45752`, `!46556`, `!47680`, `!47716`, `!47185`, `!47665`, `!47740`, `!47572`, `!43714`, `!47371`, `!47732`, `!47479`).

### Установка (Peanuts Native)
1. Скачайте `.zip` (не распаковывая) → **Settings → Graphics → GPU driver → From a file**.
2. В **Extra environment** ничего дополнительно прописывать не нужно — чистый экономичный режим (`TU_A730_PWR_CONSTRAINT=2`) уже включён по умолчанию (ручные режимы `=1` и `=0` сохранены). Для *Pokémon S/V* (фикс лесенок): добавьте `TU_UBO_SUBVEC4_LDC=1`.
3. Оценивайте плавность со 2-го запуска (после прогрева кэша шейдеров).

</details>

<details>
<summary><b>🇬🇧 English</b></summary>

Custom **Mesa Turnip** Vulkan driver based on **Mesa `main` (`37685b9c3e`)** for **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2, Android 15+).

### Why Turnip A730

- **100% Native `FP32` Accuracy:** Zero precision downgrades, disabled effects, or visual hacks — full compatibility across the Nintendo Switch library, homebrew, DXVK, and VKD3D.
- **Record CPU & GPU Driver Efficiency:** On POCO F5 Pro, beats `Turnip_A6xx_A7xx_P1-Fix` in CPU barriers (**`-67%`**, `0.20 us`), `part submits` (**`-53–65%`**, `14.70–19.56 us @ 2 GHz`), `vkQueueSubmit` (**`-39%`**, `22.98 us @ 2 GHz`), render passes (**`-30%`**, `2.09 us`), and GPU frame time (**`21.50 ms`** vs `23.60 ms`).
- **Fresh 0-Mismatch 3-Game PGO (`20.41B` total counts, `0` stale functions):** Re-captured from scratch on `v1.1.16` across *BotW* (30 fps) + *Super Mario Odyssey* (60 fps) + *Luigi's Mansion 3* (`7,849` functions, `1.09B` peak count) — covering both rendering hot paths and the shader compiler.
- **Clean KGSL Power (`TU_A730_PWR_CONSTRAINT=2`):** Context-only `KGSL_CONTEXT_PWR_CONSTRAINT` with zero extra ioctls and zero conflict with emulator `GPU clock floor`; manual `=1` and `=0` overrides supported.
- **Proven Marathon Endurance:** In a **25.8-minute *BotW* marathon**, `v1.1.16` averaged **`4.43 W`**, peaked at just **`72 °C` SoC** (`−2 °C` cooler than `v1.0.72`), delivered **0 stutters for the first 13.5 minutes straight** (`2.7` stutters / 10 min — **2.5× fewer** than `v1.0.72`), and had **0 RAM leaks** (`505 → 471 MiB`).

### File Selection & Compatibility

| File | LTO | PGO | Best For |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.1.16.zip`** | Yes | Yes | **Primary** for **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** — best smoothness & efficiency *(3-game PGO `v1.1.16`: `20.41B` counts, `0` stale)* |
| **`Turnip-A730-v1.1.16-noPGO.zip`** | Yes | No | **Universal** for any game and compatible **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.1.16-noLTO.zip`** | No | Yes | PGO fallback if a specific game dislikes Full LTO |
| **`Turnip-A730-v1.1.16-noLTO-noPGO.zip`** | No | No | Clean fallback build with all driver patches |

> Not supported: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(no `ARMv8.5-A`)* and **SD 8 Elite** *(Adreno 830)*.

### Benchmark Results

*POCO F5 Pro (Snapdragon 8+ Gen 1 / Adreno 730, Android 15), Peanuts Native, 1.0x (`NDSR=4`) + SGSR1, default `chunk=150/150`.*

**The Legend of Zelda: Breath of the Wild** *(30 fps — comparing proven milestone builds in long real-world sessions)*

| Metric | `Turnip P1-Fix` *(6.7m)* | `v1.0.72` *(19.5m)* | `v1.1.11` *(13.8m)* | **`v1.1.16` *(25.8m — Final)*** |
| :--- | :---: | :---: | :---: | :---: |
| **Average FPS** | `29.30` fps | `30.15` fps | `30.16` fps | **`30.14` fps** *(13.5m straight 0 stutters)* |
| **Stutter rate (per 10 min)** | — | `6.7 / 10m` *(13 in 19.5m)* | `4.3 / 10m` *(6 in 13.8m)* | **`2.7 / 10m`** *(7 in **25.8m** — best!)* |
| **`vkQueueSubmit` (@ 2 GHz, 0–10m)** | `37.70 us` | `24.40 us` | `24.55 us` | **`22.98 us` (`-39%` vs P1-Fix — record!)** |
| **Chunk submits `part submits` (@ 2 GHz)** | `41.56 us` | `18.27 / 18.13 us` | `17.90 / 16.88 us` | **`19.56 / 14.70 us` (`-65%` vs P1-Fix — record!)** |
| **Driver CPU encoder (@ 2 GHz, 0–10m)** | — | `5.22 ms` | `4.66–5.10 ms` | **`5.01 ms`** *(unthrottled: `5.36 ms` vs `5.86 ms`)* |
| **Render passes / barriers** | `3.00 / 0.61 us` | `2.23 / 0.21 us` | `2.26 / 0.23 us` | **`2.09 / 0.20 us` (`-67%` barriers!)** |
| **GPU busy (`p50`, full run)** | `23.60 ms` | `21.60–21.90 ms` | `21.55 ms` | **`21.50 ms` (`-2.10 ms` vs P1-Fix!)** |
| **Avg CPU clocks (`c0/c1/c2`, 0–10m)** | — | `1428 / 1866 / 1446` | `1515 / 1676 / 1401` | **`1396 / 1735 / 1499`** *(10–20m: `1656 / 1407 / 1211`)* |
| **Average power draw (long run)** | `4.73 W` | `4.27–4.37 W` | `4.57 W` | **`4.43 W`** *(**25.8m** run, +37% draws at 10–20m)* |
| **Peak SoC temperature** | `76 °C` | `74 °C` | `72 °C` | **`72 °C`** *(25.8m marathon, `0` RAM leaks)* |

**Super Mario Odyssey** *(60 fps, 10 min)*

| Metric | `v1.0.45` | **`v1.1` Series (`v1.1.2+`)** |
| :--- | :---: | :---: |
| **Average FPS** | `60.2–60.3` fps | **`60.22` fps** *(1% Low `49.38`)* |
| **Dropped frames** | `28–48` | **`19` (−32–60%)** |
| **GPU busy (`p50 / p90`)** | `8.05–9.40 / 10.15–10.40 ms` | **`7.80 / 9.50 ms`** |
| **Full frame pipeline (`p90`)** | `16.30–16.95 ms` | **`15.80 ms` (−0.50–1.15 ms)** |
| **Average power / peak SoC** | — | **`3.28 W` / `64 °C`** *(0% throttling)* |

**Luigi's Mansion 3** *(30 fps, 11 min — strictly matched `115` active gameplay windows)*

| Metric | `v1.0.72` *(12.6m)* | **`v1.1.16` *(10.9m — Final)*** |
| :--- | :---: | :---: |
| **Average FPS / `1% Low`** | `29.82` / `21.86` fps | **`29.86` / `22.22` fps** |
| **Stutter rate (per 10 min)** | `21.5 / 10m` *(27 total)* | **`11.9 / 10m` (−45%, nearly 2× smoother!)** |
| **GPU dips (`GPU ≥ 30 ms`) / `floor100`** | `19` *(peaks `35.8 ms`)* / `1.7%` | **`0` (ZERO!) / `0.0%`** |
| **End-to-end `r2g` (`p50 / p90`)** | `21.60 / 24.60 ms` | **`21.40 / 24.00 ms` (−0.60 ms p90)** |
| **CPU encoder / `passes` / `push desc`** | `1.76 ms` / `2.01` / `0.479 us` | **`1.58 ms` (−10%) / `1.82` / `0.395 us` (−17.5%)** |
| **Average power / peak SoC** | `3.29 W` / `70 °C` | **`3.39 W` / `70 °C`** *(`0.61 Wh`, +5% draws + `learning shaders`)* |

### What's New in `v1.1.16` ("Zero-Syscall Submit, 1-in-64 Autotune Backoff, KGSL Fast-Path & 0-Mismatch 3-Game PGO")

- **Next-Gen GMEM/SYSMEM Autotuner (`0065`, `tu_autotune.h/cc` — Turnip A730):** Gates `reap_old_rp_histories()` on 1-in-1024 submits (~1.2 s) with an isolated `alignas(64) cached_now_ns` (**−99.9% `clock_gettime()` syscalls** on `vkQueueSubmit`, zero false sharing with `rp_mutex`); adds **adaptive 1-in-64 `BANDWIDTH` sampling backoff** after 64 steady frames (with instant wake-up on `>2×` draw-count spikes — **−87.5% `ZPASS_DONE` GPU stalls**); compacts the 16-slot inline RP map to dense `inline_hashes[16]` (2 L1D cache lines) + `inline_counts[16]` + lazy `overflow_rps`, reuses unsubmitted `rp_entry_batch`, and fixes 4 upstream Mesa bugs (Adreno 730 preemption sample underflow `samples_end < samples_start`, `adaptive_average::get()` divide-by-zero, `map == nullptr` guard, zero-syscall `last_use_ts`).
- **`kgsl_queue_submit()` Fast-Path (`kgsl_a730_tuning.py`, `tu_knl_kgsl.cc` — Turnip A730):** Fast-paths `wait_count == 0` (~93% of Peanuts chunk submits) to skip VLA, `kgsl_syncobj_merge()`, `switch`, and `kgsl_syncobj_destroy()`; skips kernel `kgsl_command_syncpoint` for already-retired `KGSL_SYNCOBJ_STATE_TS` via lock-free `kgsl_retired_cache_check()`.
- **Depth-Only / Shadow Pass Dead Varying Elimination (`0063`, `tu_shader.cc` — Turnip A730, inspired by `davdxpx`):** Complete non-library, non-XFB graphics pipelines without a fragment shader (`empty_fs`) are linked against a temporary lowered `noop_fs` so `nir_opt_varyings_bulk()` + `ir3_optimize_loop()` strip dead VS/TES/GS varyings and vertex fetches.
- **Hardware `TILE6_3` Tiling for Mutable Images (`0064`, `tu_image.cc` — Turnip A730):** Fixes `format_list_has_swaps()` so identical-swap format lists (`BGRA8`, `B10G10R10A2`) and single-plane 8/64/128-bit mutable images without a format list (`R8`, `RGBA16F`, `RG32F`, `RGBA32F`, BC/ASTC) keep `TILE6_3` instead of falling back to `TILE6_LINEAR`.
- **Fresh 0-Mismatch 3-Game PGO (`BotW + Super Mario Odyssey + Luigi's Mansion 3`, `1.09B` peak, `20.41B` total counts):** `0` stale PGO functions across the entire driver and shader compiler, enforced by an expanded CI `HOT_STALE` gate.

### Proven `v1.1` Series Milestones

- **`v1.1.11` ("Command Stream, Hotpath Pack & Clean KGSL Power" — Turnip A730):** Clean `TU_A730_PWR_CONSTRAINT=2` context-only power, smart CCU flush elision (`0055`), pre-baked `tu_init_hw()` with hot/cold L1I split (`0056`), lazy single-layout tiling + `5.1 KiB` L1D TLS cache (`0057`), 2-step `tu_autotune` debounce + zero-syscall `shared_lock` (`0058`), 2× faster `tu_render_pass_gmem_config()` (`0059`), zero-alloc `tu6_emit_vs_params()` (`0061`), and 1 KiB lock-free `VkFormat` LUT in `tu6_emit_vertex_input()` (`0062`).
- **`v1.1.5` ("Shader Turbo Pack" — 4 Patches):** Zero-Deserialize GPL+LTO cache fast-path without `nir_shader_clone()` (**Turnip A730**), exact `safe_const_variant` elimination via `ir3_trim_constlen()` (**Turnip A730**), structural Fast-Skip in `ir3_optimize_loop()` (**Turnip A730**), and contiguous `ir3_liveness` **Mesa MR `!47854`** (**Artem Peshkov**) + `qsort()` skip (**Turnip A730**).
- **`v1.1.4` (26 Patches):** Fixed `VK_EXT_external_memory_host` (**davdxpx / peanuts-turnip**, SVM idea **Evenwake**), 64 KiB SMMU PTE windows (`Mesa #16460` — **Artem Peshkov**), big GPU TLB pages `64 KiB` / `1 MiB` (**chendo24 / Turnip Duo**), 4 hardware LRZ/Early-Z preservation patches (**davdxpx**, **chendo24**), monotonic `SP_PS_INSTR_SIZE` for compute (**Boboetto / TLOU2-ARM-Launcher**), UBWC-friendly 2D dispatch tile height (**davdxpx**), sparse-aliased barrier cache skip & VS `safe_const_variant` skip (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**), **Mesa MR `!46065`** (**Aras Pranckevicius**), UBWC `!47708` fix (**rusmitkov**, **davdxpx**), A735 `ubwc_coherency_quirk` (**Sangeetha Pokala / Qualcomm**, `!47689`), `early_preamble` hardening (`!47042` **Ali Milhim**, `!42153` **Connor Abbott**), quad helper lanes & `DEVICE_LOST` sync protection (**chendo24**), plus upstream Mesa backports (`504d7481`/`a90d9204` **Birk Skyum**, `d0af0d6e` **Rob Clark**, `3b9f4532`/`!47856` **Job Noorman**, `!47417` **Danylo Piliaiev**, `!47794` **Enver Ikromov**, `!45698` **Daniel Schürmann**).
- **`v1.1.3` (`davdxpx / peanuts-turnip`):** Zero-submit present (`copy_sync_payloads`), `VK_EXT_external_memory_host`, `TU_OQ_WFI=2` batched occlusion-query WFI + fast 32-bit OQ copy, compute pipeline state dedup, and A7xx BR-only RB static config guard.
- **`v1.1.2` & `v1.0.60`:** Targeted `64 KiB` `cmd->cs`/`draw_cs` (`32 KiB` `sub_cs`), hardened `ir3_opt_absneg` (`!37924`), 64-bit lock-free KGSL retired timestamp cache, heap budget reservation (`6bdce2d3`, **Birk Skyum**), `ir3/ra` MR `!47634`, `ir3_merge_regs` MR `!46706` (**Ali Milhim**), CPU encoder v3, adaptive `Wave128` v2, 2.0x `Early-Preamble` (`SHPS`), 4-tier `constfile` priority, opt-in `TU_UBO_SUBVEC4_LDC=1`, and foundational Mesa MRs (`!47224`, `!45752`, `!46556`, `!47680`, `!47716`, `!47185`, `!47665`, `!47740`, `!47572`, `!43714`, `!47371`, `!47732`, `!47479`).

### Installation (Peanuts Native)
1. Download the `.zip` (do not extract) → **Settings → Graphics → GPU driver → From a file**.
2. No extra environment variables are needed (`TU_A730_PWR_CONSTRAINT=2` is active by default; manual `1 | 0` overrides remain supported). For *Pokémon S/V* staircase fix, optionally add `TU_UBO_SUBVEC4_LDC=1`.
3. Evaluate smoothness from the 2nd launch onward (after shader cache warmup).

</details>

---

**Credits:** [Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto (TLOU2-ARM-Launcher) · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · airidosas252 · Vamsi Chitta · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
