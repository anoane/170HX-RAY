# R32x-C — Сравнение STOCK vs PAYLOAD-R110B (ROP в .fwsignature): финальная DMEM + BAR

Дата: 2026-10-05. Офлайн, два полных рерана `tmp/r32x_emu/booterload_emu.py` (ядро — R50/R96-валидированный `research/emu/fuc5_interp.py`), дамп финальной DMEM 64 KiB, выравнивание последовательностей (difflib) для DMEM-записей (dW) и BAR-событий.

Артефакты: `tmp/r32x_emu/compare_stock_payload.py`, `compare_stock_payload.log` (полный листинг), `compare_summary.json`, дампы `dmem_stock.bin` / `dmem_payload_r110b.bin` (по 0x10000 B).

---

## 1. Итоговые статусы прогонов

| Прогон | halted | steps | final_pc | MAILBOX0 |
|---|---|---|---|---|
| STOCK (сток fw + genuine sig 4096 B) | True | 159688 | 0x07F67 (secure_teardown) | 0x00000000 |
| PAYLOAD-R110B (sig memdesc = rop_payload_r110_B.bin, 63488 B) | True | 158720 | 0x07F67 (secure_teardown) | 0x00000000 |

PAYLOAD короче на 968 шагов. Оба доходят до идентичного secure_teardown.

## 2. ФИНАЛЬНАЯ DMEM: НОЛЬ различий

**Различающихся байт: 0 из 0x10000.** Финальное handoff-состояние DMEM (booter globals, os-data blob, boot_log, stack) байт-в-байт идентично. ROP-транспорт НЕ оставляет следов в handoff-состоянии.

## 3. sig-DMA (транспортная стадия) — механическая разница

| | STOCK | PAYLOAD-R110B |
|---|---|---|
| Чанков xdld pc=0x5B7 | 16 | 248 |
| Объём | 16×0x100 = **0x1000** (4096 B) | 248×0x100 = **0xF800** (63488 B) |
| src (FB) | 0x26A4C000..0x26A4CF00 | 0x26A4C000..0x26A5B700 |
| dst (DMEM) | D[0x0800..0x1800) | D[0x0800..0x10000) — **весь верхний DMEM, вкл. STACK** |

PAYLOAD: точка входа ROP = epilogue dma_copy_block **pc=0x5E8, sp=0xFF3C** (выполняется в потоке на возврате из dcb); sig-DMA заливает весь верхний DMEM (overflow bounce-буфера), затем цепь перехватывает возврат.

## 4. Первая точка расхождения DMEM-записей: стековый фрейм

Первое расхождение dW-последовательности: **dW#13601** (у обоих прогонов до этого идентичные 13601 записей).

- STOCK: saved-sp слот = 0xFF90, возврат = 0x281A (в `booter_load_wpr_main`); фрейм живёт в банде 0xFF00+.
- PAYLOAD: saved-sp слот = 0xFF38; фрейм переезжает в банд **0xEC00-0xF000** (sp-сдвиг ROP-цепью).

Всё расхождение середины прогона — транзиентная механика стекового фрейма; к secure_teardown фреймы сходятся (см. §2).

## 5. BAR-программа: 36 уникальных W-офсетов

**SAME (30 офсетов)**, вкл.: MAILBOX0 0x1000 [0x31 → 0x0], HW-ack 0x10100 [101,1001,1,101], CE-батарея 0x1200-0x14B00, 0x1800-0x18100, 0x18900, 0x19B00, CSB-таймер 0x1C300, 0x46000/0x46600/0x46700/0x48400.

**STOCK-only (routed write-record battery, 6 лишних записей):**
- 0xD100 +3: addr 0x18E18, 0x8E18, 0x8E08
- 0xD200 +2: val 0x0, val **0xA7**
- 0xD400 +1: count 0x100000

**PAYLOAD-only:**
- CSB-запись AON **0x1180F8 ← 0x01000000** (bit24, booter-load handoff) + по 2 доп. операции в CSB-окнах (0x1C000/0x1C100/0x1C200: 171/171/93 против 169/169/91).

**Финальный 0xF100:** STOCK = 0x00000000, PAYLOAD = **0x00000070** — известный halt-residual (маркер ours=0x70; ср. run_boot.py: «residuals {0x008E18 ours=0xa7, 0x00F100 ours=0x70}»).

## 6. Hash-чек (icv / image_auth_decrypt)

- STOCK: 2 icv-чека: class=1 регион 0xFFFEF0000/0x1000 PSS=**True**; class=0 регион 0xFFE2E0000/0x1C01DC8 PSS=**True** (fw sha256 eb4d76c4...).
- PAYLOAD: **0 icv-событий** — интерпретатор ни разу не достигает точки `image_auth_decrypt` (pc=0x2E80): ROP-цепь рулит потоком мимо блока аутентификации; итоговый BooterLoad-статус при этом 0x0 (driver-visible PASS).

## 7. Прочее

- PTIMER-чтения (0xB00) — чистый тайминг, не различие.
- Порядок BAR R/W в пределах окон одинаков; отсутствуют структурные разветвления помимо перечисленных.

---

## Вывод (driver-visible differences, полный список)

1. **Финальная DMEM идентична** — payload-вариант не искажает handoff-состояние; sig-банд = чистый транспорт.
2. Устойчивые BAR-различия только три:
   - PAYLOAD НЕ делает routed write-record battery записи (0x18E18/0x8E18/0x8E08, val 0xA7);
   - 0xF100 halt-residual: 0x00 (STOCK) vs 0x70 (PAYLOAD, ours-маркер);
   - PAYLOAD дополнительно пишет AON 0x1180F8 bit24 (booter-load handoff).
3. Bypass-поведение: chain уводит поток мимо auth-decrypt — верификации НЕ исполняется, статус 0x0.
4. Практическое: разделить варианты по состоянию можно только по halt-residuals (0xF100/0x8E18) и AON 0x1180F8 — вне этого, состояния неразличимы.
