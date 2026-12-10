<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Candidate-route component inventory gate, 2026-12-10

## Reproduced gap

`xray_feature_frontend.attach_candidate_card_summaries` previously collected
route `profile_id` references, selected only those present in the card's
profile inventory, and silently discarded missing IDs before feature-stage
aggregation. A synthetic route could therefore satisfy all required HBM,
SM-topology and PCIe feature floors from one included profile while a second
referenced profile was absent. The route's `passed` flag could be true despite
that missing epoch component. Duplicate `model_id` values also overwrote the
earlier profile summary in the lookup table.

## Correction and evidence

The frontend now rejects duplicate profile and route IDs, non-string or empty route
component IDs, a missing route step list, and routes with no components. It
compares any embedded `present_in_this_report`, proposed-image digest and
operation-count metadata with the actual profile inventory. If a validly
declared route references an absent profile, the route remains inspectable but
`route_evaluation.passed` is false and `component_blockers` names each absent
profile. The summary content digest is recomputed after adding the blocker.
The full-report route-stage row carries the named `component_blockers` so a
reader can see why a structurally plannable feature set did not pass the
complete route gate.

`tests/test_feature_frontend.py` retains a complete synthetic HBM/SM/PCIe
stage fixture plus an absent second component. It checks that all three
features reach `plannable` in the included profile while the route fails,
then independently recomputes the attached summary. Further tests reject
duplicate IDs, malformed inventory members, and stale presence, image and
count metadata. A full-report regression proves that a missing component
reaches rendered Markdown and malformed profiles receive a controlled report
refusal. The report's historical no-feature-contract path now also checks
that it has exactly two route objects with the expected IDs and a unique,
nonempty profile-object inventory; stray scalar entries and list-valued route
IDs cannot be ignored or used as dictionary/set keys.
An explicitly present but non-object feature-stage contract is rejected
instead of silently downgrading the report to the historical no-contract path.
Candidate card BDFs are type-checked before lookup so a malformed list-valued
identity yields `ReportError` instead of an uncaught dictionary-key error.
The focused feature-stage/frontend suite passed 33 tests and the
full-report suite passed 50 tests. No GPU or persistent state was accessed.

This guards the **offline route report**, not the physical route executor. It
does not prove that the profile's fields are physically correct, that a
missing stage can be reconstructed later, or that any OTP operation is
eligible. The full multi-epoch cold-rebase and physical evidence gates remain
open.
