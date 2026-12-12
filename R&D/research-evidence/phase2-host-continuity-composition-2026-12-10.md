<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2: compose host-only CIB1 approval and keyset continuity

## Gap and change

The earlier host composer authenticated a candidate's current root/keyset
under a **caller-supplied** root digest and rollback floor, then checked
the CIB1 plan and two detached approvals. It did not compare the candidate
keyset's `previous_keyset_sha256` with any retained prior keyset. A newly
root-pinned epoch-4 keyset with a wrong all-zero backlink and fresh valid
approvals therefore passed that diagnostic composer.

The [new host-only entrypoint](../../kernel/170hx_xray_cib1_host_admission.h)
`xray_cib1_host_admit_continuous()` composes the existing structural parser,
strict trust-document parser, [one-step rotation gate](../../kernel/170hx_xray_trust_rotation_host.c),
policy match and two-person Ed25519 checker **in one parse of the candidate
documents**. It accepts a caller-supplied, already parsed retained trust
snapshot. The continuity comparison runs after current root/keyset parsing
and **before** policy matching or approval checks. It requires either the
same epoch and exact keyset digest, or exactly one epoch advance with the
candidate's backlink equal to the retained keyset digest. A missing prior,
wrong backlink, same-epoch replacement, skipped epoch or rollback refuses.
The original `xray_cib1_host_admit()` remains a separate diagnostic API with
its old ABI and behavior; it still cannot grant hardware authority.

The new result nests independent admission and rotation stages. A zero
return means only that this bounded, host-only composition accepted supplied
bytes under supplied trust inputs. Both nested `execution_authorized` fields
remain zero. No `ioctl`, PCI, BAR, glitch or OTP code calls either entrypoint.
The compile-time `*_HOST_TEST` guards continue to exclude it from the live
kernel module.

## Reproducible bounded evidence

The [focused tests](../../tests/test_cib1_host_continuity.py) exercise:

| Synthetic case | Earlier diagnostic composer | Continuous composer |
|---|---|---|
| Exact epoch-3 replay | Accept | Accept, no advance |
| Valid epoch-4 backlink | Accept | Accept, one-step advance |
| Epoch-4 wrong backlink | **Accept** | Refuse after root/keyset parsing and before approvals |
| Missing retained prior | Accept | Refuse |
| Epoch-5 jump | Accept under the current epoch floor | Refuse |
| Same-epoch changed keyset digest | **Accept** under a new caller pin | Refuse |
| Epoch-3 rollback against retained epoch 4 | Accept under the supplied floor 3 | Refuse |

The old-composer accepts in this table describe synthetic behavior, not an
exploit against a deployed trust root. The current root pin, clock, epoch
floor and retained snapshot are all supplied by the test. The tests make
that difference explicit so a new root pin cannot be mistaken for rotation
history. The existing ten host-admission tests retain their old ABI and
pass; the four new continuity tests pass. The separate eight rotation tests
also pass. A combined 22-test run with the admission library built under
UBSan passed. The optional OpenSSL ASan/UBSan executable passed all five
typed CIB1 plan kinds and 32 distributed single-byte corruption cases per
kind through **both** entrypoints. Its retained snapshot is derived from
the current fixture solely for memory-safety exercise.

```sh
python3 -B -m unittest -q tests.test_cib1_host_admission tests.test_cib1_host_continuity tests.test_cib1_trust_rotation_host
XRAY_ADMISSION_SANITIZERS=undefined python3 -B -m unittest -q tests.test_cib1_host_admission tests.test_cib1_host_continuity tests.test_cib1_trust_rotation_host
python3 -B tests/run_cib1_host_admission_sanitizers.py
```

## Remaining trust boundary

**Confidence: 100%** in the bounded synthetic before/after verdicts and
same-call integration of the existing rotation check; **0%** that this is
production trust or execution authorization. The retained prior pointer
is not authenticated or persisted by this API. A caller could supply a
fabricated or rolled-back snapshot, root digest, clock or epoch floor. The
API also cannot prove that the held capture, waveform, board or power state
originated from this die and session. Production use requires kernel-held
root/clock/high-water state, a crash-safe retained snapshot, provenance and
replay protection, sealed per-device ownership, and an independently
qualified electrical and recovery path. The live executor still returns
`EOPNOTSUPP`; every irreversible operation remains **NO-GO**.
