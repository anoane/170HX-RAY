<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 8 exact-source HBM owner-gate preflight (2026-12-12)

At `2026-12-12T04:03:50.043914+00:00`, a copy of
`diagnostics/hbm_integrity.py` with SHA-256
`191bf5ce373b68e1aaaf66dcc7af5b92973de0cfa4adf88b816fe01f4037f493`
ran on a Linux host with four CMP 170HX devices and one other NVIDIA GPU.
The command requested a 1-GiB span on one `0x10de:0x20c2` card using
`--preflight-only --output -`. The query reported a 150-W power limit and one
other compute-process PID on that exact card UUID. The command exited 2 with
JSON `status: BLOCKED` and `gpu_workload_started: false`. No CUDA context,
allocation, transfer or pattern workload was started.

This verifies the busy-owner refusal on one real host and one instant. The
`nvidia-smi` compute-apps query is not an exclusive GPU lock and does not
exclude graphics users or processes starting later. The result gives no HBM
integrity, physical-map, ECC or post-unlock evidence. The specific host, UUID
and PID are intentionally omitted from the public note.
