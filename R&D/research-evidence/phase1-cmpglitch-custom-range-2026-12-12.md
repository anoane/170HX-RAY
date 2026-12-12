<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: CMPGlitch custom-range dump reconciliation (2026-12-12)

## Pinned source and observed mismatch

- Producer: `CMPGlitch/tools/ff_dump.py`, SHA-256 `4d6e703500349171a7b4d582df4a1b51ba40edfd71a6f7d0f5c5a5b2b79e0791`.
- Retained default `CMPGlitch/tools/ff.json`, SHA-256 `86aea88b95810c72187a016eec6e8c9f53cd8916c394133aae4e876cdb980564`, supplies 266 observed rows, 222–487. The test reuses those captured words and mocks one additional non-IFF read at row 221. It runs the pinned producer's actual `main()` with `--start 221 --end 487`; no GPU access is involved.
- The producer accepts `--start/--end`, calls `build_chains()` on **all captured non-IFF rows**, and emits a valid `chains["3"]["1"] = "0xBEEF"` for the extra row. Its inference is computed from that same producer chain map.
- Prior XRAY code checked the declared chains against `replay_ff(rows, 222, 487)` only. That excludes row 221, so it raised a false `declared chains disagree` error on the producer-generated wider dump.

## Correction and boundary

`parse_cmpglitch_dump()` now validates a **declared** chain map against the pinned dump producer's all-captured-row, skip-each-IFF replay. It checks the producer's inferred option claims against this independently computed map. B3 is withheld when that declared decode differs from XRAY's modeled FF replay, which starts at 222 and stops at the first IFF command. The wider example retains exact bytes and captured raw state at B0/B1/B2, with a stated projection loss. Mutating the producer chain claim to `0xDEAD` is rejected.

The ga100-ff-tools planner has a second input path: `ffcard.load_rows()` accepts a dump **without** `chains`, and `ffcard.replay()` uses only rows 222–487. An initial version of this correction incorrectly withheld B3 for a complete loader-only dump whose factory rows were nonzero. The pinned three-producer NVLink test exposed the regression. XRAY now grants the loader-only exception only to ga100-ff-tools input with neither `chains` nor inferred-option claims; validated row claims and native FF occupancy are still required. CMPGlitch input and any declared producer decode remain subject to the all-row-vs-physical comparison. A focused regression covers these forms with the same full image.

This establishes a parser boundary and source-native differential result. Row 221 in this test is a **mocked synthetic read**, not a physical GA100 specimen, and this result does not establish a physical fuse-map coordinate or write safety. The pinned ga100-ff-tools *dump producer* has the same `--start/--end` and `build_chains()` behavior; its *planner loader* accepts a smaller input grammar, and native occupancy still gates B3.

## Verification

`python3 -B -m unittest tests.test_native_three_way_nvlink tests.test_phase1_cross_format_cmpglitch_native tests.test_format_ir tests.test_ga100_ff_tools_declared_fields -q`: **42 tests passed**.

`ruff check --select E4,E7,E9,F xray_format_ir.py tests/test_phase1_cross_format_cmpglitch_native.py`: **passed**.

`git diff --check -- xray_format_ir.py tests/test_phase1_cross_format_cmpglitch_native.py`: **passed**.
