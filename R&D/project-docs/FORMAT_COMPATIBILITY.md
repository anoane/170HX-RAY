<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Format and plan compatibility contract

This document defines what “round trip” means in 170HX-XRAY. A row-preserving
conversion is not automatically a producer-compatible container, and a
producer-shaped JSON object is not a verified plan.

## Guarantee levels

| Level | Guarantee |
|---|---|
| `B0` | Byte-identical preservation after strict validation. No semantic mutation is accepted. |
| `B1` | Lossless producer container: all typed and unknown members, passes, errors and metadata survive; JSON whitespace may change. |
| `B2` | Physical-state equivalence: known/unknown MAIN rows, RIR, registers and failed-read state survive. |
| `B3` | Decoded-state equivalence: dynamic FF/IFF replay and logical fields are equal. |
| `B4` | Plan equivalence: complete BASE/POST, ordered operations, conditions, protected columns and intended targets are equal. |
| `P` | Projection only. The artifact carries an explicit loss report and creates no authority. |

The levels are cumulative only when explicitly stated. A `B2` capture does not
imply `B4`, and a signature does not upgrade any level.

## Current exact guarantees

| Artifact | Current guarantee | Hard boundary |
|---|---|---|
| GA100DMP v1/v2 | Strict frame/hash/image parsing; validated unmodified artifacts can be re-emitted at `B0` | v1 `IDV1` is structurally checked but its legacy digest algorithm is not independently established |
| GA100PLN v2 | Strict Ed25519/IDV2/BASE/POST/ordered STEP/masked COND/typed RCHK parsing; unmodified signed bytes can be re-emitted at `B0` | Signature validity is provenance, never correctness, review, authorization or eligibility |
| GA100DMP↔GA100PLN | Exact `IDV2` and complete 512-word DMP MAIN = plan BASE binding | A matching base does not prove the plan is safe or current at execution time |
| Danylo backup directory | Manifest closure, every file digest, exact backup MAIN/RIR hashes, and two equal complete MAIN JSONL passes (`B1/B2`); validated directory re-emission is `B0` | Directory validation is separate from plan-policy validation; neither grants write authority |
| XRAY portable JSON/JSONL/raw/indexed | Row semantics described by each exporter and its loss report | Metadata-free transports cannot preserve container semantics |
| `ffcalc-json`, `xpatrik-json`, `dstoro-projection-json` | `P` | These are actionable producer-shaped projections and require explicit risk acknowledgement |

The Danylo row above describes the directory codec. The separate plan codec
has now also replayed the retained `plan.json` through the 2026-11-21
`validate_plan()` implementation and independently reached the same complete
post image at `B4`; that does not make the plan portable or authorized.

## Current JSON and console compatibility

The compatibility pass is pinned to these locally retained revisions:

These are the revisions exercised by the existing cross-producer fixtures,
**not** the latest fetched upstream tips. The December 10 refresh found ffcalc
`30f46ff663fe6d631a70b42d0399926aab06b943` and console
`5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`; their newer field and
planner changes are reviewed in
[the dated reconciliation](UPSTREAM_RECONCILIATION_2026-12-10.md), but are not
yet covered by a complete new same-target `B4` differential corpus. Updating
those fixtures is an open [roadmap gate](ROADMAP_COMPLETION_2026-12-10.md).

| Producer | Revision used by the tests |
|---|---|
| `cmp170hx-ffcalc` | `2a438ba1a09ea310453a2f92233aabcc57a1c7e8` |
| `pico-ga100vfi-console` | `2a07acca721723a2a29f0f014e54d250db41a9ee` |
| `ga100-ff-tools` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| Danylo tool/bundle | 2026-11-21 validator with the retained 2026-11-17 bundle |
| xPatrik/CMPGlitch | retained `CMPGlitch.zip` source, not a Git commit |

`xray_format_ir.py` provides the conventional-FF compatibility IR. The
separate read-only `xray_console_compat.py` is intentional: flattening a
direct column, conventional FF append, IFF append and in-place IFF patch into
one `PlanRecord` would erase their different baselines, ordering and safety
conditions.

The hardware-inert standalone frontend is
`tools/170hx_console_compat.py`. It exposes only validation, reporting and
byte-identical B0 re-emission:

```bash
python3 tools/170hx_console_compat.py schema
python3 tools/170hx_console_compat.py snapshot snapshot.json \
  --output snapshot.report.json --reemit snapshot.preserved.json
python3 tools/170hx_console_compat.py plan plan.json --snapshot snapshot.json \
  --expected-post post-512.json --output plan.report.json
python3 tools/170hx_console_compat.py queue queue.json --variant api \
  --snapshot snapshot.json --expected-post post-512.json
python3 tools/170hx_console_compat.py queue localStorage.json \
  --variant localstorage --reemit localStorage.preserved.json
python3 tools/170hx_console_compat.py journal journal.jsonl \
  --output journal.report.json --reemit journal.preserved.jsonl
```

It creates reports/copies only when explicitly asked, refuses overwrites, and
has no GPU, MMIO, programming, semantic rewrite or execution command.

| Artifact | Implemented guarantee | Important limit |
|---|---|---|
| ffcalc snapshot/plan | Unknown JSON members and source bytes survive at `B0/B1`; complete rows reach `B2`; FF replay reaches `B3`; a caller-supplied complete post image can reach `B4` | ffcalc logical target names are not an independently supplied field registry |
| xPatrik/CMPGlitch dump/plan | Unknowns/source survive; timeout rows remain unknown; conventional records are independently decoded/replayed; complete expected post can reach `B4` | The retained tool has no standalone strict plan-loader API; its native replay helper is exercised, and mode-specific targets remain a declared loss |
| ga100-ff-tools dump/plan | Producer occupancy/fingerprint is independently recomputed and compared with the current loader; record replay and complete-post `B4` are supported | Its contiguous-prefix/fixed-range assumptions are producer-format constraints, not GA100 facts |
| Danylo backup/plan | Exact identity/policy/backup-hash binding, append-history replay and complete-post `B4`; the retained real plan also passes its native `validate_plan()` | The fixed policy and defect floor are not portable to another card |
| Console typed `Snapshot` | Exact 512 MAIN and optional eight RIR words, dynamic physical/live IFF geometry, operand-aware IFF decoding, FF replay, `B0`–`B3` | Named option readouts are preserved but their hardware meaning is not re-proven by the codec |
| Console typed `Plan` | Four distinct planes, exact executor order, dynamic free interval, complete IFF suffix preservation, sequential multi-bit rows, complete primary/redundant column pairs, typed adjacent RCHK columns, RIR collision refusal when rows are supplied, exact paired P2P retarget and optional complete-post `B4` | Feature/target names are producer claims; live held-window and runtime rebuild gates are not serialized. A missing RIR image remains an explicit unresolved loss |
| Console localStorage queue | Exact `B0/B1`, including the current omission of JavaScript `undefined` members | Rows are unresolved; it cannot reach physical replay or `B4` |
| Console API queue | Direct/FF/IFF kinds, exact queue fingerprint, complete-baseline replay, typed known RCHK adjacency and optional `B4` | Rows 484–487 are only the current console macro format. Unknown direct fields remain explicitly untyped; the service's generic `column ^ 1` rule is not imported as authority |
| Console planner journal | Exact JSONL bytes, typed plan binding, ordered intent/durable-command/verification phases, blank-IFF-operand handling, ambiguity classification and complete-image digest | A journal records an attempted transaction; it does not authorize another one |

All JSON codecs reject duplicate keys, booleans as integers, floats,
non-finite values, out-of-range words and missing complete baselines. No absent
row or block is changed to zero.

The console typed codec models adjacent RCHK columns by field relation:

- TTU control/data: bits 21/20 on rows 2/3;
- ECC data/control: bits 28/29 on rows 6/7;
- DP data/control: bits 26/27 on rows 6/7;
- OpenGL data/undo: bits 18/19 on rows 6/7;
- VGX data/undo: bits 19/20 on rows 22/23;
- row-remapper bit 5 on rows 48/49 has no invented adjacent bit.

## B4 differential result

The test suite constructs one complete physical baseline, including its
existing IFF suffix, and one conventional chain-1 append that changes the
same `(chain, block)` target. It imports producer-shaped ffcalc,
xPatrik/CMPGlitch, ga100-ff-tools, Danylo and console plans, independently
replays each, and requires all five to equal the same complete post image and
decoded target before any is labelled `B4`.

This common intersection is deliberately small:

| Intended change | ffcalc | xPatrik/CMPGlitch | ga100-ff-tools | Danylo | console typed |
|---|---:|---:|---:|---:|---:|
| Conventional FF append with complete base/post | `B4` | `B4` | `B4` | `B4` | `B4` |
| Direct conventional/FPF column | unrepresentable | unrepresentable | unrepresentable | unrepresentable | typed |
| Dynamic IFF append | unrepresentable | unrepresentable | unrepresentable | unrepresentable | typed |
| In-place allowlisted IFF patch | unrepresentable | unrepresentable | unrepresentable | unrepresentable | typed |
| Typed adjacent RCHK condition | unrepresentable | unrepresentable | unrepresentable | unrepresentable | typed known fields only |

“Unrepresentable” is not silently projected into an FF record. A valid common
row delta also does not prove that differently named producer feature targets
are semantically identical; each codec retains that as a loss unless an
independent target registry is supplied.

The generic FF replay now stops at the first physical IFF command and consumes
no IFF operand as an FF record. Plan rows at or beyond that captured boundary
are refused. Constants `222..487` remain the named public producers' declared
intervals only; the console typed path derives its usable endpoint from the
complete image and live descriptor.

## Signed-plan use

`inspect-ga100-artifact` verifies a GA100PLN directly. `plan` and `full-dump`
can bind an exact public key to each binary reference:

```bash
python3 170HX-XRAY.py plan capture.json \
  --reference-plan plan.ga100pln \
  --reference-plan-public-key plan.ga100pln=reviewer-public.pem \
  --require-valid-reference-signatures \
  --output plan-review.json
```

Even on success, the imported reference has
`imported_as_authority=false` and `used_to_construct_operations=false`.

Bind a collector image to a signed plan independently:

```bash
python3 170HX-XRAY.py bind-ga100-plan capture.ga100dmp plan.ga100pln \
  --public-key reviewer-public.pem --require-valid-signature \
  --output binding.json
```

This requires a v2 DMP IDV2 and byte-semantic equality of all 512 BASE words.

## Byte-preserving re-emission

Binary and directory B0 commands do not provide editors. That is deliberate:
changing any signed plan byte invalidates its signature, and reconstructing a
backup from unrelated rows would invent authority-bearing metadata.

```bash
python3 170HX-XRAY.py reemit-ga100-artifact plan.ga100pln \
  --public-key reviewer-public.pem --require-valid-signature \
  --output preserved.ga100pln --report preserved.report.json

python3 170HX-XRAY.py inspect-dstoro-bundle backup-dir --output inspection.json
python3 170HX-XRAY.py reemit-dstoro-bundle backup-dir preserved-backup \
  --output preserved-backup.report.json
```

## Remaining compatibility work

- Typed console inspection is available through the standalone read-only
  frontend above. It is intentionally not duplicated in the busy main CLI
  dispatcher; this is not a claim that all Phase-1 producer formats or
  physical semantics are complete.
- No correction-author native GA100DMP/GA100PLN file/public-key pair was
  supplied, so those historical signature/execution claims remain untested.
- Cross-producer `B4` is proven only for the conventional FF intersection.
  Direct columns and IFF are correctly reported unrepresentable by the four
  FF-only formats, rather than flattened. Topology/HBM, PCIe and NVLink still
  need real producer-native fixtures whose target registries describe the
  same intended state.
- The current web queue accepts arbitrary direct columns and uses generic
  adjacency internally. XRAY preserves such queue bytes, but cannot upgrade
  an unknown field to typed RCHK or execution eligibility.

Until a codec's producer validator and complete-baseline replay pass, its
corresponding output remains `P`, regardless of filename or JSON shape.
