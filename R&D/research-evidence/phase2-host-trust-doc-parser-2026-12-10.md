<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Host-only C trust-document parser, 2026-12-10

This is a bounded **offline model**, originally separate from the CIB1 parser,
approval binding model and OTP module. A later
[host-only composition](phase2-host-integrated-admission-2026-12-10.md)
connects the first three under caller-supplied trust inputs. Neither the
parser nor that composition connects to the OTP module. They have no PCI,
MMIO, ioctl, pulse or authority path.

The new [`170hx_xray_trust_docs.c`](../../kernel/170hx_xray_trust_docs.c)
parses a narrow canonical-JSON subset of a trust root and keyset. It checks a
caller-supplied root SHA-256 pin, root-to-keyset digest binding, exact schema
and two-role policy shape, Ed25519 SPKI/key-ID derivation, root/keyset/key
validity windows, minimum/highest-seen epochs, duplicate keys and policies,
and revocation effective times. It returns an inline copied fact snapshot
and no approval or execution bit. Source SHA-256:
`391f403af0d175e0b199da7a070f9731927e74e46bd43c282ef90a53fa2625fe`.

The parser deliberately refuses escaped or non-ASCII JSON strings,
alternate timestamp spellings, excessive document/array sizes and a keyset
with any duplicate principal. Python permits some of those shapes; in
particular, Python enforces distinct principals on the selected approval
pair rather than on every key in the keyset. This is a conservative
C-reject/Python-accept subset, not full trust-document parity. The C parser
matches Python's actual nonempty-string rule: a whitespace-only identifier
passes, and the root fingerprint is checked for lowercase SHA-256 hex shape
without an invented equality relationship.

Nine focused host tests pass, including a valid parsed snapshot, revocation
boundary, invalid document relationships, explicit unsupported grammar,
duplicate-principal refusal, and full-position keyset/root byte mutation
sweeps with selected replacements. Strict C compilation, Clang static checks,
Ruff and an ASan/UBSan host harness also passed. The new C source and
header pass Clang Format against a retained Linux-style file, SHA-256
`1b95b49b2e00081b904c5f7861b28473ac1ac04f3671a3823f171c0c909fa3bc`.
The root pin, current time, epoch floor and hash
callback in these tests are caller supplied. A real device-bound trust
consumer would need a provisioned root, trusted time, persistent rollback
anchor, retained prior-keyset digest for authenticated rotation, complete
accepted grammar, kernel-held signed approval integration and current
card-owned capture. None is supplied by this model; the OTP contract remains
disabled with `EOPNOTSUPP`.
