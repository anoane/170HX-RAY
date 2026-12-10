<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# 170HX-XRAY research and development archive

This directory is the public-safe Markdown research record accompanying 170HX-XRAY.
It is documentation and evidence analysis, **not authorization to perform irreversible
fuse operations**. Any irreversible operation can permanently damage a CMP 170HX or
A100-class device.

## Contents

- `CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md` — current consolidated runbook.
- `core/` — the runbook plus current correction, fuse-map, BAR1, and synthesis notes.
- `project-docs/` — 39 design, safety, compatibility, validation, and
  generated unlock-contract documents. The staged workflow, extended roadmap, and December 10 upstream/wiki
  reconciliation, CiMP code audit and identity/RECONFIG caveats are included.
- `research-evidence/` — 126 authored Markdown evidence and audit notes,
  including the 138-page wiki revision index and dated source refreshes.

Generated full hardware reports, raw dumps, binaries, third-party source mirrors, and
machine-output bundles are intentionally excluded. They are not authored R&D prose and
may contain host/card identifiers or redistribution-sensitive material.

Historical research notes preserve links to those deliberately omitted artifacts as
provenance citations. Such archival links are not expected to resolve in this public
Markdown-only checkout; their adjacent hashes, dates, limitations, and confidence
statements remain part of the research record.

## Public provenance boundary

Private recovered-source filenames, paths, and class names are not published here.
Where one of those citations supported a conclusion, the public copy says
`private recovered source (location withheld)`. The technical finding, uncertainty,
and confidence wording remain; the public archive does not pretend that a generic
label is independently reproducible provenance.

Files carrying a provenance note were mechanically sanitized or compiled from
public metadata. `SOURCE_MANIFEST.md` marks 29 such files.

## Integrity

`SHA256SUMS` covers every Markdown file in this directory except itself. Recompute it
after any edit. A valid hash proves byte identity only; it does not prove a technical
claim, authorize a plan, or make an irreversible operation safe.
