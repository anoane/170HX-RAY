# B1: GA100 booter control-flow map (Route B, Q1+Q2)

Session 13, task B1. Evidence: `community/booter_load_ga100_annotated.fuc5_v2.asm`
(11875 lines, real GA100 booter-load ucode, decrypted prod==debug). Every claim cites
asm line + IMEM addr. Cross-checked against `verify_scheme.md` (tree TU10x gen, r610)
and cmpunlocker 610.57.04 driver source (read-only box cat of
`/opt/cmpunlocker/driver/.build/.../kernel_gsp.c`).

**File-format findings (needed by B2):** line = `ADDR: hex bytes  mnemonic`, `//` blocks
= function/phase annotations (135 functions, match `gadget_db.json`). `B ` line-prefix =
**branch-target marker**: every `B`-marked addr is the target of a preceding
`bra/lbra` (verified: asm:58→asm:60 0x19d, asm:66→asm:70 0x1c1, asm:80→asm:81 0x1e7).
`C ` suffix (asm:11125 etc.) = function-entry marker. FUC5 `ret` = `pc<-D[$sp]; $sp+=4`;
`mpopaddret $rX N` = `rX<-D[$sp]; $sp+=4; $sp+=N; pc<-D[$sp]; $sp+=4`
(gadget_db.json retEvidence; confirmed by leaf `memcmp_ct` asm:10986-10994).

---

## 1. Top-level flow

```
_start 0x100 (asm:8-311)
  $sp = 0xfffc                       (asm:8-9)
  ...HS prologue: csigclr, csecret/cxor $c0-$c7, scrub r0-r15,
     CSB quiesce, SCP random (crnd $c3/$c4 asm:264-265,267-269)...
  PHASE 8/9: canary = first nonzero dword of D[0x6330..0x633c] -> D[0x6340]
                                     (asm:274-283, install asm:306-307)
  lcall 0x7f82 main                  (asm:309, addr 0x4cc)
  exit                               (asm:310)
main 0x7f82 (asm:11119-11267)
  frame: -0x10 + mpush r1 = 0x14; canary copy @ D[$sp+0x10]   (asm:11125-11135)
  MAIN.1 canary setup; MAIN.2 watchdog 0x1034 + priv-mask 0x12000/0x12400/
    0x12600/0x12100 = 0x11111101/0x111/0x11111111/0x11100000  (asm:11141-11172)
  MAIN.3 tgt_falcon_bringup 0xaa1; canary re-base D[0x6340]  (asm:11174-11185)
  MAIN.4-6 chipid_gate 0x6a71, check_reg_4f00 0x1494, flag_store 0x6a3c,
    verify_reg_bitlen 0x13f4, check_10200_820434 0x1446,
    check_1180f8_nibbles 0x1c75, regtable_reverse_lookup 0xd66 -> 3B scratch
    @ D[$sp+0xf]                                               (asm:11187-11230)
  MAIN.7 tlb_scan_invalidate 0x14cf; booter_load_wrap 0x8137;
    regtable_rw_indexed 0xccb; set_1180f8_top_nibble 0x1c0e;
    report_status 0x1d0f                                       (asm:11232-11256)
  MAIN.8 secure_teardown 0x7e76; canary check; return          (asm:11258-11267)
booter_load_wrap 0x8137 (asm:11271-11295)
  frame 8; canary @ D[$sp+4]                                   (asm:11274-11280)
  lcall 0x22ba booter_load_wpr_main                            (asm:11281)
  r10 != 0 -> clear b8 r10 + boot_mode_dispatch 0x683f         (asm:11283-11285)
  canary check; mpopaddret $r1 0x4                             (asm:11286-11295)
```

## 2. booter_load_wpr_main 0x22ba — the orchestrator (asm:3259-3746)

Frame 0x20 (`-0xc` + mpush `f9 62` + `-0x10`), canary copy @ `D[$sp+0x34]`
(asm:3268-3276); ret slot = wrap's lcall slot (0xffd4, pushed at asm:11281; frame
math in §4a). Decode note: `f9 62` decodes as single-reg `mpush $r6` (asm:3270) and
MUST be 4 B for the epilogue arithmetic (asm:3745-3746) to close the frame — the
bitmap reading {r1,r5,r6} (0x62 = bits 1,5,6) is disproven here. But icv's `f9 72`
must be 8 B (§4a) while main's `f9 02` is `$r0` 4 B (asm:11127) — the `f9` second-byte
semantics stay an open, decisive B2 question (§4a ⚠).

1. `reg_read_indirect 0x1196` of 0x118244/0x118248 -> r4/r1 (WPR1 base/limit regs);
   `check_1180f8_2724 0x1ba3` (requires 0x1180f8 bits[27:24]==0, asm:3552-3554);
   `wpr_region_check 0x28ac`; `cfg_struct_init_0x530 0xf8b`;
   `dma_submit_if_pending 0x7dc` (asm:3275-3297).
2. Gate: reg 0x118c6c bit0 (asm:3298-3306) + r4/r1 -> three sub-paths:
   - **P-B** (bit0 set or r1!=0): compute 64-bit WPR base/limit from r4/r1
     (base=(r4>>4)<<12, +0x20000 guard, asm:3342-3323 err 0x5); read 0x1fa824/28;
      `wpr_region_program 0x291e` (asm:3324-3339); `region_subwrite 0x29b8`
     (ctx 0x530, idx 6) (asm:3342-3354);
     **page_cmd_write 0x1932: DMA 256 B -> D[0x600]** (desc 0x510) (asm:3355-3362)
     = read GspFwWprMeta from FB VA r6:r5.
3. wprMeta validation @D[0x600] (asm:3363-3394):
   magic 0x371a60b3 / 0xdc3aae21 (asm:3365-3371 — same 0xdc3aae21371a60b3 as
   verify_scheme.md §9.1 magic); rev==1 (asm:3372-3375);
   **`verified` @0x600+0xf8/0xfc must ALREADY be 0xa0a0a0a0** (asm:3376-3382);
   wprMeta+0x70/0x74 == WPR base (gspFwWprStart), +0xa8/0xac == base+0x20000
   (asm:3383-3394, err 0x8a). debug bit wprMeta+0xf1.0 -> boot_mode_dispatch
   (asm:3395-3399). Then r3(b8)=0, r4=1 -> 0x25e9 (asm:3400-3402) -> **P-light**.
   - **P-A** (bit0 clear, r4==0): DMA 256 B -> 0x600 from D[0x1850/0x1854/0x1858]
     (asm:3403-3414). magic OK -> 0x25b7 (asm:3423). magic fail -> copy 0x600->0x700,
     memset 0x600, validate **request struct @0x700 magic 0xc6c39d93/0x8a3bb9e6**
     (asm:3424-3446), checks +0x8(bit1)/+0xc/+0xa4 (asm:3441-3446), then
     **ls_sig_verify 0x399a (r10=0x700, r11=1, r12=4)** (asm:3447-3452);
     D[0x7a0].0 -> boot_mode_dispatch (asm:3453-3457); size field 0x96 check
     (asm:3458-3464); `page_walker_reset 0x1da2` (asm:3465);
     `va_to_pa_walk 0x19a2` of D[0x710/0x714] (asm:3466-3485);
     **hmac_derive_verify 0x3b57** (ctx 0x600, 0x100, key @0x740, 0x20) (asm:3486-3495);
     `fuse_rev_check 0x2ddd` with D[0x6ec] (asm:3496-3502); `wpr_desc_validate 0x154a`
     (asm:3509-3519) returns flags r3/r4 -> dispatch at 0x26a3/0x26c2 (asm:3585-3595).

### Sub-paths after 0x25e9 (zero region list 0x530 idx0-7 + 0x548 idx0-3, asm:3521-3584)
- **P1 full** (r3==0, r4==0, desc says image): 0x26cc (asm:3596-3635):
  region_subwrite(0x530,6, D[0x698/0x69c], D[0x670/0x674]) — sub-WPR over sig/image
  region (asm:3596-3611); **verified:=0 @ D[0x6f8]/D[0x6fc]** (asm:3612-3613);
  `page_cmd_read 0x18ca` (0x600 <- FB gspFwWprStart) (asm:3614-3619);
  `chunked_dma_copy 0x2120` (asm:3620-3623); `image_dma_loader 0x21f4` (asm:3624-3627);
  read_10200_bit20 -> flag D[0x4a00] (asm:3628-3630);
  **`image_copy_verify 0x3747`** (asm:3631-3635).
- **P2 fw-load** (r3!=0): 0x274b (asm:3636-3661): region_subwrite(0x530,6,...);
  **`firmware_load_main 0x3c8f` (r10=0x700, r11=0x600, r12=1)** (asm:3652-3657);
  reg_write_indirect 0x1182d0 <- D[0x6ec]&0xfff (asm:3658-3661).
- **P3 light** (r4!=0): 0x279e (asm:3662-3689): D[0x6a0]|D[0x6a4]!=0 ->
  0x11821c |= 0x20000 (asm:3667-3672); region_subwrite(0x530,6, D[0x698/0x9c],
  D[0x670/0x674]) (asm:3673-3688).
- **Common tail** 0x27f6: bra b8 r4 -> 0x2820 skips the marker; **r4==0 path = THE
  SUCCESS PATH** 0x27fa (asm:3689-3730):
  1. **`verified := 0xa0a0a0a0` @ D[0x600+0xf8] AND D[0x600+0xfc]** (asm:3690-3693)
     — GA100's equivalent of tree `booter_load_tu10x.c:420-422`, but written into the
     DMEM meta copy, not directly to FB.
  2. **clear wprMeta+0x48** (sysmemAddrOfSignature slot) (asm:3694-3696).
  3. **`page_cmd_read 0x18ca` (0x600, D[0x670], D[0x674])** (asm:3697-3701)
     = write the 256 B wprMeta (now verified=0xa0a0a0a0) to **FB @ gspFwWprStart**
     — the empirically observed verified-marker write.
  4. `sequencer_program_region 0x3937` (0x600) (asm:3702-3705); region_subwrite
     (0x530, 6, limit = (D[0x670]+0x10ff)&~0xfff) (asm:3706-3725);
     **`set_1180f8_bit24 0x1b44`** (asm:3726-3728) — 0x1180f8 |= 0x1000000 via
     reg_read/reg_write_indirect 0x1196/0x10aa + regtable_rw_indexed 0xccb
     (asm:2532-2540) = **the RISCV boot-vector/BCR commit** (GA100 analog of tree
     booter_boot_gsprm: bootvec; B.3's "booter's own start path").
  5. `reg_init_110624 0x68ed` (asm:3729) -> lbra 0x288d epilogue (asm:3730).
- **Error tail** 0x287c (0x9c) / 0x2883 (0x89) / 0x288a (0x8a) -> 0x288d: canary
  check, `add $sp 0x10`, `mpopaddret $r6 0xc` (asm:3731-3746).

## 3. The verify routines (Q1b)

- **ls_sig_verify 0x399a** (asm:5218-5364): requires r10==0x700; memset 0x1800(0x40)
  (asm:5238-5241); SCP session key 0x17d78414 via `hash_wait 0x6309` (asm:5262-5264);
  `field_set_1100 0x615b` (asm:5267-5269); `key_setup 0x2030` @0x1840 (asm:5272-5275);
  `hmac_image_auth_ipad 0x665c` (asm:5286-5290); `header_validate_dispatch 0x65eb`
  (asm:5304-5306); `hmac_image_auth_opad 0x639c` over 0x1800 (asm:5309-5312);
  **`memcmp_ct 0x7df3` (computed @$sp+0x74, expected @D[0x720], 0x20 B)** (asm:5316-5321)
  — fail => r0=0x98 (asm:5322-5323). **Both compare operands live in DMA-reachable
  DMEM: expected @0x720 (below bounce), computed @ stack ~0xff9c (blob-clobberable).**
- **image_copy_verify 0x3747** (asm:4998-5127) — the sig-blob consumer:
  reads ctx 0x530+4 PLM byte (asm:5011-5012); desc fields +0x70/0x74, +0x28, +0x90,
  +0x18, +0x88 (asm:5015-5020); if PLM!=0 skip DMA (asm:5021).
  **0x377f-0x37b3 (asm:5022-5039): src = D[r10+0x48]/D[r10+0x4c]
  (sysmemAddrOfSignature), size = D[r10+0x50] (sizeOfSignature!), DMA -> DMEM 0x800
  via dma_copy_block 0x4d4. NO BOUNDS CHECK.** Post-DMA: size echoed check
  (asm:5040-5046); `tlv_field_get 0x2b7b` types 6/8 then 7/9 over 0x800 -> 0x5d00
  (asm:5047-5079); `image_auth_decrypt 0x2e80` x2 (asm:5057-5092); tlv 0x12/0x13
  (asm:5093-5105); `fuse_rev_check 0x2ddd` (asm:5106-5108); result -> D[r1+0xec] and
  reg 0x1182d0 (asm:5111-5116).
- **firmware_load_main 0x3c8f** (asm:5481-6143): mode arg @D[$sp+0x36] (asm:5498);
  mode==0 && D[0x648]!=0 -> range_validate_windows 0x8414 (asm:5717-5725) then
  **fixed-0x40c sig DMA -> D[0x5f00]** (asm:5726-5750) + TLV/reg-table parse
  (0x5f00 hdr, 0x5f0c entries x8, asm:5759-5781) — **the tree-gen "unexplained PRI
  write executor" analog (verify_scheme.md §9.3); only reached with mode==0, which
  no caller in this binary issues (P2 calls it with mode=1, asm:3654).**
  mode!=0 -> 0x1000-chunk image DMA 0x800<-FB radix3 pages (asm:5540-5714),
  'FREE'/'HEAP' header checks (asm:5546-5549), rsa_pubkey_load 0x4768 +
  pka_modexp_run 0x54ab reachable via image_auth_decrypt (calls at asm:4687/4715).

## 4. ROP vehicle + entry point (Q1a) — reconciled with cmpunlocker

**Vehicle = image_copy_verify's DMA at 0x37b3** (asm:5039): dst DMEM 0x800
(`mov $r10 0x800` asm:5037), size = wprMeta+0x50. Stock: sizeOfSignature=0x1000 =>
writes exactly D[0x800..0x17ff] = the 4 KB bounce buffer, harmless. cmpunlocker:
`SEC2_POSTBL_TIMING_SIGNATURE_SIZE = 0xf800` (kernel_gsp.c:105),
`wprMeta.sizeOfSignature = 0xf800` (RefillPayload, kernel_gsp.c:6186-6189) =>
DMA writes D[0x800..0xffff] — **clobbers globals AND the entire return-stack region
($sp top 0xfffc, _start asm:8-9)**. Only sizeOfSignature-driven DMA in the binary
(grep: sole `ld D[$rX+0x50]` as DMA size at asm:5033; other 0x800-dst DMAs are the
fixed 0x1000 chunk loader asm:5647/5702/6072).

**Blob offset N lands at DMEM 0x800+N.** cmpunlocker pokes (kernel_gsp.c:6110-6132,
`_kgspSec2PostblTimingFillPayload`; fill = `SEC2_POSTBL_TIMING_FILL_DWORD = 0x4a7`,
kernel_gsp.c:106) reconcile as:

| blob off | DMEM | value | meaning (this asm) |
|---|---|---|---|
| 0x1100 | 0x1900 | 7 | data region next to hash buf 0x1800 (state/arg slot) |
| 0x5b40 | **0x6340** | 0xc0deca7e | **the stack-canary global** (canary = D[0x6340], asm:306-307; every prologue/epilogue) |
| 0xf754 | 0xff54 | writeValue | arg slot in dead-stack below live frames |
| 0xf758 | 0xff58 | 0xc0deca7e | **canary-oracle anchor** (gadget entered with $sp here passes its check: e.g. reg_write_indirect's copy @ $sp+0x10, asm:1509-1513/1527-1530) |
| 0xf75c | 0xff5c | 0xcbd | gadget: mid `regblock_read_guarded` tail (`mov b32 $r10 $r0`, asm: line@0xcbd) |
| 0xf76c | 0xff6c | writeAddr | arg slot |
| 0xf774 | 0xff74 | 0x1fbd | gadget: mid `read_820344_820348` — `mov b32 $r11 $r10; mov b32 $r10 $r0; cmp canary D[$r1]; mpopaddret $r2 0x4` (asm:2952-2957) = **register-shuffle + pop-and-ret** |
| 0xf780 | 0xff80 | 0 | zero slot (dcb-frame pad region; unconsumed by the §4a base trace) |
| 0xf788 | 0xff88 | 0x10aa | **gadget: reg_write_indirect ENTRY (asm:1505)** — the PRI-write primitive (addr r10 -> CSB 0x1c100, val r11 -> 0x1c200, cmd 0x800000f2 -> 0x1c000, asm:1515-1523); **not consumed by the §4a base trace** (dcb's `mpopaddret` N=4 steps $sp over it) — candidate first-PC slot under a different `mpopaddret` decode |
| 0xf78c | 0xff8c | 0x815a | gadget: `booter_load_wrap` epilogue (asm:11286-11295) = **pop-and-ret trampoline; = dma_copy_block's ret slot — the FIRST popped PC** (§4a trace step 1) |
| 0xf790 | 0xff90 | 0x8e18 | register filler (>code end 0x86ff, never PC) |
| 0xf794 | 0xff94 | 0xc0deca7e | canary-oracle anchor |
| 0xf798 | 0xff98 | 0x815a | trampoline again |
| 0xf79c | 0xff9c | 0 | arg/zero |
| 0xf7a0 | **0xffa0** | 0xc0deca7e | canary-oracle anchor — **dma_copy_block's canary copy ONLY** (`$sp+0x1c`, asm:329-332/411-413; re-checked as 0x815a-hop-2's canary, §4a). NOT icv's — icv's canary copy is @0xffc4 |
| 0xf7a4 | 0xffa4 | 0x1fbd | gadget (same pop-shuffle); = 0x815a-hop-2's next-PC slot (§4a step 3) |
| 0xf7b0 | 0xffb0 | 0xffbc | **icv's ret slot** (wpr's lcall push, asm:3631-3635); value 0xffbc = post-0x1fbd continuation PC — **beyond annotated IMEM end 0x86ff, unresolved** (§4a step 5; open for B2/R1) |
| 0xf7b8 | 0xffb8 | 0x582d | gadget: mid `pka_ready_check` (`mov b32 $r12 $r0`, @0x582d) |
| 0xf7c4 | 0xffc4 | 0xc0deca7e | **icv's canary copy** (`$sp+0x34`, asm:5008-5010) / anchor — same address as wpr's mpush-r6 slot (r6 dead on restore, §4a); in (a′) doubles as wpr's r6-restore source (§6a) |
| 0xf7c8 | 0xffc8 | 0xcbd | gadget |
| 0xf7d8 | 0xffd8 | 3 | wrap's mpush-r0 slot (= 0x815a's r0-pop source, §4a/§6a); B3 re-pokes = top-nibble value (§6a) |
| 0xf7e0 | 0xffe0 | 0x1fbd | wrap's ret slot (into main; = 0x815a's next-PC slot); B3 re-pokes → 0x1c0e (§6a) |
| 0xf7f4 | 0xfff4 | 0xccb | main's canary copy / gadget: **regtable_rw_indexed ENTRY (asm:1100)** |
| 0xf7f8 | 0xfff8 | 0x7f2f | main's ret slot -> PC=0x7f2f (mid `secure_teardown`, `clear b8 $r10`) |

**ROP entry point (Q1a answer):** the first post-DMA frame epilogue in the
`main -> wrap -> wpr_main -> image_copy_verify -> dma_copy_block` chain
(call sites: main→wrap asm:11233, wrap→wpr asm:11281, wpr→icv asm:3631-3635→0x273c,
icv→dcb asm:5039→0x37b3). The DMA streams 0x100-B chunks ascending, so by the time
dma_copy_block's `xdwait` (asm:410) completes, the whole live stack 0xff48-0xffff
holds the forged image. The first popped PC slot is pinned by the §4a frame geometry:
**dcb's ret slot at D[0xff8c] → PC = 0x815a (the pop-trampoline), $sp = 0xff90** —
the chain then walks 0x815a→0x815a→0x1fbd and exits at PC = D[0xffb0] = 0xffbc with
$sp = 0xffb4 (full trace in §4a).
Validation: (1) every poke value decodes to a real IMEM gadget/anchor (table above);
(2) fill 0x4a7 = `lbra 0x4a7` self-loop = benign halt for any unpoked ret slot
(asm:297) — that is why the fill constant is what it is; (3) 0xc0deca7e anchors sit
exactly where the §4a geometry puts each frame's canary copy — but whether
mid-function gadget entries actually READ those slots as canaries depends on the
unresolved mpush/mpopaddret byte semantics: **DOWNGRADED from asserted to
hypothesis-pending-B2** (§4a ⚠); (4) 0x5b40→0x6340 canary-global hit is exact.
Slot-exact claims beyond the §4a trace (first-PC alternatives D[0xff74]=0x1fbd /
D[0xff88]=0x10aa under a different `mpopaddret` decode; mid-gadget canary reads; how
writeAddr/writeValue reach 0x10aa's r10/r11) must wait for B2's emulator, not more
eyeballing (see Risks).

After the PRI write, the chain terminates in spins (0x4a7 / 0x7def). The driver
tolerates per-pass falcon failure (D1_REPORT: per-PLM payload "passes fail verify by
design"; journal `Booter failed 0x31`) — the booter is re-entered per PLM
(kgspSec2PostblTimingRefillPayload called per pass, kernel_gsp.c:4895/5065/5116/5147),
each pass re-DMAs the blob and fires the next write.

### 4a. Frame geometry (round-2) — decoded frames and the one unresolved decode question

Frames are anchored two ways: (i) **epilogue arithmetic** — each epilogue's
`add $sp` + `mpopaddret $rX N` immediates fix the pc-pop slot at
`D[S + 4 + N (+ add)]` and the final `$sp` (must equal the caller's body `$sp`);
(ii) **poke anchors** — the 0xc0deca7e / PC pokes from the working cmpunlocker
payload (§4 table, re-verified against kernel_gsp.c:6110-6132 incl. 0xf780=0).
They agree on every function except icv (⚠ below). E = entry `$sp` (= ret slot),
S = body `$sp`.

| fn | E (ret slot) | S (body) | canary copy | reg-pop | pc-pop slot | final $sp | mpush |
|---|---|---|---|---|---|---|---|
| main 0x7f82 | 0xfff8 | 0xffe4 | S+0x10 = 0xfff4 (asm:11129-11132) | D[0xffe4] (r0) | D[0xfff8] (asm:11259-11267, N=0x10) | 0xfffc | `f9 02` = 4B (asm:11127) |
| wrap 0x8137 / 0x815a | 0xffe0 | 0xffd8 | S+4 = 0xffdc (asm:11278-11280) | D[0xffd8] (r0) | D[0xffe0] (asm:11286-11295, N=4) | 0xffe4 | `f9 02` = 4B (asm:11276) |
| wpr_main 0x22ba | 0xffd4 | 0xffb4 | S+0x34 = 0xffe8 (asm:3273-3276) | D[0xffc4] (r6) | D[0xffd4] (asm:3736-3746: add 0x10 + N=0xc) | 0xffd8 | `f9 62` = 4B (asm:3270) |
| icv 0x3747 | 0xffb0 | 0xff90 | S+0x34 = 0xffc4 (asm:5008-5010) | D[0xff9c] (r7) | D[0xffb0] | 0xffb4 | `f9 72` = **8B** (asm:5005) |
| dcb 0x4d4 | 0xff8c | 0xff84 | S+0x1c = 0xffa0 (asm:329-332, 411-413) | D[0xff84] (r6) | D[0xff8c] (asm:411-419, N=4) | 0xff90 | `f9 62` = 4B (asm:321) |

Caller chain `$sp`: 0xfffc → main 0xffe4 → wrap 0xffd8 → wpr 0xffb4 → icv 0xff90 →
dcb 0xff84; every final-$sp and pc-pop slot closes the chain exactly against the
lcall push sites (main→wrap asm:11233, wrap→wpr asm:11281, wpr→icv asm:3631-3635,
icv→dcb asm:5039). Two frame facts fall out: icv's canary copy (0xffc4) lands inside
wpr's frame at the mpush-r6 slot — icv clobbers wpr's saved r6 with its canary in
normal flow, benign only because wrap's post-call code never reads r6; and
wpr's canary (0xffe8) sits in the fill-clobbered top region — which is why
cmpunlocker never returns through wpr's epilogue.

**⚠ THE decisive B2 question — mpush/mpopaddret byte semantics.** Epilogue
arithmetic forces `f9 02`/`f9 62`/`f9 32` (0x10aa, asm:1506) = 4 B (one reg), but the
poke anchors force icv's `f9 72` = 8 B: with a 4 B icv mpush, icv's ret slot moves to
0xff90 (poke = 0x8e18, "never PC") and its canary copy to 0xffc8 (poke = 0xcbd) —
both absurd for a payload that demonstrably works; with 8 B everything lands on
pokes (canary 0xffc4 ✓, dcb ret 0xff8c ✓). 0x1c0e (`f9 12`, asm:2600; canary @
S+0xc, asm:2602-2606; epilogue `mpopaddret $r1 0x8`, asm:2631) is over-determined
too: no single reg-width keeps its canary slot and pc-pop slot distinct, and icv's
epilogue (`f4 30 0c` = add 0xc, asm:5126 + N=0xc) closes its frame only if that add
is 0x10. ⇒ the annotator's single-reg `mpush $rX` decode and/or its epilogue
`add $sp` bytes are unreliable; the `f9`/`fb` second bytes are probably reg-range or
bitmap encodings, not single-reg selectors. B2 must decode them from the ISA
reference (or by emulation) before trusting ANY slot-exact claim built on annotator
bytes; the geometry table above is safe because it rests on epilogue arithmetic +
poke positions only.

**Base execution trace of the cmpunlocker pokes** (post-DMA; the only epilogues
that run before the hijack):
1. dcb epilogue: canary D[0xffa0] = 0xc0deca7e ✓ (poke 0xf7a0 = dcb's canary slot);
   r6 ← D[0xff84] (fill junk); **PC ← D[0xff8c] = 0x815a** (poke 0xf78c = dcb's ret
   slot); $sp = 0xff90.
2. 0x815a hop 1 (asm:11286-11295): canary D[0xff94] ✓ (poke 0xf794); r10 ← r0;
   r0 ← D[0xff90] = 0x8e18; **PC ← D[0xff98] = 0x815a** (poke 0xf798); $sp = 0xff9c.
3. 0x815a hop 2: canary D[0xffa0] ✓ (dcb's slot re-checked); r10 ← r0 (= 0x8e18);
   r0 ← D[0xff9c] = 0 (poke 0xf79c); **PC ← D[0xffa4] = 0x1fbd** (poke 0xf7a4);
   $sp = 0xffa8.
4. 0x1fbd (asm:2952-2957): r11 ← r10 (= 0x8e18); r10 ← r0 (= 0); its canary compare
   is **register-based** (`cmp b32 $r15 $r9`, asm:2954) and r15/r9 still hold
   0xc0deca7e carried from the dcb/0x815a checks (asm:413/415, asm:11288/11290) —
   this is why the chain passes a canary check with no new stack anchor; r2 ←
   D[0xffa8] (fill); **PC ← D[0xffb0] = 0xffbc** (poke 0xf7b0 = icv's ret slot);
   $sp = 0xffb4.
5. PC = 0xffbc is beyond the annotated IMEM end (0x86ff) — cmpunlocker's on-chip
   continuation is unresolved from this file (open question for B2/R1: real IMEM
   size + content above the booter-load region). Note the trace exits with
   $sp = 0xffb4 = exactly wpr's body position and r10 = 0 (poke 0xf79c's zero,
   delivered through the double shuffle).

Ordering fact used by §6a: inside 0x815a, `mov b32 $r10 $r0` (asm:11291) executes
BEFORE the r0 pop (asm:11295) — one hop moves the OLD r0 into r10 and the popped
D[S] into r0; a two-hop sequence delivers D[S₁] into r10 (what 0x1c0e's argument
needs, asm:2604 `mov b32 $r0 $r10`), a single hop delivers it into r0 only.

The lower poke window 0xff54-0xff78 (writeValue/writeAddr/0xcbd/0x1fbd) is not
consumed by the base trace; under a different `mpopaddret` N-decoding the first
popped PC could instead be D[0xff74] = 0x1fbd or D[0xff88] = 0x10aa — all candidate
first-PC slots are poked, which is presumably how the payload tolerates the
semantic uncertainty. B2's emulator pins which slots actually fire and how
writeAddr/writeValue reach 0x10aa's r10/r11 (asm:1509-1510).

## 5. Required state at each boundary (Q2)

DMEM map (from this asm): 0x500 DMA ctx, 0x510/0x520 DMA descriptors, 0x530 cfg
struct (PLM byte @+4), 0x5f00 0x40c sig/TLV hdr, 0x600 wprMeta copy (256 B),
0x700 request struct (256 B), 0x720 expected sig (32 B), 0x740/0x760 HMAC/key,
0x800 bounce (0x1000), 0x1800 hash buf (0x40), 0x1840 key (0x10), 0x1850/0x1858
desc ptrs, 0x4a00 flag byte, 0x6340 canary, 0xf000-0xfffc return stack.

- **Post-DMA / ROP start**: registers r0-r3 = icv/dcb leftovers (r10=echoed size,
  asm:5040); $sp = 0xff90 at the first hijacked epilogue (dcb ret pop, §4a); canary
  global = 0xc0deca7e (blob). Chain slots = poked stack; every gadget entered
  mid-function needs its canary oracle slot to hold 0xc0deca7e.
- **Success path entry 0x27fa** (verified write): needs r4(b8)==0 (else skips to
  0x2820, asm:3689), wprMeta @0x600 valid (validated earlier in-pass: magic asm:3365,
  verified preset 0xa0a0a0a0 asm:3376, bounds asm:3383), D[0x670]/D[0x674]
  (gspFwWprStart) live, `page_cmd_read`/`sequencer_program_region`/`region_subwrite`
  intact. The write itself (0x27fa-0x2816) re-establishes everything it needs.
- **Boot commit 0x2820-0x2874**: needs ctx 0x530 initialized (cfg_struct_init,
  asm:3294), region idx 6 semantics, 0x1180f8 bits[27:24]==0 (checked asm:3553;
  set_1180f8_bit24 ORs bit24, asm:2532-2537), reg_init_110624 writes 0x110624 block.
- **Lost main tail** (if control never returns to main): 0x80d7-0x8119 runs
  regtable_rw_indexed (3B scratch from 0xd66 at MAIN.6, asm:11221-11230) +
  **set_1180f8_top_nibble 0x1c0e** (finalize boot-vector top nibble, asm:2598) +
  report_status 0x1d0f (MAILBOX0) + secure_teardown 0x7e76. A chain that consumes the
  return path must replicate 0x1c0e's commit or jump to 0x80d7 with the scratch byte
  @D[$sp+0xf] set (MAIN.6 asm:11221-11227 zeroed it, 0xd66 fills it).

## 6. Chain strategy decision (Q1 deliverable)

**Recommended: (a′) hybrid — ROP into the native post-verify success path at 0x27fa,
using the cmpunlocker-style stack image; add explicit gadget calls only for what the
consumed return path would have done (0x1c0e commit, PRI writes via 0x10aa).**

Rationale: P1's success tail (0x27fa-0x2874) is self-contained, re-writes verified
itself (answers plan risk "verify-рут пишет verified сама при skip" — YES, at
  0x27fa-0x280d, asm:3690-3701), programs the sequencer and the boot vector natively,
  and every boundary state is established earlier in the same pass — no manual DMEM
  reconstruction needed. Gadget work is minimal: land PC at 0x27fa with r4=0.

- (b) neutralize verify — weaker: the verifies read computed MACs from
  blob-clobberable stack (ls_sig computed @$sp+0x74 ≈ 0xff9c vs expected @0x720,
  asm:5316-5321), but expected values @0x720 are below bounce (blob can't read/write
  them without a copy gadget); equal-cost to (a′) with more moving parts.
- (c) full manual start via gadgets — highest effort/risk: must replicate
  sequencer + region_subwrite + 0x1b44 + 0x68ed + 0x1c0e + handoff ordering; each
  callee's own canary/ret slots must be pre-forged. Keep as fallback only.

**Top risks:**
1. **Exact first-popped slot / frame offsets** (±0x10): B1 pinned the mechanism but
   not the slot-exact layout; a wrong slot rets into fill 0x4a7 (benign halt — fail
   safe, but no write). Mitigation: B2 parser + mpopaddret-accurate emulation, then
   one bench pass with a single 0x10aa write to a scratch reg.
2. **Canary checks inside the native tail**: entering 0x27fa via ROP leaves
   wpr_main's epilogue canary copy (D[0xffe8], fill-clobbered) != global
   (0xc0deca7e) → __stack_chk_fail → MAILBOX0=0x47 spin AFTER reg_init_110624
   (post-commit — benign if driver tolerates, per cmpunlocker precedent; verify on
   box dmesg discipline).
3. **r4/r3 flags at 0x26c2/0x27f6 come from wpr_desc_validate returns** — a chain
   landing at 0x27fa with r4!=0 silently skips the verified write (bra asm:3689);
   must zero r4 before landing (`clear b8 $r4` gadget or enter at 0x27fa with
   registers pre-set by the preceding pop-shuffle gadget 0x1fbd).

### 6a. (a′) continuation contract + B3 blob layout (round-2)

**Entry contract** — land PC at 0x27fa with r4(b8) = 0 and $sp = S := 0xffb4 (the
wpr_main body position, §4a); the native tail then runs inside wpr's frame exactly
as in the un-hijacked flow:

- r6-sync = 1 and the desc pointer (0x520) are consumed BEFORE the DMA clobber
  arrives (wpr reads 0x118c6c/desc fields at asm:3298-3306, asm:5015-5020), so no
  forged register state is needed at entry — only the forged stack at epilogues.
- The tail's callees (0x3937 / 0x29b8 / 0x1b44 / 0x68ed) frame-descend BELOW S and
  return; every unconsumed poke at 0xff54-0xffb0 is scratch to them.
- Post-tail, wpr's own epilogue (asm:3736-3746) executes with $sp = S: canary @
  D[S+0x34] = D[0xffe8] must equal D[0x6340] (= 0xc0deca7e) — **NEW poke 0xf7e8,
  which cmpunlocker never needs** (it never reaches wpr's epilogue; see §4a risk 2);
  then r6 ← D[S+0x10] = D[0xffc4] (poke 0xf7c4's anchor value doubles as the r6
  restore; r6 is dead afterwards), and **next PC ← D[S+0x20] = D[0xffd4]**, $sp =
  0xffd8. All post-tail slots must therefore live at ≥ S+0x20 (0xffd4).

**B3 blob layout** (blob offset → DMEM 0x800+off → role; deltas vs the cmpunlocker
table marked NEW / re-poked):

| blob off | DMEM | B3 value | role |
|---|---|---|---|
| 0xf7d4 | 0xffd4 | 0x815a | wpr epilogue's next PC → trampoline (cmpunlocker leaves it at fill) |
| 0xf7d8 | 0xffd8 | top-nibble value | 0x815a's r0-pop slot (re-pokes cmpunlocker's `3`) |
| 0xf7dc | 0xffdc | 0xc0deca7e | NEW — 0x815a canary anchor (@ $sp+4, asm:11287-11288) |
| 0xf7e0 | 0xffe0 | 0x1c0e | 0x815a's next PC (re-pokes cmpunlocker's 0x1fbd) |
| 0xf7e8 | 0xffe8 | 0xc0deca7e | NEW — wpr canary anchor (S+0x34, asm:3737-3738) |
| 0xf7f4 | 0xfff4 | 0xccb | optional (main canary slot / regtable_rw_indexed entry) |
| 0xf7f8 | 0xfff8 | terminal | main's ret slot — chain end |

All other pokes keep cmpunlocker values (0xf7c4 doubles as wpr's r6 source; the
0xf754-0xf7b8 window stays as the §4 base-trace / reserved slots).

**⚠ open item for B2/B3 (verified asm fact, not yet designed around):** 0x1c0e's
argument register is r10 (asm:2604), but the single 0x815a hop above delivers the
popped top-nibble value into **r0**, not r10 (r10 ← r0 happens before the pop,
asm:11291 vs asm:11295). Options: double-hop the trampoline — the second hop's
canary anchor is the same S+0x34 slot (0xffe8 ✓ already poked), but its next-PC slot
lands at 0xffec, which collides with 0x1c0e's own canary/ret region — so the final
hop likely wants 0x1c0e treated as TERMINAL: its 0x1180f8 write (asm:2612-2619)
precedes its canary check (asm:2623-2630), so a post-write __stack_chk_fail spin is
tolerable (same discipline as cmpunlocker's terminal spin); or deliver r10 via
another gadget. B2's emulator must settle the exact hop count; B3 must not ship
until r10 = top-nibble value is proven at the asm:2612 write.

## 7. Contradictions vs verify_scheme.md / tree sources (explicit)

1. **Generation**: this asm (GA100, SEC2 booter-load) ≠ tree TU10x sources. Flow
   differs structurally: tree = single-pass `booterLoad_TU10X` (verify_scheme §9.1);
   GA100 = PLM-multiplexed re-entrant orchestrator (0x118c6c gate, ctx 0x530 PLM
   byte, request struct @0x700). §9.3's "shipped executes PRI writes no tree source
   explains" is RESOLVED here: the executor = firmware_load_main mode==0 sig-table
   path (asm:5759-5781) + image_copy_verify TLV path — but the cmpunlocker PRI
   writes specifically ride the sizeOfSignature DMA (§4), which the tree performs at
   `booter_sig_verif_tu10x.c:932-938` to g_bounceBufferB — GA100's analog is
   image_copy_verify 0x37b3 to D[0x800].
2. **verified preset**: tree writes `verified=0` pre-verify (§9.1 step 4) and 0xa0
   post-verify; GA100 REQUIRES host preset 0xa0a0a0a0 (asm:3376-3382, matches
   `kernel_gsp_tu102.c:957` TODO) and re-writes 0xa0a0a0a0 post-verify into the DMEM
   copy then page-writes it to FB (asm:3690-3701) — §9.2's mechanism confirmed but
   the write path differs (DMEM copy + page_cmd_read, not a direct FB DMA).
3. **Signature scheme**: GA100 uses HMAC/SCP sessions (key 0x17d78414) + TLV blob +
   PKA modexp, NOT the tree's RSA-3072-PSS-with-Mp/Rsqr wrapper (§4-5). Route A's
   R3 sign recipe does NOT transfer to this binary; Route B doesn't need it.
4. **Stack bottom limit**: tree `booter.h:159` says 0xC000; this binary runs $sp to
   0xfffc with frames down to ~0xff48 — tree limit doesn't apply.
5. **verify_scheme §8 poke table**: re-verified byte-exact against kernel_gsp.c
   (:6110-6132; reproduced in this doc §4, including the previously omitted
   0xf780 = 0 row) — no discrepancy found; §8's prose transcription of the poke list
   is consistent with the source.

## 8. R16 corrections (2026-09-27, wpr_main re-decode; supersedes items of sections 4/7 where they conflict)

Evidence: fresh decode of wpr_main 0x22ba-0x28a9 in
`community/booter_load_ga100_annotated.fuc5_v2.asm` (lines 3259-3747); gate =
`research/artifacts/session13/r16_gate.json` (9/9); slot map =
`artifacts/session13/rop_chain_r16.json`; trace = `artifacts/session13/rop_chain_trace.md`
rev 9; entropy evidence = `research/r16_entropy.py`.

1. **TWO meta paths, not one**: wpr_main branches at 0x2328-0x2334 on 0x118c6c
   bit0 and the AON args read from 0x118244/0x118248:
   - NORMAL path (bit0==0 AND args zero) -> 0x246a block: page_cmd_write(0x520)
     fetches the meta into DMEM 0x600, V1 magic (0xdc3aae21371a60b3) /
     revision==1 / D[0x60c]==0 checks (err 0x89 on fail), bootCount byte
     D[0x6f1] bit0 -> boot_mode_dispatch, r3 <- 0 (0x25c6), wpr_desc_validate,
     r4 <- 0 (0x25e7) -> region-list subwrites (0x530 x8 loop + 0x548 x4) ->
     r3/r4 branch at 0x26a3/0x26c2/0x26c7 (both zero) -> IMAGE path 0x26cc:
     clear marker D[0x6f8]/D[0x6fc] (0x26fd/0x2700), page_cmd_read,
     chunked_dma_copy (0x2718), image_dma_loader (0x2725), read_10200_bit20 ->
     D[0x4a00], image_copy_verify (0x273c) -> 0x2742 status check -> 0x27fa tail.
     **NO verified-marker check on this path.**
   - RESUME/WARM path (bit0==1 with nonzero args, or bit0==0 with args
     nonzero) -> 0x2342 block: rebuild wprStart (r6:r5 = r4<<8 : r4>>0x18) and
     sysmemRadix3+0x20000 (r2:r3) from the args, WPR2 0x1fa824/28 reprogram if
     stale (0x2373-0x23a5), fetch meta, FULL V1 checks INCLUDING the
     verified-marker check at 0x2418-0x242b (D[0x6f8]==0xa0a0a0a0 &&
     D[0x6fc]==D[0x6f8], else err 0x89) and wprStart/sysmemRadix3
     cross-checks (err 0x8a), bootCount dispatch, r3 <- 0 / r4 <- 1
     (0x2462/0x2464) -> 0x25e9 -> subwrites -> 0x279e (skip the load; resume).
2. **Section 7 item 2 CORRECTED**: the host does NOT need to preset
   0xa0a0a0a0 for the normal boot (the marker check is RESUME-path-only);
   asm:3376-3382 = the RESUME path's check, not the normal path's. The tail's
   marker write (0x27fa-0x2806) lands in the DMEM copy only; B1's "page-writes
   it to FB" (asm:3690-3701) was an INFERENCE that D1 attempts 3/4 DISPROVED
   by measurement (FB meta page watched for the whole boot: verified stayed 0;
   SYSMEM pWprMeta+0xF8 likewise). page_cmd_read's persistence claim is
   therefore rejected: D1 (measured) > B1 (inferred).
3. **D1 paradox dissolved**: stock boots daily AND D1 never sees the marker
   because the operative (NORMAL) path never requires it and never persists
   it. The marker is the RESUME path's re-entry credential; a cold boot
   (driver zeroes the meta every load) always takes the NORMAL path.
4. **Operative-path re-anchor**: image_copy_verify (0x3747) IS the operative
   verify stage for stock and all ROP boots (R10a/R12/R14 entry geometry =
   dcb epilogue sp 0xff3c = the icv sig-DMA call at 0x37b3); firmware_load_main
   (0x3c8f, called at 0x2784) rides the r3!=0 branch only. The section-4
   "P1/P2" shorthand is superseded by the two-meta-path map above.
5. **NO DECRYPT (R16.1)**: image_auth_decrypt (0x2e80) = HMAC + RSA-3072-PSS
   verify only (351 B XOR = PSS maskedDB ^ MGF1 unmask; 351 = 384-32-1 exact);
   ls_sig_verify's SCP key machinery = HMAC key derivation; the shipped
   GSP-RM image is plaintext at rest (entropy anchors 1.3-5.7 bits/byte,
   r16_entropy.py; D1 disassembled the code sections). The "decryption inside
   image_copy_verify" premise (d3dx9, one-line Discord hypothesis) is
   refuted for this vintage; chain v4 == the R14 payload bytes
   (rop_payload_r16.bin, sha256 d8636691...).
