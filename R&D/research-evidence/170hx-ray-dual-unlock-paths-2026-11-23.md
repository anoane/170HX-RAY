# 170HX-RAY dual permanent-unlock paths

Evidence cutoff: 2026-11-23 (Europe/Rome)  
Scope: ordered planning after a held, verified voltage-glitch state; no operation in
this document is an authorization to program OTP or flash a ROM.

## Decision summary

There are two defensible end states, not one universal “full unlock”:

```text
Common permanent topology foundation
    |
    +-- Path A: fuse 20b5 identity -> matching signed A100 80-GB ROM
    |              -> native A100 memory/Gen4 on the one proven card
    |              -> pre-GSP software for remaining SMs and FMA rate
    |
    `-- Path B: retain 20c2 identity and CMP ROM
                   -> per-boot CMP memory geometry + Gen4 PHY/retrain
                   -> pre-GSP software for remaining SMs and FMA rate
```

The common foundation is deliberately completed and cold-validated before either
path diverges. Device identity is last among irreversible fields. A100 ROM flashing
is later still. That separation prevents a topology failure, an identity/ROM gate,
and a host large-BAR failure from becoming one indistinguishable fault.

For the four captured owner cards, the planner must display all of these quantities:

| BDF | HBM current | HBM defect target | SM current | SM with current RECONFIG retained after defect target | SM defect target |
|---|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 64 GiB | 80 GiB | 74 | 108 | 112 |
| `0000:41:00.0` | 64 GiB | 80 GiB | 74 | 120 | 124 |
| `0000:82:00.0` | 64 GiB | 80 GiB | 74 | 120 | 124 |
| `0000:c1:00.0` | 64 GiB | 80 GiB | 74 | 122 | 126 |

The middle SM column is a hypothetical application of each current RECONFIG mask
with no override; it is not a prediction that a future A100 or CMP firmware build
will populate the same mask. The authoritative layers and formula evidence are in
[`ga100-topology-capacity-formula-audit-2026-11-23.md`](ga100-topology-capacity-formula-audit-2026-11-23.md).

## Evidence classification

This plan uses four distinct labels:

- **required invariant**: a planner/executor must enforce it or stop;
- **supported implementation**: source and/or multiple measured reports support it,
  but it remains version- and specimen-bound;
- **one-card result**: xPatrik's CMPGlitch card demonstrated it, without establishing
  portability;
- **unresolved**: no plan may silently fill the gap with a value from another card.

The principal current evidence is:

- the exact four-card topology audit above;
- [`discord-topology-floorsweep-media-provenance-2026-11-23.md`](discord-topology-floorsweep-media-provenance-2026-11-23.md),
  which verifies all cited message IDs and attachment hashes;
- [`170HX-RAY/docs/PLAN_MODELS.md`](../170HX-RAY/docs/PLAN_MODELS.md), which
  defines complete-image, prefix and recovery proofs;
- xPatrik's original Discord `CMPGlitch.zip`, SHA-256
  `e395005c6f163ff858d5902b4ce8025ce80b58dc8994f5d3826608f7eced21f5`;
- 68x's CMP-path patch, SHA-256
  `b6729eddf1b5efc9882a186e7fe8d0611704e14b9d10fe75228615651a0b7c12`.

The last two are valuable artifact-backed single-card histories. Their fixed rows,
complete block words, ROM hash, register values and host assumptions are not portable
defaults.

## The state model RAY must preserve

“SM count” and “memory size” are insufficient plan fields. Every plan must carry:

1. architecture maximum (`96 GiB`, `128 SM` for this Hynix/full-GA100 arithmetic);
2. physical defect masks and defect-preserving topology ceiling;
3. current programmed disable masks;
4. current effective status;
5. current RECONFIG/control/override/disable-extend layers;
6. predicted native count under an explicitly named future policy, or `unknown`;
7. measured software-visible count after boot;
8. functional test result and stability duration.

For exact HBM classes, FBP, FBPA, FBIO and ROP/L2 must be pair-closed. `64`,
`80` or `96 GiB` is not emitted when those planes disagree. For compute, a
disabled/defective GPC contributes zero and its TPC mask is not counted again.
PES is a routing dependency, not another SM quantity.

## Common phase 0 — freeze the specimen and recovery environment

### Purpose

Bind every later operation to one physical die and make both fuse and ROM recovery
possible before an irreversible transition.

### Required inputs

- physical label/slot, full domain:BDF, PCI revision and subsystem tuple;
- UUID/InfoROM identity where available, original VBIOS bytes and SHA-256;
- two identical, locked-controller 512-row MAIN reads and two identical RIR reads;
- physical-image hash, `F`, `B`, IFF interval and software-redirection provenance;
- three stable passes of option, defect, control, RECONFIG, override, status,
  privilege, security and controller registers;
- PCI endpoint and upstream-root-port config snapshots;
- exact RAY/helper/backend/compiler hashes and a sealed candidate/review receipt;
- an external SPI programmer, tested clip/adapter and two matching original-ROM reads
  before Path A is allowed;
- a host known to allocate the target ROM's large 64-bit BAR before Path A is allowed.

### Stop conditions

Stop on identity drift, unequal reads, non-`0x55` parsed CRC status, active software
IFF redirection, a non-idle controller, an occupied proposed append row, unexplained
RIR state, missing defect planes, insufficient append/recovery reserve, or any unknown
co-resident field change.

### Why this is first

A BDF is not a die identity. A VFI reboot can renumber cards; A100 conversion changes
the device ID; and a failed link retrain can remove a function from the bus. Recovery
cannot be planned from a filename or copied row list after one of those transitions.

## Common phase 1 — construct the defect-preserving topology target

### Memory target

Do not alter `*_DEFECTIVE`. Reduce only the disable fields to the same card's defect
planes:

- `OPT_FBIO_DISABLE <- FBIO_DEFECTIVE`;
- `OPT_FBPA_DISABLE <- FBPA_DEFECTIVE`;
- `OPT_ROP_L2_DISABLE <- ROP_L2_DEFECTIVE`;
- `OPT_FBP_DISABLE <- FBP_DEFECTIVE`.

`OPT_FBP_DISABLE` is the activation boundary. FBIO, FBPA and ROP/L2 are prerequisites.
For the retained cards, `0x852 -> 0x840` corresponds to `64 -> 80 GiB`, with exact
24-bit companion-plane expansion. A zero-defect result arithmetically gives 96 GiB,
but no validated 96-GiB 8-GB CMP result exists in the retained evidence.

### Compute target

Reduce only these fields to per-card defect-preserving values:

- eight `OPT_TPC_GPCn_DISABLE <- TPC_GPCn_DEFECTIVE` values;
- `OPT_PES_DISABLE <- PES_DEFECTIVE` after validating GPC/PES closure;
- the shared `OPT_ROP_L2_DISABLE` dependency above;
- `OPT_GPC_DISABLE <- GPC_DEFECTIVE` last.

`OPT_GPC_DISABLE` is the compute activation boundary. TPC, PES and ROP/L2 are its
prerequisites. Do not set a target from SM count alone: equal counts can have different
per-GPC masks and different co-resident FF blocks.

### Required partial order

RAY should encode a dependency graph rather than claim an unsupported total order:

```text
FBIO, FBPA, ROP/L2  -> FBP activation
TPC[0..7], PES, ROP/L2 -> GPC activation
all topology and PCIe gates -> identity A/B
identity A and B -> A100 ROM
```

An executor still seals one exact total order for journaling, but ordering among
independent prerequisites is an allocation choice, not a discovered hardware law.
No cold boot is permitted at an incomplete prefix. Every prefix must nevertheless
pass structural replay and have an explicit interruption classification.

### Why GPC/TPC/FBP alone is forbidden

xPatrik's first incomplete set omitted PES and ROP/L2; GSP failed to boot. Adding
the missing closure records produced the reported 80-GiB/128-SM result. Therefore a
public calculator that emits only scalar FBP/GPC/TPC targets is not a complete plan.

## Common phase 2 — execute and validate topology as its own project

The narrow experimental executor may consume only a sealed, exact-current,
blank-FF append manifest. Before every row it must re-attest identity, held DSOV=0,
controller/security/privilege state, source-low state, row blankness and the complete
expected prefix. It journals before the one attempted program command and never
automatically retries a timeout, partial result or mismatch.

After the final topology record:

1. lower and verify the programming source;
2. take two complete matching MAIN reads and fresh RIR reads while still held;
3. replay all fields and prove only declared blocks changed;
4. perform a controlled full power removal, not merely FLR/warm reset;
5. recapture physical rows, direct shadows and all topology layers;
6. boot first as the original `20c2` CMP with the original ROM;
7. validate the exact memory and SM layers before any PCIe/identity work.

Validation includes full-address anti-alias memory patterns over the newly exposed
range, retained/random/DMA tests, per-GPC/TPC workloads, numerical comparisons,
power/clock/thermal/Xid/AER telemetry and repeated cold boots. A defect-mask ceiling
does not establish that an unmarked unit is healthy.

### Common recovery boundary

Logical restoration is another append, not erasure. It is only a candidate while the
same held VFI window, blank rows, controller access and recovery reserve still exist.
An uncertain program command is quarantined, not retried. After a nonbooting cold
prefix, in-band restoration may be impossible. An SPI programmer restores a ROM; it
does not undo device-ID or topology fuses.

## Optional common phase 3 — isolated PCIe fuse gates

Both final paths need physical policy to permit 16 GT/s. Keep this a separate,
cold-validated profile after memory/compute stability. The evidence-backed isolated
field set is:

- `OPT_DISABLE_GEN3_SPEED`;
- `PCIE_MAGIC_BITS_D.GEN4_SPEED_DISABLE` (MMIO bit 25; FF chain-2/block-47 bit 3);
- `OPT_PCIE_BOOT_GEN23_DISABLE`;
- `OPT_PCIE_BOOT_GEN3_DISABLE`.

Do not confuse FF-record bit positions with MMIO bits. Do not copy xPatrik's whole
MAGIC_D block or reserved neighboring bits merely to match an A100 word. Current
evidence is 97–99% for the isolated field identities but only 5% that clearing them
alone guarantees Gen4 x16. Board capacitor modification, root port, lane health,
signal integrity, DevInit/PHY state and retraining remain independent gates.

Cold validation here proves only that the option shadows changed as intended and the
card still boots at a safe generation. The link is not called Gen4 until endpoint and
root-port `LnkSta` both report 16 GT/s under transfer load without new AER/Xid.

# Path A — A100 identity and matching A100 ROM

## A0 — conversion readiness gate

Do not touch identity until all common phases are stable and all of these exist:

- two verified backups of the original full SPI image;
- a byte-hashed, genuine NVIDIA-signed A100 80-GB PCIe ROM matching `10de:20b5`,
  board family and HBM organization, with its protected region unedited;
- an external programmer that has completed a read/compare/write/compare rehearsal;
- a host configured for Above-4G/UEFI and proven to allocate the ROM's 128-GiB
  prefetchable BAR aperture;
- a rescue host/slot and the original CMP ROM;
- a post-conversion RAY read path explicitly allowing `20b5` without widening OTP
  authority;
- a version-pinned A100 driver and separately reviewable pre-GSP software patch.

This gate exists because xPatrik's one card converted successfully, while kulak0v's
card disappeared from the bus after the same high-level identity/VBIOS transition.
The cause of that portability failure is unresolved.

## A1 — fuse both redundant device-ID fields as one commit group

Target:

- `OPT_PCIE_DEVIDA = 0x20b5`;
- `OPT_PCIE_DEVIDB = 0x20b5`.

Derive their FF records and free rows from the current specimen image. Never copy
the archive's row numbers or complete words. The two records are one commit group:
there is an unavoidable transient A/B mismatch, so no test-row-only execution,
operator pause, reset or boot is allowed between them. Verify both direct shadows,
complete physical image and prefix replay before power removal.

Identity comes after topology/PCIe because it changes firmware selection, driver
recipe and recovery behavior without fixing any bad topology. Keeping it last leaves
the known CMP boot path available while topology is qualified.

## A2 — cold transition with the CMP ROM still present

After full power removal, observe whether the function enumerates as `10de:20b5`.
On xPatrik's card the CMP ROM left it nonfunctional but flashable. That is a one-card
recovery observation, not a guaranteed universal state. Do not load workloads or
treat enumeration as conversion success. If it does not enumerate, stop and use the
external programmer; do not append speculative fuse records.

## A3 — flash the exact matching signed A100 ROM

Flash only after both fused IDs read `20b5`, because the ROM boot gate compares its
device ID to fused identity. Flashing an A100 ROM first leaves the `20c2` gate
mismatched. Prefer external programming with host power removed; if in-band flashing
is used, immediately read the full SPI back and require a byte-exact hash before the
next power cycle.

No locally audited simulator/FPGA ROM is a flash candidate. The archive's named ROM
hash is evidence for its card, not blanket authorization for another board. Subsystem,
board ID, HBM vendor/geometry, InfoROM and BAR requirements remain part of the match.

## A4 — native post-conversion capture before any software override

On a capable host, cold boot and collect a complete `20b5` RAY capture before loading
the patched driver. Verify:

- PCI identity, subsystem, VBIOS hash and BAR allocation;
- 80-GiB addressability and a full anti-alias test;
- endpoint and root-port Gen4 x16 `LnkCap/LnkSta`, equalization/AER and bidirectional
  transfer;
- all option/defect/control/RECONFIG/override/status layers;
- native CUDA-visible SM count and issue-rate benchmark;
- cold stability without relying on the CMP unlock service.

xPatrik measured native 80 GiB and Gen4 x16, about 26.7 GB/s per direction, but only
124 SM on a zero-defect target. Treat “native A100 memory and Gen4” as an 85% one-card
route, not an invariant. If memory or Gen4 is absent, stop; do not burn more fields to
force the result.

## A5 — restore eligible RECONFIG-class SMs before GSP

Only after A4 records the native layers, apply the version-pinned pre-GSP override:

```text
RECONFIG_OVERRIDE_TPC_GPC[g] at 0x00820a40 + 4*g <- 0xff, g=0..7
```

The write must occur in the evidenced SEC2 POSTBL/pre-GSP window; a later write can be
overwritten or arrive after topology enumeration. The restricted status relation is
`DISABLE | (RECONFIG & ~OVERRIDE)`, so this override removes only the RECONFIG overlay
in the observed state; it does not authorize clearing defect/disable planes.

After boot, require effective status and CUDA enumeration to be at or below the
specimen's defect target (`112/124/124/126` on these four cards), then stress every
newly exposed TPC. xPatrik's 124-to-128 result and a current seven-card four-SM delta
support this mechanism at 90%, but the exact future RECONFIG mask is policy-dependent.
An EFI implementation is acceptable only after it proves the same timing, register
readback and GSP-visible result; “EFI runs early” is not evidence by itself.

## A6 — restore FMA/issue-rate policy separately

The A100 ROM did not remove the CMP die's FMA speed selection on the recorded card.
The current source applies:

```text
SS0 0x0082381c <- 0x88888888
SS1 0x00823820 <- 0x00000008
```

These are volatile feature overrides, not topology or identity fuses. Keep them in a
separate policy object and verify their readback plus FP32/FP64/TF32/FP16/BF16/INT8
throughput. Full SM enumeration does not prove full arithmetic issue rate. Confidence
is 90% for the current patch/card family and 0% for a safe permanent fuse replacement.

## A7 — acceptance and rollback

Acceptance requires repeated cold boots, full memory, all-SM stress, Gen4 x16 sustained
traffic, AER/Xid/ECC telemetry, power/thermal margins and removal/reinstallation of the
volatile patch to demonstrate the native baseline.

Rollback is staged:

1. remove volatile driver/EFI policy and reboot to native A100 behavior;
2. if the A100 ROM is the problem, use the external programmer to restore the CMP ROM;
3. if returning to CMP identity, reacquire a valid VFI window and append both `20c2`
   identity restoration records as one group, then cold boot with the CMP ROM.

Neither step 2 nor step 3 is guaranteed to recover a damaged device or an inaccessible
fuse controller. Never advertise a “no-brick path.”

# Path B — retain CMP identity and CMP ROM

## B0 — preserve the known boot identity

Keep `OPT_PCIE_DEVIDA/B = 0x20c2` and retain the byte-verified CMP ROM. This avoids the
A100 ROM gate and 128-GiB BAR-at-POST dependency, but it also keeps CMP DevInit and
firmware policy. Therefore 80-GiB geometry and Gen4 PHY initialization are per-boot
software responsibilities.

## B1 — observe the cold post-fuse CMP baseline

Before applying a patch, capture current memory/status, CUDA SM count and link state.
This separates permanent effects from later software. Do not assume the CMP ROM will
advertise 80 GiB or initialize Gen4 merely because the disable fuses changed.

## B2 — install memory geometry for the computed target

For the evidenced 80-GiB Hynix target, the current source uses:

```text
FBPA_CFG1_BROADCAST 0x009a0204 <- 0x02779000
LOCAL_MEMORY_RANGE 0x00100ce0 <- 0x0000028b
declared local-memory size                   = 0x1400000000 bytes
```

These values are supported at 92% for the measured 80-GiB layout. They must not be
applied to a 64-GiB defect target or extrapolated to 96 GiB. RAY must derive the target
capacity first and require an explicitly validated geometry recipe for that exact
class; otherwise the plan stops as `geometry_unknown`.

Apply geometry in the version-specific handoff window before the driver/GSP caches
the stock range. Avoid an FLR that restores the original geometry before handoff.
Verify the whole address range for aliasing; a reported byte count alone is not proof.

## B3 — restore eligible RECONFIG-class SMs and issue rates

Use the same pre-GSP `0x820a40 + 4*g` RECONFIG override and the separately gated
SS0/SS1 rate override described in A5/A6. On the CMP path, recent multi-card evidence
shows native/fuse counts four SM below the override result on seven cards, but “minus
four” is not an architectural rule. Calculate from masks and measure both states.

## B4 — replay the missing CMP Gen4 DevInit/PHY state

Only attempt Gen4 when the permanent isolated gates read enabled, the endpoint and
root port both advertise 16 GT/s, the board x16 capacitor modification is present,
and a direct Gen4-capable slot/root port is selected.

The current 68x patch replays the A100-like PHY state through field-masked writes in
these families:

- XVE hierarchy/privilege and `PL16G` at `0x88ce0/0x88ce4`;
- `XP_CYA_0` at `0x8c2c0` (only the reviewed mask);
- `XP_LINK_CONFIG_0` at `0x8c040`;
- `XP_PL_LINK_RATE` at `0x8c1c0`;
- endpoint target-speed/override state.

Exact values are version/card evidence, not universal register defaults. Read current
values, apply only the reviewed mask, and bind the recipe hash. Never use a whole CYA
write copied from another card.

Then set endpoint and upstream root-port target speed and retrain in steps: establish
Gen2, then one Gen3 attempt, then one Gen4 attempt. A failed high-speed transition can
drop the function from the bus; restore target-speed fields to the last trained
generation without issuing another blind retrain. There is no automatic retry loop.

The RM speed API can reject Gen4 from a stale CMP capability cache even after live
PHY initialization. The demonstrated route uses the PCIe config-space hardware
retrain and may require a driver capability-cache refresh. This is why Path B needs
patched software while Path A's successful card trained natively under A100 DevInit.

## B5 — acceptance and per-boot persistence

After handoff, verify endpoint and root `LnkSta` under load, width x16, bidirectional
bandwidth, equalization state and no new AER/Xid. Verify 80-GiB anti-alias memory and
the defect-bounded SM count in the same boot. Repeat across cold boots because all
geometry, RECONFIG, speed-rate and PHY/retrain work in B2–B4 is volatile.

68x reported a CMP-identity 80-GiB/Gen4/126-SM result; newer tests report six Gen4 x16
and two Gen4 x8 cards. This supports the route at 85%, not a guarantee of x16 on an
arbitrary board/host. A boot service must fail closed to the last safe link generation
and must not keep retraining an absent device.

## B6 — rollback

Remove the patched module/EFI/boot service and cold boot to the permanent CMP topology
with stock CMP geometry/link policy. Runtime geometry and link writes are reversible;
topology and PCIe fuse appends are not. Logical fuse restoration still requires a new
held VFI window and blank capacity.

# Cross-path verification matrix

| Check | Common topology | Path A native | Path A patched | Path B patched |
|---|---:|---:|---:|---:|
| complete MAIN/RIR and direct-shadow replay | required | required | unchanged | unchanged |
| HBM count and full-address anti-alias test | target | native target expected, measure | unchanged | geometry-dependent |
| GPC/TPC defect/disable/RECONFIG/status layers | required | capture native | defect ceiling bounded | defect ceiling bounded |
| CUDA SM count | measure | native policy | target after override | target after override |
| multi-dtype issue-rate benchmark | baseline | native throttling check | after SS override | after SS override |
| endpoint + root `LnkSta`, AER, load bandwidth | safe boot | native Gen4 expected on proven route | unchanged | after PHY/retrain |
| VBIOS/identity/BAR hash and allocation | CMP baseline | A100 exact | A100 exact | CMP exact |
| repeated cold boot | required | required | patch persistence | boot-service persistence |

## Contradictions this plan resolves

1. **“A100 ID/VBIOS fully unlocks without software.”** The original reporter retracted
   that broad claim. Native memory/Gen4 and remaining SM/rate policy are separate.
2. **“CMP fuses alone give 80 GiB and Gen4.”** The 68x patch and later reports show
   per-boot geometry, PHY initialization and retraining.
3. **“Fuse SM count equals final SM count.”** RECONFIG/GSP policy is a separate layer.
4. **“All cards lose exactly four SMs.”** The observed delta is mask/policy-dependent.
5. **“One FBP scalar proves memory closure.”** FBPA, FBIO, ROP/L2, geometry and memory
   integrity are independent gates.
6. **“Device ID makes the board an A100.”** ROM, board/subsystem, BAR, firmware,
   topology, rate and host compatibility remain separate.
7. **“A restore record makes each step reversible.”** OTP restoration consumes rows
   and requires a still-accessible held window; it is not rollback in the software
   sense.

## Planner schema required for both paths

Each RAY path plan should carry at least:

```text
path_id: a100-rom | cmp-rom
specimen_identity + source hashes
architecture/current/disable/defect/native-policy/software-visible capacities
dependency DAG and one sealed total execution order
complete old/new MAIN and RIR images
all operation prefixes and interruption classes
activation boundaries (FBP, GPC, identity-pair, ROM)
field target + defect containment + companion-plane closure
co-resident/unmapped-bit preservation
precondition and postcondition for every step
recovery reserve and reachability qualification
exact software/ROM/driver recipe hashes
native and patched verification receipts
confidence per claim and unresolved blockers
```

The planner should expose at least three distinct profiles rather than merge them:

1. common topology/isolated-PCIe foundation;
2. Path A identity/VBIOS/software continuation;
3. Path B CMP geometry/PHY/software continuation.

It may also reproduce the public plans faithfully, but public fixed rows or whole-word
payloads remain separate comparison models.

## Confidence matrix

| Claim | Certainty | Reason |
|---|---:|---|
| 64/80/96 HBM arithmetic under the scoped Hynix geometry | 96% | direct geometry, current tools and exact four-card plane closure |
| four owner targets are 80 GiB | 99% arithmetic / 0% locally functional | exact defect planes; not yet executed on these cards |
| owner SM defect ceilings are 112/124/124/126 | 99% arithmetic / 0% health | exact GPC/TPC defect masks; clear bit is not a health test |
| TPC/PES/ROP dependencies must precede GPC activation | 96% | direct source plus xPatrik failed/incomplete prefix |
| FBIO/FBPA/ROP dependencies must precede FBP activation | 95% | direct topology source and HBM closure evidence |
| identity A/B must be committed together and after topology | 99% safety / 90% hardware sequencing | redundant identity and unavoidable transient mismatch |
| A100 ROM must match fused `20b5` | 97% | boot-gate evidence and successful one-card route |
| Path A supplies native 80 GiB and Gen4 x16 | 85% one-card / 0% universal | xPatrik success plus kulak0v counterexample |
| A100 post-conversion SM override at `0x820a40+4g` | 90% | source and 124-to-128 report |
| SS0/SS1 volatile FMA override | 90% current implementation | direct source and measured report; no permanent recipe |
| Path B 80-GiB geometry recipe | 92% for evidenced Hynix target | source patch and successful reports; not portable to 64/96 |
| Path B Gen4 PHY/retrain recipe | 85% route / 0% arbitrary x16 guarantee | patch, one-card result and newer x16/x8 cohort |
| an EFI implementation is equivalent to the patched pre-GSP driver | 30% | timing is plausible; no universal verified artifact in this corpus |
| append-only restoration remains reachable after a failed cold boot | 0% without a fresh held-state proof | access, boundary, identity and controller state can change |

## Final planning verdict

The two paths share a well-supported defect-preserving permanent topology foundation,
but diverge in where memory geometry and Gen4 initialization come from. Path A moves
those duties into a matching signed A100 ROM at the cost of identity, flash, large-BAR
and portability risk. Path B retains the known CMP ROM and recovery identity, at the
cost of per-boot geometry, pre-GSP floorsweep/rate policy, PHY initialization and link
retraining.

Neither path is “fuses only.” Neither permits a copied fixed-row plan. The correct next
artifact is a specimen-bound dependency/prefix plan whose permanent target is derived
from that card's defects, followed by a separately hashed software/ROM continuation and
measured receipts for the native and patched states.
