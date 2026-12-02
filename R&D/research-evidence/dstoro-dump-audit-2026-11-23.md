# Danylo Storozhev GA100 FF dump and tool audit (2026-11-23)

## Scope and evidence priority

This report audits the three archives supplied under
`cmp-fuses-dstoro-Danylo_Storozhev/`, with the evidence date kept separate from
filesystem timestamps:

| archive | SHA-256 | evidence date / status |
|---|---|---|
| `cmp170hx-fuse-dumps-20261117.tar.gz` | `68d07e1194b1094ab6f693eac97bd13c7d893549d32038dc67276064ffd507d4` | Captures identify themselves as 2026-11-17. The archive normalizes member mtimes to 1970, so those mtimes have no evidentiary value. |
| `ga100-ff-portable-20261117.tar.gz` | `28e4389165ea7dfe9d05fc4f18be6d0971e1ee4441f46ec699d8617d2e274b6c` | 2026-11-17 release. |
| `ga100-unlock-tools-20261121.tar.gz` | `53859b485a9e72b86c4c16d7504f85aeb3e32d33ce318db5f477a8ae0b22d68c` | Newest package, release 2026-11-21; `VALIDATION.json` says the sources are unchanged from 2026-11-20. |

All paths were checked for absolute paths, `..` traversal and non-regular/non-directory
members before extraction. All 56 extracted files pass their embedded
`SHA256SUMS`. The extracted trees are:

- `research-sources/dstoro-2026-11-17-fuse-dumps/`
- `research-sources/dstoro-2026-11-17-ga100-ff/`
- `research-sources/dstoro-2026-11-21-unlock-tools/`

The dump README dates the captures precisely: pre-burn RIR at
`2026-11-17T15:58:26.457051Z`, before at `16:42:54.486029Z`, immediate
post-program at `16:43:50.008517Z`, and locked cold boot at
`18:01:28.023935Z` ([README.txt](../research-sources/dstoro-2026-11-17-fuse-dumps/README.txt#L1)).
It explicitly says that the cold-boot rows 488–507 differ and that strict
whole-array verification was unresolved ([README.txt](../research-sources/dstoro-2026-11-17-fuse-dumps/README.txt#L12)).

## Executive result

The archive provides strong, internally consistent evidence that one CMP 170HX
permanently appended exactly 16 FF records at rows 294–309 and, after a cold
boot, latched the intended floorsweep and PCIe option values. It does **not**
provide functional tests of 80 GiB HBM, 108 SMs, NVLink traffic or PCIe speed;
the plan labels all of those as predictions/limits itself
([plan.json](../research-sources/dstoro-2026-11-17-fuse-dumps/plan.json#L183)).

The most important new result is negative: a controller `CMD_READ` result in
rows 488–507 is not an invariant “physical OTP row” across DSOV/boot states.
The pre-burn and immediate post-program DSOV=0 captures agree there. The locked
DSOV=1 capture changes all 20 words, with both 0→1 and 1→0 bit transitions,
while the live `IFF_RECORD` remains `0x01fb01e8` (`START=488`, `LAST=507`).
Such bidirectional changes cannot be explained by OTP burns or a monotonic
firmware watermark. The locked 24-word suffix (488–511) is then exactly equal
to the suffix independently captured on all four `ai-ws` cards.

Consequently:

1. rows 294–309 and their latched option effects are good persistence evidence;
2. whole-image equality across DSOV=0 and DSOV=1 is the wrong invariant for the
   488–507 window;
3. RAY and burners must record DSOV, `EN_SW`, software-fusing state,
   `IFF_RECORD`, DEBUG routing and controller entry/exit state with every row
   image and must compare like-for-like planes;
4. a “physical 512-row hash” must not silently treat the state-dependent IFF
   window as immutable OTP evidence.

## Direct observations

### Integrity and coherence

- Each phase has two identical 512-row passes. Their file SHA-256 values are
  `b27965...` (before), `ee672c...` (after program), and `8d4c9c...` (cold boot).
- The canonical little-endian word hashes stored in the backups are
  `ee2b1d52...`, `e9497f2d...`, and `dd88e1f...`, respectively
  ([before backup](../research-sources/dstoro-2026-11-17-fuse-dumps/before/backup.json#L547),
  [post-program backup](../research-sources/dstoro-2026-11-17-fuse-dumps/after-program/backup.json#L547),
  [cold backup](../research-sources/dstoro-2026-11-17-fuse-dumps/after-cold-boot/backup.json#L547)).
- PCI identity, board serial, die coordinates and PROM SHA-256 agree in all
  captures. The PROM image itself is identical in all phases.
- The supplied current 2026-11-21 planner independently recalculates the exact
  included plan (canonical plan SHA-256
  `1704c809fdf3309998dd6a2587a19a98493d41c529001ba8ddf630a79cbdf45a`).

### FF frontier, burn, and persistence

Using the observed record grammar and empirical start `S=222`:

| phase | non-zero FF run | first free `F` | active-IFF start `B` | blank slots `B-F` |
|---|---:|---:|---:|---:|
| before | 222–293 | 294 | 488 | 194 |
| immediate post-program | 222–309 | 310 | 488 | 178 |
| cold boot | 222–309 | 310 | 488 | 178 |

Before→post-program, the **only** changed main-array rows are 294–309. Every
old value is zero and every new value equals the corresponding record in
`plan.json` ([first record](../research-sources/dstoro-2026-11-17-fuse-dumps/plan.json#L195),
[last record](../research-sources/dstoro-2026-11-17-fuse-dumps/plan.json#L315)).
Those same 16 words remain exact after cold boot. The evidence therefore proves
the persistence of these records on this card at very high confidence.

The records decode exactly as
`data[31:16] | block[15:6] | chain[4:0]`, with bit 5 clear. They update chain 1
blocks 5, 6, 7, 8, 11, 12, 14, 15, 16, 19, 20 and 23, then chain 2 blocks 39,
46, 47 and 49 ([plan.csv](../research-sources/dstoro-2026-11-17-fuse-dumps/plan.csv#L2)).

### Latched controls and option shadows

The earlier fresh-RIR backup has the same pre-burn main hash and RIR vector but
observes `DSOV=0`, `EFP=0`, `EN_SW=1`, `SBFE=0`
([pre-burn backup](../research-sources/dstoro-2026-11-17-fuse-dumps/pre-burn-rir/backup.json#L13)).
The later planning backup has `EFP=1` and `SBFE=1` with DSOV still zero. This is
consistent with the documented recovery/sense step, but the archive contains
no command journal that independently proves which command caused it.

The immediate post-program capture remains in the glitched/override context:
`DSOV=0`, `EFP=1`, `EN_SW=1`; the target shadows have not latched yet
([post-program backup](../research-sources/dstoro-2026-11-17-fuse-dumps/after-program/backup.json#L13)).
The cold capture is normal locked state: `DSOV=1`, `EFP=1`, `EN_SW=0`
([cold backup](../research-sources/dstoro-2026-11-17-fuse-dumps/after-cold-boot/backup.json#L13)).

After cold boot, every planned option target is observed:

| class | before | cold | directly established |
|---|---:|---:|---|
| GPC disable | `0x23` | `0x02` | Chain/bit mapping and latched target on this card. |
| TPC disables GPC0..7 | `ff ff 01 00 00 ff 01 01` | `00 ff 00 00 00 00 00 00` | Defective GPC1 remains fully disabled. |
| TPC defective GPC0..7 | `00 ff 00 00 00 00 00 00` | unchanged | Known defective units were not enabled. |
| TPC reconfig GPC0..7 | `00 00 00 01 01 00 00 00` | unchanged | The plan's 108-SM arithmetic retains two reconfigured TPC masks. |
| FBP disable | `0x852` | `0x840` | Target equals the `0x840` defective mask. |
| FBIO / FBPA / ROP-L2 disable | `0xc0330c` | `0xc03000` | Targets equal their defective masks. |
| PES disable | `0x03803f` | `0x000038` | Target equals defective mask. |
| NVLink disable | `7` | `0` | Fuse/shadow mapping, **not** link functionality. |
| PCIe boot Gen23 / Gen3 disable | `1 / 1` | `0 / 0` | Fuse/shadow mapping, **not** negotiated link generation. |
| `DISABLE_GEN3_SPEED` | `1` | `0` | The two candidate bits were burned together; individual identity remains unresolved. |
| `PCIE_MAGIC_BITS_D` | `0x16680000` | `0x00200000` | Whole-word chain mapping and latch are corroborated; need/benefit is not established. |

The source values can be checked directly in the before image
([GPC](../research-sources/dstoro-2026-11-17-fuse-dumps/before/backup.json#L848),
[TPC/defect/reconfig](../research-sources/dstoro-2026-11-17-fuse-dumps/before/backup.json#L1175),
[PCIe](../research-sources/dstoro-2026-11-17-fuse-dumps/before/backup.json#L910))
and the cold image
([GPC](../research-sources/dstoro-2026-11-17-fuse-dumps/after-cold-boot/backup.json#L848),
[TPC/defect/reconfig](../research-sources/dstoro-2026-11-17-fuse-dumps/after-cold-boot/backup.json#L1175),
[PCIe](../research-sources/dstoro-2026-11-17-fuse-dumps/after-cold-boot/backup.json#L910)).

Two important qualifications:

- Clearing candidate chain-2 bits 625 and 633 also changes the unplanned named
  alias `NV_FUSE_OPT_XVE_10B_TAG_REQUESTER_DISABLE` from 1 to 0
  ([before](../research-sources/dstoro-2026-11-17-fuse-dumps/before/backup.json#L1236),
  [cold](../research-sources/dstoro-2026-11-17-fuse-dumps/after-cold-boot/backup.json#L1236)).
  The planner only expects the `DISABLE_GEN3_SPEED` alias. This proves the
  selected bits have at least one additional visible consequence that the
  policy/verification model does not enumerate.
- The inaccessible `KAPPA_INFO` response changes from `0xbadf510e` to
  `0xbadf510c`. Both are BADF poison responses, so the low-bit delta has no
  defensible fuse meaning and must not be called an unintended OTP burn.

### The state-dependent IFF window

The fuse-shadow binary dword at byte offset `0x50` (BAR0 `0x820050`) is
`0x01fb01e8` in before, immediate-post and cold captures. Decoding its two
9-bit indices gives start 488 and last 507.

Nevertheless all 20 controller reads at rows 488–507 change between immediate
post-program and cold boot. Examples:

| row | DSOV=0 immediate post | DSOV=1 cold |
|---:|---:|---:|
| 488 | `0x31208700` | `0x000d56bd` |
| 491 | `0xcea6b9ff` | `0xff7fdffb` |
| 494 | `0x32248201` | `0xffffff8f` |
| 500 | `0x20460110` | `0xfc001fff` |
| 507 | `0xff3cc9b3` | `0xa0802007` |

The complete values begin at line 489 of each row JSONL
([post-program](../research-sources/dstoro-2026-11-17-fuse-dumps/after-program/main-pass1.jsonl#L489),
[cold](../research-sources/dstoro-2026-11-17-fuse-dumps/after-cold-boot/main-pass1.jsonl#L489)).
Some bits clear and other bits set. That is conclusive evidence against treating
this delta as physical OTP programming.

The cold suffix rows 488–511 is byte-for-byte identical to every one of the four
independent RAY captures. Each RAY artifact also observes a stable live
`IFF_RECORD` of 488–507 (for example,
[card 01](170hx-ray-ai-ws-physical-2026-11-17/170hx-ray-0000_01_00_0-physical.json#L2904))
and the same RIR tail word `0xffff0923`
([card 01](170hx-ray-ai-ws-physical-2026-11-17/170hx-ray-0000_01_00_0-physical.json#L8421)).
The five-card agreement is much stronger evidence for the locked-state IFF
view than either corpus alone.

### RIR

The only fresh Danylo RIR acquisition is the pre-burn pair. Both passes are:

```text
ffffffff ffffffff ffffffff ffffffff ffffffff ffffffff ffffffff ffff0923
```

They agree exactly and have word hash
`2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928`
([rir-pass1.jsonl](../research-sources/dstoro-2026-11-17-fuse-dumps/pre-burn-rir/rir-pass1.jsonl#L1)).
This is also exactly the RIR vector on all four `ai-ws` cards.

The before, post-program and cold `backup.json` files **copy that earlier RIR**;
they explicitly say `fresh_readback: false`
([cold backup](../research-sources/dstoro-2026-11-17-fuse-dumps/after-cold-boot/backup.json#L1341)).
Therefore the archive does not prove that RIR remained unchanged after the
burn. It proves only that the same-card pre-burn reference was carried forward.

## What this says about `S`, `F`, `B`, gap and `E`

| proposition | confidence | reasoning |
|---|---:|---|
| The observed Danylo FF history starts at `S=222` | 99% for this image; 95% as a GA100 empirical constant | Rows 194–221 are zero, row 222 begins a dense valid-record stream, replay from 222 reproduces all mapped option shadows, and the same grammar works on the four RAY cards. This is still not the missing descriptor itself. |
| Danylo pre-burn `F=294` | 100% | Rows 222–293 are non-zero valid FF records; row 294 begins the contiguous blank region. |
| Danylo post-burn `F=310` | 100% | Exactly 16 records were appended at 294–309 and persist after cold boot. |
| Active `B=488`, active last=507 in locked state | 99% on the five observed cards | `IFF_RECORD=488..507` plus exact five-card suffix equality. It is a live active window, not proof that every GA100 die has this same boundary. |
| Pre-burn blank gap `B-F=194`; post-burn 178 | 100% conditional on the observed `B` | Direct row count. If a safety convention reserves row 487, usable capacity is one less. |
| Shared descriptor end `E=511` | 85% empirical, 0% as an authoritative recovered descriptor fact | The controller addresses 0–511, locked IFF payload occupies 488–507 and four all-one tail words occupy 508–511; recovered encoders are consistent with 511. The supplied package does not contain the GA100 descriptor proving that 511 is the allocator's end. |
| Row 487 is universally allocatable FF | 0% | The newest Danylo tool deliberately stops at 486, and neither this dump nor the absent descriptor proves universal allocation safety. It is zero on this card, not universally authorized. |

This evidence supports keeping `S=222,E=511` in RAY as an explicitly empirical
hypothesis, not relabeling it as a recovered hardware constant.

## Audit of the newest (2026-11-21) `ga100_ff.py`

### Strong safety properties worth retaining

- Complete two-pass main/RIR captures, time bounds, read-route verification and
  exact controller-address restore
  ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L436)).
- A strict per-stage MMIO write allowlist and a permanent stop latch after an
  access fault ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L322)).
- Durable intent journaling before MMIO writes, per-row pre-read, immediate
  readback, no automatic retry and per-card state ledger
  ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L508),
  [ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L688)).
- Card-specific replay, defect-floor checks, neighbor-bit preservation, device
  identity preservation, a plan bound to the sealed backup, and an exact TTY
  confirmation token
  ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L275),
  [ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L651)).
- The November 21 revision correctly recognizes one observed post-SENSE failure
  mode: TPC disable shadows may clear even though the OTP image is unchanged
  ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L673)).

### Contradictions, gaps, and bugs

1. **Latest cold verification rejects the included real transition.**
   `verify_result()` permits post-cold differences outside rows 222–486 only
   for monotonic FPF changes in 96–221
   ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L770)).
   The supplied successful capture has 20 bidirectional differences at
   488–507. The package therefore cannot mark its own supplied DSOV=0→DSOV=1
   evidence as fully verified. Correct behavior is to compare the FF record
   region exactly, validate the locked IFF window against its own plane/state,
   and report cross-plane suffix differences separately—not waive arbitrary
   changes.

2. **“Physical main array” is overclaimed for rows 488–507.**
   `capture_rows()` records `CMD_READ` outputs without encoding the DSOV/EN_SW/
   IFF-plane qualification in the row type. The evidence proves that those
   outputs are state-dependent. Correct schema must call this a controller row
   view, attach plane/control attestation, and only certify immutable physical
   comparisons within a validated like-for-like state.

3. **IFF is neither captured nor decoded as structured evidence.**
   `IFF_RECORD` is absent from `CONTROL`; `FF_FIRST=222, FF_LAST=486` is a fixed
   conservative policy ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L24)).
   The tool does not bind a plan to the live 488–507 window, parse the IFF op
   stream, validate padding, or obtain descriptor bounds. Fixed 486 avoids row
   487 on this data but is not a universal boundary proof.

4. **RIR post-burn equality is not a measurement.**
   Verification automatically supplies the original `before` backup as the RIR
   reference ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L907));
   `capture()` copies it when a reference is present
   ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L600)).
   The later `current['rir'] == before['rir']` assertion is therefore tautological,
   not a readback. The result flag admits this, but downstream consumers must
   not report it as RIR persistence.

5. **The candidate PCIe bits have an unmodelled alias.**
   The burn changes `XVE_10B_TAG_REQUESTER_DISABLE`, while `stable_options()`
   neither models nor verifies it
   ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L661)).
   All aliases of every touched block should be diffed and classified before a
   plan is considered complete.

6. **Only final-state replay is safety-checked.**
   `validate_plan()` validates the merged final image, not every interruption
   prefix. The executor safely records progress and refuses automatic resume,
   but the planner should also replay every prefix, prove defect floors and
   structural validity at each prefix, and explicitly classify whether a reset
   after each partial record set is survivable.

7. **Invalidation/null semantics are incomplete.**
   `replay()` supports ordinary last-write-wins FF records and rejects bit-5
   words in 222–486, but it does not model the recovered invalidating/null
   record forms. The included card has no such exceptional records in its
   222–293 history, so this does not invalidate this one plan; it does prevent
   treating the tool as a universal GA100 planner.

8. **Functional predictions remain predictions.**
   The 80-GiB value is `8 * (12 - popcount(FBP_DEFECTIVE))` and the 108-SM value
   retains TPC reconfiguration masks
   ([ga100_ff.py](../research-sources/dstoro-2026-11-21-unlock-tools/ga100_ff.py#L257)).
   The dump proves the underlying fuse/shadow values, not HBM addressing,
   stable SM execution, NVLink traffic, or negotiated PCIe generation.

9. **Packaged test claim is only partly reproducible.**
   `VALIDATION.json` claims 84 development tests but ships 26 PCIe emulator
   tests and says private captures are not included
   ([VALIDATION.json](../research-sources/dstoro-2026-11-21-unlock-tools/VALIDATION.json#L1)).
   The 26 packaged tests pass locally. No packaged FF unit tests reproduce the
   claimed remainder.

## Required RAY consequences

1. Preserve the exact five-level access policy and never describe semantic-read
   controller writes as “zero write.”
2. Add a row-view attestation containing at least DSOV, EFP, DFP, `EN_SW`,
   SW-fusing enable, DEBUG/RWL, `IFF_RECORD`, FUSECTRL entry/exit, FUSEADDR
   entry/exit, command counts, two pass hashes and full PCI identity.
3. Split hashes into conventional (`0..221`), empirical FF (`222..F-1`), blank
   gap, active IFF (`B..LAST`), and tail/padding. Retain a whole-view hash, but
   never use it alone as an OTP identity.
4. For planning, compare like-for-like captures; parse the physical/locked IFF
   op stream; keep row 487 reserved until descriptor/collision authority is
   available; and reject cards with exceptional invalidation semantics until
   modeled.
5. Add every named alias whose register value changes when a touched chain
   block changes. A planner must report the `XVE_10B_TAG_REQUESTER_DISABLE`
   side effect rather than silently ignoring it.
6. Replay and validate every partial-program prefix. Produce explicit recovery
   instructions for every possible interruption point, but never auto-resume.
7. Distinguish `fresh RIR read`, `same-card stale RIR reference`, and `RIR not
   observed`. Equality of copied references must never increase certainty.
8. Treat the one-card field mappings as high-confidence empirical evidence, but
   keep the following separate: field mapping, option latch, resource
   enumeration, and sustained functional validation.

## Reproducible read-only checks performed

```text
sha256sum -c SHA256SUMS                 # all three extracted packages: pass
ga100_ff.py plan --backup .../before    # exact 16-record plan reproduced
python3 -m unittest discover -s .../tests -v
                                         # 26/26 packaged PCIe tests pass
```

No command in this audit accessed `ai-ws`, performed MMIO, loaded a kernel
module, changed a GPU, or executed any burn path.

