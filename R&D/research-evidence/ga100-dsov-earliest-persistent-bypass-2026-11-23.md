# GA100 earliest persistent-DSOV bypass: focused decision report

Audit date: 2026-11-23 (Europe/Rome)  
Scope: the retained GA100 firmware bundle, four exact-current CMP 170HX 8-GB
Level-3 captures, VBIOS/DevInit, physical FF/IFF/RIR, FWSEC/HULK, SEC2/ACR,
Booter, GSP, PMU and FB Falcon evidence.  
Safety boundary: offline/static work only. Nothing in this pass was loaded on a
GPU, flashed, or programmed into OTP.

This report answers one narrow question: **after one successful voltage glitch,
is there an earlier persistent fuse or policy bit that can make later boots skip
the operation which populates `DISABLE_SW_OVERRIDE_STATUS`, so that subsequent
boots retain the useful software-fusing state without glitching again?**

## Decision

**No such skip predicate is established by the retained evidence.** Confidence
in that bounded negative result is **90%**. Confidence that no undocumented GA100
mechanism exists is only **45%**, because immutable reset-ROM code, fuse RTL and a
complete physical descriptor are not available.

The only directly evidenced cold-persistent mechanism that changes the physical
DSOV decision is a two-alias RIR repair. That route is demonstrated for suitable
10-GB specimens, but the four owner 8-GB images have no two writable RIR slots.
Their only non-`0xffff` halfword is `0x0923`; exhaustive OTP-monotonic arithmetic
proves it cannot be changed into a force-zero repair for either DSOV alias.

Physical IFF remains the sole genuinely earlier persistent *lead*. One occupied
owner data word can be changed monotonically into the encoded command for a write
to `EN_SW_OVERRIDE`. That is not equivalent to DSOV=0, no FUSE-aperture requester
permission has been established, and modifying the occupied stream destroys other
commands. It is therefore an **8% research lead and 0% established-safe path**, not
an execution plan.

## What is known about the earliest ordering

The narrowest evidence-backed order is:

| Order | Stage | Established fact | Confidence | Missing boundary |
|---:|---|---|---:|---|
| 1 | Conventional/FPF sense and physical IFF | Physical IFF executes very early in reset and is encoded in OTP | 98% that it precedes DevInit | The exact cycle at which DSOV status is produced relative to each IFF transaction |
| 2 | VBIOS LS-UDE / DevInit | A descriptor-bounded Falcon application consumes fuse aliases and table predicates | 99% | Immutable-ROM handoff and every indirect table selector |
| 3 | VBIOS FWSEC/HULK | The target FWSEC directly gates on fuse CRC and consumes device-ID/NVLink fields | 99% | Production/plaintext equivalence and computed accesses |
| 4 | SEC2/ACR/Booter | Authenticated firmware lifecycle and GSP launch | 95% | Proprietary tasks and immutable-root decisions |
| 5 | GSP/PMU/FB firmware | Runtime policy and memory initialization | 95% | Undocumented computed consumers |

The retained Ampere fuse accessor says a clean re-sense needs a fundamental
reset; the generic sense path disables `EN_SW_OVERRIDE`, issues `SENSE_CTRL`,
pulses the fuse interface and waits for sense completion. This makes a late
DevInit/GSP predicate an implausible producer of the already-latched DSOV value,
although it is not RTL proof.

## Exact owner-card constraints

All four exact-current physical captures have the same relevant shape:

```text
physical row 0 = 0x53557c3d
physical row 1 = 0x53557c3d
RIR rows       = ffffffff ffffffff ffffffff ffffffff
                 ffffffff ffffffff ffffffff ffff0923
live DSOV      = 1
live EN_SW     = 0
live bypass    = 0
CRC_STATUS     = 0x55
IFF range      = 488..507
```

The following tempting earlier fuses are already one on both conventional
aliases where applicable:

| Field | Physical owner value | Why it cannot be the missing transition | Confidence |
|---|---:|---|---:|
| `BYPASS_FUSES` | 1 | Live bypass remains zero; no zero-to-one transition remains | 100% captured; 80% combination semantics |
| `BYPASS_FUSES_CONTROL` | 1 | Likely undo/control direction; cannot be cleared by OTP | 100% captured; 80% semantics |
| `RESENSE_DISABLE` | 1 | Explicit FPF re-sense still exists in the retained FUB path | 100% captured; 90% negative for the broad “skip all sense” interpretation |
| `SECURED_BURN_FEATURE_ENABLE` | 1 | The stock card remains locked; no DSOV-skip consumer was found | 100% captured; 35% complete semantics |
| `OPT_DEBUG_FEATURE_SW_OVERRIDE_ENABLE` | 0 | Its direct LS-UDE effect is an undocumented PCIe-magic write, common to CMP, 10-GB and A100 ROMs | 97% direct path; 5% useful-DSOV hypothesis |
| `DISABLE_FUSE_PROGRAM` | 0 | The named direction is additional lockout; there is no evidence it suppresses DSOV population | 99% mapping; 1% candidate value |

### Why RIR cannot be repurposed on these four images

GA100 RIR halfwords have the source-backed linear form:

```text
bits 15:2 = absolute conventional-fuse bit address
bit 1     = forced data
bit 0     = enable
```

`0x0923` is enabled, forces one, and targets absolute bit 584. It has eleven zero
bits, yielding exactly 2,048 possible zero-to-one superwords. Exhaustive
enumeration found:

- DSOV primary absolute address 5: unreachable;
- DSOV redundant absolute address 37: unreachable;
- forcing either alias to zero: impossible, because the existing data bit is one
  and OTP cannot clear it.

This conclusion is **100% arithmetic**, conditional on the linear GA100 RIR
format and the ordinary zero-to-one OTP rule. It is materially different from a
10-GB specimen with two blank RIR entries.

## Firmware/ROM findings relevant to an earlier skip

### DSOV direct-immediate scan

A fresh 2026-11-23 rerun of the standard-library scanner covered 470 retained
files with zero errors. Known-register hit totals were:

```text
CRC_STATUS                  85
EN_SW_OVERRIDE             184
FUSECTRL                     4
DISABLE_SW_OVERRIDE_STATUS   0
ENABLE_FUSE_PROGRAM_STATUS   0
DISABLE_FUSE_PROGRAM_STATUS  0
IFF_RECORD                   0
IFF_SW_FUSING                0
RESENSE_DISABLE              0
```

This is **100% exact-byte absence within the bounded scan** and only **45%
semantic absence**: a consumer can construct the address, load it from a table,
or delegate the operation to immutable hardware/ROM.

The target FWSEC does directly read `CRC_STATUS` at secure-code instruction
`0x3e87` (literal at file `0x3e88`) and routes an H0 value of 7 to error `0x28b`,
`UNCORRECTABLE_ERROR_IN_FUSE_BLOCK`. The same semantic skeleton exists in the
March 10-GB and September A100 builds. This is an early integrity consumer, not a
DSOV producer or bypass.

### SEC2 named check does not establish a GA100 consumer

The only named production `DISABLE_SW_OVERRIDE_STATUS` check in the retained SEC2
source is part of a PlayReady precheck. Its HAL dispatch is GA102-and-later; the
pre-GA102 set, including GA100, uses a success-returning stub. Confidence is **99%
for that source build** and **0% as proof that every proprietary GA100 stage lacks
a DSOV check**.

### DevInit condition 147 is not the sought write

All four canonical ROMs contain condition-table entry 147:

```text
address = 0x00820040  (EN_SW_OVERRIDE)
mask    = 0x00000001
compare = 0x00000000
```

The table schema and handler prove that this is a read predicate,
`(EN_SW_OVERRIDE & 1) == 0`, not an address/value/write tuple. All 1,896 condition
table bytes are identical among CMP 1585, CMP 1586, the 10-GB comparator and A100,
so the entry is not an 8-GB/A100 discriminator. The classic script table
terminates immediately and the bounded PCI image contains no direct
`INIT_CONDITION, 0x93` selector. A compiled/indirect selector remains possible.

Confidence: **100% bytes/index/table identity, 99% predicate semantics, 20% that
the condition is evaluated on every target boot, 5% that its unknown gated action
is relevant to DSOV persistence**.

### Debug-feature bit 6 is not an identified DSOV bypass

The target LS-UDE code at IMEM `0x3adb` reads the alias represented at BAR0 form
`0x14820148`, tests bit 0, and when set writes `0x00200000` to BAR0 form
`0x14820520` (`OPT_PCIE_MAGIC_BITS_D`). The same sequence exists in both CMP ROMs,
the 10-GB ROM and the A100 ROM. It is therefore generic PCIe/debug behavior, not
evidence for a CMP-only manufacturing bypass.

### Later authenticated firmware has no established repair hook

Target HULK, current Booter and executable sections of the retained RISC-V GSP/PMU
ELFs have no direct DSOV or EN_SW immediate. GA100's inspected GSP path reports an
FRTS size of zero, so the later driver path does not re-run VBIOS FWSEC for FRTS.
These are bounded negative facts, not proof about immutable ROM or computed
addresses.

## The physical-IFF lead, stated without turning it into a burn plan

The source-backed IFF command envelope places the marker at bit 5, opcode in bits
4:0, and the dword address in bits 27:6. A write command for
`EN_SW_OVERRIDE` encodes as `0x0820043d`. In the exact owner suffix:

```text
row 501 current  = 0x0122637d   (existing WRITE command)
row 502 current  = 0x00000008   (existing data)
row 503 current  = 0x000020fc   (existing MODIFY command)
candidate command= 0x0820043d
row502 & ~candidate = 0
```

Thus row 502 is a zero-to-one subset of the candidate command. The encoder model
also supports invalidating an incompatible command and continuing at a later row.
Those two arithmetic statements are reproducible and **100%/98%** confident.

They do not establish a usable mechanism:

1. Existing commands at rows 501 and 503 would be destroyed or reframed.
2. The following occupied words contain nonzero/reserved data.
3. No recovered allowlist proves physical IFF may target the FUSE aperture.
4. PBUS exposes explicit IFF bad-space, bad-opcode and privilege-error states.
5. No evidence shows an IFF requester can write EN_SW while DSOV is one.
6. EN_SW=1 is not DSOV=0; later policy can distinguish the physical gate.
7. The DSOV-latch-relative execution cycle is absent from the retained RTL.

The lead ranks **20% for address acceptance, 15% for an effective EN_SW write with
DSOV=1, 8% for a useful cold result, 0% for making DSOV status zero, and 0%
established-safe on a wanted card**.

## Ranked hypothesis matrix

| Rank | Hypothesis | Evidence-backed probability/status | Decisive missing proof |
|---:|---|---|---|
| 1 | Two blank RIR entries force both DSOV aliases to zero | Demonstrated architecture route; **0% on the four stock owner images** | Two physically blank entries or a different specimen |
| 2 | Physical IFF asserts EN_SW before later consumers | **8% useful outcome; extreme risk** | Reset-cycle ordering, address privilege, full-stream prefix safety, later-policy behavior |
| 3 | An undocumented conventional fuse selects a DSOV-skip mode | **5% lead** | Complete GA100 descriptor plus immutable ROM/RTL consumer |
| 4 | Condition 147 gates the skip | **5% relevance** | Actual selector and gated operation; it is already proved to be only a predicate |
| 5 | Debug-feature bit 6 selects the skip | **5%** | A second consumer beyond the proved generic PCIe-magic path |
| 6 | `RESENSE_DISABLE`, secured-burn or bypass bits create the state | **0% transition on these captures** | They are already one while DSOV is one |
| 7 | Late Booter/GSP/PMU repairs the earlier decision | **3–5% bounded lead** | A verified authenticated-stage write/reset path before consumers |
| 8 | Non-OTP storage retains DSOV across true slot/AUX loss | **0–5%** | Controlled repeated cold-power evidence |

## What would change the verdict

A persistent-bypass claim needs at least one of the following, with exact artifact
and specimen binding:

1. **Immutable-stage evidence:** reset-ROM/RTL or a trace proving the DSOV source,
   every preceding predicate, and the exact physical-IFF/DSOV ordering.
2. **Selector recovery:** the actual consumer of condition 147 and the exact
   operation it gates, with a demonstrated boot path.
3. **Reset-domain experiment:** a preserved Goldilocks frame tested one transition
   at a time (SEC2/GSP reset, FLR, PEX reset, warm reboot, complete slot/AUX power
   loss), with DSOV, EN_SW, CRC, controller, PLMs, row 0, IFF range/view and immutable
   identity captured before and after.
4. **Sacrificial physical-IFF qualification:** a disposable specimen and an
   electrical/reset emulator or trace proving FUSE-aperture acceptance and every
   interrupted prefix before any wanted-card consideration.
5. **A genuinely blank RIR shape:** two free entries on the exact specimen, followed
   by independent cold verification. That would be direct DSOV repair, not an
   earlier skip predicate.

No raw secure-slice emulation was promoted to evidence. Faithful Falcon execution
requires the exact entry point, IMEM/DMEM relocation, privilege and signature state,
mailbox values, and MMIO side effects. Running a slice from offset zero against
zero-filled synthetic MMIO would create false reachability. The offline IFF/RIR
enumerator is a complete model only for the stated bitwise arithmetic.

## Fresh reproducibility record

Commands run from the repository root:

```sh
python3 -m unittest tools.tests.test_ga100_early_dsov_candidate_scan

python3 tools/ga100_early_dsov_candidate_scan.py \
  research-evidence/170hx-ray-ai-ws-level3-3.4.0-2026-11-23/c1-level3-core-retry2.json \
  --output /tmp/ga100-early-dsov-c1.json

python3 tools/ga100_firmware_register_scan.py --include-empty \
  research-evidence/ga100-firmware-artifacts-2026-11-23 \
  > /tmp/ga100-firmware-register-scan-current.json
```

Observed results:

- unit tests: 3/3 pass;
- candidate analyzer SHA-256:
  `cac874ef3253e66f8cbf09b1c1b9d2eec0255bba191fc174a9eeb3c173ee0c7f`;
- candidate test SHA-256:
  `91a840fccd55f56cc085f3d37b90c630112378559c64138a78f9d42623692bb1`;
- generated C1 arithmetic JSON SHA-256:
  `09b8a31170281460f6026cb64376c70fdb87c87d7900abb9225133ef772ac70c`;
- register scanner SHA-256:
  `02e6e566b3dcd244939d7400ee9df89b7930c0579834ff54b16b00ba0e303467`;
- generated 470-file scan JSON SHA-256:
  `7cfb63e15ad73d393c1e9f7c712ade30b94195ce66e4a8b36898c302f03a396f`;
- scan errors: zero.

Key artifact identities:

| Artifact | SHA-256 |
|---|---|
| CMP 1585 full ROM | `789e8f8d4c70dc9eb114c9fdcef6ed2d00aedf15a1eca522519de02042818723` |
| CMP 10-GB comparison ROM | `35e21b121848ab5293f9a98786e40f40c038824a6712adbbd239f4a1f169e099` |
| A100 80-GB comparison ROM | `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c` |
| Target CMP FWSEC secure plaintext | `54a5e3ddc50f2c809b2b28901a2f532c61f84368f742c59aadb1dca60e09f108` |
| Target CMP HULK secure plaintext | `f082231558f5515d860f0a1aa8a0aa7da35c9369599d1067a47c0e2013af8004` |
| Current Booter secure plaintext | `0a1f5bda54da70d51bd552319f55ddbff3c40acdbfa524bb241d8d04bb86f0e8` |

## Canonical supporting evidence

- [`ga100-early-dsov-bypass-audit-2026-11-23.md`](ga100-early-dsov-bypass-audit-2026-11-23.md)
  contains the full candidate-by-candidate audit.
- [`ga100-early-dsov-bypass-source-map-2026-11-23.tsv`](ga100-early-dsov-bypass-source-map-2026-11-23.tsv)
  contains exact file hashes, offsets/lines, confidence and caveats.
- [`ga100-firmware-dsov-boot-chain-re-2026-11-23.md`](ga100-firmware-dsov-boot-chain-re-2026-11-23.md)
  contains the firmware disassembly and boot-chain reconstruction.
- [`ga100-firmware-dsov-source-map-2026-11-23.tsv`](ga100-firmware-dsov-source-map-2026-11-23.tsv)
  contains the exact firmware/source anchors.
- [`goals_persistent_dsov0.md`](goals_persistent_dsov0.md) defines the P0–P6 reset
  classes and the required experiment record.

## Final status

| Claim | Status |
|---|---|
| Earliest captured persistent mechanism is physical IFF | **GO as an ordering/structure statement** |
| Direct cold-persistent DSOV repair via two suitable RIR entries | **GO as an architecture/10-GB route; NO-GO on these four 8-GB images** |
| Existing `0x0923` RIR word can be repurposed for DSOV repair | **Disproven** |
| Condition 147 writes EN_SW or is an A100 discriminator | **Disproven** |
| An earlier persistent DSOV-population skip fuse has been identified | **NO-GO / unconfirmed** |
| Physical-IFF row-502 lead is safe or makes DSOV zero | **NO-GO** |
| One glitch plus a later firmware hook yields cold-persistent DSOV=0 | **NO-GO / no retained evidence** |

These statuses are evidence classifications, not permissions to program OTP or
alter the occupied physical-IFF stream.
