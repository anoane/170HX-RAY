<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Phase 2 Linux kernel trust API audit — 2026-12-10

## Scope and verdict

This is a source-checked implementation note for the proposed kernel consumption of
signed `XRAYCIB1` intent. It does **not** make the current kernel module a signature
verifier or an OTP executor. The supported validation baselines recorded by this
tree are Debian `6.12.116+deb13-amd64` for object builds and Debian
`6.12.118+deb13-arm64` for the no-GPU QEMU contract test. The Linux v6.12 source
links below establish the upstream API baseline; distributor changes and the
**actual running kernel configuration** still require an exact-build check.

The immediate blocker is specific: Linux v6.12 has the generic `crypto_sig`
interface, but its upstream `crypto/Kconfig` and `crypto/Makefile` do not establish
an Ed25519 signature provider. `crypto_alloc_sig("ed25519", ...)` must therefore be
treated as an unproven capability, not a planned working call. The other missing
authorities are a pinned, noncaller-controlled root, a durable rollback/nonce
floor, a trusted expiry clock, and a persistent journal sink. Until all exist,
`CAPSULE_LOADED` is the maximum reachable state and progress remains unsupported.

## What the actual 6.12 APIs establish

| Area | Source-checked fact | Consequence for XRAY |
|---|---|---|
| Signature API | [`include/crypto/sig.h` at v6.12](https://raw.githubusercontent.com/torvalds/linux/v6.12/include/crypto/sig.h) declares `crypto_alloc_sig`, `crypto_sig_set_pubkey`, and `crypto_sig_verify`. The generic API is real, but its `verify` argument is named `digest`; the algorithm provider defines the meaning and key encoding. | Do not substitute SHA-256 of a signed statement for the exact Ed25519 message. Do not mix Ed25519, Ed25519ph, or Ed25519ctx. An adapter needs an explicitly reviewed exact-byte contract and known-answer tests. |
| Ed25519 availability | The v6.12 [crypto configuration](https://raw.githubusercontent.com/torvalds/linux/v6.12/crypto/Kconfig) and [object list](https://raw.githubusercontent.com/torvalds/linux/v6.12/crypto/Makefile) contain the generic signature API and other public-key algorithms, but no named Ed25519/EdDSA crypto provider. This is an inference from those source files, **not** a claim about every downstream patch or out-of-tree module. | Build and runtime discovery must fail closed if an independently qualified exact-byte Ed25519 verifier is absent. A future provider or backport needs its own review, crypto self-tests and Debian build validation. |
| Trust/keyrings | Linux [trusted/encrypted keys](https://docs.kernel.org/6.12/security/keys/trusted-encrypted.html) are symmetric key types rooted in TPM/TEE/other trust sources, whose suitability the consumer must decide. [Kernel key retention](https://docs.kernel.org/security/keys/core.html) alone does not turn a caller-loaded key into an XRAY root. | A root supplied in the same intent admission transaction cannot authorize that intent. Select an already provisioned pinned policy by identifier; bind it to a measured administrative or boot path. |
| Sealed bytes | v6.12 [`mm/memfd.c`](https://raw.githubusercontent.com/torvalds/linux/v6.12/mm/memfd.c) enforces write seals and disallows `F_SEAL_WRITE` with outstanding writable references. | The existing admission check for anonymous shmem, exact size, `F_SEAL_WRITE/GROW/SHRINK/SEAL`, then kernel-owned copy and recheck is a sound *immutable input* boundary. A seal proves neither authorship nor plan correctness. `F_SEAL_FUTURE_WRITE` alone is weaker and must not replace `F_SEAL_WRITE`. |
| Expiry clock | The Linux [v6.12 timekeeping API](https://docs.kernel.org/6.12/core-api/timekeeping.html) identifies realtime as UTC wall time that may jump backward, while boottime/monotonic values start again after reboot. | `ktime_get_real_seconds()` may be used for diagnostics, not as the only expiry authority. A boottime duration alone cannot validate a cross-boot UTC expiry. Refuse when no qualified trusted time/bounded-lifetime proof exists. |
| Durable storage | Linux v6.12 [block write-cache documentation](https://raw.githubusercontent.com/torvalds/linux/v6.12/Documentation/block/writeback_cache_control.rst) distinguishes completed writes from persisted writes, with preflush/FUA support for durability. | A volatile memory record or ordinary completed write is insufficient before an irreversible command. Even a correctly flushed local journal does **not** prevent rollback by replaying an older disk image; it needs a separate monotonic anchor. The selected storage stack and its flush behavior require fault testing. |

The Debian validation versions are taken from this tree's
[`docs/STATIC_AND_KERNEL_VALIDATION_2026-11-26.md`](../../docs/STATIC_AND_KERNEL_VALIDATION_2026-11-26.md)
and [`docs/KERNEL_LIVE_IOCTL_VALIDATION_2026-12-02.md`](../../docs/KERNEL_LIVE_IOCTL_VALIDATION_2026-12-02.md).
No exact Debian source/configuration audit of an Ed25519 provider has been
completed here; upstream absence alone is not proof of downstream absence.

## Proposed internal interfaces, with no released UAPI

These are *interface shapes* for review, not implemented entry points or command
selectors. Every operation is device-scoped and runs under one exclusive owner.

```c
/* Return a validated snapshot from an already pinned, measured policy source.
 * Never take a root key, trusted time, or epoch floor from the intent caller. */
int xray_trust_snapshot_get(struct xray_device_owner *owner,
                            struct xray_trust_snapshot *out);

/* Verify the exact canonical statement bytes with an independently qualified
 * Ed25519 provider. The 32-byte key and 64-byte signature have fixed encoding. */
int xray_ed25519_verify_exact(const u8 public_key[32], const u8 *statement,
                              size_t statement_len, const u8 signature[64]);

/* Persist an attempt reservation in a rollback-resistant monotonic anchor,
 * append/flush its matching journal record, and return a consumed token.
 * Any partial commit poisons the owner/session rather than permitting retry. */
int xray_attempt_consume_durable(struct xray_device_owner *owner,
                                 const struct xray_attempt_identity *id,
                                 struct xray_consumed_token *out);
```

The trust snapshot needs at least: compiled/provisioned root pin digest,
domain and allowed policy IDs, exact keyset digest, current and minimum keyset
epoch, revoked key IDs, independent trusted time evidence with uncertainty,
highest accepted epoch, consumed nonce/counter high-water, and boot/owner
generation. The snapshot must be immutable for an admission transaction. An
administrative update must authenticate under the prior policy, advance a
monotonic generation, and survive a crash; accepting a user-supplied
`previously_seen_epoch` would defeat rollback checking.

The verifier must check the **actual** signed statement bytes and reject unknown
key encodings, wrong domains, noncanonical signatures, expired or revoked keys,
same principal/key for both roles, and mismatched intent digest/size. It must
report signature validity separately from semantic correctness, two-person
approval, cold-baseline match, electrical eligibility and execution authority.
The pinned root's own provenance is a platform integration problem: a module
parameter, ordinary root-owned file, or unmeasured initramfs is not a qualified
anchor by itself. A reviewed [signed-module](https://docs.kernel.org/admin-guide/module-signing.html)/measured-boot
chain or a separately provisioned hardware policy source could supply it, but
neither is implemented.

The durable attempt protocol should reserve a unique card/session/command
identity in a monotonic anchor, persist the exact matching
`ATTEMPT_CONSUMED` journal record, **verify both acknowledgements**, and only
then permit one typed command. Any crash or mismatch between reservation and
journal is a poisoned, human-review state. This deliberately sacrifices an
unused attempt if power fails before the controller command; it avoids an
ambiguous retry. The anchor backend may be a qualified hardware monotonic
service, but no TPM NV, EFI variable, filesystem, or remote service is assumed
to provide the required guarantee without exact platform review. Journal
write/flush and rollback protection are separate obligations.

## Present code boundary

- [`kernel/170hx_xray_otp.c`](../../kernel/170hx_xray_otp.c) loads two distinct,
  fully sealed shmem descriptors, copies bounded bytes, and structurally checks
  their hashes. It calls `ktime_get_real_seconds()` during admission and reaches
  only `CAPSULE_LOADED`. It does not cryptographically verify an approval,
  provision a root, read a rollback anchor, or own a card. Its progress ioctls
  remain `-EOPNOTSUPP`; that refusal is correct.
- [`kernel/170hx_xray_trust_docs.c`](../../kernel/170hx_xray_trust_docs.c) is a
  host-tested parser/model with caller-provided `pin`, `now_utc`, and
  `previously_seen_epoch`. Its parsing result is not a kernel trust snapshot.
  It parses `previous_keyset_sha256` but has no retained prior keyset digest
  against which to compare it; the caller-provided epoch floor alone does not
  authenticate rotation history.
- [`kernel/170hx_xray_cib1_trust.c`](../../kernel/170hx_xray_cib1_trust.c)
  parses detached approval statements for host tests. It does not install an
  Ed25519 provider or raise kernel authority.
- [`kernel/170hx_xray_otp_journal.c`](../../kernel/170hx_xray_otp_journal.c)
  models bounded record preparation, replay and anchor comparison. Its header
  explicitly requires an independent durable sink acknowledgement before
  `accept`; no sink or rollback-resistant anchor is wired to the module.

## Required tests before the first trusted admission

1. **Exact-build capability:** build against both documented Debian header
   versions; record configuration, exported symbols and `/proc/crypto` on each
   running kernel. Probe the chosen Ed25519 provider by exact-name allocation
   and known-answer tests. An absent provider returns `-EOPNOTSUPP`, never a
   fallback to ECDSA/RSA or user-supplied `valid=true`.
2. **Cryptographic parity:** compare a future kernel verifier against the
   current offline verifier on fixed RFC 8032 Ed25519 vectors and XRAY
   canonical-byte vectors, including wrong length, malformed public key,
   noncanonical signature, changed single byte, wrong domain, and
   Ed25519ph/ctx confusion. Independently validate canonical statement parsing.
3. **Root and rollback:** inject a valid keyset under a wrong root; a swapped
   policy ID; revoked key; downgraded keyset; prior disk image; reused nonce;
   reboot/kexec; lost anchor; unavailable time; and wall-clock rollback.
   The exact same denied result must hold after cold boot.
4. **Input immutability:** mutate via shared mapping, writable FD, grow,
   shrink, `F_SEAL_FUTURE_WRITE` alone, descriptor aliases, truncated read,
   and file replacement during admission. All must refuse or yield a stable
   copied byte string with no authority bits.
5. **Crash boundary:** fault-inject power loss before and after each anchor
   reservation, journal append, flush, command dispatch, completion, post-read,
   and cold-recovery record. On replay, every ambiguous command outcome is
   poisoned; no repeated pulse or cleanup write is allowed. Test disk-image
   rollback separately from power loss and test the actual storage device's
   flush/FUA behavior.
6. **Concurrency:** race admission, owner removal/hotplug, suspend, device D0
   change, BAR remap, module unload and parallel sessions under KASAN/KCSAN/
   lockdep. Current no-GPU QEMU tests do not establish this.

No physical card experiment can be authorized by these host tests alone. The
held-state witness, programming waveform, typed grammar, cold recovery and
independent physical reproduction remain separate qualification gates.
