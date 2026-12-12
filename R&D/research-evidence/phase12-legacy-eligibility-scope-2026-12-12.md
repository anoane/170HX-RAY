<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Phase 12 offline audit: legacy FF eligibility is not permanent-route readiness

Date: 2026-12-12. Scope: one synthetic and retained-evidence policy finding;
no hardware access and no irreversible operation.

## Reproduction before the change

`tests.test_vfi_append.compile_manifest()` on the retained exact-current
specimen returned `executable: true`, `execution_eligible: true`,
`execution_authorized: false`, and `hardware_backend_invoked: false`.
`otp_vfi_append.transaction_trace()` also reported `execution_eligible: true`
for the two legacy write strategies. The output did not contain a separate
Phase 12 verdict, although the staged route still lacked a post-restore
cold rebase, second Goldilocks and held capture, pre-window two-person
approval, kernel-owned typed execution, electrical qualification and
post-cold validation. Thus a reviewer could mistake narrow backend admission
for qualified permanent-route eligibility.

## Correction and boundary

The legacy fields and existing experimental backend behavior remain intact.
`otp_vfi_append.phase12_readiness_contract()` now supplies a distinct sealed
verdict to the compiler manifest and transaction trace. It names the legacy
scope, the blank-FF-only plane, six unsatisfied gates, and explicit false
`qualified_precommand_eligible` and `permanent_route_complete` values. The
backend rejects a resealed v3 manifest that promotes the Phase 12 verdict.
Post-cold validation is a terminal completion gate; its absence does not by
itself answer whether a future precommand gate could pass.

The verdict is deliberately static and conservative. It cannot infer a
physical event from a local JSON file, nor establish source authenticity for
the offline cold-intent/held-attestation split. The kernel irreversible path
remains unavailable. No claim is made that any card can safely burn a fuse.

## Verification

- `python3 -m unittest tests.test_vfi_append`: 95 tests passed on 2026-12-12.
- A focused synthetic transaction trace preserves legacy strategy admission
  while reporting every Phase 12 gate false.
- A retained-evidence manifest still validates, and a resealed forged
  `qualified_precommand_eligible: true` manifest is refused.

See [the permanent readiness document](../../docs/PERMANENT_PHASE12_READINESS.md)
for the reviewer-facing gate definitions.
