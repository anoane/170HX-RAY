<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CiMP fuse-plan JSON compatibility, 12 December 2026

At pinned CiMP commit
[`ea2878d`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/tree/ea2878da973e41f5e5006a3214693eb108fc13f9),
[`fuseplan_export.js`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ea2878da973e41f5e5006a3214693eb108fc13f9/tools/burn/fuseplan_export.js)
emits a CiMP plan JSON with `groups`, `burn`, `column_writes`, `targets` and
`analysis`. Its FF record shape resembles ffcalc, but its source policy,
group selection and row endpoint are separate. XRAY previously had no CiMP
named importer; treating this object as an ordinary ffcalc plan could silently
ascribe the wrong producer rules.

The new read-only `xray_cimp_format.py` requires a caller-supplied complete
512-word MAIN baseline, preserves original bytes (`B0`), checks each claimed
FF record against its row, encoded chain/block/data, previous logical value
and blank physical destination, then replays ordered records. It uses CiMP's
source-specific FF endpoint at row 486, not a universal GA100 boundary. The
pinned producer also refuses bit-5 words in that FF interval, including
`0xffffffff`; generic XRAY replay has different boundary semantics. It
also checks four named column groups against exact row/bit coordinates and
regenerates CiMP's ordered, delta-only emission: a group with both bits blank
requires both redundant row writes; if one bit is already set, only the other
row is emitted. A complete separately supplied post image must match every
row before physical-plan `B4` is awarded. Unknown top-level or nested
operation members withhold `B4` rather than being silently interpreted.

A separate strict `cimp-vfi-snap-json-ea2878d` reader checks exactly 512
typed raw rows, producer-reported matching passes and unchanged-state flags,
and the nonzero-row count. These are **self-reported** consistency fields,
not an authenticated die or physical capture attestation. The read-only
`inspect-public-format` CLI exposes this snapshot, CiMP's plan and the
historical `FF-TABLE` through three distinct variants. It does not silently
convert a CiMP `rows` array into ffcalc's `ff_rows` schema. CLI tests cover
byte-preserving re-emission, source-grammar refusals, a constructed post-image
comparison and an altered-post refusal. The constructed image tests the `B4`
gate only; it is not an independent hardware capture.

The two upstream MIT-licensed synthetic fixtures are retained under
`tests/fixtures/cimp_ea2878d/` with the original license. The plan hash is
SHA-256 `5b7b74a52d740577fa18bde4e08369e09c0ea7f1c2db1c1ddbdb4a2350835567`;
the snapshot hash is SHA-256
`75ef318895f1b37a1691d45294b35e3976a56637954b7cf44d5c2c0c89255e3f`.
Thirty-five targeted format tests passed, including baseline/post mismatch,
mutated record and incomplete column-pair refusals. Ruff and Python
compilation passed. An independent malformed-type sweep of 15 operation and
top-level keys against six JSON-like values produced no uncaught exception.
The later combined CLI, CiMP, format-IR and text-table suite passed 44 tests
after the historical empty-table regression was added. A final focused pass
covering both new importers, binary-artifact boundaries and host trust scope
passed 70 tests. The broader offline project suite passed 1,069 tests with
five explicit skips on this workstation.

The fixture is synthetic. Structural completeness does not authenticate a
live card, die identity, source program, target field, defect mask, native
producer policy, runtime feature effect, or electrical programming sequence.
The parser labels those claims unverified and never grants execution
eligibility. An exact-source follow-up ran CiMP's native Node exporter and
native `ffcheck` at pinned `ea2878d` on seventeen synthetic Green/Red
selections: one combined compute/memory/PCIe plan, three single Green groups,
five single Red FF/column groups, and eight further SYS_PIPE, NVLink,
ECC+remapper, A100 identity, combined Red and media selections. Media cases
used an explicitly **synthetic, owner-untested** sweep object to exercise the
producer grammar; this is not an engine test or attestation. XRAY replay
matched the native operations and all 512 constructed post rows in each
case. The native post-Green fixture builder
reported an inconsistent `rows_nonzero` count, so the test recomputed that
metadata from its rows before importing the synthetic snapshot; it did not
silently accept the inconsistent count. Additional refusals now reject
reordered groups, invented operation-order labels and non-native target hex
encodings; the pinned `analysis`, `warnings`, `uuid` and `fingerprint` member
shapes are checked without treating their contents as true. The expanded
importer also refuses omitted or mismatched extended/red opt-ins, wrong
order labels, inconsistent identity metadata and unbound media sweep
metadata. This proves a bounded producer-grammar differential, not a
same-die physical effect. A-only identity, 10-GB variants, log-mode sweeps,
live/cold binding and original signed GA100DMP/GA100PLN artifacts remain
unverified or missing.
After the expanded cases and adjacent Phase 1 fixes, the integrated offline
project suite passed 1,082 tests with five explicit skips; the separate
20-test exact-source gate passed with zero skips.
