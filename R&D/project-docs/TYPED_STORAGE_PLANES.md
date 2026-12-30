<!--
SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Typed storage planes (hardware-inert v1)

> **No hardware executor exists in this module.** `xray_storage_planes.py`
> opens no device, maps no BAR, issues no ioctl/controller command, and has no
> generic row or MMIO writer. Every artifact contains `authority: false`,
> `execution_eligible: false`, and `physically_validated: false`. A
> structurally plannable result is not permission to glitch, program OTP,
> modify volatile state, or flash firmware.

This module separates five mechanisms that must not share one arbitrary-write
API:

1. blank-row FF append;
2. conventional/FPF columns;
3. permanent IFF command records;
4. volatile software-IFF state;
5. RIR review material.

The module is Python 3.9-compatible and pure: all observations are complete
images or snapshots supplied by the caller, and all results are JSON-compatible
dictionaries. Importing it has no side effect.

## Common evidence contract

Every returned artifact has these exact stages:

```json
{
  "authority": false,
  "hardware_access_performed": false,
  "evidence_stages": {
    "observed": true,
    "representable": true,
    "plannable": true,
    "execution_eligible": false,
    "physically_validated": false
  }
}
```

The first three stages are ordered:

- `observed`: the required complete caller-supplied state passed structural
  checks;
- `representable`: every requested action belongs to that plane's typed
  grammar and coordinate allowlist;
- `plannable`: replay, collision, monotonicity, and reserve checks produced an
  internally coherent offline post-state.

`plannable` does not assert semantic correctness, review, authorization,
electrical safety, post-cold behavior, recovery, or functional success. The
last two stages are hard-coded false in this hardware-inert implementation.
A malformed grammar raises `StoragePlaneError`; insufficient or unknown
evidence returns a review artifact with blockers and no operations.

## 1. Blank-row FF append

Grammar: `xray-blank-row-ff-append-v1`

Inputs:

- one complete 512-word image;
- `FFWindowDescriptor`, including descriptor-supplied shared bounds, physical
  IFF start, complete-image digest, and provenance text;
- one or more `FFRecordIntent(chain, block, data, intent_id)` objects;
- a named `FFReservePolicy`.

The logical record is encoded internally as:

```text
(data16 << 16) | (block10 << 6) | one_hot_chain5
```

There is no row field in `FFRecordIntent`. The allocator independently replays
the physical prefix, derives one-past-the-final-nonzero frontier, and assigns
only contiguous zero rows after it. A zero hole before a later occupied row is
not reused. All-one and chain-31 invalidations are decoded but never reclaimed.
A later `(chain, block)` record replaces the earlier logical payload, so a
logical 1-to-0 change is representable by a new record without pretending the
old physical row was erased.

The caller supplies a named reserve policy whose hard sum covers boot buffer,
correction, recovery, SM re-disable and revert-tail rows. A plan that fits
only by consuming a **supplied nonzero** reserve is refused. The pure offline
API permits the all-zero default for modeling; it does not thereby establish
recovery space or execution eligibility. The separate sealed append compiler
and backend require their own physical recovery and sixteen-row reserve proof.
Logical no-ops are refused because they waste finite OTP capacity.

`inert_then_arm=True` represents two separate review steps:

1. append the chain-zero word;
2. add only the typed one-hot chain bits.

The model refuses a zero inert phase. It does not make either pulse eligible,
and it explicitly records that two independent irreversible actions would be
required.

```python
import xray_storage_planes as planes

result = planes.plan_ff_append(
    main_words,
    planes.FFWindowDescriptor(S, E, physical_iff_start,
                              planes.words_sha256(main_words), capture_id),
    [planes.FFRecordIntent(1, 23, 0x0000, "nvlink-block-23")],
    planes.FFReservePolicy(boot_buffer_rows=1, correction_rows=2,
                           recovery_rows=2, sm_redisable_rows=4,
                           revert_tail_rows=4),
    inert_then_arm=True,
)
```

## 2. Conventional / FPF columns

Grammar: `xray-typed-fpf-columns-v1`

`FPFAction` accepts a field ID and either `assert-primary` or
`assert-adjacent`; it never accepts a row or bit. The neutral adjacent name is
intentional: several coordinates have direct `_CONTROL` names, while the
claimed undo polarity is not uniformly demonstrated by isolated cold tests.
Each named policy expands to both primary and redundant copies, the directly
selected role, and every typed related column required in `RCHK`.

The initial allowlist is:

| Field ID | Data/primary copies | Typed adjacent copies | Implemented typed actions |
|---|---:|---:|---|
| `OPT_SM_TTU_EN` | rows 2/3 bit 20 | rows 2/3 bit 21 (named control; sense unproven here) | primary, adjacent |
| `OPT_SM_SPEED_SELECT_DP` | rows 6/7 bit 26 | rows 6/7 bit 27 (named control; proposed undo) | primary, adjacent |
| `OPT_ECC_EN` | rows 6/7 bit 28 | rows 6/7 bit 29 (named control; polarity incomplete) | primary, adjacent |
| `OPT_ROW_REMAPPER_EN` | rows 48/49 bit 5 | none asserted | primary only |
| `OPT_OPENGL_EN` | rows 6/7 bit 18 | rows 6/7 bit 19 (named control; sense unproven here) | primary, adjacent |
| `OPT_VGX_EN` | rows 22/23 bit 19 | rows 22/23 bit 20 (named control; sense unproven here) | primary, adjacent |

The row-remapper policy deliberately does not manufacture a bit-4 or bit-6
neighbor. Typed relationships must never be replaced with a generic `bit ^ 1`
rule.

The planner requires the complete conventional image **and all eight RIR
words**. It decodes both 16-bit RIR entries in each row and refuses a selected
field when a valid RIR record targets any of that field's protected data,
control, or undo columns. It also refuses primary/redundant disagreement as a
possible partial state; it does not infer that burning the missing copy is a
safe repair. Every planned delta adds exactly one previously clear allowlisted
bit.

Unknown fields, absent role coordinates, and unknown actions return review-only
material with an empty operation list. Adding a field requires an explicit
policy and tests; it cannot be supplied at runtime as coordinates.

```python
result = planes.plan_fpf_actions(
    conventional_words,
    [planes.FPFAction("OPT_ECC_EN", "assert-primary", "ecc-data")],
    rir_words,
)
```

`RCHK` proves only that the artifact includes the direct and typed related
columns. It does not prove the name, polarity, sufficiency, health, or safety of
the field.

### Console 2.0 native-target review

`review_native_column_targets(main, rir, live_readouts, iff_start)` adds a
read-only, source-pinned diagnostic for the six native column targets proposed
by `portz3r0/pico-ga100vfi-console@160ae9a`. The result is included in each
candidate card as `native_column_target_review`; its evidence stage always has
`plannable=false` and `execution_eligible=false`. It does not create an OTP
operation or turn any of these proposals into an approved burn.

For each field it reports both physical copies, the explicit live option bit,
the target bit, the selected and related RCHK columns, and one of
`at-target`, `review-candidate`, `blocked`, or `refused`. A mismatched copy,
pre-asserted undo/control bit, or already-asserted burn bit without the target
effect refuses that field. Missing or disagreeing live senses, an uncertain
IFF suffix, conflicting IFF writes, RIR collisions, and a missing/mismatched
post-ECO ECC subrevision block the relevant feature. The remapper requires
physically present or separately reviewable ECC and an unasserted ECC
control/undo bit; a software ECC override is insufficient. A field refusal is
kept distinct from a feature-wide blocker, so other independent targets remain
visible without treating a partial ECC bundle as usable.

The candidate card also reports `hbm_cfg1_runtime_review`. CFG1 is mutable
runtime geometry, so it can corroborate an observed boot configuration but
cannot prove package density, addressability, or an HBM unlock ceiling.

## 3. Permanent IFF

IFF is a variable-length early-reset command stream, not an FF chain. The
decoder recognizes these low-five-bit opcodes only when type bit 5 is set:

| Opcode | Record | Rows | Planning status |
|---:|---|---:|---|
| `0x1b` | poll dword | 3 | decode only |
| `0x1c` | modify dword | 3 | typed grammar exists; no current target policy |
| `0x1d` | write dword | 2 | two named SS0/SS1 target policies |
| `0x1e` | set field | 1 | decode and typed grammar; no current target policy |
| `0x1f` | invalidated | 1 | decode/invalidation only |
| `0x00` | null | 1 | decode only |

Operands are consumed as operands even if their low bits resemble an opcode.
Unknown opcodes and truncated records fail closed. A SET_FIELD with zero width
or a field crossing its dword is retained in the decode record but cannot be
represented as a valid IFF command. A structurally valid active SET_FIELD
without a named target mapping blocks typed prefix and retarget planning:
target-state replay cannot prove that it leaves the requested register alone.
No IFF CRC is invented.

### Exact descriptor and suffix binding

`IFFDescriptor` binds:

- descriptor-supplied `fuseless_start` and `fuseless_end`;
- `active_start`, the first physical active IFF command;
- `active_last`, the end of the final active command;
- independent optional `live_start`/`live_last` pointer values;
- the complete 512-word image digest;
- the exact physical suffix digest;
- software-override/fusing inactivity and provenance.

The physical boundary may precede the live pointer immediately after a prefix
was programmed but before the next cold load. The live start must still land
on an active decoded command header, never in an operand. The live last pointer
must end a decoded record; it may end on explicit null padding and therefore
need not equal the final active command row. Effective-state replay is bounded
to the inclusive live interval. A nonzero live register is not treated as sole
physical-boundary authority, and changing it cannot reclaim OTP. Decode can
represent a pending physical/live epoch, but every planner refuses it until a
cold load and fresh complete capture rebase the two starts.

### Named target policies

Permanent and volatile planning accept no raw address. The initial policies
are the exact retained speed-override recipe:

| Target ID | Address | Allowed operation/value |
|---|---:|---|
| `FEAT_OVR_SM_SPD` | `0x0082381c` | WRITE `0x88888888` |
| `FEAT_OVR_SM_SPD_1` | `0x00823820` | WRITE `0x00000008` |

These produce the known words:

```text
0x082381fd 0x88888888 0x0823823d 0x00000008
```

The recipe is not assigned universal rows. `plan_iff_prefix` derives its rows
from the supplied physical suffix. On a conditioned specimen with a physical
suffix beginning at 488, it selects blank rows 484–487; on another state it may
select other rows or refuse. It requires every prefix row to be zero, preserves
every byte of the original suffix, replays the combined stream, and enforces a
hard FF/IFF gap reserve.

```python
result = planes.plan_iff_prefix(
    main_words,
    descriptor,
    [planes.IFFWriteDwordIntent("FEAT_OVR_SM_SPD", 0x88888888, "ss0"),
     planes.IFFWriteDwordIntent("FEAT_OVR_SM_SPD_1", 0x00000008, "ss1")],
    planes.IFFReservePolicy(ff_future_rows=4, correction_rows=4,
                            recovery_rows=4),
)
```

`plan_iff_replacement` is retained as a narrowly typed **empty-stream
initializer**. It refuses any active physical IFF command rather than claiming
that invalidating or replacing a factory command is safe. It scans backward,
preflights complete records, protects the derived pre-existing FF frontier and
hard reserve, and uses only monotonic additions. Existing streams must use the
suffix-preserving prefix route or a separately named exact in-place policy.

### Exact in-place retarget

`plan_iff_retargets` is separate from prefix allocation. Its sole initial
policy, `P2P_PRIV_FROM_FACTORY_TRAP13`, requires exactly one live factory
WRITE_DW command `0x00122634 = 8`, no existing target command, and the exact
live interval. It models the strict 0-to-1 transformation to
`0x0013affc = 0xffffffff`, consumes no new row, and replays the suffix. It does
not accept caller-selected words or addresses and does not claim that P2P will
work after boot.

## 4. Volatile software IFF

Grammar: `xray-volatile-sw-iff-sandbox-v1`

`SWIFFSandbox` is an in-memory transcript state machine:

```text
new -> saved -> applied-awaiting-readback -> readback-verified -> restored
                                                   \-> poisoned
```

- `save(words, snapshot)` requires a certified physical row view, exact words
  for the snapshot interval, and digest equality;
- `apply(intents)` compiles only the same named IFF target policies and returns
  expected volatile words/state; despite the method name it performs no device
  write;
- `readback(words, snapshot)` consumes an independently supplied observation
  and requires byte-for-byte equality;
- `restore(words, snapshot)` requires a third distinct observation that exactly
  matches both the saved words and physical/controller state.

The digest scope is exactly the inclusive snapshot interval
`[iff_start, iff_last]` (or the empty sequence for `E+1,E`). Observation IDs
for save, readback, and restore must all differ. Any readback/restore mismatch
poisons the transcript and forbids continuation. Empty payloads are rejected,
avoiding an `E+1` interval overflow. The sandbox does not share the permanent
IFF allocator, does not claim reset safety, and never turns volatile success
into persistence evidence.

The separate `xray_sw_iff_sandbox.py` wrapper binds this state machine to
complete physical MAIN/RIR save and restore images, exact card/capture/tool
digests, a domain-separated event hash chain, deterministic lifecycle faults
and byte-for-byte transcript replay. Any applied-state mismatch stops before a
restore claim; any interval or complete-image restore mismatch becomes
`restore-uncertain`. It remains entirely offline. See
[Offline SW-IFF sandbox](SW_IFF_SANDBOX.md).

## 5. RIR

Grammar: `xray-rir-review-only-v1`

`review_rir_change` can represent an eight-word before/after hypothesis with
per-row changed, 0-to-1, and 1-to-0 masks plus evidence references. Its result
always has:

```text
representable=true
plannable=false
execution_eligible=false
physically_validated=false
execution_surface=null
```

There is deliberately no RIR allocator, reserve policy, command model, or
execution transition. Polarity, precedence, interaction with conventional
columns, physical programming behavior, and cold recovery must be proven
before a different grammar could be proposed.

## Cross-check against pico-ga100vfi-console

This design was independently cross-checked against
`portz3r0/pico-ga100vfi-console` commit
`2a07acca721723a2a29f0f014e54d250db41a9ee`, specifically
`host/ga100vfi/console/ga100_ff.py` (`Record`, typed IFF record, `IffPatch`,
`ColumnRecord`, `Snapshot.free_rows`, `make_plan`, and `check_column_rir`). No
execution code was imported.

| Console behavior | Typed-plane disposition |
|---|---|
| FF records are last-wins `(chain, block)` payloads | Preserved; rows are selected only by the blank-frontier allocator |
| Free rows begin after the final occupied FF row; earlier holes are not reusable | Preserved |
| Physical IFF boundary can precede the stale live pointer after a new prefix | Preserved as separate `active_*` and `live_*` descriptor fields |
| IFF operands are not parsed as commands | Preserved, including exact variable record lengths and truncation refusal |
| New IFF commands prefix and preserve the existing suffix | Preserved by `plan_iff_prefix`, with an added exact suffix digest and hard reserve |
| P2P reworks two exact existing IFF words by strict OTP addition | Preserved as its own named retarget grammar; no append capacity is charged |
| Column writes add one allowlisted bit in both copies | Preserved as typed actions; a pre-existing copy mismatch is refused |
| RIR records targeting selected columns block column programming | Preserved as a mandatory eight-word FPF planning input |
| Rows/bit relationships are defined by named fields | Preserved; generic adjacent-bit inference is rejected |
| `FF_START=222` and a 512-row layout are accepted for the supported GA100 setup | `512` is the image transport size, but shared bounds must be supplied and digest-bound; row 222 is not a universal allocator constant |
| Cost must fit current free rows | Strengthened: supplied reserves are hard constraints; the hardware-inert typed API allows an explicit zero-reserve review, while sealed append admission separately requires recovery rows plus sixteen stable, contiguous blank rows |
| Direct console burner can act on `Record`/typed IFF record/`IffPatch`/`ColumnRecord` | Rejected here; these artifacts have no transport or execution path |
| Current column allowlist includes ECC, row remapper, TTU control, DP control, OpenGL, and VGX | Mirrored as typed review policies, without importing its execution eligibility claims |
| ECC shadow-IFF recipe is retired after a failed cold trial | Not imported as a target policy; unknown targets remain review-only |
| Poll records are not part of ordinary planning | Decoder recognizes them for faithful observation, but no poll target policy exists |

The comparison does not validate either implementation electrically. In
particular, a valid P2P retarget, SS0/SS1 prefix, FPF relation, or RIR
noncollision still needs exact-card qualification, independent review, cold
reproduction, functional tests, and a separately designed irreversible
transaction boundary.

## Deliberate limitations

- no PCI/card identity, generation, D0, BAR, driver, waveform, journal, key, or
  reviewer binding—the authenticated native manifest must supply those in a
  later layer;
- no generic FF row, FPF coordinate, IFF address/value, RIR record, or MMIO
  input;
- no inferred missing block, missing row, timeout-as-absence, fixed free-pool
  endpoint, or guessed adjacent column;
- no signature is interpreted as correctness or authorization;
- no rollback claim: later FF/IFF replay may supersede logical state, but OTP
  capacity remains consumed;
- no cleanup/retry model after an ambiguous irreversible action;
- no semantic or functional claim for ECC, P2P, speed selectors, OpenGL, VGX,
  row remapping, or TTU merely because a post-image replays structurally.

The 22 unit tests cover complete-image requirements, last-wins FF replay,
frontier holes, hard reserves, inert-then-arm shape, exact typed RCHK closure,
redundant-copy mismatch, RIR collisions, SS0/SS1 decode and conditioned prefix,
physical/live IFF distinction and stale-epoch refusal, live-last record
alignment, malformed or unmapped SET_FIELD suffix refusal, exact P2P
retargeting, suffix-digest mismatch, FF-safe empty-stream
initialization, SW-IFF word/digest/observation binding and poison behavior,
permanent RIR refusal, and absence of a generic hardware-write surface.
