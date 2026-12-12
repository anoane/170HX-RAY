<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 10 converted-state declared chronology, 12 December 2026

## Reproduced contradiction

The offline physical-evidence intake accepted a canonical, hash-closed
`converted-20b5` synthetic package with declared capture times in reverse
order: pre-burn MAIN/RIR at 12:01:40 UTC, immediate-post at 12:01:20 UTC and
post-cold at 12:01:10 UTC. All three lay inside the campaign interval, and
the claims and required artifact roles were structurally complete. The
package returned `overall_status=REVIEW_READY`, `package_complete=true` and
`eligible_for_independent_physical_review=true`. The named epoch roles cannot
have that declared order. The report still had `physically_validated=false`
and `execution_eligible=false`; this was a false review-readiness result,
not an OTP authorization.

## Correction and tests

[`xray_physical_evidence.py`](../../xray_physical_evidence.py) now requires
strictly increasing declared `capture_utc` for `pre-main-rir`,
`immediate-post-main-rir` and `post-cold-main-rir` in converted packages.
The [synthetic regression](../../tests/test_physical_evidence.py) checks a
review-ready fixture, rejects equality and reversal at both adjacent epoch
boundaries, and confirms that the independent-review artifact may predate
post-cold capture. Its timing role is not specified: it might attest an
earlier plan review, so a post-cold order constraint would be invented.

This compares **manifest declarations only**. File hashes close the bytes but
the validator does not parse the MAIN/RIR images, bind die identities across
their content, inspect the cold-power trace or prove the capture clock. Even
an ordered and `REVIEW_READY` package remains an unverified physical claim.
Same-die held-`2080`, converted-`20b5`, electrical waveform, power-loss,
cold-recovery and independent-reproduction evidence is still outstanding.

## Verification

- `python3 -m unittest -q tests.test_physical_evidence`: 30 tests passed.
- `ruff check --select E4,E7,E9,F xray_physical_evidence.py tests/test_physical_evidence.py`: passed.
- `python3 -m py_compile xray_physical_evidence.py tests/test_physical_evidence.py`: passed.
- `git diff --check -- xray_physical_evidence.py tests/test_physical_evidence.py docs/PHYSICAL_EVIDENCE_PROGRAM.md R&D/project-docs/PHYSICAL_EVIDENCE_PROGRAM.md`: passed.

No GPU or laboratory hardware was accessed.
