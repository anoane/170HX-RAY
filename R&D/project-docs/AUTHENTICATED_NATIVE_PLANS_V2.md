<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Authenticated typed native plans — v2

Native-plan v2 closes a representation gap in v1 without changing v1 bytes or
semantics. Version 1 remains the reviewed blank-row-FF contract used by the v1
offline capsule bridge. Version 2 represents exactly one typed storage plane in
one epoch and now has its own separately domain-separated offline capsule
bridge. Neither path has a hardware transport or can authorize a pulse, MMIO
write, VBIOS flash, or volatile override.

The implementation is in `xray_native_plan_v2.py`; the offline frontend is
`tools/170hx_native_plan_v2.py`. Authenticated typed capsule compilation and
inspection are in `xray_sealed_capsule_v2.py` and
`tools/170hx_sealed_capsule_v2.py`; their exact boundary is documented in
`SEALED_CAPSULE_BRIDGE_V2.md`.

## Tagged transaction kinds

| Kind | Grammar | Enforced boundary |
|---|---|---|
| `ff-append` | `xray-blank-row-ff-append-v1` | Dynamic complete-image frontier, exact blank rows, named hard reserves, optional inert-then-arm representation |
| `fpf-columns` | `xray-typed-fpf-columns-v1` | Named field/action only; primary, redundant and typed adjacent columns are expanded by policy; exact RCHK closure and RIR-collision refusal |
| `iff-prefix` | `xray-typed-iff-prefix-v1` | Exact physical/live descriptor, complete suffix digest, blank prefix and hard gap reserve |
| `iff-retarget` | `xray-typed-iff-retarget-v1` | Exact named source and monotonic target pair; no row allocation |
| `iff-empty-initialize` | `xray-typed-iff-replacement-v1` | Empty physical stream only; existing active IFF or protected FF state refuses |
| `sw-iff-sandbox` | `xray-volatile-sw-iff-sandbox-v1` | Exact save/apply/readback/restore transcript with three distinct observations; permanent MAIN/RIR must remain unchanged |
| `rir-review-only` | `xray-rir-review-only-v1` | Representable proposal only; maximum stage is `representable`, with no allocator or execution surface |
| `vbios-migration` | `xray-vbios-migration-review-v1` | Separate pre/post SPI digest and size plus signature-evidence, board, policy and external-recovery digest bindings; MAIN/RIR must remain unchanged |

The tag and grammar occur in both `intent` and `transaction`. They must agree.
Every transaction has an exact key set. A VBIOS migration therefore cannot be
renamed as FF, an IFF command cannot be smuggled through a column action, and a
raw coordinate cannot replace a named FPF/IFF policy.

## Complete-state and replay binding

Every plan contains all 512 MAIN words and all eight RIR words before and
after the proposed transaction. Packed-u32le SHA-256 and MAIN IDV2 values are
recomputed. The tagged transaction is independently replayed through
`xray_storage_planes.py`, and the canonical JSON projection of the full typed
result is bound by `proofs.transaction_result_sha256`.

For irreversible MAIN kinds, every changed bit must be a strict zero-to-one
addition. Non-RIR transactions cannot mutate RIR. SW-IFF and VBIOS cannot
mutate either permanent plane. RIR changes are accepted only as review-only
material and never become `plannable`.

The target also binds the exact PCI/card/board identity, complete capture
digests and time, helper identity, toolchain hashes, adapter/firmware/VRM and
waveform profiles, programming qualification references, route, epoch, prior
cold receipt, expiry and expected post identity. Every later epoch needs a new
plan and new approvals.

## Approval and trust model

V2 approvals have v2-only schemas and the domain separator:

```text
170HX-XRAY\0NATIVE-PLAN-APPROVAL\0V2\0
```

One author and one independent reviewer sign detached Ed25519 statements with
different keys and principals. The verifier checks the independently supplied
trust-root pin, root/keyset validity, epoch rollback, key validity and
revocation, exact trusted policy, plan hash/size/schema, campaign, epoch and
transaction kind. V1 statements, signatures and domains cannot cross into v2.
Private keys are never accepted by the CLI.

Six verdicts remain distinct:

1. cryptographic validity;
2. semantic correctness and typed complete-image replay;
3. independent approval;
4. offline policy authorization;
5. exact-current execution eligibility;
6. physical validation.

The first four may pass. The last two always fail, and
`execution_authorized` is always `false`. A valid signature authenticates the
reviewed bytes; it does not prove the plan is correct for a live card, that a
glitch is still held, that the programming source is safe, or that the feature
works after cold boot.

## Offline commands

```sh
python3 tools/170hx_native_plan_v2.py build \
  --input reviewed-draft.json --output plan.v2.json

python3 tools/170hx_native_plan_v2.py inspect \
  --plan plan.v2.json --output plan.v2.inspection.json

python3 tools/170hx_native_plan_v2.py request-approval \
  --plan plan.v2.json --role author --principal-id alice \
  --key-id ed25519-spki-sha256:<author-spki-sha256> \
  --signed-at-utc 2026-12-02T12:00:00+00:00 \
  --approval-expires-utc 2026-12-03T12:00:00+00:00 \
  --review-evidence review-bundle.tar --output author.v2.statement.json

python3 tools/170hx_native_plan_v2.py emit-signing-preimage \
  --statement author.v2.statement.json --output author.v2.preimage.bin

# Sign the preimage offline or in an HSM; import only the raw 64-byte signature.
python3 tools/170hx_native_plan_v2.py assemble-approval \
  --statement author.v2.statement.json --signature author.v2.signature.bin \
  --output author.v2.approval.json

python3 tools/170hx_native_plan_v2.py verify \
  --plan plan.v2.json \
  --approval author.v2.approval.json \
  --approval reviewer.v2.approval.json \
  --trust-root trust-root.json \
  --trusted-root-sha256 <out-of-band-pin> \
  --trust-keyset trust-keyset.json --minimum-seen-epoch 7 \
  --output plan.v2.verification.json
```

## Deliberate remaining gates

- The v1 bridge does not consume v2. The separate hardware-inert v2 bridge can
  compile and replay the typed intent in the shared 13-section outer envelope,
  but the kernel still has no v2 semantic/signature/trust parser or consumer.
- V2 expresses typed intent but does not provide a kernel PCI owner, durable
  journal, trustworthy live time, source-low watchdog, waveform adapter or
  programming command.
- Current FPF and IFF allowlists remain evidence-scoped. A signed plan cannot
  promote an unknown coordinate or an unproved adjacent-column meaning.
- RIR polarity, precedence, exhaustion, programming and recovery remain
  physically unproved and structurally non-plannable.
- VBIOS bytes and a supplied signature-evidence bundle are content-bound by
  digest/size and capture artifacts. V2 does not parse the ROM or independently
  verify its vendor signature merely because a `signature_bundle_sha256` is
  present. A verified signed-image policy, board-qualified flash engine and
  external SPI recovery exercise remain open.
  The typed transaction intentionally treats digest and size—not a mutable
  pathname—as authoritative. The surrounding epoch-route v2 audit schema also
  binds the reviewed local basename. For the 80-GiB route that basename is
  `A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom`, with SHA-256
  `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`
  and size 1,048,576 bytes.
- SW-IFF validates a supplied transcript. It does not perform or prove the
  device operations that generated the observations.
- No feature becomes execution-eligible or physically validated without the
  exact live/electrical/cold/reproduction evidence defined elsewhere.
