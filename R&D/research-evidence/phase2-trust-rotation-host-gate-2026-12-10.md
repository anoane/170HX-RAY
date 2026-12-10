<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 2 host-only keyset continuity gate, 2026-12-10

## Observed gap

The current Python `validate_trust_keyset()` checks only the shape of
`previous_keyset_sha256`. `trust_status()` and native-plan verification
validate the current root's pinned keyset digest and an epoch floor, but do
not compare the previous-keyset field to a retained earlier keyset digest.
The separate C trust-document parser retains the field in
`xray_td_snapshot` without doing that comparison. A focused regression
constructs a valid, newly root-pinned epoch-4 keyset with
`previous_keyset_sha256` set to 64 zero hex digits. Python `trust_status()`
reports `PASS` under the caller-supplied new root pin and epoch-3 floor; the
C parser accepts the documents. This is a rotation-history gap, not a
signature forgery or an OTP bypass. Both existing models remain offline.

## New bounded check

`kernel/170hx_xray_trust_rotation_host.{c,h}` adds a separate host-only
continuity gate that accepts two previously parsed, in-memory C snapshots.
It requires the same trust domain and one of two conditions:

1. The epoch and complete keyset SHA-256 are both unchanged.
2. The candidate epoch is exactly one above the retained prior epoch, and
   its `previous_keyset_sha256` exactly equals the retained prior keyset
   SHA-256.

The exact one-step rule is a **chosen conservative policy**, not a GA100,
Linux, Ed25519 or third-party format requirement. A multi-epoch transition
must present and validate each intermediate snapshot in order. The check
refuses missing/mismatched backlinks, same-epoch keyset replacement, skipped
epochs, rollback, domain changes, a tampered retained digest and a
noncanonical in-memory domain buffer. Failures clear the output. The result
reports whether a non-null prior was supplied by the caller, without
authenticating it, and always has
`execution_authorized=0`.

The retained prior snapshot is only a function argument today. This gate
cannot verify that it came from trusted durable storage, cannot authenticate
a replacement root pin, and cannot prevent disk-image rollback. It is not
linked to `xray_cib1_host_admit`, the OTP module or any ioctl. Production
rotation would require a separately provisioned root update, an
authenticated retained prior digest and monotonic epoch, trusted time and
crash-safe persistence. A successful host check is **not** an authority
decision.

## Reproducible checks

```sh
python3 -B -m unittest -q tests.test_cib1_trust_rotation_host
XRAY_ROTATION_SANITIZERS=undefined python3 -B -m unittest -q tests.test_cib1_trust_rotation_host
```

The focused suite passed eight tests on Python 3.15.3 and Python 3.9.6,
including the explicit Python-`PASS`/continuity-refusal witness. The same
eight tests passed with UBSan on the C library. Strict C11 compilation,
Linux-style Clang Format, Ruff critical/format, Pylint errors-only and
Bandit high-severity checks passed on the added files. A direct C compile
without `XRAY_TRUST_DOCS_HOST_TEST` failed at the host-only header guards.
No device, controller, glitch adapter, volatile write or OTP path was called.

| Source | SHA-256 |
|---|---|
| `kernel/170hx_xray_trust_rotation_host.c` | `a136ca74cd05dee7dc049cf7380b6ce6f9aa5b3532ea34637fe9c47edac4ef85` |
| `kernel/170hx_xray_trust_rotation_host.h` | `fb421c8671b6cdcae4b0c5e6f125ce6ee53725db5972caac2a1a1910ae722040` |
| `tests/test_cib1_trust_rotation_host.py` | `437283b13f43a1ba5c4c4d1bf44c20a5afcfa8997d383b550368ba9c5ca78f43` |
| `kernel/170hx_xray_trust_docs.c` | `391f403af0d175e0b199da7a070f9731927e74e46bd43c282ef90a53fa2625fe` |
| `xray_crypto.py` | `f4b4f1d4040c5ecdec4d6ea9689c8b980b0b9882d8ab106e6745ce8c099a0a66` |
