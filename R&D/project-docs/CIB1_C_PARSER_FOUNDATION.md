<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# XRAYCIB1 C parser foundation: structural only

`kernel/170hx_xray_cib1.c` is a hardware-inert parser for the [`XRAYCIB1` binary profile](BINARY_COLD_INTENT_V1.md). It is **not linked to the OTP module or any ioctl**. It has no PCI table, MMIO path, signer, trust store, command callback, or authority state. `XRAY_OTP_REAL_HW_SUPPORTED` remains `0`.

The API is `xray_cib1_parse_structural(bytes, length, sha256_callback, stream_hash_ops, callback_context, summary)`. A caller supplies a pure two-segment SHA-256 callback and incremental SHA-256 operations. The parser streams Python-compatible canonical JSON from the typed map to verify the core's `source_intent_sha256` without allocating a large scratch buffer. The parser does not allocate memory, interpret C structs from untrusted bytes, or require host OpenSSL in a kernel build. The host test supplies an OpenSSL EVP adapter solely for test digests. The caller owns and resets the streaming context after a failed parse. Input must be a stable, immutable, kernel-owned copy throughout the call; `const` does not prevent concurrent mutation. A successful return means **structural and selected cross-field consistency**, never approval, eligibility, or physical validation. The output summary is zeroed on entry so a failed parse cannot expose a previous summary.

## Checked today

- Exact 56-byte `XRAYCIB1` header, version, zero flags, lengths, 1 MiB cap, and payload SHA-256.
- Exact 4608-byte `XRAYCIF0` core, core SHA-256, scalar bounds, cold `20c2` and expected held `2080`, nonzero hashes, validity order, all four packed image hashes, both MAIN IDV2 hashes, MAIN monotonicity, and unchanged RIR.
- Canonical tagged-map grammar with bounded depth (20), nodes (50,000), strings (4096 bytes), arrays (2048), maps (64), sorted unique ASCII keys, bounded unsigned integers, strict UTF-8, no embedded NUL, no unknown tags, and no trailing data.
- Canonical source-JSON SHA-256 reconstructed from the entire typed map using the Python `ensure_ascii=True` escaping rules, including ASCII DEL and Unicode surrogate pairs. A rehashed edit to an otherwise unselected document field is now rejected unless the core source digest is also updated.
- Exact v3 schema and canonicalization tags, `execution_authorized=false`, five FF/FPF/IFF transaction-kind and grammar pairings, matching `intent` kind/grammar tags, and the four allowed glitch adapter types.
- Complete 512-word MAIN and 8-word RIR pre/post arrays; all nine fixed-core image, IDV2, policy, waveform and programming digests; every duplicate pre/post digest in `target.state` and `expected_post_state`; cold-capture size/hash, epoch, and held DSOV/CRC requirements cross-checked against the fixed core. The capture size must also satisfy the Python validator's `1 <= size_bytes <= 1 GiB` bound. This includes `target.state.capture_sha256`, the three `expected_post_state` digests, and every corresponding plane digest.
- Every fixed-core PCI scalar is cross-checked against both `target.pci` and `runtime_requirements.expected_held_pci`: domain BDF, revision, NVIDIA vendor, cold/held device, subsystem vendor/device, and PCI class. The fixed-core not-before and expiry seconds are cross-checked against the typed validity timestamps. The C timestamp parser accepts a bounded whole-second ISO-8601 subset, including `Z`, explicit offsets, optional seconds, and zero fractional seconds. Some other spellings accepted by Python's `datetime.fromisoformat` fail closed in C; no timezone or timestamp is silently left unbound.

The parser returns a small structural summary with the selected transaction kind, epoch, sizes, and hashes. The summary contains no trusted-identity, signature, eligibility, or authorization bit.

## Explicitly missing before any trust consumption

**The C parser is not equivalent to the Python reference validator.** It does not independently replay typed FF/FPF/IFF allocation and operation semantics. V3 policy and identity fields outside the fixed-core projection are grammar-checked and source-bound but not individually semantically checked. A forged document with a changed typed FF intent, a matching recomputed source digest, and unchanged post-image can still pass this structural parser while Python rejects its replay. The differential test asserts this remaining gap so a future integrator cannot mistake a structural success for a complete cold-intent verdict.

Before a kernel consumer is even considered, a separately reviewed implementation must close full v3 semantic replay, fuzz the complete parser, and independently compare Python/C acceptance across adversarial corpora. That work still would not supply a trusted root, trusted time, persistent rollback floor, exact current card identity/capture, two-role Ed25519 verification, electrical qualification, durable journal, or physical recovery evidence. No load or execution ioctl is wired here.

## Reproducible host tests

```sh
make -C kernel cib1-parser-test
make -C kernel cib1-parser-test HOSTCFLAGS='-fsanitize=address,undefined -fno-omit-frame-pointer'
```

The differential host tests generate current Python FF, FPF, and three IFF binary vectors; reject a one-bit mutation at every byte of the 27,362-byte FF vector; reject rehashed malformed tags, ordering, UTF-8, NUL, oversized integers, wrong typed kind, changed image, changed core, truncation, and oversize; verify Unicode and JSON-escape parity; reject rehashed edits to each fixed-core PCI scalar, both held/cold BDFs, both validity times, and duplicate image/capture digests; reject a fully rehashed 2 GiB capture size while accepting the 1 GiB boundary; verify equivalent UTC spellings, Unicode and JSON-escape parity; reject a rehashed adapter-serial change and unsupported adapter type; verify failed parses clear the output summary; and retain an explicit typed-replay counterexample. Both ordinary and ASan/UBSan host builds pass. `clang-tidy` with `clang-analyzer-*` (excluding C11 Annex-K insecure-API advice for `fprintf`) and Cppcheck warning/performance/portability checks report no remaining finding. A standalone kernel object compiled successfully against Debian 13 ARM64 `6.12.121+deb13` headers in a disposable container. The `cib1-parser-object` target is compile-only and does not link the parser into a module.
