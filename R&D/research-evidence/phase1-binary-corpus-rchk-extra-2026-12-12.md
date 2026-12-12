<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 1 binary corpus search and RCHK extra-column boundary, 12 December 2026

The original correction-author GA100DMP/GA100PLN binary, public key and
collector remain absent from the inspected corpus. The bounded search
included 38 CMP Wiki uploads and 520 decompressed ZIP/TAR members; 17,919
direct Discord-export files, 1,948 ZIP members and 24 7z members; and 40
completed local Git-history searches with 41,787 enumerated object records.
No original filename or binary magic was found. One apparent raw-string
match came from compressed PDF bytes rather than a valid binary frame. An
additional ESP32 repository's history enumeration stalled and was
interrupted, so this is not an exhaustive search of every published object.
Its current tree path/content search was clean. A Console `guarded.py`
reader shares some collector register logic
but is not a GA100DMP binary-frame producer.

A separate synthetic GA100PLN regression found that an `RCHK` list containing
both the known required column pair and an additional **unknown protected
column** previously reported `typed_complete=true`. XRAY now requires the
`extra_protected_columns` list to be empty before awarding typed completeness.
The additional column remains visible in the parsed artifact, but the
top-level `typed_adjacent_rchk_complete` flag is false and execution stays
ineligible. This fixes a false completeness label; it does not identify the
unknown column or reject a signed plan solely because it contains one.
Forty-five targeted binary tests passed with the new regression.

The original signed bytes and author public key are still required to test
signature, `IDV2`, complete `BASE/POST`, ordered `STEP`, masked `COND` and
`RCHK` interpretation against a genuine producer artifact. A synthetic
rehashed plan cannot substitute for that evidence.
