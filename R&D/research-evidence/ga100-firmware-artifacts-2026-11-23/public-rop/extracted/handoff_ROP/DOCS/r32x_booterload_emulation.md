# R32x — Полная эмуляция стадии BooterLoad (загрузка GSP) на GA100 (CMP 170HX) — офлайн-прогон

Дата: 2026-10-05 · Офлайн (Windows/PowerShell, `python -X utf8`), ноль боков, ноль SSH, ноль сети.
Ядро: переиспользовано без изменений (import-only) — R50/R96-валидированный FUC5-эмулятор
booter_load_ga100: `research/emu/fuc5_interp.py` (интерпретатор инструкций), `env.py` (модели
окружения), `run_boot.py` (glue-хуки), `r50_trace.py` (trace-glue с аттрибуцией pc).
Новые файлы только: `tmp/r32x_emu/booterload_emu.py` (драйвер эмуляции), `booterload_trace.log`
(трейс), `booterload_results.json` (счётчики). handoff/ и research/ не модифицировались.

## 1. Что эмулировалось

Стадия **BooterLoad**: исполнение SEC2-falcon ucode `booter_load_ga100` (34304 B расшифрованный
IMEM; прямая NS-загрузка: NS-стаб @IMEM 0 → lcall SEC-приложения @0x100) на **стоковом fw**
(контейнер `research/gsp_tu10x.bin`, 29381504 B, sha256 `d157e3b7…`).

Погружение реального образа: Env.build парсит контейнер (fwimage @ file offset 0x40,
29367752 B = sizeOfRadix3Elf; genuine `.fwsignature_ga100` локализуется по 12-байтовому
wrapper-паттерну в хвосте контейнера — **секция ищется не по имени**: контейнер не является
стандартным ELF (ELF-магии нет, см. §6), поэтому используется wrapper-magic-скан — соглашение
env.Sysmem). Выборка сигнатуры: 4096 B (STOCK_SIG_SIZE=0x1000), sha256 `139d9f16…`.

Режим прогона: **интерпретация** (каждая инструкция booter'а исполняется интерпретатором)
на стоковом fw; хост-DMA стадирования fw-образа в эмулируемый FB и перехваты staging-трактов —
**симуляция**, явно помеченная в трейсе тегами [DMA-STAGE] и stgR.

Четыре прогона (финальные BL-статусы):

| Прогон | Что менялось | halted | steps | MAILBOX0 (BL-статус) | Вердикт |
|---|---|---|---|---|---|
| STOCK | стоковый fw + genuine sig | True | 159688 | **0x00000000** | BooterLoad PASS (успешный хвост, STARTCPU) |
| STOCK-CORRUPT | 1 байт fw испорчен (0x46→0xB9 @ +0x800000) | True | 73982 | **0x00000002** | hash mismatch → abort ДО success-хвоста |
| PAYLOAD-R110B | sig memdesc = rop_payload_r110_B.bin (0xF800) | True | 158720 | **0x00000000** | ROP-транспорт (bounce overflow) отработал |
| PROBE-0x5E8 | standalone вход pc=0x5E8, sp=0xFF3C, чистая DMEM | False | 2048 (бюджет) | **0x00000031** | "started, not finished" — NS-стаб |

Хронология (полная, из booterload_trace.log), динамикa STOCK-прогона:

1. NS-стаб: читаю MAILBOX0-класс (I[0x1000]=0, I[0x1100]=0 → D[0x1850]/D[0x1858]), инит
   канарейки, `report_status: MAILBOX0 ← 0x31` ("started, not finished") — ранний статус.
2. `_start` проlogue: CSB-quiesce, XD-постановка IMEM-окна (xdst src=0x056330 → D[0x6330],
   xdld src=0x036330 → D[0x6330] — программирование IMEM-контроллера), опросы
   CGSP_FALCON_CSBERRSTAT (I[0x9100] bit31).
3. main 0x7F82 → booter_load_wrap 0x8137 → booter_load_wpr_main 0x22BA: чтение WPR1
   0x118244/48, gate 0x118C6C bit0 = 0 → staged-table ветка 0x246A: page_cmd_write — fetch
   256 B GspFwWprMeta (xdld src=0x0 → D[0x600]), валидация magic/revision.
4. chunked_dma_copy + image_dma_loader: **перехвачены** (stgR×2, FB pre-staged).
5. image_copy_verify → dma_copy_block: **sig-DMA** — 16 xdld чанков src=0x26A4C000..
   0x26A4CF00 → D[0x800..0x17FF] (4096 B bounce).
6. image_auth_decrypt (pc=0x2E80, ×2): [HASH] class=1 (BL-регион 0xFFFEF0000, 4096 B) PSS=**True**;
   class=0 (fw-регион 0xFFE2E0000, 29367752 B) PSS=**True** → booter ПАСС.
7. Успешный хвост 0x27FA: verified := 0xA0A0A0A0 @ D[0x6F8]/D[0x6FC]; clear wprMeta+0x48;
   page_cmd_read — публикация 256 B меты в FB (xdst src=0x0FF7300000 → D[0x600]);
   sequencer_program_region; region_subwrite; set_1180F8_bit24 (handoff bit24).
8. hw_init_block → priv_sequencer_load (bootvec) → reg_init_110624 → epilogue 0x288D
   → `report_status: MAILBOX0 ← 0x0` → halt (exit).

## 2. Реальная интерпретация vs симуляция

| Часть | Уровень | Маркер в трейсе |
|---|---|---|
| Инструкции booter'а (NS-стаб, _start, main, wrap, wpr_main, icv, dcb, tail, teardown) | **реальная интерпретация** — весь поток PC=0..halt | [PROGRESS], [STATUS] |
| DMA-копии XD (xdld/xdst в dcb, IMEM-окно, meta fetch/publish) | **реальные** через FalconCopyEngine (fce) | [DMA] |
| Staging-тракты (chunked_dma_copy 0x2120 / image_dma_loader 0x21F4) | **симуляция** — FB pre-staged, тракт не исполняется | stgR |
| Хост-DMA образа fw → FB | **симуляция** (модель kgspPopulateWprMeta/staging) | [DMA-STAGE] |
| Хэш-чек fwimage (image_auth_decrypt) | **реальные вычисления**: SHA-256(region‖falconId‖ver‖id‖depMap) + PKA modexp sig^e mod N + RSASSA-PSS(SHA-256, sLen=32) | [HASH] |
| SCP/HMAC-механика (key 0x17D78414) | модель (record-only) | — |

Вход: выбран **реальный вход из дизасма** (BOOTVEC=0 direct-NS). Точка pc=0x5E8 —
эпилог dma_copy_block — исполняется ВНУТРИ потока на возврате из sig-DMA (R16-анкор:
sp=0xFF3C); отдельный probe-прогон с чистой DMEM задокументирован отдельно.

## 3. BAR-доступы (сводка по регионам)

Все прямые PRI-чтения/записи (iords/iowrs) логируются: `[BAR R/W] off=… val=… pc=… fn=… purpose=…`.

| Прогон | BAR W | BAR R | CSB-косвенные W | CSB-косвенные R | report/ack W | report/ack R | PKA W | PKA R | прочее W | прочее R |
|---|---|---|---|---|---|---|---|---|---|---|
| STOCK | **546** | **1975** | 429 | 585 | 6 | 7 | 1 | 2 | 110 | 1376 |
| STOCK-CORRUPT | **300** | **1103** | 198 | 294 | 5 | 5 | 1 | 2 | 96 | 800 |
| PAYLOAD-R110B | **546** | **1975** | 435 | 591 | 6 | 7 | 1 | 2 | 104 | 1370 |

Ключевые офсеты (STOCK): косвенное окно CSB I[0x1C000/0x1C100/0x1C200] (reg_write_indirect /
reg_read_indirect — подавляющая часть routed-тракта), report/HW-ack I[0x1000] (report_status;
значение = итоговый BL-статус), PKA I[0x4000] (modexp GO), I[0x9100] (CGSP_FALCON_CSBERRSTAT
bit31-опросы), regblock DIO I[0xD100/0xD200/0xD500], I[0x10200] (dbg-дискриминатор), IMEM-апертура
I[0x46xxx/0x48400] (NS-программирование IMEM-контроллера). Итоговая хронология BAR: ранние
0x9100-опросы → IMEM-постановка → CSB-косвенный батарейный блок (~1000 доступов) → report 0x0.

## 4. DMA-передачи (все XD-копии STOCK; у corrupt/payload аналогично с noted-отличиями)

| # | Направление | src | dst | size | pc | fn | Содержание |
|---|---|---|---|---|---|---|---|
| 1 | xdst | 0x056330 | D[0x6330] | 0x100 | 0x43F | _start | IMEM-апертура постановка |
| 2 | xdld | 0x036330 | D[0x6330] | 0x100 | 0x45B | _start | IMEM-контроллер программирование |
| 3 | xdld | 0x0000000000 | D[0x600] | 0x100 | 0x5B7 | dcb | GspFwWprMeta fetch (src FB 0) |
| 4–19 | xdld | 0x26A4C000..0x26A4CF00 | D[0x800]..D[0x17FF] | 0x100 × 16 | 0x5B7 | dcb | **sig-DMA** (bounce copy 4096 B) |
| 20 | xdst | 0x0FF7300000 | D[0x600] | 0x100 | 0x596 | dcb | мета-публикация в FB gspFwWprStart |
| 21 | xdst | 0x0FF7300000 | D[0x600] | 0x100 | 0x596 | dcb | вторая публикация (fin, Verified-метка) |

Итого STOCK: 18 xdld + 3 xdst = 21 XD-события; хост-стадирование fw: 449 × 0x10000-блоков =
29 367 752 B (симуляция).

PAYLOAD-R110B: sig-DMA = **248 xdld** (0xF800 B; src 0x26A4C000 → 0x26A5B700, dst D[0x800] →
D[0xFF00] — полный поток в DMEM, включая стек 0xFE00/0xFF00) — ROP-транспорт; icv-тракт
НЕ исполняется (нет TLV-обёртки) → [HASH] записей нет.

STOCK-CORRUPT: все DMA как STOCK (16 чанков sig-DMA), финальная публикация меты отсутствует —
аборт на статус-чеке.

## 5. Hash-чек (R223-факт) — stock vs corrupted

`image_auth_decrypt` (pc=0x2E80), два прохода за прогон (class=1 BL, class=0 fw-ELF):

| Прогон | class | region | size | SHA-256(region) (первые 16) | PSS |
|---|---|---|---|---|---|
| STOCK | 1 | 0xFFFEF0000 | 0x1000 | b80c6623f09df2f1 | **True** |
| STOCK | 0 | 0xFFE2E0000 | 0x1C01DC8 | eb4d76c4c3bb3045 | **True** |
| STOCK-CORRUPT | 1 | 0xFFFEF0000 | 0x1000 | b80c6623f09df2f1 | **True** (BL не испорчен) |
| STOCK-CORRUPT | 0 | 0xFFE2E0000 | 0x1C01DC8 | 3d9721438d43f62c | **False** (испорчен байт) |

- **Сток**: обе верификации PSS=True → booter PASS → success-хвост → STARTCPU. Хэш fw-образа
  (region_hash = SHA-256(region‖falconId‖lsUcodeVersion‖lsUcodeId‖depMap)) совпадает с
  подписью в genuine `.fwsignature_ga100`.
- **Corrupt**: один байт (0x46→0xB9 @ fw+0x800000) → хэш региона меняется → PSS=False →
  `inter.regs[10] = 2` → статус-чек 0x2742 → **abort ДО success-хвоста** (финальный falcon
  MAILBOX0 = 0x2, halted @ step 73982). Согласуется с R223: mismatch → abort до эпилог-цепи;
  драйвер-видимый статус этого класса (таймаут-остаток) = 0x31 (журнал HW).
- **PAYLOAD-R110B**: подпись подменена payload'ом → TLV-тракт отсекается до хэша; ROP-цепь
  (bounce overflow 248 чанков) исполняется, финал MAILBOX0=0 (согласуется с R230-HW: BL 0x0).

## 6. Ограничения и неизвестные

1. Контейнер не ELF (нет \x7fELF-магии) — секция сигнатуры ищется по wrapper-паттерну
   (`01 00 02 00 c8 08 00 00 0c 00 00 00`) в хвосте контейнера, не по имени секции;
   ELF-сканер реализован и отработал негатив (первый 16 B = `490010ce…` — это начало
   FUC5-инструкций/заголовка контейнера).
2. Инструкция-ядро — детерминированная интерпретация (Fuc5DecodeError fail-loud на
   необсервированных кодировках); репертуар декодера выведен из ЭТОГО образа — другой ucode
   потребует расширения таблицы (R96 §4.3).
3. Стадирование fw-образа в FB (хост-DMA) и staging-тракты — симуляция (FB pre-staged):
   байтовый контент fw проходит через модель, но не через falcon-XD-копии.
4. SCP/HMAC-механика (сессия ключ 0x17D78414, csecret 0x36/0x37) — модельная (record-only),
   не криптографически честная — верифицируется только схема входов, не сами ключи.
5. PKA modexp — упрощённая модель (pow(sig,e,N)); конвейер операндов PKA-движка не смоделирован.
6. Аттрибуция purpose BAR-доступов — эвристика по PC/функции (functable) + офсетам; часть
   routed-записей помечена "PRI (unclassified)" (≈110 записей W STOCK).
7. Таймаут-семантика драйвера (kflcnWaitForHalt → 0x65 → остаток MAILBOX0 0x31) — из
   журнала HW (R223-T2), не моделируется: эмулируется только falcon-сторона.
8. Прогон — SEC2-falcon-сторона; GSP-RM-сторона (RPC-фазы, INIT_DONE) вне модели.
9. Прицел PROBE-0x5E8 — ограничен 2048 шагами: после mpopaddret попадает на PC=0 → NS-стаб;
   полный повторный boot из этой точки остановлен бюджетом (не физика — инструментальный предел).
10. Числа счётчиков хуков имеют микродельты против банка R96 (dR 11866 vs 11857 и т.п.) —
    различие рецепта glue (проверка хука в loop vs перед step); финальный статус и halt
    идентичны банку.

## 7. Артефакты

| Путь | Содержание |
|---|---|
| `tmp/r32x_emu/booterload_emu.py` | драйвер эмуляции (все 4 прогона) |
| `tmp/r32x_emu/booterload_trace.log` | полный трейс: [BAR W/R] / [DMA] / [DMA-STAGE] / [HASH] / [STATUS] / [PROGRESS] / [COUNTS] |
| `tmp/r32x_emu/booterload_results.json` | счётчики + вердикты прогонов |
| `handoff/docs/r32x_booterload_emulation.md` | этот отчёт |

Финальные BL-статусы: STOCK=**0x0** (PASS), STOCK-CORRUPT=**0x2** (hash abort), PAYLOAD-R110B=**0x0**
(ROP-транспорт), PROBE-0x5E8=**0x31** (started-not-finished).
