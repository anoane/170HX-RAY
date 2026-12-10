<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# XRAYCIB1 five-kind storage-result digest parity, 2026-12-10

## Narrow finding

The Python reference hashes the deterministic typed storage-plane result as
sorted, compact, ASCII-escaped canonical JSON. The hardware-inert C parser
previously validated bounded image transitions but only checked the shape of
`proofs.transaction_result_sha256`. A fully rehashed artifact with a false
storage-result digest passed C and failed Python.

The unlinked C parser now independently reconstructs the complete result and
checks the digest for all five current grammars: FF append, FPF columns, IFF
prefix, IFF empty initialization and IFF in-place retarget. It streams JSON
to caller-owned SHA-256 operations. It reads no claimed result object, uses
no Python process or dynamic allocation, and keeps no 512-word image on the
kernel task stack. It runs only after the bounded typed image replay succeeds.

The FF reconstruction includes the prior decoded prefix, descriptor, five
reserves, logical previous values, each operation, optional inert/arm review
phases, frontiers, hashes and warning. The FPF reconstruction includes named
policies, paired row operations, complete sorted RCHK columns, all 16 RIR
halfwords, adjacent relationships, sorted evidence and warning. The IFF
reconstruction includes normalized descriptor boundaries, exact decoded
physical/live records (including null and invalidated markers), named typed
targets and compiled records, prefix or empty-stream placements, invalidation
reasons, monotonic transitions, final target state, retarget evidence and
warnings.

The summary field `storage_result_digest_verified=1` means only that this
single digest matches the replayed typed storage result. It does **not** mean
that the surrounding v3 plan is semantically valid, signed, reviewed,
execution-eligible, electrically qualified or authorized. The parser is not
linked to an OTP module, ioctl, PCI or MMIO path.

## Reproducible checks and limits

- At the earlier public `c70b481` checkpoint, 28 Python/C differential
  tests passed. The later outer-v3 pass extends this to 34 host tests;
  see the linked follow-up evidence. The original deterministic corpora include 24 FF
  cases, 24 FPF cases, and 36 IFF cases across the three IFF grammars. The IFF
  set varies suffix positions, extra WRITE/MODIFY/POLL records, opcode-zero
  null markers, empty-stream backtracking, two typed targets and Unicode IDs.
- Fully rehashed false result digests are rejected by both C and Python for
  all five typed kinds. This closes the specific result-digest false-accept
  counterexample; it does not prove complete parser equivalence.
- At the earlier public `c70b481` baseline, an independent adversarial
  review identified other fully rehashed outer-v3 fields that C accepted
  while Python rejected, including empty
  `created_utc`, zero `max_live_capture_age_seconds`, zero
  `target.helper.abi`, and empty policy/semantic proof digests. These were
  outside the deterministic typed storage result. A later
  [bounded outer-v3 pass](cib1-outer-v3-adversarial-parity-2026-12-10.md)
  closed those named cases in C while keeping the production trust gate open.
- Host tests use Clang ASan/UBSan. `cppcheck` warning/performance/portability,
  Clang static analysis and an ARM64 Debian 13 kernel-object compile are
  recorded separately; none links or loads the parser or accesses a GPU.

Next: complete the surrounding v3 policy and identity equivalence and review
any trust consumer separately. Trusted time, card-owned identity and
capture, two-role signature verification, rollback state, journal semantics,
electrical qualification and physical recovery evidence remain absent.
