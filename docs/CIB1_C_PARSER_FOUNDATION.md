<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# XRAYCIB1 C parser foundation: bounded typed-image replay

`kernel/170hx_xray_cib1.c` is a hardware-inert parser for the [`XRAYCIB1` binary profile](BINARY_COLD_INTENT_V1.md). It is **not linked to the OTP module or any ioctl**. It has no PCI table, MMIO path, signer, trust store, command callback, or authority state. `XRAY_OTP_REAL_HW_SUPPORTED` remains `0`.

The API is `xray_cib1_parse_structural(bytes, length, sha256_callback, stream_hash_ops, callback_context, summary)`. A caller supplies a pure two-segment SHA-256 callback and incremental SHA-256 operations. The parser streams Python-compatible canonical JSON from the typed map to verify the core's `source_intent_sha256` without allocating a large scratch buffer. The parser does not allocate memory, interpret C structs from untrusted bytes, or require host OpenSSL in a kernel build. The host test supplies an OpenSSL EVP adapter solely for test digests. The caller owns and resets the streaming context after a failed parse. Input must be a stable, immutable, kernel-owned copy throughout the call; `const` does not prevent concurrent mutation. A successful return means **structural, selected cross-field and bounded typed MAIN-image replay consistency**, never approval, eligibility, or physical validation. The output summary is zeroed on entry so a failed parse cannot expose a previous summary.

The pure `xray_cib1_parse_utc_typed()` helper exposes the same bounded typed-string UTC grammar for host composition. It returns an epoch second and microseconds, not a trust or authorization verdict. The [December 12 host differential](../R&D/research-evidence/phase2-cib1-host-utc-parity-2026-12-12.md) uses it to normalize equivalent signed intent timestamps without changing their signed bytes.

## Checked today

- Exact 56-byte `XRAYCIB1` header, version, zero flags, lengths, 1 MiB cap, and payload SHA-256.
- Exact 4608-byte `XRAYCIF0` core, core SHA-256, scalar bounds, cold `20c2` and expected held `2080`, nonzero hashes, validity order, all four packed image hashes, both MAIN IDV2 hashes, MAIN monotonicity, and unchanged RIR.
- Canonical tagged-map grammar with bounded depth (20), nodes (50,000), strings (4096 bytes), arrays (2048), maps (64), sorted unique ASCII keys, bounded unsigned integers, strict UTF-8, no embedded NUL, no unknown tags, and no trailing data.
- Canonical source-JSON SHA-256 reconstructed from the entire typed map using the Python `ensure_ascii=True` escaping rules, including ASCII DEL and Unicode surrogate pairs. A rehashed edit to an otherwise unselected document field is now rejected unless the core source digest is also updated.
- Exact v3 schema and canonicalization tags, `execution_authorized=false`, five FF/FPF/IFF transaction-kind and grammar pairings, matching `intent` kind/grammar tags, and the four allowed glitch adapter types.
- Complete 512-word MAIN and 8-word RIR pre/post arrays, with each plane's `encoding=u32le` and exact `word_count` checked; all nine fixed-core image, IDV2, policy, waveform and programming digests; every duplicate pre/post digest in `target.state` and `expected_post_state`; cold-capture size/hash, epoch, and held DSOV/CRC requirements cross-checked against the fixed core. The capture size must also satisfy the Python validator's `1 <= size_bytes <= 1 GiB` bound. This includes `target.state.capture_sha256`, the three `expected_post_state` digests, and every corresponding plane digest.
- Every fixed-core PCI scalar is cross-checked against both `target.pci` and `runtime_requirements.expected_held_pci`: domain BDF, revision, NVIDIA vendor, cold/held device, subsystem vendor/device, and PCI class. The fixed-core not-before and expiry seconds are cross-checked against typed whole-second validity timestamps. Creation and capture chronology retains microseconds from decimal fractions after explicit seconds, including truncation after six places, and tests same-second ordering and the exact capture-age boundary. A shared Python parser now accepts this bounded CIB1 subset consistently on Python 3.9 and 3.15, including basic and ISO-week dates and fractional timezone seconds; fractions after only an hour or minute are rejected on both versions. Other `datetime.fromisoformat` spellings may remain version-dependent or fail closed in C; no parsed timezone or timestamp is silently left unbound.

The C parser now also accepts basic `HHMM` and `HHMMSS` time spellings with consistent separators. Its host composition converts signed creation and whole-second validity instants to fixed UTC text for the separate trust comparator; fractional creation rounds up so an earlier whole-second approval cannot pass. The separate host trust-document and detached-approval parsers now accept the seven equivalent whole-second zero-offset spellings, while their remaining grammar is narrower than Python's.
The v3 binary encoder/decoder now requires the bounded CIB1 subset for all
four signed document times, rejecting Python-only `+HHMMSS` zone fallbacks
before emission or approval. The shared v1/v2 parser retains its broader
`datetime.fromisoformat` fallback. Full root/keyset and approval grammar
parity remains open.
- The December 10 outer-v3 pass requires exact keys on the root and selected nested maps, independently checks both policy/semantic proof digests, validity and held-age bounds, creation/capture chronology and age, target helper ABI, post-identity equality, two-role approval-policy shape, required runtime true flags, and cold/glitch/programming bindings. It validates nonempty target, helper, card, intent and context fields; all seven required toolchain roles and each typed component; sorted, unique bounded glitch parameters; duplicate identity-change strings; and masked post-condition address, mask, expected bits and uniqueness. These are checks of document bytes, not of a live card, signer or trusted time source.

- FF append: the complete pre-image's IFF boundary and FF frontier, one-hot record grammar, logical no-ops, duplicate logical targets, blank destinations, five hard reserves and optional inert-phase nonzero condition are checked before deriving the complete MAIN post-image.
- FPF columns: only the six named policies and two typed roles are accepted. Primary/redundant agreement, selected-bit changes, sorted complete `RCHK` closure including neighboring controls, RIR-target collisions and the complete MAIN post-image are checked.
- IFF prefix, empty initialization and exact named retarget: the current two allowlisted write-dword values and one retarget policy are checked against the complete pre-image, exact live/suffix boundaries, command lengths, hard reserves where applicable, later suffix effects and derived complete MAIN post-image. Empty initialization also replays physically monotonic null-marker placement, tail invalidation and reverse backtracking. Unknown addresses, raw row words and other target policies are rejected.

An active IFF `SET_FIELD` record is refused at typed-plan admission even if
its command shape is structurally valid. Its target effect has no named,
verified mapping in the current policy. A full-envelope C/Python differential
now covers malformed and valid-but-unmapped examples with an accepted
write-dword control; this closes that one admission mismatch, not all v3
semantic parity or physical IFF behavior.
- Typed text fields reject ASCII and Unicode whitespace-only values in accord with Python `str.strip()`. The Python cold-intent and binary codec layers wrap storage-plane grammar errors into their public error types.

For all five typed storage grammars, the parser also streams independently
reconstructed canonical JSON typed-storage results into SHA-256. It checks
each digest against `proofs.transaction_result_sha256` after complete
MAIN-image replay. FF reconstruction covers the decoded prefix, descriptor,
reserves, derived rows and previous logical values, both review-only write
models, hashes and warning. FPF reconstruction covers all named primary and
adjacent policies, paired row operations, sorted `RCHK` columns, RIR halfword
records, related-column relationships, sorted evidence and warning. IFF
reconstruction covers the normalized descriptor, decoded physical and live
records, named compiled targets, exact prefix placements, empty-stream
placements and invalidations, monotonic transitions, final target state,
named retarget operation, reserves and warnings. These paths allocate no
512-word stack image and trust no caller-supplied result object.

The parser returns a small structural summary with the selected transaction kind, epoch, sizes, and hashes. `storage_result_digest_verified` is one for a successfully checked typed storage result. It covers that result digest only. It is not a trusted-identity, full v3 semantic replay, signature, eligibility, or authorization bit.

## Explicitly missing before any trust consumption

**The C parser is not yet a production Python-v3 trust consumer.** All five
typed storage-result digests and the selected outer rules above are checked.
An independent [bounded differential](../R&D/research-evidence/cib1-outer-v3-adversarial-parity-2026-12-10.md)
found zero C/Python disagreements in 4,735 fully rehashed synthetic single-leaf,
required-key and list cases across the five typed MAIN transaction kinds.
Thirty fractional creation/capture chronology cases and 60 explicit-seconds
grammar cases across those kinds also agree. A 1,134-case created-timestamp
grammar sweep now has 486 accept-both, 648 reject-both and zero mismatches on
real Python 3.9 and 3.15 runtimes. This finite fixture corpus does not cover every
multi-field relationship, alternate valid timestamp spelling, large-array
latency, signature/trust-root verification, persistent rollback or live
identity. A separate [host-only approval-binding model](KERNEL_COLD_INTENT_TRUST_V3.md)
checks a limited detached-signature intersection. A later
[host-only composition](../R&D/research-evidence/phase2-host-integrated-admission-2026-12-10.md)
connects it to this parser and a strict root/keyset parser under caller-supplied
pin, time, rollback floor, callbacks and immutable-byte preconditions. Twelve
focused C/Python tests and five-kind ASan/UBSan pass. This composition is
forbidden from the OTP build and always returns
`execution_authorized=false`. A passing
`storage_result_digest_verified=1` still means only the typed storage-result
digest matched. It is not a complete cold-intent verdict.

A later [five-kind metadata and relational differential](../R&D/research-evidence/phase2-cib1-plane-outer-pairwise-2026-12-10.md)
found 75 Python-rejected/C-accepted fully rehashed plane-metadata cases
before the exact encoding and count checks above. All 75 now reject in both
implementations. Another 100 coupled cases agree: 65 reject in both and 35
accept in both, with every accepted product equal to fresh Python producer
output. These finite fixtures do not establish full parity or authority.

Before a kernel consumer is even considered, a separately reviewed
implementation must close full v3 semantic replay, fuzz the complete parser,
and independently compare Python/C acceptance across adversarial corpora.
The host composition still cannot supply a trusted root, trusted time,
persistent rollback floor, exact current card identity/capture, kernel-held
Ed25519 verification, electrical qualification, durable journal or physical
recovery evidence. No load or execution ioctl is wired here.

## Reproducible host tests

```sh
make -C kernel cib1-parser-test
make -C kernel cib1-parser-test HOSTCFLAGS='-fsanitize=address,undefined -fno-omit-frame-pointer'
python3 -B -m unittest -q tests.test_cib1_outer_adversarial
python3 -B -m unittest -q tests.test_cib1_outer_pairwise
python3 -B -m unittest -q tests.test_cib1_timestamp_parser tests.test_timestamp_cross_version
python3 -B -m unittest -q tests.test_cib1_host_admission
python3 -B tests/run_cib1_host_admission_sanitizers.py
```

The differential host tests generate current Python FF, FPF, and three IFF
binary vectors; cover every currently allowlisted FPF field/role and FF
one-hot/word boundaries; accept Python empty-IFF null-marker placement and
backtracking vectors; reject fully rehashed ASCII/Unicode whitespace-only
typed fields; and reject one-bit mutations at every byte of a complete FF
vector. The added 24-case deterministic FF corpus varies prefix records,
spent/null/invalidated rows, Unicode IDs, reserve accounting, one-to-three
typed operations and both review-only write models. A separate 24-case FPF
corpus varies named policies, roles, paired preasserted bits, multiple
actions, unrelated valid/invalid RIR halves and Unicode IDs. A 36-case IFF
corpus varies all three typed grammars, suffix positions, extra WRITE/MODIFY/
POLL records, opcode-zero null markers, empty-stream backtracking, two target
intents and Unicode IDs. Valid results match independent C digests; fully
rehashed false result digests for all five kinds are rejected. The MAIN-image checks compare against the packed core without a
512-word stack copy. The `cib1-parser-object` target is compile-only and does
not link the parser into a module. Five standing outer-v3 differential tests
cover the exact 4,735-case corpus above, and a sixth covers 1,134 timestamp
grammar spellings; separate case matrices cover 30 fractional timestamp
boundaries and 60 hour/minute grammar cases. Current test counts and static-analysis
results are recorded in the corresponding dated evidence note.
