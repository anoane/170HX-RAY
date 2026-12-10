<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CMP Wiki revision watch: 2026-12-10

The dated [search inventory](cmp-wiki-voltage-search-index-2026-12-10.md)
contains 138 unique page URLs, revision IDs, edit timestamps and local
wikitext hashes. The read-only
[`check_cmp_wiki_revisions.py`](../../tools/check_cmp_wiki_revisions.py)
checks every pinned page against the CMP Wiki MediaWiki API. It checks revision
identity and edit time; it does **not** refetch wikitext or revalidate the
stored wikitext SHA-256 on an unchanged revision. Changed pages require a
separate source diff and adversarial reconciliation before any claim is used.

At **2026-12-10 15:16 UTC**, a local live run returned `NO_CHANGE`: 138 current,
zero changed and zero remote errors. The query endpoint was
`https://cmp.wiki/w/api.php`, using `action=query`, `prop=revisions`,
`rvprop=ids|timestamp`, exact page titles and `formatversion=2`. A combined
title request was rejected with HTTP 403 by the site edge; the checker split
only 403/414 batches into smaller exact-title requests, ultimately completing
all 138 pages. A denied single-page query remains a remote error. The initial
failed combined requests were **not** treated as evidence that any page was
absent or unchanged.

A later same-day repeat encountered HTTP 403 even for a single page. It
returned `REMOTE_ERROR`, not `NO_CHANGE`. The checker now stops further
network probes after such a single-page denial and marks the remaining pages
unprobed. This is a transport observation; it neither changes the earlier
138-page result nor proves any page remained current at the later time.

The [daily/manual workflow](../../.github/workflows/cmp-wiki-revision-watch.yml)
also passed its first [hosted manual run](https://github.com/anoane/170HX-RAY/actions/runs/48581950511)
on public commit `d3f22c69a19a50ad0b91dfa7b113f9f9db7418fd` at
2026-12-10 15:34 UTC: `NO_CHANGE`, 138 current, zero changed, zero remote
errors. Neither its scheduled trigger nor an actual changed-revision alert
has been observed. The checker cannot discover pages newly added to the
search result, Wiki pages outside the 138-page inventory, Discord edits, news
articles, or changed claims inside an unchanged page revision. Those require
separate discovery and review. A newer edit date alone is not evidence that a
technical claim is correct.

The checker never changes pins, imports coordinates, or authorizes a glitch,
SW-IFF trial, or irreversible operation. Its `NO_CHANGE` says only that the
specified 138 page revision IDs still match at the time of this query.
