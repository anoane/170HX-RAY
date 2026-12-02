<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# DSOV qualification and pre-SW-IFF handoff

This chapter defines the evidence ladder between a future voltage-glitch
observation and a future reversible SW-IFF experiment. The implementation is
hardware-inert: it parses, simulates, hashes, and evaluates artifacts. It has
no voltage-control, reset, serial, GPIO, PMBus, MMIO, device-file, or OTP path.

## Why the stages are separate

A device presenting one interesting value is not enough to establish a stable
glitched state. A stable state is not enough to establish coherent reads. A
coherent read is not enough to make a reversible SW-IFF experiment safe. None
of those facts makes an OTP operation eligible.

XRAY therefore represents these as different fields:

| Stage | Offline meaning | What it does not prove |
|---|---|---|
| simulated Goldilocks | The classifier accepts a deterministic fixture | A pulse or physical device existed |
| glitch observed | A retained artifact claims the complete phenotype | Producer authenticity or electrical validity |
| DSOV held | Multiple retained samples claim the same DSOV=0 state | Persistence through reset or power removal |
| read-qualified | Complete double-pass MAIN/RIR/register claims agree | Official field semantics or write safety |
| SW-IFF sandbox eligible | Offline save/candidate/restore hashes close | A live SW-IFF load can be attempted safely |
| SW-IFF execution eligible | Always false in this implementation | Live authority |
| burn eligible | Always false in this implementation | OTP authority |

The words “glitch observed,” “DSOV held,” and “read-qualified” describe the
internally coherent claim carried by a `retained-observation` artifact. The
result also states `physical_evidence_authenticated=false`. That prevents a
locally authored JSON file from becoming independent physical proof.

## Qualification artifact

`170hx-xray-dsov-qualification-v1` binds one exact campaign and target. It
contains:

- campaign SHA-256, BDF, and baseline MAIN IDV2;
- source kind and transcript SHA-256;
- 2–16 ordered hold samples with strictly increasing timestamps;
- link/controller/DSOV/CRC/device state and state/capture hashes;
- two MAIN, RIR, and register pass hashes, two distinct bound capture hashes,
  and the exact MAIN row count;
- SW-IFF baseline, candidate, and restore image hashes; and
- a mandatory hardware-inert authority object.

The authority object must be exactly:

```json
{
  "execution_authorized": false,
  "hardware_transport": "absent",
  "pulses_issued": 0,
  "writes_performed": 0
}
```

Any extra key, reordered sequence, non-increasing timestamp, target/campaign
mismatch, malformed digest, or nonzero authority counter is rejected.

## Structural gates

The phenotype requires every sample to show a present link, a certain and idle
controller, DSOV=0, CRC `0x55`, device ID `0x2080`, and a bound capture. A held
state also requires the state digest to remain identical across the window.

Read qualification requires the held state, 512 MAIN rows, a declared complete
double pass, and equal digest pairs for MAIN, RIR, and the selected register
snapshot. The two pass-capture hashes must be distinct and must also identify
two of the bound hold-sample captures; repeated or detached artifacts are
refused. Equal hashes prove byte agreement for the supplied artifact only.

The offline SW-IFF sandbox gate requires:

```text
restore_image_sha256 == baseline_image_sha256
candidate_image_sha256 != baseline_image_sha256
mode == offline-review-only
```

It does not load the candidate or restore image. The separate SW-IFF sandbox
owns save/apply/readback/restore simulation and must keep its live-execution
verdict false until a later, independently reviewed hardware transport exists.

## Deterministic negative experiments

The inert simulator can inject link loss, controller uncertainty, DSOV
reassertion, CRC drift, device-ID drift, held-state drift, double-pass split,
or restore mismatch. Each fixture is deterministic for a campaign digest and
closes the earliest affected gate. This supports regression tests without
teaching the tool to issue a pulse.

```bash
python3 tools/170hx_glitch_campaign.py dsov-simulate campaign.json \
  --fault none --output dsov-ok.json
python3 tools/170hx_glitch_campaign.py dsov-simulate campaign.json \
  --fault dsov-reasserted --output dsov-negative.json

jq '.artifact' dsov-ok.json > dsov-artifact.json
python3 tools/170hx_glitch_campaign.py dsov-evaluate \
  campaign.json dsov-artifact.json --output dsov-evaluation.json
```

## Future physical evidence gates

The software can prepare formats and rejection behavior, but it cannot close:

1. measured rail/reset waveforms bound to the exact board, VRM, adapter, and
   firmware;
2. a held `2080` specimen with independently captured DSOV=0;
3. live double-pass MAIN/RIR/register acquisition under exclusive ownership;
4. restore behavior after a reversible SW-IFF experiment;
5. controlled link/reset/power failure at each transition; or
6. independent reproduction on another specimen and bench.

Until those gates exist, the proper next step after an offline pass is review,
not execution. OTP remains outside this chapter.
