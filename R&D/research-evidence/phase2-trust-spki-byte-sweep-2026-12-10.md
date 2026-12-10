<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Trust-key SPKI refusal and full-position keyset sweep

Observed 2026-12-10. This is a hardware-inert, offline parser comparison. It
does not provide a trusted root, trusted clock, rollback store, card-owned
capture or execution authority.

The original Python trust-key loader caught `TypeError` and `ValueError`
from `serialization.load_der_public_key()`, but an otherwise well-formed
SPKI with an unknown algorithm OID raised cryptography's
`UnsupportedAlgorithm` directly. A one-byte OID mutation in a canonical
root/keyset reproduces the untyped exception. The loader now wraps that
specific exception as `NativePlanError("invalid SubjectPublicKeyInfo DER")`;
the new regression requires the typed refusal. This closes an error-handling
gap, not a signature bypass.

The standing host-only C trust-document differential now mutates **every
byte position** of a canonical keyset using ten selected replacement bytes:
NUL, tab, newline, space, quote, `0`, `A`, backslash, DEL and `0xff`. For each
case it recomputes the root's keyset digest and root pin, then compares the
C parser's acceptance with Python's canonical loader and keyset validator.
In one observed run, 11,850 mutations comprised 11,629 Python-rejected and
221 Python-valid cases, with zero C acceptance of a Python-rejected case and
zero untyped Python exceptions. The generated Ed25519 public keys vary
between runs, so exact subcounts may vary; the standing test requires at
least 11,000 mutations. C may conservatively reject Python-valid cases
because its grammar is narrower. A companion full-position root sweep
observed 3,471 mutations, including 3,307 Python-rejected cases, with zero
C false accepts and zero untyped Python exceptions. Its standing test
requires at least 3,000 mutations. A finite single-byte corpus cannot prove
full cross-language parity or trusted-source authenticity.

Reproduce the focused check with:

```sh
python3 -B -m unittest -q tests.test_cib1_trust_docs \
  tests.test_native_plan_auth.NativePlanAuthTests.test_unsupported_spki_algorithm_is_typed_refusal
```
