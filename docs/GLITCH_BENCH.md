<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Glitch-bench campaign framework

## December 26 pinned CiMP numerical planners

`cimp-catalog` and `cimp-trough-replay` in `tools/170hx_glitch_campaign.py`
expose the MIT pure numerical planners from CiMP `5ae5a44`. The source and
bundled hashes/license are retained in `third_party/cimp_hunter_5ae5a44`.
5,120 source proposals and resulting states matched native code. All five
source modes are represented, with 512-observation bounds, exact profile
digests and terminal-state refusal. Source fast3d can propose a 420-us delay
against a 400-us bench bound; XRAY refuses it. A stalled hold stays partial
despite CiMP telemetry's more permissive label. These numerical ports issue
no pulse and provide no live campaign controller or burn eligibility.

No new MP2888B vendor-bitfield map was found. The six profile words remain
undecoded; their capture/restore roles and existing E1 handback modes are
catalogued separately from electrical qualification. See the [complete
strategy and VRM audit](../R&D/research-evidence/glitch-vrm-delta-2026-12-26.md).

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
| `pico2` | XRAY canonical v1; retained portz3r0 two-line and timing1 observations |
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

The [November 27 lab-results report](https://cmp.wiki/w/index.php?title=Voltage-glitch_unlock:_lab_results_and_fuse_findings&oldid=2685)
describes one card that opened with a measured restore write crossing reset
release. It also reports substantial differences between commanded voltage and
the measured NVVDD trough, a distinct first shot after boot, and a zero
option-shadow sentinel before SENSE in a genuine held candidate. These are
card-specific observations: an eventual live reset-overlap adapter needs a
qualified rail-sense lead, exact board/VRM/firmware and first-shot binding, and
same-frame DSOV/CRC/PLM/FUSECTRL/controller classification. A zero sentinel
alone is not poison proof. The current strategy remains hardware-inert and
still stops at the first partial state. See the [dated tuning recheck](../R&D/research-evidence/goals_glitch_tuning.md).

### December 10 source recheck

The December 6 [console revision](https://github.com/portz3r0/pico-ga100vfi-console/tree/5575e2d93bf3)
adds per-shot VRM receipt checks, a `0xfffffefe` near-miss sentinel, a
boot-keyed shot ledger, and software timing stamps. The receipt proves that a
register reply was observed, not that the physical rail dipped; the timing
stamps do not measure the reset edge or NVVDD waveform. The ledger is not
durable per-card authority: it is keyed by host boot ID, can mix cards, and
continues after persistence failures. Its tolerance of five consecutive BADF
reads and continued shots after a near miss are not imported into XRAY's
fail-stop classifier. The console's push2/push3 hardware-alarm port is still
documented as unqualified in that revision.

A [December 6 single-card report](https://cmp.wiki/wiki/Voltage-glitch_unlock:_practical_tips)
describes shortening a requested pulse from 137 to 120 microseconds to avoid
PMBus command collisions, followed by a shallower voltage sweep. The result
is a useful hypothesis for that VRM and firmware build, not a transferable
timing tuple. `esp32-ga100vfi`'s December 5 Gen1 link selection may reduce
retrain time, but its own guide says the speedup has not been measured. A
repeatable contact jig such as [CMP-Pogo](https://github.com/Sacha-FALL/CMP-Pogo)
may reduce fixture variability; its repository provides no timing traces or
success-rate measurement. Keep exact card/fixture/VRM/firmware and measured
rail/reset telemetry bound to every candidate point.

The December 6 console timing build adds `timing i=...` lines between the echo
and the newline-terminated completion. `parse-native --format portz3r0`
recognizes the original two-line reply as `portz3r0-glitch-done-vcurrent` and
the timing build as `portz3r0-timing1-line-v1`. The latter requires one echo,
9–42 contiguous ordered timing steps, one scheduled reset assertion and
release, and one complete final line. It rejects blank, duplicate, malformed,
and truncated lines. The timing fields are **software-call timestamps** in
microseconds. They are never substituted for electrical edge or rail data.
The separately bound `portz3r0-timing1-observation-v1` adapter profile requires
`protocol.version=lab-psr1-timing1`; the older profile continues to accept
only the older reply shape. Both parsers are read-only and preserve the raw
reply digest. Source: [console protocol at `5575e2d`](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/docs/PROTOCOL.md#L38-L62).

A [December 8 ground-fault report](https://cmp.wiki/wiki/Voltage-glitch_unlock:_practical_tips)
traced one unusually difficult card to a bad common ground. Earlier reports
say I2C traffic can still appear with an unreliable ground, so a responding
controller is not a continuity test. A future live preflight should record
fixture and ground continuity before attributing repeated misses to pulse
parameters. The wiki also reports a slow single-pulse ramp and partial-CRC
guided sweeps on a few cards; these are candidate search priors with no
portable success-rate estimate.

### December 13 user-supplied 71-card aggregate

A [new field-report audit](../R&D/research-evidence/goldilocks-71-card-field-report-2026-12-13.md)
records reported settings for 69 of 71 unlocked cards and checks the yield
arithmetic. The eight disclosed parameter groups cover 45 settings with the
short notation `p=1,d=0`; 24 other settings and all failed attempts are
undisclosed. Thus the claimed exact 65.2% share and three-tuple count cannot
be independently reconstructed, and no per-attempt hit rate is available.
The notation probably refers to requested dip/restore voltages, pulse count,
width and delay, but the original tool, firmware, board/VRM profile and full
waveform are not bound. Its common 78–100 µs widths differ from the older
console seed; do not copy them into a live default or treat their frequency
as a safety qualification. XRAY's inert grammar does not encode the restore
voltage or pulse count needed to represent these tuples losslessly.

### December 29 six-die single-pulse claim

The [owner-supplied six-die report](../R&D/research-evidence/single-pulse-six-die-report-2026-12-29.md)
claims a cluster near one pulse, `t_dip=+50 µs`, `delay≈117 µs`,
`pw≈196 µs` and requested `v_dip≈355 mV`. No original date, per-die
transcript, failed-shot count, firmware/VRM binding or measured trace was
supplied. It is a candidate family, not a population-wide pulse rule.

In the pinned Pico firmware, the dip *command* is scheduled at
`t_dip − delay = −67 µs`, before requested `PEX_RST` release. Its restore
command is at `+129 µs`; the physical rail edge is unmeasured. The requested
355 mV quantizes to VID code 57, nominally 356.25 mV. Do not equate this
with the console's separate **unverified** 365 mV Lab preset. The newer
Allspark 43-card model also reports three-pulse successes when one pulse
overlaps the critical instant, superseding an older blanket “single pulse
only” inference. CiMP's default three-pulse family remains a distinct
source observation. `t_dip` and the Pico rail-lead `delay` are coupled
through their difference; XRAY's generic `delay_ns` is not that rail-lead.
Any repeat trial still stops on partial, poisoned, timeout, link-loss or
controller-uncertain outcomes.
XRAY 4.6.6 exposes a separate hardware-inert `pico-timing-review` command for
the nominal Pico schedule; it does not convert the tuple into a live campaign
or resolve the missing restore, board and waveform evidence.

### December 15 first-shot and post-burn evidence

A user-supplied 14 December Discord account reports a card whose apparent
`under -> lost` wall hid a disturbed *first* shot: the first shot stopped the
boot, but its cell had no counted parked shots. This tally hazard is now
implemented and tested in [CiMP `b6ff1c1`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/commit/b6ff1c168a06b7cda969863da72536e41ed2f637):
its [method guide](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/b6ff1c168a06b7cda969863da72536e41ed2f637/docs/METHOD.md#L30-L55)
separates the initial PWM-VID shot from later PMBus-held shots, and its
[tally regression](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/b6ff1c168a06b7cda969863da72536e41ed2f637/tests/test_hunter.py#L682-L729)
flags a cell with an uncounted first-shot stall/loss and zero counted shots.
That proves the source's counting rule, not the reported card's electrical
outcome. A shallow conditioning shot can make later samples comparable on
that bench; it is not a universal voltage or success recipe.

A separate user-supplied Card #4 postmortem reports that after a first burn,
the apparent sweet spot shifted with a roughly 3.7 °C change in die-to-VRM
thermal offset. It also reports adjacent MP2888B VID codes 6.25 mV apart,
one-code firmware dither and a faster recovery slew before a second held
frame. The described 1,961-shot ledger and rail traces were not supplied
here. Treat the temperature shift, half-code interpretation and reported
success as one-card observations, not validated waveform calibration or a
default for another card.

For every future shot, retain the card/VRM/firmware identity, boot ID and shot
index, first/parked/conditioning state, requested millivolts **and encoded VID
code**, measured NVVDD trough and trace digest, sensor identity and
temperature, reset-edge and PMBus timing, and the complete same-frame
classifier readout. Compare first shots only with equivalent first-shot
states, and keep conditioning shots outside the target-cell denominator.
Do not infer a new timing, temperature gate or voltage default from either
report. The current XRAY campaign and adapter remain hardware-inert.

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
Any readable CRC status other than `0x55` is a `partial` stop even if DSOV
remains one and the device still enumerates as `20c2`. This covers the reported
`0x57`/`0x75` partial-block reads without calling them ordinary misses.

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

## DSOV qualification ladder

The complete contract and evidence boundaries are in
[`DSOV_QUALIFICATION.md`](DSOV_QUALIFICATION.md).

The DSOV section models the handoff between a future successful glitch and a
future SW-IFF experiment without pretending that an offline simulation touched
a card. The `170hx-xray-dsov-qualification-v1` artifact binds:

- the exact campaign digest, target BDF, and baseline MAIN IDV2;
- a simulation or retained-observation source and transcript digest;
- two to sixteen strictly ordered, timestamped hold samples;
- link, controller certainty/idle state, DSOV, CRC, device ID, state digest,
  and capture digest for every sample;
- two complete MAIN, RIR, and register readback-pass digests, bound to two
  distinct hold-sample capture digests; and
- an offline-only SW-IFF baseline/candidate/restore triple.

The evaluator reports separate stages instead of one overloaded success bit:

```text
simulated Goldilocks phenotype
claimed glitch observed (retained artifact only)
simulated DSOV hold
claimed DSOV held (retained artifact only)
double-pass read-qualified (retained artifact only)
offline SW-IFF sandbox eligible
SW-IFF hardware execution eligible = false
burn eligible = false
```

For a held-state structure, every sample must retain a present link, certain
and idle controller, DSOV=0, CRC `0x55`, device ID `0x2080`, and the same state
digest. Read qualification additionally requires 512 MAIN rows, a declared
complete double pass, and equal MAIN, RIR, and register pass pairs. The SW-IFF
sandbox stage requires exact baseline restoration and a candidate distinct from
the baseline. It qualifies only an offline save/apply/readback/restore model.

`source.kind=retained-observation` does not authenticate the producer or prove
the electrical event. It changes the vocabulary from `simulated_*` to the
structural retained-evidence stages, while `physical_evidence_authenticated`
and every execution verdict remain false. Independent waveform evidence,
live ownership, a sealed transport, and an independently reproduced specimen
remain outside this module.

The deterministic simulator supports these injected negative cases:

```text
link-loss
controller-uncertain
dsov-reasserted
crc-drift
device-drift
state-drift
readback-split
restore-mismatch
```

Each closes the earliest affected stage and still records zero pulses and zero
writes. This makes failure policy testable before physical experimentation.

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
changes, timestamps before campaign creation, non-increasing timestamps, and
any hash-chain mutation. CLI inputs are bounded regular files opened without
following the final symlink; generated files are atomic mode-`0600`,
no-overwrite outputs.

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
artifacts still undergo all campaign/profile/type/order/stop checks, including
strictly increasing observation timestamps across responses. This rule is
relative to the supplied campaign clock; it does not authenticate real time.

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
  `docs/PROTOCOL.md` and `firmware/pwmvid.c` for the legacy reply; commit
  `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` for the timing-build reply;
  `e3e4f28a1a69369aebe9bfe7ce34f0eb14f6761b` for the 2.0 hunt and
  `160ae9a518e1b96299ed14c429a21f5ecf0de369` for the audited public HEAD;
- `JosiahWhite/rp2040-glitch-tool` commit
  `09f26ef2021dcc65792ff0bc074b07f55e3f378e`,
  `docs/protocol.md` and `protocol.c`;
- `sayhellotojungle/esp32-ga100vfi` commit
  `f832f54f0b2babc041956565b376e46ab8345b89`,
  `main/main.c`, `main/protocol.c`, and `main/glitch_plan.h`.

They parse already-retained output only. They do not emit `g`, Wire Protocol 3,
UART, HTTP, I2C, or PMBus requests. The source commits document syntax, not
electrical correctness or XRAY execution eligibility.

XRAY also reviews a parsed console reply as a **reported controller ACK**, not
as a measured voltage dip. A missing password indication, unexpected MP2888B
mode word, failed PMBus/timing step, or near-zero debug-build rail average
causes `controller-uncertain` during offline transcript replay, even when the
separate observation claims Goldilocks. The expectation is `0xc2fa` while
PMBus mode is held (`revert=0`) and `0xc2ea` after the firmware's PWM-VID
hand-back (`revert=1`). Software-call timestamps do not prove physical rail or
reset-edge timing. A valid ACK never grants burn eligibility.

The console's `0xfffffefe` privilege-mask sentinel is recorded as a partial
state only. Its `shot-ledger.json` counts classified and lost shots but does
not establish a total of physical pulses; it also suppresses ledger write
errors and pools cards under one host boot ID. XRAY's ledger review therefore
never infers that another shot is safe. XRAY's separate first-shot auditor
retains card and boot identities for supplied attempt logs.
`goldilocks.jsonl` can yield a newest exact-serial winner *clue*, but the
console record lacks board, VRM, firmware and waveform digests; XRAY does not
automatically schedule it. The new one-user short single-pulse recipe in
`adaptive.py` is retained as a versioned hypothesis and never compiled into
an executable campaign without separate board-specific qualification. The
console's 0xBADF poison-flap continuation is not adopted: XRAY remains
fail-stop on controller uncertainty.

The separate [retained raw binding checker](GLITCH_RAW_BINDING.md) now
reparses supplied reply bytes and checks a normalized ADC CSV against the
claimed digest, sample grid and statistics. It accepts no physical provenance
or raw oscilloscope export, so even `BYTE_SEMANTIC_MATCH` leaves electrical
qualification and burn eligibility false.

## Commands

```bash
python3 tools/170hx_glitch_campaign.py schema --output schema.json
python3 tools/170hx_glitch_campaign.py inspect campaign.json --output inspection.json
python3 tools/170hx_glitch_campaign.py plan campaign.json --output points.json
python3 tools/170hx_glitch_campaign.py simulate campaign.json \
  --samples observations.jsonl \
  --telemetry telemetry.jsonl \
  --output result.json

python3 tools/170hx_glitch_campaign.py dsov-simulate campaign.json \
  --fault none --output dsov-simulation.json
jq '.artifact' dsov-simulation.json > dsov-artifact.json
python3 tools/170hx_glitch_campaign.py dsov-evaluate \
  campaign.json dsov-artifact.json --output dsov-evaluation.json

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

The [20 December source review](../R&D/research-evidence/upstream-refresh-2026-12-20.md)
confirms that CiMP's first-shot trap tally, shallow conditioning option,
short-dip candidates, overlap inference and poisoned-cell pruning are now in
its public code. XRAY's separate offline first-shot auditor can identify
missing first shots and conditioning/probe partitions in supplied JSONL;
its strict campaign and adapter transcript do **not** yet carry boot index,
shot role, or measured-versus-inferred overlap provenance. A conversion from
CiMP telemetry must preserve those distinctions, not collapse a warm-up shot
into a normal probe denominator. The 400 mV conditioning shot and overlap
heuristics are source-tested operations, not portable voltage/timing defaults.

[CMP-Pogo's December 16 guide](https://github.com/Sacha-FALL/CMP-Pogo/blob/130f8ce248258e998649dd8c8a1c7d714f94bf4d/README.md)
adds contact alignment, ground and optional NVVDD monitor points. Those are
fixture preflight ideas; its new README gives no rail trace or success-rate
measurement. Its CC BY-NC-ND assets are not copied into XRAY.

The framework does not close the physical-evidence phase. Each board/VRM and
adapter revision still needs scope-qualified waveforms, source-low interlocks,
power-loss testing, stop-condition validation, held-2080 capture, and
independent reproduction. “Successful glitch” must remain distinct from
“eligible to burn” even after a live adapter exists.
