Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий 3-игровой PGO v1.1.9: BotW + Mario Odyssey + Luigi's Mansion 3, 0 устаревших функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («Adaptive Governor v2, Anti-Microstutter Autotune & Fresh 0-Mismatch PGO»)

- **Adaptive KGSL Governor v2 (`TU_A730_PWR_CONSTRAINT=auto`, `tu_knl_kgsl.cc` — Turnip A730):**
  - **Реальные `ns`-таймеры вместо счётчика кадров:** `4.0 с` окно тишины после старта и загрузок (`dt > 150 мс`), `450 мс` спокойного спуска и `3.0 с → 5.0 с` анти-троттлинг backoff работают одинаково точно на **20 / 30 / 40 / 60 / 90 / 120 FPS**.
  - **Привязка и заморозка бюджета кадра:** `budget_ns` привязывается к стандартным шагам (`8.33 / 11.11 / 16.67 / 25.0 / 33.33 мс`) и замораживается во время просадки/буста — не «уплывает» с 60 до 42 FPS в тяжёлой сцене; чистый сброс буста со старого контекста при смене очереди.
  - **Неуязвимость к фоновым ожиданиям и VSync:** `wait_pct` учитывается только при реальном опоздании кадра (`dt_ns > 1.125×budget`) — фоновые fence-ожидания `placed memory` в Peanuts и двойная буферизация никогда не вызывают ложных срабатываний.
  - **Универсальная 4-ступенчатая лестница по возможностям чипа:**
    - **SM8475 / SD 8+ Gen 1 / 7+ Gen 2 / 8 Gen 2:** сначала мягкий **Эшелон 1 (`KGSL_PROP_L3_PWR_CONSTRAINT = L3_PWR_MAX`)** — поднимает шину L3/памяти на `150 мс` без разгона $V^2$ ядра GPU (опционально отключается `TU_A730_L3_BOOST=0`), и только при нехватке подключает **Эшелон 2 (`CMDBATCH_PWR_CONSTRAINT`)**. При спаде ядро GPU сбрасывается первым.
    - **SD 8 Gen 3 / 8 Elite:** автопроб **`KGSL_PROP_DCVS_PROFILE`** (передача реального `target_fps` напрямую в аппаратный Qualcomm DCVS) + плавные процентные ступени **`PWR_PERC` (`55% → 72% → 85%`)**.
    - **Анти-микростаттер 60+ FPS (`budget <= 18 мс`):** 2 подряд пограничных кадра (`> 1.077×budget` + `wait >= 20%`) мягко поднимают только Эшелон 1 (`L3_PWR_MAX` / `55%`), защищая от рывков `60 → 30` VSync; в 30/40 FPS функция полностью спит.
- **Анти-дёрганье `tu_autotune` + Zero-Syscall Fast-Path (`0058`, `tu_autotune.cc` — Turnip A730):**
  - **Подтверждение переключения `GMEM ↔ SYSMEM` (2-step debounce):** смена режима требует 2 подряд голоса за пределами 15%-го гистерезиса — убирает микрофризы от единичных всплесков и полностью устраняет лишние записи в атомики в стабильном состоянии.
  - **Быстрый путь на 87.5% пассов:** на 7 из 8 кадров без GPU-сэмпла решение читается под одним `shared_lock` без создания `rp_history_handle` — минус 2 атомика `refcount` и минус системный вызов `clock_gettime()` на каждом пассе (до 3600 вызовов/сек в 60 FPS).
- **Ускорение `tu_render_pass_gmem_config()` вдвое (`0059`, `tu_pass.cc` — Turnip A730):** вынос layout-независимой раскладки GMEM из цикла по `TU_GMEM_LAYOUT_COUNT` + $O(1)$-путь для односабпассных Dynamic Rendering проходов (бит-в-бит идентичный результат, ~12 000 вызовов/сек в 60 FPS).

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.8)

- **v1.1.6–v1.1.8 («Command Stream, L1D/L1I Polish & Zero-Spike Governor» — Turnip A730):** пропуск лишних `CCU_CLEAN_COLOR | DEPTH` (`0055`), ленивое запекание `tu_init_hw()` с hot/cold split (`0056`, `−8.4%` на `part submits`), ленивый 1-layout тайлинг + `5.1 КБ` TLS-кэш без `.text.unlikely` (`0057`), рекордный `vkQueueSubmit` (`0.60 мс / 23.34 мкс`), базовый `PWR_CONSTRAINT=auto`.
- **v1.1.5 («Shader Turbo Pack» — 4 патча, 100% PGO):** Zero-Deserialize быстрый путь кэша GPL+LTO без `nir_shader_clone()` (**Turnip A730**), точный отказ от лишней двойной компиляции `safe_const_variant` по `ir3_trim_constlen` (**Turnip A730**), структурный Fast-Skip в `ir3_optimize_loop()` (**Turnip A730**), единый смежный буфер `ir3_liveness` **Mesa MR `!47854`** (**Artem Peshkov**) + пропуск лишних `qsort()` (**Turnip A730**).
- **v1.1.4 (26 патчей — 100% PGO):** исправленный `VK_EXT_external_memory_host` (**davdxpx / peanuts-turnip**, идея SVM — **Evenwake**), 64 КБ окна SMMU PTE `Mesa #16460` (**Artem Peshkov**), большие страницы GPU TLB `64 КБ / 1 МБ` (**chendo24 / Turnip Duo**), 4 патча сохранения аппаратного LRZ/Early-Z (**davdxpx**, **chendo24**), монотонный `SP_PS_INSTR_SIZE` для compute (**Boboetto / TLOU2-ARM-Launcher**), UBWC-тайлы 2D dispatch (**davdxpx**), пропуск лишнего сброса кэша под `sparseResidencyAliased` и пропуск `safe_const_variant` для VS (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**), **Mesa MR `!46065`** (**Aras Pranckevicius**), фикс UBWC `!47708` (**rusmitkov**, **davdxpx**), `ubwc_coherency_quirk` для A735 (**Sangeetha Pokala / Qualcomm**, `!47689`), защита `early_preamble` (`!47042` **Ali Milhim**, `!42153` **Connor Abbott**), helper-лейны и `DEVICE_LOST` (**chendo24**), бэкпорты Mesa: `504d7481`/`a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532`/`!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).
- **v1.1.3 (davdxpx / peanuts-turnip):** zero-submit present (`copy_sync_payloads`), `VK_EXT_external_memory_host`, батчинг `TU_OQ_WFI=2` + быстрый 32-битный OQ copy (`meta.json: supportsQueryWaitSkip / supportsHostPtrImport`), PGO-безопасная дедупликация compute-состояния и BR-only защита RB-регистров A7xx.
- **v1.1.2 + PGO:** стартовые `64 КБ` для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`), фиксы `ir3_opt_absneg`, 64-битный lock-free кэш GPU timestamps, свежий мульти-игровой PGO (`1.12 млрд` счётчиков).

## Установка (Peanuts Native)

1. Скачайте `.zip` и не распаковывайте его.
2. **Peanuts › Settings › Graphics › GPU driver › From a file › Pick a zip file.**
3. Никаких переменных в **Extra environment** прописывать не нужно — адаптивный режим `TU_A730_PWR_CONSTRAINT=auto` включён по умолчанию (при желании можно вручную задать `=2`, `=1` или `=0`; для *Pokémon S/V* опционально `TU_UBO_SUBVEC4_LDC=1`).
4. Кэш шейдеров от `v1.1.5` / `v1.1.6` / `v1.1.7` полностью совместим.

## Авторы и благодарности

[Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto (TLOU2-ARM-Launcher) · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
