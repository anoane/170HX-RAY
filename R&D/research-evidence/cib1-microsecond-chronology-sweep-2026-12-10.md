<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# XRAYCIB1 independent microsecond chronology sweep, 2026-12-10

## The discrepancy and its correction

An independent fully rehashed FF-intent differential found that the earlier
C parser at SHA-256
`44d53f78cf1356fd230efb6c37fe2e2760bc2add47b03b1ffcf6966f79db20c5`
accepted `created_utc=2026-12-02T09.5+00:00` and
`2026-12-02T09:00.5+00:00`, while Python rejected both as invalid ISO-8601.
The C parser had interpreted a fraction immediately after the hour or minute
as microseconds. The current C parser requires explicit seconds before a
fraction and rejects those same inputs. Its exact source SHA-256 for the
following retained sweep is
`e903da657b320f26d9f60d2781391b10dd51b9272fb8be0dc490f8133821c84f`.

## Standing chronology test

[`tests/test_cib1_chronology_sweep.py`](../../tests/test_cib1_chronology_sweep.py)
is a separate hardware-inert regression. It builds an unlinked C host checker
when a C compiler, `pkg-config` and OpenSSL development files are present;
missing optional build prerequisites cause an explicit skip. Every changed
intent is encoded into XRAYCIB1 bytes after independently recomputing the
canonical JSON source digest, fixed-core digest and outer payload/header
digest. It compares C acceptance with Python's full binary-intent decoder and
checks that the C source hash did not change during the run.

The deterministic seed is `170100`. The base instant is
`2026-12-02T09:00:00Z`; creation is varied by −40 through +49 seconds and a
random microsecond part. Capture is creation minus a randomized delta of
−20 through +409 seconds and a separate microsecond part. Each timestamp is
independently rendered with one of seven UTC offsets (0, ±30, ±60, +330 or
−210 minutes), dot or comma fractions, and sometimes three excess fraction
digits. UTC zero may render as `Z` or an explicit offset. This exercises the
300-second capture-age boundary, future capture, offset normalization and
fraction truncation without assuming that C and Python choose the same text
representation.

| Outcome | Cases |
|---|---:|
| C accepts; Python accepts | 479 |
| C rejects; Python rejects | 221 |
| C/Python acceptance disagreement | **0** |
| Total | **700** |

The retained test passed on the exact C source hash above. A separate
standing 1,134-case timestamp grammar sweep in
[`tests/test_cib1_outer_adversarial.py`](../../tests/test_cib1_outer_adversarial.py)
checks accepted and fail-closed alternate spellings; it is not duplicated by
this chronology file.

This is a finite synthetic FF-fixture test. It does not cover every v3
transaction combination, signed approvals, trusted time, a real same-die
capture or any physical command. No parser result here constitutes trust or
execution authority.
