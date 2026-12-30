Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий PGO: BotW + Mario Odyssey, 100% совпадение всех горячих функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («Zero-Spike Thermal-Aware KGSL Governor & Hot L1I Tiling Cache» — 100% PGO)

- **Полностью переработанный адаптивный гувернёр `TU_A730_PWR_CONSTRAINT=auto` (`tu_knl_kgsl.cc` — Turnip A730):**
  - **Устранены скачки до 7 Вт на старте и загрузках:** убраны все триггеры, обманывавшиеся задержками CPU/преварма/диска (`dt_ns > 1.18×budget`, `rec_span × submits / done`, мгновенный `submits == 8`), и добавлено **90-кадровое окно тишины** при старте и после любого экрана загрузки (`dt > 150 мс`) — в это время GPU строго остаётся на спокойной базе `=2` (`batch = 0`), не складывая 3.5 Вт пикового GPU поверх 3.5 Вт CPU-преварма.
  - **100% чистая детекция перегрузки именно GPU (`≥ 3 кадра подряд`):** буст включается только если сам GPU не успел дорисовать прошлый кадр (`prev_unretired`) или CPU реально спал в `WAITTIMESTAMP` `≥ 30%` бюджета кадра **3 кадра подряд** (единичные автосейвы/склейки игнорируются; быстрый возврат в `=2` через 10 спокойных кадров).
  - **Анти-троттлинг защита (Thermal-Fight Backoff):** если в долгой 20-минутной сессии буст держится `≥ 90` кадров и GPU всё равно упирается в тепловой потолок SoC (`≥ 60` кадров перегрузки), гувернёр не борется впустую с термальным DCVS, а мягко откатывается в спокойный `=2` на 90 кадров.
  - **Ноль оверхеда на горячем `kgsl_queue_submit`:** полностью убран вызов хука и `clock_gettime` из `kgsl_queue_submit` (осталось ровно одно branchless-чтение атомика — 100% совпадение с PGO-профилем!), а `wait_timestamp_safe` пропускает `clock_gettime` на `vkGetFenceStatus` (`timeout == 0`).
  - **Универсальность на всех Snapdragon:** авто-проб `KGSL_CONSTRAINT_PWR_PERC` (плавные ступени `NONE → 55% → 72% → 85%` на новых ядрах 8 Gen 3 / 8 Elite; спокойная база `=2` + точечный `CMDBATCH` на SM8475 / 8+ Gen 1 / 7+ Gen 2 / 8 Gen 2). Ручные режимы `2 | 1 | 0` сохранены.
- **Фикс `-fsplit-machine-functions` в `5.1 КБ` кэше тайлинга (`tu_util.cc` — Turnip A730):** убран инвертированный `unlikely()` на горячем пути `tu_framebuffer_get_tiling_config()` (который вызывается ~200 раз/кадр в Dynamic Rendering и уводил кэш-попадание в холодную секцию `.text.unlikely`!), а медленный промах/FDM-пересчёт изолирован в `__attribute__((cold, noinline))` — теперь горячий 296-байтовый хит остаётся прямо в L1 I-кэше и L1 D-кэше.

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.7)

- **v1.1.6–v1.1.7 («Command Stream & L1D/L1I Polish» — Turnip A730):** умный пропуск лишних `CCU_CLEAN_COLOR | DEPTH` в `tu_EndCommandBuffer()` (`0055`), ленивое запекание `tu_init_hw()` с hot/cold split (`0056`, `−8.4%` на `part submits`), ленивый 1-layout расчёт тайлинга + `5.1 КБ` TLS-кэш (`0057`), рекордный `vkQueueSubmit` (`0.60 мс / 23.34 мкс`).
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
