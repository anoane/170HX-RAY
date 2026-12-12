<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Staged CMP 170HX unlock workflow and completion gates

Status: **2026-12-10 source and offline audit**. This is the intended sequence
for one exact card. It is not a claim that XRAY can execute the whole sequence
today. A completed software test, a `COMPLETE` bundle, or a Goldilocks phenotype
does not authorize a volatile or permanent write.

```mermaid
flowchart LR
  A[Normal-state complete capture] --> B[First qualified Goldilocks]
  B --> C[Held-state complete capture]
  C --> D[One reversible SW-IFF hypothesis]
  D --> E[Functional A/B tests and verified restore]
  E --> F[Cold recapture, rebase and independent review]
  F --> G[New Goldilocks and held re-attestation]
  G --> H[Only if qualified: typed permanent operation]
  H --> I[Cold capture, full validation and replan]
```

The two Goldilocks windows are deliberately separate. An SW-IFF trial can
change the runtime view, controller state, driver policy, or boot epoch. Even a
successful restore must be followed by a genuine cold recapture. Build and
independently review the future irreversible candidate from that new baseline
**before** starting the second window. A fresh held-state capture must then
match the sealed preconditions exactly. Any mismatch requires stopping and
replanning/reapproving outside the held window. Reusing the first window's
manifest or capture as burn authority is invalid.

This is not yet a representable authenticated native v1/v2 transaction. Those
schemas require the held-capture digest in the signed waveform binding, but
the future second-window digest cannot be known when the cold-baseline intent
is approved. A production route needs a signed cold-baseline intent plus a
separate, narrowly constrained runtime held-state attestation, with both
checked inside the kernel. The userspace v3 manifest and offline XRAYCIB1
candidate separate these inputs, but neither supplies trusted kernel
consumption, live source attestation or an electrically qualified executor.
Until those boundaries are implemented and qualified, the second-window
irreversible stage remains **NO-GO**.

Repeat Stages 1–5 for each **independent** SW-IFF hypothesis. After one trial,
restore and cold-recapture before testing another field; each new held trial
needs its own qualified glitch and baseline. This keeps HBM, SM, media, ECC
and other effects from being attributed to a compound override.

## Current implementation versus required end state

| Stage | Implemented now | Still required before calling the stage physically complete |
|---|---|---|
| 0. Normal-state full dump | Multi-card `full-dump`, Level-3 helper MAIN/RIR double pass, format exports, offline plans and `verify-full-dump`; four `20c2` cards have historical Level-3 evidence. | Explicitly request semantic reads for every intended card; verify a complete *requested* product set, restoration, exact card/boot identity, no missing/uncertain rows, and baseline health. Default `full-dump` is passive only. Held `2080` and converted `20b5` Level-3 captures are not yet qualified. |
| 1. First Goldilocks | Inert fixed/grid/reset-overlap campaign compiler, parsers, strict phenotype classifier, fail-stop replay and artifact-only DSOV handoff. | A live, electrically bounded adapter; exact board/VRM/firmware and boot/device-generation binding; measured NVVDD and reset traces, raw reply and trace-byte integrity, source-low interlock, and reproducible held-state evidence. No live XRAY pulse transport exists. |
| 2. Held-state read | `glitch-read` pure-read phenotype and Level-3 capture machinery exist as distinct paths; `glitch-read` itself cannot read MAIN/RIR. | After qualification, perform a separate semantic Level-3 transaction in the same held epoch and obtain twice-matching 512-word MAIN, eight-word RIR and register views on a real stable `2080`/DSOV0 card. No such complete specimen has been validated here. |
| 3. Reversible SW-IFF | Strict offline save/apply-model/readback/restore transcript for the exact SS0 and SS1 words. | Independently reviewed live transport, ownership, real save/apply/readback/restore, reset behavior and recovery on the exact board. HBM, SM topology, PCIe, media, MIG, ECC and NVLink are not current SW-IFF sandbox targets. |
| 4. Functional A/B | Bounded diagnostics and ArchBench; offline 22-family **cold-epoch** verifier and a separate volatile SW-IFF A/B retained-byte semantic verifier. | Feature-specific live runners, physically sourced command/workload evidence and independent review. Offline byte agreement cannot certify an in-window SW-IFF trial or full-range HBM/per-SM-ID health. |
| 5. Restore and review | Offline image/hash replay detects modeled mismatches. | Physical readback, controller/driver state recovery, cold recapture, negative controls and independent review of raw same-die evidence. Any ambiguous write or restore ends the trial. |
| 6. Second Goldilocks and irreversible stage | Offline v3/XRAYCIB1 cold-intent and held-attestation split, exact-current candidate logic, a narrow experimental **userspace** v3 blank-FF append backend and a kernel sealed-capsule contract. | Trusted kernel consumption of the approved split, fresh physically sourced held capture, exact precondition re-attestation, electrical programming qualification, kernel-owned transaction/journal/poison path, fault-injected power-loss recovery and plane-specific cold proof. The kernel executor still refuses with `EOPNOTSUPP`; FPF/IFF/RIR permanent execution is unavailable. The userspace backend's ownership race remains unresolved. |
| 7. Post-change cold validation | Cold receipt, route tracker and offline functional-evidence verifier. | Actual complete power removal, same-die MAIN/RIR capture, no-op/rebase confirmation, full affected-feature tests, repeated cold boots and independent reproduction. |

`full-dump` reports completion relative to its requested access level and
exporters. To establish Stage 0, select the exact card(s), explicitly request
`semantic-read` under an exclusive maintenance window, require complete
double-pass MAIN/RIR, then run `verify-full-dump`. The verifier establishes
bundle consistency, not that a remote device produced the bytes. See
[usage](../../USAGE.md#complete-dump-bundles-and-formats) and
[the read-level table](../../README.md#six-level-risk-model-plus-an-isolated-glitch-read-branch).

## Stage 1: reach and qualify Goldilocks

The objective of the first window is **DSOV=0 observation**, not programming.
The candidate phenotype requires a present link, certain/idle controller,
`2080`, DSOV0, CRC `0x55` and a bound capture. Stop and retain evidence on a
partial CRC, link loss, timeout, controller uncertainty or other partial state.
Multiple stable samples and complete double-pass held-state reads are a
separate gate. A matching software timestamp or VRM command receipt is not a
measured rail dip or reset edge.

The [glitch-bench chapter](GLITCH_BENCH.md) records current search priors:
verify ground/contact and VRM ownership, measure the actual rail and reset,
bind first-shot behavior, use bounded card-specific timing/width/voltage
neighborhoods, and keep partial-CRC results for later review. CiMP's trough
hunter, a one-card pulse-width change, slow-ramp and Gen1-retrain suggestions
are hypotheses; none has a controlled same-card speedup or a universal safe
parameter set. XRAY does not currently drive a live campaign or enforce
electrical bounds. The [DSOV handoff](DSOV_QUALIFICATION.md) remains
artifact-only and always reports burn eligibility false.

## Stages 3–5: one SW-IFF hypothesis and actual functional proof

Before the first glitch, record one typed, pre-held hypothesis with target
IDs and desired values. The physical-evidence `swiff-intent` role names that
hypothesis; it cannot be the current SW-IFF sandbox request, which needs held
capture bytes and later readback/restore observations. After the held capture,
retain the exact normal and held MAIN/RIR images, SW-IFF interval,
card/board/boot identity, controller and `EN_PROGRAM`/`EN_SW` state. Build the
post-held sandbox request from those observations for offline replay. A
qualified live transport
would then save, apply, independently read back, run an isolated workload,
restore, reread, and cold recapture. Do not mix an OTP-arming sequence into an
SW-IFF trial; one December 6 report found that setting `EN_PROGRAM` stopped
later SW-IFF writes from taking effect until cold boot. This remains a
one-member observation, so readback is mandatory.
The retained save transcript must contain only declared read calls. A write
or control call during save invalidates the offline A/B semantic match even
when applied, restored and cold image bytes later agree. Direction labels
remain caller claims; independent transport review is still required.

If the intended effect needs FLR or a driver unbind/rebind, recapture the
SW-IFF image, `EN_SW`, DSOV, IFF/controller state, card identity and live
topology **after** that transition and **before** workloads. Otherwise an
apparent success cannot be attributed to an override that may have vanished.
If the state is lost and in-window restore cannot be performed, record an
ambiguous trial, use the reviewed cold-recovery path, and verify the baseline;
do not label the software restore as successful.

Each target has a distinct claim and test. A disabled or defect-marked HBM
stack may be tried as a **volatile diagnostic** only after exact-card topology
review; an error-free trial does not justify clearing a defect in OTP.

| Claim under test | Minimum functional A/B evidence, in addition to complete before/applied/restored/cold images |
|---|---|
| 64, 80 or 96 GiB HBM | Test the **entire reported address range**, not merely the new segment: address walk, anti-alias across stack/bank boundaries, walking/fixed/random data, retention, repeated writes/reads, ECC state/counters, concurrent load and power/clock/thermal envelope. After a volatile trial, cold-test the restored baseline; if a permanent change is later made, repeat the complete target-range suite after cold boot. Test 80/96 only if exact-card capacity/topology and a typed volatile mechanism make that state reachable; no 96-GiB 8-GB-card result was validated in the December 10 source review. |
| More SMs and speed selectors | Enumerate GPC/TPC/SM IDs and masks; exercise each newly exposed SM or TPC plus controls on FP64/FP32/TF32/FP16/BF16, INT64/32/8/4, tensor, load/store, atomics and barriers; compare correctness, throughput, clocks, power, XIDs and thermal throttling with baseline. Aggregate ArchBench throughput alone does not prove every SM works. |
| PCIe and P2P | Check endpoint **and root-port** capability/training, x16/Gen4 negotiation, AER, integrity, effective bandwidth and latency for direct and host-staged peer transfers over a chunk sweep. A negotiated Gen4 link alone does not prove Gen4 effective rate. |
| NVLink | Identify physical routing and bridge/power state; train and measure each claimed link with bidirectional integrity, error counters, bandwidth and latency. A clear global fuse or link-count register is insufficient. |
| MIG | Mode transition, profile list, GI/CI lifecycle, isolation, memory partition accounting, reset/recovery and multi-instance concurrent workloads. |
| NVDEC/NVJPG/OFA | Known-answer input/output hashes and actual engine utilization for each engine; OFA requires a real session and workload, not a host API-version query. Keep NVENC as unsupported absent demonstrated engine population. |
| ECC | Initialization/scrub and counters plus correctable/uncorrectable error injection and observed handling. A set enable bit or readback does not establish correction. |
| Other clocks, OC and GDS | Per-operation correctness and bounded power/thermal/clock stability; GDS needs a verified direct-storage path, integrity and file-size sweep. |

Every executed test needs the selected card/driver/VBIOS, exact commands and
input hashes, pass/fail assertions, raw outputs, error counters, duration and
sampled requested/observed power-limit and draw minimum/average/maximum. A
`NOT_SUPPORTED` or skipped capability cannot silently become `PASS`. The
[post-epoch validator](FUNCTIONAL_VALIDATION.md) checks externally produced
cold-state evidence. The separate [volatile A/B verifier](SW_IFF_AB_SEMANTICS.md)
checks retained normalized images and declared command bytes, without
authenticating their physical source or running a workload. Neither tool can
currently certify an in-window SW-IFF effect. A future claim-specific A/B
result may pass while the universal 22-family cold-epoch bundle remains
`INCOMPLETE` because a capability is genuinely absent; do not fabricate an
all-feature PASS. “No issues” can
mean no failures under a stated coverage and duration, never an absolute
guarantee.

## Stages 6–7: rebase, qualify, then consider permanent state

After physical SW-IFF restoration and complete cold recapture, compare every
physical MAIN/RIR word byte-for-byte and check invariant identity, configuration
and fused-feature readouts against the pretrial baseline. Record clocks,
temperatures, counters, boot IDs and other dynamic telemetry under matched
conditions with explicit expected changes or tolerances; they are not
byte-equality fields. Keep raw failures and partial outcomes. The field-specific
A/B result must be reviewed
independently before it can change a planner's evidence stage. Any changed
physical baseline, RIR, invariant identity, missing row, controller
uncertainty, unexplained error, or incomplete required functional test blocks
progression.

If the reversible result is sufficient, **stop without OTP**. If a permanent
change remains necessary, rebuild the per-card candidate and typed manifest
from the *post-restore cold* image. Independently replay all prefixes, active
IFF, RIR, privilege gates and expected post-state, and review/approve that
exact sealed proposal outside a held window. Only then start a new measured
Goldilocks window and obtain a fresh exact-current native Level-3 held capture.
Re-attest every sealed precondition without changing the approved bytes; a
mismatch requires a new plan and review. The native v1/v2 signed waveform
binding currently requires a held-capture digest, telemetry digest, exact
shot parameters and outcome before signing; its capture bindings can also
include the held artifact. It cannot encode this preapproved future-window
sequence; the signed-intent/runtime-
offline attestation split needs trusted kernel consumption, physical source
binding and qualification first.
The first window's result informs
the hypothesis, not currentness or authorization.

Before any later A100 VBIOS/InfoROM epoch, record exact host root-bridge
windows, assigned BAR sizes, PCI COMMAND and config image, ROM hash, and an
independent recovery path for that board. CiMP's 128-GiB preflight is a useful
coarse check but cannot guarantee the next boot's BAR placement; the
[December 10 BAR1 field note](../research-evidence/user-bar1-ecc-field-notes-2026-12-10.md)
has no raw PCI capture and does not establish a universal aperture rule.
The paired ECC note reports one adverse post-burn result after twelve OTP
changes. Its proposed ECC-before-remapper ordering is an investigation
priority, not a qualified burn sequence. No ECC/remapper plan is promoted
without isolated same-die evidence and correction/injection testing.

The existing [v3 append instructions](../../README.md#experimental-v3-blank-ff-append-lifecycle)
describe an experimental userspace implementation. They are **not a completed
or electrically qualified burner**. The production requirements are in the
[kernel executor contract](KERNEL_SEALED_EXECUTOR.md) and
[physical evidence program](PHYSICAL_EVIDENCE_PROGRAM.md). Until a kernel-owned
transaction and exact-board electrical, power-loss, cold-recovery and
independent-reproduction evidence exist, irreversible execution is a no-go
for this staged workflow. Each successful permanent epoch would then need a
genuine cold capture, full affected-feature validation and fresh rebase before
another irreversible step or A100/VBIOS migration.
