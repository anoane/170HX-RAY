<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2 CIB1 host UTC spelling parity — 2026-12-12

## Reproduced mismatch

A completely re-encoded and signed FF cold intent with
`created_utc=2026-12-02T09:00:00Z` passed Python
`verify_approved_binary()`. The unlinked C structural parser also accepted
it, but the composed C host admission returned `structural_valid=1`,
`trust_documents_valid=1`, `policy_document_match=0`. Its navigation layer
had required the raw creation timestamp to occupy exactly 25 bytes, even
though the signed CIB1 grammar permits equivalent UTC spellings. A second
Python-valid example, `20261202T100000+0100`, failed the C structural
parser because it understood basic dates but only colon-separated times.

## Bounded correction

The structural parser now accepts basic `HHMM` and `HHMMSS` time forms
without allowing mixed basic/extended separators. A pure typed-timestamp
parser is exposed from the same structural grammar. The hardware-inert host
composition converts signed document creation and whole-second validity
instants into its separate trust comparator's canonical UTC text. It does
not alter or re-sign source bytes. Fractional creation rounds **up** to the
next whole second for that comparator: a whole-second signature or clock at
the earlier second cannot satisfy Python's `creation <= signature/now`
condition. Validity bounds still require exact seconds through the CIB1
fixed core. The C root/keyset and detached approval timestamp grammars are
unchanged and remain narrower than Python's full offline grammar.

An independent seeded review found one **pre-existing Python fallback** gap
outside the CIB1 subset: Python's shared `datetime.fromisoformat` path
accepted basic timezone seconds such as `2026-12-02T09:00+010000`, while the
C wire parser rejected them. The v3 binary encoder/decoder and its fixed
core now use a strict CIB1-only UTC helper for the four signed document
times; the broad v1/v2 parser remains unchanged. This rejects the Python-only
`+HHMMSS` spelling before v3 emission or approval, including the analogous
`24:00` fallback form. A 1,500-case independent differential restricted to
CIB1-supported zone forms found zero C/Python disagreements. The reviewer
did not establish full grammar parity outside that bounded corpus.

## Verification and limits

- Five typed kinds × five equivalent creation/validity spellings now pass
  both Python and composed C host admission.
- A validly signed but earlier-than-fractional-creation approval is rejected
  by both; its otherwise identical one-second-later approval passes both.
- A direct 90-case basic/extended/mixed-separator timestamp differential
  found identical C/Python instants or rejection; the same cases agree
  between installed Python 3.9 and 3.15 runtimes.
- `tests.test_cib1_host_admission`, `tests.test_cib1_timestamp_parser`, and
  `tests.test_cib1_c_parser`: 54 tests passed after the strict v3 guard. The
  five-kind host-only ASan/UBSan fixture also passed.

These are finite, synthetic, host-only checks. They do not prove full v3/C
parity, provision a trusted root or clock, validate a device capture, or
grant irreversible execution authority. The live OTP executor remains
unavailable.
