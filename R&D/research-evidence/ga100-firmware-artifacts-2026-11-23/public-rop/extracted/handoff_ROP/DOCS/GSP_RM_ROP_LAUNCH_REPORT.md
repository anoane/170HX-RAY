# GSP-RM launched via ROP payload — GA100 booter (open kernels 610.57.04)

**Development-only research on our own hardware.** Target: NVIDIA CMP 170HX
(GA100 0x20C2), open kernel modules 610.57.04, GSP-RM r610_85. Lineage:
cmpunlocker signature-memdesc overflow + Route B (see
`B_ROUTE_B_CAMPAIGN_SUMMARY.md` for the earlier minimal-chain campaign).

## TL;DR

We boot GSP-RM **end-to-end with the booter's SHA256+RSA-3072-PSS signature
verification skipped**, using a ROP chain delivered through the signature-DMA
memdesc overflow. The final payload (`r110_E`) not only boots — it also
reproduces the booter's native teardown register battery byte-exactly, and the
full boot completes with `INIT_DONE res=0x0` and a healthy `nvidia-smi` under
`nv_gsp_rop_payload=1`. Two payloads are HW-proven: `r110_B` (minimal chain,
earlier .ko vintage) and `r110_E` (battery-normalized chain, current .ko).

## Delivery primitive (recap)

The driver resizes the signature memdesc from 4 KiB to 0xF800; the booter DMA's
the blob into its bounce buffer `g_bounceBufferB[4096]` @DMEM 0xe800 **without
checking the memdesc size** — 0xE800 bytes of RM-controlled DMEM sweep
(0xe800..0x1e000), including the STACK region. Entry point = the
`dma_copy_block` epilogue: **pc=0x5E8, sp=0xFF3C**. The booter *does* hash-check
the GSP image itself (1 corrupted byte → abort 0x2), so the payload must keep
the stock image byte-identical — all patches live in the signature blob.

## The misaligned gadgets

FUC5 pop instructions have a 1-byte opcode `fb <b1>` with
`sel = b1 & 0xF` (pop form 0–5) and `rn = b1 >> 4` (highest destination
register). We scanned **every byte offset of the raw booter binary** (not a
disassembly) and kept every offset where the bytes decode as a valid pop.

- **Aligned hits: 96** — identical to the disassembler's view. Pop ceiling:
  `$r8`. The compiler never spills more than r0–r8 in an epilogue, so within
  aligned code there is **no way to stage r9–r15**. That ceiling is what made a
  direct PRI-transport chain look impossible (our `r110_D` verdict: direct
  write primitives take their arguments in r10–r13).
- **Misaligned hits: 14** — byte sequences *inside* unrelated instructions that
  decode as valid pops with high destination registers. These break the
  ceiling.

The ones that matter:

| Site | Bytes | Decodes as | Notes |
|---|---|---|---|
| `0x30D0` | `fb f1` | **`mpopret $r15`** | tail of `adc b32 $r15 $r15 $r11` @0x30CF (`bc fb f1`). Pops r15..r0 (word @sp+4k → reg 15-k), pc-pop @sp+64, sp += 68. **Everything 4-aligned** — this is the one we shipped. |
| `0x302B` | `fb a0` | `mpop $r10` | stages the PRI address argument |
| `0x357E` | `fb 90` | `mpop $r9` | |
| `0x4CF1`, `0x4CF9` | `fb b5 cf` | `mpopaddret $r11 -0x31` | works, but the −0x31 stack shift is **not 4-aligned** — avoided per our chain layout rules |
| `0x650B` | `fb f4 08` | `mpopadd $r15 0x8` | |
| `0x7934` | `fb 03 bc ec` | `mpopaddret $r0 -0x1344` | mid-instruction of `bb fb 03` @0x7933 — the "stack eater" expander already proven live in an earlier campaign; our binary scanner reproduces it independently, which validates the method |

Caveats we enforce:

1. **Position-dependence.** A misaligned gadget is only valid while the
   containing instruction stream stays byte-identical. Any patch that shifts
   bytes can silently invalidate it — re-scan after every rebuild.
2. **Execute, don't trust the decode.** Every gadget we ship was executed in a
   full booter-load emulator (trace-diffed against stock), not merely decoded.
   Naive scans produce look-alike false positives (we hit several misaligned
   `fb b5` matches that were byte-shifted duplicates).
3. **The pc-pop convention.** For `mpopret $rN`: regs loaded from D[sp+4k],
   return pc from D[sp+64], sp += 68. One staging word-block = one clean
   re-entry with all 16 GPRs under control.

## The final chain (r110_E)

- Recon found the missing transport primitive: **`csb_write` @IMEM 0x8224** —
  `iowrs I[$r10] $r11` @0x8232 (r10 = PRI address, r11 = value, stack canary
  auto-restored, ret pops pc from D[sp]). With r10/r11 stageable via the
  misaligned `mpopret $r15`, direct PRI writes became expressible.
- Layout: write#2's ret enters a `mpopret $r15` staging block; then 6 ×
  (`mpopret $r15` + `csb_write`) pairs deliver the booter's native teardown
  battery in **stock order**: `(0xd100,0x18e18) (0xd200,0) (0xd100,0x8e18)
  (0xd200,0xa7) (0xd100,0x8e08) (0xd400,0x100000)`; tail restaged to the native
  teardown path.
- Result vs stock boot (emulator, full BooterLoad): battery pair census
  **identical on all 6 types**, `routed[0x8e18] = 0x0` (**stock parity**, was
  0xa7 in earlier payloads), **final DMEM = 0 bytes diff**. Remaining
  residuals are characterized and inherent: `0x840048 = 0x1007` (the ITFEN
  write — the payload's own purpose) and `0xf100 = 0x70` (inherited from the
  chain family).

## Verification

1. **Emulator** (`booterload_emu.py`, import-only core `fuc5_interp.py`):
   STOCK = 0x0 PASS (159,688 steps), STOCK+1 corrupt byte = 0x2 abort (hash
   check confirmed), payload runs = 0x0. Totals: BAR writes 1399 / reads 5059,
   DMA 294, region-hash 4. The emulator's prediction matched the hardware run
   with no observed deviations.
2. **Hardware** (CMP 170HX): payload staged as `dmem.bin`, boot under
   `nv_gsp_rop_payload=1`: R220BL form present (45×, rop=1), RPC band
   3447/3447 SEND/RECV with **all 383 structured replies res=0**,
   `INIT_DONE res=0x0`, `nvidia-smi` healthy (65 536 MiB, idle temps/power).
   The single `abort 0x31` in the journal is the known benign first fast-0x31
   PLM-pass present in every historical boot, including golden ones.

## Artifacts

- Payload: `handoff/payloads/rop_payload_r110_E.bin` (63 488 B, sha256
  `d49d8d35be5747b5…`), diff vs stock confined to 134 bytes of staged slots.
- Scanner: `tmp/r32x_emu/binary_mpop_scan.py`; report
  `handoff/docs/r32x_mpop_binary_scan.md` (96 aligned + 14 misaligned sites,
  with surrounding disassembly context for each).
- Emulator: `tmp/r32x_emu/booterload_emu.py` + trace/log; comparison report
  `handoff/docs/r32x_stock_vs_payload_dmem_bar.md`.

*Development-only. No production use; no DRM circumvention of third-party
content — signature check on our own card, our own firmware build pipeline.*
