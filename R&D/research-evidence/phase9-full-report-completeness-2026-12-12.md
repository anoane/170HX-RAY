<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 9: full-report admission completeness boundary (2026-12-12)

## Reproduced failure

Before this change, the offline admission accepted a content-closed folder
whose `report-index.json` declared only one `inventory` component as
`completed`, set its counts consistently, and claimed `status: complete`.
Its rewritten `SHA256SUMS` matched all files. The returned admission artifact
also said `status: complete`, despite no proof that the full report's required
work had been represented. This was an internally consistent subset, not a
complete XRAY report.

## Current producer evidence

The current `tools/170hx_full_report.py` source declares version `0.8.1` and
always adds `ecc-injection: not-yet-supported`,
`nvenc-permanent-coordinate: not-yet-supported`, and
`otp-vbios-reset: skipped` before computing report status. Its offline
hardware-inert `build_report` test runs for both `report` and `report+bench`
emitted 17 invariant component IDs and `complete-with-explicit-skips`. The
structural coverage floor is taken from that exact producer version. The
report's `tool` marker and SHA-256 are
self-declared fields; they are not a signature or independent provenance.

## Correction and evidence

- Admission requires the reviewed producer marker/version, its syntactically
  valid self-declared digest and generated timestamp, all 17 invariant IDs,
  and the three fixed skipped/unsupported statuses.
- A `complete` source claim is refused for this version; admitted stored
  records also refuse `status: complete` and require status/count agreement. Genuine
  `complete-with-explicit-skips` and `failed` envelopes remain eligible.
- A one-component forged report with valid file hashes is rejected for
  incomplete coverage. A report produced by the actual generator with a fake
  host command runner is accepted with explicit skips. Mutating a stored
  admission to `complete` or changing its counts inconsistently is rejected.
- `python3 -m unittest -q tests.test_operational_ux`: 40 tests, passed on
  2026-12-12. `python3 -m unittest -q tests.test_full_report`: 50 tests,
  passed. No live GPU, controller, driver, MMIO or irreversible operation was
  used.

## Limit

This is a version-specific structural floor, not proof that components ran,
that the marker identifies the true producer, or that reported hardware state
is correct. An unsigned folder can still misstate individual component
results. Reports from unreviewed producer versions remain inspectable as
partial/unverified source material outside the admission index. The artifact
continues to set semantic correctness, physical truth and execution authority
to false.
