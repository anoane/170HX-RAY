<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# GA100PLN masked conditions versus retained GA100DMP snapshots

Status: **synthetic offline comparison, not live precondition verification**.
The retained console analysis at commit
`e9e9a33c8b3515563959f7239a0df2a1a3b6eef3`,
`evidence/60-gpu2-burn-truth.md:68-81`, reports the signed `COND` wire
shape as `<III` register address, expected value and mask. That report also
attributes `APPEND_START=222` and the ordered `STEP` loop to an unavailable
native `ga100_burn.py`. The original signed PLN, matching DMP and public key
are absent from this public checkout, so that history is not reproduced here.

`xray_ga100_artifacts.py` already checks that same-address `COND` entries
are mutually satisfiable on their overlapping masked bits. Its binary
reader replays every ordered `<row,before,delta,after>` step against the
complete BASE image and checks the final POST identity. Its named RCHK
adjacency map covers only the reported six direct-column coordinates and
never infers an arbitrary neighboring bit. `RCHK` completeness, signature
verification, physical plane identity and runtime condition satisfaction are
separate claims.

The new DMP-to-PLN binding diagnostic independently compares each plan
predicate against both retained register snapshots: `REGB` and `REGA`.
Comparison is `(observed & mask) == (expected & mask)`. Every predicate is
reported as `MATCH`, `MISMATCH`, or `NOT_CAPTURED`; no condition yields
`NO_CONDITIONS`, and an absent address yields aggregate `INCOMPLETE` or
`MISMATCH_AND_INCOMPLETE` if another captured predicate mismatches.
An absent address is never interpreted as register zero. The normal DMP
snapshots can differ from a future held `2080` state, so even two matching
snapshots do not establish currentness, safety, Goldilocks, review or burn
eligibility. `execution_preconditions_verified` and all authority bits stay
false. The per-step `plane_assignment_verified` flag is also false: the
producer's row-222 heuristic is not an authoritative GA100 physical
descriptor, and GA100PLN does not carry a plane tag.

Regression coverage in `tests/test_ga100_artifacts.py` uses a generated
Ed25519 key and fully rehashed synthetic DMP/PLN artifacts. It checks a
signed, BASE-matching plan with two masked conditions: `REGB` matches both,
`REGA` mismatches one, and signature verification still leaves execution
eligibility false. Separate cases check an uncaptured condition address and
an empty condition list, and a mixed known-mismatch/uncaptured case. The four
GA100 binary test modules pass 42 tests
on this revision; this count is bounded to that local focused run. No GPU,
adapter or controller was accessed.
