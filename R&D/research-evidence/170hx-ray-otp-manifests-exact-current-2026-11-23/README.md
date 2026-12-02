# Exact-current staged OTP manifests — 2026-11-23

This directory contains 40 sealed, hardware-inert manifests: ten candidate
profiles for each of the four installed CMP 170HX cards. They were compiled
from the exact-current same-capture candidate artifact:

```text
research-evidence/170hx-ray-specimen-plans-exact-current-level3-2026-11-23.json
SHA-256 d2a163eed2f9f341ba97d19ba329ebe95850afc8b6b4d0c244169273b39f5f1f
```

Each manifest was byte-attested against the corresponding pass-1 MAIN
(2,048 bytes) and RIR (32 bytes) exports in
`release-final-v2-unbound-core`. Every compiler and verifier invocation
succeeded. There are ten manifests per BDF and 40 total.

Every manifest was also run once through the hardware-inert state-machine
simulator and its hash-chained journal verifier. All 40 simulations reached
`COMPLETE`; 328 modeled commands had exactly 328 preceding durable one-attempt
tokens. No MMIO, ioctl, PCI, GPIO, subprocess, or hardware backend exists in
that simulator.

## Safety status

Every manifest has all of these values:

```text
executable = false
execution_authorized = false
hardware_backend_invoked = false
fresh_baseline_attestation.provided = true
fresh_baseline_attestation.complete = true
fresh_baseline_attestation.exact_main_match = true
fresh_baseline_attestation.exact_rir_match = true
```

The fresh-byte match closes the stale cross-capture planning gap for this
retained observation. It does **not** authorize a later pulse. A future real
attempt would still require a new same-session capture after a successful
glitch and immediately before programming, exact equality with the sealed
baseline, unique BDF/profile selection, electrical qualification, an external
source-low watchdog, a reviewed real ABI, a signed trust root, and explicit
final operator authorization.

The manifests contain 24 distinct blocker strings. Common hard blockers include
the absent qualified program-source voltage/polarity/routing, clock and pulse
timing, privilege-lowering sequence, official GA100 descriptor, cold-boot and
recovery proof, independent electrical review, and real kernel OTP ABI.

## Inventory

The number of proposed append rows varies by profile and card:

| Operation count | Manifest count |
|---:|---:|
| 1 | 8 |
| 2 | 4 |
| 3 | 4 |
| 5 | 8 |
| 6 | 1 |
| 8 | 2 |
| 9 | 1 |
| 16 | 1 |
| 18 | 4 |
| 19 | 1 |
| 20 | 4 |
| 21 | 2 |

These counts are exact encoded append operations, not a ranking of safety or a
recommendation to burn. Profile disagreements remain separate; they are not
merged into an invented consensus.

## Verification

Verify the retained file set:

```bash
cd research-evidence/170hx-ray-otp-manifests-exact-current-2026-11-23
sha256sum -c SHA256SUMS
```

Verify one manifest semantically:

```bash
python3 tools/170hx_otp_executor_spec.py verify \
  --manifest research-evidence/170hx-ray-otp-manifests-exact-current-2026-11-23/manifests/0000-01-00-0__specimen-80gb-hbm.json
```

`SHA256SUMS` SHA-256:
`b7bf60eeb2778fa6a442b10999a81c70e1c47e59f158b77f90ef7976ccc4af83`.
The manifest is an integrity record, not an authenticity signature.
