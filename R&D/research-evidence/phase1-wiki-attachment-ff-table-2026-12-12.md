<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CMP Wiki attachment and historical FF-TABLE audit, 12 December 2026

The [complete dated Wiki archive](cmp-wiki-full-snapshot-2026-12-12.md)
contains 38 uploaded files. A read-only scan of those downloads and 520
decompressed archive members found no original `GA100DMP`, `GA100PLN`,
Ed25519 public key, or likely signed-plan filename. No member was skipped and
no archive extraction error occurred. This is a bounded corpus result, not
proof that such artifacts do not exist elsewhere.

The Wiki's [ff-calc upload](https://cmp.wiki/wiki/File:CMP-170HX-ff-calc-2026-11-21.py)
is file page 593, revision 2407, last page edit 2026-11-22 19:48:17 UTC;
its 22,936-byte upload was timestamped 2026-11-22 14:38:50 UTC and hashes to
SHA-256 `dcd499b566a407c53b518e98bdcd56caf072a3a2148ad369cfa89aa18def5e85`.
It is byte-identical to a previously retained Discord attachment, so the
Wiki is a second host for the same source, not independent corroboration.
The associated retained output hashes to SHA-256
`8e3e0c7997ac3ecd6a5e357cc1ff6dcedbc5c7437f4e07a0c67981948b5d8719`
and contains three printed `FF-TABLE-BEGIN/END` records. This text is a
distinct transport from current ffcalc JSON; any printed `reg w` commands are
untrusted prose, not an execution grammar.

`xray_ff_table_import.py` now preserves the exact text bytes (`B0`) and
extracts only internally consistent claimed FF rows (`P`). It rejects
duplicate or out-of-range rows, malformed words, mismatch between displayed
chain/offset/data and record bits, ambiguous marker pairs and commands inside
the table. The historical producer's emitted FF row interval is 222–487;
the parser checks both boundaries and refuses a factory-column row. This is
that producer's rule, not a universal GA100 physical descriptor. All 512
physical MAIN rows remain unknown because a proposed table
is not a physical capture. The parser does not award decoded-state `B3`,
physical-plan `B4`, execution eligibility, or a complete post image. Seven
targeted tests cover populated and empty producer tables, the row boundaries,
and the retained three-record specimen when available. They passed in the
public tree; Ruff passed on the two new files.

The Wiki [CMPGlitch ZIP](https://cmp.wiki/wiki/File:CMPGlitch-20261115-cmpwiki.zip)
is likewise byte-identical to a prior local copy. Its files provide no new
original GA100PLN/DMP bytes or physical qualification of a burn.
