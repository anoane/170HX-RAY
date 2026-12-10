<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Broad read-only source watch — 2026-12-10

This supplements the nine-priority-ref daily sentinel. The static
[broad manifest](../../tools/all_upstream_tip_pins.json) was constructed from
all four checkout tables in the dated
[refresh ledger](repository-refresh-ledger-2026-12-10.md). Each ledger remote
abbreviation was checked against its preserved local `origin/*` Git ref and
the checkout's configured origin URL. Those local refs provide exact 40-digit
hashes; their use to construct a pin is **not** a fresh remote observation.

| Scope | Count | Interpretation |
|---|---:|---|
| Ledger checkout rows | 57 | Every row is retained, including historical duplicate worktrees |
| Checkable checkout aliases | 56 | Several aliases point to the same URL/ref and are probed once |
| Unique checkable Git URL/refs | 45 | Exact branch refs and full cached commits are pinned |
| Historical local-only source | 1 | `ggualerz/cmp170hx10g-to-80g` returned repository-not-found during the refresh; it is not misreported as a currently reachable ref |

The [broad checker](../../tools/check_all_upstream_tips.py) validates manifest
closure and uses the hardened nine-tip checker's Git subprocess: a fresh
temporary working directory, no inherited Git or proxy configuration,
TLS verification, no credential helper, no prompts, and HTTPS GitHub/gist
URLs only. It probes up to four independent refs concurrently. A changed
commit returns `REVIEW_REQUIRED`; a failed or ambiguous query returns
`REMOTE_ERROR`, even if another ref also changed. Neither result updates pins
or promotes technical claims. `--validate-only` performs zero network queries.
The separate [weekly/manual workflow](../../.github/workflows/all-upstream-tip-watch.yml)
has `contents: read` only. Its first manual hosted run is recorded below;
the calendar-triggered run and a real drift/error alert remain unobserved.

At **2026-12-10 14:55 UTC**, a local live check returned `NO_CHANGE`:
45 current refs, zero changed, zero remote errors, and the one local-only
checkout still explicitly excluded from remote probing. The exact manifest
SHA-256 was
`4a013d87bc6550914aebc5c84b9ab6d5b90e88c4f83533ec11250a8db001e64d`.
The generated JSON result had SHA-256
`c09eafe8cf28a4df2467c61b4788a8afc0a729993f4e21b2be111575757a22af`;
its machine-output file is excluded from the public Markdown-only archive.
The deterministic offline suite covers complete alias mapping, duplicate and
missing rows, changed tips, remote failures, malformed probe results and
no-network validation.

At **2026-12-10 15:03 UTC**, the first
[public manual hosted run](https://github.com/anoane/170HX-RAY/actions/runs/48575326589)
completed successfully on exact source commit
`58c0e5d05ba55019f864a11b883397301ea3b9c6`.
Its GitHub Actions job fetched that exact revision with `contents: read` and
reported `NO_CHANGE`: 45 current unique refs, zero changed, zero remote
errors. This verifies the hosted manual dispatch path. A scheduled invocation,
remote failure and real drift notification have not been observed.

At **2026-12-10 21:05 UTC**, another local live invocation of
`python3 -B tools/check_all_upstream_tips.py` and
`python3 -B tools/check_upstream_tips.py` returned `NO_CHANGE`: 45/45 broad
refs and 9/9 priority refs current, zero changed and zero remote errors.
The broad list still excludes one historical local-only source. The priority
JSON's `pin_observed_utc=2026-12-10T14:06:00Z` is the recorded pin baseline,
**not** the execution time of this repeat. This recheck says nothing about
Wiki pages: their revision/discovery requests still returned HTTP 403 at the
separate check, so no complete Wiki freshness claim is made.

This is a tip-drift watch, **not** a code or physical-evidence review. It does
not watch the 138 indexed CMP Wiki pages, Discord, non-Git articles, archived
attachments, private/local-only source, additional branches not listed in
the ledger, or repositories discovered later. A changed tip requires a dated
source diff, adversarial behavior test, evidence reconciliation and explicit
planner-policy disposition before any code or coordinate update.
