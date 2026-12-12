<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# SM health result coverage gate — 2026-12-12

## Sources and scope

- [tehroot `smcheck.py`, Git revision `815d9e8`](https://gist.github.com/tehroot/f6adc6c23f196fefc4e963c77cb02a2c/815d9e8ad5de28d8a3297a812d1fb4dc55b7b64d), SHA-256 `874a224bbb4da4ff4c1d06632dd42049bdfb221e91f86161d692e6b00a63fca4`.
- [tehroot `smstress.py`, Git revision `de65553`](https://gist.github.com/tehroot/c638ac43da5528c32326e84b0d60f4fd/de65553fbcc83de2bb44ee4f613bfe74bf9cefdc), SHA-256 `a1050e4790d32d278dc54b79fdd55b5d94d6b18e5e2f739617288e047e9f46d1`.
- XRAY's opt-in runner executes only a hash-pinned private copy under one full GPU UUID. The gists do not declare a reusable license, so their source is external.

The arithmetic checker reports a CPU-anchor gate and a per-SM coverage summary before its final `RESULT PASS` line. The final line alone contains an SM count, launch count and aggregate wrong-word count. It does not carry the full coverage result. XRAY previously checked the reported roster edges and aggregate counts, but accepted a synthetic `RESULT PASS` with a missing or failed CPU gate, missing coverage line, zero checked blocks on one SM, or a nonempty `never reached` list.

## Change

`diagnostics/sm_health.py` now requires exactly one passing CPU-anchor gate and exactly one per-SM coverage line. The minimum checked blocks must be positive, the maximum cannot be smaller than the minimum, and `never reached` must be the empty list. The accepted report records the minimum and maximum. Missing, malformed or contradictory lines yield `incomplete`, even with exit code zero.

This is an output-consistency gate. It cannot authenticate the GPU, the execution of the external script, the physical provenance of printed text, or a full per-suite SM-ID roster. The script prints only the first and last four IDs in its arithmetic suite. The independent scheduling probe checks its own full roster, but a matching count and edge IDs cannot prove the middle IDs matched during the arithmetic suite. Its CPU-anchor gate also reports aggregate anchor results, not a separate CPU reference check for every individual SM on every anchor. A displayed PASS therefore remains `pass-observed`, not proof that hidden or newly enabled SMs are healthy.

The FP32 and F16 MMA suites are the only ones the pinned `smcheck.py` header reports as live GA100 validated. First hardware disagreements in the other suites require independent checker-versus-card diagnosis. The stress script measures scheduling/completion, not arithmetic correctness. Neither script supplies a per-SM mask decision or validates a fuse target.

## Verification

`python3 -m unittest -q tests.test_sm_health`: 12 tests passed. The added matrix checks a valid positive trace, failed or missing gate, absent coverage, nonempty `never reached`, zero minimum and inverted range. `ruff check diagnostics/sm_health.py tests/test_sm_health.py`, `ruff format --check` and `git diff --check` passed after formatting. No live GA100 test was run in this audit.
