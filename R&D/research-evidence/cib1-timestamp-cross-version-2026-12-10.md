<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CIB1 timestamp parity on real Python 3.9 and 3.15 runtimes

Observed 2026-12-10 19:10 UTC. This is a hardware-inert parser differential,
not a kernel trust, live-card, or execution verdict.

The earlier 1,134-case created-timestamp corpus found 90 accept-both, 648
reject-both and 396 Python-accepted/C-rejected outcomes on Python 3.15.3.
It also exposed a version problem: the system Python 3.9.6
`datetime.fromisoformat` accepted only 54 of those raw spellings, whereas
Python 3.15.3 accepted 486. The old 3.15-only conclusion therefore could not
be extended to Python 3.9.

The shared `xray_crypto._timestamp` now explicitly parses the bounded CIB1
subset before the interpreter fallback: extended/basic calendar and
ISO-week dates, `T`/space/underscore separators, hour/minute/explicit-second
forms, decimal fractions after explicit seconds, and signed timezone offsets
including fractional offset seconds. It truncates fractions after six digits.
Fractional hour/minute forms accepted only by Python 3.9 are rejected on both
versions. Other interpreter-specific ISO spellings remain outside this
bounded claim.

The [standing C/Python differential](../../tests/test_cib1_outer_adversarial.py)
rehashes the full CIB1 document for each case. With final C source SHA-256
`62865ac545ee92b5e955da8192e2c3d9e71e7377078bff88d0a074e13dc4b237`,
both real runtimes give **486 accept-both, 648 reject-both, zero mismatches**.
The [cross-version Python test](../../tests/test_timestamp_cross_version.py)
compares every accepted normalized UTC value, not just totals; it also
checks representative fractional offsets, week dates and invalid forms.
The [direct C host test](../../tests/test_cib1_timestamp_parser.py) checks
parsed UTC instants, ISO-week/leap arithmetic over 1970–2100, year-9999
overflow, post-offset UTC year-10000 refusal, the maximum representable
Python UTC instant, pre-1970 refusal and fractional offsets.

On the final C source, the focused four-test timestamp/outer suite passed
under both Python 3.9.6 and 3.15.3, and the direct boundary host test passed
under Clang ASan/UBSan. The preceding C revision (before its one-line
post-offset upper bound) passed all 46 focused CIB1 tests on both interpreters
and 43 tests under ASan/UBSan. Those prior full-sanitizer results are not
misrepresented as a full sanitizer run on the final C revision. The final C
source passes the pinned Linux v6.12 formatting policy, Cppcheck and Clang
static analysis.

The C parser remains unlinked from the OTP module. A finite timestamp corpus
does not establish full Python-v3 semantic parity, trusted time, approval
verification, live capture binding, electrical qualification or authorization.
