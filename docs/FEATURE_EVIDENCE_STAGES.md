<!--
SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Feature evidence stages

`xray_feature_stages.py` is the single offline evidence model for feature
claims in 170HX-XRAY. It records what has been shown; it does not read a GPU,
authorize a plan, or execute an operation.

The only valid progression is:

```text
observed
  -> representable
    -> plannable
      -> execution-eligible
        -> physically-validated
```

Each arrow is a hard gate. Passing one stage never implies the next stage,
and evidence cannot be inserted at a later stage until the immediately
preceding stage has passed. A feature with unknown coordinates may reach
`representable`, but it remains **review-only** and cannot become `plannable`.
When several active supporting records at one stage describe the same feature,
**every** coordinate must be known before that stage can shed review-only
status. One known profile cannot make another included profile's unknown
coordinate plannable. A later record can resolve the unknown only through
explicit same-stage supersession of its evidence ID.

## Stage contract

| Stage | Meaning | Minimum evidence |
|---|---|---|
| `observed` | A behavior, field, coordinate candidate, or state was directly recorded. | At least one active supporting record with a source, reason, timestamp, and confidence. |
| `representable` | The observation can be represented without information loss in the XRAY model. | Passed `observed` plus supporting representation evidence. Unknown coordinates stop here as review-only. |
| `plannable` | A bounded target can be compared to a complete current state without violating a known defect floor. | Passed, non-review-only `representable`; known coordinates; complete pre-state; complete post-state; defect floor preserved; route scoped. |
| `execution-eligible` | Independent review and the operational safeguards needed for this exact specimen and state have been evidenced. | Passed `plannable`; known coordinates; exact-current capture; independent review; two-person approval; recovery ready; kernel ownership; electrical qualification; waveform binding; and any feature-specific gates. |
| `physically-validated` | The intended result survived physical testing, power cycles, and independent reproduction. | Passed `execution-eligible`; known coordinates; functional validation; isolated A/B evidence; independent reproduction; repeated cold boot; and feature-specific workload evidence. |

“Execution-eligible” is an evidence classification, not authorization. Exported
feature and route records always state that planning authority and execution
authority are false.

## Evidence records

Every `EvidenceRecord` carries:

- a catalog feature and exact stage;
- `source` and `reason` strings;
- integer `confidence` from 0 through 100;
- a timezone-aware observation timestamp;
- `known` or `unknown` coordinate status;
- strict boolean claims;
- `supports` or `contradicts` disposition;
- optional source-artifact SHA-256;
- evidence scope: specimen, board, architecture, or software;
- explicit IDs of same-stage records it supersedes.

The evidence ID is a SHA-256 over the canonical semantic record. An active
contradiction blocks the stage. It is not erased by a newer timestamp or a
higher confidence score: a later record must explicitly supersede its exact
evidence ID. Supersession cannot cross stages. Confidence is conservative:
XRAY reports the minimum confidence among active supporting records rather
than averaging disagreement into apparent consensus.

Required claims may be composed from several active supporting records. This
allows, for example, electrical qualification and independent review to keep
their distinct sources. Every required claim must be present in that union;
one active contradiction still blocks the whole stage.

Supersession is explicit, same-stage, content-addressed and strictly
chronological: the superseding record's normalized UTC time must be later than
every record it names. Plannable and later evidence must bind a SHA-256 artifact;
a prose assertion cannot advance an irreversible route.

## Feature catalog and extra gates

All catalog features use the generic stage gates above. The following table
lists the additional feature-specific execution and physical-validation
evidence. A dash means that generic evidence is still required, but no extra
feature-specific claim is added.

| Feature | Scope | Additional execution evidence | Additional physical evidence |
|---|---|---|---|
| `hbm` | HBM, FBP, FBPA, FBIO, ROP/L2 topology and usable capacity | — | HBM address/data test; HBM ECC test; long-duration stability |
| `sm_topology` | GPC, TPC, PES and SM topology; defect-floor closure | — | Per-SM-ID stress; operation-class test; long-duration stability |
| `pcie` | Endpoint and root-port width/generation policy | — | Endpoint/root-port training; PCIe traffic test |
| `a100_identity` | Device identity, board binding and VBIOS migration | Board-bound VBIOS digest; external SPI recovery | Driver bind; VBIOS cold boot |
| `nvlink_global` | Global NVLink floorsweep and policy | Board NVLink presence | NVLink training; NVLink traffic |
| `nvlink_per_link` | Per-link mapping and physical routing | Per-link mapping proven; board routing proven | Per-link training; per-link traffic |
| `mig` | MIG capability and partitioning | — | MIG lifecycle |
| `nvdec` | NVDEC enablement | — | Media workload |
| `nvjpg` | NVJPG enablement | — | Media workload |
| `ofa` | Optical Flow Accelerator enablement | — | Media workload |
| `ss0` | SM speed-select override group 0 | — | Operation-class test; performance envelope |
| `ss1` | SM speed-select override group 1 / IMLA4 | — | Operation-class test; performance envelope |
| `dp` | Double-precision speed selector | — | FP64 correctness; performance envelope |
| `ecc` | ECC enablement and actual correction | — | Injection/correction; counter validation; scrub validation |
| `reconfig` | TPC/GPC reconfiguration masks | — | Topology enumeration; per-SM-ID stress |
| `speed_selectors` | Integer, floating-point and tensor rate selectors | — | Operation-class test; performance envelope |
| `remapper` | Row-remapper control and behavior | — | Remapper behavior test |
| `vgx` | VGX/vGPU policy | — | VGX workload |
| `opengl` | OpenGL/graphics policy | — | Graphics workload |
| `ttu` | TTU control | — | TTU workload |
| `sriov` | SR-IOV capability | — | VF lifecycle |
| `oc` | Clock, voltage and overclock policy | — | Power/clock/thermal envelope; long-duration stability |

The catalog deliberately distinguishes global NVLink evidence from per-link
mapping and board routing. It also distinguishes an ECC bit observation from
demonstrated correction, counters, and scrub behavior. These claims must not
be inferred from a neighboring feature or another architecture.

## Route aggregation

A `RouteDefinition` names required and optional feature-stage floors.
`aggregate_route()` evaluates each feature independently and reports:

- whether every required feature meets its requested stage;
- each feature's maximum established stage and blockers;
- the maximum common stage across required features;
- the lowest confidence across every prerequisite stage of every required
  feature;
- the complete de-duplicated source, reason, and evidence-ID chain;
- optional feature gaps without using them to fail the route.

Missing, contradictory, or review-only required features fail closed. Route
aggregation never promotes a feature, fills missing coordinates, or turns a
valid artifact into authorization.
Merging a fully mapped profile with a second profile that still has an active
unknown target for the same required feature fails the route's `plannable`
floor, even if the first profile alone would pass.

For candidate routes, the frontend also checks every referenced profile ID
against the card's exact profile inventory. Duplicate profile or route IDs and stale
embedded presence, image-digest or operation-count metadata are rejected.
A route with an absent referenced profile retains its feature evidence for
review, but `route_evaluation.passed` is false and names each missing profile
in `component_blockers`. This prevents a different included profile from
accidentally satisfying all feature floors on behalf of an omitted epoch.

## Planner, dump, and report integration

`xray_feature_frontend.py` is the sole adapter between structured XRAY planner
artifacts and this state machine. It never derives evidence from a profile or
route name. Candidate evidence is admitted only from typed field targets,
their source/reason/confidence records, complete pre/post image digests, and
independently replayed transition and RIR proofs.

The specimen candidate planner emits one canonical 22-feature matrix for every
profile, then recomputes merged card and route matrices. The legacy offline
goal planner emits only `observed` and review-only `representable` evidence;
its zero-operation plans cannot become `plannable`. Full-dump independently
recomputes every embedded goal matrix. Full-report independently recomputes
every candidate profile/card/route matrix before showing a condensed Markdown
table. JSON, JSONL and canonical-binary candidate transports carry the same
complete matrices.

The adapter enforces these additional invariants:

- ambiguous `{146,371}` media coordinates remain review-only for individual
  NVJPG and OFA attribution;
- direct register names alone never become physical programming coordinates;
- absent mappings create no evidence, even when a profile name resembles a
  feature;
- a missing route component cannot be silently ignored even if another
  included profile supplies the same feature-stage floor;
- execution-eligible and physically-validated remain empty unless explicit
  higher-stage records pass the shared engine;
- retained layout-v2 bundles remain valid historical evidence, but their lack
  of this newer matrix grants no stage.

## Offline example

```python
from xray_feature_stages import (
    EvidenceRecord,
    FeatureState,
    GENERIC_PLANNABLE_CLAIMS,
)

state = FeatureState("hbm")
state = state.with_evidence(EvidenceRecord(
    feature="hbm",
    stage="observed",
    source="artifact://same-die-capture.json",
    reason="complete offline capture contains the candidate topology state",
    confidence=90,
    observed_at="2026-12-02T10:00:00+00:00",
    coordinate_status="unknown",
))
state = state.with_evidence(EvidenceRecord(
    feature="hbm",
    stage="representable",
    source="review://decoder-round-trip",
    reason="known coordinates round-trip without loss",
    confidence=88,
    observed_at="2026-12-02T11:00:00+00:00",
    coordinate_status="known",
))
state = state.with_evidence(EvidenceRecord(
    feature="hbm",
    stage="plannable",
    source="review://bounded-route",
    reason="complete pre/post state preserves the measured defect floor",
    confidence=85,
    observed_at="2026-12-02T12:00:00+00:00",
    coordinate_status="known",
    claims={name: True for name in GENERIC_PLANNABLE_CLAIMS},
))

assert state.maximum_stage == "plannable"
assert state.as_dict()["authority"]["execution_authority"] is False
```

This example only classifies offline evidence. It does not make the target
safe, authorize a fuse plan, or perform device access.

The same engine is available to headless callers through a strict JSON bundle:

```sh
python3 tools/170hx_feature_evidence.py catalog --output feature-catalog.json
python3 tools/170hx_feature_evidence.py evaluate evidence-bundle.json \
  --output feature-evaluation.json
```

The bundle parser rejects duplicate keys, floating-point/nonfinite values,
unknown members and out-of-order stage records. Its output retains false
planning/execution authority flags regardless of the highest evidence stage.
