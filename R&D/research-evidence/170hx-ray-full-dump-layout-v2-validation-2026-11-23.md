# 170HX-RAY layout-v2 full-dump validation — 2026-11-23

## Result

The retained layout-v2 bundles are the canonical full-dump evidence:

- `release-final-v2-bound-all-safe`: passive plus bound-driver Level 2,
  four `20c2` cards, 100 manifest entries;
- `release-final-v2-unbound-core`: passive, unbound Level 2 and Level 3,
  four `20c2` cards, 249 manifest entries.

Both bundles verify with the normal and sanitized implementations. They were
captured with the identity-hardened helper 3.4.1, whose frozen module SHA-256 is
`ce787f50fb347ff4971172e6b69e0d37f0173e90d7cecf62a65163df98ae8c2e`
and source SHA-256 is
`6a501eef2537b4f07fa87322e45547d80f27a726e8b5f7d1446f99a32ad5c3d2`.
That helper re-reads PCI configuration dword 0 and compares it with cached and
map-frozen identity at map, inventory and transaction boundaries.

## Accounting correction

The earlier layout-v1 bundle embedded the correct Level-3 capture counters but
its top-level index inherited zero counters. Layout v2 fixes and tests this
provenance bug. The unbound bundle now reports, and its verifier independently
recomputes:

| Counter | Exact value |
|---|---:|
| Live observation passes | 3 |
| Controller `CMD_READ` writes issued | 4,160 |
| Completed controller data reads, lower bound | 4,160 |
| Operational observation-sequence MMIO writes | 8,336 |
| Programming writes | 0 |
| OTP program commands | 0 |

The 8,336 writes are the `FUSEADDR`, `FUSECTRL.CMD_READ`, and temporary
`DEBUGCTRL.RWL` operations needed for semantic reads. They are not OTP writes.
Every MAIN and RIR transaction records restored address/debug state, entry and
exit state equality, two coherent passes, and zero OTP commands. The verifier
rejects a layout-v2 bundle if observation counters, the aggregate, safety
summary, or completion summary disagree, even if a modified index is placed in
a newly self-consistent SHA-256 manifest.

## Actual-bundle format and planning oracle

`tools/tests/test_release_full_dump_bundle.py` validates the retained bundle,
not a synthetic fixture. Its SHA-256 is
`ac808577cfd3f5eeca1d2b5487c6dba15f93ce488051611c232dfa60bc00455b`.
Five tests pass and cover:

- both implementations verifying both bundle manifests and private modes;
- all 64 MAIN exports: four cards, two passes, eight output formats;
- all 32 RIR per-pass exports: four cards, two passes, four formats;
- independent little-endian binary, indexed-text, and JSONL parsing;
- re-import through both normal and sanitized parsers;
- exact equality with the corresponding native MAIN/RIR pass;
- all 48 planning-model instances: 12 specimens times four models;
- every plan remaining hash-consistent and non-executable;
- every apply artifact remaining a zero-write dry run; and
- every readiness artifact reporting no invoked backend and zero writes.

`ffcalc-json` and `xpatrik-json` intentionally contain only empirical rows
222–511 because those public shapes describe the shared FF/IFF region. This is
an explicit projection, not silent truncation. The other six MAIN formats
round-trip all 512 rows. Unsafe public-tool-shaped projections are emitted only
because this capture used the explicit `--include-unsafe-projections` gate; they
gain no planning or write authority.

## Frozen hashes

| Artifact | SHA-256 |
|---|---|
| Normal RAY source used for capture | `8c9c40f4766ea0d82093f8b51312952272a0fd8c6878aa4b0f5a90acce6d35ac` |
| Sanitized RAY source | `4b9326e50d47ff47c594ab3189c0d5b653d48a677d19b03b4d2f8404480153d0` |
| Bound `index.json` | `dbd65c89f3e1fcb9441ea204caa79985a865e8afe86b11a8b6e3bad6fa464b55` |
| Bound `SHA256SUMS` | `4558ab71982431bb313e1be3f4d7f9572e0c9619d341fcbc354c4131539a0c06` |
| Unbound `index.json` | `1f30cfb0b7d81935c61d9621116bfa09c675a46ee9cc63d5e5604f0565996643` |
| Unbound `SHA256SUMS` | `5f1fdfd57598a047b22602b84bbef904aa0db4a22ea36bfd02e6c1979b6634f2` |
| Unbound semantic capture | `81cb860a823b52fe04783b2e080a1e507b6eb9a205c0139d3a9968f60cacffd9` |
| Exact-current candidate artifact | `d2a163eed2f9f341ba97d19ba329ebe95850afc8b6b4d0c244169273b39f5f1f` |

These hashes prove retained-file self-consistency, not acquisition authenticity,
official GA100 descriptor authority, electrical fuse-programming safety, or
permission to execute an irreversible plan.
