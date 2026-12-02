# Public GA100 FF planner reproduction audit

Date: 2026-11-23 (Europe/Rome)  
Scope: offline execution only; no GPU, MMIO, controller, volatile-write, or OTP
path is present in the harness.  This report does not authorize programming.

## Result

The retained public plan histories and the executable public planners are now
separate, reproducible evidence classes:

- [`170hx_plan_source_audit.py`](../tools/170hx_plan_source_audit.py) faithfully
  normalizes four reported histories (19-row FF-BURN-MAP, 20-row CMPGlitch,
  16-row Danylo, and the 15-row failed row-486 history).
- [`170hx_public_plan_reproduction.py`](../tools/170hx_public_plan_reproduction.py)
  executes every distinct retained offline planner lineage against the four
  certified physical captures, normalizes its records, independently replays
  them, and compares its final changed blocks with the current RAY candidates.
- [`170hx-ray-public-plan-reproduction-2026-11-23.json`](./170hx-ray-public-plan-reproduction-2026-11-23.json)
  contains all raw normalized records, source hashes, comparisons, refusals,
  and machine assertions. It is bound to current RAY candidate SHA-256
  `95552f739b016f17cc65146462bd6ceee9b10d01032dd42777afb68d5452e4a6`
  and exact RAY 3.6.1 Level-3 SHA-256
  `a33a8d25d7c874ffffa48fa7222e00e171236d074822f028fe990fd1cb6437b2`.

All 16 embedded cross-engine assertions and all 12 independent unit tests pass.
Every source imported or executed is pinned to its expected SHA-256; a changed
source aborts before execution.  Duplicate JSON keys also abort.

Final reproduction JSON SHA-256 after rebinding to that regenerated candidate
artifact and rerunning the hash-preserving CPython 3.9 compatibility loader:
`b2f7d2b6f0a54a3e47340414eaafd87d161c924d11212073f2c2babd59b9bc42`.
The loader changes only the in-memory AST for the retained third-party
zero-argument `int.bit_count()` calls on runtimes that do not provide that
method; source bytes and their authenticated hashes remain unchanged.

## Executed inventory and dates

| Planner lineage | Retained date/version | Exact disposition |
|---|---:|---|
| standalone public `ffplan.py3` v1 | 2026-11-16 | executed with its richest available memory + compute + `pcie-known` profile |
| `ga100-public-tools.zip` `ffplan.py3` v2 | 2026-11-16 | executed both full non-identity and full A100-identity profiles |
| `cmp170hx-ffcalc` | commit `94a16e5572a7b4464ca38073cc399919dcc1895e`, 2026-11-17 | exact default `plan()` execution |
| CMPGlitch `ff_derive*` components | archive dated 2026-11-16 | exact primary, PES, PCIe and NVLink CLI executions, plus composition tests |
| Danylo Storozhev `ga100_ff.py` | 2026-11-17 and 2026-11-21 packages | both `calculate()` implementations executed; planner outputs are byte-for-byte equivalent after normalization |
| `kprinssu/ga100-ff-tools` | commit `594e83ddd336469aea303d466d0c1d2a1edb2d05`, 2026-11-20 | exact default `noop + sm_hbm + pcie + nvlink` derive flow |
| `EthanZhangCN/cmp170hx-final-crack` | commit `feb61e250b357cae5acd424a6685b2f27c1e806a`, 2026-11-21 | exact `build_plan()` execution |
| `ahnguyen17/ga100-fuse-re` | commit `74dfb1666e35d87c9460c99c8d209330700a5aee`, 2026-11-13 | inventoried as a decoder/research corpus; it has no specimen-specific append planner to reproduce |

The newer Danylo package changes recovery/executor handling, not the planner.
The exact plans produced by its 17 November and 21 November files are identical
on all four specimens.  Certainty: 100% for these retained source versions.

## Four-card result matrix

Counts below are emitted records.  The kprinssu count includes its deliberate
same-value no-op row.  `REF` means the engine refused the specimen.

| BDF | Observed F | ffcalc default | Ethan | kprinssu | Danylo 17/21 | public v1 | public v2 full | v2 full + A100 ID |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 296 | 11 | 14 | 16 | 15 / 15 | 12 | 15 | 17 |
| `0000:41:00.0` | 297 | 13 | 16 | 18 | 17 / 17 | REF | REF | REF |
| `0000:82:00.0` | 298 | 13 | 16 | 18 | 17 / 17 | 14 | 17 | 19 |
| `0000:c1:00.0` | 297 | 14 | 17 | 19 | 18 / 18 | 15 | 18 | 20 |

The active physical IFF begins at row 488 on every specimen.  These executions
therefore validate only how each planner treats the supplied evidence; they do
not make row 487 a universal architectural boundary.

## Exact contradictions and corrected conclusions

### New controlling PCIe contradiction: block 39

Every retained public planner in this comparison still carries the historical
chain-2 block-39 transition `0x0782 -> 0x0580`, which clears bits 9 and 1. The
newer isolated cold-boot result retained in the corrected source audit requires
`0x0782 -> 0x0582`: clear bit 9 and preserve bit 1. Consequently, none of the
older whole public final maps is now an exact match for the corrected RAY PCIe
or combined-conversion profiles. The reproduction preserves this mismatch as
`public_only {2:39: 0x0580}` versus
`candidate_only {2:39: 0x0582}` instead of relabeling an old match as current.

This is 100% certain for the retained planner bytes and current candidate. It
does not by itself make the `0x0582` transition universally safe across dies;
that claim remains bounded by the isolated experiment and exact specimen state.

### `cmp170hx-ffcalc`

When the capture contains the current PCIe option words—as all four exact RAY
adapters do—the default target resolver chooses those current values before its
PCIe-zero fallback.  Consequently, default `ffcalc` emits **zero chain-2 PCIe
records on all four cards**.  Its report may say the PCIe bits are clearable,
but default plan generation does not clear them in this input state.

It also targets `SYS_PIPE_DISABLE` to the measured defective mask in the same
default plan.  Thus its final block 23 is not the NVLink-only result emitted by
the RAY NVLink profile.  This is an additional experimental system-pipe change,
not a harmless synonym for NVLink.  Correct version: make PCIe and SYS_PIPE
explicit, separately reviewed profiles; never infer that the default plan
covers PCIe.  Certainty: 100% behavior, 99% policy consequence.

### Ethan integrated planner

Ethan's default plan reproduces ffcalc's memory/compute/NVLink/SYS_PIPE edits
and adds the three isolated PCIe changes: chain 2 block 39, block 47 bit 3, and
block 49.  It does **not** apply the full block-46/block-47 MAGIC_D completion,
and it does not change device ID.  Its absent-defect fallback remains zero, so a
missing defect key means “enable everything”; all keys were deliberately
supplied in this reproduction, which proves the output but does not cure that
fail-open bug.  Correct version: missing defect evidence is fatal, SYS_PIPE is
opt-in, and isolated PCIe is distinct from exact A100 MAGIC_D.  Certainty: 100%.

### kprinssu and Danylo

Their final changed-block maps are identical to each other on every card but no
longer exactly match RAY's corrected intent because both retain block-39
`0x0580` while the current candidate uses `0x0582`. Kprinssu emits one additional same-value
no-op record, permanently consuming a row without changing the final logical
state.  Danylo does not.  Matching final maps do not imply matching safety:
their operation order differs from RAY's dependency-staged order, and neither
public output proves every interruption prefix, the RIR image, active-IFF
semantics, electrical eligibility, or cold feature operation.

Danylo's displayed SM prediction computes `TPC_DEFECTIVE | RECONFIG` and does
not apply the observed reconfiguration override.  It reports 108/120/120/122
SM for the four cards; the direct defect ceilings are 112/124/124/126.  Current
RAY decoding uses `disable | (reconfig & ~override)` for effective restrictions
and reports the defect-only architectural ceiling separately.  Therefore the
public prediction is four SM low on each retained specimen; neither number is a
stability or enumeration guarantee.  Certainty: 100% arithmetic/output, 90%
that the defect-only counts are achievable ceilings.

### Public `ffplan` v1/v2

V1 has no NVLink, Gen3-pair, full-MAGIC, or identity model. V2's full
non-identity and identity models reproduce the older public `0x0580` intent on
three specimens but no longer match the corrected RAY `0x0582` profiles. On
`0000:41:00.0`, both planners refuse because physical row
222 is a chain-31 word.  V2 records this as an unclassified reserved-chain
evidence gap and declines to infer the boundary.  This is a defensible
fail-closed refusal, not proof that the word is corrupt.  RAY retains the word
in its complete physical partition and does not borrow a meaning without
evidence.  Certainty: 100% behavior; chain-31 silicon semantics unresolved.

### CMPGlitch component scripts

The primary and subsequent PES script compose when PES is evaluated after the
primary stage, as intended.  The four independently generated primary, PES,
PCIe and NVLink files **cannot be concatenated from one baseline**: all four
specimens collide at append row 305 because the component scripts allocate
from independent/hard-coded thresholds.  A new physical capture and one shared
allocator are required between/around stages.

There is a second, card-specific defect: the PES completion script hard-codes
PES target zero.  Card `0000:01:00.0` measures `PES_DEFECTIVE=0x000007`, so that
script would omit known PES defects on this card.  The other three retained
cards measure zero.  Correct version: consume the same-card defect register,
abort if absent, merge every stage through one block/state model, and allocate
all rows once.  Certainty: 100% for the retained code and captures.

## Reproduction and tests

```text
python3 tools/170hx_public_plan_reproduction.py \
  --root . \
  --physical-dir research-evidence/170hx-ray-ai-ws-physical-2026-11-17 \
  --live research-evidence/170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/bundle/observations/observation-003/capture.json \
  --candidate research-evidence/170hx-ray-specimen-plans-exact-current-level3-native-v3.6.1-r2-2026-11-23.json \
  --output research-evidence/170hx-ray-public-plan-reproduction-2026-11-23.json \
  --replace

python3 -m unittest tools.tests.test_public_plan_reproduction -v
```

The test suite covers exact card/frontier/model counts, both input bindings,
all embedded assertions, Danylo version equivalence, the preserved `0x0580`
versus `0x0582` contradiction, kprinssu no-op semantics,
ffcalc's missing default PCIe records, the reserved-chain refusal, CMPGlitch
composition and PES defect containment, duplicate-key rejection, source-hash
tampering, retained-artifact freshness, and absence of an MMIO/controller
surface.

## Boundary of the result

This closes PLAN-01 at the public-algorithm and retained-history level.  It does
not validate any plan for irreversible use.  RAY candidates remain
`executable=false`; exact same-session recapture, electrical/controller state,
independent review, prefix recovery, cold readback, and feature-specific stress
tests remain mandatory before any later executor could be considered.
