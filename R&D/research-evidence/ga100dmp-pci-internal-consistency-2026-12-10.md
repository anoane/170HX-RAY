<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# GA100DMP PCI identity cross-check, 2026-12-10

## Evidence and defect

The retained GA100DMP format description at public console commit
`e9e9a33c8b3515563959f7239a0df2a1a3b6eef3`,
[`evidence/60-gpu2-burn-truth.md:40-64`](https://github.com/portz3r0/pico-ga100vfi-console/blob/e9e9a33c8b3515563959f7239a0df2a1a3b6eef3/evidence/60-gpu2-burn-truth.md#L40-L64),
says each CARD contains six PCI identity values copied from Linux sysfs and a
separate `PCIC` section holding 256 bytes of PCI config space. The previous
XRAY parser checked only the `PCIC` length and each frame digest. A fully
rehashed artifact could therefore claim `DEVI=0x20c2` while its included PCI
config bytes said `0x20b5`, then pass plan-input binding. This is a concrete
internal-identity acceptance gap. A frame digest proves only that the bytes
match the digest carried in the same artifact.

The offsets are defined by the [Linux v6.12 PCI register header](https://github.com/torvalds/linux/blob/v6.12/include/uapi/linux/pci_regs.h):

| DMP sysfs tag | Type-0 config offset | Width |
|---|---:|---:|
| `VEND` | `0x00` | 16 bits |
| `DEVI` | `0x02` | 16 bits |
| `REVI` | `0x08` | 8 bits |
| `CLAS` | `0x09–0x0b`, little endian | 24 bits |
| `SVID` | `0x2c` | 16 bits |
| `SDID` | `0x2e` | 16 bits |

The parser now requires an endpoint type-0 header (`PCIC[0x0e] & 0x7f == 0`)
and checks each of those six independently retained values. It rejects
malformed, out-of-range and implausibly long sysfs hex strings. The decoded
config identity and `pci_identity_consistent=true` are retained in both DMP
parse output and DMP-to-PLN binding output.

## Regression and limits

`tests/test_ga100_dmp_pci_consistency.py` uses an independent synthetic DMP
builder that recomputes every nested SHA-256 frame digest. Before the fix,
the six altered sysfs fields and altered config bytes were accepted. After the
fix, the matching case and plan binding pass; each of the six mismatches,
altered config device ID, bridge header, malformed hex and oversized text are
rejected. The five focused GA100 artifact test modules pass: 48 tests. Ruff
critical rules and formatting on the new test, Pylint errors-only, Bandit
high-severity scan, and `git diff --check` pass.

This check establishes **internal consistency only**. A malicious producer
could alter both copies and recompute all frame digests. It does not
authenticate the dump producer, the physical card, the BDF, the die, the
timestamp, the presence of a valid glitch state, or plan correctness. A PCI
state change between the producer's two reads could also cause refusal; the
safe response is a fresh, same-state capture. A valid plan signature remains
neither correctness evidence nor execution authority.

No correction-author DMP/PLN/key pair was present in the bounded local corpus
search recorded in [the native-corpus audit](ga100-native-corpus-audit-2026-12-10.md).
Synthetic parity therefore remains qualified, and native-byte differential
validation awaits the original artifacts.
