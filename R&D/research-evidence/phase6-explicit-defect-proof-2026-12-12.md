<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 6 candidate feature stage: explicit defect proof, 12 December 2026

## Finding

`xray_feature_frontend.candidate_profile_summary()` previously used
`all_observed_defects_remain_disabled is not False` when deciding whether to
emit a `plannable` record. A missing key or `null` therefore passed the check.
That record then asserted `defect_floor_preserved=true` without an explicit
proof. With a complete-shaped synthetic candidate and matching baseline
digest, removing the key still gave `plannable` to HBM, SM topology, global
NVLink, MIG and NVDEC. Route aggregation could inherit the false stage. The
frontend kept `execution_authority=false`, so this was an evidence-label and
route-readiness error, not a live OTP authorization path. The earlier frontend
also accepted any `OPT_TPC_GPC..._DISABLE` name as an SM target, including an
out-of-range `OPT_TPC_GPC9_DISABLE`. A mixed profile could omit HBM defect
proof yet still give its identity component a `plannable` record with a
generic `defect_floor_preserved=true` claim.

## Correction and test

The frontend now derives its defect-sensitive set from mapped field features
other than A100 identity. It requires the value to be exactly boolean `true`
for every target of those features before emitting a `plannable` record. The
profile-wide structural gate also requires that all mapped defect-sensitive
targets have that proof and that no field target is unrecognized. Its dynamic
TPC name accepts only GPC indices 0 through 7. Identity DEVIDA/B has no
defect counterpart in the candidate field map and is exempt in an
identity-only profile; a mixed profile cannot use that exemption to hide an
unproved defect-sensitive target. PCIe targets use a separate path. Ambiguous
NVJPG/OFA pair fields remain review-only under their independent coordinate
rule.

The new [regression](../../tests/test_feature_frontend.py) exercises missing
and `null` defect proof for FBP, GPC, NVLink, SYS_PIPE and NVDEC target fields,
and checks that an identity-only target with no such proof remains
structurally plannable. A second test shows that a mixed identity/HBM profile
cannot claim a preserved defect floor when HBM proof is missing; an unknown
TPC GPC index blocks structural plannability, while valid index 7 still
works. Missing `target_reached` already raises during input validation; the
test locks that existing behavior. The relevant outcome is `representable`,
not `plannable`, for the five defect-sensitive examples. The focused
feature-stage/frontend/CLI suite ran **35 tests, all passing**. Ruff
`E4,E7,E9,F` passed on the changed Python
files and `git diff --check` passed. The repository's default Ruff formatter
proposes extensive unrelated changes in these previously unformatted files;
this fix leaves their existing style intact.

The boolean proof remains candidate data, and a stage is only an offline
structural claim. A same-die physical defect read, complete image replay,
functional testing and independent review remain necessary before an
irreversible plan can become eligible. No GPU, MMIO, glitch or fuse action was
performed.
