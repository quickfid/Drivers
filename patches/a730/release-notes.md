Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий PGO: BotW + Mario Odyssey, 100% совпадение всех горячих функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («Command Stream & Adaptive KGSL Pack» — 4 оптимизации, 100% PGO и бит-в-бит идентичный GPU-код)

- **Thread-Local 2-way кэш Tiling Config (`tu_util.cc` / `tu_device.cc` — Turnip A730):** в играх с `VK_KHR_dynamic_rendering` (Peanuts, Eden, DXVK, VKD3D) каждый `vkCmdBeginRendering()` (~1200–1800 раз/сек в BotW) заново крутил перебор ширины тайлов и VSC-пайпов (~256 аппаратных делений `UDIV` на каждый render pass). Новый 32-слотовый `thread_local` кэш (~19 КБ в L1/L2, без мьютексов, точный 48-байтовый `memcmp` с уникальным `dev_gen_id`) сводит ~99.5% вызовов к одному `memcpy`.
- **Pre-Baked `tu_init_hw()` (`tu_cmd_buffer.cc` / `tu_device.h` — Turnip A730):** ленивое однократное «запекание» константного блока инициализации GPU (~100–130 PM4 dword'ов) на `VkDevice` и воспроизведение одним `tu_cs_reserve() + memcpy()` на каждом из ~30 чанк-CB за кадр (~900 раз/сек). Побитово идентичный поток команд, авто-отключение при `dbg_cmdbuf_stomp_cs` / `TU_DEBUG=syncdraw` / breadcrumbs.
- **Умный пропуск лишних CCU flush в `tu_EndCommandBuffer()` (`tu_cmd_buffer.cc` / `tu_cmd_buffer.h` — Turnip A730):** точный 1-битный трекинг `ccu_sysmem_dirty` + проверка `TU_CMD_CCU_GMEM` убирает холостые `CCU_CLEAN_COLOR | DEPTH` на чистых GMEM и compute/transfer primary CB (с полной защитой для sysmem, 2D/3D blit, secondary CB и `suspend_resume` цепочек; PGO-чистый `noinline`-помощник).
- **Универсальный адаптивный гувернёр питания `TU_A730_PWR_CONSTRAINT=auto` (`tu_knl_kgsl.cc` — Turnip A730):**
  - Работает на **любом Snapdragon/Adreno** и при **любом FPS (20/30/40/60/90/120)** без зашитых миллисекунд и МГц: сам определяет бюджет кадра по медиане 7 кадров через `kgsl_syncobj_export`, оценивает загрузку по незавершённым сабмитам (`pending_pct`), отставанию прошлого кадра и GPU wait-stall, и включает быструю эскалацию с плавным 20–24 кадровым гистерезисом.
  - Держит спокойный анти-«пильный» контекстный базовый уровень (`KGSL_CONTEXT_PWR_CONSTRAINT`, без скачков Ватт как на `=0`) и автоматически определяет возможности ядра при старте: на новых ядрах (SD 8 Gen 3 / 8 Elite с поддержкой `KGSL_CONSTRAINT_PWR_PERC`) использует плавный процентный пол `NONE / 55% / 72% / 88%`, а на SM8475 / SD 8+ Gen 1 / 7+ Gen 2 / 8 Gen 2 точечно подключает `KGSL_CMDBATCH_PWR_CONSTRAINT` только на реальных пиках (никогда не зажимая `PWR_MAX`).
  - Zero-CFG-change в `kgsl_queue_submit` (100% PGO-совместимость); ручные режимы `TU_A730_PWR_CONSTRAINT=2 | 1 | 0` сохранены.

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.5)

- **v1.1.5 («Shader Turbo Pack» — 4 патча, 100% PGO):** Zero-Deserialize быстрый путь кэша GPL+LTO без `nir_shader_clone()` (**Turnip A730**), точный отказ от лишней двойной компиляции `safe_const_variant` по `ir3_trim_constlen` (**Turnip A730**), структурный Fast-Skip в `ir3_optimize_loop()` (**Turnip A730**), единый смежный буфер `ir3_liveness` **Mesa MR `!47854`** (**Artem Peshkov**) + пропуск лишних `qsort()` (**Turnip A730**).
- **v1.1.4 (26 патчей — 100% PGO):** исправленный `VK_EXT_external_memory_host` (**davdxpx / peanuts-turnip**, идея SVM — **Evenwake**), 64 КБ окна SMMU PTE `Mesa #16460` (**Artem Peshkov**), большие страницы GPU TLB `64 КБ / 1 МБ` (**chendo24 / Turnip Duo**), 4 патча сохранения аппаратного LRZ/Early-Z (**davdxpx**, **chendo24**), монотонный `SP_PS_INSTR_SIZE` для compute (**Boboetto / TLOU2-ARM-Launcher**), UBWC-тайлы 2D dispatch (**davdxpx**), пропуск лишнего сброса кэша под `sparseResidencyAliased` и пропуск `safe_const_variant` для VS (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**), **Mesa MR `!46065`** (**Aras Pranckevicius**), фикс UBWC `!47708` (**rusmitkov**, **davdxpx**), `ubwc_coherency_quirk` для A735 (**Sangeetha Pokala / Qualcomm**, `!47689`), защита `early_preamble` (`!47042` **Ali Milhim**, `!42153` **Connor Abbott**), helper-лейны и `DEVICE_LOST` (**chendo24**), бэкпорты Mesa: `504d7481`/`a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532`/`!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).
- **v1.1.3 (davdxpx / peanuts-turnip):** zero-submit present (`copy_sync_payloads`), `VK_EXT_external_memory_host`, батчинг `TU_OQ_WFI=2` + быстрый 32-битный OQ copy (`meta.json: supportsQueryWaitSkip / supportsHostPtrImport`), PGO-безопасная дедупликация compute-состояния и BR-only защита RB-регистров A7xx.
- **Полный аудит v1.1.2 + точечный CS 64 КБ:** стартовые `64 КБ` для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`), фиксы `ir3_opt_absneg` (`SAT`/`FABS→FNEG`), 64-битный lock-free кэш GPU timestamps, `vkCmdSetRenderingInputAttachmentIndicesKHR` и ключ кэша для `TU_UBO_SUBVEC4_LDC=1`.
- **Свежий чистый PGO-профиль (BotW + Super Mario Odyssey):** `1.12 млрд` счётчиков, исправлен `noinline`-хук `tu_pgo_flush.py` и добавлен строгий CI-гейт свежести PGO по всем горячим функциям — в тяжёлых сценах BotW такты CPU на `vkQueueSubmit` снижены на **−10…12%**, `passes` ускорены до **`2.23 мкс`**, `part submits` до **`19.0 мкс`**, `rec → GPU p90` до **`27.15 мс`**.
- **Стабильность в долгих сессиях:** полный сброс TLS-слота `kgsl_submit_reset()`, потолок `64 КБ` на переиспользование `push_set.mapped_ptr`, апстрим-фиксы **Mesa `6bdce2d3`** (**Birk Skyum**), **Mesa MR `!47634`** и **Mesa MR `!46706`** (**Ali Milhim**).

## Установка (Peanuts Native)

1. Скачайте `.zip` и не распаковывайте его.
2. **Peanuts › Settings › Graphics › GPU driver › From a file › Pick a zip file.**
3. Никаких переменных в **Extra environment** прописывать не нужно — адаптивный режим `TU_A730_PWR_CONSTRAINT=auto` включён по умолчанию (при желании можно вручную задать `=2`, `=1` или `=0`; для *Pokémon S/V* опционально `TU_UBO_SUBVEC4_LDC=1`).
4. Оценивайте производительность со 2-го запуска (после прогрева кэша шейдеров).

## Авторы и благодарности

[Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto (TLOU2-ARM-Launcher) · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
