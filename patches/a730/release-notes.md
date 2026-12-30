Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий PGO: BotW + Mario Odyssey, 100% совпадение всех горячих функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («L1D Cache Polish & Physics-Accurate KGSL Governor» — 100% PGO)

- **Ленивый 1-layout расчёт тайлинга + ультракомпактный 5.1 КБ L1D-кэш (`tu_util.cc` / `tu_device.cc` — Turnip A730):**
  - В `v1.1.6` 32-слотовый кэш занимал `39 КБ` (вытесняя L1D-кэш на 64 КБ Cortex-X2/A710) и копировал по `1184 Б` (включая оба `gmem_layout` и неиспользуемый `fdm_offset_vsc`), а также сбивал PGO-профиль `tu_framebuffer_init_tiling_config` (`121.8M` счётчиков).
  - Теперь `tu_setup_dynamic_framebuffer()` вообще не считает лишний второй `gmem_layout`: инициализируется только **один** выбранный в `tu_choose_gmem_layout()` layout через компактный **5.1 КБ** (`8×2-way`, **в 7.4× меньше**!) `thread_local`-кэш с 32-байтовым скалярным ключом и копированием всего **296 байт** (**в 4× меньше трафика памяти**!), при **100% сохранении PGO-профиля `tu_framebuffer_init_tiling_config`**.
- **Hot/Cold I-cache split для Pre-Baked `tu_init_hw()` (`tu_cmd_buffer.cc` — Turnip A730):** холодный путь первичной записи (~100 строк) вынесен в `__attribute__((cold, noinline))`, оставляя горячий `memcpy`-путь внутри одной 64-байтовой линии L1 I-кэша (в `v1.1.6` уже дал **−8.4%** на `part submits`: `21.15 → 19.38 мкс`).
- **Физически точный проектор времени GPU в универсальном `TU_A730_PWR_CONSTRAINT=auto` (`tu_knl_kgsl.cc` — Turnip A730):**
  - Вместо сырого процента незавершённых чанков гувернёр теперь считает реальную проекцию времени GPU по времени записи первого сабмита кадра: `est_gpu_ns = rec_span_ns * submits / done`, нормированную к динамическому бюджету кадра (`20/30/40/60/90/120 FPS`).
  - Полностью инвариантен к скорости CPU (быстрые CPU вроде SD 8 Gen 2 / 8 Gen 3 / 8 Elite больше не вызывают ложных бустов из-за быстрой записи команд), сохраняет рекордный `vkQueueSubmit` (**`0.60 мс / 23.34 мкс`**), анти-«пильный» базовый контекст и авто-проб `PWR_PERC` на новых ядрах. Ручные режимы `2 | 1 | 0` сохранены.

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.6)

- **v1.1.6 («Command Stream & Adaptive KGSL Pack»):** умный пропуск лишних `CCU_CLEAN_COLOR | DEPTH` в `tu_EndCommandBuffer()` (`0055`), ленивое запекание `tu_init_hw()` (`0056`), TLS-кэш тайлинга (`0057`) и универсальный адаптивный гувернёр `TU_A730_PWR_CONSTRAINT=auto` (**Turnip A730** — в замерах BotW `vkQueueSubmit` снижен до рекордных `0.60 мс`, `part submits` до `19.38 мкс`, `replay_core`/`enc_core` на `−0.55/−0.50 мс`).
- **v1.1.5 («Shader Turbo Pack» — 4 патча, 100% PGO):** Zero-Deserialize быстрый путь кэша GPL+LTO без `nir_shader_clone()` (**Turnip A730**), точный отказ от лишней двойной компиляции `safe_const_variant` по `ir3_trim_constlen` (**Turnip A730**), структурный Fast-Skip в `ir3_optimize_loop()` (**Turnip A730**), единый смежный буфер `ir3_liveness` **Mesa MR `!47854`** (**Artem Peshkov**) + пропуск лишних `qsort()` (**Turnip A730**).
- **v1.1.4 (26 патчей — 100% PGO):** исправленный `VK_EXT_external_memory_host` (**davdxpx / peanuts-turnip**, идея SVM — **Evenwake**), 64 КБ окна SMMU PTE `Mesa #16460` (**Artem Peshkov**), большие страницы GPU TLB `64 КБ / 1 МБ` (**chendo24 / Turnip Duo**), 4 патча сохранения аппаратного LRZ/Early-Z (**davdxpx**, **chendo24**), монотонный `SP_PS_INSTR_SIZE` для compute (**Boboetto / TLOU2-ARM-Launcher**), UBWC-тайлы 2D dispatch (**davdxpx**), пропуск лишнего сброса кэша под `sparseResidencyAliased` и пропуск `safe_const_variant` для VS (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**), **Mesa MR `!46065`** (**Aras Pranckevicius**), фикс UBWC `!47708` (**rusmitkov**, **davdxpx**), `ubwc_coherency_quirk` для A735 (**Sangeetha Pokala / Qualcomm**, `!47689`), защита `early_preamble` (`!47042` **Ali Milhim**, `!42153` **Connor Abbott**), helper-лейны и `DEVICE_LOST` (**chendo24**), бэкпорты Mesa: `504d7481`/`a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532`/`!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).
- **v1.1.3 (davdxpx / peanuts-turnip):** zero-submit present (`copy_sync_payloads`), `VK_EXT_external_memory_host`, батчинг `TU_OQ_WFI=2` + быстрый 32-битный OQ copy (`meta.json: supportsQueryWaitSkip / supportsHostPtrImport`), PGO-безопасная дедупликация compute-состояния и BR-only защита RB-регистров A7xx.
- **Полный аудит v1.1.2 + точечный CS 64 КБ:** стартовые `64 КБ` для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`), фиксы `ir3_opt_absneg` (`SAT`/`FABS→FNEG`), 64-битный lock-free кэш GPU timestamps, `vkCmdSetRenderingInputAttachmentIndicesKHR` и ключ кэша для `TU_UBO_SUBVEC4_LDC=1`.
- **Свежий чистый PGO-профиль (BotW + Super Mario Odyssey):** `1.12 млрд` счётчиков, строгий CI-гейт свежести PGO по всем горячим функциям.

## Установка (Peanuts Native)

1. Скачайте `.zip` и не распаковывайте его.
2. **Peanuts › Settings › Graphics › GPU driver › From a file › Pick a zip file.**
3. Никаких переменных в **Extra environment** прописывать не нужно — адаптивный режим `TU_A730_PWR_CONSTRAINT=auto` включён по умолчанию (при желании можно вручную задать `=2`, `=1` или `=0`; для *Pokémon S/V* опционально `TU_UBO_SUBVEC4_LDC=1`).
4. Кэш шейдеров от `v1.1.5` / `v1.1.6` полностью совместим.

## Авторы и благодарности

[Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto (TLOU2-ARM-Launcher) · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
