<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 8 power sample span consistency, 12 December 2026

## Reproduced false package pass

The hardware-inert [cold-epoch validator](../../xray_epoch_validation.py)
previously accepted a `PASS` test lasting 1,000 ms with 1,000,000 declared
power samples at 100 ms intervals. Its complete synthetic 22-family evidence
package still returned `overall_status=PASS`. The declared samples would
require at least 99,999,900 ms from first to last if spaced at the stated
interval. The validator checked the sample count floor and summary ordering
but not whether the claimed sample span fit within the test window.

`manifest.created_utc` has no documented finalization meaning. A separate
observation that it can precede a test end is therefore **not** treated as a
failure and did not motivate a timestamp-order change.

## Correction and bounded test

For collected power data, the validator now requires
`(sample_count - 1) * sample_interval_ms <= duration_ms`. The
[regression](../../tests/test_epoch_validation.py) admits 11 samples at
100 ms over 1,000 ms exactly and refuses 12 in the same window. All 17
epoch-validation unit tests pass; Ruff `E4,E7,E9,F` passes for the two
touched Python files and `git diff --check` passes. The repository's default
Ruff formatter proposes extensive pre-existing changes in these files, so
this patch leaves unrelated formatting intact. No GPU or benchmark was run.

This check proves only internal temporal feasibility of the declared sample
count and interval. The raw power trace is content-addressed, but the
validator **does not parse its sample rows** to recompute the declared count,
minimum, maximum or average. A package `PASS` therefore does not prove that
the measurements are truthful, calibrated or physically sourced. The report
still sets `physically_validated=false` and `execution_authorized=false`.
