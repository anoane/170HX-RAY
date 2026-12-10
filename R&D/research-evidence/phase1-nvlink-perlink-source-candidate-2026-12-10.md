<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# GA100 per-link NVLink FF candidate — 2026-12-10

## Source revision and claim

At public console commit [`5575e2d`](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L151-L162), the read-only `layout_perlink` guard assigns `OPT_PERLINK_DISABLE` (`0x008207f0`) to chain 1 bits **380–391** (12 bits). The mapping entered that repository in commit [`052d62e`](https://github.com/portz3r0/pico-ga100vfi-console/commit/052d62edcf839460d1b74a1d8751c9d5fa53f364), dated 2026-11-30. It is a **source-level candidate, not an independently proven physical mapping**. The console does not offer it as a target for an NVLink burn. It compares replayed FF bits with the live option readout and refuses a mismatch during validation ([lines 493–499](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L493-L499)). Its live capture does include the readout in the register set and reads that set before and after the row passes ([lines 177–181](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L177-L181), [1079–1100](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L1079-L1100)).

The coordinate occupies the gap between the global NVLink field (368–370), OFA (371), SYS_PIPE (372–379), and RECONFIG (392 onward). Specifically it uses chain-1 block 23 bits 12–15 and block 24 bits 0–7. This adjacency gives a plausible pattern, **not** physical confirmation. The console source header names a mapping evidence JSON file, but that file is not tracked at this public revision; its claimed empirical basis cannot be audited from the published tree.

## Independent checks and contradictions

Four retained, complete owner-card MAIN images captured on 2026-11-23 each replay to chain-1 block 23 `0x0fef`, chain-1 bits 380–391 `0`, and direct register reads `OPT_PERLINK_DISABLE=0`, `CTRL_OPT_PERLINK=0`, `STATUS_OPT_PERLINK=0`. The FF and register values agree, but **zero-against-zero has little discriminatory power**: it cannot establish that an asserted FF bit changes this register. The images came from a retained source-workspace bundle indexed by `170hx-ray-ai-ws-layout-v3-offline-full-2026-11-23`, specimens 001–004, MAIN `raw-u32le.bin` and `registers.json`; those raw bytes are not in this public Markdown archive. No device I/O was performed in this review. A historical Danylo before/after/cold sequence likewise reports per-link zero while the *global* NVLink disable changed from seven to zero; this is a useful counterexample to treating the global and per-link planes as one field, but still does not validate bits 380–391.

Current [`ffcalc` optionmap at `30f46ff`](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/ffcalc/optionmap.py#L143-L151) plans only the three global bits at 368–370; it has no per-link target. Conversely, [`scrameta` tests at `28e49d3`](https://github.com/scrameta/cmp170hx-burn-tool/blob/28e49d3cbae878ab4b15075a6d914bf600408dd0/tests/test_safety_review_fixes.py#L219-L240) explicitly treat chain bit 380 as unmapped and refuse a changed block-23 word. Thus current producer behavior conflicts at the **map coverage** level. A prior XRAY statement that no *public calculator* assigns a per-link FF coordinate remains narrowly true for the ffcalc/scrameta planners, but should no longer imply that no public source proposes one.

Beware circular confirmation from imported archives: the console's legacy archive path fills missing option readouts by replaying the FF image itself ([lines 1623–1633](https://github.com/portz3r0/pico-ga100vfi-console/blob/5575e2d93bf345bb3051f6797f1a42cdd97b3e6c/host/ga100vfi/console/ga100_ff.py#L1623-L1633)). A zero `layout_perlink` match produced through that path is not a second observation. A valid test needs native physical rows and independently captured option registers from the **same die and boot**.

## Board and functional boundary

Global NVLink disable is not sufficient for link training. The current CiMP hardware notes say the working bridge path uses a powered 156.25 MHz crystal through U11 or an external feed, report no trained link with `refclk=pcie`, and report a 10 GB card with volatile global disable zero but no NVLink ([`FUSES.md`, 2026-12-08 revision](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/6c58aca70456092f92300653a72050bb2a1f7f43/docs/FUSES.md#L326-L331)). This is a report of test outcomes, not a complete board-route or per-link bit proof. No public same-die nonzero per-link FF/live pair, isolated per-link A/B edit, bridge pin/routing qualification, or trained-link traffic result was located in the audited sources. No accessible PCIe-refclock mux was identified in the cited CiMP sweep; absence cannot be generalized to all board revisions.

| Claim | Confidence | Reason |
|---|---:|---|
| Current console source defines a 12-bit per-link guard at chain 1 bits 380–391 | 100% | Exact pinned implementation and history. |
| Bits 380–391 physically drive `OPT_PERLINK_DISABLE` on GA100 | 35% | Plausible contiguous layout and four zero-only FF/live matches; no nonzero discriminating specimen or isolated edit. |
| Global bits 368–370 and per-link 380–391 are distinct option planes | 90% | Separate registers and widths; global changes without a per-link change in historical data. Physical 380–391 location remains tentative. |
| This coordinate is eligible for an irreversible plan | 0% | Mapping, defective-mask semantics, precedence, recovery, and board-level result are unqualified. |
| Global-disable zero alone enables a trained NVLink path | 5% | A reported zero-disable counterexample failed to expose a link; board clock/bridge prerequisites remain. |

## Reproducible next check

Capture two complete 512-row passes and independent pre/post option, control, status and PTOP readouts on **one stable die**, with an actual nonzero `OPT_PERLINK_DISABLE` if such a specimen exists. Replay both FF blocks and compare all 12 bits, retaining raw data, exact BDF/die identity, boot ID, tool revision and hashes. An isolated reversible test (if a proven mechanism becomes available) would need to vary one per-link lane/group while preserving the global three bits and then observe the live register and link state. Until then XRAY should represent 380–391 as a review-only candidate, keep the direct register read, and refuse to generate an executable per-link target.

## XRAY representation after this audit

The public [field catalog](../../170HX-XRAY.py) and
[candidate planner](../../tools/170hx_candidate_plan.py) now expose the
source-proposed chain/start/width tuple separately from the verified
physical-coordinate field. The latter remains `None`/0% in the catalog and
0% in the review-only profile; the candidate is labeled 35% and bound to the
exact console revision. Both `planning_allowed` and `execution_supported`
remain false in the catalog, and the per-link profile still requires zero
operations with compiler/runtime eligibility false. The
[catalog regression](../../tests/test_public_models.py) and
[planner regression](../../tests/test_candidate_bundle.py) check these
boundaries. The catalog decoder may compute a **nested candidate value**
from C1/B23 and B24 when both effective FF records exist, but leaves the
field's authoritative `value` null and `status=unlocated`. A missing block
keeps even the candidate value null. This is a read/report representation
change only. The nested `complete` flag means only that both candidate block
records were present; it does not certify the full FF replay or its physical
provenance. It does not
decode a previously unknown hardware effect or create a write target.
