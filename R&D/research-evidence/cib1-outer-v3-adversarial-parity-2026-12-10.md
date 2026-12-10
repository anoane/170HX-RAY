<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# XRAYCIB1 outer-v3 bounded differential, 2026-12-10

## Exact claim and source

This is a hardware-inert comparison of the unlinked C parser with Python's
`xray_cold_intent_binary_v1.decode_binary_intent` on synthetic `ff-append`
cold intents. The code at `kernel/170hx_xray_cib1.c` SHA-256
`e02ea925751c4ee585eacf749e39a27eb942a423a767533b1f879fe794e8ff39`
adds exact outer-map keys and selected value/cross-field rules; its
`storage_result_digest_verified` flag remains scoped to the typed storage
result. It does not authenticate a signature, trust root, card, waveform or
operator, and it has no PCI, MMIO or OTP command path.

The independent reviewer generated fully rehashed mutations: canonical JSON
source hash, binary core hash, and payload/header hash were recomputed for
each changed document. The reviewer reran the comparison on the exact final
formatted C source hash above, equal before and after the audit, and compared
C host acceptance with Python decoding for:

| Corpus | Reject by both | Accept by both | C/Python disagreements |
|---|---:|---:|---:|
| 737 single-leaf changes and immediate-key removals outside `planes`/`transaction` | 519 | 218 | 0 |
| 179 nested required-key deletions | 179 | 0 | 0 |
| 31 list and cross-field mutations | 27 | 4 | 0 |
| **Total** | **725** | **222** | **0** |

The corpus began with `intent_fixture(ff_plan())` and
`encode_binary_intent`. The 737-case set mutates scalar leaves outside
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
which asserts the three exact case counts and zero C/Python acceptance
disagreements. Its four tests process all 947 cases with a separate unlinked
host checker. The committed 34-test C/Python suite preserves additional
selected counterexamples and positive controls. This is a repeatable bounded
CI gate, not a proof over all accepted v3 documents.

At the public `c70b481` baseline, 313 of the first 737 cases were
C-accepted/Python-rejected. Sequential scoped fixes reduced that number to
272, then 163, then zero. The initial counterexamples included an empty
`created_utc`, zero capture-age limit or helper ABI, empty outer proof
digests, and a mismatched expected identity. Additional retained cases cover
all required-key deletions, toolchain role and metadata, glitch parameter
bounds, required runtime and approval-policy flags, duplicate identity-change
strings, and typed masked runtime-condition structure and relationships.

The final formatted source passed 34 C/Python host tests under Clang
ASan/UBSan, Cppcheck warning/performance/portability, Clang static analysis,
and an ARM64 Debian 13 kernel-object compile with `KCFLAGS=-Werror`. The
Linux v6.12 formatting policy has SHA-256
`32679a26a81ca0346045382f17c1e3af78922cc7f09ae0a65914a5958f55da44`.
No module was linked or loaded; no GPU or adapter was accessed.

## Boundaries still open

The 947 cases are a finite corpus around one synthetic FF document. They do
not prove complete Python-v3 acceptance equivalence for all five typed
grammars, all multi-field combinations, valid alternate timestamp spellings,
large arrays, signed approvals or real same-die captures. The outer checks
have not undergone a production kernel trust review or latency/fault audit.
No result here promotes a plan to execution-eligible or physically validated.
The Phase-2 gate remains open for complete semantic replay, independent wire
review, trusted two-role signature consumption, trust rotation/revocation,
rollback/time, card-owned cold and held observations and policy integration.
