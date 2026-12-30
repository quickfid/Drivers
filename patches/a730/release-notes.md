Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий 3-игровой PGO v1.1.9: BotW + Mario Odyssey + Luigi's Mansion 3, 0 устаревших функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («Universal Tiling, Zero-Alloc Autotune & Dead FS Output Pack»)

- **Откат `ir3_sched` из `v1.1.12`:** по замерам на Adreno 730 перестановка инструкций ради регистров в VS/CS ухудшала скрытие задержек (`+0.15 мс` GPU p50, `+78 КБ` кэша шейдеров) — удалён полностью, возвращён чистый GPU-кодген `v1.1.11` (с сохранённым `0063` depth-only dead varying strip).
- **Возврат аппаратного тайлинга `TILE6_3` для mutable-текстур (`0064`, `tu_image.cc` — Turnip A730):**
  - Исправлен баг `format_list_has_swaps()` на Adreno 730 (`ubwc_all_formats_compatible = false`), который сбрасывал в `TILE6_LINEAR` списки с одинаковым swap (`B8G8R8A8_UNORM + UINT`, `B10G10R10A2_UNORM + UINT`) и одноплоскостные 8/64/128-бит mutable-текстуры без `fmt_list` (`R8`, `RGBA16F`, `RG32F`, `RGBA32F`, BC/ASTC) — работает универсально во всех играх и эмуляторах.
- **Zero-Alloc `tu_autotune` + чистый `PROFILED` (`0065`, `tu_autotune.h/cc` — Turnip A730):**
  - Заменена heap `std::unordered_map all_renderpasses` на 16-слотовую inline-таблицу в L1D (с ленивым overflow для монолитных CB >16 пассов) + race-free переиспользование несабмиченных `rp_entry_batch` в `reset()` → **минус ~240 `malloc`/`free` на каждый кадр** (~7 200/с в 30 FPS, ~14 400/с в 60 FPS) без изменения PGO-гейта.
  - Исправлена гонка потоков и лишние BO-аллокации в опциональном `TU_AUTOTUNE_ALGO=profiled` (по умолчанию остаётся проверенный `BANDWIDTH`).
- **Вырезание мёртвых цветовых выходов FS (`0066`, `tu_shader.h/cc`, `tu_pipeline.cc` — Turnip A730):**
  - В полных не-library пайплайнах с выключенной записью MRT (`colorWriteMask == 0` / `VK_FORMAT_UNDEFINED` / unused, напр. alpha-test `discard` depth-prepass листвы/травы и частичный G-buffer) удаляются мёртвые `store_output` до `tu_link_shaders()` с ключом кэша `tu_shader_key::dead_color_outputs` → `nir_opt_dce` и линковка срезают лишнюю математику и текстурные выборки и в FS, и в VS при **100% нативном `FP32`** (со всеми защитами под `alphaToCoverage`, `dual_src_blend`, dynamic state и `cal->color_map`).
- **Сохранена вся чистая база `v1.1.11`:** чистое питание `TU_A730_PWR_CONSTRAINT=2`, рекордные CPU-патчи `0055–0063` и свежий 3-игровой PGO (`1.31 млрд` счётчиков, **0** hot-gated промахов).

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.12)

- **v1.1.12 (`0063`, `tu_shader.cc` — Turnip A730, по идее замеров `davdxpx`):** вырезание мёртвых varying'ов на полных depth-only / теневых проходах без FS (`empty_fs`) через временный `noop_fs`.
- **v1.1.11 («Clean v1.1.5 KGSL Power + Profiler-Guided Hotpath Pack 0060–0062» — Turnip A730):** полный откат KGSL к чистому `TU_A730_PWR_CONSTRAINT=2` + 3 CPU-ускорения по профилю `profraw` BotW/Mario (`0060` hoisted `tu_update_descriptor_sets` UBO/CIS + `memset`, `0061` zero-alloc `tu6_emit_vs_params` при смене пайплайна, `0062` 1 КБ lock-free LUT `VkFormat` в `tu6_emit_vertex_input` → рекордные `draws 0.44 мкс`, `pipelines 0.77 мкс`).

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
