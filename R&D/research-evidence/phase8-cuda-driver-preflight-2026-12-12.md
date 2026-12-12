<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 8 CUDA driver preflight on an occupied five-card host (2026-12-12)

At 03:52:56 UTC, the exact committed `diagnostics/hbm_integrity.py` bytes
(SHA-256 `e1fb747a0ca94a2324593f9adaa4a64cba4868bc4c3933fefe4ad86cb2fea321`)
were copied to a Linux host running Python 3.13.5. The module verified
`0000:01:00.0` as NVIDIA `0x10de:0x20c2`, queried its current 150-W power
limit through `nvidia-smi`, and loaded every requested CUDA Driver API symbol.
A separate `cuInit`/`cuDeviceGetCount`/`cuDeviceGet`/
`cuDeviceGetPCIBusId` pass enumerated five devices with BDFs
`0000:81:00.0`, `0000:01:00.0`, `0000:41:00.0`, `0000:82:00.0` and
`0000:c1:00.0`. No primary context was retained by that pass. Independent
sysfs reads confirmed `0x10de:0x20c2` for all four CMP 170HX BDFs.

The host was simultaneously running a profiling process with CUDA contexts
on all five GPUs. Therefore the HBM runner's `select`, allocation, copy,
anti-alias, cleanup and output paths were **not** exercised on real hardware.
This preflight validates current Linux symbol availability, PCI identity
selection prerequisites and query telemetry only. It proves no CUDA data
integrity, full physical HBM range, ECC correction or post-unlock stability.
The [offline runner tests](phase8-hbm-allocatable-integrity-2026-12-12.md)
remain a separate software result. No irreversible operation was attempted.
