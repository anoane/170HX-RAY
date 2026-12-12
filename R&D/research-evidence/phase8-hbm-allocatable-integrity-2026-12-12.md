<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 8 CUDA-allocatable HBM integrity runner (2026-12-12)

## What changed

`diagnostics/hbm_integrity.py` and the `170HX-XRAY.py hbm-integrity` command
provide an opt-in, exact-BDF CUDA Driver API memory workload. The caller
chooses the byte count; preflight requires CUDA free memory to cover that
count plus an explicit reserve. The runner allocates and retains all chunks,
fills every chunk before reading any chunk, and places distinct 4-KiB page
markers in each pattern. Address-keyed and random patterns also vary the
entire span, so an alias confined to page interiors changes readback. The
default suite uses address, inverse, walking-one,
walking-zero, fixed-zero, fixed-one and deterministic-random patterns, with a
minimum one-second retention step. A partial suite or shorter retention
cannot claim `PASS`. The result records bytes allocated, verified pattern
passes, first mismatches, cleanup and CUDA PCI identity checks. Optional
query-only `nvidia-smi` observations report sampled power draw and limit
minimum, maximum and average, or explicitly mark telemetry unavailable.

## Verification

Twenty-eight offline fake-CUDA and preflight cases in `tests/test_hbm_integrity.py` pass. They
cover all-chunks-before-read ordering, cross-allocation alias corruption,
interior-only alias corruption, low-free refusal without allocation, partial
suite/retention and reordered full suite, CUDA and PCI identity drift or
refusal, host-memory failure,
allocation and cleanup faults, invalid-input refusal, unique page markers,
power-envelope arithmetic, exact-BDF power-row matching, and an existing
output refusal before device access, atomic output publication and a raced
output-name refusal without replacement, and rejection of an implausible
power sample before it can create non-finite JSON. CLI help and Python Ruff E4/E7/E9/F
checks pass. No real CUDA memory workload was used for this validation; the
four CMP 170HX devices reachable on the shared test host were occupied when
this runner was added. No live 64/80/96-GiB report is claimed.

The newer cases cover exact-UUID compute-owner matching, excluding the
current PID, malformed-owner refusal, busy-card refusal before a CUDA context,
clear preflight without a workload, invalid preflight inputs, and an explicit
`--allow-shared` override recorded in the result. A
[live preflight](phase8-hbm-owner-gate-2026-12-12.md) returned `BLOCKED` with
one other compute process. The owner query is one instant and cannot exclude
graphics or later owners; no live memory workload was attempted.
The focused suite also checks that the CUDA transfer adapter accepts mutable
and immutable host buffers with the intended payload bytes.

## Evidence boundary

The result is a tested lower bound for the CUDA-allocatable span and the
specified patterns, not a physical HBM-map proof. Driver-reserved or hidden
addresses are outside the test. A CUDA allocation can be smaller than nominal
capacity. The workload does not test ECC correction, error injection,
remapper persistence, thermal limits, or long-duration stability. Sampled
power extrema are not continuous waveform extrema, and the reported average
is an unweighted mean of checkpoint samples. This diagnostic never
accesses fuse or BAR registers and grants no irreversible execution authority.

Implementation: `diagnostics/hbm_integrity.py`, `170HX-XRAY.py`
`command_hbm_integrity`, and `tests/test_hbm_integrity.py`. User entry points:
`README.md` and `USAGE.md`.
