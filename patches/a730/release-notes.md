Драйвер Turnip для **Adreno 730 / 725** (Snapdragon 8 / 8+ Gen 1, 7+ Gen 2), собран для Peanuts Native на базе **Mesa `main`** (@MESA@) со 100% нативной точностью `FP32`.

## Какой файл качать

| Файл | LTO | PGO | Для чего |
|---|:---:|:---:|---|
| `@LTO_ZIP@` | Да | Да | **Основной** для SD 8+ Gen 1 / 8 Gen 1 / 7+ Gen 2 (свежий PGO: BotW + Mario Odyssey, 100% совпадение всех горячих функций) |
| `@NOPGO_ZIP@` | Да | Нет | **Универсальный** для любых игр и совместимых SD 8 Gen 2 / 8 Gen 3 / 8s Gen 3 (Adreno 740 / 750 / 735) |
| `@NOLTO_ZIP@` | Нет | Да | Запасной с PGO на случай редкой несовместимости с Full LTO |
| `@NOLTO_NOPGO_ZIP@` | Нет | Нет | Базовый запасной вариант со всеми патчами драйвера |

## Что нового в v@VERSION@ (патчи KGSL, OQ, compute dedup и A7xx RB из peanuts-turnip)

- **Zero-submit present (`tu_knl_kgsl.cc`):** добавлен `vk_device::copy_sync_payloads` — Android WSI больше не делает лишний пустой `QueueSubmit2` на каждом кадре при выводе изображения (в связке с нашим 0/1-wait fast-path в `kgsl_syncobj_merge`).
- **`VK_EXT_external_memory_host` (`tu_knl_kgsl.cc` / `tu_device.cc`):** поддержка KGSL userptr import (`IOCTL_KGSL_GPUOBJ_IMPORT`, `meta.json: "supportsHostPtrImport": true`) с корректным учётом бюджета кучи Vulkan (`tu_add_to_heap` под наш патч `0018`, отключается через `TU_HOST_PTR_IMPORT=0`).
- **Батчинг `TU_OQ_WFI=2` и быстрое копирование OQ (`tu_query_pool.cc` / `tu_cmd_buffer.cc`):** отложенный WFI-барьер occlusion queries до конца рендер-пасса (`meta.json: "supportsQueryWaitSkip": true` для Peanuts Native / `core-v2`) + быстрое копирование 32-битных OQ одним резервом командного буфера.
- **Дедупликация compute-состояния (`tu_cmd_buffer.cc`):** пропуск повторной отправки одинакового compute state IB при `vkCmdBindPipeline`, реализованный через `noinline`-помощник со **100% сохранением PGO-профиля** всех горячих функций.
- **A7xx BR-only защита RB-регистров (`tu_cmd_buffer.cc`):** `RB_CCU_CNTL` и `0x8e00..0x8eff` обёрнуты в `CP_COND_REG_EXEC(THREAD_MODE | BR)` — убирает AHB bus error на A7xx (полезно в том числе для Adreno 740 в `-noPGO` сборке).

## Основные изменения серии v1.1 (включая v1.1.2)

- **Полный аудит v1.1.2 + точечный CS 64 КБ:** стартовые `64 КБ` для `cmd->cs`/`draw_cs` (32 КБ для `sub_cs`), фиксы `ir3_opt_absneg` (`SAT`/`FABS→FNEG`), 64-битный lock-free кэш GPU timestamps, `vkCmdSetRenderingInputAttachmentIndicesKHR` и ключ кэша для `TU_UBO_SUBVEC4_LDC=1`.
- **Режим питания KGSL `TU_A730_PWR_CONSTRAINT=2` по умолчанию:** оставляет контекстный `KGSL_CONTEXT_PWR_CONSTRAINT` и убирает избыточный per-batch `KGSL_CMDBATCH_PWR_CONSTRAINT` на каждом из ~55 сабмитов/кадр (переменные вбивать не нужно; при желании можно переключить на `=1` или `=0`).
- **Свежий чистый PGO-профиль (BotW + Super Mario Odyssey):** `1.12 млрд` счётчиков, исправлен `noinline`-хук `tu_pgo_flush.py` и добавлен строгий CI-гейт свежести PGO по всем горячим функциям — в тяжёлых сценах BotW такты CPU на `vkQueueSubmit` снижены на **−10…12%**, `passes` ускорены до **`2.23 мкс`**, `part submits` до **`19.0 мкс`**, `rec → GPU p90` до **`27.15 мс`**.
- **Стабильность в долгих сессиях:** полный сброс TLS-слота `kgsl_submit_reset()`, потолок `64 КБ` на переиспользование `push_set.mapped_ptr`, апстрим-фиксы **Mesa `6bdce2d3`** (резерв бюджета памяти до аллокации BO), **Mesa MR `!47634`** (частичное перекрытие при спиллинге) и **Mesa MR `!46706`** (`ir3_merge_regs` для связанных регистров в атомиках).
- **20-минутный стресс-тест BotW (в чехле + Wi-Fi/сеть):** **`4.27 Вт`**, пик SoC `74 °C`, **0 утечек ОЗУ** (`1700 → 2250 MiB`), стабильные **`30.21 FPS`** в тяжёлых сценах.

## Установка (Peanuts Native)

1. Скачайте `.zip` и не распаковывайте его.
2. **Peanuts › Settings › Graphics › GPU driver › From a file › Pick a zip file.**
3. Никаких переменных в **Extra environment** прописывать не нужно (для *Pokémon S/V* можно опционально добавить `TU_UBO_SUBVEC4_LDC=1`).
4. Оценивайте производительность со 2-го запуска (после пересборки кэша шейдеров).
