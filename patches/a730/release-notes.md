Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2) на базе **Mesa `main`** (@MESA@), 100% нативная точность `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Назначение |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 *(свежий 3-игровой PGO: BotW + Mario + LM3, `0` устаревших горячих функций)* |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO (без Full LTO) |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами |

## Главное в v@VERSION@

- **UBWC до первого чужого view на Adreno 730 (`0076`, адаптация идеи `davdxpx / peanuts-turnip`):**
  - Включает `ubwc_demotable = True` на `a7xx_gen1` (Adreno 730) для mutable-текстур: образ остаётся сжатым в UBWC до тех пор, пока реально не появится `VkImageView` с несовместимым форматом, после чего автоматически и безопасно сбрасывается (демотируется) в линейный/несжатый вид.
  - Полностью интегрировано с быстрыми циклами записи дескрипторов из `0072` (`tu_resolve_ubwc_iview` во всех 3 fast-loop путях `tu_update_descriptor_sets` и `write_image_descriptor`).
  - В **Eden / Citron / Winlator** работает сразу; в **Peanuts Native** по умолчанию безопасно неактивно (`DM_VK_UBWC_RAWVIEW=1`), а для проверки снижения нагрузки на GPU/память можно протестировать `DM_VK_UBWC_RAWVIEW=0` в Extra environment (проверено в BotW, Mario Odyssey и Luigi's Mansion 3 — без артефактов).
- **Оптимизации пайплайна и компилятора (`0073`–`0075`, `davdxpx / peanuts-turnip`):**
  - `0073`: пропуск лишних VPC-зависимостей и выходов при пустом FS (`fs_never_runs` — вторая часть `0040`, shadow/depth-only проходы).
  - `0074`: приоритет меньшего расхода регистров (`fewer_registers`) в планировщике `ir3` для VS и CS без ущерба для FS (выше occupancy на вершинных и вычислительных шейдерах).
  - `0075`: корректное переприменение `feedback_loop` на каждом проходе (`dyn_dirty`), устраняет редкие артефакты/рассинхроны состояния между сабпассами.
- **Обновлённый 3-игровой PGO (`BotW + Super Mario Odyssey + Luigi's Mansion 3`):** собран заново на `v1.1.18-pgo-gen` (включая горячие пути `0073`–`0076`), `0` устаревших горячих функций.

## База серии v1.1 (уже внутри)

- **CPU-энкодер (`0070`–`0072`):** L1D-кэш `cur_bo`/`cur_bo_map` и POT-выравнивание без `UDIV` в `tu_cs`, регистровый кэш и маски-фильтры в `vk_dynamic_graphics_state_copy`, прямой `tu_CmdPushDescriptorSetKHR` и NEON fast-loops в `tu_update_descriptor_sets`.
- **Фиксы стабильности и памяти (`0066`–`0069`):** `ir3` `is_scan_loop_exit` `(jp)` nop-guard (`davdxpx`), защита `VK_NULL_HANDLE` в descriptor buffer (`102f3da1`), слабые ссылки device pipeline cache (`!47886`), 32-bit IB1/IB2 + фикс утечек sparse BO (`!47741`).
- **Опорные замеры линейки (POCO F5 Pro — Peanuts Native, `v1.1.17`):** BotW `4.35 Вт`, `1% Low 26.85 FPS`, `r2g p50/p90 = 24.91 / 27.01 мс`, `GPU p50/p90 = 21.37 / 22.77 мс`, Turnip `vk = 4.92 мс @ 2 ГГц`; Luigi's Mansion 3 `3.39 Вт / 70 °C`, `0` GPU-просадок ≥ 30 мс; Super Mario Odyssey `60.22 FPS`, `3.28 Вт / 64 °C`.

## Установка (Peanuts Native)

1. Скачайте `.zip` (не распаковывая) → **Settings › Graphics › GPU driver › From a file**.
2. В **Extra environment** ничего обязательного прописывать не нужно (`TU_A730_PWR_CONSTRAINT=2` включён по умолчанию; опционально: `DM_VK_UBWC_RAWVIEW=0` для активации `0076` в Peanuts Native, `TU_UBO_SUBVEC4_LDC=1` для *Pokémon S/V*).
3. Оценивайте плавность и ватты со **2-го запуска** (после прогрева кэша пайплайнов).

## Авторы и благодарности

[Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · airidosas252 · Vamsi Chitta · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
