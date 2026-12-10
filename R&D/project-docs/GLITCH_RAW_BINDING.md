<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Retained glitch reply and ADC trace binding

Status: **offline byte/semantic check only**. The
[`xray_glitch_raw_evidence.py`](../../xray_glitch_raw_evidence.py) verifier and
[`verify_glitch_raw.py`](../../tools/verify_glitch_raw.py) CLI do not contact an
adapter or GPU. They accept caller-supplied campaign, profile, response, raw
reply and normalized sampled trace files. `BYTE_SEMANTIC_MATCH` is not a
physical-origin, Goldilocks, source-low, electrical-qualification or OTP
eligibility verdict.

## Checked inputs

- The response's canonical domain hash, exact outer field set, campaign and
  profile digests, adapter identity, attempt/sequence, command/nonce digest
  shapes and native format allowlist are checked. The exact compiled frame
  and existing response validator also check ADC/profile requirements,
  waveform binding, nonce/frame equality and the declared outcome against
  the supplied observation. The complete prior-response transcript chain is
  a separate check in `verify_transcript`; this verifier does **not** run it
  or claim a live transport.
- The raw reply's SHA-256 is checked, then the retained bytes are independently
  parsed. The entire typed `native_observation` claim must equal the parser's
  output under canonical JSON comparison. Supported parsers are the pinned
  portz3r0 legacy and timing replies, RP2040 Wire Protocol 3 and ESP32
  v0.5.11 line format. Loopback and PMBus capture claims have no independent
  physical reply parser here and are refused as review-only.
- The normalized ADC file is exact ASCII CSV with header
  `time_ns,millivolts`, a final LF and one sample per line. Time starts at
  zero and advances by the claimed positive `sample_period_ns`. Count,
  SHA-256, minimum, maximum and mean are checked against the response; mean
  uses nearest-integer, half-up rounding. The file is capped at 48 MiB and
  one million samples. An ADC-absent response requires no file and null/zero
  sample metadata.
- The CLI checks bounded regular files before and after opening, without
  following the final path component if it is a symlink. It
  returns a JSON refusal and nonzero exit on malformed, missing or mismatched
  data. It writes no files and performs no hardware I/O.

The ADC CSV is a **normalized derivative**, not a native scope export. This
check cannot verify its transformation from scope samples or calibrate probe
placement. A complete electrical package still needs retained native scope
bytes, independent source-low evidence, calibrated rail/reset/current traces,
timing and exact board/VRM/adapter identity. Even an internally consistent
response can be rehashed by its author and must be bound to a complete
transcript and independently witnessed physical session before any physical
claim is considered.

## Offline command

```sh
python3 -B tools/verify_glitch_raw.py \
  --campaign campaign.json \
  --profile adapter-profile.json \
  --response response.json \
  --raw-reply retained-reply.txt \
  --adc-csv normalized-adc.csv
```

Omit `--adc-csv` only when the response explicitly reports no ADC. The
checker returns `BYTE_SEMANTIC_MATCH` and explicit false authority fields on
success; it returns `REFUSED` on any mismatch. The ordinary adapter transcript
verifier remains an additional prerequisite for checking frame order, nonce
and fail-stop behavior; its current schema is hardware-inert and cannot admit
live pulses.

The targeted tests are
`python3 -B -m unittest tests.test_glitch_raw_evidence -q`. They cover raw
reply mutation, parsed-claim substitution, unsupported format, trace hash,
sample count, time grid, statistics, ADC absence, response binding, and CLI
regular-file/symlink behavior. No scope or GPU was used.
