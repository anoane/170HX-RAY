# Goal: persistent `DSOV=0` without OTP programming

## Controlling 2026-11-28 negative-result addendum

This goal remains unsolved. The fetched ffcalc `e28e03a`, pico console
`e9e9a33`, darkmaniac `f422f80`, cmpunlocker `8b6c556` and esp32-ga100vfi
`37d14e9` revisions provide no independently demonstrated fuse, IFF record,
earlier predicate or reset-domain policy that makes `DSOV=0` persistent. The
new planner profiles and raw observations do not change the bounded negative
firmware result below.

Sealed-v3 now requires exact equality with the entire held 512-row image after
arming. That prevents an altered IFF/suffix plane from being silently rebound;
it does not make DSOV persist. A module reload clears only software poison, and
an inert-then-arm trace describes two irreversible commands without executing
them. Neither is a reset-domain result. P0/P1 same-powered-frame retention must
not be promoted to P2–P6, and the confidence remains **92% for absence in the
bounded inspected boot corpus but only 45% for global absence** because opaque
hardware/secure paths remain. See
[`../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md`, Section 55](../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md#55-2026-11-28-final-440-hardening-and-release-closure).

## Superseded 2026-11-26 source addendum

This remains unsolved. The expanded current planner and report modes do not
add a volatile executor or evidence for an earlier persistent bypass. A
same-powered-frame glitch result, EN_SW selection, IFF review record or
candidate OTP manifest must not be promoted to P2–P6 persistence. The current
planner/NVLink/NVENC correction is orthogonal and is recorded in
[`xray-followup-planner-nvlink-nvenc-report-2026-11-26.md`](./xray-followup-planner-nvlink-nvenc-report-2026-11-26.md).

Snapshot: 2026-11-23 (Europe/Rome)  
Status: unsolved beyond a powered glitch session  
Execution in this repository: observation, bounded boot-chain reverse
engineering and offline planning only

XRAY 4.0.0 preserves this boundary. Its current complete package contains no
held-glitch specimen and explicitly records `glitch-read` unavailable with
`fabricated=false`. Neither ABI-6 migration nor an offline manifest is evidence
that DSOV=0 persists across reset or power loss.

## Controlling earliest-skip result

The dedicated
[`ga100-dsov-earliest-persistent-bypass-addendum-2026-11-23.md`](./ga100-dsov-earliest-persistent-bypass-addendum-2026-11-23.md)
found no earlier persistent fuse or policy predicate that skips DSOV population
in the retained GA100 ROM/FWSEC/Booter/GSP corpus. Confidence is **92% for this
bounded negative** and only **45% for global absence**, because opaque hardware
ROM/secure paths remain. Two RIR force-zero repairs are real but unavailable on
the owner cards and repair the sampled value rather than proving an earlier skip.
The physical-IFF EN_SW arithmetic lead is 8% as a lead and 0% as a safe action;
it cannot be treated as a method to set DSOV status zero.

## Exact target

“Persistent” must name a reset domain. The useful target is not merely one read of
`DISABLE_SW_OVERRIDE_STATUS == 0`; it is a repeatable state in which the same card
retains `DSOV=0`, clean fuse parsing and the required privilege state across the
specific transition being tested.

| Class | Transition | Evidence as of this snapshot | Confidence |
|---|---|---|---:|
| P0 | repeated reads in one powered frame | observed/reported | 90% |
| P1 | `SENSE_CTRL` in the same powered frame | observed/reported; EFP can return while DSOV remains zero | 90% |
| P2 | GSP/SEC2 reset | not isolated | 10% |
| P3 | PCIe FLR | not isolated | 5% |
| P4 | PEX/secondary-bus reset without slot/AUX loss | not isolated | 5% |
| P5 | host warm reboot while slot/AUX remains powered | not isolated | 5% |
| P6 | true slot/AUX power removal | no demonstrated persistence | 0–5% |

The 2026-11-20 Discord request for persistent DSOV is itself phrased as an
unsolved goal, not a result (`discord-priority-audit-2026-11-23.md`, section 1;
message `1573476663977713806`). Same-session survival must never be promoted to
cold-power persistence.

## Strongest current evidence

1. A DSOV-status read does not itself re-sense the physical source, and a
   `SENSE_CTRL` operation reportedly restores EFP without restoring DSOV to one.
   This is direct GA100 glitch-session evidence, but no raw reset matrix was
   attached. Confidence: **90% for P0/P1**. Discord messages
   `1572275994755072152`, `1572278681122897931`, and Kate's message
   `1570921189696610384`; see
   [`discord-priority-audit-2026-11-23.md`](./discord-priority-audit-2026-11-23.md).
2. Danylo's 2026-11-17 package contains a glitched view with `DSOV=0`, later
   `EFP=1`, and an immediate post-program capture still at `DSOV=0`. Its locked
   cold capture is `DSOV=1`. This supports session retention and directly
   disproves cold persistence for that run. Confidence: **99% for those captured
   states**, **0% that it establishes the command which caused the transition**.
   See [`dstoro-dump-audit-2026-11-23.md`](./dstoro-dump-audit-2026-11-23.md).
3. Rows 488–507 change bidirectionally between the glitched `EN_SW=1` controller
   view and locked `EN_SW=0` cold view even though `IFF_RECORD` stays 488–507.
   Therefore a whole-array equality test across those planes is invalid. The
   FF record region must remain identical; the active IFF window must be compared
   only against a like-for-like plane. Confidence: **99% for that card**.

The strongest implementation evidence maps DSOV to conventional primary row 0 bit 5
and redundant row 1 bit 5; the status register is read-only. Software IFF is volatile
SRAM loaded through `EN_SW_OVERRIDE`, range, controller address/data and a trigger;
the sequence explicitly clears enable/range and requires a fundamental reset for
resense. Confidence is **98% for the implementation model, 0% that it proves a
non-OTP cold-persistent setting**. The only presently plausible non-OTP persistence
strategy is operational replay by an early trusted/exploited writer on every boot or
reset. That can reproduce policy; it does not make DSOV itself persistent.

The target-June firmware pass adds four boot-order constraints. First, the named
SEC2 production DSOV check in the available source is dispatched only to GA102 and
later; GA100 receives a success-returning stub, so the check must not be projected
back from GA10x. Second, target FWSEC has a validated early `CRC_STATUS` integrity
gate and direct device-ID/NVLink fuse consumers, but no direct DSOV/EN_SW/IFF
immediate. Third, the initial byte pass found the same `<0x00820040,1,0>` tuple in
all four card ROMs and conservatively called it “EN_SW=1-shaped” while leaving its
schema unresolved. The follow-up DevInit/UDE trace below proves that interpretation
wrong: it is condition-table entry 147, testing `(EN_SW_OVERRIDE & 1) == 0`, not a
write. Fourth, GA100 RM skips the later VBIOS-FWSEC/FRTS path but still runs Booter
Load on SEC2 before GSP; that later path cannot be assumed to repair an earlier
DevInit/FWSEC decision. See
[`ga100-firmware-dsov-boot-chain-re-2026-11-23.md`](ga100-firmware-dsov-boot-chain-re-2026-11-23.md)
and its exact-offset source map. These results increase confidence in the required
consumer-order experiment, but leave non-OTP cold persistence **unconfirmed**.

### 2026-11-23 DevInit condition-table correction

The target ROM's deployed LS-UDE application metadata independently identifies
`tablesVirtBase=0x35a`, `condTblVirtBase=0x3b2`, and
`dataTblVirtBase=0xb1a`. The resulting `0x768`-byte condition-table interval is
exactly 158 `CONDITION_ENTRY_FMT "3d"` records. Source lines
`bios.h:3633-3640` define each record as address, mask, compare; source lines
`devinit.c:4115-4160` read the register, AND the mask, and compare the result.
Index 147 is the record at image-relative `0xa96` / ROM `0x6896`:

```text
condAddress = 0x00820040  (EN_SW_OVERRIDE)
condMask    = 0x00000001
condCompare = 0x00000000
```

Therefore it is a predicate for EN_SW bit 0 being clear. Confidence is **100%**
for bytes and index and **99%** for schema/semantics. Confidence that condition
147 is selected on every boot is only **20%**: the classic script table terminates
immediately, BIT has no boot scripts, and no direct `INIT_CONDITION,0x93` occurs
in the first PCI image, although a compiled/indirect selector remains possible.
The gated operation remains unrecovered. Confidence that this record writes
EN_SW or creates persistence is **0%**. The exact anchors and hashes are in
[`ga100-firmware-dsov-source-map-2026-11-23.tsv`](ga100-firmware-dsov-source-map-2026-11-23.tsv)
under `LS-UDE-*`, `CONDITION-*`, and `ROM-EN-SW-*`.

This correction changes the persistent-DSOV hypothesis: the ROM supplies evidence
that DevInit can branch on the current EN_SW state, not evidence that DevInit turns
software override on. The next read-only target is the reference to condition ID
147 and the operation it gates.

### 2026-11-23 pre-DevInit candidate closure

The subsequent reset-before-DevInit audit is recorded in
[`ga100-early-dsov-bypass-audit-2026-11-23.md`](ga100-early-dsov-bypass-audit-2026-11-23.md)
with exact anchors in its TSV source map. It closes the obvious persistent
predicate candidates on the four owner cards:

- rows 0/1 already have `BYPASS_FUSES=1`, its control/undo bit set,
  `RESENSE_DISABLE=1`, `SECURED_BURN_FEATURE_ENABLE=1`, and DSOV=1; live bypass
  status is still zero;
- the only occupied 8-GB RIR word, `0x0923`, has exactly 2,048 monotonic
  superwords, none capable of targeting either DSOV alias (bit addresses 5 and
  37) or changing its force value from one to zero;
- LS-UDE's direct consumer of row-0 bit 6 writes an undocumented bit in
  `PCIE_MAGIC_BITS_D`; the same sequence appears in CMP 1585, CMP 1586, CMP
  10-GB and A100, so it is not a product-specific DSOV bypass;
- all 1,896 condition-table bytes, not just entry 147, are identical across the
  four ROMs.

Physical IFF remains the only captured persistent mechanism documented as running
very early in reset. Owner row 502 (`0x00000008`) is arithmetically reachable as
an encoded `WRITE_DW EN_SW_OVERRIDE` command (`0x0820043d`) after stream
reframing. Address privilege, DSOV gating, reserved-data effects, every
interruption prefix and bootability are unproved; even ideal success would assert
EN_SW rather than make DSOV status zero. It is therefore an **8% research lead,
0% established-safe**, not an execution plan. No earlier predicate that suppresses
DSOV population has been established.

## Critical public-tool contradiction

Current `dalzyu/pico-ga100vfi` commit
`8be8296afe2a8a62a9d6ab76f641567f96b0323f` still calls
`bar.wr32(0x00820040, 1)` during every `classify()` invocation
([`host/ga100vfi/classify.py:80`](../research-sources/pico-ga100vfi/host/ga100vfi/classify.py#L80)).
That address is `EN_SW_OVERRIDE`, despite the documentation calling the step
“write DSOV.” On at least one card this write survived later PEX resets, so every
subsequent shot in the boot ran with software override enabled
([`MEASUREMENTS.md:43`](../research-sources/darkmaniac7-cmp170hx-8gb-vfi-tools/docs/MEASUREMENTS.md#L43)).

Correct interpretation:

- `DISABLE_SW_OVERRIDE_STATUS` is the sampled gate being glitched.
- `EN_SW_OVERRIDE` is a separate live control.
- Writing `EN_SW_OVERRIDE=1` tests writability but also mutates the experiment.
- A search intended to characterize DSOV persistence should use a no-write
  classifier first and perform a write-back test only once, on an explicitly
  preserved candidate, with before/after plane metadata.

The newer 2026-11-22 difficult-card runner makes this write opt-in and normally
classifies passively. That is the correct default for DSOV R&D, although its
single-lab observations are not universal hardware facts.

## Required experiment record

Every frame must bind:

- immutable specimen identity: full domain:BDF, UUID/serial, subsystem/revision,
  VBIOS/PROM digest and physical slot;
- rail context: VRM identity/config, commanded and measured NVVDD where the
  measurement lead itself has been qualified, temperature and time since boot;
- exact shot: firmware/source hash, echoed PMBus values, pulse count, PMBus code,
  delay, width, gap, reset-release timestamp and whether a write crossed release;
- controller/gates: `FUSECTRL`, `FUSEADDR`, DSOV, EFP, DFP, bypass, SBFE,
  `EN_SW_OVERRIDE`, `IFF_SW_FUSING`, `IFF_RECORD`, `CRC_STATUS`, all three relevant
  privilege masks, secure WDATA policy and resense-disable state;
- health sentinels: row 0/FPF identity, one or more stable option aliases, PBUS IFR
  status/error, PCI config reachability and BADF/BAD0 poison detection;
- the precise reset action, duration and evidence that slot/AUX power did or did
  not fall.

XRAY 4.0.0 exposes these fields in the `persistent_dsov0` goal and models the six
reset domains separately; the retained exact-current live capture remains the
RAY 3.6.1 stock-state baseline. The XRAY experimental v2 backend is an OTP
FF-append path, not a volatile override executor, and does not make DSOV
persistent. No released
path replays EN_SW/Software-IFF early enough to claim P2--P6 persistence.

## Experiment pipeline

1. Establish a fresh-boot baseline with `EN_SW_OVERRIDE=0`, software IFF fusing
   off, controller idle, CRC `0x55`, stable row-0/alias sentinels and exact card
   identity.
2. Search with a non-mutating classifier. A frame is useful only if DSOV, CRC,
   privilege masks, row-0 and sentinel health are captured from the same shot.
3. On the first candidate, stop all further shots. Save the raw serial transcript,
   waveform/timing evidence, registers and source hashes.
4. Repeat reads only. If any register becomes BADF/BAD0, controller-busy, or the
   link becomes ambiguous, classify the frame as poisoned—not persistent.
5. Test P1 once. Record complete before/after state and distinguish “DSOV survived”
   from “the whole controller plane stayed identical.”
6. Test P2–P6 one transition per otherwise identical candidate. Do not combine a
   GSP reset, FLR and bus reset in one trial and then attribute the result to one.
7. A claim advances from Pn only after repeated trials on the same card and at
   least one additional card, with raw artifacts and negative controls.

## Success rules

A frame passes a persistence class only if all of these are true after the named
transition:

- `DSOV=0`;
- both CRC halves remain clean (`CRC_STATUS=0x55` on the observed GA100s);
- controller reads are not poison and command state is idle;
- row 0 and stable sentinels match the candidate's expected plane;
- privilege masks and EFP/DFP/bypass state are explicitly recorded, not inferred;
- `EN_SW_OVERRIDE`, software-IFF state and `IFF_RECORD` are known;
- the reset/power boundary is evidenced;
- no later shot or undocumented write occurred between the before and after reads.

`DSOV=0` alone is never success. A write-only fake, zeroed fuse macro, lost PCIe
link, BADF/BAD0 read, CRC-zero frame or mistimed reset is failure/unknown.

## Hypotheses worth testing

| Hypothesis | Present support | Priority |
|---|---:|---:|
| DSOV is latched in a domain not touched by `SENSE_CTRL` | 90% same-session | high |
| `RESENSE_DISABLE` changes which reset classes resample DSOV | address/policy known, but all four owner cards already have it set while cold DSOV remains 1; no earlier-skip predicate was found in the bounded corpus | low; isolate only in a predeclared reset-domain experiment |
| A software-IFF/override image can reproduce the useful stack once DSOV is open | plausible, but boot-order/SEC2/GSP consumption unknown | high after P1 |
| Warm reboot preserves DSOV because AUX remains powered | no controlled evidence | medium |
| A non-OTP retention element survives true AUX loss | no evidence | low |
| Repeated reads themselves stabilize DSOV | no evidence; likely observation bias | low |

## Stop conditions

Stop the boot/campaign on controller poison, controller-off VRM state, unqualified
reset timing, identity mismatch, no-dip evidence, an unexplained alias change, CRC
zero with unreadable masks, or any Goldilocks/partial frame that must be preserved.
Do not issue a burn, re-sense, FLR or power transition merely to “see what happens”
unless that exact transition is the predeclared experiment and recovery is ready.

## 2026-11-28 controlling update

The current frontend is XRAY 4.4.0 and the experimental OTP artifact is sealed
manifest v3. Backend 1.1.0 is not a volatile override executor and does not make
DSOV persistent. The bounded early-boot/firmware audit still found no earlier
fuse predicate or confirmed undo mechanism that skips DSOV population on a
subsequent cold initialization.

The public inert-then-arm proposal is retained only as a non-executable trace.
Neither its first substep nor a successful DSOV write-back establishes P2–P6
persistence. No held owner-card `2080` specimen was acquired during the final
release pass, so the reset-domain experiment matrix and stop rules above remain
the required next physical evidence.

## 2026-12-02 software-only qualification update

The public tree now implements a hardware-inert DSOV qualification ladder in
`xray_glitch_bench.py`, exposed by `dsov-simulate` and `dsov-evaluate`. The
typed artifact binds the exact campaign, target BDF, baseline MAIN IDV2,
transcript, 2–16 hold samples, double-pass MAIN/RIR/register digests, and an
offline SW-IFF baseline/candidate/restore triple. Every hold sample must bind a
distinct capture artifact, and the two double-pass capture hashes must be
distinct members of that held-sample set; repeated or detached captures are
rejected.

The result separates simulated phenotype, retained-artifact glitch claim,
DSOV-held claim, double-pass read qualification, offline SW-IFF sandbox
eligibility, SW-IFF execution eligibility, and burn eligibility. The last two
remain unconditionally false. Retained artifacts remain unauthenticated claims;
the result explicitly says physical evidence is not authenticated.

Eight deterministic negative fixtures cover link loss, controller uncertainty,
DSOV reassertion, CRC drift, device-ID drift, held-state drift, readback split,
and restore mismatch. They validate fail-closed ordering with zero pulses and
zero writes. This closes an offline format/test gap only. It does not advance
P1, obtain a held `2080`, qualify a waveform, or establish persistence across
any reset/power class.

The controlling public contracts are
[`docs/DSOV_QUALIFICATION.md`](../../docs/DSOV_QUALIFICATION.md) and
[`docs/GLITCH_BENCH.md`](../../docs/GLITCH_BENCH.md). The next physical step
remains the predeclared P1 acquisition and preservation sequence above, after
the bench and independent reviewers are ready.

