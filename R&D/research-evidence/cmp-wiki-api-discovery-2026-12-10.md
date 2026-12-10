<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CMP Wiki API-search discovery adjunct: 2026-12-10

The [138-page dated inventory](cmp-wiki-voltage-search-index-2026-12-10.md)
was built from the requested `Special:Search` result. The existing
[revision watch](cmp-wiki-revision-watch-2026-12-10.md) detects edits to those
pinned titles, but it does not detect a new page. The new read-only
[`check_cmp_wiki_discovery.py`](../../tools/check_cmp_wiki_discovery.py)
queries MediaWiki `list=search` for `Voltage-glitch unlock` in namespace 0.
The normal checker requires a dated, exact API-hit baseline; it reports
missing prior hits, changed page IDs and new hits rather than treating a
degraded one-hit search result as clean. It also compares new titles with the
138-page inventory. Its initial
[manual bootstrap workflow](../../.github/workflows/cmp-wiki-discovery.yml)
only emits a baseline candidate for review. A recurring schedule will be
enabled after that set is captured, reviewed and pinned. Neither mode can
update the inventory or import a claim.

**Scope limit:** MediaWiki API `list=search` is not identical to the HTML
`Special:Search` profile used for the 169 search entries that produced the
138-page inventory. A zero-candidate result means only that this API query
returned no new title. It does not prove that the Wiki, the original search,
Discord, external articles or the R&D source inventory is complete. A new
candidate requires a dated page diff, source attribution and independent
technical review before the inventory or planner changes.

The local live query on December 10 returned HTTP 403 and the checker
reported `REMOTE_ERROR`; it made no inference about the result set. Offline
tests cover the response grammar, duplicate-key refusal, missing-root and
truncation refusal, contraction detection and candidate classification. The
first hosted bootstrap query and baseline review are pending. A valid API
response can still contain inaccurate or outdated community claims.
