<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Recurring source-watch repeat, 2026-12-10

This is a read-only Phase-0 observation against public commit
`3225a0e0ef6218e96f0cb32ed32d25e98a5406ce`. The four local commands
below completed by `2026-12-10T17:06:52Z`. No repository was pulled, source
claim imported, coordinate changed, or execution policy promoted.

```sh
python3 -B tools/check_all_upstream_tips.py
python3 -B tools/check_upstream_tips.py
python3 -B tools/check_cmp_wiki_revisions.py
python3 -B tools/check_cmp_wiki_discovery.py
```

| Check | Exact observation | Scope and limit |
|---|---|---|
| All Git refs | `NO_CHANGE`, 45/45 unique refs current, zero changed, zero remote errors; 56 checkout aliases and one historical local-only row | Compares exact advertised Git refs against the [pinned inventory](../../tools/all_upstream_tip_pins.json). A match does not audit behavior or discover new repositories. |
| Priority Git refs | `NO_CHANGE`, 9/9 current, zero changed, zero remote errors | Independently checks the [nine priority pins](../../tools/upstream_tip_pins.json). |
| CMP Wiki revision API | `REMOTE_ERROR` at `2026-12-10T17:05:38Z`; HTTP 403 on the first single-page request, 0/138 pages verified; the result marks 138 as unprobed remote errors | Cannot infer that the 138 pinned revisions are current or changed. |
| CMP Wiki API-search discovery | `REMOTE_ERROR`; HTTP 403 before a hit set could be compared | Cannot infer that the pinned 31-hit set is current or complete. |

The nine priority refs observed by `git ls-remote` were:

| Source | Ref | Observed commit |
|---|---|---|
| cmp170hx-ffcalc | `HEAD` | `30f46ff663fe6d631a70b42d0399926aab06b943` |
| pico-ga100vfi | `HEAD` | `f342d996c02b63a09430febb7a725c271ef13591` |
| pico-ga100vfi-console | `HEAD` | `5575e2d93bf345bb3051f6797f1a42cdd97b3e6c` |
| JRex286 fuse gist | `HEAD` | `0db3baa71954009c4e2269544b6b74a67f1fa08e` |
| cmpunlocker_fused | `HEAD` | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` |
| cmp170hx-8gb-vfi-tools | `HEAD` | `ac5d30e912cceeda93278911acbbc1ca9b7b99c1` |
| ga100-ff-tools | `HEAD` | `594e83ddd336469aea303d466d0c1d2a1edb2d05` |
| gpcprobe | `HEAD` | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` |
| gpu-unlock, `3.0.0-beta` | `refs/heads/3.0.0-beta` | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` |

The live CMP Wiki page surface was separately opened after the API refusal.
Its **rendered Permanent link** matched the pinned revision for four named
pages; this is a bounded page-by-page fallback, not a byte hash of article
content and not a 138-page watch:

| Page | Pinned and rendered permanent revision | Last pinned edit |
|---|---:|---|
| [GA100VFI root](https://cmp.wiki/w/index.php?oldid=2880&title=Voltage-glitch_unlock_%28GA100VFI%29) | 2880 | `2026-12-08T21:11:11Z` |
| [Lab method on a Pico 2 W](https://cmp.wiki/w/index.php?oldid=2684&title=Voltage-glitch_unlock%3A_lab_method_on_a_Pico_2_W) | 2684 | `2026-11-27T14:43:29Z` |
| [Lab results and fuse findings](https://cmp.wiki/w/index.php?oldid=2685&title=Voltage-glitch_unlock%3A_lab_results_and_fuse_findings) | 2685 | `2026-11-27T14:43:30Z` |
| [Finding the sweet spot](https://cmp.wiki/w/index.php?oldid=2683&title=Voltage-glitch_unlock%3A_finding_the_sweet_spot) | 2683 | `2026-11-27T14:43:28Z` |

The Git ref observations are exact for those refs at the time queried. The
Wiki API errors are negative transport observations, not evidence that pages
are unchanged. The four rendered page checks may use a cached page surface;
they do not replace a fresh complete API revision sweep. No planner, fuse
map, waveform profile, or NO-GO status changes follow from this check.
