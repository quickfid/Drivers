Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий 3-игровой PGO v1.1.9: BotW + Mario Odyssey + Luigi's Mansion 3, 0 устаревших функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («Clean v1.1.5 KGSL Power + Profiler-Guided Hotpath Pack 0060–0062»)

- **Полный откат питания KGSL к чистой базе `v1.1.5` (`kgsl_a730_tuning.py` — Turnip A730):**
  - Полностью удалён userspace-гувернёр `TU_A730_PWR_CONSTRAINT=auto` (`L3_PWR_MAX`, динамический `CMDBATCH`, `READTIMESTAMP` на present, `clock_gettime` в `wait_timestamp_safe`), который конфликтовал со встроенным `GPU clock floor (auto)` в Peanuts Native.
  - По умолчанию снова работает чистый экономичный **`TU_A730_PWR_CONSTRAINT=2`** (только контекстный `KGSL_CONTEXT_PWR_CONSTRAINT`, ноль лишних ioctl, 100% совпадение PGO `kgsl_queue_submit`; ручные `=1` и `=0` сохранены).
- **3 новых точечных CPU-ускорения по реальному профилю `profraw` BotW + Mario Odyssey (`0060–0062` — Turnip A730, 100% PGO-gate safe, 0 изменений в картинке):**
  - **`0060` (`tu_descriptor_set.cc`):** ускорение **#1 (`write_ubo_descriptor`, 858 млн вызовов в BotW / 391 млн в Mario)** и **#4 (`write_combined_image_sampler_descriptor`, 180 млн / 103 млн)** самых горячих функций драйвера — вынос `switch(descriptorType)`, `count`, `stride` и инвариантных флагов из внутреннего цикла `tu_update_descriptor_sets()` и `tu_update_descriptor_set_with_template()`, прямые быстрые циклы для UBO и динамических `COMBINED_IMAGE_SAMPLER` + векторный `memset` вместо скалярных циклов зануления.
  - **`0061` (`tu_cmd_buffer.h` / `tu_cmd_buffer.cc`):** ускорение **#7 (`tu6_emit_vs_params`, 85 млн вызовов в BotW / 44.6 млн в Mario)** — при смене пайплайна, когда оба вершинных шейдера не используют driver-param константы (`offset == 0`) и смещения VFD (`vertex_offset`, `first_instance`) не менялись, пропускается повторная аллокация `sub_cs` и повторный `CP_SET_DRAW_STATE(VS_PARAMS)`.
  - **`0062` (`tu_pipeline.cc`):** lock-free 1 КБ `std::atomic<uint32_t>[256]` LUT-таблица для стандартных `VkFormat (< 256)` в `tu6_emit_vertex_input()` (`23.1 млн` вызовов в BotW / `13.6 млн` в Mario), убирающая десятки миллионов повторных обращений к `vk_format_to_pipe_format` / `tu6_format_vtx` / `fd6_vertex_format` / `util_format_is_pure_integer` / `util_format_description`.
- **Сохранены все проверенные CPU/GPU победы `0055–0059` и свежий 3-игровой PGO (`BotW + Super Mario Odyssey + Luigi's Mansion 3`, `1.31 млрд` счётчиков):** рекордные `passes 2.01 мкс`, `part submits 18.39 мкс`, `vkQueueSubmit 0.60 мс (23.08 мкс)`, `barriers 0.21 мкс`, `0` устаревших горячих функций.

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.9)

- **v1.1.9 («Anti-Microstutter Autotune, Fast Dynamic GMEM & 3-Game PGO» — Turnip A730):** 2-кадровый debounce `GMEM ↔ SYSMEM` + zero-syscall fast-path на 87.5% пассов (`0058`), 2× ускорение `tu_render_pass_gmem_config()` (`0059`) и свежий 3-игровой PGO (`1.31 млрд` счётчиков).
- **v1.1.6–v1.1.8 («Command Stream & L1D/L1I Polish» — Turnip A730):** пропуск лишних `CCU_CLEAN_COLOR | DEPTH` (`0055`), ленивое запекание `tu_init_hw()` с hot/cold split (`0056`, `−8.4%` на `part submits`), ленивый 1-layout тайлинг + `5.1 КБ` TLS-кэш без `.text.unlikely` (`0057`), рекордный `vkQueueSubmit` (`0.60 мс / 23.08 мкс`).
- **v1.1.5 («Shader Turbo Pack» — 4 патча, 100% PGO):** Zero-Deserialize быстрый путь кэша GPL+LTO без `nir_shader_clone()` (**Turnip A730**), точный отказ от лишней двойной компиляции `safe_const_variant` по `ir3_trim_constlen` (**Turnip A730**), структурный Fast-Skip в `ir3_optimize_loop()` (**Turnip A730**), единый смежный буфер `ir3_liveness` **Mesa MR `!47854`** (**Artem Peshkov**) + пропуск лишних `qsort()` (**Turnip A730**).
- **v1.1.4 (26 патчей — 100% PGO):** исправленный `VK_EXT_external_memory_host` (**davdxpx / peanuts-turnip**, идея SVM — **Evenwake**), 64 КБ окна SMMU PTE `Mesa #16460` (**Artem Peshkov**), большие страницы GPU TLB `64 КБ / 1 МБ` (**chendo24 / Turnip Duo**), 4 патча сохранения аппаратного LRZ/Early-Z (**davdxpx**, **chendo24**), монотонный `SP_PS_INSTR_SIZE` для compute (**Boboetto / TLOU2-ARM-Launcher**), UBWC-тайлы 2D dispatch (**davdxpx**), пропуск лишнего сброса кэша под `sparseResidencyAliased` и пропуск `safe_const_variant` для VS (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**), **Mesa MR `!46065`** (**Aras Pranckevicius**), фикс UBWC `!47708` (**rusmitkov**, **davdxpx**), `ubwc_coherency_quirk` для A735 (**Sangeetha Pokala / Qualcomm**, `!47689`), защита `early_preamble` (`!47042` **Ali Milhim**, `!42153` **Connor Abbott**), helper-лейны и `DEVICE_LOST` (**chendo24**), бэкпорты Mesa: `504d7481`/`a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532`/`!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).
- **v1.1.3 (davdxpx / peanuts-turnip):** zero-submit present (`copy_sync_payloads`), `VK_EXT_external_memory_host`, батчинг `TU_OQ_WFI=2` + быстрый 32-битный OQ copy (`meta.json: supportsQueryWaitSkip / supportsHostPtrImport`), PGO-безопасная дедупликация compute-состояния и BR-only защита RB-регистров A7xx.
- **v1.1.2 + PGO:** стартовые `64 КБ` для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`), фиксы `ir3_opt_absneg`, 64-битный lock-free кэш GPU timestamps, свежий мульти-игровой PGO (`1.12 млрд` счётчиков).

## Установка (Peanuts Native)

1. Скачайте `.zip` и не распаковывайте его.
2. **Peanuts › Settings › Graphics › GPU driver › From a file › Pick a zip file.**
3. Никаких переменных в **Extra environment** прописывать не нужно — чистый экономичный режим `TU_A730_PWR_CONSTRAINT=2` включён по умолчанию (при желании можно вручную задать `=1` или `=0`; для *Pokémon S/V* опционально `TU_UBO_SUBVEC4_LDC=1`).
4. Кэш шейдеров от `v1.1.5–v1.1.10` полностью совместим.

## Авторы и благодарности

[Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto (TLOU2-ARM-Launcher) · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
