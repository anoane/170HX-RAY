<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2 host-only CIB1 admission composition — 2026-12-10

## Scope and verdict

The new host-only composer joins three already separate models: CIB1 structural/integrity parsing, pinned root/keyset parsing, and two detached Ed25519 approvals. It has no PCI, MMIO, ioctl, OTP module, or live command. A zero return means the supplied artifact passed this **offline model**. `execution_authorized` is invariantly false. It is not a production or physical eligibility decision.

The compiler rejects this composition unless all three `*_HOST_TEST` guards are set. No existing parser source, kernel executor, roadmap, README, runbook, or release manifest was changed for this step.

## Exact binding chain

1. Parse the same immutable CIB1 bytes structurally, including the typed storage-result digest. Abort before trust parsing if this fails.
2. Parse root and keyset bytes against a caller-supplied 32-byte root pin, clock and previously seen epoch. `trust_documents_valid` reports this stage, independently of any policy match.
3. Navigate the structurally validated typed document to extract `authorization_policy.{trust_domain,policy_id,policy_sha256,minimum_trust_epoch}`, `campaign.{campaign_id,epoch_index}`, `created_utc`, and `validity.{not_before_utc,expires_utc}`. Check the policy digest against CIB1 fixed core offset `352` and the epoch against the structural summary. Match the parsed policy ID/hash/domain and epoch floor against the parsed snapshot. This stage is named `policy_document_match`; it does **not** claim a signature.
4. Derive all approval expectations from those parsed bytes and the snapshot keys. Select distinct active, unrevoked author and independent reviewer principals. Verify both detached approvals against the exact binary-domain statement. Only `two_person_approvals_valid` reports successful signature and statement checks.

No approval expectation for policy, campaign, transaction kind, epoch, validity, source hash, key, or root/keyset window is accepted from a caller argument. The only caller arguments affecting trust are the raw bytes, cryptographic callbacks, root pin, clock and rollback floor; they are marked as caller supplied in the result. The caller must guarantee buffer immutability during this synchronous call and must provision the callbacks, pin, clock and rollback state independently. `const` pointers do not establish provenance or prevent concurrent mutation.

## Focused evidence

`python3 -B -m unittest -v tests.test_cib1_host_admission` passes 10 tests. The tests compare the C composition with Python `verify_approved_binary` across all five typed transaction kinds. They cover reversed approvals, wrong root pin, rollback floor, mutated binary and approval bytes, revoked signer, changed trusted policy digest, future validity, multiple eligible reviewers, and a table of ten CIB1 approval-bound fields. For each valid changed binary, fresh approvals pass both models and old approvals fail both. A separately re-signed approval with the wrong source-intent digest also fails both models. All successful cases still have `execution_authorized=false`.

`XRAY_ADMISSION_SANITIZERS=undefined python3 -B -m unittest -v tests.test_cib1_host_admission` passes the same 10 tests. The optional, rerunnable standalone sanitizer entrypoint is:

```sh
python3 -B tests/run_cib1_host_admission_sanitizers.py
```

It uses `pkg-config libcrypto`, compiles `tests/cib1_host_admission_sanitizer.c` with `-fsanitize=address,undefined -fno-sanitize-recover=all`, generates fresh signed fixtures from the current native Python producer in a temporary directory, and runs all five typed kinds. Each invocation verifies an approved specimen and checks 32 distributed single-byte binary mutations. The 2026-12-10 run reported `ASan/UBSan pass` for `ff_plan`, `fpf_plan`, `iff_prefix_plan`, `iff_retarget_plan`, and `iff_empty_plan`. It makes no device call and leaves no fixture or executable in the repository. This optional command is outside the default suite because it needs a sanitizer compiler and OpenSSL development headers.

Strict `-std=c11 -Wall -Wextra -Werror -pedantic` compilation of the composer passed. `clang-format --dry-run --Werror`, Ruff critical rules, Ruff format, `PYTHONPATH=. pylint -E`, Bandit high-severity, and `git diff --check` passed for these files. The ASan/UBSan executable was used because macOS strips `DYLD_INSERT_LIBRARIES` from the Homebrew Python process, preventing ASan interception through the ctypes test route.

## Limits and next gate

- This is a conservative ASCII/whole-second UTC subset of the Python approval grammar. Python-valid escaped, Unicode, or fractional-time values may fail closed in C. The C structural parser also lacks complete Python v3 semantic parity; this composition does not repair that gap.
- The trust parser reads `previous_keyset_sha256` but does not compare it with a retained prior keyset digest. Real rotation therefore needs a separately persisted, authenticated chain check.
- The source bytes, callback behavior, pin, clock, and rollback floor have no hardware-rooted provenance here. There is no durable journal, kernel ownership, rollback persistence, power-loss proof, physical specimen, or execution path.
- The local named constant `XRAY_CIB1_CORE_POLICY_SHA256_OFFSET=352U` mirrors the same wire field checked by the existing structural parser; it is bounded against the 4608-byte fixed core. A future shared wire-layout definition should replace duplication when parser APIs evolve.

## Source identity for this audit

| Source | SHA-256 |
|---|---|
| `kernel/170hx_xray_cib1.c` | `49ffbc061ed8b5777df3481c21ed615e97380c893c7353e8e54fc9b129ce2ddd` |
| `kernel/170hx_xray_trust_docs.c` | `391f403af0d175e0b199da7a070f9731927e74e46bd43c282ef90a53fa2625fe` |
| `kernel/170hx_xray_cib1_trust.c` | `640e8d6f0cdbfa3ead8467bd9c29980a7c76938f42599d5c9175c03075d518d1` |
| `kernel/170hx_xray_cib1_host_admission.c` | `fda23d2f4c01740d46b0c02bd5eb098aebaf5d0ba86cf696f2ff98a7e2d17f9b` |
| `kernel/170hx_xray_cib1_host_admission.h` | `5dde367ed5a0457054447a5807f3ad2d90af2a90da0208eb4ee6c4b2796b4a0b` |
| `tests/test_cib1_host_admission.py` | `d980eeff000d47c5ba4fdf0fbfa1b1d32b91aebf3ddbfa8b123cfbba0762d50e` |
| `tests/cib1_host_admission_sanitizer.c` | `de5a719d4461b7c6e3492a1e9b45ce3c97d63bc57db45f1bf737df24fc8e5f72` |
| `tests/run_cib1_host_admission_sanitizers.py` | `02afdfd35c1d0ed08f8721dc52c8eeb239e64cf5069e762bc571e7bab5f6db96` |
