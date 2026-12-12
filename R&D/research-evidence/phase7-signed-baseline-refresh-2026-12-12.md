<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 7: signed same-state baseline refresh (2026-12-12)

## Gap and bounded change

The route requires a baseline capture no older than 900 seconds when it emits
the next planning request. Full post-epoch validation can take longer. Before
this change, an otherwise valid route had no way to acquire a new exact-current
baseline without starting over. This was an availability gap, not evidence
that the stale baseline was safe to reuse.

`refresh-baseline` now accepts a separately signed capture-attestor artifact
whose `purpose` is `baseline-refresh` and whose `prior_state_sha256` names the
exact canonical route-state bytes. It also signs
`refresh_origin_capture_sha256`, the original stage-capture digest. It requires
the same trusted keyset, card
binding, current stage, complete equal-pass MAIN/RIR images, device, VBIOS,
boot and power-cycle IDs, helper hash, a new capture transaction ID, and a
strictly newer capture time. The fresh capture must attest exclusive live
ownership, cannot claim a cold cycle, and cannot name an execution receipt.
It is refused while the prior epoch's functional validation is pending or
after the route has completed. The old stage capture remains the origin anchor
in the refreshed state; the epoch index and generation do not change. The
state embeds the exact signed capture and pinned trust document, which are
reverified against the snapshot on subsequent state validation. This blocks
an unsigned edit to a refreshed timestamp, image or origin-capture digest
from silently changing the new planning baseline. The signed proof is also
rechecked against the campaign, route and exact card binding; a proof from a
different campaign cannot be transplanted into this state.

The independent signed post-cold capture and all-pass functional validation
are still required for each actual epoch. Refresh does not assert that a
malicious attestor is truthful, that the hardware was continuously controlled,
or that any fuse, VBIOS, waveform or plan is safe. Every output retains
`execution_authorized=false` and `next_epoch_execution_eligible=false`.

## Regression evidence

`tests/test_epoch_routes.py` tests the stale-request refusal, signed refresh,
CLI output, repeated refresh, no epoch advancement, preservation of a completed
epoch's signed capture anchor, and refusal of unsigned snapshot edits, wrong
prior-state hash, reused transaction ID,
stale capture, changed boot/device, cold-cycle claim and pending validation.
The broader route test suite passed: 25 tests. No GPU was accessed.

An earlier audit also noted that `advance_route` lacked an explicit
`validation_pending` check. The previous implementation ultimately rejected
such a second epoch when validating the newly built state, because the prior
epoch's validation hashes were absent. The new early check improves refusal
clarity and avoids needless signed-artifact processing; it is **not** claimed
as a previously successful bypass.
