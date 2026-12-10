<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Late December 10 read-only upstream watch

Observed 2026-12-10 19:24:54–19:25:10 UTC against public-tree commit
`0e7a64d02296cc1c14a267f2f37b1db69e97e119`. These commands made fresh
remote queries; the manifest's `pin_basis` describes how its **pin values**
were constructed, not the freshness of this watch. No repository was pulled,
pin changed, source claim imported, coordinate promoted or hardware accessed.

```sh
python3 -B tools/check_all_upstream_tips.py
python3 -B tools/check_upstream_tips.py
python3 -B tools/check_cmp_wiki_revisions.py
python3 -B tools/check_cmp_wiki_discovery.py
```

| Check | Result | Exact scope and limit |
|---|---|---|
| Broad Git refs | Exit `0`, `NO_CHANGE`: 45/45 unique refs current; 0 changed, 0 remote errors | Covers 56 checkout aliases plus one explicitly historical local-only checkout. Equality to a Git pin is not a behavior audit or discovery of new sources. |
| Priority Git refs | Exit `0`, `NO_CHANGE`: 9/9 current; 0 changed, 0 remote errors | Independently checks the nine high-priority URLs/refs in `tools/upstream_tip_pins.json`. |
| CMP Wiki revision API | Exit `2`, `REMOTE_ERROR`: 0/138 pages verified, 138 remote errors | The first API request returned HTTP 403 at `2026-12-10T19:25:10Z`. No current/changed inference is possible for any of the 138 pinned pages. |
| CMP Wiki API-search discovery | Exit `2`, `REMOTE_ERROR` | HTTP 403 before the 31-hit baseline could be compared; no new/missing-hit inference is possible. |

The nine priority observed commits remained: ffcalc `30f46ff663fe6d631a70b42d0399926aab06b943`,
dalzyu Pico `f342d996c02b63a09430febb7a725c271ef13591`, console
`5575e2d93bf345bb3051f6797f1a42cdd97b3e6c`, JRex286 gist
`0db3baa71954009c4e2269544b6b74a67f1fa08e`, cmpunlocker_fused
`d3dad998c85fe7e253ab15c176bd51a3a86916f4`, CiMP
`ac5d30e912cceeda93278911acbbc1ca9b7b99c1`, ga100-ff-tools
`594e83ddd336469aea303d466d0c1d2a1edb2d05`, gpcprobe
`c68e7fc05df6fba27e2ee8c5caad82bc70adf03b`, and gpu-unlock
`3.0.0-beta` `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49`.

This check found no Git-tip drift to reconcile. The Wiki transport failure
remains an open observation gap. It supplies no evidence for a new fuse map,
glitch profile, programming sequence or execution authorization.
