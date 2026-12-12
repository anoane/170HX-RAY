<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CMP Wiki revision archive and source catalog

The [CMP Wiki](https://cmp.wiki/wiki/Unlocks) is a useful discovery index,
not an authority for a fuse coordinate or irreversible operation. Wiki pages
can repeat the same Discord message, and a recent wiki edit can import an
older report. The capture, metadata watch and offline catalog below preserve
those distinctions.

## Full local capture

From the XRAY repository root, choose an output directory **outside** this
repository:

```sh
python3 tools/scrape_cmp_wiki.py ../research-sources/cmp-wiki-snapshot-YYYY-MM-DD
python3 tools/scrape_cmp_wiki.py ../research-sources/cmp-wiki-snapshot-YYYY-MM-DD --verify-only
```

The first command reads the public wiki API. It enumerates namespace-0
articles and namespace-6 File pages, captures their exact revision text,
downloads the File uploads with size/SHA-1 checks and local SHA-256, saves the
five advertised Cargo tables, and records outbound link occurrences. It
checks that each imageinfo response still has the requested File page ID,
namespace and title; a page move during that fetch is an error. It
rechecks the page inventory and revision IDs after the capture. Requests are
paced and retried within fixed limits. `manifest.json` states `complete` only
if every requested stage passed without skips, errors or drift. A partial
result exits 2 and remains explicitly `incomplete`.

`--resume` checks saved bytes and fetches missing or newer revisions without
replacing immutable revision files. `--verify-only` makes no network request
and verifies the saved manifest, page bodies, uploads, tables and link index.
For a complete archive, it also requires one imageinfo entry for each saved
File page, checks the page namespace counts against the actual entries, and
rejects an entry outside the captured article/File namespaces;
an internally edited summary cannot hide a missing File-page record.
`--no-cargo`, `--no-file-downloads` and `--no-stability-check` are available
for bounded investigations; they mark the result incomplete. Run `--help`
for the remaining timeout, pacing and request-budget options.

The raw capture includes content under the wiki's CC BY-SA terms and possibly
separately licensed uploads. Keep it in the local research archive. Publish
dated summaries with links and attribution, not an unreviewed content mirror.

## Full metadata watch

```sh
python3 tools/check_cmp_wiki_full_inventory.py --validate-only
python3 tools/check_cmp_wiki_full_inventory.py
```

The public-safe baseline pins 456 page IDs, revisions and upload metadata to
the verified 12 December snapshot manifest. The watch enumerates the current
namespace-0/6 inventory and compares page identity, revision and upload
SHA-1/size/time. It fetches no raw wiki text or upload bodies. Exit status 0
means no change, 1 means new/missing/changed pages or uploads, 2 means a
remote or ambiguous result, and 3 means invalid pins. A daily/manual GitHub
Actions workflow runs the same check after the new public revision is pushed;
its [first manual hosted run](../R&D/research-evidence/phase0-github-full-watch-first-run-2026-12-12.md)
completed successfully on the pinned 456-page no-change state. The scheduled
trigger and a real drift/error alert remain untested. Any drift starts a
dated source review. It does not update pins or XRAY policy automatically.

## Underlying-source catalog

```sh
python3 tools/catalog_cmp_wiki_sources.py \
  ../research-sources/cmp-wiki-snapshot-YYYY-MM-DD \
  ../research-sources/cmp-wiki-catalog-YYYY-MM-DD
```

This command is offline. It parses `{{Source|...}}` templates with nested
template/link awareness, retains page ID, exact revision, wiki edit time,
source handle/date/URL and parse issues, and groups repeated links by a
conservative underlying-source ID. Discord message IDs and pinned GitHub
commits can be deduplicated; mutable repository URLs remain labeled mutable.
Before counting a source, it calls the scraper's offline verifier over the
saved manifest, page bodies, uploads, Cargo tables and link index. A stale
`complete` marker with a truncated page list or inconsistent summary now
fails. `--allow-incomplete` permits only an internally verified incomplete
subset; it cannot override a failed integrity check. This does not
authenticate the wiki or any cited report.
For Discord links, the catalog also derives message creation time from the
Snowflake ID and records the cited date's signed UTC-day offset. The derived
time dates the message, **not necessarily the event described in it**;
missing or malformed dates remain separate and never inherit the wiki edit
time. This makes recency comparisons reviewable without treating a later wiki
edit as new hardware evidence.
It writes `summary.json`, `occurrences.jsonl` and `sources.jsonl` to a fresh
local directory. An occurrence or normalized ID is a citation, **not** an
independent hardware experiment.

## Review rule

For any proposed map, bit, sequence or performance claim:

1. Cite the exact wiki page revision and the underlying report's date and
   source ID. Count repeated citations of that report once.
2. Read the underlying report and its raw artifacts; separate a register
   readback from a functional workload and a warm state from a cold one.
3. Keep inferred and architecture-transferred coordinates as review-only
   until same-die physical and functional evidence closes the claim.

The [12 December capture result](../R&D/research-evidence/cmp-wiki-full-snapshot-2026-12-12.md)
records the tested inventory and its limits. Neither tool modifies XRAY's
planner, GPU state or execution policy.
