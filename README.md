# Turnip A730

👉 **[Download Latest Release — Turnip A730 v1.1.14](https://github.com/quickfid/Drivers/releases/latest)**

<details open>
<summary><b>🇷🇺 Русский</b></summary>

Vulkan-драйвер **Mesa Turnip** на базе **Mesa `main` (`37685b9c3e`)** для **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2, Android 15+).

### Почему Turnip A730

- **100% честная графика (`FP32`):** никаких даунгрейдов точности, отключённых эффектов или спидхаков — нативная картинка во всей библиотеке Nintendo Switch, хоумбрю, DXVK и VKD3D.
- **Заметно быстрее стоковых и сторонних сборок Turnip:** в реальных замерах на POCO F5 Pro обходит `Turnip_A6xx_A7xx_P1-Fix` по барьерам CPU (**`-66%`**, `0.21 мкс`), `part submits` (**`-56%`**, `18.39 мкс`), рендер-пассам (**`-33%`**, `2.01 мкс`), `vkQueueSubmit` (**`-33%`**, `0.60 мс / 23.08 мкс`) и времени GPU/кадра (**`-1.5…-2.2 мс`**).
- **Свежайший 3-игровой PGO (`1.31 млрд` счётчиков, 100% совпадение всех горячих функций):** снят заново с нуля на *BotW* (30 FPS) + *Super Mario Odyssey* (60 FPS) + *Luigi's Mansion 3* поверх CPU/GPU патчей — включает горячий профиль и для рендера, и для компилятора шейдеров.
- **Чистое экономичное питание KGSL `TU_A730_PWR_CONSTRAINT=2` (база `v1.1.5`):** только контекстный `KGSL_CONTEXT_PWR_CONSTRAINT` без userspace-гувернёра и конфликтов со встроенным `GPU clock floor` эмулятора, ноль лишних ioctl; ручные режимы `=1` и `=0` сохранены.
- **Проверенная выносливость в долгих сессиях:** в 20-минутном стресс-тесте *BotW* (в чехле, с включённым Wi-Fi и сотовой сетью) драйвер показал **`4.27 Вт`**, пик SoC **`74 °C`**, стабильные **`30.21 FPS`** в нагруженных сценах и **0 утечек ОЗУ** (`1700 → 2250 MiB`).

### Выбор файла и совместимость

| Файл | LTO | PGO | Для каких устройств и задач |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.1.14.zip`** | Да | Да | **Основной** для **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** — максимум плавности и минимум нагрева *(свежий 3-игровой PGO: BotW + Mario + Luigi's Mansion 3, 1.31 млрд счётчиков)* |
| **`Turnip-A730-v1.1.14-noPGO.zip`** | Да | Нет | **Универсальный** для любых игр и совместимых **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.1.14-noLTO.zip`** | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| **`Turnip-A730-v1.1.14-noLTO-noPGO.zip`** | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

> Не поддерживаются: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(нет `ARMv8.5-A`)* и **SD 8 Elite** *(Adreno 830)*.

### Результаты тестов

*POCO F5 Pro (Snapdragon 8+ Gen 1 / Adreno 730, Android 15), Peanuts Native, 1.0x (`NDSR=4`) + SGSR1, стандартный `chunk=150/150`.*

**The Legend of Zelda: Breath of the Wild** *(30 к/с — сравнение в строго одинаковых тяжёлых сценах `≥ 3800 draws` без троттлинга + долгий прогон)*

| Показатель | `Turnip P1-Fix` | `v1.0.59` | **Серия `v1.1` / `v1.1.9+`** |
| :--- | :--- | :--- | :--- |
| **FPS в тяжёлых сценах (`≥ 3800 draws`)** | `29.30` к/с | `30.20` к/с | **`30.21` к/с** *(12 600 кадров подряд без дропов)* |
| **`vkQueueSubmit` (драйвер / 1 вызов)** | `0.89 мс` *(37.7 мкс)* | `0.68 мс` *(22.4 мкс)* | **`0.60 мс` *(23.08 мкс — новый рекорд!)*** |
| **Отправка чанков (`part submits`)** | `41.56 мкс` | `21.0 мкс` | **`18.39 мкс` (`-56%` к P1-Fix — рекорд!)** |
| **Рендер-пассы (`passes`)** | `3.00 мкс` | `2.37 мкс` | **`2.01 мкс` (`-33%` к P1-Fix — рекорд!)** |
| **Push-дескрипторы (`push descriptors`)** | `0.35 мкс` | `0.29 мкс` | **`0.29–0.31 мкс`** |
| **Барьеры драйвера (`barriers`)** | `0.61 мкс` | `0.23 мкс` | **`0.21 мкс` (`-66%` к P1-Fix — рекорд!)** |
| **Нагрузка GPU (`p50 / p90`)** | `23.60 / 25.69 мс` | `22.33 / 23.50 мс` | **`21.70–22.00 / 22.95–23.30 мс`** |
| **Полный цикл `rec → GPU p90`** | `35.00 мс` *(> 33.3!)* | `27.71 мс` | **`27.15–27.40 мс` (запас `6 мс`!)** |
| **Среднее потребление (долгий прогон)** | `4.73 Вт` *(6.7 мин)* | `4.48 Вт` *(10.7 мин)* | **`4.27 Вт`** *(20 мин в чехле + Wi-Fi/сеть, `1.38 Вт·ч`)* |
| **Пиковая температура SoC** | `76 °C` | `71 °C` | **`74 °C`** *(за 20 мин в чехле, `0` утечек ОЗУ)* |

**Super Mario Odyssey** *(60 к/с, 10 мин)*

| Показатель | `v1.0.45` | **`v1.0.59` / `v1.1.2+`** |
| :--- | :--- | :--- |
| **Средний FPS** | `60.2–60.3` к/с | **`60.22` к/с** *(1% Low `49.38`)* |
| **Пропуски кадров** | `28–48` | **`19` (-32…60%)** |
| **Нагрузка GPU (`p50 / p90`)** | `8.05–9.40 / 10.15–10.40 мс` | **`7.80 / 9.50 мс`** |
| **Полный цикл кадра (`p90`)** | `16.30–16.95 мс` | **`15.80 мс` (-0.50…1.15 мс)** |
| **Среднее потребление / пик SoC** | — | **`3.28 Вт` / `64 °C`** *(0% троттлинга)* |

### Что нового в `v1.1.14` («WFI-Accurate DCVS-Invariant GPU Autotuner & Regression Cleanup»)

- **Игровой DCVS-инвариантный автотюнер `GMEM/SYSMEM` по умолчанию (`0065`, `tu_autotune.h/cc` — Turnip A730):**
  - **Фикс бага Mesa `PROFILED` (`tu6_sysmem_render_end`):** раньше `SYSMEM` снимал `CP_ALWAYS_ON_COUNTER` без `WFI` (мерил очередь CP вместо реальной работы RB/SP) и перекашивал выбор в `SYSMEM`. Теперь `WFI` ставится вокруг замеров **только в коротком окне профилирования**, честно сравнивая `GMEM` и `SYSMEM` на кремнии Adreno 730.
  - **Иммунитет к KGSL DCVS:** строго парное чередование `GMEM → SYSMEM` на соседних кадрах + масштабно-инвариантный скор `((S - G) * 1000) / (S + G)` (частота GPU сокращается) + отсечка скачков частоты и preemption-спайков `> 50 мс`.
  - **Плавный staggered-прогрев (≤4 пасса за 16 мс) + быстрый лок:** гарантированный лок за 6–10 пар (~0.4–0.7 с на группу) с энергоэффективным tie-breaker в **GMEM** (2 МБ SRAM на кристалле вместо LPDDR5 при `≥ 8 draws`).
  - **Ноль оверхеда после прогрева (99.9% игры):** 0 `BO`, 0 `WFI`, 0 `CP_REG_TO_MEM`, **0 `ZPASS_DONE`-столлов в GPU**, 0 лишних `fence_cs` сабмитов + 16-слотовая inline-таблица и переиспользование `rp_entry_batch`. Потокобезопасный авто-unlock при смене сцены (`> 2× + 8 draws` на 4 кадра подряд).
  - **Ещё 4 фикса багов Mesa:** underflow `samples_end - samples_start` на A730 при прерывании между тайлами, деление на ноль в `adaptive_average::get()`, защита от `map == nullptr` и вытеснения горячих проходов в `reap_old_rp_histories()` (zero-syscall refresh `last_use_ts`). DXVK/vkd3d сохраняют свой `drirc prefer_sysmem`; ручной откат: `TU_AUTOTUNE_ALGO=bandwidth`.
- **Удалены доказанные регрессы `0060` и `0066`:**
  - Убран `0060` (`tu_update_descriptor_sets`) — ломал PGO CFG `v1.1.9` и замедлял `push descriptors` на `+12.7%` (100% PGO-матч возвращён).
  - Убран `0066` (dead FS MRT strip) — раздувал кэш пайплайнов на `+64 КБ` без выигрыша GPU.

### Что было добавлено в `v1.1.13` («Universal Tiling, Zero-Alloc Autotune & Dead FS Output Pack»)

- **Откат `ir3_sched` из `v1.1.12`:** на Adreno 730 перестановка инструкций ради регистров в VS/CS ухудшала скрытие задержек (`+0.15 мс` GPU p50, `+78 КБ` кэша) — удалён полностью, сохранён чистый GPU-кодген `v1.1.11` + `0063`.
- **Возврат аппаратного тайлинга `TILE6_3` для mutable-текстур (`0064`, `tu_image.cc` — Turnip A730):** исправлен `format_list_has_swaps()` на Adreno 730 — больше не сбрасывает в `TILE6_LINEAR` списки с одинаковым swap (`BGRA8`, `B10G10R10A2`) и одноплоскостные 8/64/128-бит mutable-текстуры без `fmt_list` (`R8`, `RGBA16F`, `RG32F`, `RGBA32F`, BC/ASTC) во всех играх и эмуляторах.

### Что было добавлено в `v1.1.12`

- **Вырезание мёртвых varying'ов на Depth-Only / теневых проходах (`0063`, `tu_shader.cc` — Turnip A730, по идее замеров `davdxpx`):** полные (не-library, не-XFB) пайплайны без Fragment Shader (`empty_fs`) линкуются с временным `noop_fs`, чтобы `nir_opt_varyings_bulk()` + `ir3_optimize_loop()` автоматически удаляли неиспользуемые выходы VS/TES/GS (нормали/UV/цвета) и питающие их расчёты/чтения вершин из LPDDR5 (0% риска по картинке и PGO-гейту).

### Что было добавлено в `v1.1.11` («Clean v1.1.5 KGSL Power + Profiler-Guided Hotpath Pack 0060–0062»)

- **Полный откат питания KGSL к чистой базе `v1.1.5` (`kgsl_a730_tuning.py` — Turnip A730):** удалён userspace-гувернёр `TU_A730_PWR_CONSTRAINT=auto` (конфликтовавший с `GPU clock floor` эмулятора), возвращён чистый `TU_A730_PWR_CONSTRAINT=2` без лишних ioctl и со 100% PGO-совпадением `kgsl_queue_submit`.
- **3 точечных CPU-ускорения по профилю `profraw` BotW + Mario Odyssey (`0060–0062` — Turnip A730, 100% PGO-gate safe):**
  - **`0060` (`tu_descriptor_set.cc`):** вынос `switch(descriptorType)` и инвариантов из внутреннего цикла `tu_update_descriptor_sets` / `tu_update_descriptor_set_with_template`, прямые быстрые циклы для UBO (`858M` вызовов в BotW) и динамических `COMBINED_IMAGE_SAMPLER` (`180M`) + векторный `memset`.
  - **`0061` (`tu_cmd_buffer.h/cc`):** пропуск аллокации `sub_cs` и `CP_SET_DRAW_STATE(VS_PARAMS)` в `tu6_emit_vs_params()` (`85M` вызовов) при смене пайплайна, если оба VS с `offset == 0` и `vertex_offset`/`first_instance` не менялись.
  - **`0062` (`tu_pipeline.cc`):** lock-free 1 КБ LUT для стандартных `VkFormat (< 256)` в `tu6_emit_vertex_input()` (`23.1M` вызовов), убирающий десятки миллионов обращений к `vk_format_to_pipe_format` / `util_format_description`.
- **Сохранены все CPU/GPU победы `0055–0059` и свежий 3-игровой PGO (`1.31 млрд` счётчиков).**

### Что было добавлено в `v1.1.10` («Zero-False-Boost Adaptive Governor v2.1 + All-Time Record 3-Game PGO»)

- **Фикс ложного буста и 9-секундных скачков в `Adaptive KGSL Governor v2.1` (`tu_knl_kgsl.cc` — Turnip A730):** `prev_unretired` теперь закрыт фильтром реального опоздания кадра `frame_late` (+ учёт позапрошлого кадра `prev2_frame_end_ts`), чтобы обычный 1 кадр в конвейере двойной буферизации при ровных `30.20 / 60.20 FPS` никогда не включал буст; ступени `L3_PWR_MAX` и `CMDBATCH` разделены (без наложения); 60+ FPS guard и двухскоростной спуск (`500 мс / 2.0 с`) полностью изолированы от фоновых ожиданий `placed memory`.
- **Рекорды CPU драйвера (подтверждено в замере `v1.1.9`):** `passes` **`2.01 мкс`**, `part submits` **`18.39 мкс`**, `vkQueueSubmit` **`0.60 мс (23.08 мкс)`**, `barriers` **`0.21 мкс`**, `pipelines` **`0.79 мкс`** на свежем 3-игровом PGO (`1.31 млрд` счётчиков).

### Что было добавлено в `v1.1.9` («Adaptive Governor v2, Anti-Microstutter Autotune & Fresh 0-Mismatch PGO»)

- **Adaptive KGSL Governor v2 (`tu_knl_kgsl.cc` — Turnip A730):** реальные `ns`-таймеры (`4.0 с` старт/загрузка, `450 мс` спуск, `3.0 с → 5.0 с` анти-троттлинг backoff), фильтр `wait_pct` по реальному опозданию кадра (`dt > 1.125×budget`), привязка/заморозка `budget_ns` (`30/40/60/90/120 FPS`), чистый сброс `prev_ctx`, 4-ступенчатая лестница (**мягкий Эшелон 1 `L3_PWR_MAX`** на `150 мс` до `CMDBATCH` + автопроб `DCVS_PROFILE` и `PWR_PERC`) и **60+ FPS VSync-headroom L3 guard** (спит в 30/40 FPS).
- **Анти-дёрганье `tu_autotune` + Zero-Syscall Fast-Path (`0058`, `tu_autotune.cc` — Turnip A730):** 2-кадровое подтверждение смены `GMEM ↔ SYSMEM` без лишних записей в атомики + чтение решения под одним `shared_lock` без `refcount` и без `clock_gettime()` на **87.5%** пассов.
- **Ускорение `tu_render_pass_gmem_config()` вдвое (`0059`, `tu_pass.cc` — Turnip A730):** вынос layout-независимой раскладки GMEM из цикла по `TU_GMEM_LAYOUT_COUNT` + $O(1)$-путь для односабпассных Dynamic Rendering проходов.
- **Свежий 3-игровой перезахват PGO с нуля (`BotW 30 FPS + Super Mario Odyssey 60 FPS + Luigi's Mansion 3`):** 0 устаревших PGO-функций по всему драйверу и компилятору шейдеров.

### Что было добавлено в `v1.1.8` («Zero-Spike Thermal-Aware KGSL Governor & Hot L1I Tiling Cache» — 100% PGO)

- **Адаптивный гувернёр `TU_A730_PWR_CONSTRAINT=auto` без скачков до 7 Вт (`tu_knl_kgsl.cc` — Turnip A730):** убраны CPU-зависимые триггеры, добавлено **90-кадровое окно тишины** при старте/после загрузок, буст включается только при **≥3 кадрах подряд** чистой GPU-перегрузки (`prev_unretired` или `WAITTIMESTAMP ≥ 30%`), добавлен **анти-троттлинг backoff** (не борется впустую с термальным потолком SoC), полностью убран оверхед из `kgsl_queue_submit` и `clock_gettime` из `vkGetFenceStatus` (`timeout == 0`).
- **Фикс `-fsplit-machine-functions` в `5.1 КБ` кэше тайлинга (`tu_util.cc` — Turnip A730):** убран инвертированный `unlikely()` на горячем пути `tu_framebuffer_get_tiling_config()`, а холодный промах/FDM вынесен в `__attribute__((cold, noinline))` — 296-байтовый хит остаётся целиком в `.text.hot` и L1 I-кэше.

### Что было добавлено в `v1.1.7` («L1D Cache Polish» — 100% PGO)

- **Ленивый 1-layout тайлинг + 5.1 КБ L1D-кэш (`tu_util.cc` / `tu_device.cc` — Turnip A730):** `tu_setup_dynamic_framebuffer()` больше не считает неиспользуемый второй `gmem_layout`, кэш уменьшен в **7.4×** (`39 КБ → 5.1 КБ`, 8×2-way, 32-байтовый ключ без `memcmp`), копирование сжато в **4×** (`1184 Б → 296 Б`, без `fdm_offset_vsc`), а PGO-профиль `tu_framebuffer_init_tiling_config` (`121.8M` счётчиков) полностью сохранён.
- **Hot/Cold I-cache split для `tu_init_hw()` (`tu_cmd_buffer.cc` — Turnip A730):** холодный путь первичной записи вынесен в `cold/noinline`, горячий `memcpy` помещается в одну линию L1 I-кэша.
- **Физически точный проектор времени GPU в `TU_A730_PWR_CONSTRAINT=auto` (`tu_knl_kgsl.cc` — Turnip A730):** `est_gpu_ns = rec_span_ns * submits / done` (нормировано к бюджету 20/30/40/60/90/120 FPS) — исключает ложные бусты на быстрых CPU (SD 8 Gen 2 / 8 Gen 3 / 8 Elite) при сохранении мгновенной реакции на пики и рекордных `0.60 мс` в `vkQueueSubmit`.

### Что было добавлено в `v1.1.6` («Command Stream & Adaptive KGSL Pack» — 4 оптимизации, 100% PGO)

- **Thread-Local 2-way кэш Tiling Config (`tu_util.cc` / `tu_device.cc` — Turnip A730):** 32-слотовый кэш (~19 КБ в L1/L2, без мьютексов, точный 48-байтовый `memcmp` с уникальным `dev_gen_id`) убирает **~256 аппаратных делений `UDIV` на каждый `vkCmdBeginRendering()`** (~1200–1800 раз/сек в BotW, ~99.5% попаданий).
- **Pre-Baked `tu_init_hw()` (`tu_cmd_buffer.cc` / `tu_device.h` — Turnip A730):** ленивое запекание константного блока инициализации GPU (~100–130 PM4 dword'ов) и воспроизведение одним `memcpy` на каждом из ~30 чанк-CB/кадр (~900 раз/сек). Побитово идентичный поток команд.
- **Умный пропуск лишних CCU flush в `tu_EndCommandBuffer()` (`tu_cmd_buffer.cc` / `tu_cmd_buffer.h` — Turnip A730):** 1-битный `ccu_sysmem_dirty` + проверка `TU_CMD_CCU_GMEM` убирает холостые `CCU_CLEAN_COLOR | DEPTH` после GMEM и чистых compute/transfer primary CB (PGO-чистый `noinline`-помощник, полная защита sysmem / blit / secondary / `suspend_resume`).
- **Универсальный адаптивный гувернёр `TU_A730_PWR_CONSTRAINT=auto` (`tu_knl_kgsl.cc` — Turnip A730):** авто-детект бюджета кадра (20/30/40/60/90/120 FPS), оценка загрузки по `pending_pct` + GPU wait-stall + отставанию кадра, анти-«пильный» базовый контекст `KGSL_CONTEXT_PWR_CONSTRAINT`, авто-проб `KGSL_CONSTRAINT_PWR_PERC` для новых ядер (плавные ступени `NONE / 55% / 72% / 88%`) и точечный `CMDBATCH` буст на пиках для SM8475 / SD 8+ Gen 1 / 7+ Gen 2 / 8 Gen 2. Zero-CFG-change в `kgsl_queue_submit`; ручные режимы `2 | 1 | 0` сохранены.

### Что было добавлено в `v1.1.5` («Shader Turbo Pack» — 4 патча, 100% PGO)

- **Zero-Deserialize быстрый путь кэша GPL+LTO (`tu_pipeline.cc` / `tu_shader.cc` — Turnip A730):** прямое хэширование готовых байт сериализованного NIR без распаковки/переупаковки на cache hit (100% совместимость со старым кэшем, **5–20×** быстрее) + сериализация на месте без `nir_shader_clone()`.
- **Точный отказ от лишней двойной компиляции `safe_const_variant` (`tu_pipeline.cc` / `tu_shader.cc` — Turnip A730):** проверка `ir3_trim_constlen()` (включая `empty_fs` на depth-only/теневых проходах) по всем стадиям полных/LTO пайплайнов — тяжёлые FS/GS (`constlen > 128`) больше не компилируются дважды, кэш компактнее и `shader->variant` не получает паразитное раздувание `pvtmem`.
- **Структурный Fast-Skip в `ir3_optimize_loop()` (`ir3_nir.c` — Turnip A730):** пропуск холостых deref/var/loop/if/phi проходов (и `loop_analysis` / `dominance`) с мгновенной перепроверкой после `nir_lower_vars_to_ssa`/`nir_opt_dce`/`nir_opt_peephole_select`/`nir_opt_dead_cf` → **−15…25%** времени NIR-компиляции при **100% бит-в-бит идентичном коде**.
- **Ускорение `ir3_liveness` (`ir3_liveness.c` / `ir3_ra.h`):** **Mesa MR `!47854`** (**Artem Peshkov**, единый смежный чередующийся `calloc`-буфер для `live_in`/`live_out`) + пропуск ~90–95% вызовов `qsort()` в `ir3_liveness_index_uses()` (**Turnip A730**).

### Что было добавлено в `v1.1.4` (26 патчей — 100% PGO)

- **Память KGSL и GPU TLB:** починен `VK_EXT_external_memory_host` (`priv_len = size`, `IOCOHERENT | WRITEBACK`, SVM `USE_CPU_MAP`, `never_unmap`, кэшированные типы и учёт бюджета — **davdxpx / peanuts-turnip**, идея SVM — **Evenwake**), добавлены **64 КБ окна SMMU PTE** (`Mesa #16460` — **Artem Peshkov**) и **большие страницы GPU TLB (`64 КБ` / `1 МБ`)** (**chendo24 / Turnip Duo**).
- **GPU LRZ / Early-Z, Compute и барьеры:** 4 патча сохранения LRZ/Early-Z (`vkCmdClearAttachments` до draw — **davdxpx**, stencil без depth write — **chendo24 / davdxpx**, branchless `VK_COMPARE_OP_EQUAL` со 100% PGO — **davdxpx**, FS side-effects без depth write — **davdxpx**), `SP_PS_INSTR_SIZE` context-roll только при росте compute-шейдера (**Boboetto / TLOU2-ARM-Launcher**), UBWC-тайлы для 2D dispatch (**davdxpx**) и пропуск лишнего сброса кэша на барьерах без `sparseResidencyAliased` (**chendo24 / Turnip Duo**).
- **Компилятор и размер `.so`:** пропуск лишнего `safe_const_variant` для VS (**chendo24**), ускорение `opt_jump` (**Mesa MR `!47855`** — **Artem Peshkov**, до −37% времени компиляции больших шейдеров) и общие таблицы NIR (**Mesa MR `!46065`** — **Aras Pranckevicius**, `−0.7 МБ`).
- **Корректность и стабильность:** удалены битые float→int классы UBWC из `!47708` (**rusmitkov**, фикс на A740 — **davdxpx**), добавлен `ubwc_coherency_quirk` для A735 (**Sangeetha Pokala / Qualcomm**, `!47689`), защита `early_preamble` (`!47042` — **Ali Milhim**; `noinline` `!42153` — **Connor Abbott**), полные helper-лейны для `SHFL`/`MOVS` и защита при `DEVICE_LOST` (**chendo24**), а также бэкпорты Mesa: `504d7481` / `a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532` / `!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).

### Что было добавлено в `v1.1.3` (**davdxpx / peanuts-turnip**)

- **Zero-submit present (`tu_knl_kgsl.cc`):** `vk_device::copy_sync_payloads` убирает пустой `QueueSubmit2` на каждом `vkQueuePresentKHR` (в паре с 0/1-wait fast-path в `kgsl_syncobj_merge`).
- **`VK_EXT_external_memory_host` (`tu_knl_kgsl.cc` / `tu_device.cc`):** KGSL userptr import (`meta.json: "supportsHostPtrImport": true`, отключается через `TU_HOST_PTR_IMPORT=0`).
- **Батчинг `TU_OQ_WFI=2` и быстрый 32-битный OQ copy (`tu_query_pool.cc` / `tu_cmd_buffer.cc`):** отложенный WFI occlusion queries до конца рендер-пасса (`meta.json: "supportsQueryWaitSkip": true` для Peanuts Native / `core-v2`) + копирование 32-битных OQ одним резервом CS.
- **Дедупликация compute-состояния (`tu_cmd_buffer.cc`):** пропуск повторной отправки одинакового compute state IB через PGO-безопасный `noinline`-помощник (`100%` совпадение всех горячих функций).
- **A7xx BR-only защита RB-регистров (`tu_cmd_buffer.cc`):** `RB_CCU_CNTL` и `0x8e00..0x8eff` выполняются только в потоке BR — убирает AHB bus error на A7xx (включая Adreno 740 в `-noPGO`).

### Что было исправлено в `v1.1.2` (полный аудит + точечный CS 64 КБ)

- **Точечный размер командных буферов (`tu_cmd_buffer.cc`):** `cmd->cs` (IB1) и `draw_cs` получают стартовые `64 КБ` (`16384` dwords) напрямую через `initial_size` (при `32 КБ` для `sub_cs` и без раздувания мелких потоков `tile_store_cs`/`autotune` и конфликта с `tu/0003`) — возвращает `part submits` к ~`19–20 мкс` и убирает лишние доаллокации BO и вытеснения энкодера на старте.
- **Компилятор `ir3_opt_absneg` (MR `!37924`):** закрыт баг проталкивания `-x`/`|x|` через `SAT` (`clamp(0,1)`) и инверсии знака на `-|op(a,b)|` (строгий порядок `FABS → FNEG`, проверка `ir3_valid_flags()` и `uses == 1`).
- **Синхронизация KGSL (`tu_knl_kgsl.cc`):** убрана небезопасная неатомарная запись `s->state = SIGNALED` в `kgsl_syncobj_wait()`; userspace-кэш завершённых GPU timestamps переведён на единый 64-битный `std::atomic<uint64_t>[32]` с CAS-инвалидацией при создании/закрытии контекста и атомарным `g_kgsl_pwr_batch_flag`.
- **Dynamic Rendering Local Read (`tu_cmd_buffer.cc`):** `vkCmdSetRenderingInputAttachmentIndicesKHR` сразу переизлучает input-аттачменты и сбрасывает `input_attachments_pending` (корректная работа с secondary command buffers).
- **Кэш шейдеров, Wave128 и сборка:** `TU_UBO_SUBVEC4_LDC=1` добавлен в ключ кэша `tu_device_get_cache_uuid()` (атомарное чтение env); `ir3_wave128_preamble` синхронизирован с условиями `Wave64`; убран нестандартный флаг `-fmerge-all-constants`.

### Что было добавлено в `v1.1` (после `v1.0.59`)

- **KGSL `TU_A730_PWR_CONSTRAINT=2` по умолчанию:** оставляет контекстный `KGSL_CONTEXT_PWR_CONSTRAINT` (плавный выход GPU без лишних задержек) и убирает избыточный per-batch `KGSL_CMDBATCH_PWR_CONSTRAINT` на каждом сабмите; branchless-реализация сохраняет 100% PGO *(при желании можно вручную задать `=1` или `=0`)*.
- **Чистый пересбор PGO (`1.12 млрд` счётчиков):** исправлен `noinline`-хук [tu_pgo_flush.py](patches/scripts/tu_pgo_flush.py) (больше не меняет CFG-хэш `kgsl_queue_submit`), добавлен строгий CI-гейт свежести PGO по всем горячим функциям и записаны свежие профили *BotW* + *Super Mario Odyssey*.
- **Защита от утечек и редких сбоев в долгих сессиях:**
  - Полный сброс TLS-слота `kgsl_submit_reset()` в `vkQueueSubmit`.
  - Потолок `64 КБ` на переиспользование `push_set.mapped_ptr` при сбросе командного буфера.
  - **Mesa `6bdce2d3`** — резервирование бюджета кучи Vulkan до аллокации BO (защита от превышения ОЗУ и вылетов LMKD).
  - **Mesa MR `!47634`** — корректная обработка частично перекрывающихся `src/dst` при спиллинге в регистровом аллокаторе `ir3`.
  - **Mesa MR `!46706`** — отказ от некорректного слияния связанных `dst/src` с разными смещениями в `ir3_merge_regs` (атомарные операции SSBO/image).

### Основные доработки драйвера

- **CPU-энкодер, рендер-пассы и сброс команд (`tu_cmd_buffer` / `tu_descriptor_set`):**
  - Ленивые input-аттачменты dynamic rendering (убирает ~774 лишние сборки таблиц и ~200 КБ патчинга/кадр в *BotW*), zero-realloc переиспользование `push_set.mapped_ptr` (потолок 64 КБ) и условный захват мьютекса `vis_stream_suballocator_mtx`.
  - CPU-энкодер v3: точный dirty-фильтр `tu_emit_draw_state` (минус ~3000 холостых вызовов/кадр), `dyn_dirty` fast-path, слияние двойного `CP_SET_DRAW_STATE`, пропуск пустых `HS/DS/GS/fs_params` и неактивных стадий констант, ленивый FDM `patchpoints_ctx`, ускоренный `Push Descriptors`, пропуск повторных `BindVertexBuffers2`.
- **Компилятор `ir3` и GPU Adreno 730:**
  - Адаптивный `Wave128` v2 (`≤64` compute → `Wave64` + скоринг по `SHPS`-преамбуле, дивергенции, `EFU` и `OPC_KILL`, 100% FP32).
  - Полное 2.0x масштабирование `Wave128` для `Early-Preamble` (`SHPS`) с синхронизацией `Wave64` + 4-уровневый приоритет `constfile` (*вложенные циклы → циклы → безусловный код → ветки*).
  - Опциональный фикс `TU_UBO_SUBVEC4_LDC=1` *(по умолчанию выкл; с собственным ключом кэша шейдеров; исправляет артефакты «8-рядной лесенки» в Pokémon S/V без нагрузки на остальные игры)*.
- **KGSL и 2 МБ GMEM:**
  - Lock-free 64-битный userspace-кэш завершённых GPU timestamps, zero-alloc TLS `vkQueueSubmit` с `kgsl_submit_reset()`, 0/1-wait fast-path в `kgsl_syncobj_merge`, приоритет KGSL 5 + контекстный `PWR_CONSTRAINT=2`, стартовые 64 КБ для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`).
  - WFI-точный DCVS-инвариантный автотюнер `PROFILED` (`0065`) для 2 МБ GMEM Adreno 730: честный парный замер `GMEM` vs `SYSMEM` с плавным прогревом и 0% оверхеда (`0 ZPASS_DONE`, `0 WFI`, `0 BO`) после лока (ручной откат: `TU_AUTOTUNE_ALGO=bandwidth`).
- **Сборка и профилирование:**
  - Full LTO (`ARMv8.5-A` / `Cortex-A710`) + `Machine Function Splitting` + свежий линейный мульти-игровой PGO (`100%` совпадение всех горячих функций).

### Взятые патчи (Mesa MRs и сообщество)

- **Mesa MRs и апстрим-коммиты:**
  - **`6bdce2d3`**, **`!47634`**, **`!46706`** — резерв бюджета кучи до аллокации BO, фикс частичного перекрытия при спиллинге, фикс `ir3_merge_regs` для связанных `dst/src` в атомиках.
  - **`!47224`** — упаковка `umad16 / mad32.u16` (`-2.07%` инструкций и `-9.95%` спиллов регистров на 9.42% шейдеров).
  - **`!47708`** — расширение аппаратного сжатия UBWC без потерь (на A730/`a7xx_gen1` активно для `B8G8R8A8_INT`; классы `R16`/`A2B10G10R10`/`FLOAT` активны на `a7xx_gen2+` / A740–A750).
  - **`!45752`** и **`!46556`** — фиксы A7xx gen1 и защита аппаратного `early_preamble` + `scalar_predicates` от скрытого сброса в `late preamble`.
  - **`!37924`** *(Igalia, с доработками `SAT`/`FABS→FNEG`/`ir3_valid_flags`)* — проход `ir3_opt_absneg` (вклейка `-x` / `|x|` в модификаторы ALU).
  - **`!47680`**, **`!47716`**, **`!47185`**, **`!47665`** — планировщик `ir3` без ложных зависимостей, чтение SSBO через `ldib` (UCHE), бинарный поиск `ir3_def_live_after`, компактный спиллер.
  - **`!47740`**, **`!47572`**, **`!43714`**, **`!47371`**, **`!47732`** *(Qualcomm)*, **`!47479`** — общее состояние констант (размер `tu_graphics_pipeline` снижен в 4.2x), пул субаллокаторов пайплайнов с обрезкой, пропуск лишнего sysmem flush, LRZ на sparse MRT, порядок типов кэшированной памяти, `sparseResidencyImage2D`.
- **Android / NDK & сообщество (Droid-Deck, Leb-Sun, Brian Degenhardt / ARMSX2, faux123):**
  - База Android NDK-сборки, резерв 1/8 ОЗУ для системы (защита от LMKD), `IMapper5` + `UBWC swapchain`, сериализованный retained NIR, `DEVICE_LOCAL-only`, `FD_DEV_FEATURES` в ключе кэша, `Early-Z` без LRZ, кэш `/proc/meminfo` (100 мс), освобождение раздутых CS BO, пропуск uniform-преамбулы VS на Adreno 7xx.

### Установка (Peanuts Native)
1. Скачайте `.zip` (не распаковывая) → **Settings → Graphics → GPU driver → From a file**.
2. В **Extra environment** ничего дополнительно прописывать не нужно — чистый экономичный режим (`TU_A730_PWR_CONSTRAINT=2`) уже включён по умолчанию (ручные режимы `=1` и `=0` сохранены). Для *Pokémon S/V* (фикс лесенок): добавьте `TU_UBO_SUBVEC4_LDC=1`.
3. Оценивайте плавность со 2-го запуска (после пересборки кэша шейдеров).

</details>

<details>
<summary><b>🇬🇧 English</b></summary>

Custom **Mesa Turnip** Vulkan driver based on **Mesa `main` (`37685b9c3e`)** for **Adreno 730 / 725** (Snapdragon 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2, Android 15+).

### Why Turnip A730

- **100% Native `FP32` Accuracy:** Zero precision downgrades, disabled effects, or visual hacks — full compatibility across the Nintendo Switch library, homebrew, DXVK, and VKD3D.
- **Significantly faster than stock & third-party Turnip builds:** On POCO F5 Pro, beats `Turnip_A6xx_A7xx_P1-Fix` in CPU barriers (**`-66%`**, `0.21 us`), `part submits` (**`-56%`**, `18.39 us`), render passes (**`-33%`**, `2.01 us`), `vkQueueSubmit` (**`-33%`**, `0.60 ms / 23.08 us`), and GPU frame time (**`-1.5…-2.2 ms`**).
- **Fresh 3-Game PGO (`1.31B` counts, 100% hot-function match):** Re-captured from scratch on *BotW* (30 fps) + *Super Mario Odyssey* (60 fps) + *Luigi's Mansion 3* — covering both rendering hot paths and the shader compiler.
- **Clean `v1.1.5` KGSL Power (`TU_A730_PWR_CONSTRAINT=2`):** Context-only `KGSL_CONTEXT_PWR_CONSTRAINT` with zero userspace governor overhead and zero conflict with emulator `GPU clock floor`, zero extra ioctls; manual `=1` and `=0` overrides supported.
- **Proven long-session endurance:** In a 20-minute *BotW* torture test (in a phone case, Wi-Fi & cellular ON), averaged **`4.27 W`**, **`74 °C`** peak SoC, locked **`30.21 FPS`** in heavy scenes, and **0 RAM leaks** (`1700 → 2250 MiB`).

### File Selection & Compatibility

| File | LTO | PGO | Best For |
| :--- | :---: | :---: | :--- |
| **`Turnip-A730-v1.1.14.zip`** | Yes | Yes | **Primary** for **SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2** — best smoothness & efficiency *(fresh 3-game PGO: BotW + Mario + Luigi's Mansion 3, 1.31B counts)* |
| **`Turnip-A730-v1.1.14-noPGO.zip`** | Yes | No | **Universal** for any game and compatible **SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3** (Adreno 740 / 750 / 735) |
| **`Turnip-A730-v1.1.14-noLTO.zip`** | No | Yes | PGO fallback if a specific game dislikes Full LTO |
| **`Turnip-A730-v1.1.14-noLTO-noPGO.zip`** | No | No | Clean fallback build with all driver patches |

> Not supported: **SD 888 / 870 / 865 / 855 / 778G / 7 Gen 1** *(no `ARMv8.5-A`)* and **SD 8 Elite** *(Adreno 830)*.

### Benchmark Results

*POCO F5 Pro (Snapdragon 8+ Gen 1 / Adreno 730, Android 15), Peanuts Native, 1.0x (`NDSR=4`) + SGSR1, default `chunk=150/150`.*

**The Legend of Zelda: Breath of the Wild** *(30 fps — strictly matched unthrottled heavy scenes `≥ 3800 draws` + endurance run)*

| Metric | `Turnip P1-Fix` | `v1.0.59` | **`v1.1` / `v1.1.9+`** |
| :--- | :--- | :--- | :--- |
| **Heavy-scene FPS (`≥ 3800 draws`)** | `29.30` fps | `30.20` fps | **`30.21` fps** *(12,600 consecutive drop-free frames)* |
| **`vkQueueSubmit` (driver / call)** | `0.89 ms` *(37.7 us)* | `0.68 ms` *(22.4 us)* | **`0.60 ms` *(23.08 us — new record!)*** |
| **Chunk submits (`part submits`)** | `41.56 us` | `21.0 us` | **`18.39 us` (`-56%` vs P1-Fix — record!)** |
| **Render passes (`passes`)** | `3.00 us` | `2.37 us` | **`2.01 us` (`-33%` vs P1-Fix — record!)** |
| **Push descriptors (`push descriptors`)** | `0.35 us` | `0.29 us` | **`0.29–0.31 us`** |
| **CPU driver barriers (`barriers`)** | `0.61 us` | `0.23 us` | **`0.21 us` (`-66%` vs P1-Fix — record!)** |
| **GPU busy (`p50 / p90`)** | `23.60 / 25.69 ms` | `22.33 / 23.50 ms` | **`21.70–22.00 / 22.95–23.30 ms`** |
| **End-to-end `rec → GPU p90`** | `35.00 ms` *(> 33.3!)* | `27.71 ms` | **`27.15–27.40 ms` (`6 ms` headroom!)** |
| **Average power draw (long run)** | `4.73 W` *(6.7 min)* | `4.48 W` *(10.7 min)* | **`4.27 W`** *(20 min in case + Wi-Fi/cellular, `1.38 Wh`)* |
| **Peak SoC temperature** | `76 °C` | `71 °C` | **`74 °C`** *(20 min in case, `0` RAM leaks)* |

**Super Mario Odyssey** *(60 fps, 10 min)*

| Metric | `v1.0.45` | **`v1.0.59` / `v1.1.2+`** |
| :--- | :--- | :--- |
| **Average FPS** | `60.2–60.3` fps | **`60.22` fps** *(1% Low `49.38`)* |
| **Dropped frames** | `28–48` | **`19` (-32–60%)** |
| **GPU busy (`p50 / p90`)** | `8.05–9.40 / 10.15–10.40 ms` | **`7.80 / 9.50 ms`** |
| **Full frame pipeline (`p90`)** | `16.30–16.95 ms` | **`15.80 ms` (-0.50–1.15 ms)** |
| **Average power / peak SoC** | — | **`3.28 W` / `64 °C`** *(0% throttling)* |

### What's New in `v1.1.14` ("WFI-Accurate DCVS-Invariant GPU Autotuner & Regression Cleanup")

- **WFI-Accurate, DCVS-Invariant Gaming `PROFILED` Autotuner by Default (`0065`, `tu_autotune.h/cc` — Turnip A730):**
  - **Fixes critical Mesa `PROFILED` bug (`tu6_sysmem_render_end`):** Upstream `SYSMEM` sampled `CP_ALWAYS_ON_COUNTER` without a `WFI` (measuring CP enqueue time instead of real RB/SP execution), biasing decisions toward `SYSMEM`. Now emits `WFI` around timestamp brackets **only while probing**, comparing `GMEM` vs `SYSMEM` 1:1 on real Adreno 730 silicon.
  - **KGSL DCVS immunity:** Strictly alternating consecutive `GMEM → SYSMEM` frames + scale-invariant pairwise score `((S - G) * 1000) / (S + G)` (GPU frequency cancels out mathematically) + mid-pair clock-jump and `> 50 ms` preemption-spike rejection.
  - **Staggered warmup (`≤4` passes per 16 ms) + fast guaranteed lock:** Locks in 6–10 pairs (~0.4–0.7 s per group) with a power-aware **GMEM** tie-breaker (on-die 2 MiB SRAM over LPDDR5 when `≥ 8 draws`).
  - **Zero steady-state overhead (99.9% of gameplay):** 0 BO allocations, 0 `WFI`, 0 `CP_REG_TO_MEM`, **0 `ZPASS_DONE` GPU stalls**, 0 extra `fence_cs` submits, plus 16-slot inline L1D table and unsubmitted `rp_entry_batch` reuse. Lock-free generation-stamped scene-change auto-unlock (`> 2× + 8 draws` for 4 consecutive frames).
  - **4 additional Mesa bug fixes:** Adreno 730 `samples_end < samples_start` preemption underflow (also hardens `TU_AUTOTUNE_ALGO=bandwidth`), `adaptive_average::get()` divide-by-zero, `map == nullptr` guard, and zero-syscall `last_use_ts` refresh so `reap_old_rp_histories()` never evicts hot locked passes. DXVK/vkd3d preserve `drirc prefer_sysmem`; manual fallback: `TU_AUTOTUNE_ALGO=bandwidth`.
- **Removed proven regressions `0060` & `0066`:**
  - Dropped `0060` (`tu_update_descriptor_sets`) — altered hot-function CFG on top of `v1.1.9` PGO and slowed `push descriptors` by `+12.7%` (100% PGO match restored).
  - Dropped `0066` (dead FS MRT strip) — split pipeline cache by `+64 KiB` with zero measurable GPU gain.

### Added in `v1.1.13` ("Universal Tiling")

- **Reverted `ir3_sched` from `v1.1.12`:** On-device Adreno 730 testing showed VS/CS register-pressure scheduling traded away latency hiding (`+0.15 ms` GPU p50, `+78 KiB` shader cache bloat) — removed completely, restoring clean `v1.1.11` GPU codegen + `0063`.
- **Restore Hardware `TILE6_3` Tiling for Mutable Images (`0064`, `tu_image.cc` — Turnip A730):** Fixes `format_list_has_swaps()` on Adreno 730 so identical-swap format lists (`BGRA8`, `B10G10R10A2`) and single-plane 8/64/128-bit mutable images without a format list (`R8`, `RGBA16F`, `RG32F`, `RGBA32F`, BC/ASTC) stay `TILE6_3` instead of falling back to `TILE6_LINEAR` across all games and emulators.

### Added in `v1.1.12`

- **Depth-Only / Shadow Pass Dead Varying Elimination (`0063`, `tu_shader.cc` — Turnip A730, inspired by `davdxpx`):** Complete non-library, non-XFB graphics pipelines without a fragment shader (`empty_fs`) are linked against a temporary lowered `noop_fs` so `nir_opt_varyings_bulk()` + `ir3_optimize_loop()` strip dead VS/TES/GS varyings (normals/UVs/colors) and their dead vertex fetches/ALU (zero runtime CPU overhead, zero visual or PGO risk).

### Added in `v1.1.11` ("Clean v1.1.5 KGSL Power + Profiler-Guided Hotpath Pack 0060–0062")

- **Clean KGSL Power Rollback to `v1.1.5` (`kgsl_a730_tuning.py` — Turnip A730):** Removes the userspace `TU_A730_PWR_CONSTRAINT=auto` governor (which conflicted with emulator `GPU clock floor`) and restores clean `TU_A730_PWR_CONSTRAINT=2` default with zero extra ioctls and 100% PGO match on `kgsl_queue_submit`.
- **3 Profiler-Guided CPU Hotpath Optimizations from BotW + Mario Odyssey `profraw` (`0060–0062` — Turnip A730, 100% PGO-gate safe):**
  - **`0060` (`tu_descriptor_set.cc`):** Hoists `switch(descriptorType)` and invariants out of `tu_update_descriptor_sets` / `tu_update_descriptor_set_with_template`, adds tight fast loops for UBO (`858M` BotW calls) and dynamic-sampler `COMBINED_IMAGE_SAMPLER` (`180M`), and uses constant-size `memset` zeroing.
  - **`0061` (`tu_cmd_buffer.h/cc`):** Skips redundant `sub_cs` allocation and `CP_SET_DRAW_STATE(VS_PARAMS)` in `tu6_emit_vs_params()` (`85M` BotW calls) across pipeline switches when both VS stages have `offset == 0` and `vertex_offset`/`first_instance` are unchanged.
  - **`0062` (`tu_pipeline.cc`):** 1 KiB lock-free atomic LUT for standard `VkFormat (< 256)` in `tu6_emit_vertex_input()` (`23.1M` BotW calls), eliminating tens of millions of redundant `vk_format_to_pipe_format` / `util_format_description` table lookups.
- **Retains all proven CPU/GPU efficiency patches `0055–0059` and fresh 3-game PGO (`1.31B` counts).**

### Added in `v1.1.10` ("Zero-False-Boost Adaptive Governor v2.1 + All-Time Record 3-Game PGO")

- **Fixed False Double-Buffer Boost & 9s DCVS Oscillation in `Adaptive KGSL Governor v2.1` (`tu_knl_kgsl.cc` — Turnip A730):** Gates `prev_unretired` with `frame_late` and tracks `prev2_frame_end_ts` (`N-2`) so normal 1-frame-in-flight double-buffering at locked `30.20 / 60.20 fps` never triggers boosts; makes `L3_PWR_MAX` and `CMDBATCH` mutually exclusive (never stacked); isolates 60+ fps headroom guard and dual-speed calm release (`500 ms / 2.0 s`) from background `placed memory` waits.
- **Verified All-Time CPU Records (`v1.1.9` BotW log):** `passes` **`2.01 us`**, `part submits` **`18.39 us`**, `vkQueueSubmit` **`0.60 ms (23.08 us)`**, `barriers` **`0.21 us`**, `pipelines` **`0.79 us`** on fresh 3-game PGO (`1.31B` counts).

### Added in `v1.1.9` ("Adaptive Governor v2, Anti-Microstutter Autotune & Fresh 0-Mismatch PGO")

- **Adaptive KGSL Governor v2 (`tu_knl_kgsl.cc` — Turnip A730):** Wall-clock `ns` timers (`4.0 s` boot/load quiet window, `450 ms` calm release, `3.0 s → 5.0 s` thermal-fight backoff), late-frame `wait_pct` gating (`dt > 1.125×budget`), snapped/frozen `30/40/60/90/120 fps` budget, clean `prev_ctx` release, 4-tier ladder (**gentle Stage-1 `L3_PWR_MAX`** for `150 ms` before `CMDBATCH` + runtime `DCVS_PROFILE` & `PWR_PERC` probing), and **60+ fps VSync-headroom L3 guard** (inactive at 30/40 fps).
- **Anti-Jitter `tu_autotune` + Zero-Syscall Fast-Path (`0058`, `tu_autotune.cc` — Turnip A730):** 2-step `GMEM ↔ SYSMEM` mode-switch debounce with zero steady-state atomic stores + single-`shared_lock` fast-path skipping `refcount` atomics and `clock_gettime()` on **87.5%** of render passes.
- **2× Faster `tu_render_pass_gmem_config()` (`0059`, `tu_pass.cc` — Turnip A730):** Hoists layout-independent GMEM allocation out of the `TU_GMEM_LAYOUT_COUNT` loop with an $O(1)$ single-subpass fast-path for Dynamic Rendering.
- **Fresh 3-Game From-Scratch PGO Profile (`BotW 30 fps + Super Mario Odyssey 60 fps + Luigi's Mansion 3`):** Zero stale PGO mismatches across the entire driver and shader compiler.

### Added in `v1.1.8` ("Zero-Spike Thermal-Aware KGSL Governor & Hot L1I Tiling Cache" — 100% PGO)

- **Zero-Spike, CPU-Stall-Proof, Thermal-Aware `TU_A730_PWR_CONSTRAINT=auto` (`tu_knl_kgsl.cc` — Turnip A730):** Removes all CPU-skewed triggers (`dt_ns`, `rec_span`, hair-trigger `submits == 8`), adds a **90-frame startup & post-load quiet window** (eliminating 7W prewarm/loading spikes), escalates only on **≥ 3 consecutive frames** of pure GPU overload (`prev_unretired` or blocking `WAITTIMESTAMP ≥ 30%`), adds **thermal-fight backoff** when SoC hits thermal ceiling, removes all extra calls from hot `kgsl_queue_submit`, and skips `clock_gettime` on `vkGetFenceStatus` (`timeout == 0`).
- **Fixed `-fsplit-machine-functions` Cold-Branch Trap in `5.1 KiB` Tiling Cache (`tu_util.cc` — Turnip A730):** Removes inverted `unlikely()` on the hot dynamic rendering lookup in `tu_framebuffer_get_tiling_config()` and isolates the cold miss/FDM recomputation in `__attribute__((cold, noinline))`, keeping the 296-byte cache hit hot in `.text.hot` and L1 I-cache.

### Added in `v1.1.7` ("L1D Cache Polish" — 100% PGO)

- **Lazy Single-Layout Dynamic Tiling + Compact 5.1 KiB L1D Cache (`tu_util.cc` / `tu_device.cc` — Turnip A730):** `tu_setup_dynamic_framebuffer()` no longer computes the unused second `gmem_layout`; shrinks the TLS cache by **7.4×** (`39 KiB → 5.1 KiB`, 8×2-way, 32-byte scalar key with zero `memcmp`), cuts per-pass copy bandwidth by **4×** (`1184 B → 296 B`, skipping unused `fdm_offset_vsc`), and keeps `tu_framebuffer_init_tiling_config()`'s `121.8M` PGO profile 100% intact.
- **Hot/Cold L1 I-Cache Split for Pre-Baked `tu_init_hw()` (`tu_cmd_buffer.cc` — Turnip A730):** Moves the ~100-line first-time capture path into `__attribute__((cold, noinline))`, keeping the hot `memcpy` replay inside a single 64-byte I-cache line.
- **Physics-Accurate GPU Frame-Time Projector in `TU_A730_PWR_CONSTRAINT=auto` (`tu_knl_kgsl.cc` — Turnip A730):** Projects actual GPU frame time (`est_gpu_ns = rec_span_ns * submits / done`, normalized to 20/30/40/60/90/120 fps budget) so fast CPUs (SD 8 Gen 2 / 8 Gen 3 / 8 Elite) never false-trigger boosts while preserving instant spike protection and record `0.60 ms` `vkQueueSubmit`.

### Added in `v1.1.6` ("Command Stream & Adaptive KGSL Pack" — 4 Optimizations, 100% PGO)

- **Thread-Local 2-Way Tiling-Config Cache (`tu_util.cc` / `tu_device.cc` — Turnip A730):** Zero-lock 32-entry (~19 KiB in L1/L2) cache keyed by a zero-padding 48-byte `memcmp` with unique `dev_gen_id`, eliminating **~256 integer `UDIV` divisions per `vkCmdBeginRendering()`** (~1200–1800 calls/sec in BotW, ~99.5% hit rate).
- **Pre-Baked `tu_init_hw()` (`tu_cmd_buffer.cc` / `tu_device.h` — Turnip A730):** Lazily records the device-constant ~100–130 dword GPU init packet block once per `VkDevice` and replays it with a single `memcpy()` on every chunk command buffer (~900×/sec). Bit-for-bit identical GPU stream.
- **Smart CCU Flush Elision at `tu_EndCommandBuffer()` (`tu_cmd_buffer.cc` / `tu_cmd_buffer.h` — Turnip A730):** 1-bit `ccu_sysmem_dirty` + `TU_CMD_CCU_GMEM` check skips redundant `CCU_CLEAN_COLOR | DEPTH` on clean GMEM and pure compute/transfer primary CBs via a PGO-clean `noinline` helper (full safety for sysmem, 2D/3D blits, secondary CBs, and `suspend_resume`).
- **Universal Adaptive `TU_A730_PWR_CONSTRAINT=auto` Governor (`tu_knl_kgsl.cc` — Turnip A730):** Auto-detects target frame budget (20/30/40/60/90/120 fps), tracks GPU load via `pending_pct` + wait-stall + frame lag with asymmetric hysteresis, keeps an anti-sawtooth `KGSL_CONTEXT_PWR_CONSTRAINT` baseline, and probes kernel capabilities at startup (smooth `KGSL_CONSTRAINT_PWR_PERC` tiers on newer Snapdragon kernels; targeted spike `CMDBATCH` boost on SM8475 / SD 8+ Gen 1 / 7+ Gen 2 / 8 Gen 2). Zero CFG changes in `kgsl_queue_submit`; manual `2 | 1 | 0` overrides retained.

### Added in `v1.1.5` ("Shader Turbo Pack" — 4 Patches, 100% PGO)

- **Zero-Deserialize GPL+LTO Cache Fast-Path (`tu_pipeline.cc` / `tu_shader.cc` — Turnip A730):** Hashes retained serialized NIR bytes directly without deserializing/re-serializing on GPL cache hits (100% compatible with existing disk caches, **5–20×** faster cache hits) and serializes post-link NIR in place without `nir_shader_clone()`.
- **Exact `safe_const_variant` Elimination (`tu_pipeline.cc` / `tu_shader.cc` — Turnip A730):** Evaluates `ir3_trim_constlen()` across all stages (including `empty_fs` for depth-only/shadow pipelines) on complete monolithic & LTO pipelines before compiling `safe_const_variant` — avoids redundant 2× compiles of constant-heavy FS/GS shaders, shrinks disk cache & warm GPU uploads, and prevents unused `safe_const_variant` `pvtmem`/`per_wave` inflation.
- **Structural Fast-Skip in `ir3_optimize_loop()` (`ir3_nir.c` — Turnip A730):** Skips provably no-op deref/var/loop/if/phi passes (including `nir_metadata_loop_analysis` and `dominance`) with immediate rechecks after `nir_lower_vars_to_ssa`/`nir_opt_dce`/`nir_opt_peephole_select`/`nir_opt_dead_cf` → **−15–25%** NIR compile CPU time with **100% bit-for-bit identical GPU code**.
- **Faster `ir3_liveness` (`ir3_liveness.c` / `ir3_ra.h`):** **Mesa MR `!47854`** (**Artem Peshkov**, single contiguous interleaved `calloc` slab for `live_in`/`live_out`) + monotonic/2-element fast-path skipping ~90–95% of `qsort()` calls in `ir3_liveness_index_uses()` (**Turnip A730**).

### Added in `v1.1.4` (26 Patches — 100% PGO)

- **KGSL Memory & GPU TLB:** Fixed `VK_EXT_external_memory_host` (`priv_len = size`, `IOCOHERENT | WRITEBACK`, SVM `USE_CPU_MAP`, `never_unmap`, cached-only memory types, heap budget exclusion — **davdxpx / peanuts-turnip**, SVM idea **Evenwake**); added **64 KiB SMMU PTE windows** (`Mesa #16460` — **Artem Peshkov**) and **big GPU TLB pages (`64 KiB` / `1 MiB`)** (**chendo24 / Turnip Duo**).
- **GPU LRZ / Early-Z, Compute & Barriers:** 4 hardware LRZ/Early-Z preservation patches (full depth clear before draws — **davdxpx**, stencil-without-depth-write — **chendo24 / davdxpx**, branchless PGO-safe `VK_COMPARE_OP_EQUAL` — **davdxpx**, FS side-effects without depth write — **davdxpx**); monotonic `SP_PS_INSTR_SIZE` context-roll elimination for compute dispatches (**Boboetto / TLOU2-ARM-Launcher**); UBWC-friendly 2D dispatch tile height (**davdxpx**); skip shader-cache invalidation on barriers when no `sparseResidencyAliased` resources exist (**chendo24 / Turnip Duo**).
- **Shader Compiler & Footprint:** Skip unused `safe_const_variant` on standalone VS (**chendo24**), **Mesa MR `!47855`** (**Artem Peshkov**, `opt_jump` ~37% faster large-shader compiles), and **Mesa MR `!46065`** (**Aras Pranckevicius**, `-0.7 MiB` `.so` size via shared NIR algebraic tables).
- **Correctness & Stability:** Removed corrupted float→int UBWC classes from `!47708` (**rusmitkov**, A740 fix **davdxpx**), added `ubwc_coherency_quirk` for Adreno 735 (**Sangeetha Pokala / Qualcomm**, `!47689`), hardened `early_preamble` (`!47042` **Ali Milhim**, `noinline` `!42153` **Connor Abbott**), full 4-of-4 helper lanes for `OPC_SHFL`/`OPC_MOVS` and `VK_ERROR_DEVICE_LOST` sync protection (**chendo24**), plus upstream Mesa backports: `504d7481` / `a90d9204` (**Birk Skyum**), `d0af0d6e` (**Rob Clark**), `3b9f4532` / `!47856` (**Job Noorman**), `!47417` (**Danylo Piliaiev**), `!47794` (**Enver Ikromov**), `!45698` (**Daniel Schürmann**).

### Added in `v1.1.3` (**davdxpx / peanuts-turnip**)

- **Zero-submit present (`tu_knl_kgsl.cc`):** Implements `vk_device::copy_sync_payloads` to eliminate the empty `QueueSubmit2` round-trip on every `vkQueuePresentKHR` (paired with our 0/1-wait `kgsl_syncobj_merge` fast-path).
- **`VK_EXT_external_memory_host` (`tu_knl_kgsl.cc` / `tu_device.cc`):** Adds KGSL userptr import (`meta.json: "supportsHostPtrImport": true`; opt-out via `TU_HOST_PTR_IMPORT=0`).
- **`TU_OQ_WFI=2` batched barriers & fast 32-bit OQ copy (`tu_query_pool.cc` / `tu_cmd_buffer.cc`):** Defers occlusion-query WFI barriers until render-pass end (`meta.json: "supportsQueryWaitSkip": true` for Peanuts Native / `core-v2`) plus single-reservation contiguous 32-bit OQ copies.
- **Compute pipeline state dedup (`tu_cmd_buffer.cc`):** Skips redundant identical compute state IB emissions via a PGO-safe `noinline` helper preserving 100% hot-function PGO match.
- **A7xx BR-only RB static config guard (`tu_cmd_buffer.cc`):** Guards `RB_CCU_CNTL` and `0x8e00..0x8eff` with `CP_COND_REG_EXEC(THREAD_MODE | BR)` to eliminate AHB bus error interrupts on A7xx (including Adreno 740 in `-noPGO`).

### Fixed in `v1.1.2` (Full Audit + Targeted 64 KiB CS)

- **Targeted command stream sizing (`tu_cmd_buffer.cc`):** Sized `cmd->cs` (IB1) and `draw_cs` directly to `64 KiB` (`16384` dwords) via `initial_size` (keeping `32 KiB` for `sub_cs` and leaving small streams untouched so `tu/0003` never thrashes) — restores ~`19–20 us` `part submits` and eliminates cold-start BO reallocs / encoder preemptions.
- **`ir3_opt_absneg` compiler fix (MR `!37924`):** Guarded `SAT` (`clamp(0,1)`) / `repeat` / multi-use instructions, fixed `FABS → FNEG` ordering to prevent sign inversion on `-|op(a,b)|`, and validated modifier support via `ir3_valid_flags()`.
- **KGSL synchronization hardening (`tu_knl_kgsl.cc`):** Removed unsafe non-atomic `s->state = SIGNALED` write in `kgsl_syncobj_wait()`; upgraded the retired GPU timestamp cache to a single 64-bit `std::atomic<uint64_t>[32]` with CAS invalidation on context create/destroy and atomic `g_kgsl_pwr_batch_flag`.
- **Dynamic Rendering Local Read (`tu_cmd_buffer.cc`):** `vkCmdSetRenderingInputAttachmentIndicesKHR` now eagerly emits input attachments and clears `input_attachments_pending` for secondary command buffer correctness.
- **Shader cache key, Wave128 & build hygiene:** Included `TU_UBO_SUBVEC4_LDC=1` in `tu_device_get_cache_uuid()` (with atomic env reads); synchronized `ir3_wave128_preamble` with `Wave64` heuristics; dropped non-standard `-fmerge-all-constants`.

### Added in `v1.1` (since `v1.0.59`)

- **Context-only `TU_A730_PWR_CONSTRAINT=2` enabled by default:** Keeps `KGSL_CONTEXT_PWR_CONSTRAINT` while dropping redundant per-submit `KGSL_CMDBATCH_PWR_CONSTRAINT` flags via a branchless, PGO-safe path *(overridable via `=1` or `=0`)*.
- **Clean PGO refresh (`1.12B` counts):** Fixed `tu_pgo_flush.py` with a `noinline` helper so `kgsl_queue_submit` preserves its CFG hash, added a strict CI PGO freshness gate, and recorded fresh *BotW* + *Super Mario Odyssey* profiles.
- **Long-session stability hardening:** Full `kgsl_submit_reset()` on TLS submit slots, `64 KiB` cap on `push_set.mapped_ptr` reuse, upstream **Mesa `6bdce2d3`** (**Birk Skyum**), **Mesa MR `!47634`**, and **Mesa MR `!46706`** (**Ali Milhim**).

### Installation (Peanuts Native)
1. Download the `.zip` (do not extract) → **Settings → Graphics → GPU driver → From a file**.
2. No extra environment variables are needed (`TU_A730_PWR_CONSTRAINT=2` is active by default; manual `1 | 0` overrides remain supported). For *Pokémon S/V* staircase fix, optionally add `TU_UBO_SUBVEC4_LDC=1`.
3. Evaluate smoothness from the 2nd launch onward (after shader cache rebuild).

</details>

---

**Credits:** [Mesa / Freedreno / Turnip](https://gitlab.freedesktop.org/mesa/mesa) · [Droid-Deck/Drivers](https://github.com/Droid-Deck/Drivers) · [davdxpx/peanuts-turnip](https://github.com/davdxpx/peanuts-turnip) · [chendo24 (Turnip Duo)](https://github.com/chendo24/turnip-adreno722-duo) · Boboetto (TLOU2-ARM-Launcher) · Evenwake · ARMSX2 Turnip (Brian Degenhardt) · Leb-Sun · [faux123](https://github.com/faux123/turnip-faux123-driver) · Artem Peshkov · Birk Skyum · Rob Clark · Job Noorman · Danylo Piliaiev · Ali Milhim · Connor Abbott · Enver Ikromov · Daniel Schürmann · Sangeetha Pokala · Aras Pranckevicius · rusmitkov · Qualcomm · Igalia
