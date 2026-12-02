# B2.5 Task 5 — GA100 Booter State Model (old sources cross-validation)

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Session 13 · Route B ground truth · 2026-09-26

Sources: `private recovered source (location withheld)` (r610-era booter sources)
cross-validated against the decrypted GA100 booter binary
(`artifacts/session13/booter_ga100_current.decrypted.bin`, sha256
`0a1f5bda54da70d51bd552319f55ddbff3c40acdbfa524bb241d8d04bb86f0e8`) and the
envydis disassembly (`artifacts/session13/booter_current_envydis.asm`).

---

## 1. Execution skeleton (source → binary)

`booter_start.c` (src/common/nv/booter_start.c):

| source | behavior | binary anchor |
|---|---|---|
| `start()` | SP ← DMEM_SIZE-4 (0xFFFC on 64 KiB DMEM) | entry OS stub @IMEM 0x0-0xff |
| `main()` | MAILBOX0 ← `BOOTER_ERROR_BIN_STARTED_BUT_NOT_FINISHED`; signature default-load from `g_reserved.reservedDmem[0..3]`; SEC-SP setup `falc_wspr(SEC, SVEC(...))` | early MAILBOX0 default via stxb (community asm "mailbox_write_d000" @X 0xd000) |
| `booterEntryWrapper()` | SP ← 0xFFFC again, `falc_scp_forget_sig`, clear SCP regs + GPRs, CMEMBASE=0, DMEM scrub `_bss_start..SP`, exception installer, STACKCFG underflow guard, canary init | entry prologue / secure_teardown gadget shape |
| `booterEntryFunction()` | chip/engine/fuse checks, ACR mutex, `booterInit()` → `booterLoad_HAL()`, version write-back to secure scratch, MAILBOX0 ← final status, `booterCleanupAndHalt()` | the main dispatch body; error exits set `$r0` codes (0x88/0x89/0x9c/...) then common exit @0x288d |

Note: the binary runs on the SEC falcon and drives the GSP falcon over the CSB
IO window (`regblock_*` gadgets, `NV_CGSP_*` offsets below), consistent with
`NV_CSEC_FALCON_MAILBOX0` stxb usage for its own mailbox.

## 2. WprMeta (GspFwWprMeta) — layout & lifecycle

`private recovered source (location withheld)`:

- `GSP_FW_WPR_META_MAGIC    = 0xdc3aae21371a60b3` (offset 0x00, NvU64)
- `GSP_FW_WPR_META_REVISION = 1` (offset 0x08, NvU64)
- `GSP_FW_WPR_META_VERIFIED = 0xa0a0a0a0a0a0a0a0` (offset 0xf8, NvU64)
- struct = exactly 256 B (ct_assert in booter_load_tu10x.c), `verified` at
  0xf8 (field dump computed from the header, matches binary reads at
  `D[$r14+0xf8]`/`+0xfc`).

Binary validator (asm 3363-3394 per B1 flow map; envydis 0x23f0-0x2450):
requires magic lo/hi, revision = (1, 0), **`verified` ALREADY =
0xa0a0a0a0a0a0a0a0**, and gspFwWprStart(+0x70/0x74)/gspFwWprEnd(+0xa8/0xac)
equal to the hardware WPR registers.

**Host-preset confirmed**: RM sets the marker before booter runs —
`private recovered source (location withheld)`:
`pWprMeta->verified = GSP_FW_WPR_META_VERIFIED; // TODO: Set to 0 when booter
is working.` This resolves the apparent contradiction with the TU10X loader
source (`booter_load_tu10x.c:407` sets `verified = 0` before the first FB
write): the incoming copy from RM carries the marker; the booter clears it
when staging to FB and re-sets it after signature verification.

**Verified-marker write** (`booter_load_tu10x.c:421`, second
`booterWriteGspRmWprHeaderToWpr` after `booterVerifyLsSignatures`):
asm 3690-3693 → `mov $r9/$r15 0xa0a0a0a0` with the success-path entry at
**0x27fa** (`mov $r15 0xa0a0a0a0`), stores into the DMEM meta copy @0x6f8/0x6fc
then writes the 256 B header to FB @gspFwWprStart. This is the B1 ROP base
trace target. A second, independent check site uses the same constant at
0x241b (`cmp D[$r14+0xf8] 0xa0a0a0a0`) — the validator above.

## 3. Handoff scratch — bit24 claim (0x1b44)

`booter_helper_functions_tu10x.c:234 booterWriteBooterHandoffsToSecureScratch_TU10X`:
RMW of `NV_PGC6_BSI_VPR_SECURE_SCRATCH_14` with
`_BOOTER_LOAD_HANDOFF = _VALUE_DONE` (BOOTER_LOAD build).

- Register: `NV_PGC6_BSI_VPR_SECURE_SCRATCH_14` = **0x1180f8**
  (`private recovered source (location withheld)`; gv11b addendum aliases `NV_PGC6_BSI_VPR_SECURE_SCRATCH_14`
  to `NV_PGC6_BSI_SECURE_SCRATCH_14`).
- Field: `..._BOOTER_LOAD_HANDOFF` = bit **24:24**, VALUE_DONE = 1
  (`private recovered source (location withheld)`, tu104/tu116).
- Binary: asm 3726-3728 → function at **0x1b44** reads D[0x1180f8] via
  reg_read_indirect (0x1196), `or 0x1000000`, writes via reg_write_indirect
  (0x10aa); community annotation `set_1180f8_bit24`. Companion guard at 0x1ba3
  requires bits[27:24] == 0 (no stale handoff) else error 0x88.

Verdict: B1's "bootvec bit24" is confirmed but is more precisely the **Booter
Load handoff bit in PGC6_BSI_VPR_SECURE_SCRATCH_14**, not the RISC-V boot
vector. (The actual boot-vector programming is `booterSetupBootvec_GA10X` —
`PGSP_RISCV_BCR_DMAADDR_FMCCODE/DATA/PKCPARAM`, `BCR_DMACFG` = TARGET_LOCAL_FB |
LOCK_LOCKED, i.e. bit31, not bit24.)

## 4. GSP falcon CSB constants (0x8008 region)

envydis 0x8008-0x801d (community file line 11166 has these two instructions
merged into one malformed line — envydis decode is authoritative):

```
00008008: mov $r15 0x11100        ; NV_CGSP_SCP_ACL_KEYABLE (value)
0000800c: mov $r9  0x12100        ; NV_CGSP_SCP_INTR_EN     (addr)
00008010: iowrs I[$r9] $r15       ; SCP_INTR_EN <- 0x11100
00008013: mov $r9 0x9100          ; NV_CGSP_FALCON_CSBERRSTAT
00008017: iords $r9 I[$r9]
0000801a: shr b32 $r9 0x1f        ; poll bit31
0000801d: bra ne (retry/error)
```

Register identification from `private recovered source (location withheld)`:
0x9100 = `NV_CGSP_FALCON_CSBERRSTAT`, 0x11100 = `NV_CGSP_SCP_ACL_KEYABLE`,
0x12100 = `NV_CGSP_SCP_INTR_EN`. Corrects B1's "0x11100000" (merged-line
artifact): the literal data value is **0x11100** written to IO 0x12100, with a
CSBERRSTAT.bit31 poll after each write, repeated for a series of CSB offsets.

## 5. Mailbox / argument contract

- **MAILBOX1 (host → booter)**: sysmem address of GspFwWprMeta, 4 KiB aligned —
  `booter_load_tu10x.c:208`: `wprMetaSysmemAddr = MAILBOX1 << 12`
  (`MAILBOX1_SYSMEM_ALIGNMENT_FROM_CPU_RM = 12`).
- **MAILBOX0 (booter → host)**: status. Default
  `BOOTER_ERROR_BIN_STARTED_BUT_NOT_FINISHED` (booter_start.c:345); final
  status written at `booterEntryFunction` epilogue (booter_start.c:736).
  Error paths in the binary set `$r0` to codes like 0x88/0x89/0x9c before the
  common exit — these are `BOOTER_ERROR_*` values via `FAIL_BOOTER_WITH_ERROR`.
- Signature block: `g_signature` (AES legacy path: SCP-trap + dmwrite of
  `(6 << 16) | &g_signature.aes` — booter_start.c:389-393) or PKC path
  (`BROM_PARAADDR(0)`, MOD_SEL = RSA3K).

## 6. Cryptographic state observed in the binary

- `csecret $c7 0x37` / `csecret $c7 0x36` + `ckeyreg $c7` + `cxset 0x2`
  (envydis 0x1e20-0x1e38): the cryptographic engine is keyed from SCP secret
  indices 0x37/0x36 selected by a boot-mode discriminator (`$r11` = 1 or 2).
  Index 0x37 = the public "debug" AES key (matches the community
  rijndael-tool TestRijndaelEnc.cpp secret 37 used to decrypt the DBG image in
  Step 2); 0x36 = the prod counterpart. This is in-binary confirmation that
  the DBG image ships keyed for secret 37 and PROD for a different key —
  consistent with PROD-decrypt-with-37 producing garbage.

## 7. Claim ledger (B1 → source)

| B1 claim | source anchor | status |
|---|---|---|
| 0x27fa "verified write" 0xa0a0a0a0 | booter_load_tu10x.c:421 + gsp_fw_wpr_meta.h:150 | CONFIRMED (success-path entry, asm 3690-3693) |
| host-preset 0xa0a0a0a0 | kernel_gsp_tu102.c:957 (RM sets verified pre-boot) | CONFIRMED |
| 0x1b44 "bootvec bit24" | booter_helper_functions_tu10x.c:246; tu104/tu116 addendum 24:24 | CONFIRMED with rename: BSI_VPR_SECURE_SCRATCH_14 BOOTER_LOAD_HANDOFF, not bootvec |
| WprMeta validated (magic/revision/bounds) | booter_load_tu10x.c:239-326 | CONFIRMED; binary additionally requires verified preset |
| MAILBOX1 = WprMeta sysmem addr >> 12 | booter_load_tu10x.c:195-209 | CONFIRMED |
| MAILBOX0 = status/error | booter_start.c:345,736 | CONFIRMED |
| 0x11100000 value (main early write) | — | CORRECTED: 0x11100 → IO 0x12100 (CGSP_SCP_INTR_EN), poll CGSP_FALCON_CSBERRSTAT bit31; community asm line 11166 is a merged-line typo |

## 8. Emulator/model implications for B3

- Success-tail entry 0x27fa contract (B1 §6a): r4(b8)==0, wprMeta @D[0x600]
  with verified preset, D[0x670]/D[0x674] bounds — the state model pins the
  SEMANTICS of each: r4 = boot-mode byte (0 = normal), D[0x600] = the DMEM
  WprMeta copy the validator fills, verified = the marker the tail re-writes.
- The tail writes verified into the DMEM copy then DMAs the 256 B header to
  FB @gspFwWprStart (region idx 6 subwrite machinery) — an emulator trace of
  the ROP chain should observe exactly one verified-marked header write.
- Any ROP payload that skips the tail must not leave verified=0 in the
  DMEM copy, or the handoff/SCRATCH_14 bit24 sequence becomes the next
  observable divergence point.

---

# 9. R1 re-check (Route B task R1b, 2026-09-26) — signature-verify + post-verify path, live-failure semantics

Re-verification of v1 against the C sources (`private recovered source (location withheld)`,
r610-era generation) plus the **610.57.04 driver build tree** (cmpunlocker,
`h12d:/opt/cmpunlocker/driver/.build/open-gpu-kernel-modules-610.57.04/`), targeted at the
B4 attempt-1 live failure (234× no-halt timeout, "status 0x65, mailbox 0x31",
SCRATCH14=0). v1 above is unchanged; this section appends.

## 9.1 C ↔ asm map — signature-verify + post-verify path (the ROP vehicle path)

| GA100 asm (community asm / envydis) | C source (tree generation) | role |
|---|---|---|
| `main 0x7f82` | `booter_start.c:319-412 main()` | default mailbox, signature default-load, SEC SVEC setup |
| `booter_load_wrap 0x8137` | `booterLoad_TU10X` dispatch (`booter_load_tu10x.c:193`) | thin shim into the load orchestrator |
| `booter_load_wpr_main 0x22ba` (P1-full path) | `booterLoad_TU10X` body (`booter_load_tu10x.c:193-456`) | WPR2 setup, BL/radix3 staging, verify, commit |
| **`image_copy_verify 0x3747`, DMA at `0x377f-0x37b3`** | **`booterVerifyLsSignatures_TU10X` (`booter_sig_verif_tu10x.c:919-983`), DMA at `:932-938`** | **the sole sizeOfSignature-driven DMA** (stock: `sysmemAddrOfSignature`→`g_bounceBufferB[4096]`, `sizeOfSignature=0x1000`; cmpunlocker: `0xF800` → overflow). Caller in C = `booterLoad_TU10X:418` (`booterVerifyLsSignatures_HAL`); caller in asm = wpr_main `lcall 0x3747` @0x273c |
| `dma_copy_block 0x4d4` | `booterIssueDma_TU10X` (`booter_dma_tu10x.c:93-211`) | the DMA engine loop whose **epilogue (asm:411-419) pops the first hijacked PC from D[0xff8c]**; C analog = return into `booterVerifyLsSignatures` |
| icv post-DMA (asm:5040-5116: echo check, TLV 6/8+7/9, image_auth_decrypt ×2, TLV 0x12/0x13, fuse_rev_check) | sig_verif `:940-980` (get code/data sig from the blob, `booterValidateLsSignature_HAL` ×2, `_booterCheckRevocation`) | consume the DMA'd blob as the signature block |
| common tail `0x27f6` → success entry `0x27fa` | `booter_load_tu10x.c:420-422`: `pWprMeta->verified = GSP_FW_WPR_META_VERIFIED;` + second `booterWriteGspRmWprHeaderToWpr_HAL` | **verified=0xa0a0a0a0 write**: asm writes into the DMEM meta copy @D[0x6f8]/D[0x6fc] then `page_cmd_read` the 256 B header to FB @gspFwWprStart; C writes the struct field then DMAs the header — same semantics, different staging |
| (asm additionally clears wprMeta+0x48 = sysmemAddrOfSignature slot, asm:3694-3696) | no direct C line (GA100-only hardening) | signature blob self-invalidation after use |
| `sequencer_program_region 0x3937` + `region_subwrite` | WPR2 sequencer/sub-WPR programming (`booter_wpr2_tu10x.c`, `booter_sub_wpr_tu10x.c`; called from `booterLoad_TU10X:391-404,425`) | region re-arm before commit |
| **`set_1180f8_bit24 0x1b44`** | **`booterWriteBooterHandoffsToSecureScratch_TU10X` (`booter_helper_functions_tu10x.c:234-264`)**: RMW `NV_PGC6_BSI_VPR_SECURE_SCRATCH_14` (0x1180f8) setting `_BOOTER_LOAD_HANDOFF=_VALUE_DONE` (bit24) under `SEC2_MUTEX_VPR_SCRATCH`; called from `booterLoad_TU10X:450` | BSI handoff commit "Booter Load done" |
| companion guard `0x1ba3` (requires 0x1180f8 bits[27:24]==0 else err 0x88) | `booterCheckBooterHandoffsInSecureScratch_TU10X` (`booter_helper_functions_tu10x.c:185-231`, all handoffs `_VALUE_INIT` required), called from `booterLoad_TU10X:200`; err = `BOOTER_ERROR_INCORRECT_BOOTER_HANDOFFS` | stale-handoff rejection — v1 noted the guard; the C pairing (check@:200 → set@:450) is now pinned |
| `reg_init_110624 0x68ed` | `booterStartGspRm_TU10X` (`booter_boot_gsprm_tu10x_ga100.c:137-152`: `NV_PGSP_FBIF_CTL`, `NV_PGSP_FBIF_CTL2`, `NV_PGSP_RISCV_CPUCTL` writes) + `booterSetupTargetRegisters_TU10X` (`:49-132`) | GSP-RM start programming (final tail step) |

## 9.2 Live-failure code semantics (B4 attempt 1) — RESOLVED

All driver-side values below were re-derived from the 610.57.04 build tree
(cmpunlocker) and the B4 journal; the running driver's `SEC2_DEBUG`/`ROP-*`
prints are cmpunlocker instrumentation, its enums match the build tree.

- **`status 0x65` = `NV_ERR_TIMEOUT` ("Call timed out")** — `sdk/nvidia/inc/nvstatuscodes.h:135`. Produced by `kflcnWaitForHalt_TU102` (`src/nvidia/src/kernel/gpu/falcon/arch/turing/kernel_falcon_tu102.c:341-368`): polls `CPUCTL.HALTED`, on expiry prints "Timeout waiting for Falcon to halt" and returns `NV_ERR_TIMEOUT`. Propagates: `kgspExecuteHsFalcon_TU102` (`kernel_gsp_falcon_tu102.c:380-440`: write MAILBOX0=0/MAILBOX1=arg → start CPU → wait-for-halt → read mailboxes) → `s_executeBooterUcode_TU102` → `kgspExecuteBooterLoad_TU102` ("failed to execute Booter Load: 0x65"). It is the DRIVER's wait status, **not** a booter-reported code.
- **`mailbox 0x31`** = SEC2 falcon `MAILBOX0` sampled after the timed-out wait. `0x31` (49) is the booter's own early mailbox state: `main()` writes the "started but not finished" default to MAILBOX0 before any real status exists (`booter_start.c:345`, `BOOTER_ERROR_BIN_STARTED_BUT_NOT_FINISHED`). Every PLM pass empirically halts with MAILBOX0=0x31 (×39 in B4 AND in every baseline boot — D1_REPORT.md:50 "fail verify by design": the ROP write fires, the chain's terminal halt arrives before the booter's status epilogue). On the derailed final pass the booter never reached its status epilogue (`booterEntryFunction` epilogue `booter_start.c:736` never executed; SCRATCH14=0 confirms), so the driver read the same 0x31 residue. The numeric name of `BOOTER_ERROR_*` value 49 is not confirmable locally (`booter_status_codes.h` is absent from the trimmed tree); operationally: **0x31 = "booter started, derailed/hijacked before its final status write"** — the exact signature B4 §5 predicted.
- **`RmInitAdapter failed! (0x62:0x65:2119)`** — format `"(0x%x:0x%x:%d)", status.initStatus, status.rmStatus, status.line` (`arch/nvalloc/unix/src/osinit.c:2693` build tree). In the 610.57.04 enum (`osinit.c` build tree, rm firmware block): `RM_INIT_FIRMWARE_POLICY_FAILED=0x60, RM_INIT_FIRMWARE_FETCH_FAILED=0x61, RM_INIT_FIRMWARE_INIT_FAILED=0x62`. So **0x62 = `RM_INIT_FIRMWARE_INIT_FAILED`** (set at the `kgspInitRm` failure branch, build-tree `osinit.c:2119` — hence **2119 = the `RM_SET_ERROR` source line** in `osinit.c`, i.e. the "Cannot initialize GSP firmware RM" path after `kgspInitRm_IMPL: Max GSP-RM boot attempts exceeded: 4/4`), and **0x65 = `NV_ERR_TIMEOUT`** — the last cycle's wait status propagated as `status.rmStatus`. (The first storm cycle printed `(0x62:0x59:2119)`: **0x59 = `NV_ERR_OPERATING_SYSTEM`** (`nvstatuscodes.h:123`) — the transient dmem.bin read failure cycle.) Note the r610 private recovered source tree locally has a 4-entry firmware block (adds VALIDATION=0x62 before INIT=0x63) — the running 610.57.04 enum has 3 entries; 0x62 is INIT there.
- Driver contract for the final pass: the booter **must halt** (`kflcnWaitForHalt`, `GPU_TIMEOUT_DEFAULT`) — a PLM-class "write then halt(0x31)" is acceptable per-pass but the final pass must reach `booterCleanupAndHalt` with status in MAILBOX0.

## 9.3 Why a derailment spins with 0x65 instead of crashing

The falcon has no crash vector that halts the engine: the two derailed-chain
terminal families are both infinite-run states:

1. **Fill self-loop**: payload fill = `0x4a7` = `lbra 0x4a7` (community asm:297, a
   benign infinite loop in `_start`). Any unconsumed/unpoked ret slot pops
   PC=0x4a7 and spins forever — engine RUNNING, no exception, no halt → driver
   4 s timeout → 0x65, MAILBOX0 untouched (stays 0x31 residue). This matches B4:
   SCRATCH14=0, no status write, 234 timeouts.
2. **SSP canary-fail spin**: `__stack_chk_fail` (`booter_start.c:63-80`) writes
   `BOOTER_ERROR_SSP_STACK_CHECK_FAILED` to MAILBOX0 then `INFINITE_LOOP()` —
   also never halts (same 0x65 timeout), but MAILBOX0 would read the SSP code
   (0x47-family), **not** 0x31. B4's mailbox=0x31 therefore points at family 1
   (or a chain terminal that halted without a status write — the PLM-class
   terminal), i.e. **the chain derailed into fill/terminal before any epilogue**.

Consequence for B5: the "0x65 + mailbox 0x31 + SCRATCH14=0" triple is the
canonical "gadgets consumed, native tail never reached" signature; a canary
failure inside the tail would instead present mailbox 0x47 with the same 0x65.

## 9.4 New facts vs v1

- The signature-DMA caller chain is now pinned end-to-end in both generations:
  C `booterLoad_TU10X:418 → booterVerifyLsSignatures_TU10X:932-938` ≙ asm
  `wpr_main 0x273c → icv 0x3747 → DMA 0x377f-0x37b3 → dcb 0x4d4`.
- The 0x1b44 write is the C pair **check@`booterLoad_TU10X:200` (guard 0x1ba3) →
  set@`:450` (0x1b44)** — i.e. the asm guard is the LOAD-entry handoff check,
  not a separate mechanism.
- Driver-side error semantics (0x65/0x31/0x59/0x62/2119) fully mapped (§9.2).
- The tail order in C is: verified write (`:421-422`) → `booterPrepareGspRm_HAL`
  (`:425`) → reload/unload sub-WPRs (`:427-444`) → handoff bit24 (`:450`) →
   `booterStartGspRm_HAL` (`:453`); the asm tail (§2 v1) matches with the
   sub-WPR/sequencer grouping folded into `0x3937`+`region_subwrite`.

---

# 10. R13 re-check (Route B task R13, 2026-09-27) — POST-VERIFY RISC-V-handoff duties, chain v3 end-to-end mock verification

Re-verification targeted at the R12 live boot (first-ever booter success on
stock GSP-RM; MAILBOX0=0, SCRATCH14=0x11000000, but GSP-RM never initialized —
`kgspWaitForRmInitDone` timeout, storm status 0x65) and the R12 suspicion that
R11's 1-word fix caused it. v1/§9 above unchanged; this section appends.

## 10.1 Duty map — C ↔ asm (the POST-VERIFY RISC-V-handoff path)

| GA100 asm (community asm) | C class | duty |
|---|---|---|
| `wpr_main` post-verify tail `0x2740..0x288d` | `booterLoad_TU10X` commit path | **THE RISC-V HANDOFF LIVES HERE — main's tail has NO handoff** (stock 0x80d7 and R11-retargeted 0x80eb both converge at 0x80fb → 0x1c0e commit → 0x1d0f report → 0x7e76 halt → exit 0x8117) |
| `0x27fa` | verified markers | D[0x6f8]/D[0x6fc] = 0xa0a0a0a0 (GspFwWprMeta.verified @0xF8, 8 B), D[0x648] = 0 |
| `0x2816 lcall 0x18ca` | `page_cmd_read` | verified WprMeta → FB |
| `0x2820 lcall 0x3937` | `sequencer_program_region` | region re-arm before commit |
| `sequencer_wrap 0x38c6`: `0x38ed lcall 0x835d` | `dma_decode_cfg ENABLE (r10=1)` | csb 0x12223c ← 0x4c00, 0x122240 ← 0x32, 0x122244 ← 0x55555575 |
| `0x38f9 lcall 0x12ea` | `gpu_scrub_reset` | csb 0x110040/0x110044 ← 0, 0x1103d0 ← 0x8f |
| `0x3901 lcall 0x692f` | `hw_init_block` = `booterSetupTargetRegisters_TU10X` | PLM block csb 0x110298 ← 0x8f, 0x110240 ← 0x4000, 0x110100 ← 0, 0x110280..0x110294 (0x8f/0xff), FINAL SCTL 0x110240 ← 0x7000, AUTH verify pass → 0x111268 ← 0x40 (ALIAS_EN) |
| `0x390d lcall 0x2a65` | `priv_sequencer_load` = `booterSetupBootvec` | IMEMC 0x110180 ← 0x01000000, IMEMT 0x110188 ← 0, IMEMD 0x110184 ← bootstub (first 0x03002283), BOOT_VECTOR_HI/LO 0x111260/0x111264 ← 0 |
| `0x3919 lcall 0x835d` | `dma_decode_cfg RESTORE (r10=0)` | csb 0x122240 ← 0x32, 0x122244 ← 0, 0x12223c ← 0x4000 |
| `0x2874 lcall 0x68ed` | `StartGspRm` (final tail step) | FBIF_CTL 0x110624 ← 0x90, FBIF_CTL2 0x110684 ← 1, RISCV_CPUCTL_ALIAS 0x11126c ← 1 (STARTCPU) |
| `booterSetupBootvec` inputs | WprMeta @ DMEM 0x600 | bootBinOffset D[0x690]/D[0x694] (+0x61800000 = FB GPA), regionId = 2 (uacc = regionId<<24), mspm = 0x10000001, mrsp = 0 |

## 10.2 Chain v3 — end-to-end mock verification (the R9/R11 mock's sequencer model was masking)

- The R9/R11 harness MODELED the sequencer wholesale (`fuc5_b3_oracle.py:401-418`):
  the handoff duties were never mock-verified. Native execution exposed the
  real contract: sequencer_wrap returns 0 (SUCCESS, all handoff sub-calls executed),
  but sequencer_program_region's SECOND region_subwrite (@0x3979) reads the
  0x548 region-program descriptor's capacity D[0x55c] — unstaged (=0) in the
  payload → zero loop iterations → status 1 propagated unmodified → wpr_main's
  0x282a `bra ne 0x288d` = failure → bit24 + StartGspRm skipped.
- Scaffold D[0x55c] = 4 (on HW written natively by wpr_main's region-table
  init block 0x25ed..0x2613 BEFORE the mock replay window 0x2740+) → the FULL
  native sequence completes: 22113 steps, 266 csb writes, ending at the
  documented $cauth clean boundary 0x7ee2, **27/27 RISC-V handoff duty sites
  verified** incl. the 0x11126c STARTCPU.
- Gate: research/r13_chain_v3.py → research/artifacts/session13/r13_chain_v3.json
  (8/8 PASS) + artifacts/session13/rop_chain_r13_v3.json; emulator selftest
  18 PASS / 0 FAIL.

## 10.3 New facts vs v1 (R13)

| claim | source anchor | status |
|---|---|---|
| main's tail (0x80d7..0x8134) has NO RISC-V handoff | community asm lines 11234-11267 (annotated); both paths converge 0x80fb | CONFIRMED (static) |
| THE RISC-V handoff = wpr_main post-verify tail 0x2740..0x288d | sequencer_wrap 0x38c6 call sites 0x38ed/0x38f9/0x3901/0x390d/0x3919 + 0x2874 lcall 0x68ed | CONFIRMED (static + mock) |
| sequencer_program_region's status = its last region_subwrite (propagated unmodified; nonzero = wpr 0x288d error) | region_subwrite 0x29b8 epilogue 0x2a58 `clear $r10` only on ≥1 iteration; 0x397d/0x282a gates | CONFIRMED (mock, probe 12/14) |
| the R11 1-word fix is EXONERATED as the RM-timeout cause | chain v2/v3 both deliver MAILBOX0=0 + SCRATCH14=0x11000000 + the full handoff | CONFIRMED (mock) |
| the driver does NOT write STARTCPU in the booter path | kgspBootstrapRiscvOSEarly_TU102 (kernel_gsp_tu102.c:372); STARTCPU = the unauthenticated non-booter path (:498-510) | CONFIRMED (driver cite) |
| RM-init-done signal = rpcRecvPoll(GSP_INIT_DONE) | kgspWaitForRmInitDone_IMPL (kernel_gsp.c:2096) | CONFIRMED (driver cite) |
| 0x65 storm root cause moves to the GSP-RM OS side (kgspInitRm 4/4) | R14.3 instrument: poll CPUCTL HALTED/STOPPED + MAILBOX1 after booter halt | PREDICTION (testable R14) |

Concessions: (1) D[0x55c] scaffold = mock setup-time DMEM write (payload bytes
unchanged); (2) the mock's WprMeta @0x600 is a zero-struct except verified —
region-program VALUE faithfulness not asserted, WRITE-SITE execution asserted
(strictly stronger than the modeled sequencer); (3) the run stops at the
$cauth boundary 0x7ee2 (the R11 archive halt-exit concession; HW continues to
the real exit).
