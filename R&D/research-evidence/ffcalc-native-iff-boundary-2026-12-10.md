<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# ffcalc native IFF boundary differential — 2026-12-10

## Scope and pinned source

This is a **format and replay** correction, not fuse-field or electrical
evidence. The pinned producer is
[`sayhellotojungle/cmp170hx-ffcalc` commit `30f46ff663fe6d631a70b42d0399926aab06b943`](https://github.com/sayhellotojungle/cmp170hx-ffcalc/tree/30f46ff663fe6d631a70b42d0399926aab06b943).
Its [`ffcalc/ffrecord.py` lines 11–28](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/ffrecord.py#L11-L28)
send every nonzero row to `decode()`, which raises if bit 5 is set.
[`ffcalc/simulate.py` line 24](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/simulate.py#L24)
uses that replay before validating a plan. The native producer therefore
does not support a baseline with an IFF-bit word in its rows 222–487 FF pool.
This also applies to `0xffffffff`, whose bit 5 is set.

## Reproduced mismatch and correction

Before this correction, a complete synthetic ffcalc snapshot with row 300
set to `0x00000020` and an empty plan passed XRAY's generic replay and was
labeled `('B1', 'B3', 'B4')` against an identical complete post image. On the
same row, the pinned native replay exited with `ValueError: not an FF record
(IFF bit set): 0x00000020`. The generic XRAY replay stops at an IFF command
because other producers have a distinct IFF grammar; that rule cannot be
imported into ffcalc's native compatibility claim.

`parse_ffcalc_plan()` now refuses any baseline FF-pool row with bit 5 set
before it can claim `B3` or `B4`. Raw ffcalc snapshots remain importable at
`B0`–`B2`; this gate only applies to ffcalc **plan** replay. A regression
covers `0x00000020` and `0xffffffff`; an optional differential invokes the
pinned producer's own `ffrecord.replay()` for both inputs and checks that it
raises. Other producer codecs retain their own boundary rules.

The focused command
`python3 -m unittest tests/test_ffcalc_current_compat.py tests/test_format_ir.py tests/test_multitarget_cross_producer.py`
passed 35 tests on 2026-12-10. This does not establish parity with original
correction-author GA100DMP/GA100PLN binaries or any physical burn outcome.
