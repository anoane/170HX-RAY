<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2: typed-IFF active SET_FIELD admission parity, 2026-12-12

## Reproduced mismatch

The hardware-inert CIB1 parser's private typed-IFF stream validator accepted
active `SET_FIELD` commands without a named effect mapping. This included a
zero-width command, a field crossing bit 31, and a structurally valid but
unmapped command. The Python typed planner refused all three: its decoder
rejects malformed fields and its target-state planner refuses every active
`SET_FIELD` until a named space/offset/effect policy exists.

The full-envelope C/Python differential in
[`tests/test_cib1_iff_set_field_parity.py`](../../tests/test_cib1_iff_set_field_parity.py)
constructs the same 512-row synthetic MAIN image and live IFF descriptor in
both languages. It rebuilds the two image digests, both IDV2 values, the
claimed typed-result digest, canonical JSON-source digest, fixed-core digest
and outer payload digest. Its three negative commands have zero width, cross
the dword boundary, and have valid structure but no named effect mapping.
The original valid `WRITE_DW` artifact is a positive control.

Before the fix, the complete old C host parser (source SHA-256
`6bd8b48f2f156434ee166ce43a6b11c552467bb7ce33f9db3e016661981540f3`)
accepted both the rehashed zero-width `0x0000003e` and the structurally valid
but unmapped `0x000000be` specimen with `storage-result-digest=1`; it rejected
the crossing-dword case later in result replay. The Python binary decoder
refused all three because typed replay was not plannable. The exploratory
`0x000000be` specimen SHA-256 was
`c2b2b6f009c8c741c53d7ca956a32c4aa3c782155e80ab2e24b31af162b3e573`;
its bytes were generated offline, are not a physical capture, and are not
required by the standing test, which generates all cases anew.

## Correction and boundary

[`cib1_iff_validate_stream()`](../../kernel/170hx_xray_cib1.c) now refuses
every active opcode `0x1e` in the typed-IFF path. This preserves the Python
rule that an unknown `SET_FIELD` effect cannot be silently ignored during
plan admission. It does not claim that such a command is intrinsically
invalid in GA100 firmware; the current typed policy simply has no verified
target mapping for it.

This test closes the demonstrated **whole-artifact C/Python admission
disagreement** for this one IFF effect class. It does not establish full
C/Python v3 semantic parity or physical IFF semantics. The parser remains
unlinked from the live ioctl. No PCI access, glitch, SW-IFF apply or OTP write
occurs.

## Verification

- `python3 -B -m unittest -q tests.test_cib1_iff_set_field_parity tests.test_cib1_c_parser tests.test_storage_planes`: **60 passed**.
- The new test's Ruff critical lint and format, Pylint errors-only and Bandit high-severity checks passed; `git diff --check` passed.
- A whole-file Homebrew clang-format audit is not a useful delta gate for this Linux-style C file: it reports thousands of pre-existing style differences. The five added lines follow the surrounding kernel style.
