<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2 host revocation carry-forward — 2026-12-12

## Finding

The host-only continuous CIB1 admission checked an exact keyset digest
backlink and one-step epoch advance, but did not check whether a signing key
retained by the successor lost a prior revocation. A synthetic, fully signed
epoch-3 to epoch-4 fixture could remove an author revocation effective before
the caller's verification time. The old diagnostic admission and the former
continuous admission both accepted its two approvals. The same issue allowed
a future scheduled revocation to be postponed. This is a trust-history
consistency defect in the bounded host model; the caller still supplies the
root pin, clock and retained snapshot.

## Change

`xray_td_root_transition_consistent()` now compares the revocation effective
time for each key ID present in both the retained and candidate snapshots.
If the retained key has a revocation, the candidate must keep one with an
equal or earlier effective time. A successor may retire the key by omitting
it. The check runs after keyset digest/epoch continuity and before policy
matching or detached-approval verification in the composed host path. It
does not change the diagnostic admission API or any hardware module.

## Reproduction and bounded verification

- Before the change, both new regression fixtures failed their expected
  refusal assertions because continuous admission returned success.
- After the change, 34 host admission/continuity/rotation tests pass. The
  regressions prove refusal of both dropped and postponed revocations while
  the old diagnostic call still accepts the newly pinned candidate. A direct
  guard control permits a revocation moved earlier.
- `XRAY_ADMISSION_SANITIZERS=undefined python3 -B -m unittest -q
  tests.test_cib1_host_continuity`: 11 pass.
- `python3 -B tests/run_cib1_host_admission_sanitizers.py`: five typed
  CIB1 kinds pass ASan/UBSan.

All fixtures are offline and synthetic. No GPU operation, trust-root
provisioning or irreversible action was performed.

## Remaining boundary

This compares only two adjacent, caller-supplied snapshots. If a key is
removed in one epoch and later reintroduced, the immediately prior snapshot
contains no revocation record for it. A production design needs a durable,
authenticated revocation tombstone or a prohibition on key-ID reuse, as well
as a protected root handoff, trusted time and rollback storage. The broader
Python trust-status/v3 verifier does not yet consume a complete retained
keyset snapshot, so this new cross-epoch revocation rule is **not Python/C
parity**. Neither this host guard nor successful signatures grant execution
authority; `execution_authorized` remains zero.
