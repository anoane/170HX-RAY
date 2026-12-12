<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 0: four changed Git refs and Wiki recheck (2026-12-12)

## Observation and scope

At about 03:03 UTC, the read-only broad tip checker found **41 current, four
changed and zero failed** among 45 refs. The full CMP Wiki metadata checker
made 52 API requests and found all **456 page identities/revisions and upload
metadata unchanged** against the 00:31 UTC snapshot. Neither watch imports a
coordinate or changes execution policy. The commits below were fetched and
compared against their ledger pins; dates are commit times converted to UTC.

| Source | Pinned → observed | Commit date | Change and disposition |
|---|---|---|---|
| [CiMP](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/commit/ea2878da973e41f5e5006a3214693eb108fc13f9) | `ac5d30e` → `ea2878d` | 2026-12-11 05:06:48 UTC | Hunter now continues clean DSOV-1 sentinel-0 by default, prioritizes pinned `tv=171`, can add overlap deep-train fallback, exposes a confirmation-gated 300-mV UI band, guards profile temperature against inherited shell values, loads plans in Stage 4 and adds a CUDA SM diagnostic. The tests are mostly simulation; the README mentions two card experiences but the commit supplies no raw same-die pulse/cold evidence. These new defaults are **not** XRAY electrical policy. |
| [givisok driver-fuse](https://github.com/givisok/cmp-170hx-driver-fuse/compare/5a0899fd2fc8f8622f98925f9aa55452db58618b...e907011fb4d5197ae69ead759f8c5a20ad0b953d) | `5a0899f` → `e907011` | latest 2026-12-11 11:04:01 UTC | Host kernel update script now pins a release source rather than a moving master, with offline scenarios. No fuse map, glitch or programming-sequence change in the four changed files. |
| [a100-unlock-lite](https://github.com/sayhellotojungle/a100-unlock-lite/compare/956e249353ba1e2299c5bbfe033c70c7deada2dd...8ba9301b4943b3a30178e84bb289bbd93ef23941) | `956e249` → `8ba9301` | latest 2026-12-11 05:41:39 UTC | Large CMP 170HX software support merge: boot-time geometry pair selection, CMP PCIe link ladder and BAR1 controls, plus A100/CMP runtime recipes. Its own [validation notes](https://github.com/sayhellotojungle/a100-unlock-lite/blob/8ba9301b4943b3a30178e84bb289bbd93ef23941/docs/VALIDATION.md) report one CMP 64-GiB geometry and Gen4 register/link-status observation, and converted-A100 122-SM CUDA readout. They explicitly lack Gen4 bandwidth A/B, per-SM correctness, P2P traffic, FP64 driver-level tests and ECC correction/error injection. No signed complete capture or independent reproduction accompanies the repository report. This is a software-continuation lead, not a fuse-map or burn-sequence proof. |
| [sayhellotojungle cmpunlocker](https://github.com/sayhellotojungle/cmpunlocker/compare/cec3596d8a124c084f055b5d675329e46dff78cd...65762126633a679d14e98244feda363fc95afe8f) | `cec3596` → `6576212` | latest 2026-12-11 08:12:06 UTC | HBM power governor now counts routine transitions and limits repeated kernel-log messages; no fuse coordinates or burn logic changed. Its counters may inform a later power-envelope runner, subject to independent sampling validation. |

## CiMP SM diagnostic versus XRAY's pinned tehroot diagnostics

The new MIT-licensed [CiMP `sm_health_check.cu`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ea2878da973e41f5e5006a3214693eb108fc13f9/tools/diag/sm_health_check.cu)
adds useful *different* coverage: 128 immediate parameter-constant slots,
4-KiB constant-bank comparison, SMEM patterns, register pressure, INT32,
FP32/FP64 and FP16/BF16 WMMA. It emits JSON and has a fault-injection
self-test. XRAY's pinned tehroot arithmetic and scheduling diagnostics instead
probe the actual visible SM-ID roster, require CPU-anchor and per-SM block
coverage, and cover FP32/FP64, several MMA types and SMEM. Neither suite tests
disabled SMs or proves a future fuse target healthy.

Two current CiMP coverage labels need correction before importing its PASS:

1. `run_gpu` counts IDs only for `s < cudaDeviceProp.multiProcessorCount`
   while its kernels index by physical `%smid`. NVIDIA's [PTX ISA](https://docs.nvidia.com/cuda/parallel-thread-execution/#special-registers-smid)
   states that SM identifiers need not be contiguous; `%nsmid` may exceed the
   number of enabled SMs. A sparse roster can be miscounted as incomplete.
   The checker should enumerate actual observed IDs, compare their set/count
   to CUDA-visible SM count, and report a missing/extra roster separately.
2. The checker calls `%warpid & 3` a physical SM subpartition. The
   [PTX `%warpid` definition](https://docs.nvidia.com/cuda/parallel-thread-execution/#special-registers-warpid)
   guarantees a CTA-local warp identifier, not a physical SMSP ID or that its
   low two bits select one. The four residue-class coverage counts are useful
   scheduling observations, but SMSP coverage requires separate evidence.

The source is suitable for **reviewed optional diagnostic integration after
those fixes and a pinned build/runtime test**, with its own status and power
sampling. Its current output should not replace XRAY's visible-SM roster or
become an OTP eligibility gate by itself.

The upstream `tests.test_trough_hunter` suite was also run on this macOS host
from both the pinned `ac5d30e` tree and an isolated `ea2878d` archive. Both
returned the *same* 43 tests, five failures and one skip. The failures are
launcher/runner fixtures refusing an unreadable per-boot `boot_id` or an
unknown staged launcher on this host. They do not single out the new commit,
and the suite is not a GPU/electrical validation. `nvcc`/the new CUDA health
binary was not built or run here.

## a100-unlock-lite interpretation

The new CMP geometry code permits an operator-requested wide layout even when
the observed fused partition count is smaller; it warns that upper memory may
be absent. A self-consistent `CFG1`/LMR pair proves the register values decode
the same nominal size, not that those physical HBM partitions exist or survive
full-range tests. Its README says ECC is active because writes read back and an
80-GiB scrub completed, while the detailed validation section correctly says
actual correction was not observed. XRAY should retain the stricter status.
The reported link training and 122-SM enumeration are useful same-author
observations with stated limits, not independent per-feature proof.

No pin was updated in this note. A later source refresh should keep commit
date, report date, raw artifact date and Wiki edit date separate.
