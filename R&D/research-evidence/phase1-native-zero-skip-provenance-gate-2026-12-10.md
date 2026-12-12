<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: a skipped native producer run is a failed provenance check

The portable pinned-output fixtures verify XRAY's importer and full-image
replay without external source trees. They cannot establish that the fixture
was produced by the named native generator. The separate offline
[`170hx_native_provenance.py`](../../tools/170hx_native_provenance.py) gate
loads a fixed list of twenty source-native tests as of 12 December and exits successfully only
if every selected test runs with **zero skips, failures, errors or expected
failures** and the recorded executed test IDs exactly match that list. Its
structured result always reports `execution_authorized=false`.

The selected tests cover exact committed-source archiving, ffcalc's native
bundle, ffcalc/console FF-plus-FPF, PCIe, HBM and SM intersections, the older
CMPGlitch HBM counterexample, the console column allowlist, the three-way
global NVLink intersection, media/MIG, the three identity routes, the native
rate-select/DP-control intersection, the ECC/remapper grade-policy matrix,
the two byte-identical public FF-dump producers' shadow-only branch, and the
pinned console's synthetic nonzero/missing-block per-link guard, the two
public FF-dump producers' exact 18-field inferred-option map, the historical
`ff_calc.py` native text printer, pinned CiMP's native FF/column exporter
and checker against green and red synthetic selections, and the retained
CMPGlitch `ff_derive.py` noop/unlock branches.
The tests use pinned ffcalc `30f46ff663fe6d631a70b42d0399926aab06b943`,
console `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`, CiMP
`ea2878da973e41f5e5006a3214693eb108fc13f9`, ga100-ff-tools
`594e83ddd336469aea303d466d0c1d2a1edb2d05`, and retained xPatrik
archive hash/contents. Each test retains its own exact source checks. The
gate does not infer a feature effect from agreeing plans or accept a source
signature as permission to write.

| Environment | Result | Interpretation |
|---|---|---|
| Owner source workspace, Python 3.15 | `PASS`, 17/17 run, zero skips/failures/errors/expected failures; independent marker registry complete | The selected pinned producer tests genuinely ran here. |
| Owner source workspace, Python 3.15, 12 December extension | `PASS`, 19/19 run, zero skips/failures/errors/expected failures; independent marker registry complete | Includes the historical FF-table printer and CiMP native exporter/checker differential. Still offline synthetic producer evidence only. |
| Owner source workspace, Python 3.15, later 12 December extension | `PASS`, 20/20 run, zero skips/failures/errors/expected failures; independent marker registry complete | Adds CMPGlitch native noop/unlock mode differential; CiMP's existing marked method now covers 17 synthetic selections. Still no hardware effect or write authority. |
| Owner source workspace, Python 3.15, integrated offline suite | 1,082 tests passed with five explicit skips in 256.722 seconds | Wider regression result; the separate 20/20 exact-source gate is the evidence that selected native generators actually ran. |
| Fresh recursive public clone at `5ee9ae6`, Python 3.15 | Earlier sixteen-test version: `FAIL`, exit 2, 16/16 discovered, sixteen explicit skips, no failures or errors; marker registry complete | External source trees and retained xPatrik ZIP are not bundled. A fresh-clone run of the current twenty-test version is pending publication. |
| Owner source workspace, Python 3.9 | Earlier sixteen-test version: `FAIL`, exit 2, 16/16 discovered, ten explicit skips, no failures; marker registry complete | The current twenty-test Python 3.9 result is pending. Pinned console source uses `int.bit_count()` from Python 3.10; XRAY's Python 3.9 importer tests remain separate. |

The current fresh recursive clone was fetched from the public GitHub
repository at commit `5ee9ae6c9b4e40ecaa990c2a6529aadf05a5c0d4`.
It restored ArchBench `4bf8a70e3885030881c4d6bafaa11d0af416698a`,
passed the clean-tree public release checker with 491 indexed regular files,
489 root-manifest entries and 223 R&D Markdown entries, and passed the
portable full Python 3.15 suite: **1,008 tests with 109 explicit skips** in
151.819 seconds. The 16 native skips are an intentional provenance failure,
not a claim that the external source generators ran in this clone.

The previous fifteen-test fresh recursive clone was fetched from the public GitHub repository at
commit `919c7178368ffd54134ca54c00ef246708f575ca` with ArchBench gitlink
`4bf8a70e3885030881c4d6bafaa11d0af416698a`. Its release checker
passed before the test runs. Fourteen focused Phase-1 tests passed with four
explicit optional-source skips; the provenance gate's intentional failure
was recorded separately. The complete fresh-clone Python 3.15 suite passed
998 tests with 108 explicit skips in 156.430 seconds. That is a portable
regression result, not a source-native or hardware qualification result.

Every source-native test carries `@native_producer_test` from the
[independent marker module](../../tests/native_producer_marker.py). The gate
discovers those markers from test modules and fails if its fixed ID registry
omits or invents one. New source-native tests must carry the marker; the
fixture-only tests deliberately do not. This protects the registry against
silent omission of newly marked tests but cannot detect a developer who
forgets the marker entirely.

The [gate regression](../../tests/test_native_provenance_gate.py) proves
that a missing or substituted test, skip, failure, error or expected failure yields `FAIL` even when the
other selected tests pass. It passed on Python 3.15 and 3.9. The source
workspace's native tests and the fresh-clone fixture replay are **different
claims**; release evidence should record both counts. Neither establishes
an original GA100DMP/GA100PLN artifact, live card provenance, a valid fuse
target or an electrically qualified operation.
