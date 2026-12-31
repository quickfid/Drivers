Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий 3-игровой PGO v1.1.9: BotW + Mario Odyssey + Luigi's Mansion 3, 0 устаревших функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ («WFI-Accurate DCVS-Invariant GPU Autotuner & Regression Cleanup»)

- **Игровой DCVS-инвариантный автотюнер `GMEM/SYSMEM` по умолчанию (`0065`, `tu_autotune.h/cc` — Turnip A730):**
  - **Исправлен критический баг Mesa в `PROFILED` (`tu6_sysmem_render_end`):** раньше `SYSMEM` снимал `CP_ALWAYS_ON_COUNTER` без `WFI` (мерил время постановки команд в очередь CP вместо работы RB/SP) и ошибочно перекашивал выбор в `SYSMEM`. Теперь `WFI` ставится вокруг замеров **только в коротком окне профилирования**, сравнивая `GMEM` и `SYSMEM` 1:1 по реальному кремнию.
  - **Иммунитет к скачкам KGSL DCVS:** строго парное чередование `GMEM → SYSMEM` на соседних кадрах + масштабно-инвариантная метрика `((S - G) * 1000) / (S + G)` (частота GPU сокращается математически) + отсечка выбросов и preemption-спайков `> 50 мс`.
  - **Плавный staggered-прогрев без фризов:** макс. 4 профилируемых прохода за окно 16 мс (остальные ждут очереди на `BANDWIDTH` без создания записей в таблице) → быстрый гарантированный лок за 6–10 пар (~0.4–0.7 с на группу) с энергоэффективным tie-breaker в **GMEM** (2 MB SRAM на кристалле вместо LPDDR5 при `≥ 8 draws`).
  - **Нулевой оверхед после прогрева (99.9% игры):** 0 `BO`-аллокаций, 0 `WFI`, 0 `CP_REG_TO_MEM`, **0 `ZPASS_DONE`-столлов в GPU** (лучше штатного `BANDWIDTH`), 0 лишних `fence_cs` сабмитов + 16-слотовая inline-таблица и переиспользование `rp_entry_batch`.
  - **Потокобезопасный авто-unlock при смене сцены:** отслеживание `locked_draw_count` с поколением `generation` (`> 2× + 8 draws` на 4 кадра подряд → перепрофилирование).
  - **Исправлены ещё 4 бага Mesa:** underflow `samples_end - samples_start` на Adreno 730 при прерывании между тайлами (полезно и для `TU_AUTOTUNE_ALGO=bandwidth`), деление на ноль в `adaptive_average::get()`, защита от `map == nullptr` и вытеснения горячих проходов в `reap_old_rp_histories()` (zero-syscall refresh `last_use_ts`). DXVK/vkd3d сохраняют свой `drirc prefer_sysmem`, ручной откат: `TU_AUTOTUNE_ALGO=bandwidth`.
- **Удалены доказанные регрессы из `v1.1.11`–`v1.1.13`:**
  - Убран `0060` (`tu_update_descriptor_sets`) — менял CFG самой горячей функции поверх PGO `v1.1.9` и замедлял `push descriptors` на `+12.7%` (теперь 100% PGO-матч возвращён).
  - Убран `0066` (dead FS MRT strip) — расщеплял кэш пайплайнов на `+64 КБ` без измеримого выигрыша GPU.

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.13)

- **v1.1.13 (`0064`, `tu_image.cc` — Turnip A730):** откат `ir3_sched` + сохранение аппаратного тайлинга `TILE6_3` для mutable-текстур с одинаковым swap (`BGRA8`, `B10G10R10A2`) и одноплоскостных 8/64/128-бит текстур без `fmt_list`.
- **v1.1.12 (`0063`, `tu_shader.cc` — Turnip A730, по идее замеров `davdxpx`):** вырезание мёртвых varying'ов на полных depth-only / теневых проходах без FS (`empty_fs`) через временный `noop_fs`.
- **v1.1.11 («Clean v1.1.5 KGSL Power + Hotpath Pack 0061–0062» — Turnip A730):** возврат чистого `TU_A730_PWR_CONSTRAINT=2` + zero-alloc `tu6_emit_vs_params` (`0061`) + 1 КБ lock-free LUT `VkFormat` в `tu6_emit_vertex_input` (`0062`).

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
