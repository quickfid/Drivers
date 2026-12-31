# Turnip A730

👉 **[Download Latest Release — Turnip A730 v1.1.17](https://github.com/quickfid/Drivers/releases/latest)**

<details open>
<summary><b>🇷🇺 Русский</b></summary>

Vulkan-драйвер **Mesa Turnip** на базе **Mesa `main` (`37685b9c3e`)** для **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2, Android 15+).

### Главное

- **100% нативная графика (`FP32`):** без урезания точности, отключённых эффектов и спидхаков.
- **Рекордная скорость CPU/GPU драйвера (`v1.1.17`):** `4.35 Вт` в BotW, `4.92 мс` на Vulkan-вызовы `@ 2 ГГц` (`−8.9%` к `v1.1.16`), `r2g p90 = 27.01 мс` (`−1.02 мс`), `1% Low = 26.85 FPS` (`+1.21 FPS`).
- **Свежий 0-mismatch 3-игровой PGO:** *BotW* + *Super Mario Odyssey* + *Luigi's Mansion 3* (`24 711` активных счётчиков, `18.68 млрд` срабатываний, `0` устаревших функций).
- **Чистое питание KGSL (`TU_A730_PWR_CONSTRAINT=2`):** экономичный контекстный режим по умолчанию без конфликтов с `GPU clock floor`.

### Какой файл выбрать

| Файл | LTO | PGO | Назначение |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.1.17.zip`** | Да | Да | **Основной** для **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** *(3-игровой PGO, `0` stale)* |
| **`Turnip-A730-v1.1.17-noPGO.zip`** | Да | Нет | **Универсальный** для любых игр и **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.1.17-noLTO.zip`** | Нет | Да | Запасной с PGO (без Full LTO) |
| **`Turnip-A730-v1.1.17-noLTO-noPGO.zip`** | Нет | Нет | Базовый запасной вариант со всеми патчами |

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

### Что нового в `v1.1.17`

- **CPU-энкодер (`0070`–`0072`, Turnip A730):**
  - `tu_cs` (`0070`): кэш `cur_bo`/`cur_bo_map` в 1-й кэш-линии, POT-выравнивание без `UDIV` в `tu_cs_alloc`/`tu_cs_begin_sub_stream_aligned`, cold/noinline `tu_cs_reserve_space`.
  - `vk_dynamic_graphics_state_copy` (`0071`): регистровый `src->set`, ранний выход при пустой маске и 5 полусловных масок с `STATIC_ASSERT`.
  - Прямой `tu_CmdPushDescriptorSetKHR` (`0072`): обход `vk_common` → `CmdPushDescriptorSet2KHR` + вынос инвариантов и NEON `memset` в `tu_update_descriptor_sets`.
- **Фиксы стабильности и памяти (`0066`–`0069`):** `ir3/opt_jump` subgroup scan `(jp)` (**davdxpx**), null set layout в descriptor buffer (`102f3da1`, **Vamsi Chitta**), weak device pipeline cache (`!47886`, **Artem Peshkov / airidosas252**), защита IB1/IB2 от 4 ГБ rollover + фикс утечек sparse BO (`!47741`, **Danylo Piliaiev**).
- **База серии `v1.1` (`v1.1.2`–`v1.1.16`):** 1-из-64 backoff и 1-из-1024 zero-syscall автотюнер (`0065`), `kgsl_queue_submit` fast-path, depth-only strip varyings (`0063`), `TILE6_3` для mutable-текстур (`0064`), запечённый `tu_init_hw()` + `5.1 КБ` TLS-кэш тайлинга + 1 КБ LUT `VkFormat` (`0055`–`0062`), Shader Turbo Pack (`0051`–`0054`), `VK_EXT_external_memory_host`, 64К/1М GPU TLB, 4 патча LRZ и `60+` бэкпортов Mesa.

### Установка (Peanuts Native)

1. Скачайте `.zip` (не распаковывая) → **Settings → Graphics → GPU driver → From a file**.
2. В **Extra environment** ничего прописывать не нужно (`TU_A730_PWR_CONSTRAINT=2` активен по умолчанию; для *Pokémon S/V* опционально `TU_UBO_SUBVEC4_LDC=1`).
3. Оценивайте плавность и потребление со **2-го запуска** (после прогрева кэша пайплайнов).

</details>

<details>
<summary><b>🇬🇧 English</b></summary>

Custom **Mesa Turnip** Vulkan driver based on **Mesa `main` (`37685b9c3e`)** for **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2, Android 15+).

### Highlights

- **100% Native `FP32` Accuracy:** Zero precision downgrades, disabled effects, or visual hacks.
- **Record Driver CPU & Power (`v1.1.17`):** `4.35 W` in BotW, `4.92 ms` driver Vulkan CPU `@ 2 GHz` (`−8.9%` vs `v1.1.16`), `r2g p90 = 27.01 ms` (`−1.02 ms`), `1% Low = 26.85 FPS` (`+1.21 FPS`).
- **Fresh 0-Mismatch 3-Game PGO:** *BotW* + *Super Mario Odyssey* + *Luigi's Mansion 3* (`24,711` active counters, `18.68B` total counts, `0` stale functions).
- **Clean KGSL Power (`TU_A730_PWR_CONSTRAINT=2`):** Context-only power constraint enabled by default with zero conflict against emulator `GPU clock floor`.

### File Selection

| File | LTO | PGO | Best For |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.1.17.zip`** | Yes | Yes | **Primary** for **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** *(3-game PGO, `0` stale)* |
| **`Turnip-A730-v1.1.17-noPGO.zip`** | Yes | No | **Universal** for any game and **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.1.17-noLTO.zip`** | No | Yes | PGO fallback without Full LTO |
| **`Turnip-A730-v1.1.17-noLTO-noPGO.zip`** | No | No | Clean fallback build with all driver patches |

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

### What's New in `v1.1.17`

- **CPU Command Encoder (`0070`–`0072`, Turnip A730):**
  - `tu_cs` (`0070`): first-cache-line `cur_bo`/`cur_bo_map`, zero-`UDIV` power-of-two alignment in `tu_cs_alloc`/`tu_cs_begin_sub_stream_aligned`, cold/noinline `tu_cs_reserve_space`.
  - `vk_dynamic_graphics_state_copy` (`0071`): register-cached `src->set`, empty-mask early exit, and 5 half-word guards backed by `STATIC_ASSERT`s.
  - Direct `tu_CmdPushDescriptorSetKHR` (`0072`): bypasses `vk_common` → `CmdPushDescriptorSet2KHR` wrappers + hoisted invariants and NEON `memset` fast loops in `tu_update_descriptor_sets`.
- **Stability & Memory Fixes (`0066`–`0069`):** `ir3/opt_jump` subgroup scan `(jp)` (**davdxpx**), null set layout in descriptor buffer (`102f3da1`, **Vamsi Chitta**), weak device pipeline cache (`!47886`, **Artem Peshkov / airidosas252**), 4 GiB IB1/IB2 rollover guard + sparse BO leak fixes (`!47741`, **Danylo Piliaiev**).
- **`v1.1` Foundation (`v1.1.2`–`v1.1.16`):** 1-in-64 backoff & 1-in-1024 zero-syscall autotuner (`0065`), `kgsl_queue_submit` fast-path, depth-only varying strip (`0063`), `TILE6_3` for mutable images (`0064`), pre-baked `tu_init_hw()` + `5.1 KiB` TLS tiling cache + 1 KiB `VkFormat` LUT (`0055`–`0062`), Shader Turbo Pack (`0051`–`0054`), `VK_EXT_external_memory_host`, 64K/1M GPU TLB, 4 LRZ patches, and `60+` Mesa backports.

### Installation (Peanuts Native)

1. Download the `.zip` (do not extract) → **Settings → Graphics → GPU driver → From a file**.
2. No extra environment variables required (`TU_A730_PWR_CONSTRAINT=2` is active by default; optional `TU_UBO_SUBVEC4_LDC=1` for *Pokémon S/V*).
3. Judge smoothness and power draw from the **2nd launch onward** (after pipeline cache warmup).

</details>

---

**Credits:** [Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · airidosas252 · Vamsi Chitta · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
