<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: a skipped native producer run is a failed provenance check

The portable pinned-output fixtures verify XRAY's importer and full-image
replay without external source trees. They cannot establish that the fixture
was produced by the named native generator. The separate offline
[`170hx_native_provenance.py`](../../tools/170hx_native_provenance.py) gate
loads a fixed list of fifteen source-native tests and exits successfully only
if every selected test runs with **zero skips, failures, errors or expected
failures** and the recorded executed test IDs exactly match that list. Its
structured result always reports `execution_authorized=false`.

The selected tests cover exact committed-source archiving, ffcalc's native
bundle, ffcalc/console FF-plus-FPF, PCIe, HBM and SM intersections, the older
CMPGlitch HBM counterexample, the console column allowlist, the three-way
global NVLink intersection, media/MIG, the three identity routes, the native
rate-select/DP-control intersection, the ECC/remapper grade-policy matrix,
and the two byte-identical public FF-dump producers' shadow-only branch.
The tests use pinned ffcalc `30f46ff663fe6d631a70b42d0399926aab06b943`,
console `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`, ga100-ff-tools
`594e83ddd336469aea303d466d0c1d2a1edb2d05`, and retained xPatrik
archive hash/contents. Each test retains its own exact source checks. The
gate does not infer a feature effect from agreeing plans or accept a source
signature as permission to write.

| Environment | Result | Interpretation |
|---|---|---|
| Owner source workspace, Python 3.15 | `PASS`, 15/15 run, zero skips/failures/errors/expected failures; independent marker registry complete | The selected pinned producer tests genuinely ran here. |
| Fresh recursive public clone without external checkouts, Python 3.15 | Pending 15-test repeat; the earlier 13-test run failed with exit 2 and 12 skips | Portable fixture tests can still pass, but upstream-generator provenance was not reproduced in that clone. |
| Owner source workspace, Python 3.9 | `FAIL`, exit 2, 15/15 discovered, nine explicit skips, no failures; marker registry complete | Pinned console source uses `int.bit_count()` from Python 3.10; XRAY's Python 3.9 importer tests remain separate. Four older native tests were corrected to skip explicitly rather than fail with that upstream exception. |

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
