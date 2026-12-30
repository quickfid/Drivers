Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий PGO: BotW + Mario Odyssey, 100% совпадение всех горячих функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («Shader Turbo Pack» — 4 патча, 100% PGO и бит-в-бит идентичный GPU-код)

- **Zero-Deserialize быстрый путь кэша GPL+LTO (`tu_pipeline.cc` / `tu_shader.cc` — Turnip A730):** при линковке кэшированных GPL+LTO пайплайнов драйвер больше не распаковывает сохранённый NIR и не переупаковывает его обратно ради `blake3` — хэширование идёт напрямую по готовым байтам (100% совместимость со старым кэшем, в **5–20×** быстрее cache hit). Также убрано лишнее клонирование `nir_shader_clone()` при сохранении LTO-библиотек.
- **Точный отказ от двойной компиляции `safe_const_variant` (`tu_pipeline.cc` / `tu_shader.cc` — Turnip A730):** для полных монолитных и LTO-пайплайнов проверка `ir3_trim_constlen()` (включая `empty_fs` на depth-only/теневых проходах) выполняется по всем стадиям сразу — тяжёлые фрагментные/геометрические шейдеры (`constlen > 128`) больше не компилируются дважды вхолостую, кэш на диске худеет, а `shader->variant` не получает паразитное раздувание `pvtmem` / сброс `per_wave`.
- **Структурный Fast-Skip в `ir3_optimize_loop()` (`ir3_nir.c` — Turnip A730):** пропуск холостых deref/var/loop/if/phi проходов (включая `nir_metadata_loop_analysis` в `nir_opt_loop_unroll` и `dominance` в `nir_opt_if`) на шейдерах без соответствующих конструкций с мгновенной перепроверкой после `nir_lower_vars_to_ssa` / `nir_opt_dce` / `nir_opt_peephole_select` / `nir_opt_dead_cf` → **−15…25%** времени NIR-компиляции при **100% бит-в-бит идентичном коде**.
- **Оптимизация `ir3_liveness` в регистровом аллокаторе (`ir3_liveness.c` / `ir3_ra.h`):**
  - **Mesa MR `!47854`** (**Artem Peshkov**) — единый смежный чередующийся `calloc`-буфер для `live_in`/`live_out` (меньше аллокаций `ralloc` и выше локальность L1/L2-кэша).
  - Быстрый путь в `ir3_liveness_index_uses()` (**Turnip A730**) — пропуск ~90–95% вызовов `qsort()` на 2-элементных и уже монотонных списках `ip`.

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.4)

- **v1.1.4 (26 патчей — 100% PGO):** исправленный `VK_EXT_external_memory_host` (**davdxpx / peanuts-turnip**, идея SVM — **Evenwake**), 64 КБ окна SMMU PTE `Mesa #16460` (**Artem Peshkov**), большие страницы GPU TLB `64 КБ / 1 МБ` (**chendo24 / Turnip Duo**), 4 патча сохранения аппаратного LRZ/Early-Z (**davdxpx**, **chendo24**), монотонный `SP_PS_INSTR_SIZE` для compute (**Boboetto / TLOU2-ARM-Launcher**), UBWC-тайлы 2D dispatch (**davdxpx**), пропуск лишнего сброса кэша под `sparseResidencyAliased` и пропуск `safe_const_variant` для VS (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**), **Mesa MR `!46065`** (**Aras Pranckevicius**), фикс UBWC `!47708` (**rusmitkov**, **davdxpx**), `ubwc_coherency_quirk` для A735 (**Sangeetha Pokala / Qualcomm**, `!47689`), защита `early_preamble` (`!47042` **Ali Milhim**, `!42153` **Connor Abbott**), helper-лейны и `DEVICE_LOST` (**chendo24**), бэкпорты Mesa: `504d7481`/`a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532`/`!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).
- **v1.1.3 (davdxpx / peanuts-turnip):** zero-submit present (`copy_sync_payloads`), `VK_EXT_external_memory_host`, батчинг `TU_OQ_WFI=2` + быстрый 32-битный OQ copy (`meta.json: supportsQueryWaitSkip / supportsHostPtrImport`), PGO-безопасная дедупликация compute-состояния и BR-only защита RB-регистров A7xx.
- **Полный аудит v1.1.2 + точечный CS 64 КБ:** стартовые `64 КБ` для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`), фиксы `ir3_opt_absneg` (`SAT`/`FABS→FNEG`), 64-битный lock-free кэш GPU timestamps, `vkCmdSetRenderingInputAttachmentIndicesKHR` и ключ кэша для `TU_UBO_SUBVEC4_LDC=1`.
- **Режим питания KGSL `TU_A730_PWR_CONSTRAINT=2` по умолчанию:** оставляет контекстный `KGSL_CONTEXT_PWR_CONSTRAINT` и убирает избыточный per-batch `KGSL_CMDBATCH_PWR_CONSTRAINT` на каждом из ~55 сабмитов/кадр (переменные вбивать не нужно; при желании можно переключить на `=1` или `=0`).
- **Свежий чистый PGO-профиль (BotW + Super Mario Odyssey):** `1.12 млрд` счётчиков, исправлен `noinline`-хук `tu_pgo_flush.py` и добавлен строгий CI-гейт свежести PGO по всем горячим функциям — в тяжёлых сценах BotW такты CPU на `vkQueueSubmit` снижены на **−10…12%**, `passes` ускорены до **`2.23 мкс`**, `part submits` до **`19.0 мкс`**, `rec → GPU p90` до **`27.15 мс`**.
- **Стабильность в долгих сессиях:** полный сброс TLS-слота `kgsl_submit_reset()`, потолок `64 КБ` на переиспользование `push_set.mapped_ptr`, апстрим-фиксы **Mesa `6bdce2d3`** (**Birk Skyum**), **Mesa MR `!47634`** и **Mesa MR `!46706`** (**Ali Milhim**).
- **20-минутный стресс-тест BotW (в чехле + Wi-Fi/сеть):** **`4.27 Вт`**, пик SoC `74 °C`, **0 утечек ОЗУ** (`1700 → 2250 MiB`), стабильные **`30.21 FPS`** в тяжёлых сценах.

## Установка (Peanuts Native)

1. Скачайте `.zip` и не распаковывайте его.
2. **Peanuts › Settings › Graphics › GPU driver › From a file › Pick a zip file.**
3. Никаких переменных в **Extra environment** прописывать не нужно (для *Pokémon S/V* можно опционально добавить `TU_UBO_SUBVEC4_LDC=1`).
4. Оценивайте производительность со 2-го запуска (после пересборки кэша шейдеров).

## Авторы и благодарности

[Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto (TLOU2-ARM-Launcher) · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
