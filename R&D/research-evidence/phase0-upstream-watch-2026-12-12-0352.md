<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Phase 0 upstream and full CMP Wiki watch, 2026-12-12 03:52 UTC

## Exact local observations

The read-only `check_all_upstream_tips.py --timeout 20 --workers 4` run
completed at about 03:51:41 UTC. Its JSON result was
`REVIEW_REQUIRED`: 45 checkable Git refs, 41 equal to their dated pins,
four changed, zero remote errors, 56 checkout aliases and one retained
historical-only checkout. The four changed refs were **exactly the same four
hashes** as in the [03:03 delta review](phase0-upstream-delta-2026-12-12-0303.md):

| Source | Pinned hash | Observed hash at 03:51 UTC |
|---|---|---|
| [CiMP](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools) | `ac5d30e912cceeda93278911acbbc1ca9b7b99c1` | `ea2878da973e41f5e5006a3214693eb108fc13f9` |
| [givisok driver-fuse](https://github.com/givisok/cmp-170hx-driver-fuse) | `5a0899fd2fc8f8622f98925f9aa55452db58618b` | `e907011fb4d5197ae69ead759f8c5a20ad0b953d` |
| [a100-unlock-lite](https://github.com/sayhellotojungle/a100-unlock-lite) | `956e249353ba1e2299c5bbfe033c70c7deada2dd` | `8ba9301b4943b3a30178e84bb289bbd93ef23941` |
| [sayhellotojungle cmpunlocker](https://github.com/sayhellotojungle/cmpunlocker) | `cec3596d8a124c084f055b5d675329e46dff78cd` | `65762126633a679d14e98244feda363fc95afe8f` |

The earlier review records each source's **11 December commit time**, changed
files and bounded disposition. This watch found no later commit on those refs;
it therefore adds no new fuse coordinate, sequence, glitch setting or feature
effect. The complete raw Git-result JSON was retained outside the public tree
with SHA-256 `487c4d5ed1d3335d12ca40cbe71475ab31e6db79e09832c6a21a2d5b231c8ef4`.
That digest identifies the local observation, not an immutable hosted artifact.

`check_cmp_wiki_full_inventory.py --timeout 12 --attempts 1 --interval 0.1`
completed at **03:52:01 UTC** with `status=no_change`. Relative to the
00:31:16 UTC full-inventory baseline (manifest SHA-256
`f581263f3486c2e1c6b071081a9bea24326fb92eff87e50c0b2b0a4e28636dc1`),
all **456** article/File identities and revision/upload metadata matched in
52 API requests: zero new, missing, identity-changed, revision-changed or
upload-changed pages. The raw local JSON SHA-256 is
`ac2c09c05daf23d1407da62ebe8021bd1871f916d0dbd9e63e771e989ce88011`.
The result checks metadata at one instant; it does not revalidate every
claim's physical basis or prove future source stability.

## Hosted alert behavior

The [scheduled priority Git watch](https://github.com/anoane/170HX-RAY/actions/runs/48899662307)
ran on 11 December at 23:39 UTC and failed its comparison step with **one
changed tip, zero transport errors**: CiMP moved from `ac5d30e` to
`ea2878d`. This is a verified drift alarm, not a workflow transport failure.
The [hosted full Wiki watch](https://github.com/anoane/170HX-RAY/actions/runs/48920317106)
completed successfully on 12 December at 02:38 UTC, matching all 456 pins;
its event was `workflow_dispatch`, so it proves a manual hosted run, not yet
the scheduled full-watch trigger.

## Boundary and next action

The old pins intentionally remain unchanged; the 03:03 source review did not
silently rewrite the dated baseline. This watch observed no new material
beyond that already reviewed four-source delta. A later source or Wiki
revision should be
captured with its own commit/edit date and raw evidence before changing any
map, planner target or irreversible eligibility. The original signed
GA100DMP/GA100PLN/key pair and physical specimens remain missing.
