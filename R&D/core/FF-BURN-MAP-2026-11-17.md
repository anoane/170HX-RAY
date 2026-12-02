# GA100 FF burn map — the burns we attempted, their offsets, and the evidence behind them

> **Superseded PCIe warning (2026-11-23):** the historical `0x0782 → 0x0580`
> block-39 transition below is now experimentally falsified as the correct
> Gen3-speed change. A later isolated cold-boot sequence established bit 9:
> preserve bit 1 and use `0x0782 → 0x0582`. The old `0x0580` values are retained
> only as an immutable record of the earlier attempt, not as current planning
> guidance. See
> [`ga100-latest-lab-burn-sequence-audit-2026-11-23.md`](research-evidence/ga100-latest-lab-burn-sequence-audit-2026-11-23.md).

> ## ⛔ STOP — read this before anything else
>
> **These values were tested on exactly one card: mine.** They worked there. That does **not**
> make them correct, and it certainly does not make this "the right way". Every coordinate,
> every `old → new` value, every defect mask and every record literal below is a single-die
> observation that has never been independently reproduced from zero.
>
> **If you need this to work and have any alternative, wait.** Wait for a published map, for a
> reproduction by someone who did not inherit these notes, or for a card you can afford to
> brick. FF burns are irreversible OTP writes (0→1 only, no undo), and a wrong block value
> does not throw an error — the card boots and is quietly, permanently someone else's problem.
> The honest status of all of this is "it worked for me", which is exactly the phrase you should
> distrust most.
>
> Treat the tables as **field notes, not a recipe**. Derive your own records from your own
> capture (§5), burn only on a card you accept losing, and assume any line here is wrong until
> you have verified it yourself.

Status 2026-11-17. Consolidates the burn set burned on our die (GPU-cce31172, CMP 170HX 8 GB →
A100 80 GB PCIe), the community set (CMPGlitch, second independent die), the A100 differential,
and the ffcalc field map. Everything here is **GA100-specific**; the *offsets* and the *intent*
are *believed* to generalize to other GA100 dies, the *old values*, *defect masks* and *row
numbers* do not. Confidence is limited by n = 1 end-to-end card; corroboration on a second die
(field coordinates only, §4 E5) is not a controlled reproduction.

Sources in this repo: `ff-burn-table-2026-11-15.md`, `ff-sequence-runbook-2026-11-15.md`,
`ff-sequence-manifest.json`, `ffcalc-run-2026-11-14/ff-records-by-function-2026-11-15.md`,
`a100-identity-plan-2026-11-15.md`, `TUTORIAL-170hx-to-a100-ecc-2026-11-16.md`,
`community-crosscheck-2026-11-16.md`, `community-handover-2026-11-16/CMPGlitch/cmp_burn.md`,
`ecc-ff-investigation-2026-11-15.md` (ECC/`FEAT_READOUT_0` differential, the `0x820000–0x826000`
aperture),
`upstream/ffcalc/ffcalc/optionmap.py`, `a100-80g-fuse-diff-2026-11-15.json`,
`cmp170hx/docs/hardware/fuses-and-otp.md`, `ga100vfi/.../ga100-options.json`.

---

## 0. Vocabulary: row is not offset

| Thing | Meaning |
|---|---|
| **FF / IFF / RIR** | Fuseless-append record in the option stream / the mapped (IFF) variant / the RIR redirect macro. We only ever burn FF in the **main array**. |
| **FF row** | A slot in the OTP main array, rows **222–487** are the FF pool (measured on our die via `IFF_RECORD`; ffcalc's `optionmap.py` constant `FF_ROW_MAX = 486` disagrees by one — our burn tools accept 487, measure your own boundary). Rows 222+ are *appended records*, replayed in row order. Rows 0–221 are hard rows (die trim + defect data). |
| **FF offset** | The logical coordinate: **chain** (1 = TOP_FS floorsweep/compute/memory/NVLink, 2 = CHIPLET_LOGIC/PCIe/identity) + **16-bit block index** + **bit inside the block**. This is the card-independent part. |
| **Option word** | The `0x82xxxx` readout register that the fuse replay produces at boot (e.g. `OPT_GPC_DISABLE 0x820350`). Read-only in normal operation; writes bounce. The burn is the only transport. |

Record encoding (32 bits):

```
bits[31:16] = 16-bit data word — the *whole* new value of that block
bits[15:6]  = block index (0..1023)
bit  5     = kind: 0 = FF (main array), 1 = IFF. ff-burn forces 0.
bits[4:0]  = chain (1 or 2)
```

Replay semantics, and why they drive every rule below:

* **last-wins per (chain, block)** — a later row replaces the block *entirely*; it does not OR.
  So every record's `new` must already contain the union of **all** fields living in that block,
  including unknown/unpublished bits (preserve them from the old value).
* **straddling fields** — a field wider than one block needs every touched block written
  consistently. ffcalc's straddlers: `fbio` 5–6, `fbpa` 6–8, `rop_l2` 19–21, `pes` 15–17,
  `tpc_gpc0` 11–12, `tpc_gpc2` 12–13, `tpc_gpc4` 13–14, `tpc_gpc6` 14–15.
* **append-only undo** — burn only blank rows; restore = later rows carrying the old block values.
  Never "unburn"; OTP is 0→1.

Row/pool facts measured on **two independent dies**:

* factory FF records: **71 nonzero rows, 222–292** (DEVID at 285/286, FBP at 280, etc.);
  first blank row 293 on both (ff-burn.py `BLANK_LO..BLANK_HI = 293..487`).
* FF pool end is *measured*, not assumed: read `IFF_RECORD 0x820050`
  (START bits 8:0, LAST bits 24:16). Ours: FF ends at 487, IFF occupies 488–507.
  External reports have seen the pool end as low as **row 331** — always measure.

---

## 1. Register offsets needed to write at all (per session, volatile)

The FF block is writable only in the glitch ("Goldilocks") state. The burn tool only *verifies*
these; reaching them is the glitcher's job.

| Register | Offset | Required value | Note |
|---|---|---|---|
| FUSECTRL | `0x820000` | IDLE `0xE0040000`, cmd bits 0 | write sequence below |
| FUSEADDR | `0x820004` | target row | |
| FUSEDATA | `0x820008` | — | read-back row data |
| FUSEWDATA | `0x82000C` | record | write-only to us |
| DEBUGCTRL | `0x820060` | bit1 RWL = **0** | 0 = main array, 1 = RIR macro (wedge risk) |
| CRC_STATUS | `0x820070` | `0x55` | glitch fingerprint |
| EFP (ENABLE_FUSE_PROGRAM) | `0x820078` | `1` | not shadowable; produced by SENSE_CTRL |
| DSOV (DISABLE_SW_OVERRIDE) | `0x820084` | `0` | glitch fingerprint |
| EN_SW_OVERRIDE | `0x820040` | write `1` | per session |
| OPT_SECURE_FUSE_WDATA_WR_SECURE | `0x82048C` | write `0` | opens FUSEWDATA_PLM; redo each session |
| FUSEWDATA_PLM | `0x8200F4` | `0xFFFFFFFF` | volatile, resets on power-cycle |
| FUSECTRL_PLM | `0x8200F8` | `0xFFFFFFFF` | |
| SBFE (SECURED_BURN_FEATURE_ENABLE) | `0x821108` | `0` | glitch + shadow |
| IFF_RECORD | `0x820050` | — | read START/LAST = FF-pool boundary |
| BAR0 length | `0x95D000` | — | mmap `/sys/bus/pci/devices/<BDF>/resource0` |

Per-record burn sequence: `FUSECTRL=0` → `FUSEADDR=row` → `FUSEWDATA=record` → `FUSECTRL=2`
(CMD_WRITE) → poll IDLE → `CMD_READ` compare. **A dropped write returns no error** (row stays
blank, controller returns to idle) — hence the no-op gate (below). Read-back is only trustworthy
after a cold boot, because arming kills raw readback.

Never re-glitch a card that is already glitched (wedged a 170HX on 2026-11-14). Cycle:
stock → glitch → **one** row → cold boot → verify.

---

## 2. The offset map (the generalizable part)

`global bit` = chain-1/2 bit index; block = `bit / 16`, bit-in-block = `bit % 16`. The published
map is **23 fields out of 672 option words** (ffcalc `optionmap.py`); everything else is unknown,
so never zero a block you do not fully understand.

### Chain 1 — floorsweep, compute, memory, NVLink

| Option field | bit | w | blocks touched | readout | gates | defect source |
|---|---|---|---|---|---|---|
| `fbio_disable` | 83 | 24 | **5, 6** | `0x82036C` | FBIO per FBP | `FBIO_DEFECTIVE 0x8205D4` |
| `fbpa_disable` | 107 | 24 | **6, 7, 8** (b8 bits 0–2 = field bits 21–23) | `0x820368` | FBPA per FBP | `FBPA_DEFECTIVE 0x8205D0` |
| `gpc_disable` | 131 | 8 | **8** | `0x820350` | GPC 0–7 | `GPC_DEFECTIVE 0x8205C4` |
| `tpc_gpc0_disable` | 187 | 8 | **11, 12** | `0x820760` | TPC 0–7 of GPC0 | `TPC_GPC0_DEFECTIVE 0x8205C8` |
| `tpc_gpc1_disable` | 195 | 8 | **12** | `0x820764` | GPC1 TPCs | `0x820508` |
| `tpc_gpc2_disable` | 203 | 8 | **12, 13** | `0x820768` | GPC2 TPCs | `0x82050C` |
| `tpc_gpc3_disable` | 211 | 8 | **13** | `0x82076C` | GPC3 TPCs | `0x820514` |
| `tpc_gpc4_disable` | 219 | 8 | **13, 14** | `0x820770` | GPC4 TPCs | `0x820564` |
| `tpc_gpc5_disable` | 227 | 8 | **14** | `0x820774` | GPC5 TPCs | `0x8205AC` |
| `tpc_gpc6_disable` | 235 | 8 | **14, 15** | `0x820778` | GPC6 TPCs | `0x820B84` |
| `tpc_gpc7_disable` | 243 | 8 | **15** | `0x82077C` | GPC7 TPCs | `0x820B80` |
| `pes_disable` | 251 | 24 | **15, 16, 17** | `0x820690` | PES per SM engine | `PES_DEFECTIVE 0x820698` |
| `fbp_disable` | 307 | 12 | **19** | `0x820364` | FBP 0–11 | `FBP_DEFECTIVE 0x8205CC` |
| `rop_l2_disable` | 319 | 24 | **19, 20, 21** | `0x8202C4` | ROP/L2 slices per FBP | `ROP_L2_DEFECTIVE 0x8205E8` |
| `nvlink_disable` | 368 | 3 | **23** (bits 0–2) | `0x820684` | 3 NVLink links | `NVLINK_DEFECTIVE 0x82068C` |
| `sys_pipe_disable` | 372 | 8 | **23** (bits 4–11) | `0x8203A4` | SYS_PIPE/partition topology only; media and ECC have independent policy/security/power/firmware dependencies | `SYS_PIPE_DEFECTIVE 0x8203AC` |

Note block 23 bit3 is **not part of either field** — it is retained as-read (it stayed set in our
record `0x0fef → 0x0008`). Block 8 bits 0–2 carry `fbpa` bits 21–23; bits 11–15 are unmapped
(unknown) — our gpc record `0xf91e → 0xf806` keeps them untouched. This is the whole-block-value
rule in action.

### Chain 2 — PCIe and identity

| Option field | bit | w | blocks touched | readout | gates |
|---|---|---|---|---|---|
| `pcie_devida` | 593 | 16 | **37, 38** (bit0 of 38) | `0x8204D8` | DEVIDA = fused devid, stored as `devid << 1` |
| `pcie_devidb` | 609 | 16 | **38, 39** (bit0 of 39 = MSB) | `0x82056C` | DEVIDB, same encoding |
| `disable_gen3_speed` | b39 bit1 **and** bit9 | 1 each | **39** | `0x820250` | Gen3 speed cap (which of the two the readout bit is: unresolved → clear both) |
| `pcie_magic_gen4_dis` | b47 bit3 | 1 | **47** | `0x820520` bit25 | MAGIC_BITS_D[25] Gen4 speed flag |
| `pcie_boot_gen23_dis` | b49 bit6 | 1 | **49** | `0x82057C` | boot policy Gen2/3 |
| `pcie_boot_gen3_dis` | b49 bit7 | 1 | **49** | `0x820580` | boot policy Gen3 |

DEVID detail that generalizes: the fused field stores `devid << 1`, so `0x20C2 → 0x4184` and
`0x20B5 → 0x416A`. devida = b37[1:15] + b38[0], devidb = b38[1:15] + b39[0]. Writing b37 and b38
is sufficient **only because both target devids have bit15 = 0** (0x20B5); a target with bit15
set would also require a b39 record.

### Known option words that are NOT FF-burnable / not in the map

| Word | readout | Why not |
|---|---|---|
| `ECC_EN` | `0x820228` | regular-fuse / POR-latched. Differential matching identified no FF backing in the mapped subset; this does **not** prove that no physical FF/IFF coordinate exists. One working ECC route used the **InfoROM EEN request + boot ECC write block + VBIOS overrides**, not a demonstrated ECC burn. |
| `SKU_ID` | `0x821060` | not needed for identity (driver keys off PCI devid); no known FF coordinates. |
| `SS_*` (SM speed select) | `0x820224` (`SS_DP`), `0x82059C` … `0x8207EC` | throttle survives conversion; defeated at runtime by the `FEAT_OVR` / gpu-unlock path, not by a burn. |
| `NV_FUSE_OPT_NVDEC_DISABLE` | `0x820378` | own fuse (`0x1F`), independent of `sys_pipe`; FF backing unknown, never burned. |
| `NV_FUSE_OPT_PCIE_LANE_DIS` | `0x820394` | read 0 — no lanes fused off, nothing to burn. |
| `NV_FUSE_OPT_DEV_SW_OVERRIDE_DIS` | `0x820584` | not part of this unlock. |
| `FEAT_OVR_*` block | `0x8238xx` | runtime override aperture, not an FF replay source. |

Also treat as *unknown, don't zero*: all bits of blocks you have not decoded (the map is 23/672).

---

## 3. The concrete burns

### 3a. Our die (GPU-cce31172): 19 rows, all cold-boot verified

| # | Row | c/b | old → new | record | intent |
|---|---|---|---|---|---|
| proof | 293 | 1/19 | `0x4290 → 0x4290` | `0x429004c1` | chain-1 write proof (duplicate of factory row 280) |
| mem | 294 | 1/19 | `0x4290 → 0x4200` | `0x420004c1` | `fbp_disable 0x852→0x840` (enable FBP 1,4) |
| mem | 295 | 1/6 | `0x6601 → 0x0601` | `0x06010181` | `fbpa_disable 0xc0330c→0xc03300` (b6 bits 13–14; fbio bits at b6 0–2 unchanged) |
| mem | 296 | 1/7 | `0x0198 → 0x0180` | `0x018001c1` | `fbpa_disable →0xc03000` |
| mem | 297 | 1/5 | `0x9867 → 0x8007` | `0x80070141` | `fbio_disable →0xc03000` |
| mem | 298 | 1/20 | `0x1986 → 0x1800` | `0x18000501` | `rop_l2_disable 0x330c→0x3000`; b21 keeps bits 22/23 → option `0xc03000` |
| sm | 299 | 1/8 | `0xf91e → 0xf806` | `0xf8060201` | `gpc_disable 0x23→0x00` |
| sm | 300 | 1/11 | `0xf800 → 0x8000` | `0x800002c1` | `tpc_gpc0_disable 0xff→0xf0` |
| sm | 301 | 1/12 | `0x0fff → 0x0000` | `0x00000301` | GPC0 keeps TPC4 defective `0x10`; GPC1/2 → 0 |
| sm | 302 | 1/14 | `0x0ff8 → 0x0000` | `0x00000381` | GPC5/6 → 0 |
| sm | 303 | 1/15 | `0xf808 → 0x0000` | `0x000003c1` | GPC7 → 0; `pes_disable 0x3803f→0x38020` (clears pes bits 0–4, b15 bits 11–15) |
| sm | 304 | 1/16 | `0x1c01 → 0x0000` | `0x00000401` | `pes_disable 0x38020→0x0` |
| nv | 305 | 1/23 | `0x0fef → 0x0008` | `0x000805c1` | `nvlink_disable 0x7→0`, `sys_pipe_disable 0xfe→0`; bit3 kept |
| pcie | 306 | 2/39 | `0x0782 → 0x0580` | `0x058009c2` | Gen3 speed bits 1+9 |
| pcie | 307 | 2/47 | `0x0059 → 0x0051` | `0x00510bc2` | MAGIC_D[25] |
| pcie | 308 | 2/49 | `0x00e4 → 0x0024` | `0x00240c42` | boot Gen23/Gen3 |
| id | 309 | 2/37 | `0x4184 → 0x416a` | `0x416a0942` | DEVIDA `0x20c2→0x20b5` |
| id | 310 | 2/38 | `0x4184 → 0x416a` | `0x416a0982` | DEVIDB `0x20c2→0x20b5` |
| proof | 311 | 2/46 | `0xa000 → 0xa000` | `0xa0000b82` | chain-2 write proof (parked in an unplanned block) |

Net option words: `fbp 0x840`, `fbpa 0xc03000`, `fbio 0xc03000`, `rop_l2 0xc03000`,
`gpc 0`, TPC all 0 except GPC0-TPC4 `0x10`, `pes 0`, `nvlink 0`, `sys_pipe 0`,
`devida = devidb = 0x20b5`, Gen3/Gen4 gates clear.

Row 311 is burned **before** the real records (burn order ≠ row order), and lives in block 46
which the plan never touches, so last-wins cannot collide with it. A no-op in a block you *do*
plan to write later is only safe if it is burned earlier.

### 3b. Community die (CMPGlitch, 20 rows 293–312)

Same field coordinates, different row packing, plus two burns we deliberately did **not** make:

| Their change | rows | verdict |
|---|---|---|
| memory+SM merged, PES completion pass, NVLink at 308 | 293–304, 308 | same block offsets; one intent difference: their NVLink row `0x0fef → 0x0fe8` **preserves `sys_pipe_disable`**, ours (row 305) cleared it too |
| `block47 → 0x0000` **and** `block46 0xa000→0x8000` to clear MAGIC_D bits 19/22/26/28 | 309–310 | **not universal.** On the A100-DevInit path our card trains Gen4 x16 while `MAGIC_D = 0x14680000` (all four "extra" bits still set). It gates LnkCap advertisement on the CMP VBIOS only. Do not chase "A100-exact MAGIC_D". |
| DEVID at rows 311/312 | 311–312 | identical records (`0x416a0942`/`0x416a0982`) |

---

## 4. Why the offsets are believed correct

We have eight kinds of evidence; no single item carries the whole map.

**E1 — write proof (no-op).** Burn a block's *current* value into a blank row, cold boot:
readback equals the record **and** devid/SM/memory are unchanged. This proves the chain,
block and data fields are where we think they are, and that the write path actually lands
(a silently dropped write is a real failure mode). Only after this does any functional burn run.

**E2 — cold-boot readback of every record.** All 19 rows on our die read back their exact
32-bit value after a full power cycle (per-row cold-boot discipline is documented for our card).
Their 20 rows are published as the burned reference with guarded read-back after each
`CMD_WRITE`; their per-row cold-boot discipline is not stated in their record, so treat that
half as one-session evidence, not per-row proof. The fuse controller replays what was written;
nothing else could produce that word.

**E3 — decode against other fields in the same block.** ffcalc re-encodes each planned record
from `(chain, block, new)` to the identical literal (13/13 manifest records, 19/19 rows of the
§3a table, and 20/20 community records re-encoded in the 2026-11-17 audit), and decoding the
post-burn block state yields the *intended option
words*, not something else. Example: b19 `0x4290→0x4200` decodes to `fbp_disable 0x852→0x840`
and leaves the co-resident `rop_l2` bit0 at 0; b20 `0x1986→0x1800` decodes `rop_l2 0x330c→0x3000`.

**E4 — differential against genuine A100 silicon.** Decoding our FF records with the same field
definitions reproduces the A100 reference aperture for the floorsweep and policy fields
(`a100-80g-fuse-diff-2026-11-15.json`: `FBP_DISABLE 0x840`, `FBPA/FBIO 0xC03000`,
`GEN23/GEN3_DIS 0`; `DEVIDA 0x20b5`). Two deliberate non-matches: our `MAGIC_D` stays
`0x14680000` vs the reference's A100-exact `0x00200000` (we only cleared bit 25 — see §6), and
the reference's `DEVIDB` reads `0x20f5`, a different strap/SKU than our `0x20b5` (our both-
`0x20b5` choice is validated by enumeration and nvflash acceptance, not by this diff). The same
check *failed outright* for `ECC_EN` and `FEAT_READOUT_0` — those halves match no FF block, which
is exactly why ECC stayed out of the burn list. A wrong map would fail on the fields we already
know before it got as far as ECC.

**E5 — independent second die.** The community bundle's factory dump (`tools/ff.json`) vs ours:
71 nonzero factory rows each, 69 shared decoded keys, **all 16 chain-1 keys identical and all
functional chain-2 keys identical** (devid 37/38, gen3 39, magic 46/47, boot 49, 18–23, 75/77/78/81);
all 37 differing keys are chain-2 trim/calibration blocks. Same `GPC_DISABLE 0x23`,
`FBP_DISABLE 0x852`, `DEVID 0x20C2`, `FBP_DEFECTIVE 0x840`, and their burned records reproduce
our records at the same (chain, block). Two dies, same product-line fuse pattern.

**E6 — functional consequence, including a counterfactual that can fail.**
* memory: `80 GiB` becomes allocatable *above* 64 GiB (`hbmprobe` at offsets > 64 GiB — the
  earlier Gate-5 "pass" was invalid precisely because it sat inside pre-existing memory);
  FBPA/FBIO/ROP options read the A100 values; a single `0x420004C1` append is provably
  *incomplete* — all three 24-bit masks must be cleared (row 294 alone does not do it).
* compute: masks decode to `74 → 126 SM` on our die and match the driver's native count trend
  (122 stock, 126 with the TPC-reconfig override). Counterfactual: the community's pass 1
  (SMs on, PES/ROP still off) caused a deterministic GSP boot fail `0x55 / progress 0x1`;
  completing PES/ROP fixed it. A wrong bit would be inert, not deterministically fatal — so the
  PES/ROP block offsets are proven by a failure mode.
* PCIe: post-burn shadows read 0 (`0x820250`, `0x82057C`, `0x820580`); link trained Gen3 x16,
  then Gen4 x16 with measured bandwidth (ours 25.28/26.39 GB/s, theirs 26.76/26.67).
* identity: cold boot enumerates `10de:20b5`; the boot gate is VBIOS-devId-vs-fused-devId, so
  with fuses at `0x20b5` nvflash accepts the genuine A100 ROM in-band. Two dies, same result.
* sys_pipe (weakest): MIG enumerates after the burn; media engines do **not** revive (NVDEC has
  its own unburned fuse). So the effect we claim is only MIG enumeration.

**E7 — option-word reads don't lie.** The `0x82xxxx` option words are post-replay fuse reads;
they are read-only/latched in normal operation (writes bounce), so a value matching the burned
intent after a cold boot is replay evidence, not a caching artifact.

**E8 — straddle math is self-consistent.** Fields that cross block boundaries were checked both
ways: writing the blocks and decoding returns the intended field value; unrelated bits in those
blocks keep their old values (b8 `0xf91e→0xf806`, b23 `0x0fef→0x0008`).

---

## 5. If you still choose to try another card — how to derive it yourself

1. **Capture first.** Full 512-row read (rows 0–221 included — the defect data lives there) and
   `0x820000–0x826000`. Verify the FF pool boundary from `IFF_RECORD 0x820050`. Read every
   `*_DEFECTIVE` word and every `*_DISABLE` word listed in §2.
2. **Target = `_DEFECTIVE`, not zero.** For each partition mask:
   `new_disable = defective_mask`. Never clear a bit that is in `_DEFECTIVE`: those partitions are
   binned out, and enabling one buys capacity/compute that may silently corrupt rather than run.
   (Our 80 GiB target is the ceiling precisely because FBP 6/11 are defective.)
   Known 8 GB Hynix binning, cross-checked on the two dies: `FBP 0x840` (6,11) and
   `FBPA/FBIO/ROP_L2 0xC03000` (12,13,22,23) are **identical on both**; GPC/PES/SYS_PIPE
   defective are `0` on both; **TPC differs** — our die has `TPC_GPC0_DEFECTIVE = 0x10` (TPC4,
   → 122 SM stock), theirs has no defective TPC (→ 128 SM). That pattern is *not* guaranteed for
   your die — derive it.
3. **Compute the whole block value.** Start from the current 16-bit block, replace only the bits
   of fields you own, keep every other bit. `new_block = (old & ~field_mask) | (target << bit_in_block)`.
   A field touching several blocks must be written in all of them consistently.
4. **Only blocks whose `new != old` need a row** — one record per block per chain; each row is
   one block. (Our plan: 5 memory blocks + 6 compute + 1 NVLink + 3 PCIe + 2 identity = 17
   functional rows, plus 2 proof rows. Community cards can need different sets because their
   defect masks differ.)
5. **Choose target identity.**
   * Route A (keep `0x20C2`, no VBIOS flash): floorsweep + PCIe + NVLink only.
   * Route B (A100 identity): additionally DEVIDA+DEVIDB → target devid, then flash a genuine
     A100 ROM. `SKU_ID`, `ECC_EN`, `SS_*` are **not** part of it.
6. **Simulate.** Run ffcalc `sim`/`generate` on the capture, confirm every decoded field equals
   the target and no block outside the plan moves.
7. **Burn one row per cycle, no-op gate first.** No-op in a block the plan never touches, burned
   *before* the real records; cold boot; readback verify; devid/SM unchanged. Only then start.
8. **Functional proof after each stage**, in this order: memory capacity *above 64 GiB*
   (allocate/copy at an offset > 64 GiB), SM count + soak, Gen3/Gen4 train + bandwidth,
   identity enumeration, then VBIOS/InfoROM.
9. **Keep restores on paper before you start**: old block values for every touched block,
   appended at rows above your highest burn (ours ≥ 312), full SPI dump, programmer on standby.

### SM arithmetic (sanity bound, not proof)

`SMs = Σ over enabled GPC × enabled TPC in that GPC × 2`. Our die: `74 → 126` (ceiling), stock
driver reported 122, override 126. A zero-defect die: `128`. A `126` result is therefore
consistent with our masks; a `128` on a die with any `TPC_x_DEFECTIVE` bit set would mean the
mask was cleared wrongly.

### If you must burn a field not in the 23-field map

The proven method (CMPGlitch, for MAGIC_D) is empirical, not documentary: in the glitch window,
shadow the readout word (e.g. `0x820520`) to the candidate value and observe the effect
(LnkCap/Gen4), then bisect through FF blocks while reading the live word back; burn only after
the shadow test shows the bit gates what you think. Never infer a block coordinate from the
option-word *address* — there is no published address→FF-block table.

---

## 6. What is NOT established (do not copy these as fact)

| Item | Status |
|---|---|
| `disable_gen3_speed` **which bit** (b39 bit1 or bit9) | unresolved upstream; both are cleared by named exercised profiles and Gen3/Gen4 trained there. The individual aliases remain unresolved, so clearing both is **not globally safe** and must remain profile/baseline bound. |
| Gen4 "four extra MAGIC_D fuses" | **refuted as universal** (measured counterexample: our card Gen4 with `0x14680000`). Die/BIOS-path-specific, not a GA100 rule. |
| `sys_pipe_disable` | MIG enumerates; media engines unproven; NVDEC's own fuse is not burned (FF backing unknown). |
| NVLink | fuse freshly cleared, but bring-up needs U11 bridge + ROM-check bypass; never tested. Necessary, not sufficient. |
| Map completeness | 23 of 672 option words are mapped. A working subset, not a proven-complete fuse map. |
| ECC via FF | No backing was identified in the mapped/differential subset; a physical FF/IFF coordinate is unconfirmed. Working ECC route is InfoROM EEN + boot ECC write block + VBIOS overrides. |
| SM count | die-dependent: 122 (ours) vs 128 (zero-defect community die). Mask arithmetic gives the ceiling, not the driver's number. |
| Card-specific `old` values, defect masks, rows | per-die. The `0x23` GPC mask was seen as `0x13/0x25/0x45/0x15/0x85/0xa8` on other dies. |

---

## 7. One-line summary

Burn **no** field by copying an option-word address: derive `(chain, block, bits)` from the
capture, target `_DEFECTIVE`, write whole 16-bit blocks into blank FF rows one per cold-boot
cycle, prove the write with a no-op, and validate against cold-boot readback plus a functional
consequence. The offsets are the map; rows and old values are the card.
