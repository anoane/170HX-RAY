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
7. board-, filename-, size- and digest-bound signed VBIOS migration;
8. cold capture proving the exact target VBIOS on the same board, followed by
   functional validation;
9. A100 EFI/driver continuation, cold capture and final functional validation,
   with immutable MAIN/RIR/device/VBIOS state.

This final software epoch is a **measurement and conditional continuation**,
not an instruction to patch every converted card. A [December 2 community
report](https://cmp.wiki/wiki/Voltage-glitch_unlock:_the_A100_identity_route)
says fully fused SM/GPC/TPC/PES masks can expose the intended SM count under
the A100 VBIOS without an extra SM patch. XRAY still requires a bound final
validation artifact; apply EFI or driver changes only if the post-cold measured
topology is below the defect-preserving target and the exact missing policy is
identified. The report lacks independent per-SM-ID functional validation and
does not prove a universal no-patch route.

The state machine represents sequencing and evidence continuity only. It does
not assert that any proposed fuse field, programming waveform, VBIOS image, or
software patch is physically correct.

Each OTP stage also consumes a **finite, card-specific FF append budget**.
The route graph does not reserve rows for all future stages in advance:
candidate profiles shown from one baseline are independent comparisons, not
an additive write schedule. After each cold capture, the next stage must be
replanned against its new complete MAIN/RIR image, measured FF frontier and
IFF boundary, with fresh blank-row, recovery-row and remaining-margin checks.
A route whose next stage lacks that space stops there; an earlier successful
stage does not authorize consuming its reserved rows later.

### Post-identity PCIe Gen1 recovery observation (15 December 2026)

The [CMP Wiki identity-route report](https://cmp.wiki/wiki/Voltage-glitch_unlock:_the_A100_identity_route)
describes one ID-changed card that disappeared from `lspci` and later
reappeared as `20b5` after a host PCIe Gen1 setting. The report explicitly
cannot distinguish the Gen1 setting from a possible slot move, and calls the
case an open question. A newer user-supplied synthesis describes forcing the
host slot to Gen1 before the A100 VBIOS flash as a recovery path, but supplies
no matched same-slot, same-card link-training captures here. Gen1 is therefore
a **board-specific fallback to preflight**, not a guaranteed post-DEVID fix.
Before an identity epoch, verify that the intended host exposes per-slot Gen1
control and that the still-working card enumerates in that slot at Gen1;
record the endpoint/root-port link state and retain an alternate host and
board-bound external SPI recovery path.

If the post-ID card is absent from PCI enumeration, this route cannot obtain
its required post-cold `20b5` capture or proceed through ordinary PCI flash
and validation. Do not waive that evidence gate or silently advance to the
VBIOS epoch. Any recovery on an alternate host or through external SPI needs
its own exact-card provenance and a fresh post-recovery capture before the
route can be rebased.

## Required evidence for each transition

An epoch advances only when all of these checks pass:

- the prior route-state bytes have canonical JSON and a valid internal model;
- a signed executor receipt binds their exact SHA-256, route, stage, plan,
  journal, attestation, complete pre-state digests and expected post-state;
- the receipt says `unambiguous-complete`, independent source-low is true, and
  neither controller poison nor an ambiguous attempt exists;
- the receipt completion time is at or after the exact baseline capture time
  and no more than 900 seconds after it;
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
unlock either the next request or another `advance` transition. The gate closes only when
`xray_epoch_validation.py` verifies canonical input, a closed evidence tree,
all required typed tests, all assertions, and sampled power envelopes as
`PASS`. The current gate requires validation manifest/report v2: collected
power traces are parsed and recomputed. Legacy v1 evidence is readable but
remains `INCOMPLETE` and cannot advance the route. The manifest must bind
the exact campaign, route, stage, MAIN/RIR, signed capture, signed receipt,
target identity, boot ID and prior validation digest. This functional gate
still retains `physically_validated=false` and cannot make execution eligible.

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
canonical target filename and byte size, board ID and every recovery digest in
the signed receipt. Any VBIOS change in a different epoch is rejected.

### Reviewed 80-GiB artifact identity

When the calculated target is 80 GiB, the v2 target schema requires exactly:

| Property | Required value |
|---|---|
| Filename | `A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom` |
| Size | 1,048,576 bytes |
| SHA-256 | `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c` |

The identity is repeated in the next-plan request and signed executor receipt.
For a 64- or 96-GiB target, the tracker rejects this 80-GiB identity and accepts
only a different basename/hash/size supplied for separate review. XRAY does not
redistribute the proprietary ROM; `firmware/` contains only verification
guidance plus a SHA-256 sidecar. Hash equality establishes byte identity, not
signature validity, board compatibility, authorization or safety.

The target and VBIOS receipt also bind `target_hbm_gib` and the exact SHA-256
of the reviewed candidate capacity projection. The epoch tracker does not
recompute FBP/FBIO/FBPA/ROP-L2 closure; it proves consistency with that bound
external artifact, not that an operator's capacity declaration is physically
correct. Candidate/full-report generation remains responsible for calculating
and validating the 64/80/96-GiB projection.

Target, route-state, plan-request, receipt and inspection schemas are v2 for
this binding. Old v1 signed artifacts are rejected; they are not migrated or
silently reinterpreted. The typed native-plan v2 VBIOS transaction continues to
bind authoritative pre/post image SHA-256 and size. Its internal execution
grammar intentionally does not trust a filename; the epoch route supplies the
human/audit basename binding around that byte-addressed transaction.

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

`next-plan-request` checks the baseline capture against the current UTC clock:
it refuses a future capture or one older than 15 minutes. `--now` accepts an
explicit timezone-aware time for deterministic offline replay and tests; its
output still has `execution_authorized=false` and must not be used to claim a
historical capture is current. To review an old route without emitting a new
plan request, use `inspect --state epoch-000.state.json --output -`.

If completed functional validation outlives that window, obtain a new signed
`baseline-refresh` capture from the same trusted exclusive live capture path.
Its payload must name the current stage, set `receipt_sha256` to `null`, set
`cold_power_cycle` to `false`, and set `prior_state_sha256` to the SHA-256 of
the exact canonical route-state file. It must also sign
`refresh_origin_capture_sha256`, the original stage-capture digest carried in
the baseline. The signed capture must preserve every
MAIN/RIR word, device, VBIOS, boot and power-cycle ID, helper digest and card
binding; it needs a new capture transaction ID and a later capture time. Then:

```sh
python3 tools/170hx_epoch_route.py refresh-baseline \
  --state epoch-001.validated.state.json \
  --capture epoch-001.refresh.signed.json \
  --trust-keyset epoch-trust.json \
  --trusted-keyset-sha256 <out-of-band-pin> \
  --output epoch-001.refreshed.state.json

python3 tools/170hx_epoch_route.py next-plan-request \
  --state epoch-001.refreshed.state.json \
  --output epoch-001.plan-request.json
```

Keep both old and refreshed route-state files. The refresh is refused while
functional validation is pending or after route completion. It does not
increment the epoch, assert that a cold cycle occurred, or authorize a write.
The refreshed state embeds the signed capture and pinned trust bytes so that
later state validation can recheck its signature and every captured field;
editing the refreshed timestamp, image or origin-capture digest alone is
rejected. The proof must name this exact campaign, route and card.
The capture attestor's statement still requires independent physical trust;
matching bytes and identifiers do not prove continuous hardware custody.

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
- The receipt-completion check is conservative: a transaction taking longer
  than 15 minutes after its baseline capture cannot be advanced by this v2
  route state, even if a separate owner revalidated the hardware during it.
  The signed receipt has no command-start timestamp or fresh pre-command
  capture that would let the offline tracker prove that case.
- After a lengthy functional validation, the last signed capture may be too
  old for the next request. The bounded `refresh-baseline` transition accepts
  a separately signed same-state live observation and preserves the original
  stage-capture anchor. This is an offline consistency check, not physical
  qualification of the capture helper, power state, or endpoint custody.
- No rollback, retry, cleanup-after-poison, timeout-as-absence, missing-to-zero,
  generic row writer, generic MMIO writer, or sacrificial canary behavior is
  present.
- Functional validation is structurally enforced, but the verifier cannot
  establish calibration, electrical truth, or independent reproduction merely
  from a content-closed bundle; those remain physical-evidence gates.
