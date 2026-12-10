<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2: cold-intent UTC epoch and precision parity, 2026-12-10

**Scope:** offline `XRAYCIB1` structural admission versus the Python v3
cold-intent validator. This is a bounded parser and schema check. It does not
involve a GPU, a held glitch state, a trust root, signatures, or execution.

## The reproduced divergence

The C parser's `cib1_utc_instant_parse()` rejects an instant before
`1970-01-01T00:00:00Z`, because its accepted epoch output is unsigned and the
binary fixed core uses unsigned UTC seconds. Before this correction, Python
`validate_cold_intent()` accepted a document created at
`1969-12-31T23:59:59Z` with a capture one second earlier, provided the
ordinary capture-age and expiry checks passed. A fully rehashed CIB1 artifact
made from that document was **rejected by C and accepted by Python**. A local
timestamp written as `1970-01-01T00:00:00+01:00` demonstrated the same issue:
its actual UTC instant is still in 1969. The original C parser source was
SHA-256 `49ffbc061ed8b5777df3481c21ed615e97380c893c7353e8e54fc9b129ce2ddd`.

The [Python v3 validator](../../xray_cold_intent_v3.py) now checks the UTC
instants of `created_utc`, `validity.not_before_utc`,
`validity.expires_utc` and `target.state.captured_utc` against the Unix
epoch **after** confirming the relevant required object shapes. The CIB1
contract stores the two validity bounds as unsigned, whole UTC seconds;
the validator checks their normalized UTC microseconds are zero. Creation
and capture are CIB1 instants and retain valid fractional microseconds.
These checks keep malformed input on the typed error path and make JSON
admission agree with the existing CIB1 wire contract. The change does not
alter v1/v2 plan validation or accept a previously rejected C artifact.
The fixed-core encoder wraps early v3 `ColdIntentError` rejections as its
public `BinaryCoreError`, retaining its caller-visible exception boundary.

An independent follow-up found one more disagreement after the initial
creation/capture fix: setting only `validity.not_before_utc` to
`1969-12-31T23:59:59Z` still made the v3 JSON validator **accept**, while the
ordinary binary encoder **rejected** it as outside the unsigned range.
The C parser also rejects a pre-epoch validity boundary. A local timestamp
`1970-01-01T00:00:00+01:00` gave the same UTC-1969 result; textual 1969
with `-01:00` resolving to exactly the UTC epoch remains accepted. The
`validity.expires_utc` field is now checked explicitly too, although a
pre-epoch expiry was already rejected by the normal rule requiring expiry
after an epoch-bounded creation time. This closes a JSON-to-binary admission
gap; it is **not** a new before/after C-versus-Python-binary divergence for
the validity field, because the binary encoder already refused it.

A second v3-JSON-to-binary mismatch affected precision: the checked-in
pre-fix v3 validator accepted
`validity.not_before_utc=2026-12-02T09:00:00.000001Z`, but the
binary encoder and C parser require a whole UTC second for both validity
bounds. This is measured **after timezone normalization**, so
`2026-12-02T09:00:00.500000+00:00:00.5` correctly resolves to a whole UTC
second and remains accepted by v3, the binary encoder and C. The C parser
uses `cib1_utc_seconds_equals()` only for these two source fields. Its
`created_utc` and `target.state.captured_utc` checks use
`cib1_utc_instant_parse()` and retain fractional precision. The other UTC
strings in approval, trust-root, key and held-state documents are separate
artifacts, not the four fields of the CIB1 source core.

| Rehashed synthetic source | C before/after | Python before → after |
|---|---|---|
| Exact UTC epoch for creation and capture | accept | accept → accept |
| Creation one microsecond after epoch; capture at epoch | accept | accept → accept |
| Creation and capture one or two microseconds after epoch | accept | accept → accept |
| Textual 1969 with `-01:00` offset, resolving to exact UTC epoch | accept | accept → accept |
| Creation and capture in UTC 1969 | reject | **accept → reject** |
| Textual 1970 with `+01:00` offset, resolving to UTC 1969 | reject | **accept → reject** |
| Creation at epoch, capture one second before epoch | reject | **accept → reject** |

The [C/Python binary differential and validity cases](../../tests/test_cib1_pre_epoch_parity.py)
recompute the source JSON digest, fixed-core digest and outer envelope digest
for each of the seven creation/capture cases, then run the unlinked C host
parser and Python binary decoder. Four validity epoch cases and three
validity precision cases compare direct v3 JSON validation with ordinary
binary encoding; the positive cases also pass the C parser. A missing
validity key is a typed error. Python 3.15 passed all four test methods,
and the combined nearby v3/binary/CIB1 suite passed 39 tests after the
precision follow-up, including the fixed-core exception-boundary test.
Python 3.9's local interpreter lacks the optional `cryptography` package
used by the shared fixture imports, so this new differential class
explicitly skips there rather than reporting a false test failure.

**Confidence:** 100% in the reproduced pre-fix C/Python verdict difference
for creation/capture, the reproduced pre-fix v3-JSON/binary disagreement for
validity start and precision, and the bounded post-fix synthetic verdicts. This
does not establish full Python-v3/C parity, a trusted clock, a real capture,
production kernel trust consumption, or permission to write. Those Phase-2
and later gates remain open.
