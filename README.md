# Turnip A730

👉 **[Download Latest Release — Turnip A730 v1.0.56](https://github.com/quickfid/Drivers/releases/latest)**

<details open>
<summary><b>🇷🇺 Русский</b></summary>

Vulkan-драйвер **Mesa Turnip** на базе **[DD-Turnip](https://github.com/Droid-Deck/Drivers)** и **Mesa `main` (`37685b9c3e`)** для **Adreno 730 / 725** (Android 15+). Полная точность графики (**FP32**), упор на стабильные кадры, низкий нагрев и экономию батареи.

### Выбор файла и совместимость

| Файл | LTO | PGO | Для каких устройств и задач |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.0.56.zip`** | Да | Да | **Основной** для **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** — лучший баланс скорости и нагрева *(PGO: BotW + Mario)* |
| **`Turnip-A730-v1.0.56-noPGO.zip`** | Да | Нет | **Универсальный** для любых игр и совместимых **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.0.56-noLTO.zip`** | Нет | Да | Запасной с PGO на случай редкой несовместимости с LTO |
| **`Turnip-A730-v1.0.56-noLTO-noPGO.zip`** | Нет | Нет | Базовый запасной вариант со всеми патчами |

> Не поддерживаются: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(нет `ARMv8.5-A`)* и **SD 8 Elite** *(Adreno 830)*.

### Результаты тестов

*POCO F5 Pro (SD 8+ Gen 1 / Adreno 730, Android 15), Peanuts Native, SGSR1, режим полёта, яркость 80%:*

| Игра и метрика | Ранние (`v1.0.6–19`) | Прошлая (`v1.0.45–46`) | **Новая (`v1.0.56`)** |
| :--- | :--- | :--- | :--- |
| **BotW (30 к/с, 17 мин):** FPS / 1% Low | Скачки и пропуски | `30.2` к/с | **`30.16` / `26.85`** *(6 пропусков за 17 мин)* |
| **BotW:** GPU / Big-ядра | `22.8–26.8 мс` | `22.1–23.6 мс` / `1996 МГц` | **`22.2–23.8 мс`** / **`1766 МГц (-230 МГц)`** |
| **BotW:** CPU (`draws` / `passes` / `barriers`) | `2.43–2.65 мс` | `876` / `5168` / `1011` т. | **`838 (-4%)`** / **`4499 (-13%)`** / **`406 (-60%)`** |
| **BotW:** Питание / пик SoC / текстуры | `4.5–5.2 Вт` | `~4.2 Вт` / `0.212 мс/шт` | **`4.26 Вт`**, **SoC `77 °C`** *(17 мин)*, **`0.202 мс/шт`** |
| **Mario Odyssey (60 к/с, 10 мин):** FPS / дропы | — | `60.2–60.3` / `28–48` дропов | **`60.22` (1% low `49.38`)** / **`19` дропов (-32…60%)** |
| **Mario Odyssey:** GPU `p50/p90` / `Rec→GPU p90` | — | `8.1–9.4 / 10.2–10.4` / `16.3–17.0 мс` | **`7.8 / 9.5 мс`** / **`15.8 мс (-0.5…1.15 мс)`** |
| **Mario Odyssey:** Барьеры / питание / пик SoC | — | `0.47–0.49 мкс` | **`0.33 мкс (-33%)`**, **`3.28 Вт`**, **SoC `64 °C`** |

### Что нового и ключевые улучшения

**Собственные доработки:**
- **CPU-энкодер v3 (`tu_cmd_buffer` / `tu_descriptor_set`):** точный dirty-фильтр `tu_emit_draw_state`, `dyn_dirty` fast-path, слияние `CP_SET_DRAW_STATE`, пропуск пустых `HS/DS/GS/fs_params` и неактивных стадий, ленивый FDM `patchpoints_ctx`, быстрый `Push Descriptors` и пропуск повторных `BindVertexBuffers2`.
- **Сборка и мульти-игровой PGO:** Full LTO (`ARMv8.5-A` / `Cortex-A710`) + чистый линейный профиль PGO (`BotW + Mario Odyssey`, баланс 45%/55%, `0` горячих mismatch) + `Machine Function Splitting`.
- **Adreno 730 (`ir3` / GMEM / KGSL):** адаптивный `Wave128` v2 (`≤64` compute → `Wave64`), `Early-Preamble`, 4-уровневый приоритет `constfile`, опциональный фикс `TU_UBO_SUBVEC4_LDC=1` *(для артефактов волос в Pokémon S/V, по умолчанию выкл)*, тюнинг 2 МБ GMEM и быстрый KGSL submit.

**Взятые патчи:**
- **Mesa MRs:** **`!47224`** (`umad16 / mad32.u16` — `-2.07%` инструкций и `-9.95%` спиллов), **`!47708`** (7 классов UBWC), `!45752`, `!46556`, `!47680`, `!47716`, `!37924`, `!47185`, `!47665`, `!47740`, `!47572`, `!43714`, `!47371`, `!47732`, `!47479`.
- **Сообщество:** [DD-Turnip](https://github.com/Droid-Deck/Drivers) & Leb-Sun (`PR #64`, `IMapper5` + `UBWC swapchain`, сжатый NIR), ARMSX2 Turnip (`Early-Z`, кэш `/proc/meminfo`, очистка CS BO), [faux123](https://github.com/faux123/turnip-faux123-driver) (пропуск VS-преамбулы).

### Установка (Peanuts Native)
1. Скачайте `.zip` (не распаковывая) → **Settings → Graphics → GPU driver → From a file**.
2. Для *BotW* (30 к/с) полезно добавить в **Extra environment**: `DM_VK_CHUNK_PASS=200`. Для *Pokémon S/V* (фикс лесенок): `TU_UBO_SUBVEC4_LDC=1`.
3. Оценивайте плавность со 2-го запуска (после пересборки кэша шейдеров).

</details>

<details>
<summary><b>🇬🇧 English</b></summary>

Custom **Mesa Turnip** Vulkan driver based on **[DD-Turnip](https://github.com/Droid-Deck/Drivers)** and **Mesa `main` (`37685b9c3e`)** for **Adreno 730 / 725** (Android 15+). Full **FP32** visual accuracy, tuned for flat frametimes, lower thermals, and battery efficiency.

### File Selection & Compatibility

| File | LTO | PGO | Best For |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.0.56.zip`** | Yes | Yes | **Primary** for **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** — best speed/thermal balance *(PGO: BotW + Mario)* |
| **`Turnip-A730-v1.0.56-noPGO.zip`** | Yes | No | **Universal** for any game and compatible **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.0.56-noLTO.zip`** | No | Yes | PGO fallback if a specific game dislikes Full LTO |
| **`Turnip-A730-v1.0.56-noLTO-noPGO.zip`** | No | No | Clean fallback build with all driver patches |

> Not supported: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(no `ARMv8.5-A`)* and **SD 8 Elite** *(Adreno 830)*.

### Benchmark Results

*POCO F5 Pro (SD 8+ Gen 1 / Adreno 730, Android 15), Peanuts Native, SGSR1, Airplane mode, 80% brightness:*

| Game & Metric | Early (`v1.0.6–19`) | Previous (`v1.0.45–46`) | **New (`v1.0.56`)** |
| :--- | :--- | :--- | :--- |
| **BotW (30 fps, 17m):** FPS / 1% Low | Spikes & drops | `30.2` fps | **`30.16` / `26.85`** *(6 drops in 17 min)* |
| **BotW:** GPU / Big-core clock | `22.8–26.8 ms` | `22.1–23.6 ms` / `1996 MHz` | **`22.2–23.8 ms`** / **`1766 MHz (-230 MHz)`** |
| **BotW:** CPU (`draws` / `passes` / `barriers`) | `2.43–2.65 ms` | `876` / `5168` / `1011` cyc | **`838 (-4%)`** / **`4499 (-13%)`** / **`406 (-60%)`** |
| **BotW:** Power / SoC peak / new images | `4.5–5.2 W` | `~4.2 W` / `0.212 ms/img` | **`4.26 W`**, **SoC `77 °C`** *(17 min)*, **`0.202 ms/img`** |
| **Mario Odyssey (60 fps, 10m):** FPS / drops | — | `60.2–60.3` / `28–48` drops | **`60.22` (1% low `49.38`)** / **`19` drops (-32–60%)** |
| **Mario Odyssey:** GPU `p50/p90` / `Rec→GPU p90` | — | `8.1–9.4 / 10.2–10.4` / `16.3–17.0 ms` | **`7.8 / 9.5 ms`** / **`15.8 ms (-0.5–1.15 ms)`** |
| **Mario Odyssey:** Barriers / power / SoC peak | — | `0.47–0.49 us` | **`0.33 us (-33%)`**, **`3.28 W`**, **SoC `64 °C`** |

### Key Improvements

**Original Work:**
- **CPU Encoder v3 (`tu_cmd_buffer` / `tu_descriptor_set`):** Exact `tu_emit_draw_state` dirty mask, `dyn_dirty` fast-path, merged `CP_SET_DRAW_STATE`, empty `HS/DS/GS/fs_params` & inactive stage skip, lazy FDM `patchpoints_ctx`, fast `Push Descriptors`, redundant `BindVertexBuffers2` elision.
- **Compiler & Multi-Game PGO:** Full LTO (`ARMv8.5-A` / `Cortex-A710`) + clean linear PGO (`BotW + Mario Odyssey`, 45%/55% balanced, `0` hot mismatches) + `Machine Function Splitting`.
- **Adreno 730 (`ir3` / GMEM / KGSL):** Adaptive `Wave128` v2 (`≤64` compute → `Wave64`), `Early-Preamble`, 4-tier loop-first `constfile`, opt-in `TU_UBO_SUBVEC4_LDC=1` *(Pokémon S/V hair staircase fix, default off)*, 2 MB GMEM autotune, fast KGSL submits.

**Upstream & Community Patches:**
- **Mesa MRs:** **`!47224`** (`umad16 / mad32.u16` — `-2.07%` instrs & `-9.95%` register spills), **`!47708`** (7 UBWC format classes), `!45752`, `!46556`, `!47680`, `!47716`, `!37924`, `!47185`, `!47665`, `!47740`, `!47572`, `!43714`, `!47371`, `!47732`, `!47479`.
- **Community:** [DD-Turnip](https://github.com/Droid-Deck/Drivers) & Leb-Sun (`PR #64`, `IMapper5` + `UBWC swapchain`, compressed NIR), ARMSX2 Turnip (`Early-Z`, `/proc/meminfo` cache, CS BO trim), [faux123](https://github.com/faux123/turnip-faux123-driver) (skip VS preamble).

### Installation (Peanuts Native)
1. Download the `.zip` (do not extract) → **Settings → Graphics → GPU driver → From a file**.
2. For *BotW* (30 fps), `DM_VK_CHUNK_PASS=200` in **Extra environment** is recommended. For *Pokémon S/V* staircase fix: `TU_UBO_SUBVEC4_LDC=1`.
3. Evaluate performance from the 2nd launch onward (after shader cache rebuild).

</details>

---

**Credits:** [Droid-Deck/Drivers (DD-Turnip)](https://github.com/Droid-Deck/Drivers) · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Mesa / Freedreno / Turnip / Qualcomm / Igalia
