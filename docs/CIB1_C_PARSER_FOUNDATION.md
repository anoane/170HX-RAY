<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# XRAYCIB1 C parser foundation: bounded typed-image replay

`kernel/170hx_xray_cib1.c` is a hardware-inert parser for the [`XRAYCIB1` binary profile](BINARY_COLD_INTENT_V1.md). It is **not linked to the OTP module or any ioctl**. It has no PCI table, MMIO path, signer, trust store, command callback, or authority state. `XRAY_OTP_REAL_HW_SUPPORTED` remains `0`.

The API is `xray_cib1_parse_structural(bytes, length, sha256_callback, stream_hash_ops, callback_context, summary)`. A caller supplies a pure two-segment SHA-256 callback and incremental SHA-256 operations. The parser streams Python-compatible canonical JSON from the typed map to verify the core's `source_intent_sha256` without allocating a large scratch buffer. The parser does not allocate memory, interpret C structs from untrusted bytes, or require host OpenSSL in a kernel build. The host test supplies an OpenSSL EVP adapter solely for test digests. The caller owns and resets the streaming context after a failed parse. Input must be a stable, immutable, kernel-owned copy throughout the call; `const` does not prevent concurrent mutation. A successful return means **structural, selected cross-field and bounded typed MAIN-image replay consistency**, never approval, eligibility, or physical validation. The output summary is zeroed on entry so a failed parse cannot expose a previous summary.

## Checked today

- Exact 56-byte `XRAYCIB1` header, version, zero flags, lengths, 1 MiB cap, and payload SHA-256.
- Exact 4608-byte `XRAYCIF0` core, core SHA-256, scalar bounds, cold `20c2` and expected held `2080`, nonzero hashes, validity order, all four packed image hashes, both MAIN IDV2 hashes, MAIN monotonicity, and unchanged RIR.
- Canonical tagged-map grammar with bounded depth (20), nodes (50,000), strings (4096 bytes), arrays (2048), maps (64), sorted unique ASCII keys, bounded unsigned integers, strict UTF-8, no embedded NUL, no unknown tags, and no trailing data.
- Canonical source-JSON SHA-256 reconstructed from the entire typed map using the Python `ensure_ascii=True` escaping rules, including ASCII DEL and Unicode surrogate pairs. A rehashed edit to an otherwise unselected document field is now rejected unless the core source digest is also updated.
- Exact v3 schema and canonicalization tags, `execution_authorized=false`, five FF/FPF/IFF transaction-kind and grammar pairings, matching `intent` kind/grammar tags, and the four allowed glitch adapter types.
- Complete 512-word MAIN and 8-word RIR pre/post arrays; all nine fixed-core image, IDV2, policy, waveform and programming digests; every duplicate pre/post digest in `target.state` and `expected_post_state`; cold-capture size/hash, epoch, and held DSOV/CRC requirements cross-checked against the fixed core. The capture size must also satisfy the Python validator's `1 <= size_bytes <= 1 GiB` bound. This includes `target.state.capture_sha256`, the three `expected_post_state` digests, and every corresponding plane digest.
- Every fixed-core PCI scalar is cross-checked against both `target.pci` and `runtime_requirements.expected_held_pci`: domain BDF, revision, NVIDIA vendor, cold/held device, subsystem vendor/device, and PCI class. The fixed-core not-before and expiry seconds are cross-checked against the typed validity timestamps. The C timestamp parser accepts a bounded whole-second ISO-8601 subset, including `Z`, explicit offsets, optional seconds, and zero fractional seconds. Some other spellings accepted by Python's `datetime.fromisoformat` fail closed in C; no timezone or timestamp is silently left unbound.

- FF append: the complete pre-image's IFF boundary and FF frontier, one-hot record grammar, logical no-ops, duplicate logical targets, blank destinations, five hard reserves and optional inert-phase nonzero condition are checked before deriving the complete MAIN post-image.
- FPF columns: only the six named policies and two typed roles are accepted. Primary/redundant agreement, selected-bit changes, sorted complete `RCHK` closure including neighboring controls, RIR-target collisions and the complete MAIN post-image are checked.
- IFF prefix, empty initialization and exact named retarget: the current two allowlisted write-dword values and one retarget policy are checked against the complete pre-image, exact live/suffix boundaries, command lengths, hard reserves where applicable, later suffix effects and derived complete MAIN post-image. Empty initialization also replays physically monotonic null-marker placement, tail invalidation and reverse backtracking. Unknown addresses, raw row words and other target policies are rejected.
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

**The C parser is not equivalent to the Python reference validator.** All
five typed storage-result digests are now checked, including the three IFF
results. V3 policy, proof, identity, validity and campaign fields outside the
fixed-core projection remain grammar-checked and source-bound but are not all
individually semantically checked. An adversarial differential sweep found
fully rehashed outer-field artifacts that C accepts and Python rejects,
including empty creation time, zero capture-age limit, zero helper ABI, and
empty policy/semantic proof digests. The proof-digest counterexamples are
preserved in a test.
`storage_result_digest_verified=1` is therefore not a complete cold-intent
verdict.

Before a kernel consumer is even considered, a separately reviewed implementation must close full v3 semantic replay, fuzz the complete parser, and independently compare Python/C acceptance across adversarial corpora. That work still would not supply a trusted root, trusted time, persistent rollback floor, exact current card identity/capture, two-role Ed25519 verification, electrical qualification, durable journal, or physical recovery evidence. No load or execution ioctl is wired here.

## Reproducible host tests

```sh
make -C kernel cib1-parser-test
make -C kernel cib1-parser-test HOSTCFLAGS='-fsanitize=address,undefined -fno-omit-frame-pointer'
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
rehashed false result digests for all five kinds are rejected. The 28
differential host tests pass with Clang ASan/UBSan on this revision. The MAIN-image checks compare against the packed core without a
512-word stack copy. The `cib1-parser-object` target is compile-only and does
not link the parser into a module.
