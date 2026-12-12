<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Post-epoch functional validation

`xray_epoch_validation.py` defines a strict, hardware-inert evidence contract
for every cold route epoch. It validates results produced by external test
harnesses; it does not start a benchmark, open a GPU, set a power limit, reset a
card, inject an ECC error, or infer a pass from a filename.

## Required coverage

A complete epoch contains all of these typed tests:

| Domain | Required tests |
|---|---|
| HBM | full-range/new-range address walk and anti-alias; walking/fixed/random/retention data; ECC state, scrub and counters |
| SM | exact SM-ID enumeration and per-ID exercise; FP64/FP32/TF32/FP16/BF16, INT64/32/8/4, tensor, load/store, atomics and barriers |
| PCIe/P2P | endpoint and upstream-root capability, negotiated speed/width and AER state; direct-peer and host-staged chunk sweeps with latency, bandwidth and integrity |
| GDS/storage | selected GPU/NVMe identities and link capabilities; verified direct-storage path, file-size sweep, latency, bandwidth and integrity |
| NVLink | expected per-link training/error state and bidirectional traffic/bandwidth/latency |
| MIG | mode enable/disable, profile enumeration, GI/CI create/destroy and isolation |
| Media | known-answer NVDEC, NVJPG and OFA workloads with output hashes |
| ECC | correctable/uncorrectable injection behavior and counter transitions |
| Envelopes | power, graphics/SM/memory clocks, GPU/HBM/hotspot temperatures and throttle state |
| Stability | duration-bound continuity, XID/AER/ECC/data checks and repeated genuine cold boots |

Each test has an exact assertion vocabulary. Missing, extra, duplicate or
unknown assertions are rejected rather than silently ignored. A declared
`PASS` is invalid if any required assertion is not `PASS`.

## Binding and artifact closure

The manifest binds one exact PCI/card identity, route/campaign/epoch, complete
cold state identity, capture, cold receipt, cold-power attestation, boot ID and
prior epoch receipt. Every test repeats the derived epoch-binding digest.

Tools, commands, parameters, measurements, logs, assertions and power traces
are referenced by SHA-256 and size. `verify` walks one evidence root without
following symlinks, rejects missing or unmanifested files, and streams every
file through SHA-256. A structurally valid declaration without byte
verification is not physical proof.

## Power contract

All power quantities are integer milliwatts. Every test records the requested
limit. An executed test additionally records:

- observed limit minimum, maximum and average;
- draw minimum, maximum and average;
- sample count and interval;
- the content-addressed raw trace.

The validator checks ordering, minimum sample count, interval equality and
allowed limit drift. For a collected trace, the minimum elapsed span implied
by its sample count and interval must fit inside the test duration. A
blocked/skipped/not-supported test may state
`not-collected`, but all sampled values must then be null and its overall epoch
cannot pass.

The validator hashes the raw power trace as an artifact; it does not parse the
trace to recompute the declared count, extrema or average. These remain
reported measurements requiring an independent trace review and calibrated
acquisition. A package `PASS` is not electrical or physical validation.

## Commands

Emit the full test/assertion catalog:

```sh
python3 tools/170hx_validate_epoch.py schema --output validation-schema.json
```

Validate declarations without claiming their artifact bytes were checked:

```sh
python3 tools/170hx_validate_epoch.py inspect epoch-validation.json \
  --output epoch-inspection.json
```

Canonicalize a reviewed draft, then verify exact manifest closure:

```sh
python3 tools/170hx_validate_epoch.py canonicalize draft.json \
  --output epoch-validation.json

python3 tools/170hx_validate_epoch.py verify epoch-validation.json \
  --evidence-root /absolute/path/to/evidence-root \
  --output epoch-validation-report.json
```

`overall_status=PASS` requires canonical input, every manifested byte, all
twenty-two test families and every typed assertion to pass. `INCOMPLETE` and
`FAIL` never set `functional_validation_complete`. Even a complete functional
bundle retains `physically_validated=false`: artifact closure cannot by itself
prove laboratory calibration, electrical behavior or independent
reproduction. The report always retains
`hardware_access_performed=false` and `execution_authorized=false`.

## Limits

This layer validates evidence packaging and consistency, not the scientific
quality of a benchmark implementation. Tool binaries and result bytes are
bound, but their correctness still needs source review, calibration and
independent reproduction. A power-cycle attestation is content-addressed; the
validator cannot observe the rails itself. Electrical and independent-team
requirements remain in `PHYSICAL_EVIDENCE_PROGRAM.md`.
