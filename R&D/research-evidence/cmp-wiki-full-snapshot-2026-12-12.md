<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CMP Wiki full inventory and provenance pass, 12 December 2026

This is a **source discovery and integrity result**, not fuse-map authority.
The [CMP Wiki API](https://cmp.wiki/w/api.php), its
[agent guidance](https://cmp.wiki/wiki/CMP_Wiki:For_agents) and its
[Cargo data index](https://cmp.wiki/data/index.json) were read with the
[revision scraper](../../tools/scrape_cmp_wiki.py). The raw archive is retained
outside the public XRAY tree. Wiki text and Cargo rows retain their CC BY-SA
source attribution; uploaded files are retained locally for review and are not
republished here.

## Capture and integrity

At `2026-12-12T00:31:16Z`, the scraper recorded all **418 namespace-0 pages**
(including 42 redirects) and **38 namespace-6 File pages** at exact revision
IDs. It also captured all 38 uploaded file bodies (13,709,129 bytes total),
their imageinfo size/SHA-1 and local SHA-256, five dated Cargo tables, and
51,391 outbound URL occurrences. The Cargo generation time was
`2026-12-11T14:40:12Z`; row counts were Recipe 58, Platform 27,
Confirmation 139, Unlocks 13 and SellerReport 110. A second page-inventory
and revision pass found no drift. The manifest reports **zero errors and zero
skipped stages** across 190 requests. Offline `--verify-only` returned
`verified-complete`. The local manifest SHA-256 is
`f581263f3486c2e1c6b071081a9bea24326fb92eff87e50c0b2b0a4e28636dc1`.
After the capture, the offline verifier gained a File-page/imageinfo
inventory consistency check. Its 13 scraper contract tests pass, including a
case that removes one File page's metadata and edits the reported metadata
count, and one that forges an unexpected namespace. The unchanged 456-page
local archive still returns `verified-complete`
with that stricter verifier. This is archive integrity evidence, not an
independent hardware result.

A later read-only catalog admission review found that the source catalog had
trusted the manifest's `complete` string without checking its summary against
the saved page list. A self-contained fixture declared 456 captured pages but
listed only two; the old catalog labeled that subset `complete`, while the
scraper verifier correctly refused it. The catalog now calls that offline
verifier before parsing sources. Its new regression rejects the truncated
manifest even with `--allow-incomplete`; a valid incomplete archive remains
catalogable only when explicitly requested. Imageinfo fetches also now refuse
a same-ID response with a changed File-page namespace or title. Both are
local consistency checks, not new evidence about the hardware or cited
reports. The original 456-page archive still verifies as complete under the
new code. Re-running the catalog on it preserves 49,707 source occurrences,
27,302 normalized linked references and 29 immutable-source date conflicts.

The earlier [138-page search archive](cmp-wiki-voltage-search-index-2026-12-10.md)
is a strict subset: all 138 page IDs and revision IDs match this capture. The
complete inventory adds 280 article pages and 38 File pages. The old
31-hit API-search result is a search scope, not an inventory bound. The
December 10 local HTTP 403 observations were real for those attempts but do
not describe the successful December 12 API capture.

A separate [metadata-only full-inventory watch](../../tools/check_cmp_wiki_full_inventory.py)
pins all 456 page identities/revisions and the 38 upload metadata records.
Its retained local run at `2026-12-12T00:44:43Z` used 52 API requests and
reported `no_change`: zero new/missing pages, identity/revision changes or
upload changes. The retained result JSON SHA-256 is
`42091a80ff1bf1684235b0a673403dcaa3e63cae8d272885773498a88d4b8f23`.
The daily/manual workflow is present, but no hosted run of this new workflow
has been observed yet.

The [source-template catalog](../../tools/catalog_cmp_wiki_sources.py)
separates wiki edit timestamps from dates stated by underlying reports. It
finds 49,707 `Source` occurrences, 27,302 normalized linked references,
20,798 repeated occurrences, 10,811 references cited on more than one page,
and 1,607 occurrences without a normalized link. These are **citation
counts**, not independent experiments or confirmed fuse fields. The parser
also records 1,225 missing source dates, 55 positional fields and 1,522
templates carrying both `link` and `repo`; those ambiguities stay visible.
Twenty-nine immutable linked source IDs have conflicting cited dates, which
may reflect time zones or citation errors and require manual review rather
than automatic date selection. The final local catalog summary SHA-256 is
`3db78884a481a65f4217117ed1bc7e253989d110d4018043199ea30f530fb14f`.
All 29 conflicted IDs are Discord messages. Applying [Discord's snowflake
timestamp rule](https://docs.discord.com/developers/reference#snowflakes)
shows that every conflict set includes its message's UTC creation date;
19 alternatives are one day earlier and ten differ by 2–22 days. One
fuse-relevant example is Petri Krohn's RIR message `1558298536813006952`,
created **10 October 2026 at 02:02 UTC**: the [RIR page](https://cmp.wiki/wiki/RIR_fuse_burn)
uses October 10, while the [unlock history](https://cmp.wiki/wiki/Unlock_history:_who_found_what,_and_when)
uses October 9 for that same message. The ID date is message creation time,
not necessarily the date of the event discussed. None of these conflicts
resolves the November/December 8-GB VFI, native A100, ECC/DP or `DEVIDB`
questions.

## Targeted cross-checks

- The 17 newly included pages most relevant to fuse, ECC, NVLink, 8-GB limit,
  RIR, SM and PCIe confirmation contain 45 Discord URL occurrences but only
  41 distinct message IDs. All 41 were already cited in the older 138-page
  archive. Those pages repackage existing reports; they do not supply a new
  independent fuse coordinate, sequence or functional validation.
- Newly captured [File page 519](https://cmp.wiki/wiki/File:CMP-170HX-8GB-register-readout-2026-11-13-masked.txt)
  (SHA-256 `741d813dca568b9052287f521ca95b4e9c038de7c3686babebfc85912347e2d4`)
  provides a two-pass, 53-register masked
  `20c2` BAR0 specimen dated 13 November. Every offset is already covered by
  XRAY's register map, and its GPC/FBP/FBPA/FBIO values agree with the
  fixture geometry. It contains no physical MAIN/RIR image or functional
  unlock test. [File page 590](https://cmp.wiki/wiki/File:CMP-170HX-80GB-126SM-benchmark-2026-11-20.txt)
  reports a 126-SM, 80-GiB, Gen4 x16 configuration
  at a 200-W limit, but its arrays are only 512 MiB and it has no sampled
  power envelope or full-capacity test. [File page 591](https://cmp.wiki/wiki/File:A30-fuse-readout-AI-analysis-2026-11-21.txt)
  is A30 analysis that
  itself marks its MR8/96-GiB inference unproven. These are review fixtures,
  not new execution authority.
- The wiki's Allspark attachment has SHA-256
  `8fded81fc28a994441c5a776bcad70009e30b57da0dd849f4a7d97ad037cf671`,
  exactly matching the local `allspark.md`. Its substantive dates are
  18–20 November, regardless of a later wiki page edit. Its proposed answers
  for `DEVIDB`, ECC/DP and one `MAGIC_D` bit do not include a native A100
  physical image or isolated same-die experiment. It does not identify native
  chain-2 block 81. Its universal pre-write rule conflicts with its later FF
  example, and its two 96-GiB statements conflict with each other. See the
  [dated public source review](upstream-refresh-2026-12-12.md).
- The [CMPGlitch publication ZIP](https://cmp.wiki/wiki/File:CMPGlitch-20261115-cmpwiki.zip)
  has SHA-256 `2ab2e92effeca688acf59cfc04ae587cf3d01f16795d50fcbdbeade13e4a5e76`.
  The wiki identifies it as a modified publication copy of xPatrik's
  original, so the two copies are not independent reproductions.
- The [NVLink page](https://cmp.wiki/wiki/NVLink) distinguishes Kate's
  November 10 two-card `NV12` topology from a November 16 trained-link report
  without a public bandwidth number or explicit card variant. The runbook now
  separates topology confidence from end-to-end traffic confidence.

## Limits and next checks

The capture covers wiki namespaces 0 and 6 plus the five advertised Cargo
tables. It does not download the external Discord/GitHub links or assert that
the wiki inventory includes every private report. A wiki edit date does not
replace a Discord message date. Repeated pages or mirrored attachments do not
increase independent evidence. None of the captured text or binaries is
automatically imported into XRAY's physical map, planner or execution policy.
Unknown native coordinates and unqualified operations remain **NO-GO**.

The scraper has 13 offline unit tests and the catalog has eight. Both tools
pass Ruff lint and format checks. Python 3.9 grammar/target checks pass; live
runtime verification used Python 3.15. The remaining review is field by field:
compare a newly found claim with its original report date and raw capture,
then seek same-die physical and functional evidence before changing any
certainty or plan status.
