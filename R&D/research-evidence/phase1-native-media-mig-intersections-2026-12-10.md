<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: three native media/MIG plan intersections, 2026-12-10

**Scope:** source-native plan bytes and complete synthetic physical MAIN
replay. The experiments do not establish an engine population, a working MIG
profile, a correct per-engine NVJPG/OFA attribution, a safe FF row, or any
execution authority. They access no GPU.

## Exact source and reproducible fixture

The test uses `git archive` of the exact committed upstream revisions, never
mutable checkout files:

| Producer | Pin | Native generator |
|---|---|---|
| [ffcalc](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943) | `30f46ff663fe6d631a70b42d0399926aab06b943` | `ffcalc.generate.plan` and `ffcalc.simulate.simulate` |
| [pico-ga100vfi-console](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c) | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` | `ga100vfi.console.ga100_ff.make_plan` after native snapshot/decode |

The **25,736-byte** committed
[`native_media_mig_producer_outputs.json`](../../tests/fixtures/native_media_mig_producer_outputs.json)
has SHA-256
`25aa726bb7f5dea849634beca1263d935977f5fdd7225ef17b9acc63d64a5148`.
It stores the complete native JSON outputs from both generators for each
case, except ffcalc's random temporary dump pathname is normalized to
`synthetic-pinned-dump`. No upstream source code, live card data or private
path is included. A separate public-clone test imports and replays these
bytes without the external checkouts; an optional test reruns the pinned
generators and compares their entire normalized outputs to the fixture.
This gives a portable importer regression without mislabeling a committed
fixture as a fresh upstream run.

## Complete MAIN-image intersections

All three baselines are synthetic 512-word MAIN images with IFF start 488.
The console snapshot also contains a synthetic eight-word zero RIR image;
ffcalc's dump format does not carry RIR. The baseline uses prior FF records
and a post-ECO hard-row marker solely to satisfy the two generators' native
input checks. Rows 241 and 242 are synthetic free append positions, **not**
portable allocation claims. ffcalc's native simulator returned zero errors
in all three cases and four unrelated PCIe target declarations remained
pending. Neither generator emitted IFF or conventional-column operations.

| Synthetic selected target | Exact appended FF record(s) | Complete baseline MAIN SHA-256 | Complete post MAIN SHA-256 |
|---|---|---|---|
| `sys_pipe_disable=0` / console `mig` | row 241, C1/B23 `0x002f → 0x000f`, encoded `0x000f05c1` | `c74480b26e4df95755095bdbbecbd147db68c82d392d69e950a519cb4f573397` | `7af814214bbf5854aed782b6dd74dd3e7b0a34f1990b7f8b071604a0088f91aa` |
| `nvdec_disable=0` / console `nvdec` | row 241, C1/B8 `0xf800 → 0x0000`, encoded `0x00000201` | `6998b8c9661d99f29bcbe969bc449954416e6fb3439d3ffdf4c1cd31d2bd2993` | `126ba7d3b0d8d8b2630bd7a217d07567b3cc31d1004dd58d1599e39d5096ee76` |
| ffcalc's unordered `{bit146, bit371}=0` / console `nvjpg`+`ofa` | row 241, C1/B9 `0x0004 → 0`; row 242, C1/B23 `0x002f → 0x0027`, encoded `0x00000241`, `0x002705c1` | `651dedaa891a4a0138a6f2b4520ffb98197013ac3ded2a3c0bdab69a44c31488` | `6a2010a7a722cc08f45228bbce0afd2d84ef9bcec898e8dca016dee0e97fe153` |

XRAY independently imports each producer-native plan and checks all 512
physical post words against the expected image (`B4`). The paired media
fixture additionally proves by decoded replay that global NVLink bits
remain `7` and SYS_PIPE remains `2` while bits 146 and 371 clear. A matching
word set does **not** resolve which of those two bits belongs to NVJPG versus
OFA: ffcalc explicitly treats them as an unordered pair, while the console
labels them separately. The exact physical intersection is stronger than
the per-engine attribution evidence.

## Proof limits and retained source defect

ffcalc's media planner requires `OPT_*` and `STATUS_OPT_*` keys in the dump's
`info` map. Removing them from the synthetic NVDEC dump produces **no**
NVDEC target or record, which the test preserves as a source-native refusal.
Supplying `OPT_NVDEC_DISABLE=STATUS_OPT_NVDEC=31` makes its native generator
emit the row above. That equality cannot prove zero physical defects:
`STATUS = OPT_DISABLE OR DEFECTIVE`, and an all-ones disable mask makes
`STATUS=OPT_DISABLE` for **every** defect mask. The same issue applies to
one-bit NVJPG/OFA when their disable masks are one. This is a logically
demonstrated gap in the [ffcalc source's defect-inference comment](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/analyze.py#L172-L190).
Its target gate checks that the status keys are **present**; it does not
compare `STATUS` with `OPT_DISABLE` before offering a row. This is a
key-presence guard, not a physical no-defect proof. It is also
not evidence that the actual source author's cards have defects. The console
fixture has zero synthetic physical defect rows; a real card needs separately
read, cross-checked defect evidence and workload results.

The console's RIR snapshot allows a stronger captured-plane claim than the
ffcalc dump. ffcalc's result is **not `B2`**, and neither format match is a
physical `2080`/`20b5` capture or an authorization to burn. Both imported
plans report execution ineligible. A source-native media or MIG plan cannot
establish driver/GSP initialization, MIG instance lifecycle, decode output,
OFA workload or full HBM/ECC safety.

## Verification

```sh
python3 -B -m unittest -v tests.test_native_media_mig_intersections
```

Python 3.15 passed all three tests against the pinned local archives. Python
3.9 passed the committed-output importer test and the ffcalc missing-proof
test; its optional console generator rerun skipped because that pinned
upstream source uses `int.bit_count()` from Python 3.10. Ruff critical and
format checks, Pylint errors-only and Bandit high-severity checks passed on
the new test. Exact fixture agreement is high-confidence **format evidence**
under this synthetic image only; physical effect and execution eligibility
remain unproven/NO-GO.
