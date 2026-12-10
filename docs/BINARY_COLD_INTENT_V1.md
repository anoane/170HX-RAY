<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# XRAYCIB1: complete binary cold-intent candidate

`xray_cold_intent_binary_v1.py` is an **offline reference codec and signature verifier**. It is a candidate wire contract for a future separately reviewed kernel trust consumer. For v3 intents accepted by its explicit size and type bounds, it carries every cold-intent field and has its own Ed25519 signature domain. No XRAY kernel module consumes it, and a successful offline verdict does not permit a glitch, OTP pulse, volatile write, or VBIOS flash.

The [hardware-inert C parser foundation](CIB1_C_PARSER_FOUNDATION.md) checks
the wire grammar, reconstructed canonical source-intent digest and bounded
typed MAIN-image transitions. It now independently checks complete typed
storage-result digests for FF, FPF and all three IFF grammars. Full v3 policy,
proof and identity semantic parity remains open; the parser is unlinked and
provides no trust verdict.
A separate host-only C model checks the exact detached approval bytes and
two Ed25519 signatures. A later
[host-only composition](../R&D/research-evidence/phase2-host-integrated-admission-2026-12-10.md)
joins it to the CIB1 parser and a strict root/keyset parser, deriving approval
expectations from parsed binary bytes and parsed keyset facts. The caller
still supplies root pin, clock, rollback floor and callbacks; there is no
trusted physical card capture or OTP-module link.

The older `XRAYCIF0` fixed core remains a review fixture. An `XRAYCIB1` payload embeds the exact 4608-byte `XRAYCIF0` image core, then carries a canonical typed binary map of every v3 cold-intent field. The latter includes the typed FF, FPF, or IFF transaction, allocator/reserve policy, complete MAIN and RIR pre/post images, expected post-state, exact PCI/card/physical-path identity, cold capture and boot/power-cycle bindings, tool/helper hashes, waveform and programming profiles, validity, and approval policy. The decoder independently reconstructs canonical JSON, runs the v3 typed replay validator, regenerates the core, and requires byte equality. The source JSON's v3 approval is never accepted as a binary approval.

## Wire grammar

All integers are little-endian unless specified. The 56-byte header is `<8sHHIII32s>`:

| Offset | Field | Constraint |
|---:|---|---|
| 0 | magic | `XRAYCIB1` |
| 8 | version `u16` | `1` |
| 10 | flags `u16` | zero |
| 12 | total length `u32` | exact byte length, at most 1 MiB |
| 16 | core length `u32` | exactly 4608 |
| 20 | document length `u32` | remaining exact payload length |
| 24 | payload SHA-256 | hash of core and document, excluding header |
| 56 | fixed core | exact `XRAYCIF0` v0 encoding |
| 4664 | typed document | exactly one root map, no trailing bytes |

The typed document is recursively encoded with these tags:

| Tag | Encoding | Meaning |
|---:|---|---|
| `00` | tag | null |
| `01` | tag | false |
| `02` | tag | true |
| `03` | tag + `u64` | integer from 0 through `2^63-1` |
| `04` | tag + `u32` byte length + UTF-8 bytes | string, at most 4096 bytes |
| `05` | tag + `u16` count + values | array, at most 2048 entries |
| `06` | tag + `u16` count + (`u8` key length + ASCII key + value) entries | map, at most 64 entries |

Map keys are nonempty, at most 64 bytes, and must be strictly increasing in ASCII byte order. Unknown tags, duplicate keys, invalid UTF-8, embedded NUL in any string, floats, negative or oversized integers, trailing bytes, nesting above 20, and more than 50,000 nodes are rejected. The complete binary artifact is capped at 1 MiB. The source v3 JSON must be canonical. The two fixed-core validity bounds must resolve to whole UTC seconds; creation and capture instants may retain fractional microseconds. These bounds are part of version 1 and must not silently change.

Creation, capture and validity timestamps are UTC instants at or after
`1970-01-01T00:00:00Z`, because the fixed core uses unsigned epoch seconds.
Python v3 and the unlinked C parser now share this boundary and the
whole-second validity rule, including for textual timezone offsets that
resolve to an earlier UTC instant. The
[bounded differential](../R&D/research-evidence/phase2-cib1-utc-epoch-parity-2026-12-10.md)
does not establish complete v3/C semantic parity or trusted clock input.

The typed map uses the exact v3 schema and its validators; `transaction.kind` and `transaction.grammar` select only the approved MAIN OTP grammars: blank-row FF append, typed FPF column action, and typed IFF prefix, empty initialization, or retarget. The decoder rejects RIR mutation and any disagreement between typed replay, complete images, their hashes/IDV2s, and the fixed core. This validates *representation and replay*, not the claimed physical polarity, safety, or outcome of a fuse operation.

## Detached two-role approval

The detached approval is canonical JSON with schema `170hx-xray-detached-binary-cold-intent-approval-v1`. Its statement is `170hx-xray-binary-cold-intent-approval-statement-v1`. The Ed25519 signing preimage is:

```text
"170HX-XRAY\0BINARY-COLD-INTENT-APPROVAL\0V1\0"
  || big-endian-u64(length(canonical_statement_json))
  || canonical_statement_json
```

This domain differs from the native-plan and v3 JSON cold-intent domains. The statement binds the exact binary SHA-256 and length, embedded source-intent SHA-256, campaign/epoch/transaction, policy ID/hash/minimum trust epoch, principal/key/role, bounded approval validity, and nonempty review evidence. The verifier requires one `author` and one `independent-reviewer` signature from distinct trusted keys and principals. It checks a caller-supplied pinned root hash, root/keyset relationship, policy, keyset epoch floor, validity periods, revocations, and signatures. The module **does not sign** or hold private keys.

Approval documents and trust roots are capped at 64 KiB, keysets at 1 MiB, review-evidence arrays at 64 entries, and approval text fields at 256 UTF-8 bytes without embedded NUL. These bounds are parser limits, not evidence that the trust documents were generated or stored by an independent trusted service.

The verifier's result deliberately sets `trusted_identity_verified`, `persistent_rollback_floor_verified`, `trusted_execution_time_verified`, `cold_capture_bytes_verified`, `execution_eligible`, `physically_validated`, and `execution_authorized` to `false`. Its time, root pin, and rollback floor are caller-supplied offline inputs. An executor would need its own immutable trust anchor, trusted time and monotonic rollback state, kernel-owned card identity and cold-capture bytes, exact live-state revalidation, journal/poison semantics, electrical qualification, and independent physical evidence. A valid signature is neither proof that the plan is correct nor authorization to run it.

## Offline usage

```sh
python3 tools/170hx_binary_cold_intent.py encode cold-intent-v3.json cold-intent.xraycib1
python3 tools/170hx_binary_cold_intent.py inspect cold-intent.xraycib1
python3 tools/170hx_binary_cold_intent.py verify cold-intent.xraycib1 \
  --approval author-approval.json --approval reviewer-approval.json \
  --root trust-root.json --keyset trust-keyset.json \
  --trusted-root-sha256 <independently-pinned-sha256> \
  --minimum-seen-epoch <independently-maintained-floor> \
  --now-utc <trusted-time-supplied-by-caller>
```

The CLI has no signer, no device path, and no MMIO or fuse command. `encode` refuses to overwrite an existing output file. Tests in `tests/test_cold_intent_binary_v1.py` cover FF/FPF/IFF round trips, exact vector stability, all-byte corruption, rehashed structural and cross-section mutations, signature domain separation, two-role approval, identity/profile/capture binding changes, rollback, time, and pin failures. These are synthetic offline tests; they are not physical qualification.
