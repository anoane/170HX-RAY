<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1: original GA100DMP/GA100PLN source and v1 identity gap

This is a bounded **negative source audit**, not a claim that the author lacks
the files. No device or write-capable tool was accessed.

## Reproducible public-source check

The current [console commit `5575e2d`](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c)
(December 6, 2026) still has a lazy `import ga100_dump as dump` in its
[`load_binary_dump()`](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L1533-L1535).
The checked current Git tree and its accessible Git history have no
`ga100_dump.py`, GA100DMP/GA100PLN binary, or matching public key. From that
checkout's `host/` directory, `importlib.util.find_spec('ga100_dump')`
returned `None`. Consequently, this public console source cannot itself
rerun its native binary-dump import path. This says nothing about the
author's private collector or other unsearched holdings.

The retained historical
[`60-gpu2-burn-truth.md`](https://github.com/portz3r0/pico-ga100vfi-console/blob/e9e9a33c8b3515563959f7239a0df2a1a3b6eef3/evidence/60-gpu2-burn-truth.md)
(local retained SHA-256
`83127ec1d00e7f66103c3ebeeac3964a71da5652bc7210bc98ee680497e6c44e`)
reports that v1 `IDV1` included RIR, citing unavailable collector source
lines 70–77. It does **not** quote the actual v1 domain, byte ordering,
length framing or input concatenation. No complete v1 native capture is
retained for an independent known-answer check. `IDV1` therefore remains
structurally parsed but algorithmically unverified; deriving a formula from
the v2 domain name would be an unsupported guess.

## Expanded local search boundary

The [earlier corpus audit](ga100-native-corpus-audit-2026-12-10.md) covered
the workspace's standalone files and archive members. This follow-up also
checked 45 user-attachment cache files by filename and first-eight-byte
magic, the current/historical console Git path history, targeted root ZIP and
TAR.GZ member names for the collector, burner, plan key and native binary
extensions, and temporary-source filename candidates. No original collector,
plan key or native binary pair appeared. The original signed artifact remains
an external evidence dependency, not an item to synthesize or infer from
decoded prose.

XRAY's current behavior is appropriate for this evidence: it imports v1 RIR
passes and checks `IDV1` length, but does not claim that v1 digest verified;
its DMP-to-PLN binding refuses a v1 card without independently verified
`IDV2`. The acceptance gate remains the original source or an independently
checkable v1 known-answer pair, plus the correction-author DMP/PLN/public-key
bytes and same-die provenance. A valid plan signature would establish only
byte provenance, not correctness or permission to write.
