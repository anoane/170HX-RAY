# R32x-I — БИНАРНЫЙ скан booter: сигнатуры mpopaddret / mpop
## (misaligned decode, метод stack-eater находки)

Образ: `booter_ga100_current.decrypted.bin` (34304 B). Каждый байтовый
офсет декодируется валидированной грамматикой FB (fuc5_interp.py):
`fb <b1>`: sel = b1&0xf, rn = b1>>4; imm8/imm16 по селектору.

## Сводка

| Метрика | Значение |
|---|---|
| выровненных хитов (офсет = граница инструкции envydis) | 96 |
| **misaligned хитов (mid-instruction)** | **14** |
| max pop-регистр: выровненные | $r8 |
| **max pop-регистр: misaligned** | **$r15** |
| misaligned хитов с pop выше $r8 | **8** |

## Различные misaligned формы

| Форма | Хитов |
|---|---|
| `mpopaddret $r11 -0x31` | 2 |
| `mpopaddret $r0 -0x315a` | 1 |
| `mpopadd $r0 -0x50` | 1 |
| `mpop $r10` | 1 |
| `mpopret $r15` | 1 |
| `mpopret $r7` | 1 |
| `mpop $r9` | 1 |
| `mpopaddret $r11 -0x21` | 1 |
| `mpopadd $r15 0x8` | 1 |
| `mpopadd $r11 0x3eea` | 1 |
| `mpopadd $r1 -0x6c` | 1 |
| `mpopaddret $r0 -0x1344` | 1 |
| `mpop $r8` | 1 |

## !!! MISALIGNED POP-ФОРМЫ ВЫШЕ АЛИГНОВСКОГО ПОТОЛКА !!!

Это КАНДИДАТЫ для стейджинга выше r0-r8 (прямой транспорт r10-r13):

| Форма | 4*(N+1)+imm | pc | Байты | Контекст (±8 B) |
|---|---|---|---|---|
| `mpopadd $r11 0x3eea` | 0x03f1a | 0x07750 | `fb b2 ea 3e` | `1c bb ec 02 bb fd 03 b2 fb b2 ea 3e 5b 77 00 bd a4 bd b4 fe` |

## Все misaligned хиты

| pc | Форма | 4*(N+1)+imm | Байты | Контекст (±8 B) |
|---|---|---|---|---|
| 0x0176a | `mpopaddret $r0 -0x315a` | 0xffceaa | `fb 03 a6 ce` | `13 b4 f0 14 bb ea 02 bb fb 03 a6 ce f5 1b 2f 01 a6 df f5 1b` |
| 0x01902 | `mpopadd $r0 -0x50` | 0xffffb4 | `fb 04 b0` | `b5 08 fd b9 05 09 01 b5 fb 04 b0 91 00 3d b4 4d 00 01 bd` |
| 0x0302b | `mpop $r10` | 0x0002c | `fb a0` | `ff 4c b5 f9 01 09 02 b2 fb a0 f9 8a 30 05 00 7e 02 62` |
| 0x030d0 | `mpopret $r15` | 0x00040 | `fb f1` | `ec ff bd f4 bc ea e0 bc fb f1 95 f9 08 8d 00 05 00 b6` |
| 0x03249 | `mpopret $r7` | 0x00020 | `fb 71` | `f4 fe 49 01 bc ea 60 bc fb 71 90 99 94 20 94 35 92 01` |
| 0x0357e | `mpop $r9` | 0x00028 | `fb 90` | `88 35 00 8b 00 58 00 bc fb 90 3f 99 3c 39 f9 90 ff 01` |
| 0x04cf1 | `mpopaddret $r11 -0x31` | 0xffffff | `fb b5 cf` | `61 b5 cf 0f df f5 60 b1 fb b5 cf 10 df 08 f5 58 fb b5 cf` |
| 0x04cf9 | `mpopaddret $r11 -0x31` | 0xffffff | `fb b5 cf` | `fb b5 cf 10 df 08 f5 58 fb b5 cf 11 df 64 dc e6 27 b5 cf` |
| 0x05257 | `mpopaddret $r11 -0x21` | 0x0000f | `fb b5 df` | `ee b5 df 50 df c1 1f d5 fb b5 df 51 df d9 97 a4 89 b5 df` |
| 0x0650b | `mpopadd $r15 0x8` | 0x00048 | `fb f4 08` | `5c 3c a9 f9 90 ff 01 a6 fb f4 08 f2 3f 1f 18 19 01 18 1e` |
| 0x07750 | `mpopadd $r11 0x3eea` | 0x03f1a | `fb b2 ea 3e` | `1c bb ec 02 bb fd 03 b2 fb b2 ea 3e 5b 77 00 bd a4 bd b4 fe` |
| 0x078ec | `mpopadd $r1 -0x6c` | 0xffff9c | `fb 14 94` | `e2 bc 1f f3 95 e9 0c 94 fb 14 94 ea 14 ff 9b b5 92 ae 01` |
| 0x07934 | `mpopaddret $r0 -0x1344` | 0xffecc0 | `fb 03 bc ec` | `14 ff 9d d5 bb ea 02 bb fb 03 bc ec e0 bc fd f1 a6 f4 f4 0c` |
| 0x080ee | `mpop $r8` | 0x00024 | `fb 80` | `00 b3 04 00 0a b2 a0 3e fb 80 00 0f ff fe 49 01 90 99` |

## Выровненные хиты (справочно, есть в r32x_mpop_scans.md)

| pc | Форма | 4*(N+1)+imm |
|---|---|---|
| 0x005ff | `mpopaddret $r6 0x4` | 0x00020 |
| 0x0071a | `mpopaddret $r8 0x8` | 0x0002c |
| 0x007d9 | `mpopaddret $r6 0x4` | 0x00020 |
| 0x008fe | `mpopaddret $r4 0x8` | 0x0001c |
| 0x009d7 | `mpopaddret $r2 0x8` | 0x00014 |
| 0x00a9e | `mpopaddret $r4 0x4` | 0x00018 |
| 0x00b25 | `mpopaddret $r2 0x8` | 0x00014 |
| 0x00b99 | `mpopaddret $r3 0x4` | 0x00014 |
| 0x00bc6 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x00c79 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x00cc8 | `mpopaddret $r3 0x4` | 0x00014 |
| 0x00d63 | `mpopaddret $r5 0x8` | 0x00020 |
| 0x00e49 | `mpopaddret $r5 0xc` | 0x00024 |
| 0x00ef0 | `mpopaddret $r2 0x4` | 0x00010 |
| 0x00f36 | `mpopaddret $r3 0xc` | 0x0001c |
| 0x00f88 | `mpopaddret $r2 0x4` | 0x00010 |
| 0x01061 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x010ff | `mpopaddret $r3 0x4` | 0x00014 |
| 0x01218 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x012e7 | `mpopaddret $r2 0x4` | 0x00010 |
| 0x013a4 | `mpopaddret $r3 0x4` | 0x00014 |
| 0x01443 | `mpopaddret $r1 0x8` | 0x00010 |
| 0x01547 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x018be | `mpop $r8` | 0x00024 |
| 0x0192f | `mpopaddret $r1 0x4` | 0x0000c |
| 0x01b41 | `mpopaddret $r5 0x4` | 0x0001c |
| 0x01ba0 | `mpopaddret $r0 0x8` | 0x0000c |
| 0x01c0b | `mpopaddret $r0 0x8` | 0x0000c |
| 0x01c72 | `mpopaddret $r1 0x8` | 0x00010 |
| 0x01cde | `mpopaddret $r0 0x8` | 0x0000c |
| 0x01d0c | `mpopaddret $r1 0x4` | 0x0000c |
| 0x01d38 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x01d9f | `mpopaddret $r0 0x4` | 0x00008 |
| 0x01e06 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x01fca | `mpopaddret $r2 0x4` | 0x00010 |
| 0x0202d | `mpopaddret $r0 0x4` | 0x00008 |
| 0x02089 | `mpopaddret $r0 0x4` | 0x00008 |
| 0x021f1 | `mpopaddret $r3 0x4` | 0x00014 |
| 0x022b7 | `mpopaddret $r8 0xc` | 0x00030 |
| 0x028a9 | `mpopaddret $r6 0xc` | 0x00028 |
| 0x0291b | `mpopaddret $r0 0x4` | 0x00008 |
| 0x029b5 | `mpopaddret $r5 0x4` | 0x0001c |
| 0x02a62 | `mpopaddret $r4 0x4` | 0x00018 |
| 0x02b78 | `mpopaddret $r2 0x4c` | 0x00058 |
| 0x02e7d | `mpopaddret $r2 0x8` | 0x00014 |
| 0x03743 | `mpopaddret $r8 0x80` | 0x000a4 |
| 0x038c3 | `mpopaddret $r7 0xc` | 0x0002c |
| 0x03934 | `mpopaddret $r2 0xc` | 0x00018 |
| 0x03997 | `mpopaddret $r0 0x4` | 0x00008 |
| 0x03b53 | `mpopaddret $r4 0x84` | 0x00098 |
| 0x03c8c | `mpopaddret $r8 0x24` | 0x00048 |
| 0x04484 | `mpopaddret $r8 0x88` | 0x000ac |
| 0x044fb | `mpopaddret $r1 0x4` | 0x0000c |
| 0x04548 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x0456f | `mpopaddret $r1 0x4` | 0x0000c |
| 0x04674 | `mpopaddret $r6 0x4` | 0x00020 |
| 0x04765 | `mpopaddret $r4 0x8` | 0x0001c |
| 0x05624 | `mpopaddret $r3 0x8` | 0x00018 |
| 0x056e9 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x0578e | `mpopaddret $r3 0x4` | 0x00014 |
| 0x05856 | `mpopaddret $r0 0x8` | 0x0000c |
| 0x059c1 | `mpopaddret $r3 0x4` | 0x00014 |
| 0x05a8a | `mpopaddret $r3 0x4` | 0x00014 |
| 0x05ac0 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x05ccb | `mpopaddret $r8 0x1c` | 0x00040 |
| 0x060c5 | `mpopaddret $r6 0x4` | 0x00020 |
| 0x0610a | `mpopaddret $r2 0x4` | 0x00010 |
| 0x06158 | `mpopaddret $r0 0x4` | 0x00008 |
| 0x061a7 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x061ff | `mpopaddret $r0 0x4` | 0x00008 |
| 0x06306 | `mpopaddret $r3 0x8` | 0x00018 |
| 0x06399 | `mpopaddret $r3 0x4` | 0x00014 |
| 0x065e7 | `mpopaddret $r8 0x88` | 0x000ac |
| 0x06659 | `mpopaddret $r0 0x4` | 0x00008 |
| 0x0680e | `mpopaddret $r3 0x5c` | 0x0006c |
| 0x0683c | `mpopaddret $r1 0x4` | 0x0000c |
| 0x068ea | `mpopaddret $r1 0x10` | 0x00018 |
| 0x0692c | `mpopaddret $r1 0x4` | 0x0000c |
| 0x076eb | `mpopaddret $r0 0x4` | 0x00008 |
| 0x07772 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x0787e | `mpopaddret $r8 0x10` | 0x00034 |
| 0x07977 | `mpopaddret $r7 0xc` | 0x0002c |
| 0x07a61 | `mpopaddret $r5 0x4` | 0x0001c |
| 0x07c62 | `mpopaddret $r4 0x10` | 0x00024 |
| 0x07dd6 | `mpopaddret $r2 0x1c` | 0x00028 |
| 0x08134 | `mpopaddret $r0 0x10` | 0x00014 |
| 0x08173 | `mpopaddret $r0 0x4` | 0x00008 |
| 0x081bf | `mpopaddret $r4 0x4` | 0x00018 |
| 0x08221 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x08304 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x0835a | `mpopaddret $r2 0x4` | 0x00010 |
| 0x08411 | `mpopaddret $r1 0x4` | 0x0000c |
| 0x084cd | `mpopaddret $r7 0x4` | 0x00024 |
| 0x0854e | `mpopaddret $r0 0x4` | 0x00008 |
| 0x085ce | `mpopaddret $r5 0x8` | 0x00020 |
| 0x0864c | `mpopaddret $r5 0x8` | 0x00020 |

Скан-скрипт: `tmp/r32x_emu/binary_mpop_scan.py`.
