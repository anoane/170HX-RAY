<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2: zero CIB1 binding digest parity (2026-12-12)

## Reproducible mismatch

`xray_cold_intent_v3.load_cold_intent()` previously accepted a canonical,
otherwise valid v3 intent whose selected binding digest was 64 zero hex
digits. `xray_cold_intent_binary_core._digest_bytes()` rejected the same
intent during CIB1 encoding, and the C structural reader rejected a
matching-source-hash binary core with that zero digest. This affected four
independently mutated fields:

| v3 JSON path | CIB1 core byte offset |
|---|---:|
| `cold_capture_binding.sha256`, matched by `target.state.capture_sha256` | 80 |
| `authorization_policy.policy_sha256` | 352 |
| `glitch_constraints.waveform_profile_sha256` | 384 |
| `programming_binding.profile_sha256` | 416 |

An all-zero placeholder does not establish that the corresponding artifact
was hashed. It was accepted by the v3 JSON validator because its generic
digest grammar checked lowercase hex syntax only. The CIB1 fixed core has
always required these bound digests to be nonzero. A signed JSON intent
could therefore pass v3 validation yet be impossible to project into the
intended binary wire format.

## Correction and evidence boundary

The v3 validator now rejects zero for precisely these four CIB1-bound
digests after typed-plan validation. The encoder and C reader retain their
existing rejection. `tests/test_cib1_c_parser.py` mutates each field in
all five known-valid typed intent kinds (20 cases), checks v3 and encoder
refusal, and constructs a matching-source-hash forged CIB1 envelope with the
same zero at the fixed core offset to check C refusal. The baseline CIB1
envelope and a matching-source-hash envelope with a changed **nonzero** digest
are accepted in each case. This isolates the zero-value refusal from the
forging machinery. This finite wire/validator result does
not establish full Python/C v3 semantic parity, cryptographic trust, a live
kernel trust consumer, or physical execution eligibility. The live OTP path
remains disabled.

## Verification

`python3 -B -m unittest -q tests.test_cib1_c_parser.Cib1CParserTests.test_zero_core_binding_digests_refused_by_v3_and_c`: **1 passed**.

The focused v3, CIB1 core, C parser, binary approval and host-trust set passed
**77 tests**. Ruff E4/E7/E9/F, Pylint errors-only and `git diff --check`
passed for the changed source/test. The pre-existing C parser test module has
unrelated Ruff-format differences; this change adds none in its new method.

