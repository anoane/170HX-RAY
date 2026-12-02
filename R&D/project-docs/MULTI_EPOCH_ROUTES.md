<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Signed multi-epoch route advancement

`xray_epoch_routes.py` and `tools/170hx_epoch_route.py` implement an offline,
hash-chained route state machine. They solve one narrow problem: a later epoch
must never be planned against an edited, stale, historical, or pre-burn image.

They do not access a GPU, pulse a controller, flash a ROM, approve a plan, or
make any epoch executable. Every state and next-plan request carries:

```text
next_epoch_execution_eligible = false
execution_authorized = false
hardware_access_performed = false
```

## Fixed routes

The route graph is part of the validated schema and cannot be replaced by a
caller-provided list.

`retain-cmp-20c2`:

1. common-topology OTP epoch;
2. cold power cycle and fresh exact-baseline rebase;
3. closed all-pass functional validation of that exact epoch;
4. CMP PCIe-policy OTP epoch;
5. cold rebase and closed all-pass functional validation;
6. CMP EFI/driver continuation, followed by a cold capture and functional
   validation with immutable MAIN/RIR/device/VBIOS state.

`convert-a100-20b5`:

1. common-topology OTP epoch;
2. cold rebase and functional validation;
3. PCIe-policy OTP epoch;
4. cold rebase and functional validation;
5. A100-identity OTP epoch and post-cold `20b5` capture;
6. closed functional validation of the converted identity;
7. board- and digest-bound signed VBIOS migration;
8. cold capture proving the exact target VBIOS on the same board, followed by
   functional validation;
9. A100 EFI/driver continuation, cold capture and final functional validation,
   with immutable MAIN/RIR/device/VBIOS state.

The state machine represents sequencing and evidence continuity only. It does
not assert that any proposed fuse field, programming waveform, VBIOS image, or
software patch is physically correct.

## Required evidence for each transition

An epoch advances only when all of these checks pass:

- the prior route-state bytes have canonical JSON and a valid internal model;
- a signed executor receipt binds their exact SHA-256, route, stage, plan,
  journal, attestation, complete pre-state digests and expected post-state;
- the receipt says `unambiguous-complete`, independent source-low is true, and
  neither controller poison nor an ambiguous attempt exists;
- a separately signed capture names the exact signed receipt hash;
- receipt and capture use different trusted keys and principals;
- the trust-keyset bytes match an independently distributed SHA-256 pin;
- the capture is at most 15 minutes old, is signed after acquisition, declares
  `kernel-owned-exclusive-live`, preserves two equal complete MAIN and RIR
  passes, and discloses `hardware_atomic_snapshot=false`;
- all 512 MAIN and eight RIR words independently reproduce their packed hashes
  and MAIN IDV2;
- board, BDF, physical path, board revision and serial match the route;
- a cold-required stage has new boot and power-cycle identities;
- the complete capture exactly matches the receipt's expected post-state.

Capture acceptance moves the route into `validation_pending=true`; it does not
unlock the next request. The gate closes only when
`xray_epoch_validation.py` verifies canonical input, a closed evidence tree,
all required typed tests, all assertions, and sampled power envelopes as
`PASS`. The manifest must bind the exact campaign, route, stage, MAIN/RIR,
signed capture, signed receipt, target identity, boot ID and prior validation
digest. This functional gate still retains `physically_validated=false` and
cannot make execution eligible.

This is signed attestation, not magical proof. The offline tool cannot prove
that a compromised capture attestor really owned the endpoint or that a power
cycle was electrically cold. Those properties need a qualified kernel owner,
hardware interlock, durable journal and independent physical audit.

## External SPI recovery

Initialization requires a board-bound recovery object containing exact hashes
for the SPI backup, external programmer profile, procedure and an independently
verified restore-test artifact. It explicitly says `otp_recovery_claimed=false`:
an external programmer can recover a VBIOS failure, not undo an OTP bit.

The A100 VBIOS epoch additionally binds the source and target VBIOS digests,
board ID and every recovery digest in the signed receipt. Any VBIOS change in a
different epoch is rejected.

## Offline/HSM signing flow

The tool has no private-key argument. An executor or capture system prepares a
canonical payload, then exports a domain-separated signing preimage:

```sh
python3 tools/170hx_epoch_route.py prepare-signing-statement \
  --payload capture.json --artifact-type capture \
  --trust-domain 170hx-lab --key-id ed25519-spki-sha256:<digest> \
  --signed-at-utc 2026-12-02T12:00:00+00:00 \
  --output capture.statement.json

python3 tools/170hx_epoch_route.py emit-signing-preimage \
  --statement capture.statement.json --output capture.preimage.bin

# Sign capture.preimage.bin away from the route/GPU host, then import only the
# raw 64-byte Ed25519 signature.
python3 tools/170hx_epoch_route.py assemble-signed-artifact \
  --statement capture.statement.json --signature capture.signature.bin \
  --output capture.signed.json
```

Never derive `--trusted-keyset-sha256` from an untrusted keyset received beside
the artifact. The pin must arrive through a separate reviewed channel.

## Initialize and advance

Initialize one route from a fresh signed baseline capture:

```sh
python3 tools/170hx_epoch_route.py init \
  --route convert-a100-20b5 --campaign-id campaign-001 \
  --target target.json --recovery external-spi-recovery.json \
  --baseline-capture baseline.signed.json \
  --trust-keyset epoch-trust.json \
  --trusted-keyset-sha256 <out-of-band-pin> \
  --output epoch-000.state.json
```

Emit a complete exact-baseline request for the next planner:

```sh
python3 tools/170hx_epoch_route.py next-plan-request \
  --state epoch-000.state.json --output epoch-000.plan-request.json
```

The request is planning-only. A separate planner, semantic review, two-person
authorization, kernel eligibility check and physical qualification remain
mandatory. After that external process has produced a signed unambiguous
receipt and a separate fresh signed capture, advance one stage:

```sh
python3 tools/170hx_epoch_route.py advance \
  --state epoch-000.state.json \
  --receipt epoch-000.receipt.signed.json \
  --capture epoch-000.post.signed.json \
  --trust-keyset epoch-trust.json \
  --trusted-keyset-sha256 <out-of-band-pin> \
  --output epoch-001.state.json
```

The resulting state is validation-pending. Verify and attach that epoch before
requesting any later plan:

```sh
python3 tools/170hx_epoch_route.py accept-validation \
  --state epoch-001.state.json \
  --manifest epoch-000.validation.json \
  --evidence-root /absolute/path/to/epoch-000-evidence \
  --report epoch-000.validation-report.json \
  --output epoch-001.validated.state.json

python3 tools/170hx_epoch_route.py next-plan-request \
  --state epoch-001.validated.state.json \
  --output epoch-001.plan-request.json
```

Old state files remain immutable evidence. Never overwrite them. A receipt
binds the exact old state bytes; reformatting or editing that file invalidates
the transition.

## Deliberate limitations

- Signed artifacts authenticate statements; they do not prove hardware truth.
- Trust rotation within a route is not implemented. Start a separately
  reviewed rekey/rebase process instead of silently swapping the keyset.
- The 15-minute window limits replay but does not itself establish currentness.
- No rollback, retry, cleanup-after-poison, timeout-as-absence, missing-to-zero,
  generic row writer, generic MMIO writer, or sacrificial canary behavior is
  present.
- Functional validation is structurally enforced, but the verifier cannot
  establish calibration, electrical truth, or independent reproduction merely
  from a content-closed bundle; those remain physical-evidence gates.
