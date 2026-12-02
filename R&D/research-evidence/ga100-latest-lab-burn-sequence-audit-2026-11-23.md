# GA100 latest lab FF-burn sequence audit

Date: 2026-11-23 (Europe/Rome)  
Scope: the newest public CMP 170HX lab evidence, the current upstream
`cmp170hx-ffcalc`, and the consequences for 170HX-RAY's hardware-inert OTP
model. No GPU transaction or OTP write was performed in this audit.

## Bottom line

The November 19--22 lab results materially change one earlier assumption.
For **append-programming blank GA100 FF main-array rows while a VFI
goldilocks window is open**, the observed working transaction is entirely
through BAR0:

1. prove the goldilocks state;
2. compare the live physical image with the card-specific cold image;
3. set and read back `EN_SW_OVERRIDE=1`;
4. issue `CMD_SENSE` and re-prove the window;
5. clear the SBFE shadow and secure-WDATA gate;
6. write the complete 32-bit FF record to `FUSEWDATA`, issue command 2, poll
   idle, and read the row back;
7. stop on the first fault; and
8. fully power off, cold boot, take two matching 512-row reads, and require a
   newly generated plan to be a no-op.

The public reports describe seven 8 GB cards with cold-boot-persistent
compute, 80 GB geometry and PCIe results, plus two 10 GB compute burns. The
visible burn implementation does **not** assert GPU GPIO 19 or an external
programming-voltage pin. Therefore an externally controlled GPIO-19 source
must no longer be treated as a prerequisite for this specific FF-append
workflow. It remains relevant evidence for a different diagnostic
physical-image programming path, and the internal electrical mechanism used
by command 2 is still undocumented.

This does **not** make the unmodified public tool or 170HX-RAY's present
`full-write` interface safe to execute. The current public release still lacks
several fixes used by the lab, and RAY still has no reviewed FF-append backend.

## Evidence freshness and binding

- Current upstream `cmp170hx-ffcalc` HEAD is
  `22f117e0f420ef1d4a2be16eac83220006e502fa`, committed
  2026-11-23 10:15:31 +08:00. It fixes only the integer-offset crash in
  `capture.rd/wr`; its parent visible in this workspace was `94a16e5`.
- The checked-in CMP Wiki mirror identifies itself as served on 2026-11-21
  (`cmp-wiki/pages/Voltage-glitch_unlock__lab_method_on_a_Pico_2_W/page.md:3`),
  but the live pages are newer:
  - lab results revision 2279, modified 2026-11-22 07:52:25Z;
  - lab method revision 2281, modified 2026-11-22 08:01:27Z;
  - ffcalc page revision 2265, modified 2026-11-22 07:52:10Z.
- Permanent live revisions:
  - <https://cmp.wiki/w/index.php?title=Voltage-glitch_unlock:_lab_results_and_fuse_findings&oldid=2279>
  - <https://cmp.wiki/w/index.php?title=Voltage-glitch_unlock:_lab_method_on_a_Pico_2_W&oldid=2281>
  - <https://cmp.wiki/w/index.php?title=Cmp170hx-ffcalc&oldid=2265>
- Relevant local source SHA-256 values:
  - `burntool.py`: `3158dabc9316dff7f2135b03a028c73364f4b49276c033d3be6406e73549a33a`
  - `ffmacro.py`: `353926dabbc72ce9c0a6d4a1c5487e40ff262d6d547b002ea5ab2a88de6b3b66`
  - `optionmap.py`: `23bf41afc3ada5815bdd87d0cd39ce1ca5a1ce773579b6747089626a88d15c85`
  - `generate.py`: `d1573ffae3bb6c81ee71d33ee5d0862e17a7d496d21be5d2cd2d90018b19a203`
  - `analyze.py`: `991c960b969dae8ddca75bc2dcb4b147cf1ba9a2976058f4afa0dc3f9c63e272`
  - `capture.py`: `806d5fb55caec42727ff383abfc330d70ccdd513342fa59f54b1ac3aa4cd22f3`

`python3 -m unittest discover -s tests -v` passes all 51 upstream tests at
HEAD. Those tests use a software fake for programming and do not exercise a
real electrical or goldilocks transaction.

## Exact lab sequence and certainty

The mirrored method gives the same core sequence at
`cmp-wiki/pages/Voltage-glitch_unlock__lab_method_on_a_Pico_2_W/page.md:205-225`.
The live revision adds no different command ordering.

| Item | Current evidence | Certainty |
|---|---|---:|
| Goldilocks entry gates are DSOV `0`, CRC `0x55`, privilege mask `0xffffffff`, readable FPF sentinel, and working DSOV write-back | Repeated lab method; local mirror lines 205-207 | 92% |
| Compare rows 0--487 to the cold image; tolerate different IFF rows 488--507; require targets blank | Lab method lines 209-213; seven-card result series | 93% |
| Set/read `EN_SW_OVERRIDE` (`0x820040`) before sense/arm | Required on card G; method lines 211-213 | 90% as a safe gate; 60% as a universal silicon requirement |
| A pre-sense is needed because EFP is often `0`; successful sense makes EFP `1` while DSOV remains `0` | Method lines 212-214; ffcalc wiki mirror lines 61-66 | 95% |
| Arm by clearing SBFE shadow `0x821108` and WDATA secure gate `0x82048c` | Lab method plus public implementation `ffmacro.py:186-218` | 97% |
| Program a blank FF row with `FUSEADDR`, the complete record at `FUSEWDATA=0x82000c`, and command `2`, then poll/read back | Public implementation `ffmacro.py:221-253`; procedure `docs/BURNING.md:7-27`; cold results | 98% for interface/command; 90% for broad production-card repeatability |
| No externally asserted GPIO/program-source action is needed in this FF-append flow | Visible implementation has none; seven 8 GB and two 10 GB cold-result claims | 93% that it is unnecessary in this workflow; 5% confidence about the undocumented internal electrical mechanism |
| In-session row readback proves physical row contents, not feature activation | Method lines 221-225; results mirror lines 64-67 | 99% |
| Full cold power-off/boot is the authoritative functional verification | Method lines 214-225; result checks at results mirror lines 15-30 | 99% |
| The seven-card results independently prove every detail | They come from one lab/community chronicler; raw private burn plans and complete ledgers are not public | 70% independence; 92% that the reported outcome occurred as stated |

The lab's result table reports per-card cold-boot SM counts, FBP layouts and
PCIe shadows at
`cmp-wiki/pages/Voltage-glitch_unlock__lab_results_and_fuse_findings/page.md:13-30`.
The later live revision extends this to seven completed 8 GB cards and a
four-fuse PCIe set.

## What this contradicts in the existing RAY model

The prior executor audit reconstructed a diagnostic **main physical-image**
path that asserts GPU GPIO index 19 and writes only new physical one-bits
(`research-evidence/170hx-ray-otp-executor-hardening-2026-11-23.md:57-89`).
That reconstruction is valid as a description of that source code. The error
was treating its board-level external-source qualification as necessarily
blocking the distinct VFI **blank FF-row append** path.

Corrected interpretation:

- `GPIO19` path: diagnostic/general physical-image writer; exact board mapping
  and electrical contract remain unqualified.
- VFI FF-append path: blank-row record writer through the main fuse controller;
  multi-card lab evidence shows command 2 completes without an explicit
  external-source action.
- These paths must be separate backend profiles. Evidence for one must not be
  generalized to FPF/key fuses, occupied-row mutation, IFF writes, RIR writes,
  or arbitrary full-image programming.

RAY's hardware-inert state machine currently requires an explicit
source-assert/source-low lifecycle
(`170HX-RAY/kernel/170hx_ray_otp_spec.h:30-58,180-228`) and its safety document
states that a board-specific source must be qualified
(`170HX-RAY/docs/OTP_EXECUTOR_SAFETY_SPEC.md:109-122`). That is too broad for the
new FF-append evidence. It should remain intact for the diagnostic physical
backend, while a future `ga100-vfi-ff-append-v1` backend should model
goldilocks/sense/arm/controller/cold-boot gates instead of inventing GPIO
operations.

## Adversarial audit of current upstream ffcalc HEAD

The November 23 commit fixes the fatal `int(addr, 0)` bug by accepting both
strings and integer offsets (`ffcalc/capture.py:68-88`). It does **not** merge
the lab's remaining safety fixes.

| Current upstream behavior | Evidence | Correct behavior / disposition |
|---|---|---|
| `status()` reads PMC, then FUSECTRL, then continues reading every field even when FUSECTRL is poisoned | `ffmacro.py:131-138`; `burntool.py:32-40,69-77` | FUSECTRL must be first; stop every access immediately on `0xBADF`/`0xBAD0`. Critical blocker. |
| `read_row()` and the full capture restore FUSEADDR in `finally`, even after a poisoned command | `ffmacro.py:56-107,148-165` | Do not issue the restore write after poison/uncertain completion. Critical blocker. |
| Initial burn gate requires EFP=1 before the tool's own sense | `burntool.py:69-81`; `ffmacro.py:141-145` | Goldilocks commonly has EFP=0. Perform a guarded pre-sense, then re-evaluate every gate. |
| No `EN_SW_OVERRIDE=1` write/read-back exists | `ffmacro.py:24-45,168-218` | Add an exact allowlisted transition and read-back before sense/arm; refuse if it does not stick. |
| Live matching reads only target rows | `burntool.py:83-104` | Re-read/compare the complete required 0--487 baseline, not just targets. Bind a fresh capture and exact device identity. |
| Offline “complete” coverage means only rows 222--486, although capture and README speak about all 512 rows | `ffrows.py:16-18,59-76`; `README.md:89-98` | Keep the FF parser range for record replay, but make execution readiness separately require the complete 512-row image and compare the lab-required 0--487 region. |
| Plan/dump UUID and fingerprint are compared only offline; the live BDF is not cryptographically or semantically tied to that identity | `simulate.py:6-21`; `burntool.py:44-49,153-166` | Require one exact live card identity plus complete-image digest in the same held session. Never expose `--force`. |
| An explicit BDF that was not discovered is accepted, and discovery filters device ID only, not vendor | `capture.py:37-54` | Require unique `10de` vendor + allowed exact device/profile + mapped identity. |
| Generator orders records by chain/block | `generate.py:47-66` | Prefix-safe order is compute with GPC block 8 last, memory with FBP block 19 last, then PCIe. The current order puts GPC first and FBP before block 20. |
| No 16-row recovery reserve is enforced | `generate.py:47-66`; FF range constants `optionmap.py:3-5` | Refuse plans that consume the configured append reserve. |
| Gen3 speed mapping still says bits 1 and 9 are unresolved and says to burn both by default | `optionmap.py:63-68`; `analyze.py:30-53,99-102` | Cold experiments establish block 39 bit 9; preserve bit 1. Worse, the normal probe captures both keys, so `resolve_targets()` preserves their current values and may plan no Gen3 change; if the keys are absent it defaults both to zero and can emit the wrong whole-block value. |
| Public docs say PEX_RST is equivalent to cold boot for verification | `docs/BURNING.md:22-29` | A row readback is immediate evidence only; feature behavior and FF application require full cold power-off/boot. |
| `--a100` whole-word `MAGIC_BITS_D=0x00200000` is explicitly an experimental guess | `generate.py:12-26`; `optionmap.py:75-85` | Do not make it executable. Live revision 2279 says a community burn result was still pending on Nov 22. |
| Upstream tests all pass despite these gaps | fake controller at `tests/test_burnops.py:13-58` | Add adversarial transaction-order, poison-no-further-access, identity, prefix-order, reserve, and cold-lifecycle tests. |

The live Nov 22 evidence also supersedes the older three-field PCIe summary.
The established link-speed set is:

1. chain 2 block 39 bit 9, `OPT_DISABLE_GEN3_SPEED`;
2. chain 2 block 49 bit 7, `OPT_PCIE_BOOT_GEN3_DIS`;
3. chain 2 block 49 bit 6, `OPT_PCIE_BOOT_GEN23_DIS`; and
4. chain 2 block 47 bit 3, `PCIE_MAGIC_BITS_D[25]`.

The mirrored experiments proving bit 9 are at
`cmp-wiki/pages/Voltage-glitch_unlock__lab_results_and_fuse_findings/page.md:46-71`.
Live revision 2279 adds the fourth-field/cold-LnkCap result. Even with those
four set correctly, the live page reports that driver-side Gen4 PHY init and
retraining remain necessary; fuse advertisement is not post-unlock stability
proof.

## Revised implementation gate

The new evidence earns a **design GO** for a separate, fail-closed
`ga100-vfi-ff-append-v1` backend and removes “unknown external GPIO19 routing”
from that backend's blockers. It does not earn an execution GO today.

Before real execution, the backend must at minimum implement and test:

- exclusive unbound ownership and exact live identity;
- complete same-session cold-image binding and a held goldilocks image check;
- poison-first/no-further-access semantics;
- guarded EN_SW, pre-sense, window revalidation and arm read-backs;
- prefix-safe plan ordering, per-row durable one-attempt journal, blank-row and
  complete-record verification, and a recovery reserve;
- one manually approved test row, then explicit approval for the remainder;
- park/full power-off/cold boot, two equal 512-row captures, re-decode, no-op
  replan, and feature-specific validation; and
- no `--force`, no automatic retry after an uncertain command, and no attempt
  to reuse this backend for FPF/IFF/RIR/key-fuse programming.

Until those requirements exist in code and pass hardware-inert/adversarial
tests, `full-write` should continue to return `EOPNOTSUPP`. The correct status
change is therefore: **electrical-path prerequisite corrected and backend
design unblocked; irreversible execution still blocked by missing
implementation, exact target selection, held goldilocks state, and cold-boot
recovery validation.**
