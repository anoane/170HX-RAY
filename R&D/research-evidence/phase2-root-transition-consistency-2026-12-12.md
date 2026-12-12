<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2: root-transition consistency before host approval (2026-12-12)

## Reproduced gap

The host-only continuous CIB1 admission checked the candidate root's
caller-supplied SHA-256 pin and a one-step keyset digest backlink, then
validated two Ed25519 approvals. It did not compare the retained and new
root's minimum keyset epoch or the complete policy set. Two fully re-signed
synthetic packages each returned success in the old implementation:

- a valid epoch-3 to epoch-4 keyset rotation whose new root lowered
  `minimum_keyset_epoch` from 3 to 0;
- the same valid rotation with an additional policy ID/hash alongside the
  original approved policy.

The latter matters because an admission checking only its requested policy
still succeeds while the new root authorizes a broader set for later plans.
The new tests failed on the previous host code (`0 == 0` for the expected
refusal) before the correction. No GPU or kernel device was involved.

## Bounded correction

Continuous host admission now runs a separate root-transition consistency
guard after keyset continuity and before policy/approval checks. It requires:

- an exact root digest if the keyset epoch and keyset bytes are unchanged;
- a nondecreasing root minimum keyset epoch;
- the same declared root fingerprint across a one-step keyset rotation;
- exactly the same policy ID/hash *set*, allowing list reorder but no added,
  removed or altered policy without a future separately reviewed handoff.

The original `xray_td_rotation_check` remains explicitly **keyset-only** for
diagnostic compatibility. `xray_cib1_host_admit_continuous` now exposes
`root_transition_consistent` separately. A failure leaves policy match,
approvals and `execution_authorized` false. The root and prior snapshot are
still supplied by the caller; this is consistency, **not an authenticated
root handoff** or a durable rollback floor. The production grammar for a
policy/root identity change and independently provisioned trust state does
not exist yet. The code is barred from the live OTP module.

## Checks

The prior implementation accepted the two negative packages. After the
change, 32 focused host tests passed, including same-epoch root replacement,
changed fingerprint, and an accepted policy-list reorder with a monotone
minimum epoch. The five-kind host-only ASan/UBSan fixture passed. The tests
do not establish a trusted clock, physical card identity, cold capture,
electrical eligibility or real authorization.
