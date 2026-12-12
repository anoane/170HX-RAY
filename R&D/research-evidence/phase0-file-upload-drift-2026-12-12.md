<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 0 File-upload stability check (2026-12-12)

## Gap and correction

`tools/scrape_cmp_wiki.py` captured File-page `imageinfo` before downloading
attachments, but its final stability pass checked only page inventory and
wikitext revision IDs. An upload could change during a long capture while the
File page kept the same wikitext revision. The prior code could then label the
archive `complete` even though its attachment bytes and final upload metadata
described different instants.

The capture now preserves the first `imageinfo` result separately from local
`download` fields. Its final stability pass queries the same File-page IDs
again and compares status, SHA-1, size, URL, MIME type and upload timestamp.
A changed upload adds explicit drift and makes the capture `incomplete`.
An imageinfo request or identity failure also leaves the archive incomplete.
This adds a bounded metadata pass; it does not fetch an attachment twice.

## Verification and limit

An offline regression holds the File-page identity and revision fixed, then
changes `imageinfo` from no upload to an uploaded object. It verifies explicit
upload drift; an unchanged control has no drift. All 14 scraper tests and
Ruff E4/E7/E9/F checks pass.

A complete live capture at `2026-12-12T04:20:58Z` made 194 bounded requests:
418 article pages, 38 File pages with 38 downloaded uploads, 456 revision-
bound page texts and 51,391 outbound links. The four added requests are the
final imageinfo batches for those 38 File pages. It reported zero errors and
zero drift; offline `verify()` returned `verified-complete`. The manifest's
SHA-256 is
`5ecf2e1c23e98388f72670df1066f9f9b9c7ad75cf22f49089c81263df718d6a`.
The 42-MB archive was retained in the private research source collection.
Relative to the prior complete snapshot, every page revision/content hash,
upload metadata and byte hash, Cargo generation, and outbound-link hash
matched. These checks cover saved bytes and two observations of remote
metadata; they do not prove any wiki fuse claim is correct.

## Local archive verifier boundary

The audit also found that `verify()` trusted manifest-controlled Cargo paths
and a File SHA-1 string before constructing local read paths. A crafted
manifest could point at an otherwise matching file outside the archive. The
verifier now requires the exact v1 Cargo folder/table paths, URL and digest
tokens, and complete saved imageinfo facts. All archive reads use a bounded
regular-file opener that walks from the archive directory with `O_NOFOLLOW`
for every parent and the final member. A matching file symlink and a directory
symlink are both refused, as are lexical `../` Cargo paths. The original and
new 456-page private captures both still return `verified-complete` under the
stricter verifier. An explicitly incomplete archive may still retain metadata
for an upload above the download cap without opening its absent bytes. This
is local archive integrity enforcement, not a remote
signature or independent confirmation of wiki content.

A second metadata read narrows the capture race, but cannot prove that the
remote upload will remain unchanged after the final query. Source claims
remain review-only; this change adds no planner coordinate or execution
authority.
