<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 8 first live CUDA HBM integrity result (2026-12-12)

At about 04:16 UTC, the committed `diagnostics/hbm_integrity.py` source
(SHA-256 `191bf5ce373b68e1aaaf66dcc7af5b92973de0cfa4adf88b816fe01f4037f493`)
ran on one CMP 170HX (`0x10de:0x20c2`) under Linux. An initial 64-MiB attempt
on a different card returned `BLOCKED` before CUDA initialization because a
compute process appeared between a clear preflight and the workload command.
The second card's own owner query found zero other compute PIDs, and its
64-MiB workload completed with `status: PASS`.

The complete raw JSON is retained outside the public tree as
`research-evidence/phase8-hbm-live-64m-card41-20261212T0417Z.json`, SHA-256
`5033cda65349b12bbdb8e4143e544f6f7e18530c439dee811bc573565c72624d`.
The public note omits the host name, GPU UUID and process identifiers.
An independent JSON self-consistency check found:

| Observation | Result |
|---|---:|
| Requested, allocated and reported unique CUDA bytes | 67,108,864 each |
| Free bytes before allocation | 67,735,650,304 |
| Patterns | 7 of 7 in the declared full suite |
| Bytes checked per pattern | 67,108,864 |
| Reported mismatched chunks and first mismatches | 0 and none |
| Retention | 1 second |
| Sampled `nvidia-smi` power draw, min / max / mean | 70.00 / 70.97 / 70.30 W |
| Sampled power limit, min / max / mean | 150 / 150 / 150 W |
| Power samples | 15 |

The result validates the real CUDA select, allocation, upload, download and
pattern path for this **64-MiB CUDA-allocatable span**, as reported by the
runner. The JSON self-check validates internal numbers, not the physical
origin of samples or readback bytes. The owner query is only one instant; it
cannot rule out a later or graphics owner. This run does **not** prove the
remaining HBM address space, hidden physical aliases, ECC correction,
post-unlock 80/96-GiB operation, long-duration stability, or any fuse plan.
No fuse, BAR or power-limit write was requested.

## Postflight-owner rerun

After the first run, XRAY added a second exact-UUID compute-owner query after
CUDA context release. A new owner or failed postflight query downgrades an
unshared `PASS` to `INCOMPLETE`; a changed UUID also downgrades it. The
`--allow-shared` choice remains explicit in the report. Thirty-two offline
HBM tests cover this and the earlier runner behavior.

The revised source (SHA-256
`a8859733d6bec8d126d0485add811a8c1efb48556b586c6a24f5ae4ca7196a0e`)
completed a second 64-MiB seven-pattern run on the same CMP card at about
04:19 UTC. The raw report is retained outside the public tree as
`research-evidence/phase8-hbm-live-64m-card41-postflight-20261212.json`,
SHA-256 `0706040d62b69bae6025800f6a21b2d2103aaa3c0936f21fcf5fb912b00299ac`.
It reports `PASS`, zero mismatches, and zero other compute PIDs in both the
04:19:47 preflight and 04:19:51 postflight snapshots. Its 15 sampled power
readings were 70.00 / 71.05 / 70.294 W min / max / mean, with a constant
150-W sampled power limit. Two empty owner snapshots do not exclude an owner
that arrived and departed between them. The 64-MiB and physical-map limits
above remain unchanged.
