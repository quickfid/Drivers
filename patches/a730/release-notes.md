Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 *(свежий 3-игровой PGO v1.1.16: BotW + Mario Odyssey + Luigi's Mansion 3, `20.41 млрд` счётчиков, `0` устаревших функций)* |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («Zero-Syscall Submit, 1-in-64 Autotune Backoff, KGSL Fast-Path & 0-Mismatch 3-Game PGO»)

- **Автотюнер GMEM/SYSMEM нового поколения (`0065`, `tu_autotune.h/cc` — Turnip A730):**
  - `reap_old_rp_histories()` вызывает `clock_gettime()` и обновляет изолированный `alignas(64) cached_now_ns` только раз в **1024 сабмита (~1.2 с)** (**−99.9% системных вызовов** в `vkQueueSubmit`, 0 false sharing с `rp_mutex`).
  - **Адаптивный 1-из-64 backoff** в `BANDWIDTH::should_sample()` после 64 стабильных кадров (с мгновенным пробуждением при скачке draw-вызовов в `>2×`) — ещё **−87.5% GPU-столлов `ZPASS_DONE`**, suballoc-аллокаций и лишних `fence_cs` IB при 0% риска по картинке.
  - Плотная L1D-таблица проходов (`inline_hashes[16]` = 2 кэш-линии + `inline_counts[16]` + ленивый `overflow_rps`), безопасное переиспользование несабмиченных `rp_entry_batch` и **4 фикса реальных багов Mesa** (A730 preemption underflow `samples_end < samples_start`, деление на ноль в `adaptive_average::get()`, проверки `map == nullptr`, zero-syscall `last_use_ts`).
- **Быстрый путь `kgsl_queue_submit()` (`kgsl_a730_tuning.py`, `tu_knl_kgsl.cc` — Turnip A730):**
  - При `wait_count == 0` (~93% чанк-сабмитов Peanuts) полностью пропускаются VLA, `kgsl_syncobj_merge()`, `switch` и `kgsl_syncobj_destroy()`.
  - Уже завершённые на GPU `KGSL_SYNCOBJ_STATE_TS` отсекаются через lock-free `kgsl_retired_cache_check()` без лишних ядерных `kgsl_command_syncpoint`.
- **Графические и GPU-ускорения (`0063`–`0064` — Turnip A730):**
  - **Depth-Only / теневые проходы (`0063`, `tu_shader.cc`, по идее замеров `davdxpx`):** полные пайплайны без Fragment Shader (`empty_fs`) линкуются с временным `noop_fs`, вырезая мёртвые varying'и (нормали/UV/цвета) и лишние чтения вершин из LPDDR5.
  - **Аппаратный тайлинг `TILE6_3` для mutable-текстур (`0064`, `tu_image.cc`):** `format_list_has_swaps()` больше не сбрасывает в `TILE6_LINEAR` списки с одинаковым swap (`BGRA8`, `B10G10R10A2`) и одноплоскостные 8/64/128-бит mutable-текстуры без `fmt_list`.
- **Свежий 0-mismatch 3-игровой PGO (`BotW + Super Mario Odyssey + Luigi's Mansion 3`):**
  - Снят с нуля на сборке `v1.1.16`: **`7 849` функций**, **`24 782` активных счётчиков**, пик **`1.09 млрд`**, сумма **`20.41 млрд`**, **`0` устаревших PGO-функций** по всему драйверу и компилятору шейдеров.

## Проверенные результаты (POCO F5 Pro — Peanuts Native)

- **The Legend of Zelda: BotW (25.8-минутный марафон):** **`4.43 Вт`**, пик SoC **`72 °C`** *(−2 °C к `v1.0.72`, `0` утечек ОЗУ: `505 → 471 MiB`)*, **`30.14 FPS`**, **0 статтеров первые `13.5 мин` подряд** (`2.7 / 10 мин` — в `2.5×` меньше `v1.0.72`); @ 2 ГГц: `vkQueueSubmit` **`22.98 мкс`**, `part submits` **`14.70–19.56 мкс`**, `encoder` **`5.01 мс`**, `GPU p50` **`21.50 мс`**, `floor100` **`0.9–2.5%`**.
- **Luigi's Mansion 3 (11 мин, 115 окон vs `v1.0.72`):** **`3.39 Вт` / `70 °C`**, **−45% статтеров** (`11.9` vs `21.5 / 10 мин`), **`0` GPU-просадок ≥ 30 мс** (против `19` на `v1.0.72`), **`0.0%` `floor100`**, `r2g p90` **`24.00 мс`** (`−0.60 мс`), `encoder` **`−10.2%`**.
- **Super Mario Odyssey (60 FPS, 10 мин):** **`60.22 FPS`**, `GPU p50/p90` **`7.80 / 9.50 мс`**, **`3.28 Вт` / `64 °C`** (`0%` троттлинга).

## Ключевые удачные вехи серии v1.1

- **v1.1.11 («Command Stream, Hotpath Pack & Clean KGSL Power» — Turnip A730):** чистый экономичный `TU_A730_PWR_CONSTRAINT=2` (без конфликтов с `GPU clock floor`), пропуск лишних `CCU_CLEAN` (`0055`), ленивое запекание `tu_init_hw()` с hot/cold split (`0056`), ленивый 1-layout тайлинг + `5.1 КБ` L1D TLS-кэш (`0057`), 2-кадровый debounce `tu_autotune` (`0058`), 2× ускорение `tu_render_pass_gmem_config()` (`0059`), zero-alloc `tu6_emit_vs_params` (`0061`) и 1 КБ lock-free LUT `VkFormat` в `tu6_emit_vertex_input` (`0062`).
- **v1.1.5 («Shader Turbo Pack» — 4 патча):** Zero-Deserialize быстрый путь кэша GPL+LTO без `nir_shader_clone()` (**Turnip A730**), точный отказ от лишней двойной компиляции `safe_const_variant` по `ir3_trim_constlen` (**Turnip A730**), структурный Fast-Skip в `ir3_optimize_loop()` (**Turnip A730**), единый смежный буфер `ir3_liveness` **Mesa MR `!47854`** (**Artem Peshkov**) + пропуск лишних `qsort()` (**Turnip A730**).
- **v1.1.4 (26 патчей):** исправленный `VK_EXT_external_memory_host` (**davdxpx / peanuts-turnip**, идея SVM — **Evenwake**), 64 КБ окна SMMU PTE `Mesa #16460` (**Artem Peshkov**), большие страницы GPU TLB `64 КБ / 1 МБ` (**chendo24 / Turnip Duo**), 4 патча сохранения аппаратного LRZ/Early-Z (**davdxpx**, **chendo24**), монотонный `SP_PS_INSTR_SIZE` для compute (**Boboetto / TLOU2-ARM-Launcher**), UBWC-тайлы 2D dispatch (**davdxpx**), пропуск лишнего сброса кэша под `sparseResidencyAliased` и пропуск `safe_const_variant` для VS (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**), **Mesa MR `!46065`** (**Aras Pranckevicius**), фикс UBWC `!47708` (**rusmitkov**, **davdxpx**), `ubwc_coherency_quirk` для A735 (**Sangeetha Pokala / Qualcomm**, `!47689`), защита `early_preamble` (`!47042` **Ali Milhim**, `!42153` **Connor Abbott**), helper-лейны и `DEVICE_LOST` (**chendo24**), бэкпорты Mesa: `504d7481`/`a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532`/`!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).
- **v1.1.3 (davdxpx / peanuts-turnip):** zero-submit present (`copy_sync_payloads`), `VK_EXT_external_memory_host`, батчинг `TU_OQ_WFI=2` + быстрый 32-битный OQ copy (`meta.json: supportsQueryWaitSkip / supportsHostPtrImport`), PGO-безопасная дедупликация compute-состояния и BR-only защита RB-регистров A7xx.
- **v1.1.2:** стартовые `64 КБ` для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`), фиксы `ir3_opt_absneg`, 64-битный lock-free кэш GPU timestamps, резерв бюджета кучи (`6bdce2d3`, **Birk Skyum**), `ir3/ra` MR `!47634` и `ir3_merge_regs` MR `!46706` (**Ali Milhim**).

## Установка (Peanuts Native)

1. Скачайте `.zip` и не распаковывайте его.
2. **Peanuts › Settings › Graphics › GPU driver › From a file › Pick a zip file.**
3. Никаких переменных в **Extra environment** прописывать не нужно — чистый экономичный режим `TU_A730_PWR_CONSTRAINT=2` включён по умолчанию (при желании можно вручную задать `=1` или `=0`; для *Pokémon S/V* опционально `TU_UBO_SUBVEC4_LDC=1`).
4. Оценивайте плавность со 2-го запуска (после прогрева кэша шейдеров).

## Авторы и благодарности

[Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto (TLOU2-ARM-Launcher) · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · airidosas252 · Vamsi Chitta · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
