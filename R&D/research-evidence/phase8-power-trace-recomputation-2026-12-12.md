<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 8 sampled-power trace recomputation — 2026-12-12

## Gap and scope

The previous cold-epoch verifier content-addressed each declared power trace
but accepted a syntactically complete `PASS` package when the trace contained
arbitrary bytes. The sample count and limit/draw minimum, maximum and average
were checked only against one another, not against samples. A self-consistent
but inflated power envelope could therefore be marked `PASS` by the offline
aggregator.

`xray_epoch_validation.py` now parses a collected trace as canonical ASCII
JSONL while hashing the same no-follow file descriptor. Each sample has
exactly `elapsed_ms`, `limit_mw` and `draw_mw` as nonnegative integers. The
verifier checks strict sample ordering, coverage across the declared test
duration, each nominal sampling interval with a stated tolerance, exact sample
count, both extrema
and floor-rounded means. It refuses duplicate JSON keys, noncanonical lines,
missing final newline and a rehashed trace whose numbers disagree with the
manifest. Manifest-only inspection still cannot claim a complete bundle.

## Reproducible offline result

`python3 -B -m unittest -q tests.test_epoch_validation` passed 24 tests on
the new contract. A canonical ten-sample fixture passes. Five added negative
tests show that a wrong declared average, clustered intervals, incomplete
test-duration coverage, duplicate sample keys and a missing final newline
each make a fully rehashed bundle fail. A legacy v1 manifest with rehashed
opaque trace bytes remains readable and content-closed but is `INCOMPLETE`;
the new emitter uses manifest v2 and report v2. `ruff check --select F xray_epoch_validation.py
tests/test_epoch_validation.py` passes.

A v2 bundle with no collected trace is labeled `v2-no-collected-trace` even
when its remaining artifact root is content-closed. It stays `INCOMPLETE`.

The test fixture still presents all 22 declared families inside a one-second
synthetic interval with one shared trace. Its `functional_validation_complete`
means only that the versioned **bundle contract** passed. It is not genuine
workload coverage. The trace remains supplied by the bundle author. Byte
closure and arithmetic
consistency cannot authenticate a sensor, prove sample completeness, calibrate
the watt reading, or establish that a GPU produced the samples. No hardware
access, benchmark, power-limit change or irreversible operation occurred.
