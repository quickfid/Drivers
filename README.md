# Turnip A730

Кастомный Vulkan-драйвер **Mesa Turnip** для **Adreno 730 / 725** (Snapdragon 8 Gen 1 и 8+ Gen 1, `a7xx gen1`, Android 15+), заточенный под **Peanuts Native** и другие Vulkan-эмуляторы.

Главная цель — **ровный фреймтайм без микрофризов, минимальный нагрев и расход батареи, и 100% честная картинка без артефактов (полный FP32)**.

> **Основа:** форк и развитие **[DD-Turnip (Droid-Deck/Drivers)](https://github.com/Droid-Deck/Drivers)**, перенесённый на актуальный **Mesa `main`** (`37685b9c3e`).

---

## Скачать последнюю версию

👉 **[Releases — Turnip A730 v1.0.41 (Latest)](https://github.com/quickfid/Drivers/releases/latest)**

- **`Turnip-A730-v1.0.41.zip`** — основная сборка с **Full LTO + On-Device PGO + ARMv8.5-A + No-VS-Preamble** (рекомендуется для Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2).
- **`Turnip-A730-v1.0.41-noPGO.zip`** — универсальная сборка с **Full LTO + ARMv8.5-A + No-VS-Preamble, без PGO** (для любых игр и совместимых Adreno 740/750/735).
- **`Turnip-A730-v1.0.41-noLTO.zip`** — запасная сборка без LTO (на случай редкой несовместимости).

---

## Для каких процессоров подходит драйвер (проверено по коду сборки)

### Предпочтительные (100% нативная оптимизация)
- **Snapdragon 8+ Gen 1** (`SM8475`, Adreno 730) — **главный целевой процессор** (именно на нём собран PGO-профиль и настроено `-mtune=cortex-a710`)
- **Snapdragon 8 Gen 1** (`SM8450`, Adreno 730)
- **Snapdragon 7+ Gen 2** (`SM7475`, Adreno 725 — тот же кристалл `a7xx gen1` с 2 МБ GMEM)

Почему именно они: драйвер собран с флагами `-march=armv8.5-a+fp16+dotprod+crypto+crc -mtune=cortex-a710`, автотюнер GMEM (`tu_autotune_a730.py`) и порог Wave128 (`ir3_wave128_a730.py`) рассчитаны под параметры Adreno 730/725 (`2 МБ GMEM`, `reg_size_vec4 = 96`), а фиксы `MR !45752`, `MR !46556`, `MR !47479` адресно правят `a7xx gen1`.

### Совместимы (работают, но без адресного профилирования)
- **Snapdragon 8 Gen 2** (Adreno 740), **8 Gen 3** (Adreno 750), **8s Gen 3** (Adreno 735) — их ядра поддерживают `ARMv8.5-A`, а патчи (`chip >= 7` / `gen == 7`) применимы ко всей линейке A7xx. Для них лучше выбирать сборку **`Turnip-A730-v1.0.41-noPGO.zip`**.

### Не подойдёт
- **Snapdragon 888 / 888+ / 870 / 865 / 855 / 778G / 7 Gen 1** — их ядра (ARMv8.2-A) **не поддерживают инструкции `ARMv8.5-A`** (вылет с `SIGILL`), плюс у большинства из них GPU Adreno 6xx.
- **Snapdragon 8 Elite (Adreno 830, `a8xx`)** — другое поколение GPU.

---

## Сравнение всех трёх поколений драйвера (реальные тесты)

Замеры сделаны на **POCO F5 Pro** (Snapdragon 8+ Gen 1 / Adreno 730, Android 15) в **The Legend of Zelda: Breath of the Wild (1.9.0 + DLC, 30 FPS, SGSR1)** в Peanuts Native (`DM_VK_CHUNK_PASS=200`):

| Показатель | Первые сборки (`v1.0.6`–`v1.0.19`) | Прошлая база (`v1.0.35`, Full LTO + ARMv8.5-A) | Финал (`v1.0.41`, Full LTO + PGO + No-VS-Preamble) |
| :--- | :--- | :--- | :--- |
| **Фреймтайм и просадки** | Скачки фреймтайма, дропы на 1–2 кадра | **30.2 fps** (`p50 33.12 / p95 33.18 мс`), `0 dropped` (12 600 кадров) | **30.2 fps** (`p50 33.11 / p95 33.14 / max 33.17 мс`), **`0 dropped`** на 19 371 кадре (11 мин) |
| **CPU-энкодер (`encoder on a core`)** | `12.2–13.7 мс` | `10.5–12.3 мс` (`12.3 мс` при ~3 900 draws) | **`10.4 мс`** при ~3 900 draws (**−1.9 мс** к `v1.0.35`, **−3.3 мс** к старту) |
| **`draws` (при ~3 900 draws/кадр)** | `2.43–2.65 мс` | `2.15 мс` | **`1.63 мс`** (**−24%** к `v1.0.35`, **−35%** к старту; на 5 278 draws — `2.01 мс` = `0.38 мкс/draw`) |
| **`push descriptors` (при ~3 900 draws)** | `1.58–1.62 мс` | `1.22 мс` (`1.42–1.44 мс` в пиках) | **`1.01 мс`** (**−17%** к `v1.0.35`, **−37%** к старту) |
| **`passes` / `part submits` (~3 900 draws)** | `~1.35 мс` / `~1.45 мс` | `1.18 мс` / `1.34 мс` | **`0.97 мс`** (**−18%**) / **`0.89 мс`** (**−34%**) |
| **Нагрузка GPU (`GPU busy p50 / p90`)** | пики `25.0 / 26.8 мс` (`v1.0.27`: `22.8 / 25.0 мс`) | `21.4 / 24.2 мс` | **`20.9 мс`** при ~3 900 draws (`21.4–22.5 мс` даже на 5 278 draws), `GPU clock floor` **100% на `0%`** |
| **Потребление и нагрев** | `4.5–5.2 Вт` (пики до `7 Вт`), заметный нагрев через 10–15 мин | `~4.3 Вт`, `thermal 0` (7 мин), пик SoC `70 °C` | **`~4 Вт`**, **`thermal 0` все 11 минут**, телефон остаётся холодным, без троттлинга |
| **Качество картинки** | 100% FP32 | 100% FP32 (ноль артефактов, SGSR / ZeroFG) | **100% FP32** (ноль артефактов, `0 failed` пайплайнов, SGSR / ZeroFG) |

---

## Что улучшено

### 1. Сборка, PGO и компилятор (быстрее процессор, меньше нагрев)
- **Реальный on-device LLVM IR PGO (`Profile-Guided Optimization`)** — профиль собран прямо на POCO F5 Pro в реальной игре (**7 802 функции**, **18.6 млрд вызовов**) и зашит в сборку (`patches/a730/turnip_pgo.profraw.gz`). Ускоряет горячие функции CPU-энкодера (`draws`, `push descriptors`, `passes`, `part submits`) на **17–34%**.
- **Full LTO + `-fwhole-program-vtables`** (Clang 19 / Android NDK r28) — компилятор оптимизирует весь драйвер целиком, убирая лишние переходы между модулями.
- **Инструкции процессора Snapdragon 8+ Gen 1 (`-march=armv8.5-a+fp16+dotprod+crypto+crc -mtune=cortex-a710`)** — код драйвера настроен ровно под ядра ARMv9 и Cortex-A710.

### 2. Наши собственные оптимизации под Adreno 730 и Peanuts Native
- **Расширенный режим Wave128 на Adreno 730** (`ir3_wave128_a730.py`) — пограничные FP32-шейдеры (до 64 полных регистров) выполняются пачками по 128 потоков вместо 64.
- **Усиленный Wave128 Early-Preamble `2.0×` (FS/CS) + No-VS-Preamble** (`ir3_wave128_preamble.py` + `ir3_no_vs_preamble_a730.py`) — выносит общую математику в `SHPS` на пиксельных/compute-шейдерах и отключает лишнюю преамбулу на вершинных шейдерах (как в закрытом драйвере Qualcomm и `faux123 v1.3.1`).
- **Ускорение горячего пути CPU-энкодера** (`tu_cpu_hotpath_a730.py`): прямой бинд Push Descriptors, пропуск повторных `vkCmdBindVertexBuffers2`, увеличенные буферы команд `draw_cs` / `sub_cs` (32 КБ).
- **Тюнинг быстрой памяти чипа GMEM (2 МБ)** (`autotune_hysteresis.py` + `tu_autotune_a730.py`) — убран лишний штраф на GMEM, добавлен 15% гистерезис и прорежены замеры до 1 из 8 кадров.
- **Быстрый KGSL и синхронизация** (`kgsl_a730_tuning.py` + `cs_and_sync_fastpath.py`) — lock-free кэш GPU-меток, zero-alloc `vkQueueSubmit`, высокий приоритет контекста KGSL и быстрый путь для семафоров.

### 3. Патчи и фиксы из открытых источников (и откуда они взяты)
- **Из [DD-Turnip (Droid-Deck/Drivers)](https://github.com/Droid-Deck/Drivers) и Leb-Sun:** `IMapper5` + `UBWC swapchain` + детектор `UBWC`, резерв 1/8 ОЗУ для системы (`PR #64`), `DEVICE_LOCAL-only` и сжатое хранение `retained NIR`.
- **Из ARMSX2 Turnip (Brian Degenhardt):** `Early-Z` без LRZ, кэш `/proc/meminfo` (100 мс), освобождение раздутых CS BO при сбросе, восстановление `draw state` после статических пайплайнов.
- **Из [faux123/turnip-faux123-driver](https://github.com/faux123/turnip-faux123-driver) (v1.3.1):** отключение uniform-преамбулы для вершинных шейдеров (`VS`).
- **Из открытых Merge Request'ов Mesa (Freedreno / Turnip / Qualcomm / Igalia):** `MR !45752` + `MR !46556`, `MR !47680`, `MR !47716`, `MR !37924` (`ir3_opt_absneg`), `MR !47185` + `MR !47665`, `MR !47740` + `MR !47572`, `MR !43714` + `MR !47371`, `MR !47732` + `MR !47479`.

---

## Установка (Peanuts Native)

1. Скачайте `Turnip-A730-v1.0.41.zip` из раздела [Releases](https://github.com/quickfid/Drivers/releases/latest) (распаковывать не нужно).
2. В Peanuts Native откройте **Settings › Graphics › GPU driver › From a file › Pick a zip file** (и проверьте, чтобы в индивидуальных настройках самой игры тоже был выбран `v1.0.41`).
3. Для *Zelda: BotW* при 30 FPS рекомендуется добавить в Extra environment переменную `DM_VK_CHUNK_PASS=200`.
4. Первый запуск пересоберёт кэш шейдеров; оценивайте плавность и энергопотребление со второго запуска.

---

## Благодарности

- **[Droid-Deck/Drivers (DD-Turnip)](https://github.com/Droid-Deck/Drivers)** — базовая инфраструктура сборки и патчи под Android/A730.
- **ARMSX2 Turnip (Brian Degenhardt)**, **Leb-Sun** и **faux123** — патчи Early-Z, памяти, IMapper5, UBWC и No-VS-Preamble.
- **Mesa / Freedreno / Turnip / Qualcomm / Igalia** — основной драйвер и открытые Merge Request'ы.
