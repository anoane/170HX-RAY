<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# GA100PLN RCHK typed-neighbor compatibility, 12 December 2026

The signed-plan reader formerly knew only the retained TTU, ECC and
row-remapper `RCHK` relations. Its separate Console codec already recognized
three more typed column families from the pinned
[Console `ga100_ff.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L84-L101).
Consequently, a synthetic GA100PLN carrying a DP, OpenGL or VGX direct-column
step and its producer-described protected neighbor was reported as having an
unknown direct coordinate and an unexplained extra `RCHK` entry.

| Producer field | Direct column on each paired row | Required neighbor in `RCHK` |
|---|---:|---:|
| DP control | rows 6/7 bit 27 | rows 6/7 bit 26 |
| OpenGL enable | rows 6/7 bit 18 | rows 6/7 bit 19 |
| VGX enable | rows 22/23 bit 19 | rows 22/23 bit 20 |

`xray_ga100_artifacts.py` now recognizes those six row-specific relations and
reports their Console-grammar provenance separately from the retained
signed-plan-analysis provenance. It still refuses to guess a generic adjacent
bit; remapper rows 48/49 bit 5 have no invented neighbor. Synthetic positive
and missing-neighbor negative cases cover all six coordinates in
`tests/test_ga100_binary_boundaries.py`. An additional cross-codec regression
checks the GA100PLN relation table against the Console codec's current
allowlist. The 26 binary tests and 18 artifact tests passed after the change.

This is **format consistency**, not a physical fuse-map or programming proof.
The correction author's original signed GA100PLN bytes and public key remain
unavailable. The synthetic signed envelopes are not evidence that these exact
columns appeared in a real signed plan, that their neighboring bits have a
physical undo/control effect, or that a plan is eligible to execute.
