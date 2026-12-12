<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Kernel trust consumption for a preapproved cold intent

**Status: design and NO-GO.** This is the next Phase-2/3 contract, not an
implemented kernel verifier. The existing OTP misc device can copy two sealed
memfds, verify the binary capsule directory and both supplied whole-file
hashes, and reach only `CAPSULE_LOADED`. It treats the signature file as
opaque bytes. `PREFLIGHT`, `EXEC_GROUP`, recovery load and attestation remain
`-EOPNOTSUPP`; `XRAY_OTP_REAL_HW_SUPPORTED` is zero. No v3 cold-intent output
may be interpreted as a kernel verdict or supplied to the v2 capsule bridge
as an executable approval.

The offline [cold-intent v3 contract](COLD_INTENT_RUNTIME_ATTESTATION_V3.md)
solves one ordering problem: two reviewers can sign the post-restore cold
baseline and bounded *future* glitch constraints before a second held state
exists. Its later held report is caller supplied. A kernel implementation must
independently establish every observation and trust input listed here before
any physical command can be considered.

## Representation choice before an execution ABI

The signed v3 payload and approval statements are canonical JSON. The current
kernel capsule is a different little-endian binary container. Hashing a
JSON-to-binary translation is insufficient: the signatures cover the exact
JSON bytes, not whatever semantic interpretation a translator emits.

There are two technically possible paths:

| Path | Requirement |
|---|---|
| Consume v3 exactly | The kernel must parse the bounded canonical JSON grammar, reject duplicate/unknown keys and all noncanonical forms, verify each signed byte sequence and independently replay every typed MAIN/RIR rule. Differential vectors must show that Python and kernel accept and reject the same corpus. |
| Introduce a binary execution profile | Define a new signed, domain-separated binary cold-intent version. Author and reviewer must sign its **exact** bytes. Reusing the v3 JSON signatures for a binary translation is forbidden. V3 may remain a review artifact but cannot authorize the new profile. |

**Chosen production direction: a separately signed binary profile.** This
keeps the kernel parser bounded and removes a second full canonical-JSON
implementation from the command boundary. It requires a new signature domain
and **fresh author/reviewer signatures over the final binary bytes**; the
current v3 JSON approvals cannot authenticate that profile. The offline
[`XRAYCIB1` reference grammar](BINARY_COLD_INTENT_V1.md) now defines a bounded
complete candidate and a disjoint detached approval domain. Independent
kernel parsing, key provisioning, policy consumption, and physical review
remain absent. No present binary artifact is execution eligible.

The [hardware-inert C parser foundation](CIB1_C_PARSER_FOUNDATION.md) now
checks the exact wire grammar, source-JSON digest, selected
fixed-core/document intersections, bounded FF/FPF/IFF MAIN-image replay and
the five typed storage-result digests. It is still not the independent full-v3
semantic or trust consumer above: a bounded 4,735-case synthetic outer-document
differential now agrees with Python after selected proof, identity, validity
and policy fixes across all five currently represented typed kinds. Separate
90-case boundary/grammar and 700-case chronology sweeps also agree. A
1,134-case timestamp grammar sweep now has 486 accept-both and 648 reject-both
cases with zero mismatch on real Python 3.9 and 3.15 runtimes after shared
timestamp normalization. Alternate valid encodings and broader cross-field
combinations remain unqualified. Its scoped storage-result verdict grants no
execution authority.

A later [host UTC parity check](../R&D/research-evidence/phase2-cib1-host-utc-parity-2026-12-12.md) closes one composition gap: a Python-valid signed intent with `created_utc` ending in `Z` passed the C structural parser but previously failed C host policy extraction. The host now normalizes equivalent signed intent instants, and the structural reader accepts basic time notation as well as basic dates. A further [zero-offset trust/approval check](../R&D/research-evidence/phase2-trust-zero-offset-parity-2026-12-12.md) admits the seven whole-second zero-offset spellings shared with Python, normalizes root/keyset snapshot times, and preserves signed raw bytes. Nonzero offsets, fractions, alternate dates and escaped strings remain outside the C trust-document and approval subset. This is not full trust-consumer parity.

An independent differential found that Python's broad v1/v2 fallback accepted
basic timezone seconds such as `+010000` that the CIB1 wire parser refused.
The v3 binary path now applies the CIB1-only grammar to its four signed
document times and refuses those source bytes before encoding or approval.
This narrows only v3 binary admission; it does not supply a trusted clock,
root, or complete detached-approval grammar parity.

A separate **host-only** C approval-binding model
(`kernel/170hx_xray_cib1_trust.c`) parses a bounded unescaped-ASCII canonical
detached statement, verifies the exact binary-domain Ed25519 preimage through
a supplied callback, and checks distinct roles, principals, keys, intent not-before and other time intervals, and epoch
facts against caller-supplied expectations. Signed FF,
FPF and three IFF synthetic fixtures agree with the Python offline verifier.
As a standalone model it does not parse or provision the trust root/keyset,
independently derive expected facts from CIB1, obtain trusted time or
persistent rollback state, or link into the OTP module. It reports no
execution authorization.

A separate [bounded host-only trust-document parser](../R&D/research-evidence/phase2-host-trust-doc-parser-2026-12-10.md)
now derives copied root/keyset facts from a strict canonical-JSON subset,
including root/keyset digest binding, SPKI key IDs, epochs, validity and
revocation timing. A later
[host-only composition](../R&D/research-evidence/phase2-host-integrated-admission-2026-12-10.md)
connects it to the approval model and CIB1 parser, but remains forbidden from
the OTP build. Its root pin, clock, epoch floor and hash callback are caller
supplied; some Python-valid encodings and keysets are explicitly refused.
Parsing those documents in a host test does not provision trusted inputs or
produce kernel authorization. Linux v6.12's generic `crypto_sig` interface
does not itself establish an Ed25519 provider; see the
[kernel API audit](../R&D/research-evidence/phase2-linux-kernel-trust-api-audit-2026-12-10.md).

A later [root-transition consistency check](../R&D/research-evidence/phase2-root-transition-consistency-2026-12-12.md)
adds a separate guard to the continuous host admission path. It refuses
same-epoch root replacement, a lowered root minimum epoch, a changed root
fingerprint or an expanded/altered policy set before matching approvals.
Policy-list reorder and a monotone minimum remain representable. It uses
caller-supplied pinned roots and retained snapshots; it neither authenticates
the handoff nor supplies a trusted rollback floor. The original keyset-only
diagnostic remains separately available.

As a first differential fixture, `xray_cold_intent_binary_core.py` emits and
strictly decodes a fixed 4608-byte **review-only** `XRAYCIF0` record. Its 48-byte
header declares magic, version zero, zero flags, exact length and SHA-256 of
the remaining bytes. The fixed body has 112 scalar bytes, nine 32-byte field
digests and complete 512-word MAIN pre/post plus eight-word RIR pre/post
images, all little endian. It binds the source JSON digest, declared cold
capture digest/size, epoch, cold PCI tuple, expected `2080` device, validity
seconds, image hashes/IDV2, policy, waveform and programming-profile digests.
The decoder checks fixed length, every payload byte, cold `20c2 → 2080`, PCI
bounds, time order and hashes recomputed from all 1040 image words. A
one-bit mutation at every byte offset is refused in tests. This fixture
requires whole-second validity times and nonzero field digests; a valid JSON
v3 intent outside that narrow subset is refused rather than rounded or
silently translated.

`XRAYCIF0` is deliberately **not signable** and cannot be loaded by the current
kernel ABI. It omits the typed operation grammar/coordinates, RCHK/conditions,
reserve/allocator rules, full card/helper/firmware and parameter bindings,
authorization keyset/revocation rules, and runtime held evidence. A digest of
the original JSON does not make these omitted semantics available to the
kernel. The fixture proves only a small, independently inspectable binary
intersection. The newer `XRAYCIB1` candidate carries the complete **cold
intent** in a bounded canonical typed map and checks the fixed core against
the complete decoded document. Keysets and revocations remain separate trust
documents; held evidence remains a later observation by design. Its Python
reference parser still relies on the v3 semantic validator; a future kernel
consumer must independently enforce the same semantics and must not consult
an unsigned sidecar or default missing fields to zero.

The synthetic FF test fixture in `tests/test_cold_intent_binary_core.py`
produces exactly 4608 bytes with SHA-256
`02996c69601a56dc3204438930afb9a1a02648bafdd7cfa96c7da62ab6790a94`.
It is a layout regression vector, not a card capture or an approved plan.
The `XRAYCIB1` round-trip, signature, and mutation vectors are in
`tests/test_cold_intent_binary_v1.py` and remain offline-only.

Do not reserve a permissive `LOAD_COLD_INTENT` ioctl or set a capability bit
before one representation is specified, parsed, fuzzed and independently
reviewed. A load-only prototype may admit bytes as untrusted evidence, but
must keep every cryptographic/semantic/authorization verdict clear and every
progress transition refusing.

## Required trust and observation chain

The future kernel owner needs separate, noncaller-controlled inputs:

1. **Trust root and policy.** Provision a pinned root and allowed policy IDs
   through a privileged, measured administrative path *before* accepting a
   card plan. The same load request cannot choose both the plan and the root
   that blesses it. Verify exact Ed25519 statement domains, intent hash and
   size, author and independent reviewer role, distinct principals and keys,
   key validity, revocation and an exact policy match. Signature validity is
   one verdict bit, not execution permission.
2. **Rollback floor and time.** Keep the highest accepted trust epoch and
   consumed session nonces in a persistent, flushable, rollback-resistant
   store. Validate expiry with a trustworthy time source or a separately
   proven bounded-lifetime mechanism. `ktime_get_real_seconds()` and the
   userspace CLI's `--minimum-seen-epoch` are not sufficient for authority.
   Define behavior when that store or time source is unavailable: refuse.
3. **Cold baseline.** Under an exclusive PCI device owner, capture the complete
   MAIN/RIR twice and the relevant registers, PCI tuple, board/die evidence,
   VBIOS/SPI identity, boot ID and physical power-cycle witness. Verify actual
   capture bytes and size against the signed `cold_capture_binding`, and
   recompute the signed MAIN/RIR/IDV2 state. The offline v3 verifier only checks
   digest declarations; it never receives these baseline bytes.
4. **Held observation.** Keep the same owner across the bounded glitch
   campaign. Bind a fresh owner generation, device epoch and durable session
   nonce to the exact `20c2 → 2080` transition. Capture two complete held
   MAIN/RIR passes and registers under that owner. Verify DSOV0, CRC `0x55`,
   controller idle, link and D0. Missing reads, a changed board/die identity,
   or an ambiguous reset/link transition refuse.
5. **Waveform provenance.** Bind rail/reset samples, calibrated instruments,
   adapter replies and the independent source-low witness to the same shot,
   owner generation, device epoch and monotonic event interval. Hash equality
   alone cannot prove freshness: an old waveform can be replayed beside a
   fabricated held report. Interpret signed parameter names, units, bounds
   and the exact board/VRM/firmware profile before any eligibility verdict.
6. **Typed replay and eligibility.** Reconstruct the intended post image from
   the signed cold preimage with a plane-specific FF, FPF or IFF grammar;
   verify no reserved/colliding/unknown location is touched. Re-read all
   affected physical state immediately before each command. A signed plan can
   still be semantically wrong or electrically unqualified. RIR and SW-IFF
   cannot be smuggled through a MAIN OTP plane.
7. **Durable transaction boundary.** Journal the approved intent, exact card,
   cold and held capture digests, commit group, source/watchdog state and
   attempt-consumed record before a controller command. Flush before crossing
   the command boundary. On ambiguous issue/completion, power loss, owner
   change or source uncertainty, poison durably and never retry that pulse.

The kernel must derive `cryptographic_valid`, `semantic_correct`,
`independent_approval`, `authorized`, `execution_eligible` and
`physically_validated` separately. No userspace boolean is an input to any of
these verdicts. A structurally admitted capsule or review-ready evidence
package sets none of them.

## Proposed transaction objects, not a released UAPI

The first object is immutable approved intent plus two detached approvals.
The second is a kernel-produced cold-baseline record. A third, later object is
a kernel-produced held observation and measured trace reference. They have
distinct type tags, exact length ceilings, digests and card/session epochs.
The signed intent bytes never change when the held observation arrives.

| Proposed operation | Inputs accepted from userspace | Kernel-owned result | Mandatory refusal boundary |
|---|---|---|---|
| Admit intent | Separate fully sealed descriptors for exact signed intent and two approvals; an ID selecting an already provisioned trust policy | Exact byte digests and an admission handle, with no authority bits | Unknown profile, unsealed/aliasing descriptors, wrong domain, root/policy mismatch or untrusted time/floor |
| Bind cold baseline | An existing kernel capture handle from the same exclusive device owner; no raw caller-provided capture bytes | Exact MAIN/RIR/register and card/image digest comparison against the signed baseline | Missing/unequal pass, unproven cold power removal, board/PCI drift or stale capture |
| Bind held observation | Kernel-owned campaign/trace handles for the same owner generation, device epoch and nonce; no caller-provided `goldilocks=true` flag | Fresh held capture/trace digests and independently derived condition bits | Link/reset/owner ambiguity, replayed trace, missing source-low or any DSOV/CRC/read mismatch |
| Query readiness | Admission handle only | Separate typed verdicts and refusal reason; never a userspace-supplied verdict | Any missing trust, ownership, journal, electrical or feature gate |
| Commit a group | Existing signed commit-group ID and durable session nonce only | One journaled, plane-typed transaction after a fresh recheck | All conditions above are still NO-GO in the current module; its ioctl remains `-EOPNOTSUPP` |

No operation above is a released ioctl or current implementation. A final ABI
must specify exact structure sizes, endian rules, type tags, maximum object
sizes, output-on-error semantics and a separate version number. Existing
capsule-v1 clients must continue to receive `CAPSULE_LOADED` at most; their
opaque signature blobs cannot be reinterpreted as a successful v3 approval.

The interface must expose a read-only query showing which *separate* checks
passed and why a later gate refused. Any possible command selector remains a
sealed commit-group ID, never a row, bit, MMIO offset, whole word, GPIO value
or raw controller instruction. All new load/bind/progress commands must return
`-EOPNOTSUPP` until their corresponding trust, ownership, journal and
electrical gates have passed independent review. This document does not
assign ioctl numbers or enable a capability bit.

## Acceptance tests before any authority change

| Test family | Required negative cases |
|---|---|
| Cross-language grammar | Duplicate/unknown JSON keys, noncanonical numbers/Unicode, truncation, overlong arrays, bad section order, endian confusion, duplicate typed operations and Python/kernel semantic disagreement |
| Approval | One signer for both roles, same key, forged or v1/v2-domain signature, wrong intent digest/size, expired/revoked key, wrong policy/root, missing review evidence, future signature time |
| Persistent trust | Reboot or kexec with old keyset, revoked key, rolled-back epoch/nonce store, clock rollback, unavailable trusted clock or journal flush failure |
| Cold binding | Wrong `20c2` die or board, BDF reuse, VBIOS/SPI drift, missing MAIN/RIR row, stale read, mismatched double-pass, wrong boot/power-cycle witness, capture-file digest mismatch |
| Held binding | Wrong `2080` epoch, stale/replayed session nonce, reset/AER/D3/BAR change, partial Goldilocks, CRC or DSOV drift, controller busy, source-low uncertainty |
| Waveform | Old valid trace replayed in a new session, wrong adapter/firmware/VRM, uncalibrated units, missing rail or reset samples, response and sample timestamps outside the shot |
| Operation and fault | FPF adjacent/control mismatch, FF/IFF collision or reserve loss, plane substitution, power cut at every journal/command boundary, ambiguous pulse, repeated command attempt, cleanup write while poisoned |

Run the same valid and invalid corpus through the offline v3 verifier, the
future kernel parser and a second independent implementation; any disagreement
blocks promotion. KUnit, fake PCI and fault injection must pass before live
electrical qualification. Real same-die held `2080` and converted `20b5`
captures, measured source/programming waveforms, cold recovery and independent
reproduction remain external gates. Until then, the current kernel module's
refusing behavior is the correct result.
