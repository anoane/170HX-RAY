<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 4 adapter transcript time-order regression, 12 December 2026

## Finding

The hardware-inert adapter replay in
[xray_glitch_adapters.py](../../xray_glitch_adapters.py) validated each
response with the base campaign parser but did not pass the previous
response's observation time. Unlike the base `verify_telemetry()` path, it
therefore accepted a two-attempt transcript whose second `observed_utc` was
equal to or earlier than the first. When the second response had a declared
Goldilocks observation, `verify_transcript()` returned
`successful_glitch=true`. The response and whole-transcript SHA-256 values
could be recomputed, so those hashes did not detect the temporal mismatch.

## Correction and evidence

Adapter replay now carries the preceding accepted `observed_utc` into
`bench.parse_sample()`, which requires a strict increase. The new
[regression](../../tests/test_glitch_adapters.py) starts with a valid
adaptive-3D ordinary-then-Goldilocks loopback, changes the second timestamp
to either the first timestamp or campaign creation time, reseals both
unkeyed hashes, and requires refusal in each case. The unchanged valid
two-response loopback remains accepted.

```text
python3 -m unittest -q tests.test_glitch_adapters tests.test_glitch_bench tests.test_glitch_raw_evidence
Ran 52 tests — OK
```

Ruff `E4,E7,E9,F` passed for the adapter module, `E7,E9,F` passed for the
adapter test (E402 was excluded because of its two pre-existing dynamic
imports), and both files passed Ruff formatting. No live transport, GPU, VRM or OTP
operation was run. The accepted loopback still records zero pulses and
returns `eligible_to_burn=false` and `execution_authorized=false`. A caller
able to rewrite a transcript can also rewrite its times and hashes, so this
check supplies internal ordering consistency, not a trusted clock, physical
provenance or a qualified Goldilocks specimen.
