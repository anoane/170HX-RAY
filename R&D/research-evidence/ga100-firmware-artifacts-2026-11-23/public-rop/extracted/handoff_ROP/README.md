# handoff_ROP — GSP-RM launch via ROP payload (GA100, open kernels 610.57.04)

**Purpose of this package:** everything needed to (1) run the ROP-payload
GSP-RM launch on hardware, (2) re-validate it offline in the emulator, and
(3) build new payload variants. Development-only research on our own
hardware; lineage cmpunlocker signature-memdesc overflow + Route B.

**State at handoff (2026-10-05):** two HW-proven payloads.
`r110_B` (minimal chain, dormant) and `r110_E` (battery-normalized chain,
HW-valid: `INIT_DONE res=0x0`, healthy `nvidia-smi` under
`nv_gsp_rop_payload=1`). Signature skip proven differentially
(`TOOLS/emu/sigskip_differential.json`).

## TL;DR of the mechanism

The driver resizes the signature memdesc 4 KiB → 0xF800; the booter DMA's the
blob into `g_bounceBufferB[4096]` @DMEM 0xe800 **without checking the memdesc
size** → RM-controlled DMEM sweep 0xe800..0x1e000 incl. STACK → ROP chain at
the `dma_copy_block` epilogue (**pc=0x5E8, sp=0xFF3C**). The booter hash-checks
the GSP image itself (1 corrupted byte → abort 0x2), so the image must stay
byte-identical; all payload bytes live in the signature blob. The verify
(`image_auth_decrypt`) is never entered in the payload flow (0 icv events).
Key high-register staging comes from **misaligned gadgets** — byte sequences
inside unrelated instructions that decode as valid pops (`mpopret $r15`
@0x30D0); see `DOCS/r32x_mpop_binary_scan.md`.

## File map

```
handoff_ROP/
  README.md            this file
  NEXT_STEPS.md        RUNBOOK: HW procedure, emulator, rebuild, rescan
  TOOLS/
    emu/               offline BooterLoad emulator + sig-skip proof +
                       binary misaligned-gadget scanner + payload builders
                       (r110_C/D/E) + comparators
    box/               box health-check / stage / boot / restore + sshrun
  PAYLOADS/
    rop_payload_r110_B.bin  63488 B, sha256 3a3bf4d7... (dormant minimal chain)
    rop_payload_r110_E.bin  63488 B, sha256 d49d8d35... (HW-proven normalized)
    SHA256SUMS.txt
  DOCS/
    GSP_RM_ROP_LAUNCH_REPORT.md        community report (EN)
    r32x_mpop_binary_scan.md           misaligned gadget scan (96+14 sites)
    r32x_stock_vs_payload_dmem_bar.md  STOCK vs payload state diff
    r32x_booterload_emulation.md       full BooterLoad emulation report
    r32x_wprmeta_preboot_structures.md wprmeta / BAR0 pre-booter structures
```

## Key numbers (verification anchors)

| Anchor | Value |
|---|---|
| ROP entry | pc=0x5E8, sp=0xFF3C (dma_copy_block epilogue) |
| Payload size / slot | 63 488 B → `/lib/firmware/nvidia/ga100/gsp/dmem.bin` |
| Stock container | `research/gsp_tu10x.bin`, sha256 d157e3b7... |
| Current .ko | 708e4609 (chain 0848cf5e → 708e4609) |
| `SCRATCH14 0x1180f8` | 0x11000000 (bit24 handoff) |
| Direct PRI primitive | `csb_write` @IMEM 0x8224: `iowrs I[$r10] $r11` @0x8232 |
| Battery (stock order) | `(0xd100,0x18e18)(0xd200,0)(0xd100,0x8e18)(0xd200,0xa7)(0xd100,0x8e08)(0xd400,0x100000)` |
| r110_E final state | routed[0x8e18]=0x0 stock parity; DMEM vs stock = 0 bytes diff |
| Emulator STOCK | 0x0 PASS, 159 688 steps; corrupt → 0x2 (R223) |

## External dependencies (not duplicated here)

The tools were developed on the source machine `D:\Work\gpu_a100` and expect
(read-only) access to:

- `research/emu/` — FUC5 interpreter core (`fuc5_interp.py`, `run_boot.py`,
  `r50_trace.py`, `env.py`, ...); a full copy also lives in
  `handoff/tools/emu/`.
- `research/gsp_tu10x.bin` — the stock GSP-RM container (29 381 504 B).
- `handoff/tools/booter/` — booter bindata + annotated disasm +
  `booter_flow_map.md` / `booter_state_model.md`.
- `research/r53_cmdlog.py` — campaign ledger (append-only notes).

For a foreign machine, copy those four paths next to this package unchanged;
the scripts resolve them via the repository root (see NEXT_STEPS §0).
