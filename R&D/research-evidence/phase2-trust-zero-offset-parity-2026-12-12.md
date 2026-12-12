<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2 host trust and approval zero-offset parity — 2026-12-12

## Reproduced scope gap

Python's offline trust-root, keyset and detached-approval validation accepts
whole-second UTC timestamps ending in `Z`, `+00`, `+0000`, `+00:00`, `-00`,
`-0000` or `-00:00`. The host C trust-document and approval parsers accepted
only `+00:00`. Thus a validly signed and Python-accepted document could fail
the C host composition solely because it expressed the same UTC second with
a different zero-offset suffix.

## Bounded correction

The host C root/keyset parser now accepts those seven exact zero-offset
suffixes after a strict calendar and `HH:MM:SS` check. Its copied snapshot
and caller-supplied clock are normalized to `+00:00` before lexical validity,
key-active and revocation comparisons. Root/keyset input bytes remain
unchanged for the independent SHA-256 pin and cross-document digest checks.
The host C detached-approval parser accepts the same seven suffixes for
signed, expiry, key, root, keyset, intent and supplied-clock comparisons;
its signature still covers the **original** statement bytes. All accepted
instants are whole seconds in one zero-offset time scale, so its first-19-byte
comparison is equivalent to UTC ordering within this subset.

Nonzero offsets, fractional seconds, alternate calendar/time forms,
escaped or Unicode JSON strings, and excess array/string sizes remain
outside these narrow host parsers. This correction does not change the broad
Python v1/v2 trust grammar or the signed CIB1 document grammar.

## Verification and limits

- `tests.test_cib1_trust_docs` checks all seven suffixes across pinned root,
  keyset, individual keys and caller clock, plus an exact-second revocation
  boundary and nonzero-offset refusal.
- `tests.test_cib1_trust_binding` re-signs both Ed25519 approvals for each
  suffix and checks Python/C agreement, with `execution_authorized=0`.
- `tests.test_cib1_host_admission` checks one mixed-suffix root/keyset/approval
  package through the composed host admission.
- The three focused suites passed 35 tests; the five-kind host-only ASan/UBSan
  fixture passed. The result is a finite offline parity check, not a trusted
  root, clock, retained rollback anchor, authenticated live capture or
  physically qualified irreversible command.

The live OTP ioctl remains unavailable. A wider cross-language differential
is still required before treating the C host grammar as equivalent to
Python's full offline grammar.
