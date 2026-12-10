<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CMP Wiki API-search discovery adjunct: 2026-12-10

The [138-page dated inventory](cmp-wiki-voltage-search-index-2026-12-10.md)
was built from the requested `Special:Search` result. The existing
[revision watch](cmp-wiki-revision-watch-2026-12-10.md) detects edits to those
pinned titles, but it does not detect a new page. The new read-only
[`check_cmp_wiki_discovery.py`](../../tools/check_cmp_wiki_discovery.py)
queries MediaWiki `list=search` for `Voltage-glitch unlock` in namespace 0.
The normal checker requires a
[dated, exact API-hit baseline](../../tools/cmp_wiki_api_search_pins.json);
it reports missing prior hits, changed page IDs and new hits rather than treating a
degraded one-hit search result as clean. It also compares new titles with the
138-page inventory. The initial
[hosted bootstrap run](https://github.com/anoane/170HX-RAY/actions/runs/48590242050)
on exact public commit `41f334721e06c580c546c57ff3278f9e66f3116d`
returned a baseline candidate at `2026-12-10T16:14:42Z`: 31 namespace-0
API hits, all 31 titles present in the 138-page inventory, with root page ID
539 and no unindexed title. The titles were checked against that inventory;
their page IDs come from the hosted API response and were pinned without an
independent page-ID match to the title/revision inventory. The workflow
compares this set weekly and on manual dispatch. The
[first hosted normal comparison](https://github.com/anoane/170HX-RAY/actions/runs/48591808542)
on exact public commit `3433a881a99f51ad880a0e4599c5d4cd964e57bc`
returned `NO_CHANGE` on all 31 pinned API hits, with zero new, missing or
unindexed candidates and no transport error. The first scheduled run remains
unobserved. Neither mode can
update the inventory or import a claim. The offline `--validate-only` mode
checks both the 138-page inventory and the pinned 31-hit baseline without
making a network request.

**Scope limit:** MediaWiki API `list=search` is not identical to the HTML
`Special:Search` profile used for the 169 search entries that produced the
138-page inventory. Indeed, 107 inventory pages were absent from the
31-hit API query on this date. A zero-candidate result means only that this
API query returned no new title. It does not prove that the Wiki, the original search,
Discord, external articles or the R&D source inventory is complete. A new
candidate requires a dated page diff, source attribution and independent
technical review before the inventory or planner changes.

The local live query on December 10 returned HTTP 403 and the checker
reported `REMOTE_ERROR`; it made no inference about the result set. Offline
tests cover the response grammar, duplicate-key refusal, missing-root and
truncation refusal, contraction detection and candidate classification. A
valid API response can still contain inaccurate or outdated community claims.
