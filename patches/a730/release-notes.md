Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий PGO: BotW + Mario Odyssey, 100% совпадение всех горячих функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ (26 патчей — 100% PGO)

- **Память KGSL и GPU TLB (`tu_knl_kgsl.cc` / `tu_device.cc`):**
  - Исправлен `VK_EXT_external_memory_host` (`priv_len = size`, `IOCOHERENT | WRITEBACK`, SVM `USE_CPU_MAP`, `never_unmap`, кэшированные типы и учёт бюджета кучи — **davdxpx / peanuts-turnip**, идея SVM — **Evenwake**).
  - **64 КБ окна SMMU PTE** (`Mesa #16460`) на A7xx/A8xx против редких нулевых чтений страниц на A730/A740/A750 (**Artem Peshkov**, через **davdxpx**).
  - **Большие страницы GPU TLB (`64 КБ` / `1 МБ`)** для крупных BO (**chendo24 / Turnip Duo**).
- **Ускорение GPU: LRZ / Early-Z, Compute и барьеры:**
  - **4 патча сохранения аппаратного LRZ и Early-Z:** полный `vkCmdClearAttachments` до draw (**davdxpx**), stencil без depth write (**chendo24** / **davdxpx**), branchless `VK_COMPARE_OP_EQUAL` со 100% PGO (**davdxpx**) и FS с побочными эффектами без depth write (**davdxpx**).
  - **Compute:** обновление `SP_PS_INSTR_SIZE` (context roll) только при росте размера шейдера (**Boboetto / TLOU2-ARM-Launcher**) + UBWC-дружественная высота тайлов для 2D dispatch (**davdxpx**).
  - **Барьеры:** отмена полного сброса кэша шейдеров под `sparseResidencyAliased`, пока нет sparse-aliased ресурсов (**chendo24 / Turnip Duo**).
- **Компилятор шейдеров и размер библиотеки:**
  - Пропуск неиспользуемого `safe_const_variant` для одиночных VS (**chendo24 / Turnip Duo**), **Mesa MR `!47855`** (ускорение `opt_jump` до ~37% — **Artem Peshkov**) и **Mesa MR `!46065`** (`-0.7 МБ` размер `.so` — **Aras Pranckevicius**).
- **Корректность и стабильность:**
  - Убраны проблемные float→int классы UBWC из MR `!47708` (**rusmitkov**, фикс на A740 — **davdxpx**); добавлен `ubwc_coherency_quirk` для Adreno 735 (**Sangeetha Pokala / Qualcomm**, MR `!47689`).
  - Защита `early_preamble` на A7xx: **MR `!47042`** (**Ali Milhim**, через **chendo24**) и `noinline` **MR `!42153`** (**Connor Abbott**, через **chendo24 / davdxpx**); helper-лейны для `OPC_SHFL`/`OPC_MOVS` и защита при `DEVICE_LOST` (**chendo24 / Turnip Duo**).
  - Свежие бэкпорты **Mesa `main` / MRs:** `504d7481` и `a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark / Qualcomm**), `3b9f4532` и `!47856` (**Job Noorman / Igalia**), `!47417` (**Danylo Piliaiev / Igalia**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).

## Основные изменения серии v1.1 (включая v1.1.2–v1.1.3)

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
