<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Preapproved cold intent and later held-state evidence — offline v3 slice

**Status: offline consistency only.** `xray_cold_intent_v3.py` does not open a
GPU, controller, PCI BAR, kernel device, serial port or programming source. It
does not sign with a private key. A caller can invent every byte of the held
artifact. Therefore even a fully consistent, correctly signed result has
`execution_eligible=false`, `physically_validated=false` and
`execution_authorized=false`. No current kernel path consumes this schema.

## Why a new schema is necessary

Native v1/v2 plans sign observed second-window data: a held-capture digest,
waveform telemetry digest, exact shot parameters and outcome. Their capture
bindings can also name the held artifact. None of those values exists when an
operator reviews the **post-restore cold baseline before the second glitch**.
Filling a signed v2 plan after approval changes its approved bytes. A dummy
digest would misstate an observation. V3 therefore signs only a cold intent
and separately checks later held evidence; v1/v2 approvals cannot cross its
signature domain.

## Signed cold intent

`170hx-xray-cold-intent-v3` preserves the typed native v2 intent, target,
toolchain, complete 512-word MAIN and eight-word RIR pre/post images,
transaction, deterministic replay proof, expected post state, campaign,
epoch, expiry and authorization policy. It replaces the observed v2 waveform
and capture fields with:

| Field | Signed meaning |
|---|---|
| `cold_capture_binding` | Declared post-restore cold capture digest and size; equals `target.state.capture_sha256` |
| `cold_context` | Baseline boot and physical power-cycle IDs |
| `glitch_constraints` | Exact adapter/firmware/board-VRM/waveform-profile digests and discrete named parameter ranges |
| `programming_binding` | Exact controller firmware, interlock, programming profile and electrical-qualification artifact digests |
| `runtime_requirements` | Exact expected held PCI tuple, capture age limit and mandatory DSOV0, CRC `0x55`, idle, link, D0, source-low, double-pass and same-boot checks |

The current profile requires the signed cold PCI device to be CMP `0x20c2`
and the held device to be `0x2080`, with matching BDF, revision, subsystem
IDs and PCI class. It requires nonempty GPU UUID, board serial, board ID,
board revision, VBIOS version and VBIOS/SPI image digests. It accepts only
the native v2 typed MAIN OTP grammars:
blank-row FF, named FPF and typed IFF. RIR remains review-only; SW-IFF belongs
to the **first reversible window**; VBIOS migration is a later route stage.
No v3 signature turns any of those planes into an electrically qualified
operation.

The module privately projects the signed core into the v2 semantic validator
using domain-separated *unobserved* placeholder digests, solely to reuse its
complete-image and typed replay checks. That projection is neither serialized
nor signed as a v2 plan. V3 also validates its own cold and future-state
constraints. This is a transitional implementation; a later shared semantic
core should remove the private projection while preserving v2 test vectors.

## Detached two-person approval

Author and independent reviewer sign separate canonical statements under:

```text
170HX-XRAY\0COLD-INTENT-APPROVAL\0V3\0
```

Each statement binds the exact canonical intent hash and size, schema,
campaign, epoch, typed transaction kind, policy, trust domain, role, principal,
key ID, validity and review-evidence digests. Verification requires distinct
roles, keys and principals; a pinned trust root, exact keyset and policy;
Ed25519 signatures; key validity and revocation; an explicitly supplied
minimum seen trust epoch; and a half-open validity window. Private signing
keys stay outside the GPU/glitch host. The current rollback floor and time
are caller-supplied, **not** persistent or trusted execution-time evidence.
`verify_approved_intent()` does not receive or hash the cold capture file:
it checks the signed digest declaration and typed MAIN/RIR images, while the
underlying capture bytes remain unverified. It reports
`offline_approval_consistency_verified=true` and
`cold_capture_bytes_verified=false`; it does not report policy authorization
for execution.

## Later held artifact and binder

`170hx-xray-held-attestation-v1` explicitly labels itself
`offline-supplied-untrusted`. Its exact canonical bytes bind the cold-intent
hash, campaign/route/epoch, session nonce, owner generation, device epoch,
boot/power-cycle IDs, physical path, full held PCI tuple, card/helper identity,
two complete MAIN passes, two complete RIR passes, controller observations,
adapter/firmware/VRM/profile, exact shot values and waveform artifact digest.

`bind_held_attestation()` first re-verifies both preexisting approvals. It then
requires the held capture to postdate both approvals and the cold capture, be
within the signed age limit, match the exact cold MAIN/RIR preimages twice,
meet the signed Goldilocks conditions, use shot values within the signed
discrete ranges, and hash-match caller-supplied raw waveform bytes. A
caller-supplied prior nonce list can reject a known duplicate; no durable
kernel replay store exists. The signed cold-intent bytes remain unchanged.
The hash check does not prove that the waveform bytes were generated by this
shot, card, session or epoch. An old trace can be replayed beside a fabricated
held artifact. Raw trace event binding and origin must be checked by the
future kernel/measurement path.

The parameter grammar binds names, integer units, bounds and a profile digest.
It **does not parse or electrically qualify the profile bytes**, calibrate
units, prove a rail dip, verify adapter replies, or establish that a report
came from the selected die. Those require exact-board measurement and a
kernel policy that understands each adapter and parameter.

## Offline API and CLI sequence

```python
intent_bytes = crypto.canonical_json_bytes(reviewed_cold_intent)
cold.load_cold_intent(intent_bytes)
author_statement = cold.make_approval_statement(intent_bytes, ...)
author_preimage = cold.approval_signing_preimage(author_statement)
# Sign externally or in an HSM, then assemble author and reviewer approvals.
approval = cold.assemble_detached_approval(author_statement, signature_bytes)
review = cold.verify_approved_intent(
    intent_bytes, [author_bytes, reviewer_bytes], root_bytes, keyset_bytes,
    independent_root_pin, minimum_seen_epoch=trusted_floor,
)
# Only after a later held capture exists:
offline = cold.bind_held_attestation(
    intent_bytes, [author_bytes, reviewer_bytes], root_bytes, keyset_bytes,
    independent_root_pin, held_bytes, raw_waveform_bytes,
    minimum_seen_epoch=trusted_floor,
)
```

The matching offline CLI is `tools/170hx_cold_intent_v3.py`. It exposes
`build`, `inspect`, `request-approval`, `emit-signing-preimage`,
`assemble-approval`, `verify` and `bind-held`. `request-approval` writes a
canonical statement. An external signer signs the emitted preimage and the
CLI accepts only the resulting raw 64-byte signature. It never loads private
keys. Each input must be a bounded regular file; output files are created
without overwriting an existing path. `--output -` emits canonical bytes to
standard output. `--minimum-seen-epoch` is required but remains a caller
claim. A `verify` or `bind-held` result is never live authority, and neither
result can be supplied to the current OTP kernel contract as authority.

For example, with independently prepared `intent-draft.json`, review notes,
and pinned trust files:

```sh
python3 tools/170hx_cold_intent_v3.py build --input intent-draft.json --output intent-v3.json
python3 tools/170hx_cold_intent_v3.py inspect --intent intent-v3.json --output intent-review.json
python3 tools/170hx_cold_intent_v3.py request-approval --intent intent-v3.json --role author --principal-id AUTHOR_ID --key-id AUTHOR_KEY_ID --signed-at-utc 2026-12-10T12:00:00+00:00 --approval-expires-utc 2026-12-11T12:00:00+00:00 --review-evidence reviewed-notes.txt --output author-statement.json
python3 tools/170hx_cold_intent_v3.py emit-signing-preimage --statement author-statement.json --output author-preimage.bin
```

The independent reviewer creates a second statement and preimage with role
`independent-reviewer`, a distinct principal and a distinct key. Each signer
signs the emitted preimage **outside this host**. Once their raw 64-byte
signature files are returned:

```sh
python3 tools/170hx_cold_intent_v3.py assemble-approval --statement author-statement.json --signature author-signature.bin --output author-approval.json
python3 tools/170hx_cold_intent_v3.py assemble-approval --statement reviewer-statement.json --signature reviewer-signature.bin --output reviewer-approval.json
python3 tools/170hx_cold_intent_v3.py verify --intent intent-v3.json --approval author-approval.json --approval reviewer-approval.json --trust-root trust-root.json --trust-keyset trust-keyset.json --trusted-root-sha256 ROOT_PIN --minimum-seen-epoch TRUST_EPOCH --output offline-approval-check.json
python3 tools/170hx_cold_intent_v3.py bind-held --intent intent-v3.json --approval author-approval.json --approval reviewer-approval.json --trust-root trust-root.json --trust-keyset trust-keyset.json --trusted-root-sha256 ROOT_PIN --minimum-seen-epoch TRUST_EPOCH --held held-untrusted.json --waveform raw-waveform.bin --output offline-held-check.json
```

`ROOT_PIN` is the independently verified SHA-256 of `trust-root.json` and
`TRUST_EPOCH` is a caller-known minimum, not a durable rollback floor. These
commands inspect claims only; they neither initiate nor qualify a glitch or
an irreversible write.

## Production acceptance work

1. Define a new inner capsule profile and immutable two-object ABI: signed
   cold intent loaded before the second window, then a kernel-produced held
   observation bound in memory without modifying signed bytes.
2. Verify canonical v3 semantics, both Ed25519 approvals, trusted root,
   keyset, revocations and persistent highest-seen epoch **inside** the kernel
   before any controller command. Use trusted time or a proven bounded-expiry
   substitute. The current kernel only checks sealed outer bytes and stops at
   `CAPSULE_LOADED`; all progress/execute ioctls refuse with `EOPNOTSUPP`.
3. Keep PCI ownership across the campaign. Bind device generation, epoch,
   immutable board/die evidence and exact permitted `20c2 → 2080` transition;
   invalidate or poison on removal, reset, AER, D3, BAR change or identity
   ambiguity. BDF or MAIN IDV2 alone is not die identity.
4. Capture held MAIN/RIR and register views under that owner; re-read before
   every command. Interpret the exact waveform profile electrically, retain
   raw measured NVVDD/reset/adapter replies and prove source-low independently.
5. Add a persistent, flushed, rollback-resistant nonce/poison journal and
   fault-injected recovery. Treat an ambiguous pulse as consumed with no retry.
   Qualify each typed storage plane and the exact board/VRM/adapter combination
   before any executor is enabled.

The deterministic tests in `tests/test_cold_intent_v3.py` cover positive typed
FF/FPF/IFF replay, v1/v2 signature isolation, root-pin/revocation/rollback
failures, changed signed bytes, malformed inputs, wrong card/PCI/image,
Goldilocks failures, out-of-range shots, stale captures, waveform-byte drift
and caller-known nonce reuse. They test **software checks only**.

The [kernel trust-consumption design](KERNEL_COLD_INTENT_TRUST_V3.md) chooses a
separately signed binary profile for eventual execution. The `XRAYCIF0`
binary-core fixture omits typed operation semantics; the newer
[`XRAYCIB1` offline reference](BINARY_COLD_INTENT_V1.md) carries the complete
typed intent and verifies two approvals in a disjoint domain. Neither has a
kernel trust consumer or execution authority. V3 JSON approvals do not
authorize a binary translation.
