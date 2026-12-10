<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: pinned console per-link guard versus XRAY candidate decode

**Scope:** source-native, synthetic, read-side behavior at pinned Pico console
commit [`5575e2d`](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c).
The [test](../../tests/test_native_perlink_guard.py) exports that exact Git
commit with `git archive`, imports its real `ga100_ff` module, and calls
`Snapshot.validate()` on two complete 512-word synthetic physical images.
No device, link, voltage controller or fuse writer is accessed.

The console's [read-only `layout_perlink` field](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L151-L162)
is chain 1, start bit 380, width 12, direct register `0x8207F0`.
Its [`get_field()`](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L406-L409)
uses `blocks.get(..., 0)`, and its
[`Snapshot.validate()`](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L477-L501)
compares that decoded value with the supplied live option readout. The test
supplies the per-link readout explicitly. Other synthetic readouts are
constructed to satisfy unrelated native validation checks and are not
independent physical measurements.

| Complete synthetic MAIN image | C1/B23 | C1/B24 | Supplied per-link readout | Native `Snapshot.validate()` | XRAY nested candidate |
|---|---:|---:|---:|---|---|
| Two-block nonzero; SHA-256 `8ecc59c798cc72d6f4a23079656cd8ab0344501fe637267b57587b53dab53e85` | `0xA02F` | `0x0012` | `0x12A` | Accepts; native decoded `0x12A` | Complete, `0x12A` |
| B24 absent; SHA-256 `334efdf2c6b25b37482453590b80aa4e29037f74fb924ae3cab7a6a55755e261` | `0xA02F` | no effective record | `0x00A` | Accepts because missing B24 defaults to zero | Incomplete, value null |
| Same missing-B24 image | `0xA02F` | no effective record | `0x12A` | Refuses `FF/live mismatch for layout_perlink` | Incomplete, value null |

The first image's raw row 237 is `0xA02F05C1`; row 242 is `0x00120601`.
The high nibble of B23 contributes low value bits `0xA`, and the low byte of
B24 contributes `0x12 << 4`, giving `0x12A`. In the second image row 242 is
blank. The native acceptance there characterizes its **missing-block-to-zero
source policy**, not a physical assertion that an unrepresented block must
read zero on a real die. XRAY instead leaves the nested candidate incomplete.
In both cases XRAY's top-level `OPT_PERLINK_DISABLE` remains
`status=unlocated`, `value=null`, `planning_allowed=false`; the planner's
per-link profile still emits zero operations.

| Claim | Confidence | Limit |
|---|---:|---|
| Pinned console source and its native validator have the behavior above | 99% | Exact commit archive plus two accepted and one refused synthetic calls; the selected rows/readouts are constructed. |
| Bits 380–391 physically drive GA100 `OPT_PERLINK_DISABLE` | 35% | The source names them, but no nonzero **same-die, independently read** FF/register pair or isolated reversible edit is supplied. |
| This candidate is an eligible permanent NVLink target | 0% | Mapping, defect semantics, clock/bridge routing, link training, power and recovery remain unqualified. |

Run the portable XRAY check and optional pinned native check with:

```sh
python3 -B -m unittest -v tests.test_native_perlink_guard
```

Python 3.15 passed both tests in the owner source workspace. The native test
is marked for the zero-skip provenance gate and intentionally skips if the
exact external checkout is absent or the runtime lacks `int.bit_count()`.
Python 3.9 passed the portable test and explicitly skipped the native test.
Ruff E/F/I and format, Pylint errors-only, and Bandit high-severity checks
passed on the new test file.
This test must never be treated as proof of a functioning NVLink path.
