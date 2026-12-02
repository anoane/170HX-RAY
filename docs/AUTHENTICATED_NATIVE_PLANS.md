<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Authenticated native plans

This document describes the byte-stable v1 blank-row-FF contract. The separate
[typed native-plan v2 contract](AUTHENTICATED_NATIVE_PLANS_V2.md) preserves v1
while adding plane-specific FF, FPF, IFF, SW-IFF, review-only RIR and separate
VBIOS migration representations. Neither version has a hardware executor.

`xray_crypto.py` and `tools/170hx_native_plan.py` implement the offline,
non-executing `170hx-xray-native-plan-v1` contract. The contract authenticates
immutable intent; it does not access a GPU, carry private keys, or authorize an
OTP command.

Five verdicts are always kept separate:

1. cryptographic validity;
2. semantic correctness and complete-image replay;
3. independent two-person approval;
4. policy authorization;
5. exact-current execution eligibility.

The first four can pass offline. The fifth always fails in this revision, so
`execution_authorized` is always `false`.

## Bound material

The canonical ASCII/integer JSON binds:

- complete 512-word MAIN and eight-word RIR pre/post images, packed-u32le
  digests and MAIN IDV2;
- ordered typed operations and a digest after every replay prefix;
- exact PCI tuple, physical path, card identity, VBIOS/SPI digests and allowed
  identity changes;
- exact capture timestamp, constrained by the plan's maximum capture-age window
  at creation time;
- helper ABI/generation/build/capture identity and all relevant tool, helper,
  adapter-firmware and waveform-compiler hashes;
- board/VRM/adapter identity, exact glitch parameters, telemetry, held-state
  capture and non-null electrically qualified programming-profile references;
- campaign/route/epoch, prior cold receipt, expiry, expected immediate/cold
  images and masked runtime conditions;
- authorization policy and the required author plus independent-reviewer roles.

Version 1 deliberately accepts only typed blank-row FF append. FPF, IFF,
SW-IFF, RIR and VBIOS use separate grammars and must not be smuggled into this
one.

## Trust and signing boundary

Approvals are detached Ed25519 signatures over a domain-separated, length-bound
canonical statement. The GPU/glitch host emits signing preimages for an
offline or HSM signer and never accepts a private key, seed, PIN, PKCS#11 URI or
signing request.

The exact trust-root bytes need an independently distributed SHA-256. Passing
an attacker-controlled root, keyset and approvals together is not a trust
anchor; `verify` and `trust-status` therefore require
`--trusted-root-sha256`. Do not compute that value from the untrusted root on
the GPU host. Compare it with a pin received through a separate reviewed
channel. Keyset epochs, root/keyset expiry, key validity, revocations, role,
principal and key separation are fail-closed.

## Offline workflow

Canonicalize and independently inspect a reviewed draft:

```sh
python3 tools/170hx_native_plan.py build \
  --input draft.json --output plan.xray.json

python3 tools/170hx_native_plan.py inspect \
  --plan plan.xray.json --output plan.inspection.json
```

Create one statement per role and export its signing preimage:

```sh
python3 tools/170hx_native_plan.py request-approval \
  --plan plan.xray.json --role author --principal-id alice \
  --key-id ed25519-spki-sha256:<author-spki-sha256> \
  --signed-at-utc 2026-12-02T12:00:00+00:00 \
  --approval-expires-utc 2026-12-03T12:00:00+00:00 \
  --review-evidence review-bundle.tar \
  --output author.statement.json

python3 tools/170hx_native_plan.py emit-signing-preimage \
  --statement author.statement.json --output author.preimage.bin
```

Sign `author.preimage.bin` away from the GPU/glitch host. Import only the raw
64-byte signature and assemble it with the unchanged statement. Repeat with a
different reviewer principal and key:

```sh
python3 tools/170hx_native_plan.py assemble-approval \
  --statement author.statement.json --signature author.signature.bin \
  --output author.approval.json
```

Finally verify both approvals against the separately pinned root:

```sh
python3 tools/170hx_native_plan.py verify \
  --plan plan.xray.json \
  --approval author.approval.json \
  --approval reviewer.approval.json \
  --trust-root trust-root.json \
  --trusted-root-sha256 <out-of-band-root-sha256> \
  --trust-keyset trust-keyset.json \
  --minimum-seen-epoch 7 \
  --output verification.json
```

`authorization: PASS` means the reviewed intent is cryptographically and
semantically authorized under that public policy. It still does not mean the
card is current, the glitch is held, the waveform is safe, or execution is
eligible.

## Current limits

- No native plan is imported into a hardware executor.
- Trust-root distribution and highest-seen epoch persistence are external
  operational responsibilities.
- Root/keyset rotation is represented by pinned keyset hashes and epochs; a
  threshold-signed root-rotation protocol is not implemented.
- Physical qualification, trustworthy live time, kernel ownership, durable
  journal state, source-low interlock and owner acknowledgement are not proven
  by an offline signature.
