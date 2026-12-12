<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 7: receipt completion versus baseline age (2026-12-12)

## Finding

This is an offline, synthetic regression. The route tracker checked the
15-minute baseline age when emitting `next-plan-request`, then checked only
that the later receipt completed *after* that baseline. A correctly signed
receipt completed 901 seconds after the unchanged exact baseline, followed by
a fresh separately signed capture, advanced the route to validation pending.
The new test failed on the prior implementation with `EpochRouteError not
raised`. No GPU or controller was used.

## Resolution and bounds

`advance_route` now requires the signed receipt completion to be within
0–900 seconds of the exact baseline capture. The synthetic 900-second boundary
still advances; the 901-second case refuses. The check is conservative because
receipt v2 has no separately attested command-start time or fresh pre-command
capture. A long legitimate transaction may therefore need a new reviewed
capture/rebase procedure. This check does not prove that the GPU stayed
unchanged during the interval and does not authorize hardware execution.

Evidence: `xray_epoch_routes.py` (`advance_route`),
`tests/test_epoch_routes.py`
(`test_receipt_completion_requires_fresh_exact_baseline`).

## Verification

The focused regression failed before the code change and passed afterward.
The route remains an offline model with `execution_authorized=false`.
