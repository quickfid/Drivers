# Turnip A730

👉 **[Download Latest Release — Turnip A730 v1.1.18](https://github.com/quickfid/Drivers/releases/latest)**

<details open>
<summary><b>🇷🇺 Русский</b></summary>

Vulkan-драйвер **Mesa Turnip** на базе **Mesa `main` (`37685b9c3e`)** для **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2, Android 15+).

### Главное

- **100% нативная графика (`FP32`):** без урезания точности, отключённых эффектов и спидхаков.
- **Новое в `v1.1.18` (`0073`–`0076`):** `UBWC-until-foreign-view` на Adreno 730 (`ubwc_demotable`, интегрировано в быстрые циклы `0072`), empty-FS VPC strip (`0073`), `ir3` VS/CS register-pressure scheduler (`0074`), фикс `feedback_loop` на каждом проходе (`0075`).
- **Свежий 3-игровой PGO (`v1.1.18`):** *BotW* + *Super Mario Odyssey* + *Luigi's Mansion 3* (`0` устаревших горячих функций).
- **Чистое питание KGSL (`TU_A730_PWR_CONSTRAINT=2`):** экономичный контекстный режим по умолчанию без конфликтов с `GPU clock floor`.

### Какой файл выбрать

| Файл | LTO | PGO | Назначение |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.1.18.zip`** | Да | Да | **Основной** для **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** *(3-игровой PGO, `0` stale)* |
| **`Turnip-A730-v1.1.18-noPGO.zip`** | Да | Нет | **Универсальный** для любых игр и **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.1.18-noLTO.zip`** | Нет | Да | Запасной с PGO (без Full LTO) |
| **`Turnip-A730-v1.1.18-noLTO-noPGO.zip`** | Нет | Нет | Базовый запасной вариант со всеми патчами |

> Не поддерживаются: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(нет `ARMv8.5-A`)* и **SD 8 Elite** *(Adreno 830)*.

### Тесты (POCO F5 Pro — Peanuts Native, `NDSR=4` + SGSR1)

**The Legend of Zelda: Breath of the Wild** *(30 к/с, чистый геймплей)*

| Показатель | `Turnip P1-Fix` | `v1.0.72` | `v1.1.16` *(25.8м)* | **`v1.1.17` *(15.2м)*** |
| :--- | :---: | :---: | :---: | :---: |
| **Среднее потребление** | `4.73 Вт` | `4.37 Вт` | `4.43 Вт` | **`4.35 Вт` (рекорд)** |
| **FPS / `1% Low`** | `29.30` / — | `30.15` / — | `30.14` / `25.64` | **`30.78` / `26.85` (`+1.21`)** |
| **`r2g` (`p50 / p90`)** | — | — | `25.67 / 28.03 мс` | **`24.91 / 27.01 мс` (`−1.02 мс`)** |
| **GPU (`p50 / p90`)** | `23.60 мс` / — | `21.75 мс` / — | `21.76 / 23.26 мс` | **`21.37 / 22.77 мс`** |
| **Драйвер Turnip `vk` (`@ 2 ГГц`)** | — | `5.22 мс` | `5.40 мс` | **`4.92 мс` (`−8.9%`)** |
| **`vkCmdDraw*` / `part submits` / `push`** | — / `41.56` / — | — / `18.2` / — | `0.384` / `19.21` / `0.270 мкс` | **`0.352` / `17.48` / `0.255 мкс`** |
| **`vkQueueSubmit` (`@ 2 ГГц`)** | `37.70 мкс` | `24.40 мкс` | `23.49 мкс` | **`23.16 мкс` (`−39%` к P1-Fix)** |

**Другие игры (серия `v1.1`):**
- **Luigi's Mansion 3** *(11 мин vs `v1.0.72`)*: **`3.39 Вт / 70 °C`**, **−45% статтеров** (`11.9` vs `21.5/10м`), **`0` GPU-просадок ≥ 30 мс** (vs `19`), `0.0%` `floor100`, `r2g p90 = 24.00 мс`.
- **Super Mario Odyssey** *(60 к/с, 10 мин)*: **`60.22 FPS`**, `GPU p50/p90 = 7.80 / 9.50 мс`, **`3.28 Вт / 64 °C`** (`0%` троттлинга).

### Что нового в `v1.1.18`

- **UBWC-until-foreign-view на A730 (`0076`, адаптация `davdxpx / peanuts-turnip`):** включён `ubwc_demotable` для mutable-образов на `a7xx_gen1` + интеграция `tu_resolve_ubwc_iview` во все 3 fast-loop цикла `0072` в `tu_update_descriptor_sets`. В Peanuts Native опционально тестируется через `DM_VK_UBWC_RAWVIEW=0`; в Eden/Citron/Winlator активно из коробки.
- **Пайплайн и `ir3` (`0073`–`0075`, `davdxpx / peanuts-turnip`):** `0073` empty-FS VPC strip (`fs_never_runs`), `0074` `ir3` VS/CS register-pressure scheduler (`fewer_registers`), `0075` переприменение `feedback_loop` на каждом проходе (`dyn_dirty`).
- **Обновлённый 3-игровой PGO (`BotW + Mario Odyssey + Luigi's Mansion 3`):** пересобран на `v1.1.18-pgo-gen` с нулевым stale-конфликтом на горячих функциях.
- **База серии `v1.1` (`v1.1.2`–`v1.1.17`):** CPU-энкодер (`0070`–`0072`), фиксы `0066`–`0069` (`ir3` `is_scan_loop_exit`, descriptor buffer null guard, weak pipeline cache, 32-bit IB1/IB2 + sparse BO), 1-из-64 backoff и 1-из-1024 zero-syscall автотюнер (`0065`), `kgsl_queue_submit` fast-path, depth-only strip varyings (`0063`), `TILE6_3` для mutable-текстур (`0064`), запечённый `tu_init_hw()` + `5.1 КБ` TLS-кэш тайлинга + 1 КБ LUT `VkFormat` (`0055`–`0062`), Shader Turbo Pack (`0051`–`0054`), `VK_EXT_external_memory_host`, 64К/1М GPU TLB, 4 патча LRZ и `60+` бэкпортов Mesa.

### Установка (Peanuts Native)

1. Скачайте `.zip` (не распаковывая) → **Settings → Graphics → GPU driver → From a file**.
2. В **Extra environment** ничего обязательного прописывать не нужно (`TU_A730_PWR_CONSTRAINT=2` активен по умолчанию; опционально `DM_VK_UBWC_RAWVIEW=0` для активации `0076` в Peanuts Native, `TU_UBO_SUBVEC4_LDC=1` для *Pokémon S/V*).
3. Оценивайте плавность и потребление со **2-го запуска** (после прогрева кэша пайплайнов).

</details>

<details>
<summary><b>🇬🇧 English</b></summary>

Custom **Mesa Turnip** Vulkan driver based on **Mesa `main` (`37685b9c3e`)** for **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2, Android 15+).

### Highlights

- **100% Native `FP32` Accuracy:** Zero precision downgrades, disabled effects, or visual hacks.
- **New in `v1.1.18` (`0073`–`0076`):** `UBWC-until-foreign-view` on Adreno 730 (`ubwc_demotable`, wired into `0072` descriptor fast loops), empty-FS VPC strip (`0073`), `ir3` VS/CS register-pressure scheduler (`0074`), per-pass `feedback_loop` re-emit fix (`0075`).
- **Fresh 3-Game PGO (`v1.1.18`):** *BotW* + *Super Mario Odyssey* + *Luigi's Mansion 3* (`0` stale hot functions).
- **Clean KGSL Power (`TU_A730_PWR_CONSTRAINT=2`):** Context-only power constraint enabled by default with zero conflict against emulator `GPU clock floor`.

### File Selection

| File | LTO | PGO | Best For |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.1.18.zip`** | Yes | Yes | **Primary** for **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** *(3-game PGO, `0` stale)* |
| **`Turnip-A730-v1.1.18-noPGO.zip`** | Yes | No | **Universal** for any game and **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.1.18-noLTO.zip`** | No | Yes | PGO fallback without Full LTO |
| **`Turnip-A730-v1.1.18-noLTO-noPGO.zip`** | No | No | Clean fallback build with all driver patches |

> Not supported: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(no `ARMv8.5-A`)* and **SD 8 Elite** *(Adreno 830)*.

### Benchmarks (POCO F5 Pro — Peanuts Native, `NDSR=4` + SGSR1)

**The Legend of Zelda: Breath of the Wild** *(30 fps, steady gameplay)*

| Metric | `Turnip P1-Fix` | `v1.0.72` | `v1.1.16` *(25.8m)* | **`v1.1.17` *(15.2m)*** |
| :--- | :---: | :---: | :---: | :---: |
| **Average power draw** | `4.73 W` | `4.37 W` | `4.43 W` | **`4.35 W` (record)** |
| **FPS / `1% Low`** | `29.30` / — | `30.15` / — | `30.14` / `25.64` | **`30.78` / `26.85` (`+1.21`)** |
| **`r2g` (`p50 / p90`)** | — | — | `25.67 / 28.03 ms` | **`24.91 / 27.01 ms` (`−1.02 ms`)** |
| **GPU busy (`p50 / p90`)** | `23.60 ms` / — | `21.75 ms` / — | `21.76 / 23.26 ms` | **`21.37 / 22.77 ms`** |
| **Driver Vulkan CPU (`@ 2 GHz`)** | — | `5.22 ms` | `5.40 ms` | **`4.92 ms` (`−8.9%`)** |
| **`vkCmdDraw*` / `part submits` / `push`** | — / `41.56` / — | — / `18.2` / — | `0.384` / `19.21` / `0.270 us` | **`0.352` / `17.48` / `0.255 us`** |
| **`vkQueueSubmit` (`@ 2 GHz`)** | `37.70 us` | `24.40 us` | `23.49 us` | **`23.16 us` (`−39%` vs P1-Fix)** |

**Other Games (`v1.1` series):**
- **Luigi's Mansion 3** *(11m vs `v1.0.72`)*: **`3.39 W / 70 °C`**, **−45% stutters** (`11.9` vs `21.5/10m`), **`0` GPU dips ≥ 30 ms** (vs `19`), `0.0%` `floor100`, `r2g p90 = 24.00 ms`.
- **Super Mario Odyssey** *(60 fps, 10m)*: **`60.22 FPS`**, `GPU p50/p90 = 7.80 / 9.50 ms`, **`3.28 W / 64 °C`** (`0%` throttling).

### What's New in `v1.1.18`

- **UBWC-until-foreign-view on A730 (`0076`, adapted from `davdxpx / peanuts-turnip`):** enables `ubwc_demotable` on `a7xx_gen1` mutable images + wires `tu_resolve_ubwc_iview` across all 3 `0072` descriptor fast loops in `tu_update_descriptor_sets`. Active out-of-the-box in Eden/Citron/Winlator; opt-in via `DM_VK_UBWC_RAWVIEW=0` in Peanuts Native.
- **Pipeline & `ir3` (`0073`–`0075`, `davdxpx / peanuts-turnip`):** `0073` empty-FS VPC strip (`fs_never_runs`), `0074` `ir3` VS/CS register-pressure scheduler (`fewer_registers`), `0075` per-pass `feedback_loop` re-emit (`dyn_dirty`).
- **Fresh 3-Game PGO (`BotW + Super Mario Odyssey + Luigi's Mansion 3`):** re-collected on `v1.1.18-pgo-gen` with zero stale hot functions.
- **`v1.1` Foundation (`v1.1.2`–`v1.1.17`):** CPU command encoder (`0070`–`0072`), stability fixes (`0066`–`0069`: `ir3` `is_scan_loop_exit`, descriptor buffer null guard, weak pipeline cache, 32-bit IB1/IB2 + sparse BO), 1-in-64 backoff & 1-in-1024 zero-syscall autotuner (`0065`), `kgsl_queue_submit` fast-path, depth-only varying strip (`0063`), `TILE6_3` for mutable images (`0064`), pre-baked `tu_init_hw()` + `5.1 KiB` TLS tiling cache + 1 KiB `VkFormat` LUT (`0055`–`0062`), Shader Turbo Pack (`0051`–`0054`), `VK_EXT_external_memory_host`, 64K/1M GPU TLB, 4 LRZ patches, and `60+` Mesa backports.

### Installation (Peanuts Native)

1. Download the `.zip` (do not extract) → **Settings → Graphics → GPU driver → From a file**.
2. No mandatory extra environment variables (`TU_A730_PWR_CONSTRAINT=2` is active by default; optional `DM_VK_UBWC_RAWVIEW=0` to enable `0076` in Peanuts Native, `TU_UBO_SUBVEC4_LDC=1` for *Pokémon S/V*).
3. Judge smoothness and power draw from the **2nd launch onward** (after pipeline cache warmup).

</details>

---

**Credits:** [Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · airidosas252 · Vamsi Chitta · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
