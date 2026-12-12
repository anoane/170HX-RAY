<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1 CMPGlitch native mode boundary, 12 December 2026

The retained xPatrik/CMPGlitch `tools/ff_derive.py` has SHA-256
`b564a55e00c6ad5662cd87855548886e0415f4323b1f2cbe3770e43b37ef9dc7`.
Its reviewed producer branches emit only `mode=noop` and `mode=unlock`.
XRAY's earlier importer accepted an invented mode string, or a `noop` with
multiple records or a different chain/block, and could award `B4` when a
caller supplied a matching constructed post image. That was a false claim of
native-format compatibility even though it never granted write authority.

The importer now refuses unsupported modes and requires native `noop` to
contain exactly one Chain-1 Block-7 record. The source-specific check runs
after existing physical replay checks so a malformed row still reports its
older physical error first. A marked exact-source regression invokes the
retained producer on a synthetic complete 512-row baseline, exercises its
`noop` and `unlock` branches, and confirms byte-preserving import and the
same constructed 512-row post images. Two negative cases cover the invented
mode and invalid `noop` shapes. Forty-two focused format tests passed; the
20-test source-native provenance gate passed with zero skips and a complete
marker registry.

The native differential covers these two bounded synthetic branches. It
does not validate the full unlock-policy choice, defect map, live FF/IFF
boundary, cold card behavior, feature effects or any irreversible operation.
