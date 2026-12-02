# 170HX-RAY DEC-01..DEC-04 decoder hardening — 2026-11-23

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


## Scope and result

This pass independently revalidated the read-side FF, IFF, RIR, capacity and
TPC-topology decoders. It did not run live hardware, perform controller reads,
exercise a write path, edit a planner, or change release/version/hash files.
Both normal and sanitized editions received the same logic changes. The
sanitized tree still contains no occurrence of the forbidden internal-tree
name.

Two conclusions matter most:

1. The TPC status prediction had a real parenthesization bug. On the restricted
   state observed in all four cards, the supported empirical expression is
   `disable | (reconfig & ~reconfig_override)`, not
   `(disable | reconfig) & ~reconfig_override`.
2. GA100 RIR must **not** use the generic address-permuting `private recovered source` format.
   The Ampere factory explicitly does not wire that encoder. The separate
   GA100 poison path explicitly defines linear bits 15:2 as `Addr[13:0]`.
   Thus `0x0921/0x0923` targets absolute bit 584, as the pre-existing RAY
   decoder said. Applying the generic inverse would incorrectly report 1058.

## Evidence classes

The tables deliberately distinguish implementation facts from observations
and assumptions. “Authoritative” below means literal behavior or constants in
the retained GA100-selected source, not a claim about undocumented silicon
beyond that source.

| Area | Authoritative/direct facts | Retained empirical evidence | Still unresolved |
|---|---|---|---|
| DEC-01 FF | Chain bits 4:0, type bit 5, block bits 15:6, data bits 31:16; chain 0 null; chain 31 and all-one invalidation forms; ascending scan; later reachable `(chain,block)` record wins | With candidate `S=222,E=511`, four cards yield `F=296/297/298/297` | Official GA100 descriptor and therefore authoritative numeric S/E |
| DEC-02 IFF | Opcodes `00,1b,1c,1d,1e,1f`; lengths `1,3,3,2,1,1`; ascending decode order; allocator works backward from E while preserving command order; GA100 encoder rejects POLL | All cards yield B=488; live controller window ends at 507; physical 508..511 are spent all-one suffix rows | Silicon behavior for post-B type-clear words, generic POLL execution, WRITE/MODIFY bits 31:28 |
| DEC-03 RIR | GA100 poison format is linear `Addr[13:0]` in bits 15:2, data in bit 1, enable in bit 0; two 16-bit records/row; all-one invalidation; Ampere factory leaves generic RIR encoder unwired | Every card has one active lower-half slot-14 `0x0923`: address 584, forced data 1; the other 15 slots are all-one | Duplicate-address precedence; general non-poison GA100 programming/reuse rules; semantics of arbitrary enable-clear nonzero records |
| DEC-04 topology | GA100 has 8 GPCs, 8 TPCs/GPC, 2 SMs/TPC; register coordinates/widths are direct-header facts | Restricted formula matches 32/32 retained GPC samples; old formula matched only 8/32. Every card reports 37 effective TPC / 74 effective SM | Formula when `control != 0` or `disable_extend != 0`; health/routing/power proof for units without defect bits |

Direct anchors:

- `private recovered source (location withheld)` and `private recovered source (location withheld)` define FF
  fields, invalidation, boundary scan and replay.
- `private recovered source (location withheld)`, `private recovered source (location withheld)`, and
  `private recovered source (location withheld)` define opcodes, lengths, ordering,
  physical scan and the GA100 POLL rejection.
- `private recovered source:824-850` derives S from `MacroInfo.FuseRecordStart` and merged
  E from `FuselessEnd / 32`; `private recovered source (location withheld)` passes those same
  bounds to FF and IFF encoders. The absent GA100 descriptor is why 222/511
  remains empirical.
- `private recovered source (location withheld)` defines GA100 RIR row packing,
  invalidation and poison format. `private recovered source (location withheld)` proves that the
  generic address-permuting RIR encoder is not wired on Ampere.
- `ampere/ga100/hwproject.h:91,105,110` gives 8 GPCs, 2 SM/TPC and 8 TPC/GPC.

## Decoder changes

### FF/IFF and capacity

- Decoder inputs now require a sequence long enough for the explicit interval;
  each known element must be a non-boolean unsigned 32-bit integer. `None`
  remains the explicit unknown sentinel.
- `decode_iff_operands` now rejects unknown opcodes, wrong word counts,
  opcode/first-word mismatch and non-u32 operands with `AuditError`, rather than
  leaking `IndexError` or accepting ambiguous data.
- Each decoded IFF record now reports its physical record index and, only for
  executable command types, its execution-order index. The output states the
  direct ascending scan / backward allocation ordering explicitly.
- Capacity reserve must be a nonnegative integer. `observed_gap_meets_reserve`
  now describes the locally observed F/B relation, while `reserve_satisfied`
  is `None` unless every row through E is known. `allocation_proof_complete`
  makes that distinction machine-readable.
- The former equation saying “live IFF span” covered the whole interval was
  inaccurate. The exact partition uses `IFF_side_physical_span = E-B+1`, which
  includes invalidated/spent suffix rows. The output now exposes all three
  spans and a mechanically checked partition invariant.

### RIR

- Added strict 8-row/u32-or-unknown input validation.
- Preserved the correct GA100 linear address decode and documented why the
  generic TSMC address permutation is inapplicable to Ampere.
- Duplicate groups now report whether forced values agree or conflict. Both
  kinds still fail closed because no retained evidence establishes precedence.
- Output now separates direct facts, the four-card observation, and unresolved
  duplicate/general-programming semantics.

### Topology

- Corrected the restricted empirical formula to
  `disable | (reconfig & ~reconfig_override)`.
- Replaced repeated numeric literals with direct GA100 topology constants.
- Reports the direct architectural maximum of 64 TPC / 128 SM separately from
  observed, disabled and defect-ceiling counts.
- Kept the formula unassessable when control or disable-extend is nonzero.
- Added explicit authoritative/empirical/unresolved provenance and retained the
  zero-confidence warning that absence of a defect bit does not prove health.

## Retained four-card results

| BDF | F | B | gap | live IFF last | physical spent suffix | effective TPC/SM | defect-ceiling TPC |
|---|---:|---:|---:|---:|---|---:|---:|
| `0000:01:00.0` | 296 | 488 | 192 | 507 | 508..511 | 37 / 74 | 56 |
| `0000:41:00.0` | 297 | 488 | 191 | 507 | 508..511 | 37 / 74 | 62 |
| `0000:82:00.0` | 298 | 488 | 190 | 507 | 508..511 | 37 / 74 | 62 |
| `0000:c1:00.0` | 297 | 488 | 191 | 507 | 508..511 | 37 / 74 | 63 |

All physical MAIN captures have two equal passes. All four RIR captures decode
the same active `(slot=14,address=584,data=1)` record. These observations make
`S=222,E=511` a strong four-card hypothesis, but they do not replace the absent
official GA100 descriptor.

## Automated verification

The normal `tests/test_decoders.py` supplies nine offline tests:

- direct-source anchor checks for FF, IFF, S/E derivation, RIR factory wiring,
  and topology constants;
- exhaustive GA100 linear RIR address/data round trips, including the all-one
  collision/invalidation case;
- same-value and conflicting duplicate RIR fail-closed checks;
- 250 deterministic randomized FF boundary/frontier/replay differential cases;
- all opcode lengths, physical/execution ordering, and SET_FIELD space-boundary
  properties;
- malformed/truncated/unknown/type-clear and incomplete-capacity cases;
- all four retained physical captures and all 32 retained GPC samples.

The sanitized edition has a separate seven-test suite. It reproduces the
behavioral, malformed-input, exhaustive RIR, randomized FF, IFF ordering and
topology assertions with embedded public/synthetic vectors. It deliberately
does not import the normal tests, read a private source tree, reconstruct a
private path, or read the retained owner-card captures. Direct-source and
private-capture anchor tests are normal-only.

Observed test results at report completion:

- Python 3.14 and 3.15 decoder suites: 9/9 normal and 7/7 sanitized pass on
  each interpreter.
- Built-in self-test: normal and sanitized pass on Python 3.14 and 3.15.
- Full Python 3.14 and 3.15 unit suites: 30/30 normal and 28/28 sanitized pass
  on each interpreter.
- An additional cross-edition differential compared computational outputs for
  250 FF/IFF vectors and 500 arbitrary RIR vectors; all compared fields match.
- Python 3.9 was not installed locally, so no claim of a 3.9 runtime execution
  is made by this pass.

## Hardware validation still required

No offline test can establish the following:

1. RIR duplicate-address precedence or arbitrary enable-clear behavior on GA100.
2. General non-poison RIR programming/reuse, because the retained Ampere factory
   explicitly does not expose the generic RIR encoder.
3. Official numeric S/E without the exact GA100 fuse descriptor.
4. TPC expression behavior with nonzero control or disable-extend layers.
5. Functional health, routing, power and clock closure of any newly enabled TPC.
6. Behavior of malformed/noncanonical IFF words in silicon.
7. Post-conversion (`0x20b5`) live specimens; support is static/read-side only in
   this pass.

