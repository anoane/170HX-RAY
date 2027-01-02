<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Offline MAIN row annotations

Console 2.1.2 added a readable fuse-row table. XRAY's independent
`console-rowinfo` command accepts a saved MAIN row vector, a split
`rows`/`tail_rows` object, or an XRAY serialized `physical_rows` object. It
never opens a GPU. The caller must supply the specimen's FF start; no fixed
universal start or end is inferred from a version label.

```sh
python3 -B 170HX-XRAY.py console-rowinfo -- \
  --input /secure/multicard-capture.json --card-index 0 --ff-start 222 \
  --output /secure/new-card-01-rowinfo.json
```

The result reports which row words were actually supplied. A partial input
does not become a 512-row capture because the display has 512 possible row
numbers. A serialized physical view is certified only when its required
capture flags, two agreeing complete passes and all 512 MAIN words are
present. Missing or disagreeing MAIN/tail words refuse classification.
For a root capture with `cards[]`, `--card-index` is required; a baseline root
capture additionally requires `--baseline-card-index`. Claimed identities
must match across the two selected card objects. Output is a new, private file
created exclusively, never an overwrite of the inputs or an existing report.
Each JSON input is limited to 32 MiB and read as one stable regular file
without following a symlink.

For complete images, XRAY finds the observed IFF boundary, decodes IFF
instructions and their operand rows separately, and groups FF records by
`(chain, block)` to mark earlier records superseded by later values at the
same address. Named FPF columns, FF field slices and SS0/SS1/P2P patterns are
labels on **observed words**. The report never substitutes journaled burn
words for a later physical scan. A baseline, when supplied, stays a separate
word-level comparison and is not automatically authenticated as the same die.

The media bits at chain 1 positions 146 and 371 are labelled as an ambiguous
NVJPG/OFA pair. A partial DEVID field in one FF row is not printed as a full
device ID. RECONFIG coordinates derived from a stride carry lower confidence
than observed GA100 coordinates. No row label proves memory health, ECC
correction, NVLink traffic, media workloads or a successful fuse burn. RIR and
software-IFF precedence are outside this annotation pass; use the complete
XRAY capture and planner for those questions.

This command is a review aid and emits no executable plan or write authority.
Its source reconciliation is in
[the Console 2.1.2 audit](UPSTREAM_RECONCILIATION_2027-01-02.md).
