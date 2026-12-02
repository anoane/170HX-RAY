<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Typed native-plan v2 sealed-capsule bridge

> **Offline review artifact only.** This bridge cannot access a GPU, MMIO,
> GPIO, a glitch controller, a VBIOS device, or the kernel XRAY device. It has
> no execute or signing command. Every result keeps
> `execution_eligibility=FAIL`, `execution_authorized=false`, physical
> validation failed, and `hardware_access_performed=false`.

`xray_sealed_capsule_v2.py` and `tools/170hx_sealed_capsule_v2.py` are separate
from the revision-1 bridge. Nothing in `xray_sealed_capsule.py` or its payload
contract changes. This separation prevents a native-plan-v2 approval from
being interpreted in the v1 signature domain or a v1 FF-only capsule from
silently acquiring v2 semantics.

## Authentication order

Compilation performs the native-plan-v2 trust evaluation before emitting a
capsule:

1. require exactly one Ed25519 author approval and one Ed25519 independent
   reviewer approval;
2. verify both v2-domain-separated statements over the exact canonical plan;
3. require distinct keys and principals;
4. compare the trust root to the independently supplied SHA-256 pin;
5. verify the root-pinned keyset, validity intervals, policy, revocations, and
   the caller's rollback floor (`--minimum-seen-epoch`);
6. replay the exact tagged transaction against complete MAIN and RIR images;
7. require policy authorization PASS while requiring execution eligibility and
   physical validation to remain FAIL.

Authenticated inspection repeats those checks from the detached approvals,
root, keyset, and independent root pin. The capsule stores their hashes and
historical compilation verdicts, not authority to trust them. Consequently,
`replay-structural` deliberately reports `policy_authorization=NOT_REVERIFIED`.
A valid signature authenticates reviewed intent; it never establishes silicon
correctness, electrical safety, or permission to perform an irreversible act.

## Typed profiles and refusal rules

The compiler supports these native-plan-v2 tagged grammars without flattening
them into generic row writes:

| Native transaction | Capsule class | Storage meaning |
|---|---|---|
| `ff-append` | `otp-main-typed-review-only` | blank-row FF append, including the signed inert-then-arm policy |
| `fpf-columns` | `otp-main-typed-review-only` | typed FPF primary/redundant/adjacent column actions |
| `iff-prefix` | `otp-main-typed-review-only` | collision-checked IFF prefix allocation with signed suffix and reserves |
| `iff-retarget` | `otp-main-typed-review-only` | allowlisted exact IFF retarget transition |
| `iff-empty-initialize` | `otp-main-typed-review-only` | empty-window IFF initialization with signed reserves |
| `sw-iff-sandbox` | `volatile-sw-iff-sandbox-review-only` | ordered save/apply/readback/restore transcript; permanent images must not change |
| `vbios-migration` | `vbios-migration-review-only` | separate digest-, board-, signature-, policy-, and recovery-bound migration |

`rir-review-only` is unconditionally refused for capsule compilation. RIR
polarity, precedence, recovery, and physical qualification remain unproven;
the bridge cannot turn a review proposal into an execution-shaped artifact.

## All thirteen sections

Every capsule contains the same thirteen outer section numbers in canonical
order. The v2 payload schemas are distinct from v1, and the inspector
reconstructs the exact canonical native plan from them before replay:

1. target, exact card/helper/campaign/epoch/validity/intent and capsule class;
2. complete 512-word MAIN pre-image (`u32le`);
3. complete 512-word MAIN post-image (`u32le`);
4. complete eight-word RIR pre-image (`u32le`);
5. complete eight-word RIR post-image (`u32le`);
6. complete-image, transaction, descriptor/suffix, RCHK and masked conditions;
7. for FPF, the exact nonempty complete primary/redundant/adjacent RCHK set;
   for other grammars, an explicit empty not-applicable value—never guessed
   coordinates;
8. the exact tagged transaction, operation grammar, plane tag, and typed replay
   proof hashes;
9. exact expected post-state, masked conditions, identity, cold-rebase and
   functional-validation requirements;
10. exact tool/helper and capture artifact bindings;
11. exact campaign, adapter, firmware, VRM, waveform, telemetry, programming
    profile and electrical-qualification bindings;
12. exact policy, approval-document identities and hashes, trust root/keyset,
    rollback floor, and separated verdicts;
13. deterministic dependency-chained typed review groups, each explicitly
    unauthorized and ineligible.

The groups preserve signed typed items: FF intents remain FF intents, FPF
actions remain FPF actions, IFF intents retain their own grammar, SW-IFF keeps
its four transcript phases, and VBIOS remains a migration object. They contain
no generic MMIO/fuse writer and make no claim about intermediate physical
states. The complete pre/post images and typed planner replay remain the source
of semantic truth.

The inspector rejects extra or missing keys, noncanonical JSON, malformed
sections, cross-plane/tag substitution, incomplete FPF RCHK, changed IFF
suffix/baseline bindings, changed policy, broken group dependencies, source
plan hash/size drift, and v1/v2 signature-domain substitution.

## Offline commands

Compile only after obtaining the two detached v2 approvals:

```bash
python3 tools/170hx_sealed_capsule_v2.py compile \
  --plan typed-plan-v2.json \
  --approval author-v2.approval.json \
  --approval independent-reviewer-v2.approval.json \
  --trust-root trust-root.json \
  --trust-keyset trust-keyset.json \
  --trusted-root-sha256 "$INDEPENDENT_ROOT_PIN" \
  --minimum-seen-epoch 7 \
  --output typed-plan-v2.xrayotp \
  --report typed-plan-v2.xrayotp.report.json
```

Strictly replay and reverify the detached trust material:

```bash
python3 tools/170hx_sealed_capsule_v2.py inspect \
  --capsule typed-plan-v2.xrayotp \
  --approval author-v2.approval.json \
  --approval independent-reviewer-v2.approval.json \
  --trust-root trust-root.json \
  --trust-keyset trust-keyset.json \
  --trusted-root-sha256 "$INDEPENDENT_ROOT_PIN" \
  --minimum-seen-epoch 7 \
  --output typed-plan-v2.xrayotp.inspection.json
```

Structural replay is useful for untrusted triage, but intentionally does not
reauthorize the plan:

```bash
python3 tools/170hx_sealed_capsule_v2.py replay-structural \
  --capsule typed-plan-v2.xrayotp \
  --now 2026-12-02T12:00:00+00:00 \
  --output typed-plan-v2.xrayotp.structural.json
```

The root pin must arrive through an independent channel. The private author and
reviewer keys remain offline or HSM-held and are never arguments to this tool.

## Exact kernel boundary

The existing kernel outer ABI **can structurally carry** this v2 payload. The
bridge intentionally reuses `XRAYOTP1`, the 144-byte header, the 56-byte
directory entry, the same 13 mandatory type numbers, half-open validity, and
the 16 MiB limit. The payloads are opaque byte ranges at this layer. The
standalone `xray_otp_validate_capsule_bytes()` code can check directory bounds,
ordering, all section SHA-256 values, the authorization-section digest, and
the whole-capsule digest without knowing whether the inner profile is v1 or
v2.

That structural compatibility is **not kernel support for v2 semantics**:

- the current contract device admits fully sealed bytes only to
  `CAPSULE_LOADED`: it checks exact sizes, caller hashes, all outer section
  hashes and the whole-capsule digest. Preflight, execute, recovery and
  attestation return `-EOPNOTSUPP`;
- the kernel does not parse canonical JSON or distinguish the v1 and v2 inner
  schemas/profile;
- it does not reconstruct or replay complete MAIN/RIR, FF, FPF, IFF, SW-IFF,
  RIR or VBIOS semantics;
- it does not verify Ed25519 approval statements, their v2 domain, trust-root
  pinning, key rotation/revocation, rollback floors, or trustworthy signing
  time;
- it does not verify the complete FPF RCHK set, IFF suffix/baseline collision
  rules, commit-group dependency semantics, or policy/tool/waveform/target
  cross-bindings;
- it has no kernel-owned device lifecycle, durable journal, typed physical
  executor, electrical interlock, command transport, or hardware backend.

The current kernel contract therefore sets no cryptographic, semantic,
authorization, execution, or physical verdict bits based on a v2 capsule.
Future kernel support needs an explicit inner-profile discriminator and all
semantic/signature parsers above; accepting the outer hashes alone would be a
security defect.

## Tests

`tests/test_sealed_capsule_v2.py` covers every supported typed profile, all 13
sections and complete images, authenticated and structural inspection, RIR
refusal, FPF adjacent-column omission, plane/tag smuggling, IFF suffix and
baseline drift, policy drift, malformed sections, v1/v2 signature-domain
confusion, root-pin failure, revocation, rollback, trust-material substitution,
CLI behavior, and v1 inspector separation.
