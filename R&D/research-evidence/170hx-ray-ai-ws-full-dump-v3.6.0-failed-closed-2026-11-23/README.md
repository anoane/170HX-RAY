# Preserved 170HX-RAY 3.6.0 failed-closed full-dump attempt

This is retained negative evidence from the first exact-current all-safe run on
2026-11-23. Do not use it as the controlling capture; the successful successor
is [`../170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/`](../170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/).

The Level-2 all-safe sweep completed on all four unbound `20c2` cards, but six
optional graphics-runtime offsets consistently returned the GA100 availability
sentinel `0xbadf1201`. Their catalog policy still said `badf=error`, so the
ordinary sweep was marked incoherent and the independent MAIN/RIR transaction
gate refused before issuing a controller command. The bundle therefore reports
`PARTIAL`, zero controller commands, zero operational writes and zero OTP
commands.

This refusal was safe and exposed a real classification bug. Version 3.6.1
changes only those six catalog entries to `badf=availability`, retains hard
failure for unexpected BADF at required/controller registers, and adds an
offline regression. The exact 3.6.1 live rerun then completed MAIN/RIR on all
four cards.

| Artifact | SHA-256 |
|---|---|
| failed bundle `index.json` | `df2856e917a2dea5702490eba836166b550fa14fb072988d305cd7a023d69d18` |
| failed bundle `SHA256SUMS` | `b61c06341c784e41fcf9cea42922ac2997ab49301979c893aad1b4b98e452521` |
| 3.6.0 userspace source | `2ac5f81264262ced0ce68e81d675c57c2bf5139f91e7c52f5fb1c7c7182c26ae` |
| 3.6.0 helper source | `8eec677b970fb415a518036c0a3a6a4b01a60682ae3da001422f242c6c35bfe3` |
| remotely built 3.6.0 module | `7adf023f5fa56cbd58187889b8b48c769006c3bdb55a6c7d6a77eb2d5b511ca3` |

Preserving this partial bundle demonstrates the fail-closed behavior and makes
the live-discovered correction auditable instead of silently replacing the
failed attempt.
