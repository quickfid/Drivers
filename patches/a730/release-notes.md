Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2) на базе **Mesa `main`** (@MESA@), 100% нативная точность `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Назначение |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 *(3-игровой PGO: BotW + Mario + LM3, `0` устаревших функций)* |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO (без Full LTO) |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами |

## Главное в v@VERSION@

- **Ускорение CPU-энкодера команд (`0070`–`0072`, Turnip A730):**
  - `tu_cs` (`0070`): кэш `cur_bo`/`cur_bo_map` в первой L1D-линии, замена `UDIV` на битовые маски степеней двойки в `tu_cs_alloc`/`tu_cs_begin_sub_stream_aligned` и cold/noinline split `tu_cs_reserve_space`.
  - `vk_dynamic_graphics_state_copy` (`0071`): регистровый кэш `src->set`, быстрый выход при пустой маске и 5 полусловных масок-фильтров с `STATIC_ASSERT`.
  - Прямой `tu_CmdPushDescriptorSetKHR` (`0072`): обход двух обёрток (`vk_common` → `CmdPushDescriptorSet2KHR`) + вынос инвариантов и NEON `memset` в `tu_update_descriptor_sets` (почти в 4× меньше срабатываний веток в PGO).
- **4 фикса стабильности и памяти (`0066`–`0069`):**
  - `0066`: сохранение `(jp)` после subgroup scan loop в `ir3/opt_jump` (**davdxpx / peanuts-turnip**).
  - `0067`: защита от segfault при `VK_NULL_HANDLE` слоте в `tu_set_descriptor_buffer_offsets` (Mesa `102f3da1`, **Vamsi Chitta / Qualcomm**).
  - `0068`: слабые ссылки для implicit device pipeline cache — меньше удержание RAM (Mesa MR `!47886`, **Artem Peshkov**, **airidosas252**).
  - `0069`: `TU_BO_ALLOC_FORCE_32BIT` для всех IB1/IB2 + фикс утечек sparse BO (Mesa MR `!47741`, **Danylo Piliaiev / Igalia**).
- **Свежий 0-mismatch 3-игровой PGO (`BotW + Mario Odyssey + Luigi's Mansion 3`):** `24 711` активных счётчиков (`18.68 млрд` срабатываний), **`0` устаревших функций**.

## Тесты (POCO F5 Pro — Peanuts Native)

| Метрика (BotW 30 FPS, чистый геймплей) | `v1.1.16` | **`v1.1.17` *(15.2 мин)*** | Изменение |
|---|:---:|:---:|:---:|
| **Потребление (`watts_avg`)** | `4.43 Вт` | **`4.35 Вт`** | **`−0.08 Вт` (рекорд)** |
| **`1% Low` FPS** | `25.64` | **`26.85`** | **`+1.21 FPS`** *(11.1 мин 0 просадок)* |
| **`r2g` (`p50 / p90`)** | `25.67 / 28.03 мс` | **`24.91 / 27.01 мс`** | **`−0.76 / −1.02 мс`** |
| **GPU (`p50 / p90`)** | `21.76 / 23.26 мс` | **`21.37 / 22.77 мс`** | **`−0.39 / −0.49 мс`** |
| **Драйвер Turnip `vk` (`@ 2 ГГц`)** | `5.40 мс` | **`4.92 мс`** | **`−8.9%`** *(сырое `−11.7%`)* |
| `vkCmdDraw*` / `part submits` / `push desc` (`@ 2 ГГц`) | `0.384` / `19.21` / `0.270 мкс` | **`0.352` / `17.48` / `0.255 мкс`** | **`−8.3%` / `−9.0%` / `−5.6%`** |
| **Прогрев кэша на старте (`creating`)** | `49 мс` | **`37 мс`** | `0` тяжёлых компиляций |

*Также проверено в линейке v1.1: **Luigi's Mansion 3** (`3.39 Вт / 70 °C`, `0` GPU-просадок ≥ 30 мс, `−45%` статтеров vs `v1.0.72`) и **Super Mario Odyssey** (`60.22 FPS`, `3.28 Вт / 64 °C`).*

## Установка (Peanuts Native)

1. Скачайте `.zip` (не распаковывая) → **Settings › Graphics › GPU driver › From a file**.
2. В **Extra environment** ничего прописывать не нужно (`TU_A730_PWR_CONSTRAINT=2` включён по умолчанию; для *Pokémon S/V* опционально `TU_UBO_SUBVEC4_LDC=1`).
3. Оценивайте плавность и ватты со **2-го запуска** (после прогрева кэша пайплайнов).

## Авторы и благодарности

[Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · airidosas252 · Vamsi Chitta · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
