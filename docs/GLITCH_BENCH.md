<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Glitch-bench campaign framework

The Phase-4 framework is deliberately hardware-inert. It compiles and audits
campaigns, creates deterministic candidate points, classifies supplied
observations, and verifies hash-chained telemetry. It has no serial, USB, GPIO,
PMBus, I2C, MMIO, device-file, socket, or subprocess transport capable of
issuing a voltage pulse.

This boundary is intentional. A useful campaign model can be reviewed and
tested before an adapter implementation is allowed anywhere near the OTP
executor.

## Supported adapter profiles

Campaigns use one of four typed identities:

- `pico2`
- `pico`
- `esp32`
- `pmbus`

The type alone is not a binding. Every campaign also requires the exact adapter
serial and hardware revision plus SHA-256 digests for adapter firmware, host
tool, and transport profile.

The target side is bound by full PCI identity, board ID/revision, VRM model,
baseline capture digest, and baseline MAIN IDV2. Separate digests bind the
board, VRM, waveform, classifier, and reset profiles.

`xray_glitch_adapters.py` adds a second, exact adapter-profile envelope. Its
campaign digest binds the complete target and strategy, while byte-for-byte
copies of the campaign adapter and binding objects prevent a profile from being
silently reused with another adapter, firmware, host helper, transport, board,
VRM, waveform, classifier, or reset profile. The profile also binds a protocol
family/version, native request/reply limits, telemetry requirements, and a
nonce-seed digest. Its execution declaration must be exactly
`compile-replay` / `hardware_transport=absent`.

The compatibility matrix is deliberately narrow:

| Campaign adapter | Allowed protocol families |
|---|---|
| `pico2` | XRAY canonical v1; retained portz3r0 line observations |
| `pico` | XRAY canonical v1; retained RP2040 Wire Protocol 3 replies |
| `esp32` | XRAY canonical v1; retained `esp32-ga100vfi` 0.5.11 observations |
| `pmbus` | XRAY canonical v1 only |

The observation families are parsers, not wire clients. In particular, PMBus
support here means a typed, hash-bound artifact model; there is no PMBus
request encoder or bus access. A protocol family cannot be paired with the
wrong adapter type, and a native observation cannot be attached to an
incompatible family.

## Strategies

`fixed` describes one exact delay, width, voltage, and reset offset.

`adaptive-3d` describes bounded integer axes for delay, width, and voltage.
The inert compiler supports lexicographic and center-out ordering. It does not
claim a physical feedback controller; supplied observations stop the simulated
campaign under the same fail-stop policy a future adapter must implement.

`reset-overlap` adds a signed overlap axis and exact reset assert/release times.
All units are explicit integer nanoseconds or millivolts. Floating-point values
are forbidden.

## Mandatory stop semantics

The exact stop list is:

```text
goldilocks
partial
timeout
link-loss
controller-uncertain
```

No additional sample is accepted after any of these outcomes. A campaign also
stops after its configured consecutive-ordinary limit. The classifier gives
link/controller uncertainty precedence over phenotype classification.

A `goldilocks` sample currently requires a present link, certain/idle
controller, complete adapter telemetry, DSOV=0, CRC `0x55`, device ID `0x2080`,
and a bound capture digest. This is a phenotype definition, not permission to
program.

Every result keeps the two verdicts separate:

```json
{
  "successful_glitch": true,
  "eligible_to_burn": false
}
```

Eligibility remains false because this framework does not verify electrical
qualification, two-person native-plan approvals, exact-current kernel device
ownership, durable poison state, typed OTP policy, or the physical programming
source.

## Telemetry

Every sample and emitted event contains:

- campaign digest and contiguous attempt/sequence;
- observation timestamp;
- the exact compiled parameters;
- adapter connection, certainty, sequence, and completeness state;
- link/controller, DSOV, CRC, device ID, capture digest, and notes;
- inferred outcome;
- previous-event digest and current event digest.

The verifier rejects missing/reordered events, campaign changes, parameter
changes, and any hash-chain mutation.

## Adapter frames and replay transcripts

`adapter-compile` turns each exact fixed, adaptive-3D, or reset-overlap point
into an adapter-neutral canonical JSON frame. A frame contains a contiguous
attempt and sequence, a deterministic nonce bound to campaign/profile/attempt
and the previous frame digest, exact candidate parameters, waveform/reset
profile digests, and this mandatory transport state:

```json
{"present": false, "sent": false, "device_path": null}
```

Responses bind the frame digest and nonce and add typed fields for adapter
identity, connection/controller state, link/DSOV/CRC/device observations, ADC
sample period/count/minimum/average/maximum/trace digest, reset-edge
observations and exact reset timing, and a normalized native observation.
Frame, response, and whole-transcript digests use separate hash domains.

The additional automatic stop reasons are `disconnect`, `profile-mismatch`,
`firmware-mismatch`, `sequence-uncertain`, and `telemetry-incomplete`.
Malformed or out-of-order data is not converted into a trusted result: replay
fails closed with an error, so no following response is consumed. Rehashed
artifacts still undergo all campaign/profile/type/order/stop checks.

These are unkeyed SHA-256 integrity and deterministic replay bindings, not
authentication or a global anti-replay ledger. A party able to rewrite an
artifact can recompute its hashes. Authorization belongs to the separately
signed native-plan and sealed-kernel work; adapter replay never grants it.

The deterministic loopback adapter exercises the complete frame/response
path. It records zero pulses and zero writes, makes no device call, and always
leaves `eligible_to_burn=false` and `execution_authorized=false`, including for
a simulated Goldilocks result.

## Retained public observation shapes

The strict observation-only parsers were reconciled to these retained primary
sources:

- `portz3r0/pico-ga100vfi-console` commit
  `2a07acca721723a2a29f0f014e54d250db41a9ee`,
  `docs/PROTOCOL.md` and `firmware/pwmvid.c`;
- `JosiahWhite/rp2040-glitch-tool` commit
  `09f26ef2021dcc65792ff0bc074b07f55e3f378e`,
  `docs/protocol.md` and `protocol.c`;
- `sayhellotojungle/esp32-ga100vfi` commit
  `f832f54f0b2babc041956565b376e46ab8345b89`,
  `main/main.c`, `main/protocol.c`, and `main/glitch_plan.h`.

They parse already-retained output only. They do not emit `g`, Wire Protocol 3,
UART, HTTP, I2C, or PMBus requests. The source commits document syntax, not
electrical correctness or XRAY execution eligibility.

## Commands

```bash
python3 tools/170hx_glitch_campaign.py schema --output schema.json
python3 tools/170hx_glitch_campaign.py inspect campaign.json --output inspection.json
python3 tools/170hx_glitch_campaign.py plan campaign.json --output points.json
python3 tools/170hx_glitch_campaign.py simulate campaign.json \
  --samples observations.jsonl \
  --telemetry telemetry.jsonl \
  --output result.json

python3 tools/170hx_glitch_campaign.py adapter-schema \
  --output adapter-schema.json
python3 tools/170hx_glitch_campaign.py adapter-inspect \
  campaign.json adapter-profile.json --output adapter-inspection.json
python3 tools/170hx_glitch_campaign.py adapter-compile \
  campaign.json adapter-profile.json --output inert-frames.json
python3 tools/170hx_glitch_campaign.py adapter-loopback \
  campaign.json adapter-profile.json \
  --outcome ordinary --outcome goldilocks --output loopback.json
jq '.transcript' loopback.json > transcript.json
python3 tools/170hx_glitch_campaign.py adapter-replay \
  campaign.json adapter-profile.json transcript.json --output replay.json

python3 tools/170hx_glitch_campaign.py parse-native \
  --format portz3r0 retained-pico-output.txt --output pico-observation.json
python3 tools/170hx_glitch_campaign.py parse-native \
  --format rp2040-wire3 retained-wire3-reply.jsonl --output pico-observation.json
python3 tools/170hx_glitch_campaign.py parse-native \
  --format esp32-0.5.11 retained-esp32-output.txt \
  --output esp32-observation.json
```

There is no `execute`, `pulse`, `flash`, `serial`, or `pmbus-write` command.
Future live adapters must live behind the sealed kernel transaction and native
authorization architecture, not be added as a permissive option to this tool.
No command in this tool opens serial/USB/I2C/PMBus/GPIO, flashes firmware,
touches a device file, launches an adapter helper, or issues a reset/voltage
pulse.

## Qualification still required

The framework does not close the physical-evidence phase. Each board/VRM and
adapter revision still needs scope-qualified waveforms, source-low interlocks,
power-loss testing, stop-condition validation, held-2080 capture, and
independent reproduction. “Successful glitch” must remain distinct from
“eligible to burn” even after a live adapter exists.
