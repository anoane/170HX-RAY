<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# ECC and row-remapper conditional warning, received 2026-12-13

An unattributed community warning supplied by the owner says not to burn the
HBM row-remapper fuse when native hardware ECC is unavailable because doing so
may prevent ECC enabled through software from working. In the related field
note, “software ECC” appears to mean **software-enabled GPU ECC**; the warning
does not identify the correction mechanism or demonstrate that it worked.
An `ECC Enabled` status alone does not establish actual correction, boot
persistence, or a safe remapper dependency.

The stronger retained negative report describes **one** converted `(1,1)`
GA100 die: ECC bit 28 and its control bit 29 were both set on redundant rows
6/7, making a further 0→1 ECC-enable correction unavailable under the reported
polarity. An ECC-enabled runtime had reportedly survived a 15-hour soak;
correction was not demonstrated. A later
12-write Goldilocks burn included row-remapper bit 5 on rows 48/49, DP/OpenGL
columns and media/speed records. Afterward, ECC configurations reportedly
caused Booter error `0x57`; with ECC off, the card booted. The reported
volatile-write bisection and InfoROM attempt did not restore ECC. Since
multiple OTP fields changed in the same burn, this is **not** isolated proof
that the remapper bit alone caused the failure. The original native pre/post
and cold artifacts are not retained in this public archive. See the earlier
[field-note audit](user-bar1-ecc-field-notes-2026-12-10.md) and
[ECC policy matrix](phase1-native-ecc-policy-divergence-2026-12-10.md).

[NVIDIA's Xid 168 guidance](https://docs.nvidia.com/deploy/xid-errors/620/analyzing-xid-catalog.html)
states that ECC should be enabled to enable row remapping on supported GPUs.
That supports an ECC/remap functional dependency, **not** a CMP 170HX fuse
coordinate, burn order, or explanation of Booter `0x57`. Current public
[CiMP policy](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/b0af266c849d65e129e933f3aedfa16c54a12316/tools/burn/ffcheck.py)
rejects a remapper request when ECC control is set and requires an ECC-enable
state or action. Public ffcalc can still generate remapper-only on synthetic
`(1,1)` input; that accepted plan is a parser/policy result, not a physical
counterexample. A separate [reported converted card](https://cmp.wiki/wiki/Voltage-glitch_unlock:_results_and_finished_cards)
is said to have both ECC and row remapping working, so the one-card failure
cannot be generalized to every converted die.

**Conservative XRAY consequence:** ECC and row-remapper columns remain
review-only and no physical row-remapper operation is execution-authorized.
In particular, a software-enabled ECC readout does not qualify remapper
fusing when native ECC functionality is unavailable or unproven after a cold
boot, including an ECC-control-bit-29 case. Burning ECC and remapper together
on a `(0,0)` card cannot prove ECC works *before* the irreversible remapper
operation. If an execution path is ever considered, separate the hypotheses:
first establish ECC through a reviewed, independently tested route; cold boot
and prove correction/injection, counters, firmware and InfoROM behavior on the
same die; only then separately review row-remapper need and risk. This is a
proposed **qualification order**, not a proven sufficient burn recipe. A
remapper undo or reliable post-burn recovery is not established.

**Confidence:** 90% that a conservative planner should refuse remapper
execution without demonstrated ECC correction; about 50% that the remapper
column specifically caused the one reported Booter failure; 0% authorization
for either ECC or remapper OTP from this evidence. The new warning has no
independent author, date, specimen or raw capture beyond the earlier report.
