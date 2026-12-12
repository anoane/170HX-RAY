<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 6: mixed known and unknown coordinates in a route

**Scope:** offline evidence classification only. No GPU access, volatile
write, glitch, or irreversible operation was performed.

## Defect and correction

`FeatureState.evaluate()` formerly treated a feature's coordinates as known
when **any** active supporting record at a stage was marked `known`. A route
that merged one fully mapped, structurally plannable HBM profile with a second
included HBM profile whose coordinate certainty was zero could therefore
report its HBM requirement as `plannable`. The second profile was review-only
on its own; merging it must not erase that uncertainty.

The gate now requires **all active supporting records at that stage** to have
known coordinates. A mixed set stays review-only. Explicit, strictly later,
same-stage supersession of the unknown evidence ID can resolve it. Existing
contradiction, confidence, and stage-order rules remain in force.

## Verification

- `tests/test_feature_stages.py` checks the mixed state is review-only and
  refuses later-stage insertion, then checks explicit supersession restores a
  known representation.
- `tests/test_feature_frontend.py` checks both the summary merge and an
  attached candidate route fail their HBM `plannable` floor when one included
  profile is still unknown.
- `python3 -B -m unittest -q tests.test_feature_stages tests.test_feature_frontend`:
  **36 tests passed** on 12 December 2026. Including the feature-evidence CLI
  suite, **38 tests passed**. Full-report integration separately passed 50
  tests.

This changes an offline label and route review result. It supplies no physical
coordinate, planning authority, electrical qualification, or OTP eligibility.
