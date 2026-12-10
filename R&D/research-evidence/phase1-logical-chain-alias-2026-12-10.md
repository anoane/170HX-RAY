<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: decoded-chain aliases can hide a contradictory claim

**Date:** 2026-12-10. **Scope:** offline CMPGlitch/ga100-ff-tools dump
compatibility. No GPU, fuse controller or write-capable operation was used.

## Reproduced false acceptance

The shared [`parse_cmpglitch_dump`](../../xray_format_ir.py) importer accepts
numeric chain and block keys in decimal or `0x` notation. Before this
correction, it normalized both spellings to the same `(chain, block)` tuple
and assigned them into one dictionary without checking for a prior entry.
That exact assignment appears at [public parent commit `50ce86c`, lines
526–540](https://github.com/anoane/170HX-RAY/blob/50ce86c45336d621606197014288c0807b436e8a/xray_format_ir.py#L526-L540).
Consequently, a decoded `chains` object with contradictory logical aliases
could overwrite the first claim with the second, match the physical FF
replay, and receive `B3` decoded-state credit. For example:

```json
{"chains":{"0x1":{"7":"0x0000"},"1":{"7":"0x1234"}}}
```

On the retained synthetic full-row test image, the true replayed C1/B7
value is `0x1234`. The old importer awarded `('B1', 'B2', 'B3')` to the
contradictory object above. It did the same for two block keys `"0x7"` and
`"7"` under chain `"1"`. This was a false decoded-claim equivalence, even
though the raw row vector itself was unchanged. Ordinary JSON duplicate-key
rejection does not catch these spellings because they are distinct strings.

## Correction and boundary

The importer now rejects a repeated **normalized chain** and a repeated
**normalized chain/block** before assignment. It rejects identical aliases
too: they introduce two source claims for one logical coordinate and are
unnecessary to preserve a native producer's numeric state. Canonical
single-key input still retains exact B0 bytes and earns `B3` after row replay.
The [three focused regressions](../../tests/test_phase1_chain_alias_boundary.py)
cover conflicting chain aliases in both shared producer modes, conflicting
block aliases, identical aliases and a canonical control. On Python 3.15,
the focused tests plus existing format suite passed 34/34; Python 3.9 passed
the three new tests. The change does not add a fuse coordinate or alter any
plan target.

| Claim | Confidence | Basis and limit |
|---|---:|---|
| The previous importer could award `B3` to contradictory aliases | 100% | Direct before-change reproduction with complete synthetic rows and the exact prior branch. |
| The corrected shared importer refuses those aliases while preserving the canonical case | 99% | Focused tests cover decimal/hex chain and block aliases in current code; untested future producer grammars remain outside scope. |
| A physical feature or irreversible operation is validated | 0% | Only read-only container and decoded-state semantics were examined. |

This finding is an XRAY parser trust-boundary correction. It does not assert
that any named upstream generator has emitted aliased keys in practice.
