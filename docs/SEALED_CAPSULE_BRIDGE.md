<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Offline sealed-capsule bridge

> **This is not a fuse writer.** The bridge never opens a device, maps PCI or
> MMIO, issues an ioctl, drives a waveform, or invokes a programming command.
> It cannot make a plan execution-eligible. The kernel contract remains
> hardware-inert: `LOAD_CAPSULE` can admit sealed bytes only to
> `CAPSULE_LOADED`, while preflight, execution, recovery and attestation return
> `-EOPNOTSUPP`. Malformed, unreadable or ABI-invalid loads fail with their
> typed validation error.

`xray_sealed_capsule.py` deterministically translates a canonical, signed and
two-person-approved native plan into the exact outer binary contract declared
by `kernel/170hx_xray_otp_policy.h`. `tools/170hx_sealed_capsule.py` exposes
only two offline operations: `compile` and `inspect`.

Compilation requires all of the following to pass at the supplied verification
time:

- canonical native-plan schema and complete-image semantic replay;
- Ed25519 verification for exactly one author and one independent reviewer;
- distinct principals and keys;
- an independently supplied trust-root SHA-256 pin;
- keyset validity, epoch/rollback and revocation checks;
- exact plan, campaign, epoch and policy bindings.

A successful compile still records `execution_eligibility=FAIL` and
`execution_authorized=false`. A valid signature authenticates intent; it does
not prove that the intent is correct for a live device, safe to execute, or
physically qualified.

The recorded `semantic_correctness=PASS` has the deliberately narrow scope
`native-plan-v1-schema-and-complete-image-structural-replay-only`. It means the
strict schema, typed FF append operations, complete-image replay, monotonicity,
digests and cross-section bindings agree. It does **not** validate feature
meaning, silicon condition, electrical behavior, programming safety, runtime
functionality or cold persistence.

## Binary contract

The compiler uses explicit little-endian layouts, never native C struct casts:

```text
header  = <8s II Q II QQQ 16s II 32s 32s>  (144 bytes)
section = <II QQ 32s>                         (56 bytes)
```

The capsule SHA-256 covers the complete capsule with bytes 80–111 (the capsule
digest field) set to zero. Every section has an independent SHA-256. The header
policy digest is the SHA-256 of the complete authorization-policy section, so
the inspector can recompute it rather than trusting a self-declared external
policy identifier. The signed plan's external `policy_sha256` remains nested in
that section.

All thirteen mandatory sections are present in strict numeric order, with no
gaps, overlaps, optional flags, trailing data or unknown mandatory types:

1. canonical target/campaign/intent and source-plan binding;
2. complete 512-word MAIN pre-image as raw `u32le`;
3. complete 512-word MAIN post-image as raw `u32le`;
4. complete eight-word RIR pre-image as raw `u32le`;
5. complete eight-word RIR post-image as raw `u32le`;
6. typed operation preconditions and masked postconditions;
7. typed repair-column checks (`RCHK`);
8. ordered typed operations;
9. immediate/cold expected post-state and proofs;
10. helper, toolchain and capture hashes;
11. adapter, VRM, firmware, waveform, telemetry and programming profile;
12. authorization policy, trust/approval document bindings and separated verdicts;
13. dependency-chained commit groups.

Validity uses the same half-open interval as authenticated native plans:
`not_before <= now < expires`. Empty intervals and `now == expires` are
rejected by both the userspace inspector and kernel contract validator.

All semantic payloads are strict, duplicate-free, float-free canonical ASCII
JSON. Complete MAIN/RIR images are raw fixed-size little-endian arrays.

Native-plan-v1 can represent only blank-row FF append. It has no signed FPF
primary/redundant/adjacent-control coordinates. Accordingly, its `RCHK` section
is explicitly empty and marked not applicable. The bridge will not guess or
copy column coordinates. The separately domain-separated v2 schema and bridge
now sign and compile typed FPF/IFF/SW-IFF/VBIOS review artifacts with complete
related-column checks; they do not broaden this v1 byte contract and still have
no kernel semantic consumer or executor.

Native-plan-v1 also has no signed commit-group grammar. The bridge therefore
uses one deterministic operation per group, requires the immediately preceding
group, binds pre/post complete-image digests, permits a revalidation pause and
keeps every group unauthorized. This deterministic derivation is reviewable,
but it is not a substitute for a future signed group grammar.

## Offline use

```bash
python3 tools/170hx_sealed_capsule.py compile \
  --plan native-plan.json \
  --approval author-approval.json \
  --approval reviewer-approval.json \
  --trust-root trust-root.json \
  --trust-keyset trust-keyset.json \
  --trusted-root-sha256 "$INDEPENDENT_ROOT_PIN" \
  --minimum-seen-epoch 7 \
  --output plan.xrayotp \
  --report plan.xrayotp.report.json

python3 tools/170hx_sealed_capsule.py inspect \
  --capsule plan.xrayotp \
  --output plan.xrayotp.inspection.json
```

`--trusted-root-sha256` must come from an independent channel. A digest shipped
next to attacker-controlled trust files is not an independent pin. `--now` may
be supplied as a whole-second, timezone-qualified ISO-8601 timestamp for a
reproducible offline audit; ordinary operation uses current UTC.

The optional `create_sealed_memfd()` helper creates anonymous memory with
`MFD_CLOEXEC|MFD_ALLOW_SEALING`, copies exact bytes, calls `fsync`, applies and
verifies `F_SEAL_WRITE|F_SEAL_GROW|F_SEAL_SHRINK|F_SEAL_SEAL`, rewinds, and
returns the caller-owned descriptor. It fails closed when the platform lacks
those symbols. It does not call the kernel XRAY ABI or any other ioctl.

## Validation and fault model

`tests/test_sealed_capsule.py` covers:

- Python/C layout agreement (144-byte header, 56-byte directory entry and
  field offsets), including a Linux C ABI probe;
- deterministic authenticated compilation and complete MAIN/RIR replay;
- every section hash, the zeroed-field capsule hash and policy binding;
- unknown, duplicate, reordered, zero-length, truncated, trailing, gapped,
  overlapping, overflowed and noncanonical sections;
- expired and not-yet-valid capsules;
- strict Linux memfd seals when supported;
- all durable journal power-loss boundaries.

`xray_otp_journal_model.py` is a pure fault-injection model. Unexpected loss
before `SETUP_INTENT` refuses the incomplete session. Loss from `SETUP_INTENT`
through `POST_VERIFIED` is terminal poison. Once
`ATTEMPT_CONSUMED_COMMAND_MAY_HAVE_ISSUED` is durable, the attempt stays consumed
even when no later observation can establish whether a pulse reached the macro.
`PENDING_COLD` is a deliberate recovery boundary, not permission to retry.

## Remaining gates and gaps

This v1 bridge plus the current kernel load path closes deterministic userspace
encoding, inspection and immutable outer-byte admission only. A
separate v2 bridge now covers the typed review grammars described in
`SEALED_CAPSULE_BRIDGE_V2.md`; neither bridge closes any of these production
requirements:
does not close any of these production requirements:

- kernel verification of canonical payloads, Ed25519 approvals, trusted key
  rotation/revocation and trustworthy authorization time; the load ioctl now
  checks sealed memfds, caller hashes and the outer binary parser only;
- a separately sealed, kernel-specified signature-bundle encoding;
- signing the derived capsule/commit-group bytes themselves (current approvals
  sign the native plan, with deterministic source-plan bindings in the capsule);
- kernel consumption of the signed v2 FPF/IFF/SW-IFF/VBIOS grammars; RIR
  remains structurally refused pending physical proof;
- kernel ownership across bind/remove/hotplug/AER/reset/runtime-PM transitions;
- exact live target/generation/D0/BAR and held-glitch revalidation before every
  command;
- a rollback-resistant persistent journal with flush/FUA guarantees;
- an independent electrical source-low watchdog and electrically qualified
  programming waveform;
- fault-injected kernel/QEMU coverage, KASAN/KCSAN/lockdep/syzkaller and
  controlled real power-loss testing;
- cold-reproduced physical qualification, post-state validation and independent
  reproduction for every storage plane.

Until those gates are satisfied, a capsule is a review artifact only.
