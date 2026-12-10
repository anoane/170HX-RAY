<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 0: bounded public-source watch, 2026-12-10 21:51 UTC

This was a read-only network check against the repository's existing dated
pins. The three raw JSON results are retained in the public evidence tree;
none of the
checks imports source claims into a fuse map or authorizes hardware access.

| Check and command | Exact result | Raw JSON SHA-256 |
|---|---|---|
| [`priority.json`](../../evidence/public/upstream-watch-2026-12-10-2151/priority.json): `python3 -B tools/check_upstream_tips.py --timeout 20` | `NO_CHANGE`: 9 current, 0 changed, 0 remote errors | `3eea083b7e201cb640ea2446e10a19ec1652176328226c50b254aef953f576ec` |
| [`broad.json`](../../evidence/public/upstream-watch-2026-12-10-2151/broad.json): `python3 -B tools/check_all_upstream_tips.py --timeout 20 --workers 4` | `NO_CHANGE`: 45 current unique Git refs, 0 changed, 0 remote errors; 56 checkout aliases and one historical local-only row | `c09eafe8cf28a4df2467c61b4788a8afc0a729993f4e21b2be111575757a22af` |
| [`wiki.json`](../../evidence/public/upstream-watch-2026-12-10-2151/wiki.json): `python3 -B tools/check_cmp_wiki_revisions.py --timeout 15` | `REMOTE_ERROR`: 0/138 pages verified, 138 HTTP 403 responses | `4daeb0ae8c59194d4782fff0086975b58c8754d3419a900367256bf3e80d9a2f` |

A separate direct Git check found CiMP `main` still at
`ac5d30e912cceeda93278911acbbc1ca9b7b99c1`. A bounded rendered-page
fallback showed pinned Permanent-link revisions for four priority Wiki
pages only: GA100VFI root `2880`, lab method `2684`, lab results `2685`, and
sweet spot `2683`. That fallback does not verify the other 134 pages or
discover new pages; rendered content may also be cached. Special:RecentChanges
and Special:Search were not accessible in this pass.

**Disposition:** No Git delta required a code or map change. The Wiki result
is **unknown**, never “unchanged.” Phase 0 remains recurring and open; a
future usable revision/discovery response must be compared with the pinned
inventory before importing claims.
