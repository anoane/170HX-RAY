<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Permanent route readiness: legacy v3 FF manifests versus Phase 12

Status: **2026-12-12 offline policy audit**. No GPU, VRM, fuse controller or
irreversible command was used for this audit.

The experimental userspace v3 FF manifest has legacy `executable: true` and
`execution_eligible: true` fields. Those fields mean only that a candidate
passed this backend's structural blank-row FF append checks. They do **not**
mean a two-window permanent route is ready or complete. The compiled manifest
and non-executing transaction trace now carry a separate
`phase12_readiness` object. Its `qualified_precommand_eligible` and
`permanent_route_complete` values are both `false` for every legacy v3
manifest. A resealed manifest that changes this contract is refused by the
backend validator.

| Phase 12 gate | Legacy v3 artifact status | What would establish it |
|---|---|---|
| Post-restore cold rebase | Not physically attested by compilation | Fresh same-die complete cold MAIN/RIR and identity capture after the first-window restore, with a reviewed exact-current rebase. |
| Independent approval before second window | Not verified by the legacy manifest flag | Two distinct trusted principals approve the exact cold intent before the new glitch; revocation, expiry and policy binding must be checked at use. |
| Second Goldilocks and held capture | Not physically attested by compilation | New bounded waveform plus same-epoch, trusted held `2080`/DSOV0, controller and two-pass MAIN/RIR evidence. |
| Kernel-owned typed transaction | Unavailable | Sealed FF grammar and allowlist consumed under kernel ownership across bind, remove and hotplug; current kernel executor refuses. |
| Electrical programming qualification | Unavailable | Measured, board-bound programming waveforms and interlocks plus fault-injected recovery qualification. |
| Post-cold validation | Not yet performed | Complete power removal, same-die cold captures, exact state comparison, affected-feature tests and repeated cold boots. This is a **terminal completion gate**, not a precommand condition. |

The new object is a reviewer-facing distinction, not an authorization token.
It does not change the legacy experimental backend's behavior or make real
programming available through the kernel. A signed cold intent and a
caller-supplied held artifact are still offline consistency inputs until the
kernel can authenticate their source and consume them under a qualified
transaction policy. See [the staged workflow](STAGED_UNLOCK_WORKFLOW.md) and
[the kernel executor boundary](KERNEL_SEALED_EXECUTOR.md).

Manifests sealed against earlier compiler/backend bytes must be recompiled
for this revision; the runtime already binds both implementation hashes.

Focused synthetic regression: `python3 -m unittest
tests.test_vfi_append.CompilerPolicyUnitTests.test_synthetic_trace_separates_legacy_admission_from_phase12_readiness`.
The exact-current retained-evidence manifest and resealing checks are in
`tests.test_vfi_append.ManifestValidationTests`. All use local files and an
in-memory BAR model.
