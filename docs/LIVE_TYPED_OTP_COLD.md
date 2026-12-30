<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Source-typed OTP cold verification

`typed-otp-cold` is a read-only closure for a completed Console or CiMP typed
OTP journal. It does not fire a pulse. Its result conditionally establishes
that the exact physical MAIN row image persisted across the **operator-attested**
removal of slot and AUX power. It requires a later native capture in the cold
DSOV state, but it does not instrument the power rails or independently prove
the operator's attestation. It does not certify HBM, SM, ECC, media, PCIe, NVLink, or A100 identity
function. The typed execution path itself remains electrically unqualified.

The verifier keeps two images separate:

1. The held `DSOV=0` capture supplies the actual 512-row image used for every
   pulse's pre-image and final in-session readback. Its suffix may differ from
   the signed cold image. The journal's first event binds its file SHA-256.
2. The signed cold baseline is replayed with the typed operations and compared
   against a fresh helper-certified, coherent two-pass MAIN/RIR capture after
   complete measured power loss. All 512 MAIN rows, including die-ID rows,
   must match exactly; RIR must match the signed baseline.

The journal verifier rechecks the detached Ed25519 author and reviewer
signatures against the exact historical trust-policy bytes, signed tool and
backend hashes, source-specific setup order, one-shot tokens, each physical
pulse and its delta, Console FF step A then B, the final full MAIN digest, and
the terminal `PENDING_COLD_VERIFY` state. The recorded pulse time must precede
the signed expiry; an expired plan is never made current again for execution.
The native capture verifier requires the exact unbound card, helper ABI and
transaction envelopes. The card capture start and root generation timestamps
must follow the attested power-on time; both MAIN and RIR controller envelopes
must show cold DSOV=1. A held DSOV=0 capture cannot serve as post-cold evidence.
An operator power attestation is bound to the journal's final digest and the
signed post-cold identity. The power-off time must follow the journal terminal
event and precede the power-on time. A receipt is refused if the boot ID did
not change and the attestation does not document a measured slot-only power
cycle. These timestamps remain operator-attested rather than instrumented by
the verifier.

```sh
python3 -B 170HX-XRAY.py typed-otp-cold -- verify-cold \
  --intent /secure/card/typed-intent.json \
  --journal /var/lib/170hx-xray/otp/0000-01-00-0-example.jsonl \
  --held-state-capture /secure/card/held-2080-native.json \
  --post-cold-capture /secure/card/post-cold-native.json \
  --power-attestation /secure/card/power-cycle-attestation.json \
  --receipt /var/lib/170hx-xray/otp/0000-01-00-0-example.jsonl.cold.json

python3 -B 170HX-XRAY.py typed-otp-cold -- verify-receipt \
  --receipt /var/lib/170hx-xray/otp/0000-01-00-0-example.jsonl.cold.json
```

The receipt is created once with private permissions. Place it at exactly
`<journal>.cold.json` for the BDF journal scanner to recognize a closed typed
session. `verify-receipt` reopens the signed intent, journal, held capture,
native post-cold capture, and power attestation, and rechecks their contents.
An unresolved or poisoned transaction blocks a later OTP session. Feature
tests, planner no-op replay, and a separately reviewed next-epoch plan remain
necessary before any further irreversible operation.

This path has synthetic unit tests only; no real held `2080` or post-cold
converted `20b5` typed transaction was used to validate it.
