<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# XRAYCIB1 outer-v3 bounded differential, 2026-12-10

**Historical checkpoint:** the source hash and 90/648/396 timestamp counts
below describe this earlier revision. The later
[cross-version result](cib1-timestamp-cross-version-2026-12-10.md) records
486/648/0 on real Python 3.9 and 3.15 runtimes. Retain the earlier counts as
regression provenance, not as the current parser status.

## Exact claim and source

This is a hardware-inert comparison of the unlinked C parser with Python's
`xray_cold_intent_binary_v1.decode_binary_intent` on synthetic `ff-append`,
`fpf-columns`, `iff-prefix`, `iff-retarget` and `iff-empty-initialize` cold
intents. The current code at `kernel/170hx_xray_cib1.c` SHA-256
`e903da657b320f26d9f60d2781391b10dd51b9272fb8be0dc490f8133821c84f`
adds exact outer-map keys, selected value/cross-field rules and fractional
creation/capture chronology with an explicit-seconds grammar gate; its
`storage_result_digest_verified` flag remains scoped to the typed storage
result. It does not authenticate a signature, trust root, card, waveform or
operator, and it has no PCI, MMIO or OTP command path.

The independent reviewer generated fully rehashed mutations: canonical JSON
source hash, binary core hash, and payload/header hash were recomputed for
each changed document. The reviewer reran the comparison on the exact final
formatted C source hash above, equal before and after the audit, and compared
C host acceptance with Python decoding for:

| Corpus (per typed kind) | Reject by both | Accept by both | C/Python disagreements |
|---|---:|---:|---:|
| 737 single-leaf changes and immediate-key removals outside `planes`/`transaction` | 519 | 218 | 0 |
| 179 nested required-key deletions | 179 | 0 | 0 |
| 31 list and cross-field mutations | 27 | 4 | 0 |
| **Total** | **725** | **222** | **0** |

Each of the five typed fixtures produced this same distribution: **3,625
reject-both, 1,110 accept-both and zero disagreements across 4,735 fully
rehashed mutations**. Each fixture was a separately encoded, accepted
document before mutation. The test rechecks the C source hash during each
family of mutations, so an in-flight source edit invalidates the run.

The first corpus began with `intent_fixture(ff_plan())` and
`encode_binary_intent`; the identical generator was then applied to the
other four typed factories. The 737-case set mutates scalar leaves outside
`planes`/`transaction` with type-specific invalid and valid alternatives,
and removes immediate keys of each outer map. The 179-case set removes every
nested dictionary key outside those two planes. The 31-case set mutates five
list paths: `target.allowed_identity_changes`, `toolchain`, masked expected
runtime conditions, required approval roles and glitch parameter bounds.
It includes null/empty, dropped, duplicated, reordered and appended items
plus valid and invalid identity/condition values. Each mutation rebuilt the
canonical source digest at core bytes 48–79, core digest at 16–47 and outer
payload/header digest before checking C and Python. The initial independent
audit used an ephemeral Python heredoc. The same deterministic corpus is now
retained in
[`tests/test_cib1_outer_adversarial.py`](../../tests/test_cib1_outer_adversarial.py),
which asserts the three exact per-kind case counts and zero C/Python acceptance
disagreements. Five of its tests process all 4,735 cases with a separate
unlinked host checker. A sixth standing test sweeps 1,134 created-timestamp
spellings for C-accept/Python-reject results. The C/Python suite preserves additional
selected counterexamples and positive controls. This is a repeatable bounded
CI gate, not a proof over all accepted v3 documents.

The separate standing created-timestamp grammar sweep combines three date
forms (calendar, compact calendar and ISO week), three date/time separators,
21 hour/minute/second and fraction forms, and six timezone spellings: 1,134
fully rehashed FF documents. On the fixed source, 90 were accepted by both,
648 rejected by both and 396 accepted by Python but rejected by C on local
CPython 3.15.3. The standing test asserts that exact distribution on Python
3.15 and retains the safety-critical zero-C-only invariant on other supported
Python versions. There were
**zero C-accept/Python-reject results**. The test asserts that invariant and
the 90 existing accepted controls; later support for a valid spelling may
reduce the 396 without weakening the gate.

At the public `c70b481` baseline, 313 of the first 737 FF cases were
C-accepted/Python-rejected. Sequential scoped fixes reduced that number to
272, then 163, then zero. The initial counterexamples included an empty
`created_utc`, zero capture-age limit or helper ABI, empty outer proof
digests, and a mismatched expected identity. Additional retained cases cover
all required-key deletions, toolchain role and metadata, glitch parameter
bounds, required runtime and approval-policy flags, duplicate identity-change
strings, and typed masked runtime-condition structure and relationships.

The preceding C source SHA-256
`e02ea925751c4ee585eacf749e39a27eb942a423a767533b1f879fe794e8ff39`
had passed 34 C/Python host tests under Clang ASan/UBSan, Cppcheck,
Clang static analysis and an ARM64 Debian 13 kernel-object compile with
`KCFLAGS=-Werror`. Intermediate C SHA-256
`44d53f78cf1356fd230efb6c37fe2e2760bc2add47b03b1ffcf6966f79db20c5`
added exact microsecond chronology for
`created_utc` and `target.state.captured_utc`: a separate 30-case matrix
across the five typed fixtures tests same-second order, exact 300-second age,
one-microsecond failures, comma fractions, explicit offsets and truncation
after six decimal places. Fixed-core validity timestamps still have
whole-second precision. On that intermediate C SHA-256, the
35 parser and five standing outer tests passed under Clang ASan/UBSan
(40 tests in 125.944 seconds). Cppcheck warning/performance/portability,
Clang static analysis, a Debian ARM64 kernel-object compile with
`KCFLAGS=-Werror`, Linux v6.12 clang-format, Ruff, Pylint, Bandit and Python
3.9 grammar checks also passed. An independent adversarial check then found
that `created_utc='2026-12-02T09.5+00:00'` and
`'2026-12-02T09:00.5+00:00'` were C-accepted/Python-rejected even after all
enclosing hashes were rebuilt. The current source requires explicit seconds
before a decimal fraction. A 60-case all-five-kind matrix checks accepted
hour/minute forms and rejects fractional hour/minute forms in both
`created_utc` and `target.state.captured_utc`. The final C source passed all
36 parser and six standing outer tests under Clang ASan/UBSan (42 tests in
156.629 seconds), plus Cppcheck warning/performance/portability, Clang static
analysis, a Debian ARM64 kernel-object compile with `KCFLAGS=-Werror`, Linux
v6.12 clang-format, Ruff, Pylint, Bandit and Python 3.9 grammar checks. The
Linux v6.12 formatting policy has SHA-256
`32679a26a81ca0346045382f17c1e3af78922cc7f09ae0a65914a5958f55da44`.
No module was linked or loaded; no GPU or adapter was accessed.

## Boundaries still open

The 4,735 cases are a finite outer-field corpus around one synthetic document
per typed kind. They do not prove complete Python-v3 acceptance equivalence
for all multi-field combinations, valid alternate timestamp spellings,
large arrays, signed approvals or real same-die captures. The outer checks
have not undergone a production kernel trust review or latency/fault audit.
No result here promotes a plan to execution-eligible or physically validated.
The Phase-2 gate remains open for complete semantic replay, independent wire
review, trusted two-role signature consumption, trust rotation/revocation,
rollback/time, card-owned cold and held observations and policy integration.

A separate grammar probe found accepted Python timestamp spellings that the
current C subset rejects: `20261202T090000+0000`,
`2026-W49-3T09:00:00+00:00`, and a fractional timezone offset such as
`2026-12-02T09:00:00.500000+00:00:00.500000`. Those are fail-closed
compatibility gaps, not evidence that the C parser accepts an invalid plan.
They remain in the full-v3 parity backlog.
