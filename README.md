# Turnip A730

👉 **[Download Latest Release — Turnip A730 v1.0.46](https://github.com/quickfid/Drivers/releases/latest)**

<details open>
<summary><b>🇷🇺 Русский</b></summary>

Специализированный Vulkan-драйвер **Mesa Turnip** на базе **[DD-Turnip](https://github.com/Droid-Deck/Drivers)** и актуальной **Mesa `main` (`37685b9c3e`)** для видеочипов **Adreno 730 / 725** (Android 15+).

Цель сборки — стабильная частота кадров, снижение нагрева и расхода батареи при полном сохранении качества графики (**FP32**).

### Какой файл выбрать

| Файл | LTO | PGO | Рекомендация |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.0.46.zip`** | Да | Да | **Основной** для Snapdragon 8+ Gen 1, 8 Gen 1, 7+ Gen 2 — высокая производительность при сниженном нагреве |
| **`Turnip-A730-v1.0.46-noPGO.zip`** | Да | Нет | **Универсальный** для любых игр и совместимых Adreno 740 / 750 / 735 |
| **`Turnip-A730-v1.0.46-noLTO.zip`** | Нет | Да | Запасной вариант с PGO на случай редкой несовместимости с LTO |
| **`Turnip-A730-v1.0.46-noLTO-noPGO.zip`** | Нет | Нет | Базовый запасной вариант без LTO и PGO (со всеми патчами) |

### Совместимость по процессорам

- **Основные (`v1.0.46.zip`):** Snapdragon **8+ Gen 1** (Adreno 730), **8 Gen 1** (Adreno 730), **7+ Gen 2** (Adreno 725).
- **Совместимые (`-noPGO.zip`):** Snapdragon **8 Gen 2** (Adreno 740), **8 Gen 3** (Adreno 750), **8s Gen 3** (Adreno 735).
- **Не поддерживаются:** Snapdragon **888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(нет поддержки инструкций `ARMv8.5-A`)* и **8 Elite** *(Adreno 830)*.

### Результаты тестов

*POCO F5 Pro (Snapdragon 8+ Gen 1 / Adreno 730, Android 15), Zelda: Breath of the Wild 1.9.0 + DLC, 30 к/с, SGSR1, Peanuts Native (`DM_VK_CHUNK_PASS=200`):*

| Показатель | Начальные (`v1.0.6`–`v1.0.19`) | Промежуточная (`v1.0.35`) | Финальная (`v1.0.46`) |
| :--- | :--- | :--- | :--- |
| **Стабильность кадров** | Скачки и пропуски | **30.2 к/с** (`33.12 / 33.18 мс`) | **30.2 к/с** (`33.13 / 33.17 мс`), **99.90%** в такт экрану |
| **Нагрузка GPU (средние / тяжёлые сцены)** | `22.8–25.0` / `25.0–26.8 мс` | `21.4` / `22.8–24.2 мс` | **`20.9–21.8`** / **`22.1–22.4 мс`** |
| **Процессор (`draws` / `push descriptors`)** | `2.43–2.65` / `1.58–1.62 мс` | `2.15–2.25` / `1.22–1.44 мс` | **`1.80–1.91`** / **`1.00 мс`** |
| **Питание и нагрев** | `4.5–5.2 Вт` (пики `7 Вт`) | `~4.3 Вт`, без троттлинга | **`~4.0–4.2 Вт`**, АКБ **~39 °C** за 15 мин |
| **Загрузка кэша шейдеров (2-й запуск)** | `~4–5 с` | `4.2 с` | **`0.4 с`** *(0 ошибок)* |
| **Качество графики** | FP32 | FP32 | **Полная точность FP32** |

**Главные итоги:**
- Нагрузка GPU в тяжёлых сценах снижена на **2,5–4,4 мс/кадр** при **99.90%** попаданий в VSync.
- Ключевые вызовы драйвера на CPU ускорены на **28–37%**, ожидание драйвера игровым потоком — **`0.00 мс`**.
- Потребление снижено с `4.5–5.2 Вт` до **`~4.0–4.2 Вт`**, температура батареи — **~39 °C** за 15 минут без троттлинга.
- Повторный прогрев кэша ускорен с `~4–5 с` до **`0.4 с`** (0 ошибок компиляции и 0 разрывов звука).

### Ключевые улучшения

**Собственные доработки:**
- **Компиляция и профиль:** Full LTO + `ARMv8.5-A` / `Cortex-A710`, реальное профилирование на устройстве (**PGO**) и разделение частого/редкого кода (`Machine Function Splitting`).
- **Видеочип Adreno 730 (`ir3`):** адаптивный `Wave128` v2 с исправлением простоя малых compute-шейдеров (`≤ 64` потоков → `Wave64`), вынос общих вычислений в `Early-Preamble` и приоритет быстрой памяти констант для циклов.
- **CPU, GMEM и KGSL:** ускорение `Push Descriptors` и пропуск повторных `BindVertexBuffers2`, настройка 2 МБ GMEM (гистерезис 15%, прореживание 1/8), кэш меток и ускоренная отправка команд в KGSL.

**Патчи из открытых проектов:**
- **[DD-Turnip](https://github.com/Droid-Deck/Drivers) и Leb-Sun:** резерв 1/8 ОЗУ (`PR #64`), `IMapper5` + `UBWC swapchain` на Android 15, сжатый `retained NIR`.
- **ARMSX2 Turnip (Brian Degenhardt):** `Early-Z` без `LRZ`, кэш `/proc/meminfo`, очистка раздутых CS BO, фикс восстановления `draw state`.
- **[faux123](https://github.com/faux123/turnip-faux123-driver) (`v1.3.1`):** отключение преамбулы вершинных шейдеров (как в драйвере Qualcomm).
- **Mesa Merge Requests:** `MR !47708` (7 новых классов аппаратного сжатия UBWC), `!45752`, `!46556`, `!47680`, `!47716`, `!37924`, `!47185`, `!47665`, `!47740`, `!47572`, `!43714`, `!47371`, `!47732`, `!47479`.

### Установка (Peanuts Native)

1. Скачайте нужный `.zip` (распаковывать не нужно) и выберите его в **Settings → Graphics → GPU driver → From a file**.
2. Для *Zelda: BotW* (30 к/с) рекомендуется добавить в **Extra environment**: `DM_VK_CHUNK_PASS=200`.
3. Первый запуск пересоберёт кэш шейдеров — оценивайте плавность и нагрев со второго запуска.

</details>

<details>
<summary><b>🇬🇧 English</b></summary>

Custom **Mesa Turnip** Vulkan driver based on **[DD-Turnip](https://github.com/Droid-Deck/Drivers)** and latest **Mesa `main` (`37685b9c3e`)**, tailored for **Adreno 730 / 725** (Android 15+).

Goal: flat frametimes, lower heat and battery draw, with **100% full FP32 visual accuracy** and zero compromises.

### Which File to Download

| File | LTO | PGO | Best For |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.0.46.zip`** | Yes | Yes | **Primary build** for Snapdragon 8+ Gen 1, 8 Gen 1, 7+ Gen 2 — high performance with lower heat |
| **`Turnip-A730-v1.0.46-noPGO.zip`** | Yes | No | **Universal build** for any game/emulator and compatible Adreno 740 / 750 / 735 devices |
| **`Turnip-A730-v1.0.46-noLTO.zip`** | No | Yes | Fallback build with PGO if a specific game dislikes Full LTO |
| **`Turnip-A730-v1.0.46-noLTO-noPGO.zip`** | No | No | Clean fallback build without LTO or PGO (all driver patches included) |

### SoC Compatibility

- **Primary (`v1.0.46.zip`):** Snapdragon **8+ Gen 1** (Adreno 730), **8 Gen 1** (Adreno 730), **7+ Gen 2** (Adreno 725).
- **Compatible (`-noPGO.zip`):** Snapdragon **8 Gen 2** (Adreno 740), **8 Gen 3** (Adreno 750), **8s Gen 3** (Adreno 735).
- **Not supported:** Snapdragon **888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(lacks `ARMv8.5-A` ISA)* and **8 Elite** *(Adreno 830)*.

### Benchmark Results

*POCO F5 Pro (Snapdragon 8+ Gen 1 / Adreno 730, Android 15), Zelda: Breath of the Wild 1.9.0 + DLC, 30 fps cap, SGSR1, Peanuts Native (`DM_VK_CHUNK_PASS=200`):*

| Metric | Early Builds (`v1.0.6`–`v1.0.19`) | Intermediate (`v1.0.35`) | Final (`v1.0.46`) |
| :--- | :--- | :--- | :--- |
| **Frametime stability** | Spikes & frame drops | **30.2 fps** (`33.12 / 33.18 ms`) | **30.2 fps** (`33.13 / 33.17 ms`), **99.90%** on VSync grid |
| **GPU busy (medium / heavy scenes)** | `22.8–25.0` / `25.0–26.8 ms` | `21.4` / `22.8–24.2 ms` | **`20.9–21.8`** / **`22.1–22.4 ms`** |
| **CPU hot calls (`draws` / `push descriptors`)** | `2.43–2.65` / `1.58–1.62 ms` | `2.15–2.25` / `1.22–1.44 ms` | **`1.80–1.91`** / **`1.00 ms`** |
| **Power & thermals** | `4.5–5.2 W` (`7 W` peaks) | `~4.3 W`, no throttling | **`~4.0–4.2 W`**, battery **~39 °C** over 15 min |
| **Shader cache warm-up (2nd launch)** | `~4–5 s` | `4.2 s` | **`0.4 s`** *(0 failed pipelines)* |
| **Visual quality** | Full FP32 | Full FP32 | **100% Full FP32** |

**Key Highlights:**
- **2.5–4.4 ms lower GPU busy** in heavy scenes, with **99.90%** of frames landing on the VSync grid.
- **28–37% faster CPU driver hot calls**, with **`0.00 ms`** game wait on the replay worker.
- Power reduced from `4.5–5.2 W` to **`~4.0–4.2 W`**, battery stays around **~39 °C** over 15 min with zero throttling.
- Warm shader prewarm cut from `~4–5 s` to **`0.4 s`** (0 failed pipelines, 0 audio underruns).

### Key Improvements

**Original Work:**
- **Compiler & Layout:** Full LTO + `ARMv8.5-A` / `Cortex-A710` tuning, real on-device **LLVM IR PGO**, and `Machine Function Splitting`.
- **Adreno 730 GPU (`ir3`):** Adaptive `Wave128` v2 with small compute workgroup fix (`≤ 64` threads → `Wave64`), boosted `Early-Preamble`, and 4-tier loop-first `constfile` priority.
- **CPU, GMEM & KGSL:** Fast `Push Descriptors`, redundant `BindVertexBuffers2` skip, 2 MB GMEM autotune (15% hysteresis, 1/8 sampling), lock-free KGSL timestamp cache & zero-alloc submits.

**Upstream & Community Patches:**
- **[DD-Turnip](https://github.com/Droid-Deck/Drivers) & Leb-Sun:** 1/8 RAM system reserve (`PR #64`), `IMapper5` + Android 15 `UBWC swapchain`, compressed `retained NIR`.
- **ARMSX2 Turnip (Brian Degenhardt):** `Early-Z` without `LRZ`, `/proc/meminfo` cache, oversized CS BO cleanup, static pipeline `draw state` fix.
- **[faux123](https://github.com/faux123/turnip-faux123-driver) (`v1.3.1`):** Skip Vertex Shader preamble (matching Qualcomm's driver).
- **Mesa Merge Requests:** `MR !47708` (7 missing UBWC format classes), `!45752`, `!46556`, `!47680`, `!47716`, `!37924`, `!47185`, `!47665`, `!47740`, `!47572`, `!43714`, `!47371`, `!47732`, `!47479`.

### Installation (Peanuts Native)

1. Download the `.zip` (do not extract) and select it under **Settings → Graphics → GPU driver → From a file**.
2. For *Zelda: BotW* (30 fps), adding `DM_VK_CHUNK_PASS=200` to **Extra environment** is recommended.
3. The first launch rebuilds the shader cache — evaluate smoothness and thermals from the second launch onward.

</details>

---

**Credits:** [Droid-Deck/Drivers (DD-Turnip)](https://github.com/Droid-Deck/Drivers) · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Mesa / Freedreno / Turnip / Qualcomm / Igalia
