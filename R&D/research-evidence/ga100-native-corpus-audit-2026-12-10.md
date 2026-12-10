<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Native GA100DMP/GA100PLN corpus search, 2026-12-10

**Result:** no correction-author GA100DMP, GA100PLN or matching Ed25519 public
key was found in the searched local corpus. This is a bounded negative search,
not evidence that the author lacks those artifacts or that no copy exists
elsewhere. The [November 28 correction](../core/RUNBOOK_CORRECTION_2026-11-28.md)
offers to supply signed plans, dumps and journals but contains decoded claims,
not the native binary files or verification key. The retained correction text
has SHA-256 `8b4069d0871d9795f5db456e8d435f088caae0a7d885388dc6e65492ec6feb0f`.

## Search performed

- Indexed file names across the workspace, including hidden files, for
  `.ga100dmp`, `.ga100pln`, `.dmp`, `.pln`, public-key PEM and Ed25519-key
  names. Matches were unrelated vendor-source keys; no format artifact or
  corresponding correction-author key was identified.
- Read the first eight bytes of 58,208 standalone files outside large vendor
  source trees and generated caches. None began with `GA100DMP` or `GA100PLN`.
- Checked member names and first eight bytes in 56 ZIP archives (4,351 file
  members) and 28 TAR.GZ archives (10,963 file members), excluding unrelated
  generated driver-build archives. No native-format name or magic matched.
- Listed member names and inspected the first eight bytes of 24 file members
  in five 7z archives. None had a matching format/key name or magic.

The search did not inspect encrypted archive contents, every vendor-source or
generated-build file, or private external holdings. Filename and eight-byte
magic tests cannot detect a file embedded inside another opaque binary.

## Consequence

The existing binary parser tests use independently generated synthetic
fixtures. They establish the implemented grammar and fail-closed behavior,
not byte parity with a correction-author artifact or validation of the
reported two-card execution. Phase 1 remains open until the original bytes,
public key and same-die provenance are supplied and independently replayed.
