# R32x — wprmeta и pre-booter структуры kernel-RM (исходники open-gpu-kernel-modules 610.57.04)

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


**Тип документа:** исследовательский отчёт (read-only анализ исходников).
**База исходников:** `D:\Work\gpu_a100\open-gpu-kernel-modules-610.57.04` (все пути ниже относительно `src/nvidia`, если не указано иное; рядом используются файлы из `research/artifacts/session13/`).
**Цель:** полная инвентаризация структур, которые kernel-RM (CPU-RM) строит и заполняет ДО запуска booter на GA100 (CMP 170HX, GSP-контейнер gsp_tu10x.bin, WPR meta geometry D, fbSize=0x1000000000).

**Ключевая оговорка по HAL.** GA100 в этом драйвере наследует почти всё из TU102-HAL; собственный GA100-HAL минимален (fuse/debug). Подтверждение привязок:
- `kgspPopulateWprMeta` → `kgspPopulateWprMeta_TU102` для `ChipHal: TU102|...|GA100|GA102|...|AD107` — `generated/g_kernel_gsp_nvoc.c:1044-1047`;
- `kgspGetNonWprHeapSize` → `kgspGetNonWprHeapSize_ed6b8b` (тот же чип-набор) — `generated/g_kernel_gsp_nvoc.c:1065-1067`;
- `kgspExecuteHsFalcon` → `kgspExecuteHsFalcon_TU102` — `generated/g_kernel_gsp_nvoc.c:1536-1538`;
- `kgspGetFrtsSize` → `kgspGetFrtsSize_b2b553`, тело `return 0;` — `generated/g_kernel_gsp_nvoc.c:1352-1356`, `g_kernel_gsp_nvoc.h:1977-1979`;
- сам GA100-HAL: `src/kernel/gpu/gsp/arch/ampere/kernel_gsp_ga100.c:37-84` (только `kgspIsDebugModeEnabled_GA100`, `kgspReadUcodeFuseVersion_GA100`).

Важно: GA100 НЕ использует GA102-paths: falcon-HAL для GA100 — TU102 (`kgspExecuteHsFalcon_TU102`), т.е. booter заливается в SEC2 IMEM через CPU-порт (IMEMC/IMEMD), а не через собственный DMA-механизм falcon с PKC/BROM-параметрами (`kernel_gsp_falcon_ga102.c:154-165` — этот путь на GA100 не активен).

---

## 1. wprmeta: полный layout GspFwWprMeta

**Определение структуры:** `arch/nvalloc/common/inc/gsp/gsp_fw_wpr_meta.h:60-208` (тип `GspFwWprMeta`, ровно 256 байт; assert `ct_assert(sizeof(*pWprMeta) == 256);` — `src/kernel/gpu/gsp/arch/turing/kernel_gsp_tu102.c:772`).
**Заполнение (построение):** `kgspPopulateWprMeta_TU102` — `src/kernel/gpu/gsp/arch/turing/kernel_gsp_tu102.c:754-939`.
**Аллокация/мапинг memdesc:** `kgspAllocBootArgs_TU102` — `kernel_gsp_tu102.c:123-146` (`memdescCreate(0x1000, align 0x1000, ADDR_SYSMEM, CACHED)` :125-129; tag `NV_FB_ALLOC_RM_INTERNAL_OWNER_WPR_METADATA` :131; значение тега 18 — `generated/g_mem_desc_nvoc.h:438`).

Схема FB-раскладки (автокомментарий) — `gsp_fw_wpr_meta.h:29-59` и повтор `kernel_gsp_tu102.c:722-748`.

### 1.1 Таблица полей (офсет / размер / семантика / код-ссылка)

| # | Офсет | Размер | Поле | Семантика | Заполнение (файл:строка) |
|---|-------|--------|------|-----------|--------------------------|
| 0 | 0x00 | 8 | `magic` | = 0xdc3aae21371a60b3; маркер валидности блока; "BL to use for verification (Booter locked it in WPR2)" | gsp_fw_wpr_meta.h:64, 212; kernel_gsp_tu102.c:907 |
| 1 | 0x08 | 8 | `revision` | = 1; версия интерфейса Booter↔BL-Sequencer (ревокация при несовместимости) | gsp_fw_wpr_meta.h:69, 211; kernel_gsp_tu102.c:906 |
| 2 | 0x10 | 8 | `sysmemAddrOfRadix3Elf` | GPU-PA в SYSMEM, где лежит radix3-контейнер с GSP-RM ELF (то, что booter DMA-ит в FB @ `gspFwOffset`) | kernel_gsp_tu102.c:864-865 |
| 3 | 0x18 | 8 | `sizeOfRadix3Elf` | размер GSP-RM ELF-образа (= `pGspFw->imageSize`, секция `.fwimage` контейнера) | kernel_gsp_tu102.c:814 |
| 4 | 0x20 | 8 | `sysmemAddrOfBootloader` | GPU-PA boot-бинарника (SK+BL) в SYSMEM (booter DMA-ит в FB @ `bootBinOffset`) | kernel_gsp_tu102.c:868-869 |
| 5 | 0x28 | 8 | `sizeOfBootloader` | размер boot-бинарника (`gspRmBootUcodeSize`; в r31b = 0x1000) | kernel_gsp_tu102.c:823 |
| 6 | 0x30 | 8 | `bootloaderCodeOffset` | офсет кода внутри boot-бинарника для booter | kernel_gsp_tu102.c:872 (из `RM_RISCV_UCODE_DESC.monitorCodeOffset`, rmRiscvUcode.h:66) |
| 7 | 0x38 | 8 | `bootloaderDataOffset` | офсет данных внутри boot-бинарника | kernel_gsp_tu102.c:873 (из `monitorDataOffset`, rmRiscvUcode.h:61) |
| 8 | 0x40 | 8 | `bootloaderManifestOffset` | офсет манифеста (LibOS manifest) внутри boot-бинарника | kernel_gsp_tu102.c:874 (из `manifestOffset`, rmRiscvUcode.h:56) |
| 9 | 0x48 | 8 | union → `sysmemAddrOfSignature` | GPU-PA подписи GSP-RM (копия секции `.fwsignature_<chip>` в SYSMEM); второе прочтение: `gspFwHeapFreeListWprOffset` (resume) | kernel_gsp_tu102.c:878; gsp_fw_wpr_meta.h:85-104 |
| 10 | 0x50 | 8 | union → `sizeOfSignature` | размер подписи (r31b: 0xf800 = 63488 B — перезаполнено payload'ом; сток = sizeOfSignature memdesc) | kernel_gsp_tu102.c:879; r31b и booter_flow_map.md:156-159 |
| 11 | 0x58 | 8 | `gspFwRsvdStart` | начало резерва под GSP-FW (низ WPR2-структуры): = `nonWprHeapOffset` (GSP_CARVEOUT от конца FB) | kernel_gsp_tu102.c:861 |
| 12 | 0x60 | 8 | `nonWprHeapOffset` | офсет/PA начала non-WPR heap | kernel_gsp_tu102.c:859 |
| 13 | 0x68 | 8 | `nonWprHeapSize` | размер non-WPR heap = 1 MiB (GA100/TU10x-HAL) | kernel_gsp_tu102.c:837, 858; g_kernel_gsp_nvoc.h:1885-1887 |
| 14 | 0x70 | 8 | `gspFwWprStart` | PA начала WPR2 (= где лежит сам wprmeta в FB); 128K-aligned | kernel_gsp_tu102.c:855 |
| 15 | 0x78 | 8 | `gspFwHeapOffset` | PA начала WPR-heap GSP-RM; 1 MB-aligned | kernel_gsp_tu102.c:844 |
| 16 | 0x80 | 8 | `gspFwHeapSize` | размер WPR-heap (r31b: 0x6e00000 = 110 MiB) | kernel_gsp_tu102.c:845 |
| 17 | 0x88 | 8 | `gspFwOffset` | FB-офсет GSP-RM ELF ("BL to use to find ELF for jump"); размер = `sizeOfRadix3Elf` | kernel_gsp_tu102.c:830, 119-120 |
| 18 | 0x90 | 8 | `bootBinOffset` | FB-офсет boot-бинарника; размер = `sizeOfBootloader` | kernel_gsp_tu102.c:824, 122-123 |
| 19 | 0x98 | 8 | `frtsOffset` | FB-офсет FRTS-данных | kernel_gsp_tu102.c:820 |
| 20 | 0xA0 | 8 | `frtsSize` | размер FRTS; на GA100 = 0 (автокомментарий "frtsSize is 0 on GA100") | kernel_gsp_tu102.c:819; g_kernel_gsp_nvoc.h:1977-1979 |
| 21 | 0xA8 | 8 | `gspFwWprEnd` | PA конца WPR2; 128K-aligned | kernel_gsp_tu102.c:817 |
| 22 | 0xB0 | 8 | `fbSize` | полный размер usable FB (r31b: 0x1000000000 = 64 GiB после GFW_BOOT; до него 0x200000000 = 8 GiB) | kernel_gsp_tu102.c:780 |
| 23 | 0xB8 | 8 | `vgaWorkspaceOffset` | FB-офсет VGA/VBIOS workspace | kernel_gsp_tu102.c:787-801 |
| 24 | 0xC0 | 8 | `vgaWorkspaceSize` | размер VGA workspace (= fbSize − vgaWorkspaceOffset; r31b 1 MiB) | kernel_gsp_tu102.c:802 |
| 25 | 0xC8 | 8 | `bootCount` | счётчик загрузок (BL инкрементит; booter не трогает; "Used to determine whether to load the firmware image") | kernel_gsp_tu102.c:904; boot_chain_verifier_topology.md (BL main.c:338-339) |
| 26 | 0xD0 | 8 | union → `partitionRpcAddr` | (partition-бут) PA shared RPC-памяти; альтернатива: `partitionRpcPadding[4]` | gsp_fw_wpr_meta.h:144-186 |
| 27 | 0xD8 | 2 | union → `partitionRpcRequestOffset` | офсет request внутри partitionRpcAddr | gsp_fw_wpr_meta.h:159 |
| 28 | 0xDA | 2 | union → `partitionRpcReplyOffset` | офсет reply | gsp_fw_wpr_meta.h:160 |
| 29 | 0xDC | 4 | union → `elfCodeOffset` | офсет code-секции ELF в контейнере | gsp_fw_wpr_meta.h:163 |
| 30 | 0xE0 | 4 | union → `elfDataOffset` | офсет data-секции | gsp_fw_wpr_meta.h:164 |
| 31 | 0xE4 | 4 | union → `elfCodeSize` | размер code-секции | gsp_fw_wpr_meta.h:165 |
| 32 | 0xE8 | 4 | union → `elfDataSize` | размер data-секции | gsp_fw_wpr_meta.h:166 |
| 33 | 0xEC | 4 | union → `lsUcodeVersion` | версия LS-ucode (проверка ревокации на resume) | gsp_fw_wpr_meta.h:169 |
| 34 | 0xF0 | 1 | `gspFwHeapVfPartitionCount` | число VF-партиций с суб-heap (GA100: 0) | kernel_gsp_tu102.c:848 |
| 35 | 0xF1 | 1 | `flags` | битовые флаги GSP_FW_FLAGS_* (CLOCK_BOOST и т.п.) | kernel_gsp_tu102.c:909-912; gsp_fw_wpr_meta.h:235-240 |
| 36 | 0xF2 | 2 | `padding[2]` | паддинг (инициализируется 0) | kernel_gsp_tu102.c:146 (portMemSet всего блока) |
| 37 | 0xF4 | 4 | `pmuReservedSize` | резерв PMU-памяти; начинается от `gspFwWprEnd+frtsSize` (r31b: 0x100) | kernel_gsp_tu102.c:6584 (kpmuReservedMemorySizeGet → поле в margin-математике); r31b WPRQ[30] |
| 38 | 0xF8 | 8 | `verified` | 0 = unverified; 0xa0a0a0a0a0a0a0a0 = verified (пишет booter ПОСЛЕ успешной верификации) | gsp_fw_wpr_meta.h:207, 210; booter_load_tu10x.c:407-422 (по boot_chain_verifier_topology.md) |

Определение констант: `GSP_FW_WPR_META_VERIFIED/REVISION/MAGIC` — `gsp_fw_wpr_meta.h:210-212`.

### 1.2 Как выбираются значения для GA100 (fbSize 0x1000000000)

Вычисление идёт **сверху вниз** (от конца FB) — `kernel_gsp_tu102.c:782-861`:

1. **`fbSize`** ← `kmemsysGetUsableFbSize_HAL` (`kernel_gsp_tu102.c:780`). На CMP 170HX после GFW_BOOT usable FB = 0x1000000000 (64 GiB); **до** GFW_BOOT (холодная первая populate) = 0x200000000 (8 GiB) — расхождение видно в r31b (WPRQ0 vs WPRQ1) и объясняется тем, что usable FB зависит от GFW_BOOT-отчёта (комментарий `kernel_gsp.c:4813`).
2. **`vgaWorkspaceOffset/Size`**: если display поддержан — берётся `kdispGetVgaWorkspaceBase`; если результат < fbSize−sizeof(NV_PRAMIN), перезаписывается на `fbSize − 0x20000`; иначе `fbSize − sizeof(NV_PRAMIN)` (`kernel_gsp_tu102.c:787-801`).
3. **`vbiosReservedOffset`** = min(mmuLockLo, vgaWorkspaceOffset) — MMU-lock, заложенный VBIOS (`kernel_gsp_tu102.c:805-811`, `memmgrReadMmuLock_HAL`).
4. **`sizeOfRadix3Elf`** = `pGspFw->imageSize` (`kernel_gsp_tu102.c:814`).
5. **`gspFwWprEnd`** = `ALIGN_DOWN64(vbiosReservedOffset − kgspGetWprEndMargin(), WPR_ALIGNMENT)`; `WPR_ALIGNMENT = RM_PAGE_SIZE_128K` (`kernel_gsp_tu102.c:817`; `gsp_init_args.h:30`). Маржа: `kgspGetWprEndMargin_IMPL` (`kernel_gsp.c:6552-6608`) — 0 на нормальном буте; при ретраях растёт (см. §2).
6. **`frtsSize/Offset`**: `frtsSize = kgspGetFrtsSize` = 0 на GA100; `frtsOffset = gspFwWprEnd − frtsSize` (`kernel_gsp_tu102.c:819-820`).
7. **`sizeOfBootloader`** = `gspRmBootUcodeSize`; **`bootBinOffset`** = `ALIGN_DOWN64(frtsOffset − sizeOfBootloader, 0x1000)` (`kernel_gsp_tu102.c:823-824`).
8. **`gspFwOffset`** = `ALIGN_DOWN64(bootBinOffset − sizeOfRadix3Elf, 0x10000)` (`kernel_gsp_tu102.c:830`).
9. **Heap-математика** (`kernel_gsp_tu102.c:836-845`):
   - `nonWprHeapSize` = `ALIGN_UP64(kgspGetNonWprHeapSize(), 1MB)` = 1 MiB;
   - `wprMetaSize` = `ALIGN_UP64(256, 1MB)` = 1 MiB;
   - `postWprHeapSize` = `ALIGN_UP64(fbSize − gspFwOffset, 1MB)`;
   - `wprHeapSize` = `kgspGetFwHeapSize(pGpu, pKernelGsp, wprMetaSize+nonWprHeapSize, postWprHeapSize)`;
   - `gspFwHeapOffset` = `ALIGN_DOWN64(gspFwOffset − wprHeapSize, 1MB)`;
   - `gspFwHeapSize` = `ALIGN_DOWN64(gspFwOffset − gspFwHeapOffset, 1MB)`.
   Формула heap: `_kgspCalculateFwHeapSize` (`kernel_gsp.c:6457-6475`) = `osCarveout + fwHeapParamBaseSize + ALIGN_UP(GSP_FW_HEAP_PARAM_SIZE_PER_GB × GB, 1MB) + ALIGN_UP(GSP_FW_HEAP_PARAM_CLIENT_ALLOC_SIZE, 1MB)`, клампы min/max. Константы: `GSP_FW_HEAP_PARAM_SIZE_PER_GB = (96 << 10)` — `gsp_fw_heap.h:50`; `GSP_FW_HEAP_PARAM_CLIENT_ALLOC_SIZE = ((48 << 10) * 2048) = 96 MiB` — `gsp_fw_heap.h:70`; base TU10X = `8 MiB` — `gsp_fw_heap.h:41`. Для 64 GiB: 8 + 6 + 96 = **110 MiB = 0x6E00000** — точно совпадает с r31b WPRQ1[16]. Для 8 GiB (cold): 8 + 0.75 + 96 = 104.75 → align → **105 MiB = 0x6900000** — совпадает с WPRQ0[16].
10. **`gspFwWprStart`** = `gspFwHeapOffset − wprMetaSize` (`kernel_gsp_tu102.c:855`); **`nonWprHeapOffset`** = `gspFwWprStart − nonWprHeapSize` (:859); **`gspFwRsvdStart`** = `nonWprHeapOffset` (:861).
11. **Sysmem-адреса** (`kernel_gsp_tu102.c:863-880`): `sysmemAddrOfRadix3Elf` ← `pGspUCodeRadix3Descriptor`; `sysmemAddrOfBootloader` ← `pGspRmBootUcodeMemdesc`; code/data/manifest-offsets ← `pRiscvDesc` (`RM_RISCV_UCODE_DESC`); `sysmemAddrOfSignature/sizeOfSignature` ← `pSignatureMemdesc`.
12. **Финал** (`kernel_gsp_tu102.c:904-912`): `bootCount=0`, `verified=0`, `revision=GSP_FW_WPR_META_REVISION`, `magic=GSP_FW_WPR_META_MAGIC`; при `bBootGspRmWithBoostClocks` — `flags |= GSP_FW_FLAGS_CLOCK_BOOST`. Ветвь boost отключается реестром и специфично для `PCIDeviceID 0x20BB10DE / PCISubDeviceID 0x14A110DE` (`kernel_gsp_tu102.c:892-902` — это другой адаптер, не CMP 0x20c2).

### 1.3 Проверка формулы против фактических данных r31b (WPRQ1, geometry D)

Входы (r31b): fbSize=0x1000000000, sizeOfRadix3Elf=0x1C01DC8, sizeOfBootloader=0x1000, nonWprHeap=1MiB, wprMeta=1MiB, heapSize=0x6E00000, vgaWorkspaceOffset=0x0FFFF00000.

| Величина | Расчёт по коду | Наблюдение r31b | Совпадение |
|---|---|---|---|
| bootBinOffset | 0x0FFFF00000−0x1000 = 0x0FFFEFF000 | [18] 0x0FFFEFF000 | да |
| gspFwOffset | ALIGN_DOWN(0x0FFFEFF000−0x1C01DC8=0x0FFE2D238? → расчёт: 0x0FFE2F0000) | [17] 0x0FFE2F0000 | да |
| gspFwHeapOffset | ALIGN_DOWN(0x0FFE2F0000−0x6E00000=0x0FF74F0000, 1M) = 0x0FF7400000 | [15] 0x0FF7400000 | да |
| gspFwHeapSize | ALIGN_DOWN(0x0FFE2F0000−0x0FF7400000=0x6EF0000, 1M) = 0x6E00000 | [16] 0x6E00000 | да |
| gspFwWprStart | 0x0FF7400000−0x100000 = 0x0FF7300000 | [14] 0x0FF7300000 | да |
| nonWprHeapOffset = gspFwRsvdStart | 0x0FF7300000−0x100000 = 0x0FF7200000 | [11][12] 0x0FF7200000 | да |
| frtsOffset = gspFwWprEnd | 0x0FFFF00000 | [19][21] 0x0FFFF00000 | да |
| vgaWorkspaceSize | 1 MiB | [24] 0x100000 | да |
| pmuReservedSize | 0x100 | [30] 0x00000100 | да |
| verified | 0 | [31] 0 | да |

**Вывод:** стоковая формула `kgspPopulateWprMeta_TU102` полностью воспроизводит фактические 256 байт wprmeta из r31b (WPRQ1). Отличие только в [10] sizeOfSignature: сток кладёт `pGspFw->signatureSize` (копия 4 KiB-секции .fwsignature = 0x1000), а в r31b там 0xF800 (63488) — след перезаполнения memdesc payload'ом cmpunlocker (см. §6/§7; booter затем DMA-ит sizeOfSignature байт с sysmemAddrOfSignature — booter_flow_map.md:156-159).

---

## 2. Геометрии A/B/C/D/COLD — что есть что

**Источник карты:** `research/artifacts/session13/parse_r78.ps1:8-14` — геометрия это **значение wprEnd** из строки `WPR meta updated fbSize=... wprStart=... wprEnd=... heapOffset=... heapSize=...`:

| Метка | wprEnd (staged meta) | wprStart | fbSize | Примечание (parse_r78.ps1:158-166) |
|---|---|---|---|---|
| **D** | 0x0000000FFFF00000 | 0x0000000FF7300000 | 0x1000000000 | высшая позиция; attempt 1 каждого цикла |
| **A** | 0x0000000FF7200000 | 0x0000000FEE600000 | 0x1000000000 | attempt 2 |
| **B** | 0x0000000FEE500000 | 0x0000000FE5900000 | 0x1000000000 | attempt 3 |
| **C** | 0x0000000FE5800000 | 0x0000000FDCC00000 | 0x1000000000 | attempt 4 (низшая) |
| **COLD** | 0x0000001FFF00000 | — | 0x200000000 | первая stage-print после холодного сброса: драйвер видит 8 GiB FB; её post-booter "updated"-строка = D c fbSize=0x1000000000 |

**Соотнесение с исходниками:**
- В исходниках **НЕТ** букв A/B/C/D — это эмпирические ярлыки 4 попыток в цикле. Порядок D→A→B→C — это сдвиг окна WPR вниз на 0x8D00000 (141 MiB) за попытку (parse_r78.ps1:164-165, slide_note; подтверждено: 0x0FF7300000−0x0FEE600000 = 0x8D00000).
- Механизм сдвига в коде: механизм retry — `kernel_gsp.c:5089-5119` (do/while по `bRetry`, счётчик `bootAttempts`, рег-ключ `NV_REG_STR_RM_GSP_BOOT_INITIAL_SHIFT`) и расчёт маржи `kgspGetWprEndMargin_IMPL` (`kernel_gsp.c:6552-6608`): при `bootAttempts > 0` маржа умножается — `wprEndMargin *= pKernelGsp->bootAttempts` (`kernel_gsp.c:6592-6593`) — и добавляется к `gspFwWprEnd` (`kernel_gsp_tu102.c:817`), т.е. WPR-окно смещается вниз. Значение 141 MiB ≈ 140 MiB carveout (нижняя граница pre-scrubbed области, `kgspGetPrescrubbedTopFbSize`/`GSP_CARVEOUT`-семантика `gsp_fw_wpr_meta.h:58`) + 1 MiB heap-offset-шаг.
- **COLD** = первая populate после reset: `kmemsysGetUsableFbSize_HAL` возвращает 8 GiB, потому что GFW_BOOT ещё не сообщил реальный размер FB (см. комментарий `kernel_gsp.c:4813` "requires knowing FB size on dGPU, which depends on GFW_BOOT"); после первого booter-прохода WPR-геометрия перерассчитывается уже на 64 GiB (geometry D).
- Значения wprStart/heapSize/heapOffset стейджа — прямые результаты `kgspPopulateWprMeta` (§1.2); "updated"-строка = wprmeta, который фактически читает LibOS INIT через initArgs/WPRM-эньтри (booter_flow_map.md:71-76: валидация wprMeta @D[0x600], сверка wprMeta+0x70/0x74 == WPR base, +0xA8/0xAC == base+0x20000).

---

## 3. Инвентаризация pre-booter структур по стадиям

Полная цепочка в kernel-исходниках: **RmInitAdapter → kgspInitRm (BooterAlloc) → _kgspBootGspRm (populate) → kgspBootstrap (BooterLoad) → handoff (BooterBoot)**. Файлы: `src/nvidia/src/kernel/gpu/gsp/kernel_gsp.c`, `.../gsp/kernel_gsp_booter.c`, `.../gsp/arch/turing/kernel_gsp_booter_tu102.c`, `.../arch/turing/kernel_gsp_tu102.c`, `.../arch/turing/kernel_gsp_falcon_tu102.c`, `.../arch/turing/kernel_gsp_vbios_tu102.c`, `.../arch/turing/kernel_gsp_frts_tu102.c`; `src/nvidia/arch/nvalloc/unix/src/osinit.c`.

### 3.1 Стадия 0 — fetch прошивки (RmInitAdapter, osinit.c)

| Структура | Определение | Код |
|---|---|---|
| `GSP_FIRMWARE` | `generated/g_kernel_gsp_nvoc.h:250-262` — `pBuf/size/pImageData/imageSize/pSignatureData/signatureSize/pLogElf/logElfSize/pUcodesBin/ucodesBinSize` | заполняется: `osinit.c:1880-1954` (`RmFetchGspRmImages` → `nv_get_firmware(NV_FIRMWARE_TYPE_GSP, chipFamily, &pGspFw->pBuf, &pGspFw->size)` :1899-1902); имя файла: `kernel-open/common/inc/nv-firmware.h:124,149` — `"gsp_tu10x"` |
| вызов kgspInitRm | — | `osinit.c` (RmInitAdapter) → `kgspInitRm_IMPL` `kernel_gsp.c:4877-5130` (валидация `pGspFw->pBuf` :4893-4897) |

### 3.2 Стадия 1 — BooterAlloc (`kgspInitRm_IMPL`, kernel_gsp.c:4877-5130)

**A) VBIOS→FWSEC** (`kernel_gsp.c:4907-4959`): `kgspExtractVbiosFromRom_HAL` (:4922) → `kgspParseFwsecUcodeFromVbiosImg` (:4929) → `pKernelGsp->pFwsecUcode` (структуры FWSEC-парсинга — `arch/turing/kernel_gsp_vbios_tu102.c`; `FALCON_APPLICATION_INTERFACE_*` — `kernel_gsp_frts_tu102.c:64-99`).

**B) Booter Load/Unload ucode** (`kernel_gsp.c:4961-5000`, комментарий :4962-4968):
- `kgspAllocateBooterLoadUcodeImage_IMPL` — `kernel_gsp_booter.c:431-447`; Unload — `kernel_gsp_booter.c:449-465`. Обе идут через `s_allocateUcodeFromBinArchive` (`kernel_gsp_booter.c:172-429`) из BINDATA-архивов `kgspGetBinArchiveBooterLoadUcode_HAL` (сгенерированы: `generated/g_bindata_kgspGetBinArchiveBooterLoadUcode_GA102.c`, `_TU102.c` — это и есть "binarize"-результат: ucodes, упакованные утилитой binarize в bindata-секции).
- Структуры: header {osCodeOffset, osCodeSize, osDataOffset, osDataSize, numApps, appCodeOffset, appCodeSize, appDataOffset, appDataSize} — `kernel_gsp_booter.c:184-194`; patchMeta {fuseVer, engineId, ucodeId} — :196-200; patchLoc/patchSig — :202-204; numSigs/signaturesTotalSize — :205-206.
- Подписи booter-ucode патчатся по fuse-версии: `s_patchBooterUcodeSignature` (`kernel_gsp_booter.c:131-170`; выбор `sigIndex = numSigs-1-fuseVer` :165; `ksec2ReadUcodeFuseVersion_HAL` :156).
- **GA100-вариант**: `staticCast(pKernelGsp, KernelFalcon)->bBootFromHs == NV_FALSE` (`kernel_sec2_ga100.c:49`) → ветка `KGSP_FLCN_UCODE_BOOT_DIRECT` (`kernel_gsp_booter.c:375-411`): весь образ копируется в host-память `pUcode->pImage = portMemAllocNonPaged(size)` (:390-403); поля: `imemNsPa/osCodeOffset`, `imemNsSize`, `imemSecPa/appCodeOffset`, `imemSecSize`, `dataOffset`, `dmemPa=0`, `dmemSize/osDataSize` (:381-388). (GA102-вариант `BOOT_FROM_HS` с memdesc+PKC-параметрами — `kernel_gsp_booter.c:310-372` — на GA100 не активен.)

**C) Boot binary (SK+BL)**: `kgspPrepareBootBinaryImage` (`kernel_gsp.c:5003`, тело :5561-5634): bindata-образ `g_gsp_ga100_riscv_image.bin` (пара falcon-BL+ELF; `kgspGetGspRmBootUcodeStorage_HAL` :5582) → `memdescCreate(bufSizeAligned=ALIGN_UP(size,0x1000), RM_PAGE_SIZE, SYSMEM, CACHED)` (:5586-5600, тег UNNAMED_TAG_15) → копия образа (:5617-5621) → `pGspRmBootUcodeMemdesc`, `gspRmBootUcodeSize`, дескриптор `pGspRmBootUcodeDesc` = `RM_RISCV_UCODE_DESC` (:5624-5627). Определение `RM_RISCV_UCODE_DESC`: `arch/nvalloc/common/inc/rmRiscvUcode.h:36-93` (19×NvU32).

**D) GSP-RM ELF→radix3 (то, что DMA-ится)**: `_kgspPrepareGspRmBinaryImage` (`kernel_gsp.c:5011`, тело :5827-5927):
1. Проверка версии контейнера: `_kgspFwContainerVerifyVersion` (`kernel_gsp.c:5719-5774`) — секция `.fwversion` (`GSP_VERSION_SECTION_NAME`, define `generated/g_kernel_gsp_nvoc.h:273`) должна быть = `NV_VERSION_STRING` ("610.57.04");
2. `.fwimage` → `pGspFw->pImageData/imageSize` (`kernel_gsp.c:5866-5872`; define `GSP_IMAGE_SECTION_NAME` :274);
3. Имя signature-секции: `_kgspGetSectionNameForPrefix` (`kernel_gsp.c:5780-5825`) — `".fwsignature_" + chipFamilyName` (префикс `GSP_SIGNATURE_SECTION_NAME_PREFIX` — `g_kernel_gsp_nvoc.h:276`; для GA100 → `.fwsignature_ga100`); выбор чипа: `nv_firmware_get_chip_family(gpuGetChipArch, gpuGetChipImpl)` (:5802-5803);
4. `.fwsignature_ga100` → `pGspFw->pSignatureData/signatureSize` (:5879-5885) → `_kgspCreateSignatureMemdesc` (`kernel_gsp.c:5665-5713`): `memdescCreate(ALIGN_UP(signatureSize, 256), 256, SYSMEM, CACHED)`; комментарий `// NOTE: align to 256 because that's the alignment needed for Booter DMA` (:5682); содержимое копируется в memdesc (:5697-5698);
5. `kgspCreateRadix3(..., NULL, pImageData, imageSize)` (:5891-5893) → `pGspUCodeRadix3Descriptor`;
6. (опц.) `pUcodesBin` → `pExternalBindata` (:5895-5902); build-id `.note.gnu.build-id` → `pBuildIdSection` (:5904-5924).

**Разбор ELF-контейнера** — `_kgspFwContainerGetSection` (`kernel_gsp.c:6097-6193`): проверка magic 0x464C457F (:6136), ELFCLASS64 (:6140), little-endian (:6138), `shentsize == sizeof(LibosElf64SectionHeader)` (:6143), таблица имён секций через shstrndx (:6150-6154), итерация shnum хедеров назад (:6159-6190) → `ppSectionData`/`pSectionSize`. Это весь "RL/ELF-разбор контейнера" в CPU-RM: **символа/функции "binarize" в kernel-RM НЕТ** (поиск по `binarize|Binarize` по `src/nvidia` — 0 совпадений; есть только generated bindata, см. выше).

**Построение radix3** — `kgspCreateRadix3_IMPL` (`kernel_gsp.c:5929-6095`): 4-уровневая таблица (`entriesLog2 = LIBOS_MEMORY_REGION_RADIX_PAGE_LOG2 − 3` :5940; рабочий массив `radix3[4] {nPages, offset}` :5952-5957); `ptSize` = страницы PDE/PTE (:5989); `allocSize = ptSize + data` (:5990-5997); `memdescCreate(noncontiguous, SYSMEM, CACHED, KERNEL_MODE)` c `RM_PAGE_SIZE_HUGE` (:6004-6013, откат на обычные страницы при отказе :6016-6023); заполнение PDE-уровней через `memdescGetPhysAddrs` (:6045-6053); данные копируются в хвост буфера по `dataOffset = radix3[3].offset` (:6055-6068); PTE-уровень для данных (:6070-6075); unmapping (:6081-6082). GPU-PA этого memdesc = `wprMeta.sysmemAddrOfRadix3Elf`.

**E) Boot args / scratch страницы**: `kgspAllocBootArgs_TU102` (`kernel_gsp_tu102.c:106-234`):
- `pWprMetaDescriptor` — 0x1000/0x1000 SYSMEM CACHED (:124-129) → `pKernelGsp->pWprMeta` (CPU-мапинг) :143;
- `pLibosInitArgumentsDescriptor` — `LIBOS_MEMORY_REGION_INIT_ARGUMENTS_MAX` SYSMEM UNCACHED (:151-158) → `pLibosInitArgumentsCached` = `LibosMemoryRegionInitArgument[]` :172;
- `pGspArgumentsDescriptor` — 0x1000/0x1000 SYSMEM CACHED (:180-185) → `pGspArgumentsCached` = `GSP_ARGUMENTS_CACHED` :199 (assert `sizeof(GSP_ARGUMENTS_CACHED) <= 0x1000` :178);
- (zero-FB) `pSysmemHeapDescriptor` (:204-227).
- `GSP_ARGUMENTS_CACHED` — `gsp_init_args.h:53-83`; заполнение `kgspPopulateGspRmInitArgs_IMPL` (`kernel_gsp.c:5468-5553`): messageQueueInitArguments (PA колл-лекции очередей, смещения cmd/stat, размеры элементов), srInitArguments, gpuInstance, bDmemStack (рег-ключ `NV_REG_STR_RM_GSP_STACK_PLACEMENT` :5497-5503), profilerArgs, sysmemHeapArgs, rmStateMonitorBufferArgs (:5539-5546), bindataArgs (:5548-5552).
- Libos init args: `kgspSetupLibosInitArgs_IMPL` (`kernel_gsp.c:6198-6232`) — LOGINIT-логи тасков первыми, затем `RMARGS` (id `_kgspGenerateInitArgId("RMARGS")` :6226, PA = pGspArgumentsDescriptor).

**F) WPR-meta populate** — происходит позже, из `_kgspBootGspRm` (`kernel_gsp.c:4814`, тело :4795-4865): check WPR2-down (:4805-4811) → `kgspPopulateWprMeta_HAL` (:4814) → `_kgspPrepareScrubberImageIfNeeded` (:4818) → `kgspPrepareForBootstrap_HAL` (:4822) → retry-флаги `GSP_FW_FLAGS_SCAN_RECOVERY_MARGIN` (:4829-4837) → `kgspBootstrap_HAL` (:4840).

### 3.3 Стадия 2 — BooterLoad (`kgspBootstrap_TU102`, kernel_gsp_tu102.c:521-619)

1. Scrubber при необходимости (:532-537);
2. Нормальный бут (:543-563): FWSEC-FRTS при `kgspGetFrtsSize > 0` (GA100: пропуск, frtsSize=0) (:546-557); `kflcnResetIntoRiscv_HAL` GSP-процессора (:559) — RISC-V уходит в pre-reset до booter; `kgspProgramLibosBootArgsAddr_HAL` (:562) — MAILBOX0/1 ← PA LibosInitArguments (`kernel_gsp_tu102.c:391-403`);
3. `kgspExecuteBooterLoad_HAL` (:566-567) с аргументом `_kgspGetBooterLoadArgs` (`kernel_gsp_tu102.c:477-497`): NORMAL → PA **wprMeta** memdesc; SR_RESUME → PA pSRMetaDescriptor; GC6 → 0.
4. `kgspExecuteBooterLoad_TU102` (`kernel_gsp_booter_tu102.c:82-122`): `mailbox0 = NvU64_LO32(sysmemAddrOfData)`, `mailbox1 = NvU64_HI32(sysmemAddrOfData)` (:102-103) → reset SEC2 (:109) → `s_executeBooterUcode_TU102` (:111-114).
5. `s_executeBooterUcode_TU102` (`kernel_gsp_booter_tu102.c:33-79`): чтение/запись MAILBOX0/1 (:50-58), `kgspExecuteHsFalcon_HAL` (:60-62), проверка `mailbox0 != 0` → ошибка booter (:72-76) — это источник `Booter failed with non-zero error code: 0x31` в r31b.
6. `kgspExecuteHsFalcon_TU102` (`kernel_gsp_falcon_tu102.c:379-435`): выбор подготовки — `s_prepareHsFalconWithLoader` (generic BL, `RM_FLCN_BL_DMEM_DESC` + TRANSCFG-aperture; :321-361) или `s_prepareHsFalconDirect` (:159-202); запись MAILBOX0/1 (:417-420); `kflcnStartCpu_HAL` (:423); `kflcnWaitForHalt_HAL` (:426); чтение mailbox-результатов (:429-432).
7. `s_prepareHsFalconDirect` (`kernel_gsp_falcon_tu102.c:159-202`): `kflcnDisableCtxReq` (:171); `s_imemCopyTo_TU102` non-secure код @0 (:174-180); secure код после non-secure блока (:183-189); `s_dmemCopyTo_TU102` DMEM (:192-196); `BOOTVEC = 0` (:199). Порты: `NV_PFALCON_FALCON_IMEMC(0)=base+0x180` / `IMEMD(0)=base+0x184` / `IMEMT(0)=base+0x188` (таги блоков) / `DMEMC(0)=base+0x1C0` / `DMEMD(0)=base+0x1C4` (offsets — `private recovered source (location withheld)`).

После Booter Load: `kgspBootstrap_TU102` продолжается (:576-601): `kgspSendInitRpcs` (:578), `FALCON_OS ← pRiscvDesc->appVersion` (:587-588), проверка `kflcnIsRiscvActive/_kgspIsProcessorSuspended` (:592-595), `GspStatusQueueInit` (:609-612), `kgspWaitForRmInitDone` (:614). Роль booter ("BooterBoot" по факту внутри booter-ucode): верификация хэша fwimage, поднятие WPR2/sub-WPR, DMA boot+ELF+подписи в FB, запись `verified` + handoff-скретчей (boot_chain_verifier_topology.md:21-22, 33, 61-62).

### 3.4 Дополнительные структуры

| Структура | Откуда | Код |
|---|---|---|
| Suspend/Resume: `GspFwSRMeta` | заполняется `kgspPrepareSuspendResumeData_TU102` (`kernel_gsp_tu102.c:1227-1298`): `sizeOfSuspendResumeData = (frtsOffset+frtsSize) − (nonWprHeapOffset+nonWprHeapSize)` :1244-1245; `pSRMetaDescriptor` memdesc 256B :1260-1272 | `gsp_fw_wpr_meta.h` (SR-meta; отдельно в `gspFwSuspendResume*.h`) |
| `GspFwHeapFreeList` (resume) | union поверх signature-полей wprmeta | `gsp_fw_wpr_meta.h:98-104, 216-233` |
| Scrubber ucode | `kgspAllocateScrubberUcodeImage_IMPL` (SEC2 ucode, тот же механизм) | `kernel_gsp_booter.c:472-490` |
| Generic BL (SEC2) | `ksec2GetGenericBlUcode_HAL` | `kernel_gsp_falcon_tu102.c:283` |

### 3.5 ACR-регион, PLM-таблица, PPCIFCIE, DFDIX

- **ACR-регион**: как именованная CPU-RM структура **НЕ НАЙДЕНО**. Поиск: `kgspAcr|AcrAlloc|OBJACR` в `src/nvidia/src/kernel/gpu/gsp/` и `src/nvidia/inc` — 0 совпадений по GSP-пути; единственные релевантные упоминания ACR — комментарии о Hopper+ ("ACR does not write computed bounds back into Kernel struct" — `kernel_gsp.c:6582-6583`) и "prepares ACR regions inside the GSP-RM binary" в артефактах. Вывод: на GA100 ACR-объекты живут внутри GSP-RM-бинарника/booter, а не в структурах CPU-RM.
- **PLM-таблица**: как структура драйвера **НЕ НАЙДЕНО**. Grep `PLM` по `src/nvidia/src/kernel` — единственное совпадение в GSP-коде: комментарий "// (to avoid PLM collisions)" (`kernel_gsp.c:5036`). PLM-записи (12-44) существуют в payload cmpunlocker (внутри `.fwsignature_ga100` memdesc) и в контексте booter (байт PLM @ctx 0x530+4, `fuse_rev_check`, `wpr_desc_validate` — `handoff/tools/booter/booter_flow_map.md:130-137, 412, 442-459`), а также как SEC2_DEBUG-инструментация модифицированного дерева (`research/d1_tree/`, строки `SEC2_DEBUG: PLM[i] ...` в r31b). В самой структуре `GspFwWprMeta` PLM-полей нет.
- **PPCIFCIE / DFDIX**: **НЕ НАЙДЕНО** (grep по обоим строкам по всему форку — 0 совпадений; вероятно это имена из Wireshark-трейса/прошивочных символов, не исходников CPU-RM).

---

## 4. BAR-записи драйвера до booter

Все записи ниже — BAR0 (PRI). Блоки: SEC2 falcon `NV_PSEC = 0x840000..0x843FFF` (`private recovered source (location withheld)`); GSP falcon `NV_PGSP = 0x110000..0x113FFF` (`private recovered source (location withheld)` — define общий для GA100); RISC-V/GSP-2 registers `NV_FALCON2_GSP_BASE = 0x111000` (`private recovered source (location withheld)`); FBIF `NV_PSEC_FBIF_BASE = 0x840600` (`private recovered source (location withheld)`), `NV_PGSP_FBIF_BASE = 0x110600` (`private recovered source (location withheld)`).

| Регион/офсет BAR0 | Что пишется | Код-ссылка |
|---|---|---|
| 0x110040 / 0x110044 (GSP MAILBOX0/1) | PA LibosInitArguments (LO/HI) перед запуском GSP RISC-V | `kernel_gsp_tu102.c:398-403` (kgspProgramLibosBootArgsAddr_TU102); вызов `kernel_gsp_tu102.c:562` |
| 0x1103C0 (GSP FALCON_ENGINE) | reset GSP: `_RESET TRUE→FALSE` + циклы чтения для распространения сигнала | `kernel_gsp_tu102.c:946-967` (kgspResetHw_TU102) |
| 0x110C00+ (GSP QUEUE_HEAD(i)) | голова cmd-очереди RPC | `kernel_gsp_tu102.c:371-386` (kgspSetCmdQueueHead_TU102) |
| 0x111000+ (FALCON2_GSP) | riscv-регистры (конфиг GSP: `falconConfig.riscvRegisterBase = NV_FALCON2_GSP_BASE`) | `kernel_gsp_tu102.c:71-73`; `kflcnRiscvRegWrite` реализация — `published`/`kernel_falcon` |
| 0x110600+ (PGSP FBIF) | TRANSCFG-апертуры GSP-FBIF (конфигурирование при `kflcnConfigureEngine`) | `kernel_gsp_tu102.c:71-73`; апертурный механизм — `kernel_gsp_falcon_tu102.c:218-257` |
| 0x840040 / 0x840044 (SEC2 MAILBOX0/1) | LO/HI PA wprmeta (аргумент booter'а); затем чтение результата | `kernel_gsp_booter_tu102.c:96-104` (заполнение mailbox0/1); запись в регистры — `kernel_gsp_falcon_tu102.c:417-420`; чтение — :429-432; повторный сброс — `kernel_gsp_booter_tu102.c:50-51` |
| 0x8403C0 (SEC2 FALCON_ENGINE) | reset SEC2 перед загрузкой booter | `kernel_gsp_booter_tu102.c:109` (kflcnReset_HAL); при unload :154 |
| 0x840080 (SEC2 FALCON_OS) | appVersion riscv-дескриптора | аналогично GSP-пути `kernel_gsp_tu102.c:587-588` |
| 0x840100 (SEC2 CPUCTL) / 0x840104 (BOOTVEC) | start/stop CPU; BOOTVEC=0 (старт non-secure кода) | `kernel_gsp_falcon_tu102.c:199` (BOOTVEC); start — `kflcnStartCpu_HAL` :423 |
| 0x840180/0x840184 (IMEMC/IMEMD порт 0) | заливка booter-образа в SEC2 IMEM: non-secure блок @0, затем secure блок (IMEMC._SECURE=1) | `kernel_gsp_falcon_tu102.c:103-157` (s_imemCopyTo_TU102); вызовы :174-189 |
| 0x840188+ (IMEMT) | таги IMEM-блоков (block granularity) | `kernel_gsp_falcon_tu102.c:144-149` |
| 0x8401C0/0x8401C4 (DMEMC/DMEMD) | заливка DMEM booter'а (данные+подписи уже патчены) | `kernel_gsp_falcon_tu102.c:51-90` (s_dmemCopyTo_TU102); вызов :192-196 |
| 0x840600+ (SEC2 FBIF TRANSCFG) | только для пути WITH_LOADER: `TRANSCFG(dmaIdx)._TARGET/_MEM_TYPE` | `kernel_gsp_falcon_tu102.c:218-257` (s_setupLoaderAperture); вызов :289 |

Чего драйвер **НЕ** делает до booter: не трогает WPR-регистры FB (`NV_PFB_PRI_MMU_WPR2_ADDR_HI` только читается — `kernel_gsp_tu102.c:1172-1181`); WPR2/sub-WPR/PLM программирует сам booter-ucode (по факту R223: хэш fwimage считает booter, head payload несёт hash(fwimage)); PLM-наборы пишет booter в фазе `booterPrepareGspRm` (booter_load_tu10x.c:425, по boot_chain_verifier_topology.md:24).

---

## 5. Найденные инструменты по wprmeta (research/ и handoff/tools/)

| Файл | Что делает |
|---|---|
| `handoff/tools/d1_wprmeta.py` (= `research/d1_wprmeta.py`) | Оффлайн-скрипт SSH-сессии: выгружал `gsp_fw_wpr_meta.h` с бокса (base64-обёртка над `find`/`cat`); исторический инструмент сборки фактов |
| `handoff/tools/d4_pwprmeta.py` | SSH-скрипт: grep всех `pWprMeta`/`wprMeta` присваиваний в `kernel_gsp_tu102.c`/`kernel_gsp.c`/`kernel_gsp.h` на боксе (поиск цепочки построения) |
| `handoff/tools/d4_pwprmeta2.py` | SSH-скрипт: awk-дамп строк 95-165 `kernel_gsp_tu102.c` (kgspAllocSysmemWprMeta-область) + grep booter args |
| `handoff/tools/d1_wprm_scan.py` | Сканер секций app.elf: ищет половины magic wprmeta (0x371A60B3/0xDC3AAE21), константу `0x0140DC91`, `0xA0A0A0A0` — фиксирует, где в прошивке зашиты поля wprmeta |
| `handoff/tools/fw_parse.py` | Полный парсер gsp_tu10x.bin: ELF64-контейнер → `.fwimage` (вложенный RISCV-64 ELF), `.fwsignature_*`, build-id; выпускает `fw_layout.json` + `app.elf` (это вход "что DMA-ится") |
| `handoff/tools/fw_layout.json` | Раскладка контейнера + расшифровка `RM_RISCV_UCODE_DESC` (appVersion/appEntry/manifestOffset/monitor offsets, bootBinOff = runtime wprMeta.bootBinOffset) |
| `handoff/tools/apply_ovr_edit.py`, `apply_fuseburn_edit.py` | Патчеры payload-полей (записи в .fwsignature-подобные регионы) — смежные, упоминают wpr |
| `handoff/tools/booter/booter_flow_map.md` | Карта booter-кода: валидация wprMeta @D[0x600] (magic/revision), сверка wprMeta+0x70/0x74 == WPR base, +0xA8/0xAC == base+0x20000; clear wprMeta+0x48; DMA sig по wprMeta+0x50 |
| `handoff/tools/booter/booter_state_model.md` | Модель состояния booter (контексты 0x530, 0x40C, PLM-байт) |
| `research/artifacts/session13/parse_r78.ps1` | Парсер WPR-джорналов → карта геометрий A-D/COLD (§2 этого отчёта) + авторитетная строка per-boot meta |
| `research/d1_tree/kernel_gsp_tu102.c(.new/.new2)` | Модифицированное дерево драйвера с SEC2_DEBUG-инструментацией (WPRQ0/1/2-дампы populate, stage/updated-принты, PLM-оракул) — источник r31b |

Emu-поддерево (`handoff/tools/emu/`): прямых парсеров wprmeta нет (grep "wpr" даёт совпадения в `diag*`, `env.py`, `run_boot.py`, `fuc5_*` как общие модели PRI-регистров/FB). Стек-профиль emu — фалкон/ucode-интерпретаторы и снапшоты состояний, wprmeta там представлен как данные контекста (см. `run_boot.py`, `env.py` — полные PRI-модели, включая WPR-регистры).

---

## 6. Сверка с журналом r31b (`research/artifacts/session13/r31b_boot1_journal.txt`)

Файл 3067 строк (обрезан). Хронология события:

1. **:939-940** `_kgspCreateSignatureMemdesc: SEC2_DEBUG: saved stock signature (4096 bytes)` / `loaded 63488 bytes from /lib/firmware/nvidia/ga100/gsp/dmem.bin` — payload cmpunlocker залит в signature memdesc до первого booter-прохода (это объясняет [10] sizeOfSignature=0xF800).
2. **:941-972** `kgspPopulateWprMeta_TU102: SEC2_DEBUG: WPRQ0 [00..31]` — первая populate: magic `dc3aae21371a60b3`, revision 1, sysmemRadix3 0x12A400000, size 0x1C01DC8, bootBin 0x1FFEFF000, **fbSize=0x200000000 (8 GiB)**, heap 0x6900000 (105 MiB) — cold-геометрия (COLD).
3. **:973** `_kgspBootGspRm: SEC2_DEBUG: WPR meta fbSize=0x200000000 wprEnd=0x1FFF00000 heapSize=0x6900000` — stage-принт COLD (первая после reset; "ее updated line = D").
4. **:974-978** `saved WPR2 lo=0x1FFFFE00 hi=0x0` → `kgspExecuteBooterLoad_TU102: R220BL entry sysmemAddrOfData=0x106D31000 rop=1` → `kgspExecuteHsFalcon_TU102: STARTCPU cpuctl=0x10 bootvec=0x0 ... mb0arg=0x06D31000 mb1arg=0x1` → `_kgspDumpSec2AbortDmem_TU102: ABORTD code=0x31 ... mb0=0x31` — booter вернул 0x31 (verify-fail по дизайну на payload-проходах; `s_executeBooterUcode_TU102: Booter failed with non-zero error code: 0x31`, код :72-76).
5. **:1491-1598** серия `failed to execute Booter Load: 0xffff` (host-статус) + `PLM[i] <REG>(addr) attempt=0 status=0xffff reg=<val>` для PLM[0..16]: WPR_CFG 0x1FA7CC=0xFFFFF0FF, FBPA 0x9A0148, WPR 0x1FA7C4, FEAT 0x823804, XVE 0x88FF4/0x88AB4/0x88FF8, FEAT2 0x823B00, OPT_PLM 0x8200FC, RECONFIG_PLM 0x8200D8, PJTAG 0xC840/0xC848, FBPA_MEM 0x9A0168, FBPA_PLL0-2 0x9A3C7C/80/84, FBPA0_PLL 0x903C7C — это SEC2_DEBUG-инструментация PLM-таблицы payload'а (не стоковый код; в стоке PLM-таблиц нет, §3.5).
6. **:1577-1588** `_kgspBootGspRm: SEC2_DEBUG: PLMs: FEAT=... SS0=0x88888888 SS1=0x8 CFG1=0x02779000 LMR=0x20B (devId=0x20C2)` + SM-RECONFIG по GPC — пост-эффекты payload.
7. **:1735-1736** `kgspRopPayloadReload: ROP-PAYLOAD: payload reloaded (63488 bytes)`; **:1734** STAGED addr=0x12AB40000 size=63488 (fbnv1a-подпись payload).
8. **:1767-1769** вторая populate `WPRQ1 [00..31]` — geometry D: fbSize=0x1000000000 (64 GiB), wprStart=0x0FF7300000, wprEnd=0x0FFFF00000, heapOffset=0x0FF7400000, heapSize=0x6E00000; **:1768** `WPR meta updated fbSize=0x1000000000 wprStart=0x0FF7300000 wprEnd=0x0FFFF00000 heapOffset=0x0FF7400000 heapSize=0x6E00000` — авторитетная per-boot meta.
9. **:1770-1775** `kgspBootstrap_TU102: kflcnResetIntoRiscv: 0x0` → `kgspProgramLibosBootArgsAddr: LIBOS addr=0x10AB7D000` → `ROP-GATE: PTOP_SCRATCH0 0x00000000 -> 0x00000004` (бит2 ALLOW_UNSIGNED) → AON-чтения 0x118244/48 = 0xBADF5108 (PRAMIN-регистры вне aperture хоста — "Possible bad register read").
10. **:1776-1781** `normal BooterLoad status=0x0` → `R215-GATE-CLEAR: PTOP_SCRATCH0 0x00000004 -> 0x00000000` → POST-BooterLoad verify (PLM/SS/CFG1/LMR) → PCIe late-проверки.
11. **:3053-3067** assert `NV_ERR_GENERIC (0xFFFF) @ kernel_gsp_tu102.c:2233` (ретрай-цикл) и начало третьей populate `WPRQ2 [00..31]` — geometry A: wprStart=0x0FEE600000, wprEnd=0x0FF7200000, nonWprHeapOffset=0x0FEE500000, heapSize=0x6E00000; файл обрывается.

**Соотнесение с исходниками:**
- `R220BL entry sysmemAddrOfData=0x106D31000` = `_kgspGetBooterLoadArgs(NORMAL)` → `memdescGetPhysAddr(pWprMetaDescriptor, AT_GPU, 0)` (`kernel_gsp_tu102.c:486-487`); разбиение на MAILBOX0/1 — `kernel_gsp_booter_tu102.c:102-103`.
- `kflcnResetIntoRiscv: 0x0` — вызов `kernel_gsp_tu102.c:559` (перед booter'ом), статус 0.
- Строки `WPR meta ... / WPR meta updated ...` — instrumentation `_kgspBootGspRm` (стоковый populate :4814 + модифицированный принт).
- "Booter failed with non-zero error code: 0x31" — точный код проверки `mailbox0 != 0` после `kgspExecuteHsFalcon_HAL` (`kernel_gsp_booter_tu102.c:72-76`); 0x31 = верификация не прошла (payload-проходы падают по дизайну, затем ре-DMA со стоковой подписью).
- `ROP-GATE / R215-GATE-CLEAR` — запись `PTOP_SCRATCH0` (0x22408, `private recovered source (location withheld)`) из модифицированного `kgspBootstrap_TU102`; в стоке такого пути нет (бит2 обычно read-only на этом чипе — `boot_stock_ga100_run3.log:11`).
- WPRQ-дампы совпадают с §1.3 (полная формула совпала).
- Планируемая из parse_r78.ps1 последовательность PLM[0..43] в r31b **не наблюдается**: фактически есть PLM[0..16] (17 записей, MAX_PLM_INDEX=16). Это расхождение с постановкой задачи (см. §7).

---

## 7. Открытые вопросы / нестыковки исходников

1. **PLM[0..43] vs PLM[0..16]**: в r31b максимум индекса PLM = 16 (17 записей). "PLM[0..43]" из постановки/прежних сессий соответствует другим журналам (например, r77-циклам: 43 цикла × 4 попытки — parse_r78.ps1:126). Для emu-реплея r31b нужно моделировать 17 PLM-записей, а не 44.
2. **sizeOfSignature=0xF800 при 4 KiB-секции**: сток кладёт `signatureSize` секции `.fwsignature_ga100` (4 KiB) в wprmeta[10], но booter DMA-ит `sizeOfSignature` байт по `sysmemAddrOfSignature`. В r31b там 0xF800 (63488 B — размер payload dmem.bin). В стоковых исходниках нет проверки, что sizeOfSignature ≤ размера memdesc — booter читает за пределами memdesc, если sizeOfSignature > allocated. Это расхождение надо явно моделировать в emu (booter_flow_map.md:156-159: `wprMeta.sizeOfSignature = 0xf800` через "RefillPayload", сток `kernel_gsp.c:6186-6189` по старой нумерации).
3. **fbSize warm=0x1000000000 (64 GiB) vs 32 ГБ в постановке**: задача именует "GA100 32GB", но фактическая usable FB на этом боксе после GFW_BOOT = 64 GiB (и cold-взгляд = 8 GiB). `kmemsysGetUsableFbSize_HAL` — единственный источник; где именно берётся 64 GiB (прошивочный отчёт vs PCI BAR-расчёт) — в CPU-RM не видно, требуется трассировка на стороне GSP/FW (открытый вопрос).
4. **ACR-объекты не в CPU-RM**: поиск `kgspAcr*/OBJACR` по GSP-пути — 0 результатов. Либо ACR-структуры существуют только в GSP-RM-бинарнике (тогда emu должен тянуть их из бинарника, не из исходников), либо в этом форке соответствующий код недоступен.
5. **"binarize" в kernel-RM отсутствует**: grep по `src/nvidia` — 0 совпадений. Процесс "ELF→binarize" завершается сгенерированными файлами (`g_bindata_*`), и путь "что DMA-ится" восстанавливается только по коду: `.fwimage` → radix3 memdesc (PA → sysmemAddrOfRadix3Elf) + boot-бинарник (pGspRmBootUcodeMemdesc) + подпись (pSignatureMemdesc).
6. **HDAT/geometry-термины в исходниках отсутствуют**: "geometry A-D/COLD" — ярлыки из parse_r78.ps1; в коде это просто разные `gspFwWprEnd` при разных `wprEndMargin` (retry-механизм `kernel_gsp.c:5089-5119` + `kgspGetWprEndMargin` :6552-6608). Прямого соответствия "geometry" ↔ регистр WPR2 в CPU-RM нет: WPR2_LO/HI (0x1FA824/28) пишет booter (booter_flow_map.md:60-71), а CPU-RM лишь читает `NV_PFB_PRI_MMU_WPR2_ADDR_HI` (`kernel_gsp_tu102.c:1172-1181`).
7. **BADF5108 на 0x118244/0x118248** (AON-скретчи PRAMIN): в r31b чтение падает с "Unknown SYS_PRI_ERROR_CODE" — либо эти скретчи реально вне aperture хоста на CMP (деталь платы), либо модифицированный драйвер читает их не из того контекста. Для emu: моделировать как bad-read.
8. **PCIDeviceID-специфика boost**: отключение boost-часов зашито для `0x20BB10DE/0x14A110DE` (`kernel_gsp_tu102.c:898-902`), но для CMP 170HX devId 0x20C2 отдельной ветки нет — boost определяется рег-ключом (по умолчанию вкл.). В r31b `POST-BooterLoad verify` показывает `PLM=0xffffffff` — т.е. boost-фаза прошла; точное поведение boost-состояния на GA100 в CPU-RM ограничено комментарием.
9. **frtsOffset == gspFwWprEnd при frtsSize=0**: в стоке `frtsOffset = gspFwWprEnd − frtsSize` → совпадает с `gspFwWprEnd` (r31b [19]==[21]). BL-валидация `wprMeta+0xA8/0xAC == base+0x20000` (booter_flow_map.md:75-76) подтверждает, что booter сверяет именно gspFwWprEnd, а не frtsOffset-поле. Нестыковка только в том, что сток-комментарий в header (строки 42-45) предполагает frtsSize>0 — для GA100 картина degenerate.
10. **Отсутствие проверки magic/revision в BL** (boot_chain_verifier_topology.md:43): LibOS-BL в этом билде не проверяет `verified`/handoff (компилировано в `#else`); единственный критический рубеж — SHA256+RSA3K-PSS в самом booter против `.fwsignature_ga100` (т.е. факт R223). Для emu это значит: достаточно повторить DMA-контур booter'а + верификатор, чтобы весь бут-цикл воспроизвёлся; проверки после booter'а не моделируются.
