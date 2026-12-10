<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Retained glitch reply and ADC derivative: 2026-12-10

The existing hardware-inert adapter verifier checked a claimed native reply
digest and parsed object and a claimed ADC trace digest/statistics. It did not
receive the actual reply or sample bytes. The new
[offline raw binding contract](../project-docs/GLITCH_RAW_BINDING.md) closes
that byte-level gap for the four supported public reply parsers and one
normalized ADC CSV form. It recomputes the exact reply/trace hashes, reparses
the retained reply, and recomputes count, time grid, minimum, maximum and
rounded average from the CSV. The response is also checked against its
campaign, adapter profile, canonical self-hash and exact compiled frame. The
existing isolated response validator enforces ADC/profile, waveform, nonce,
frame and phenotype relationships. An adversarial review found that the
first implementation could accept a rehashed ADC-absent, wrong-frame or false
Goldilocks response; the frame/response validation and regression vectors
close those byte-semantic gaps. The prior-response chain remains unchecked.

The direct public-format parser pins already retained in
`xray_glitch_adapters.py` remain the provenance for portz3r0 legacy/timing,
RP2040 Wire Protocol 3 and ESP32 v0.5.11. This change did not validate a
physical adapter, scope export, electrical waveform or a `2080` card. The
synthetic 600/650/650/700 mV fixture is deliberately distinguishable from a
laboratory capture. PMBus and loopback formats have no independent raw-byte
physical parser here; they cannot receive a `BYTE_SEMANTIC_MATCH` verdict.

The focused unit/CLI tests pass and include mutated raw bytes, altered parsed
claims, timing-grid and summary mismatches, ADC absence, response binding,
and a symlink refusal. Full-run test counts belong in the release ledger once
the other concurrent software changes are integrated. The output sets
physical-origin, source-low, electrical-qualification, Goldilocks-proof,
burn-eligibility and execution-authority fields to false. The complete
transcript chain and native scope-to-CSV transformation remain separate,
unclosed gates.
