<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Phase 7: exact-baseline chronology and planning freshness (2026-12-12)

## Scope and finding

This is an offline, synthetic route-state audit. No GPU, VBIOS, controller, or
OTP operation was performed.

The original `advance_route` checked the signed receipt, independently signed
post-capture, complete image hashes, card binding, and freshness of the
post-capture. It did not order the receipt completion time relative to the
exact baseline capture. With test keys, a receipt completed **before** its
claimed pre-state was captured and a post-capture rebound to that signed
receipt advanced the route to generation 1 with validation pending. The
reproduction printed `ACCEPTED 1 True` before the fix. This was an evidence
chronology fail-open, even though it never conferred execution authority.

The `next-plan-request` command also emitted a planning-only request from an
old, internally valid route state without checking its baseline capture age.
That contradicted the documented no-stale-planning contract. `inspect` is the
archival operation and should continue to read old states.

## Resolution

- `validate_state` parses the baseline capture timestamp so malformed values
  cannot survive state validation.
- `advance_route` rejects receipt completion before the exact baseline
  capture. It still requires a separately signed, fresh post-capture and the
  existing same-card, complete-image and receipt-bind checks.
- `next_plan_request(state, now)` rejects a future baseline or one older than
  900 seconds. The CLI defaults to current UTC and exposes timezone-aware
  `--now` for deterministic offline replay. The result remains
  `planning_only=true` and `execution_authorized=false`.
- `inspect` remains an archival, non-planning view of historical states.

Sources: `xray_epoch_routes.py:662`, `:717`, `:871`, `:1036`;
`tools/170hx_epoch_route.py:129`, `:223`;
`tests/test_epoch_routes.py:345`, `:360`, `:514`.

## Focused verification

`python3 -m unittest -q tests.test_epoch_routes tests.test_epoch_validation`
passed 38 tests. The added cases cover a backdated, correctly re-signed
receipt, future/stale baseline time, refusal to create a stale CLI plan file,
acceptance of an injected fresh test time, and archival CLI inspection of the
same historical route state. `py_compile`, Ruff `E7,E9,F`, `git diff --check`,
and the mirrored route-document comparison passed.

## Remaining boundary

The injected `--now` exists for offline replay and is not an attested clock;
its output grants no hardware or OTP authority. A successful signed statement
does not prove physical acquisition or electrical coldness. After a long
functional validation the signed baseline can age out, and there is currently
no qualified same-die in-route refresh transition. The safe result is refusal
to emit the next planning request until a separately reviewed refresh/rebase
method exists. Live epoch advancement, VBIOS migration, and OTP remain NO-GO.
