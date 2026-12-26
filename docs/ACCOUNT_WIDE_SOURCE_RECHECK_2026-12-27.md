<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Account-wide GA100 source recheck, 27 December 2026

## Question and method

The named fuse/planner repositories were already tracked at exact revisions. This
pass searched the other public repositories, gists and relevant branches of
`dalzyu`, `darkmaniac7`, `kprinssu` and `Zagitta`. Repository inventories were
screened by subject; plausible GPU projects received README, tree and selected
source review. Commit dates and actual branch ancestry take precedence over a
repository's later metadata update time. An account-wide inventory is not a
claim that every file in every unrelated fork was audited.

**Result:** no newly evidenced GA100 fuse coordinate, SW-IFF activation rule,
InfoROM field meaning, voltage-glitch success criterion, or electrically
qualified OTP sequence was identified. No target, write allowlist or execution
eligibility in XRAY changes from this pass. The useful findings concern
functional qualification and interpretation of runtime failures.

## Sources worth retaining

| Source at inspected revision | Date and actual contribution | XRAY disposition |
|---|---|---|
| [`dalzyu/ga100-stress` `525e878`](https://github.com/dalzyu/ga100-stress/tree/525e87804e4300b42efd1012f98b63bdac85207e) | November 16. Tests SM-ID observation, arithmetic, tensor formats, HBM, NVDEC, CUDA JPEG decode, OFA and EGL. The later `mig-na-guard` branch addresses unsupported MIG status, not a fuse. | Candidate external workload source for the existing functional-validation contract, not fuse-map evidence. A reported pass does not prove every expected SM ran, every physical HBM location was independently addressed, every NVDEC/NVJPG engine was selected, or that ECC correction works. |
| [`darkmaniac7/cmp-wiki-data` `09f2efa`](https://github.com/darkmaniac7/cmp-wiki-data/tree/09f2efa0c198b84e30127060c7ff31a68632a228) | December 21. Structured daily wiki snapshots and confirmation history. | Useful dated cross-check and discovery index. It does not turn a community confirmation into an isolated A/B electrical experiment or new field definition. The dataset is CC BY-SA 4.0; cite and attribute rather than silently copying rows. |
| [`darkmaniac7/dsv41-flash-a100-recipe` `31e77fa`](https://github.com/darkmaniac7/dsv41-flash-a100-recipe/tree/31e77faf3ebac759d593a87b89eb2db947ed5e93) | December 18. “Flash” refers to the DeepSeek model and inference deployment on existing A100s. | No GPU SPI flashing, InfoROM or fuse recipe found. Its reported power and throughput are workload observations, not CMP conversion limits. |
| [`darkmaniac7/nvdriver-ga100-cmp` `5d33912`](https://github.com/darkmaniac7/nvdriver-ga100-cmp/tree/5d33912c67f9220601c61100287abb13b6dd3965) | December 14. A bounded, noncryptographic InfoROM wrapper names a PROM aperture and ROM address offset; it inventories several object families. | Source candidates for offline corroboration only. No new proven fuse column or InfoROM payload semantics, and no new live MMIO permission. Authentication-related paths were excluded. |
| [`kprinssu/170tune` `d86f448`](https://github.com/kprinssu/170tune/tree/d86f448) | October 15 fork. Serial/profile-bound receipts, hot HBM testing, resident memory alias checks and separate memory/compute gates. | Useful qualification design, older than the current XRAY evidence contract. Do not copy its runtime clock writes or treat its benchmark pass as physical fuse qualification. |
| [`kprinssu/170hx-pve-gen2-controller` `dfd0c8e`](https://github.com/kprinssu/170hx-pve-gen2-controller/tree/dfd0c8e8b35c32e8cbb12c4714b4e2fc4b73d2a6) | August 20 fork containing `vfio-linkd` host/guest PCIe orchestration. | Operational context only; no GA100 field map or physical OTP proof. |
| [`Zagitta/gpu-unlock` beta `9c121fc`](https://github.com/Zagitta/gpu-unlock/tree/9c121fc27ff3f1df7f624fba2abf4d2bb7048e49) | December 2 beta remains the newest of its six public branch tips. | No newer fuse map on another branch. Retain issue reports below as failure-diagnosis evidence, not proof of a new fuse state. |

`kprinssu/muse-glimmer-170hx` and `vllm-170hx` concern inference workloads;
`darkmaniac7/vllm-ga100-turbo` and `cmp170hx-esxi` do not supply a new
noncryptographic fuse map. `Zagitta/burn` is a tensor framework, not an OTP
burner. Public gists screened for these accounts did not reveal a newer GA100
fuse/SW-IFF source.

## Source-specific limits that affect a fuse decision

1. `ga100-stress` is valuable as an independent workload candidate, but its
   HBM test backs off the allocation target on OOM, uses distinct fixed patterns
   by chunk and a shared random source for selected chunks, and only host-checks
   a bounded prefix of that source. It cannot certify every address of an
   unlocked 80/96-GiB range. Its SM test records distinct observed IDs without
   requiring equality to the expected full SM-ID set. CUDA JPEG decode is not
   by itself evidence that a particular hardware NVJPG engine ran. The EGL path
   chooses the first NVIDIA EGL device, so its result is not necessarily bound
   to the requested card. Power telemetry does not replace the required sampled
   minimum/mean/maximum envelope for each accepted test.
2. `170tune`'s all-resident fill/verify and card-bound gate receipts are useful
   corroboration and design ideas. XRAY's `diagnostics/hbm_integrity.py`
   already holds allocations through fill and verification. Its clock code can
   construct a fallback coefficient when the original register is unreadable,
   so its restore path
   must not be used as evidence that the original state was recovered. Its
   limited window scan and repeatability checks do not establish exhaustive
   full-HBM or independent arithmetic correctness. No such writer was ported.
3. [`Zagitta` issue #390](https://github.com/Zagitta/gpu-unlock/issues/390)
   reports a seven-card BAR1 allocation split caused by upstream bridge-window
   budgets. A 64-MiB BAR1 is not, alone, proof that an HBM fuse failed; a large
   BAR1 is not proof of memory data health. Capture endpoint and each upstream
   bridge separately.
4. [`Zagitta` issue #364](https://github.com/Zagitta/gpu-unlock/issues/364)
   reports a converted card that later lost volatile feature state after a
   PF-level reset. The reporter withdrew an earlier claim that the governor
   caused that particular failure. Reset/epoch changes invalidate prior
   volatile-state conclusions; enumeration and remembered capacity are not a
   fresh functional pass.
5. [`Zagitta` PR #373](https://github.com/Zagitta/gpu-unlock/pull/373) and
   [PR #375](https://github.com/Zagitta/gpu-unlock/pull/375) are unmerged HBM
   clock-switch/idle-poll proposals. They are not new fuse semantics or a
   qualified generic quiescence mechanism.
6. The bounded [InfoROM wrapper](https://github.com/darkmaniac7/nvdriver-ga100-cmp/blob/5d33912c67f9220601c61100287abb13b6dd3965/src/nvidia/src/gpu/inforom_spi.rs)
   names a 1-MiB PROM window at BAR0 `0x00300000` and an address-offset
   register at `0x1080`. This is a source candidate, not independently
   validated GA100 MMIO or a raw-read permission. Its missing PBL/RRL objects
   become zero counts in one wrapper path; XRAY must keep absent data
   **unknown**. A separate mixed-architecture HBM file contains GV100 constants
   that must not be transplanted into GA100.

The [`ga100-ff-tools` `allspark` branch](https://github.com/kprinssu/ga100-ff-tools/tree/0ef0cc98ce7169beebfa2b5d6011b3a638f13c54)
adds source-level program
guards, IFF collision rejection, topology checks and runtime diagnostics at
its December 2 tip. Its `feature/enable-efp` tip is older than `main` with no
unique commit. The branch does not add a physically validated coordinate or
sequence. A zero lane-fuse reading does not uniquely diagnose missing board
capacitors, and an unexplained feature status does not uniquely identify
`RECONFIG` as its cause.

## What remains open

- Native same-die A100/CMP full MAIN, RIR and shadow comparisons for the
  unresolved fields, including physical ECC/DP and SW-IFF precedence.
- A reproducible reversible SW-IFF transaction with raw pre/apply/reset/cold
  evidence and independently checked functional workloads.
- Per-card complete HBM address/data/anti-alias and exact expected SM-ID
  coverage before treating a computed unlock count as healthy capacity.
- Physical board routing, power and thermal qualification for NVLink and
  converted-card operation; electrical OTP waveform and cold-recovery evidence.

This was a source and offline review only. No GPU operation, voltage glitch,
runtime clock write, SW-IFF write, VBIOS/InfoROM write or fuse pulse was run.
Source observations are high-confidence descriptions of the inspected commits;
none raises the physical confidence of an irreversible plan.
