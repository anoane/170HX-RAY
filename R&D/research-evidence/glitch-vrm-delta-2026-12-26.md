<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Glitch and VRM upstream delta, 2026-12-26

Audited CiMP `d7a2332a3aed758a2ead17917e49835702b8bd93` through
`5ae5a44484dd4b721f9660a2c71a3113aabe2a2a` (11 commits; HEAD December 26).
The substantive hunter changes landed in `a642782` (December 21) and
`c0cff11` (December 23). Local full source:
`research-sources/cimp-2026-12-26`.

## Ref scan

| Source | Current HEAD | Delta from December 20 |
|---|---|---|
| CiMP | `5ae5a44484dd4b721f9660a2c71a3113aabe2a2a` | 11 commits |
| dalzyu Pico | `f342d996c02b63a09430febb7a725c271ef13591` | none |
| portz3r0 console | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` | none |
| Kate GA100VFI | `39b7bfe5a148731d90a052b13cad6d69188c59bf` | none |
| ESP32 | `b318485cba9e33905cc966814621c565f88f3f53` | none |
| clee main | `edf09627812b1f1063cdd295a104c49a842efb16` | none |
| clee RP2040 branch | `1fe92d290150ef545ee2a93762759ff7091a0a42` | none |
| JosiahWhite | `09f26ef2021dcc65792ff0bc074b07f55e3f378e` | none |
| CMP-Pogo | `f065b7499b29d243b4b9d609a5c8f4ab08e4e12e` | December 23, purchase URLs only |

CMP-Pogo's latest commit changes two purchase URLs in README. It adds no
pin/rail map, trace, timings, or success-rate evidence. Assets were not copied.

## New hunter strategies actually implemented

All line references below are to the exact CiMP HEAD above.

| Change | Source | Consequence / evidence limit |
|---|---|---|
| Remove 394 mV head; add deeper 350/344/338 codes | `tools/hunter/trough_hunter.py:18` | Source comment reports 0/221 at 394 mV and aggregate observations elsewhere; raw experiment dataset absent here. These are command labels, not measured silicon voltage. |
| Slow td order 60,58,56,59,61,57,53 | same file `:23` | Replaces 62/64/66 with odd values, source reports aggregate comparisons; no randomized per-board electrical qualification. |
| 24-shot cold / 36-shot hot overlap pass cap | `:35`, `:968` | Prevents indefinite overlap dominance; yields to fallback. |
| Distinct slow cliff kind and tried td values | `:213`, `:323`, `:769` | Stall-only evidence must not prematurely skip a 375 mV two-timing probe. |
| No-cliff fallback | `:548`, `:1496` | Does not enter overlap merely because untraced voltage list was exhausted. |
| Lost no longer counts as hot | `:1066` | Separately counts lost; mixed cold under/lost prunes cold voltage at at least 3 lost and 6 total under/lost. |
| Short nonoverlap fallback | `:40`, `:635` | `pw=82`, `td=-58`, `vr=780`, `delay=0`, fast=0. |
| Mid nonoverlap fallback | `:44`, `:644` | `pw=120`, `td=-60`, `vr=710`, `delay=110`, fast=0. |
| Bounded fallback voltage band | `:444` | Source shift -19 mV from cliff/trace, capped at 356 mV and bounded to selected interval. |
| Preserve new state fields | `:1213`, `:1323`, `:1416` | Restores td history, cliff kind, lost counts and overlap-pass counters. |
| Explicit stall hold class in runner | `tools/runner/adaptive_shots.py:1519` | Tags CRC55/full PLM versus partial; both remain stopped holds. |

Confidence in the source-code values above: **100%** (read directly, pinned).
Confidence that these numerical defaults improve every card: **not established**;
no population-level confidence number can be inferred from aggregate selected
bench observations. No electrical measurement was performed in this audit.

## A fresh source inconsistency

`tools/hunter/goldilocks_hunt.py:1352` now deliberately labels **every**
`STALL DSOV0 HELD` frame partial, even when CRC=0x55 and PLM=0xffffffff, so
the normal burn prompt is not shown for a stalled GPU. In contrast,
`tools/cimp/cimp_telemetry.py:481` labels a tagged or raw matching stalled
frame `goldilocks_held`. This changes headline statistics and can make a
telemetry "gold" count look more qualified than the actual controller allows.

XRAY's native-line classifier therefore retains stalled holds as partial.
It also requires actual CRC and PLM values before calling a nonstalled line a
Goldilocks candidate; a string tag alone is not hardware evidence.

A second concrete mismatch appears in `adaptive_sampler.py`: native
`fast3d` searches delay values up to **420 us**, while its own frozen
`BENCH_BOUNDS["delay"]` ends at **400 us**. A deterministic seed-42 under
sequence reaches the invalid 420-us proposal within 64 observations.
XRAY preserves the native numerical source but refuses that proposal at its
output-validation boundary. It neither silently clamps the value nor widens
the bound. The catalog exposes the source defect explicitly.

## VRM mapping: no new bitfield discovery

`git diff d7a2332..HEAD -- firmware` is empty. The MP2888B six-word profile
capture/restore remains registers `BA`, `B9`, `30`, `31`, `32`, `45` at I2C
address `0x25`; they are not new defines and the repository does not decode
their vendor bitfields. `firmware/0001-...patch:7` explains why one stock
table is not portable across cards. Source preflight's author-table values
are BA=0019 B9=0032 30=CE64 31=0072 32=7F81 45=7018; fast values are
BA=0001 B9=0001 30=CE04 31=0002 32=0F81 45=7218. They are historical
profile examples, not a recommended replacement for a per-card snapshot.

`tools/runner/preflight.py:19` retains these tables and `:38` interprets E1
`0xC2EA` as GPU PWM-VID and `0xC2FA` as PMBus control. `park.py` retains
card-specific reset/rail handback behavior. None of these registers or values
changed in the audited interval. Command voltage quantization remains 6.25 mV.

Confidence: six-register capture/restore role **100% source semantics**;
the six words' unknown vendor bitfields **0% decoded authority**. E1 control
values and VID conversion **95%** (multiple unchanged firmware/host paths
agree, but this audit contains no per-board electrical requalification).

## Actual XRAY ports completed

`third_party/cimp_hunter_5ae5a44` bundles the two pure MIT CiMP numerical
planners, preserves their MIT license, and records upstream plus bundled
SHA-256 values in SOURCE.json. Adaptations are package-relative imports,
the exact frozen fallback BOUNDS, removal of host path search and optional
`vfi_common` import, and source/license/type-checker headers. No runner,
firmware, power/reset control, serial bridge, MMIO, or burn code was bundled.

First-party `xray_cimp_trough.py` adds validated deterministic replay for
`trough`, `turbo`, `fast3d`, `slow`, and `overlap` modes; exact profile digest
bindings; a 512-observation cap; explicit min/max voltage; strict finite
integer fields; terminal refusal; and no arbitrary internal state restore.
It returns the exact next offline proposal and source state without opening
hardware. `vrm_mapping_catalog()` and `strategy_catalog()` expose all source
values with provenance and confidence, retaining unknown vendor bitfields.
`classify_hold_line()` addresses the stalled-hold source inconsistency.

CLI additions in `tools/170hx_glitch_campaign.py`:

```sh
python3 -B tools/170hx_glitch_campaign.py cimp-catalog
python3 -B tools/170hx_glitch_campaign.py cimp-trough-replay replay.json --output replay-result.json
```

The complete numerical strategy code is present. Live CiMP TUI/hunt control,
firmware flashing, controller installation, WoL/DHCP recovery, and user-driven
burn interactions are separate capabilities and are not implemented by an
offline numerical replay. Results are not profile qualification or burn
authorization. This distinction must remain explicit in release claims.

## Validation

- 14 new tests passed, including trough/turbo/slow/overlap replay plus the
  explicit fast3d 420-us output refusal,
  terminal refusal, trace first-shot exclusion, corrected lost-vs-hot stats,
  pass budgets, no-cliff fallback, exact new bands, mapping unknowns and CLI
  execution from outside the repository, and CLI output no-overwrite behavior.
- Source differential against the unmodified local native CiMP modules:
  **5,120 proposals and post-observation states matched exactly**, two modes
  (`trough` and `turbo`), ten seeds, 256 outcomes per seed. The test sequence
  exercises under/warm/lost/sent0/stall/poison/partial/over. The direct pure
  native replay is wider than XRAY's terminal-stopping wrapper.
- Ruff E9/F, wrapper Mypy, and errors-only Pylint passed.
- All 57 existing `test_glitch*.py` regression tests passed.
- No GPU, VRM, fuse, reset, voltage, or live transport action occurred.
