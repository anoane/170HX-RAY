<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Bounded CMP/A100 HULK identity comparison (12 December 2026)

This is a static comparison of two retained, decrypted public-debug-key HULK
secure slices. The CMP slice has SHA-256
`f082231558f5515d860f0a1aa8a0aa7da35c9369599d1067a47c0e2013af8004`;
the A100 comparison slice has SHA-256
`c4d9a2f23a50ec41ffc57f65dce564c9cc906d562260f2b1cc5a0d2682385934`.
Offsets below are image offsets. No production-signed runtime trace binds either
slice to a particular owner's card or establishes that a path was executed.

| Observation | CMP offsets | A100 offsets | Confidence in instruction/dataflow reading |
|---|---|---|---:|
| Read live `DEVIDA` (`0x8204d8`) and `DEVIDB` (`0x82056c`) | `0x13b0`, `0x13bd` | `0x13d4`, `0x13e1` | 99% |
| Compare a parsed 16-bit identity entry with hardcoded `0x20b0` and `0x20f0` | `0x1410`, `0x1415` | `0x143f`, `0x1444` | 99% |
| Compare the entry with live A or live B | `0x1446`, `0x144b` | `0x1475`, `0x147a` | 99% |
| Load the first word of a pointer-selected input header and compare with `0x22` | pointer `0x2136–0x213b`; comparison `0x141a–0x1442` | pointer `0x218a–0x21a0`; comparison `0x1471` | 95% for this dataflow |
| Accept first header word within `0x20–0x23` | `0x2155–0x2160` | `0x21c5–0x21f3` | 95% |

The A100 slice also checks the header's next word against `0x2c` near
`0x21c0` and has a copied-entry-field-equals-4 branch near `0x142a`. The
significance of these discriminators is unknown. A call on a nonmatching
path targets bytes that overlap a linearly decoded instruction in both
slices. Without resolving that control flow, a name such as “revocation
checker” or a specific return policy would be conjecture.

**Narrow result:** `DEVIDB` participates in an identity-entry comparison in
both retained slices. This is stronger than treating B as an unused shadow
register. It does not show that changing B alone is necessary or sufficient
for PCIe A100 identity, that B is exclusive to SR-IOV/vGPU, or that a
particular A/B pair is safe to fuse. Static code also cannot establish the
order of OTP programming, the post-cold policy outcome, or feature function.
