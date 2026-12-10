<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Pinned native SM plans: one-TPC FF intersection

Observed 2026-12-10. This is a **synthetic, offline plan-format comparison**,
not a per-SM health result or authority to program a fuse.

| Producer | Exact source | Native rule used |
|---|---|---|
| ffcalc | [`sayhellotojungle/cmp170hx-ffcalc` `30f46ff663fe6d631a70b42d0399926aab06b943`](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943), committed 2026-12-07 17:41:03 +08:00 | [`optionmap.py` TPC field](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/optionmap.py#L98) and native `generate.plan`/`simulate` |
| Console | [`portz3r0/pico-ga100vfi-console` `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c), committed 2026-12-06 14:52:11 +11:00 | [`ga100_ff.py` SM inventory](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L559) and native `make_plan` |

The [regression](../../tests/test_native_sm_intersection.py) runs each native
generator from an exact-commit `git archive`. Its baseline contains all 512
physical words, a synthetic post-ECO state, and an IFF beginning at row 488.
The pinned source checkouts live outside the public repository, so a fresh
public clone skips this optional native-generator test until they are supplied.
Row 222 carries chain 1/block 11 with payload `0x0800`, disabling one TPC in
GPC0. The supplied hard-defect masks are zero, as are the RECONFIG words and
the console's repair readouts. No real die or HBM routing is represented.

ffcalc selects only `tpc_gpc0_disable=0`; the console selects `sms`. Both
independently emit one record at row 241: chain 1/block 11, payload
`0x0800 → 0x0000`, encoded physical word `0x000002c1`. Both XRAY importers
replay to exactly the same 512-word post image and reach `B4`. ffcalc's
selected TPC target matches replay, its native simulator reports no errors,
and neither imported plan is execution-eligible.

The narrow agreement does **not** prove 128 working SMs. ffcalc prints
`analysis.sm_count=128` for the synthetic zero-defect topology, while its
`analysis.reconfig.read=false` and `sm_now=null`: the fourth TPC status term
was not captured. Four unrelated ffcalc PCIe declarations also remain
pending, so XRAY does not mark its complete declared-target set verified.
The console's `sms` selection names GPC, PES, eight TPC and eight RECONFIG
targets but emits a record only for the one changed TPC bit in this fixture.
Real per-SM-ID stress, same-die defects, repair/InfoROM masks, RECONFIG
readouts, driver overrides and cold persistence remain necessary before a
physical SM ceiling can be promoted.

Verification: `python3 -B -m unittest -q tests.test_native_sm_intersection`
and `ruff check --select E4,E9,F,B tests/test_native_sm_intersection.py`.
No GPU, glitch adapter or fuse controller was accessed.
