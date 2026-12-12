<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: object-input JSON round-trip boundary (2026-12-12)

## Scope and pinned evidence

- CiMP source: `darkmaniac7/cmp170hx-8gb-vfi-tools` commit
  `ea2878da973e41f5e5006a3214693eb108fc13f9` (committed
  2026-12-10 23:06:48 -06:00), `tools/fuseplan/src/core.js:1867-1900`.
  Its native `exportPlan` serializes the plan with `JSON.stringify`; its
  `analysis.sm_count` and `analysis.sm_per_gpc` come from integer counts.
- Retained synthetic source fixtures:
  `tests/fixtures/cimp_ea2878d/synth-plan.json` and `synth-snap.json`.
  These are compatibility specimens, not physical measurements.

## Reproduced defect

XRAY's strict byte/text parser refused a non-finite or floating JSON token,
but its Mapping-input path previously deep-copied the object without a JSON
check. Mutating the pinned CiMP fixture in memory so that
`analysis.sm_count = NaN`, while supplying the matching complete physical post
image, earned `('B1', 'B3', 'B4')`. Its `to_source_bytes()` then emitted `NaN`;
`strict_json_loads()` refused that output. Thus the awarded `B1` producer
container could not be re-imported. This was an input/round-trip defect, not
new evidence for any fuse field or target.

## Correction and boundary

`xray_format_ir._document_and_bytes` now checks Mapping input by encoding it
as strict JSON and re-importing it through the same parser used for source
bytes. It rejects non-finite/floating values, non-string keys that JSON would
coerce, tuple-to-array coercion, cycles and unencodable values. The native
synthetic CiMP fixture still earns physical `B4` against the supplied complete
post image. This only makes the advertised `B1` container guarantee
internally consistent. `B4` still means physical replay equivalence;
producer targets, feature effects, signatures and write safety remain
unverified.

## Focused verification

`python3 -m unittest tests.test_cimp_format tests.test_format_ir tests.test_format_ir_numeric_limits -q`: 41 tests passed.

`python3 -m unittest tests.test_cimp_native_differential -q`: one pinned native
exporter/checker differential test passed, covering its synthetic Green/Red
selection loop.
