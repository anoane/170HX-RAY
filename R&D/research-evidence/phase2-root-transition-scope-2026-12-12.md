<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Host keyset continuity is not root-transition trust, 12 December 2026

The host-only `xray_td_rotation_check` compares trust domain, keyset epoch,
keyset digest and the immediate previous-keyset backlink. It does not
authenticate a change between caller-supplied root documents or require a
monotonic `minimum_keyset_epoch` across two roots. A synthetic same-epoch case
changed the separately pinned root SHA-256 and lowered its minimum epoch from
3 to 0 while preserving the keyset digest. The continuity function returned
success and `continuity_valid=1`; `execution_authorized` remained 0.

This is **not an authorization bypass**: the prior snapshot, candidate root
pin, time and rollback facts are caller supplied, and the host code is barred
from the OTP module. It exposes a naming risk if `continuity_valid` is read as
root continuity. A blanket equal-root-hash check would also be wrong because
normal keyset rotation changes the digest embedded in the root. A production
system needs a separate authenticated root handoff and durable trust state.

The additive host-only `xray_td_rotation_scope` API now returns
`keyset-only;root-transition-unverified` for a positive keyset-chain result
and `no-keyset-continuity` otherwise. It leaves the existing result structure
and `execution_authorized=0` unchanged. The new regression checks a changed
root and both labels. Thirteen focused rotation/continuous-admission tests
passed, as did the five-kind host ASan/UBSan runner. No live kernel trust,
root rotation, OTP command or hardware state was tested.
