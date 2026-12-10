<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CIB1 plane metadata and outer relational differential, 2026-12-10

This is a finite, synthetic, hardware-inert comparison of the unlinked C CIB1
parser against the Python binary decoder. Every mutation retained the original
typed transaction and image bytes and recomputed the source JSON, fixed-core,
and outer payload SHA-256 digests. Positive paired mutations were also checked
against fresh `encode_binary_intent` output, byte for byte.

## Finding and correction

The C parser checked MAIN/RIR image words, digests, and IDs, but only checked
the presence of `planes.main/rir.encoding` and `word_count`. Before correction,
all 15 nonempty combinations of four bad plane metadata values were accepted
by C and rejected by Python for each of five typed MAIN transaction kinds:
**75 C-accept/Python-reject cases**. The C parser now requires `u32le`, MAIN
word count `512`, and RIR word count `8`. All 75 cases are rejected by both.

The separate outer relational corpus has **100 cases** across the same five
kinds: 65 reject/reject and 35 accept/accept. It covers campaign/glitch
binding, creation/capture chronology, target/post identity, toolchain role
swaps, approval policy, parameter range alignment, and duplicate or distinct
masked runtime addresses. The exact case generator and assertions are in
`tests/test_cib1_outer_pairwise.py`.

Pre-fix C source SHA-256: `62865ac545ee92b5e955da8192e2c3d9e71e7377078bff88d0a074e13dc4b237`.
Post-fix C source SHA-256: `49ffbc061ed8b5777df3481c21ed615e97380c893c7353e8e54fc9b129ce2ddd`.

## Verification and limit

The focused two-test suite passed against the normal host checker and an
AddressSanitizer/UndefinedBehaviorSanitizer host build. Ruff check and format,
Pylint errors-only, cppcheck, a filtered clang-tidy pass, and `git diff --check`
passed. This establishes only the tested parser acceptance parity on this
bounded synthetic corpus. It provides no hardware qualification, live trust
decision, OTP execution eligibility, or irreversible-operation authority.
