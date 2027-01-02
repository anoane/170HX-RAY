<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# 170HX-XRAY research and development archive

This directory is the public-safe Markdown research record accompanying 170HX-XRAY.
It is documentation and evidence analysis, **not authorization to perform irreversible
fuse operations**. Any irreversible operation can permanently damage a CMP 170HX or
A100-class device.

The current frontend release is **4.10.0** and the candidate planner is **0.6.3**.
Dated research notes retain the software versions they described at the time;
their earlier "current" labels are historical.

The [2 January Console 2.1.2 source check](research-evidence/upstream-refresh-2027-01-02-console.md)
pins the current public Console tip at `6afdf815` and retains the other eight
priority refs at their earlier observation dates. The
[feature reconciliation](project-docs/UPSTREAM_RECONCILIATION_2027-01-02.md)
records new row explanations, host/link controls, crash evidence and UI changes
without treating them as new fuse coordinates or physical OTP proof. The
[offline row guide](project-docs/CONSOLE_2_1_2_ROWINFO.md) keeps missing rows
and source interpretations separate from captured words.

The [1 January Console 2.1.1 source check](research-evidence/upstream-refresh-2027-01-01-console.md)
pins the then-current public Console tip and records the controller-mask, P2P,
PCIe bridge, driver-version, InfoROM and HBM-PLL deltas. The
[feature reconciliation](project-docs/UPSTREAM_RECONCILIATION_2027-01-01.md)
separates implemented typed observations from review-only procedures. The
runbook's section 166 records confidence and physical boundaries.

The [31 December Console 2.1 source check](research-evidence/upstream-refresh-2026-12-31-console.md)
pins that day's Console commit, while retaining the other priority refs at
their verified tips. The [feature reconciliation](project-docs/UPSTREAM_RECONCILIATION_2026-12-31.md)
separates new operational diagnostics from unchanged fuse and glitch code.
The [experimental ROM host stage](project-docs/OC_OVERRIDE_INSTALL.md) records
its slot/ROM-bound checks and the missing loaded-image and board-power proof.
The runbook's section 165 records the remaining physical limits.

The [three-source live-path reconciliation](research-evidence/three-source-live-integration-2026-12-30.md)
pins console, dalzyu Pico and CiMP separately, records protocol and BAR
corrections, and distinguishes software-tested transport from missing physical
qualification. The runbook's sections 162–165 are its current research summary;
the [typed cold verifier](project-docs/LIVE_TYPED_OTP_COLD.md) and
[volatile source plans](project-docs/CLOCK_PCIE_SOURCE_PLANS.md) retain their
separate evidence limits.

The historical [30 December narrow source ledger](research-evidence/upstream-refresh-2026-12-30-console.md)
updates the `portz3r0/pico-ga100vfi-console` priority pin to `160ae9a`.
Only that repo was freshly reviewed on December 30; the other eight entries
retain their December 29 observation dates. The [full v2 source audit](research-evidence/portz3r0-console-v2-audit-2026-12-30.md)
and [glitch audit](research-evidence/console-glitch-v2-audit-2026-12-30.md)
record code behavior, contradictions and missing physical result artifacts.

The [29 December GitHub refresh](research-evidence/upstream-refresh-2026-12-29.md)
checked 45 exact refs and nine priority refs. CiMP added interrupted-burn
guidance and 10 GB column-pair checks without changing its 8 GB fuse map or
burner; Anemone's unrelated inference-serving change was also recorded.
At that date XRAY's port remained offline/evidence-graded; the current live
surface and its limits are described in the three-source reconciliation above.

The [six-die single-pulse report](research-evidence/single-pulse-six-die-report-2026-12-29.md)
is retained as an unverified timing candidate. The pinned Pico command edge
arithmetic and newer contradictory three-pulse evidence are recorded there.

The [26 December deep refresh](research-evidence/upstream-refresh-2026-12-26.md)
includes all 45 tracked refs, 11 CiMP commits, exact numerical strategy ports,
10 GB format/route review, InfoROM metadata and BAR1/P2P findings. Its three
detailed audits retain source contradictions and unqualified live capabilities.

The [27 December HBM governor review](project-docs/A100_HBM_AUTO_REVIEW_2026-12-27.md)
adds `luannanxian/a100-hbm-auto` at its December 14 source revision. It covers
every C/script/service file, source lineage, simulated failure cases and
reported power limits, with no live governor installation or code port.

The [SW-IFF and six-stack recheck](project-docs/SW_IFF_SIXSTACK_REVIEW_2026-12-27.md)
records unchanged tracked refs, older topic branches/issues, protocol-specific
evidence, the supplied six-stack note's limits, proposed Allspark capability
answers, and a selected native-reported A30 FF fragment. It updates the open
questions without turning narratives or successful row replay into burn authority.

The [four-account repository recheck](project-docs/ACCOUNT_WIDE_SOURCE_RECHECK_2026-12-27.md)
screens other public projects and branches from dalzyu, darkmaniac7, kprinssu
and Zagitta. It finds useful validation and failure-diagnosis material, but no
new qualified fuse field, SW-IFF rule or permanent write sequence.

The [twelve-card row-budget audit](research-evidence/row-budget-audit-2026-12-27.md)
measures historical per-card FF frontiers and distinguishes observed blank
space from usable, reserved, and exact-current execution space.

## Contents

- [`CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md`](CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md) — current consolidated runbook.
- [`DISCORD_FUSE_OPEN_QUESTIONS_2026-12-11.md`](DISCORD_FUSE_OPEN_QUESTIONS_2026-12-11.md) and
  [`DISCORD_FUSE_ANSWERS_2026-12-12.md`](DISCORD_FUSE_ANSWERS_2026-12-12.md) —
  the dated public questions and current evidence-graded answers.
- `core/` — the runbook plus current correction, fuse-map, BAR1, and synthesis notes.
- `project-docs/` — design, safety, compatibility, validation, and
  generated unlock-contract documents, including per-card backup coverage.
  The staged workflow, extended roadmap, and December 10 upstream/wiki
  reconciliation, CiMP code audit and identity/RECONFIG caveats are included.
- `research-evidence/` — authored Markdown evidence and audit notes,
  including the wiki revision index, native A100/CMP primary-dump comparison,
  bounded firmware-disassembly result, dated source refreshes, the
  [71-card Goldilocks aggregate audit](research-evidence/goldilocks-71-card-field-report-2026-12-13.md),
  the [ECC/row-remapper warning](research-evidence/ecc-row-remap-warning-2026-12-13.md),
  and the [December 15 evening upstream and field-report review](research-evidence/upstream-and-field-refresh-2026-12-15.md).
  The [December 20 exact-ref and CiMP review](research-evidence/upstream-refresh-2026-12-20.md)
  records 45 current tracked tips, six advanced refs and the remaining
  source-policy/physical-evidence boundary.
  Current project guides include the [first-shot audit](project-docs/FIRST_SHOT_AUDIT.md),
  [HBM power and RRL source review](project-docs/HBM_POWER_RRL_RESEARCH_2026-12-15.md),
  and [offline HBM SW-IFF review](project-docs/SW_IFF_HBM_REVIEW.md).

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
