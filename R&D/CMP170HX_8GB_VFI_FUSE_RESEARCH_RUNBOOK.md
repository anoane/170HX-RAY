<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# CMP 170HX 8 GB: GA100 voltage-fault injection and fuse research runbook

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


**Research snapshot:** sections 1–59 retain their historical evidence context; sections 60 onward contain dated addenda through 2027-01-02. Sections 148–149 record newly located native A100 primary captures, exact CMP comparisons and bounded HULK disassembly. They supersede earlier blanket statements that no native physical image was available or that `DEVIDB` has only a virtual-function role. Section 161 reconciles the large console 2.0 release; section 162 tracks the separately gated live-source integration; sections 165–167 cover Console 2.1 through 2.1.2. These supersede older source-tip descriptions but do not make author-reported physical outcomes independently proven. The [current roadmap](project-docs/ROADMAP_COMPLETION_2026-12-10.md) controls open qualification gates.

**Scope:** CMP 170HX 8 GB (`10de:20c2`), Pico 2 implementation of the GA100 voltage-fault-injection technique, post-glitch state preservation, GA100 fuse reconstruction, and permanent-feature planning

**Status:** research/runbook, not a validated fuse-burn recipe

**Card state described by the owner and confirmed on `ai-ws`:** four cards, historically captured at 64 GiB through a volatile software unlock and PCIe Gen2 x16 after the capacitor modification. The immutable RAY 3.6.1 campaign acquired passive, `all-safe` BAR and two-pass locked-controller MAIN/RIR evidence from all four `10de:20c2` cards. The current XRAY static implementation consumes that evidence through a narrow compatibility layer and exposes 26 candidate profiles (12 operational/offline candidates plus 14 zero-operation review-only profiles). Seven experimental sealed-v3 FF profile classes pass the offline compiler/runtime profile filters, but no artifact is authorized for physical execution. Diagnostics is 2.0.0; the thermal contract is helper 1.5.1/ABI 5, schema v8 and collector 1.7.0. An exact-current bound-driver capture completed passive and BAR-read on all four cards with 13,080 allowlisted reads and zero writes/controller/OTP commands; an exact-current maintenance capture then completed one semantic-read artifact per card with two coherent MAIN/RIR passes, 1,040 controller reads, 2,084 operational helper writes and zero OTP commands per card. A separate query-only feature census completed without requested mutation. The live helper-1.5.1/ABI-5 thermal seal also passed pure and acknowledged semantic/HBM capture on all four cards. The older sealed live full-dump remains immutable historical evidence rather than the only controller source. The conventional/FF region uses the physical controller path; the active IFF interval remains state-qualified across DSOV/override planes. No flash or OTP-program operation occurred.

> **Bottom line:** exact-current four-card `20c2` Level-1/2 and Level-3 observation, strict format conversion, historical full-dump sealing, live ABI-5 thermal acquisition and offline candidate replay are demonstrated. The current candidate language contains 26 profiles per card, including 14 review-only profiles that can never emit an operation. Candidate output is non-authorizing; seven classes pass the offline sealed-v3 profile filters, and every generated artifact remains explicitly unauthorized. XRAY has a deliberately narrow experimental blank-FF append backend, but none of the retained cards is in the required held `DSOV=0` state, no electrical OTP pulse has been qualified or attempted, and no cold result exists. Both the immutable historical matrix and the retained source-only replay contain 28 sealed manifests (four cards × seven profiles). Global NVLink is an offline comparison rather than an eighth execution class. A green `goldilocks` result—or a manifest that passes every offline oracle—still does not mean “safe to burn.” No permanent payload can be derived from `mycards.webp` or raw rows alone.

This document intentionally distinguishes:

1. **Glitch candidate:** DSOV and a few other observations look favorable.
2. **Programming window:** the controller, program-enable state, write-data privilege and security gates have been independently demonstrated suitable and stable.
3. **Payload correctness:** a complete per-card FF replay and dependency model proves that every proposed record preserves defects, neighbors, ordering and future recovery capacity.
4. **Functional success:** cold boot, full-memory tests, compute tests and link tests prove that the programmed configuration works.

The existing public tools frequently collapse two or more of these states into one. That is the central brick risk.

---

## Contents

1. [Executive answer](#1-executive-answer-what-to-do-after-soldering-the-pico-2)
2. [Conclusions by feature](#2-conclusions-by-requested-feature)
3. [Evidence levels and terminology](#3-evidence-levels-and-terminology)
4. [The four cards in the image](#4-the-four-cards-in-mycardswebp)
5. [Hardware and host preparation](#5-hardware-and-host-preparation-after-soldering)
6. [Pico installation and first shot](#6-pico-host-installation-and-the-first-bounded-attempt)
7. [Timing and tuning](#7-timing-model-and-tuning-method)
8. [Meaning of Pico success](#8-what-a-pico-success-does-and-does-not-prove)
9. [Candidate preservation](#9-preserve-the-candidate-before-doing-anything-irreversible)
10. [GA100 fuse architecture](#10-ga100-fuse-architecture-reconstructed-from-the-available-evidence)
11. [Memory/compute dependency target](#11-the-complete-memorycompute-dependency-target)
12. [Feature-specific analysis](#12-feature-specific-fuse-analysis)
13. [10 GB RIR versus 8 GB VFI](#13-why-the-10-gb-rir-route-is-not-the-8-gb-vfi-route)
14. [`cmp170hx-ffcalc` audit](#14-audit-of-cmp170hx-ffcalc)
15. [Local planner/dumper/sweep audit](#15-audit-of-local-ffplanpy3-ffdumpzip-and-170hx_sweeppy)
16. [CMPGlitch archive audit](#16-the-cmpglitch-2026-11-15-archive-what-it-adds-and-why-its-tools-are-not-safe-as-is)
17. [Recovered-history, third-party and binary evidence quarantine](#17-recovered-repositories-and-deleted-history-evidence-quarantine)
18. [Planner/burner requirements](#18-requirements-for-a-planner-and-burner-that-could-be-trusted)
19. [Staged go/no-go plan](#19-staged-gono-go-plan-for-one-card)
20. [Post-change validation](#20-validation-after-a-permanent-change)
21. [Stop conditions](#21-stop-conditions-and-failure-handling)
22. [Open questions](#22-open-questions-that-must-remain-open)
23. [Sources and evidence](#23-source-inventory-and-pinned-evidence)
24. [Per-field certainty register](#24-per-field-certainty-register)
25. [Goal strategies and tool sequence](#25-goal-strategies-and-tool-sequence)
26. [Final decision record](#26-final-decision-record)
27. [Contradiction ledger, IFF calculation and four-card observation baselines](#27-contradiction-ledger-iff-calculation-and-four-card-observation-baselines)
28. [Complete GA100 FF/IFF machine model](#28-complete-ga100-ffiff-machine-model)
29. [`170HX-RAY` observer, decoder and fail-closed planner](#29-170hx-ray-observer-decoder-and-fail-closed-planner)
30. [`ai-ws` helper evidence, recovered host and physical survey](#30-ai-ws-helper-evidence-recovered-host-and-physical-survey)
31. [2026-11-23 controlling update: new raw evidence, current tools, DSOV and RAY 3.2.0](#31-2026-11-23-controlling-update-new-raw-evidence-current-tools-dsov-and-ray-320)
32. [2026-11-23 final reconciliation: RAY 3.3.0, expanded live survey and feature gates](#32-2026-11-23-final-reconciliation-ray-330-expanded-live-survey-and-feature-gates)
33. [RAY 3.4.0 hardening, candidate planning and firmware correction](#33-ray-340-hardening-candidate-planning-and-firmware-correction-2026-11-23)
34. [Final RAY release, full-dump and OTP-spec boundary](#34-final-ray-release-full-dump-and-otp-spec-boundary-2026-11-23)
35. [Controlling RAY 3.6.1 release, exact-current full dump and v2 execution boundary](#35-controlling-ray-361-release-exact-current-full-dump-and-v2-execution-boundary-2026-11-23)
49. [2026-11-26 release reconciliation](#49-2026-11-26-release-reconciliation-profiles-routes-hosted-guide-and-abi-5-boundary)
50. [Exact-current Level-3 and live thermal ABI-5 seal](#50-2026-11-26-exact-current-level-3-and-live-thermal-abi-5-seal)
51. [Accepted four-card full report](#51-2026-11-26-accepted-four-card-full-report-and-controlling-release-boundary)
52. [Final package and private-publication seal](#52-2026-11-26-final-package-and-private-publication-seal)
53. [Post-4.2 planner and toolchain correction](#53-2026-11-26-post-42-planner-nvlinknvenc-report-and-toolchain-correction)
54. [2026-11-28 upstream and executor reconciliation](#54-2026-11-28-controlling-upstream-and-executor-hardening-reconciliation)
55. [2026-11-28 final 4.4.0 hardening and release closure](#55-2026-11-28-final-440-hardening-and-release-closure)
56. [2026-12-02 upstream reconciliation and signed-plan compatibility](#56-2026-12-02-upstream-reconciliation-and-signed-plan-compatibility)
57. [2026-12-02 compatibility levels and authenticated-roadmap implementation](#57-2026-12-02-compatibility-levels-and-authenticated-roadmap-implementation-historical-checkpoint-superseded-by-58)
58. [2026-12-02 controlling roadmap implementation status](#58-2026-12-02-controlling-roadmap-implementation-status)
59. [2026-12-02 historical software freeze and local seals](#59-2026-12-02-final-software-freeze-validation-and-local-seals-historical-superseded-by-60)
60. [2026-12-02 public rebuild and pre-glitch closure](#60-2026-12-02-public-rebuild-and-pre-glitch-closure)

---

## 1. Executive answer: what to do after soldering the Pico 2

The immediate workflow should be:

1. **Do not start with an automated sweep.** Confirm the exact Pico variant, wiring, passive reset level, VRM address, I²C idle levels, cooling, remote access and emergency power-off path.
2. **Use one physically identified card.** Remove or electrically isolate the other cards where practical. Record its sticker/slot, full PCI domain:BDF, subsystem ID, InfoROM serial/UUID, VBIOS digest and a clean physical-fuse-image digest. A BDF is not an identity and may change after a reboot.
3. **Boot a Linux maintenance environment with NVIDIA and nouveau unbound.** Stop GPU clients, automatic unlock services, DCGM/fabric-manager/persistence services and display use. Verify the target has no driver symlink before any BAR operation.
4. **Build the official Pico 2/Pico 2 W target as RP2350A.** Upstream's Pico 2 W package claim is wrong. Do not compile an official Pico 2 W as RP2350B.
5. **Collect a clean baseline before glitching.** The Pico `baseline` command is only five registers; it is not a fuse backup. Preserve two matching 512-row reads, the complete relevant option/status set, controller state, RIR, PCI config and VBIOS separately.
6. **Run one classified shot.** At the audited revision, `attempt` crashes before opening serial because its parser omits attributes used by the command. Use `campaign --budget 1`, initially with the published single-card parameters, while measuring reset and NVVDD if possible.
7. **Tune voltage first, then timing one variable at a time.** Group trials by actual 6.25 mV PMBus code. Do not regard every integer-millivolt flag as a distinct experiment. Stop on transport failures and diagnose them; do not automatically call every lost link “too deep.”
8. **When a candidate appears, stop glitching and resets.** Preserve serial output, command line, JSON/JSONL, temperatures and scope trace. Confirm the VRM returned to a known safe control mode and voltage.
9. **Read the full gate matrix twice without a reset.** Pico's five checks are necessary but not sufficient. In particular inspect controller idle/commands, both parsed CRC-status halves, DSOV, EFP, DFP, bypass state, SBFE, FUSECTRL/FUSEWDATA/FUSEOPT and secure-clock privilege masks, secure WDATA shadow, debug state and physical security aliases.
10. **Branch on the observed state.** The newly published one-card CMPGlitch record already had EFP=1 and only needed a volatile WDATA privilege opening; older descriptions had EFP=0 and used a re-sense. Therefore “always issue SENSE” is wrong. If EFP=0 or any gate is unexplained, preserve evidence and stop.
11. **Do not run the current CMPGlitch burner or feed it ffcalc output.** Both were useful forensic sources; both have reproduced fail-open behavior. Build or repair a specimen-bound offline validator first.
12. **Make the first permanent objective only a complete memory/compute topology.** For 80 GB and more SMs, the plan must coordinate GPC, TPC, PES, FBP, FBPA, FBIO and ROP/L2 fields. The public single-card record first omitted PES/ROP and failed GSP boot. PCIe Gen4, NVLink, ECC and device-ID conversion should be later, separate projects.

The practical gate is simple: **until there are two matching raw 512-row captures for each card and a complete set of that card's defect aliases, there is no burn plan—only a predicted target.** Even after that, execution remains blocked by the missing authoritative FF/IFF bounds and unresolved CMP-board meaning of internal GPU GPIO 19.

---

## 2. Conclusions by requested feature

| Goal | Current evidence | Recommendation |
|---|---|---|
| 80 GB HBM on an 8 GB card | Kate explicitly shows two 80 GiB cards and reports that 9 of 10 examined specimens appeared 80-GiB-capable; that is not evidence that nine public burn logs exist. The newer CMPGlitch archive reports one more card; the user's image predicts 80 GB on all four | Plausible primary target, but program only together with the full matching memory topology and after per-card defect capture |
| More SMs | Typical reports are about 120–126; one archive card with no GPC/TPC defects reached 128 with additional driver behavior. User image predicts 112/124/124/126 | Target `disable = known-defective` per unit. Never target zero merely because a defect key is absent |
| PCIe Gen4 x16 | One-card archive reports Gen4 x16 after permanent FF changes and runtime/firmware work; internal source proves only MAGIC_D bit 25 as the Gen4 fuse and requires equalization/root-port policy | Defer until 80 GB/compute is stable. Do not copy whole-block or “extra MAGIC” values from the reference die |
| NVLink | Kate shows `NV12` topology between two modified 8-GB cards and reports that a U11/ROM-modified bridge works; the published November 10 readout contains no trained-link counters or traffic result. A separate November 16 report describes a trained link and bandwidth test without a figure or explicit card variant. The three known FF bits disable IOCTRL groups; the 12-bit per-link physical FF map and complete board/ROM path remain unknown | Fuse clearing is at most one prerequisite. Stop if the per-link map and audited ROM path are absent; do not bridge power domains or attempt U11 work from fuse data alone |
| ECC | `ECC_EN` plus a separate control exist, but RM uses many domain-specific feature readouts/overrides; actual correction remains unverified | Do not burn either conventional ECC bit. Treat every domain's reporting, initialization, detection and correction as separate tests |
| MIG | Limited experiments show one large instance; internal source adds SW-SMC, SYS_PIPE/GPC, scratch, firmware and profile constraints | Not a first-stage target; clearing one fuse cannot establish A100 MIG |
| NVDEC/NVJPG/OFA | GA100 headers confirm five NVDEC disable bits, one NVJPG disable bit and a separate OFA disable/defect pair, but their physical FF locations and a complete enablement path are absent. Kate explicitly marks NVDEC/NVJPG untested; OFA remains unsupported and untested in this corpus | Unknown; do not include in an initial plan |
| A100 device ID/VBIOS | One-card archive reports a permanent identity conversion plus a signed A100 ROM, but still required driver changes for 128 SM/full FP32 behavior | Separate high-risk conversion, not required for 80 GB or extra SMs |
| Clocks, issue rates and OC | RM confirms separate FP/INT/DP issue-rate controls; the tree also contains binning, Vmin, NAFLL, P-state and VBIOS policy, but no validated fuse-only OC map | Validate throughput through reversible controls first. Do not burn binning/Vmin/clock fields as an OC experiment |
| Other candidates | BAR1 sizing, display, OFA, SR-IOV/vGPU and security/debug fields exist, but presence in a header is not evidence that the board, firmware or licensing path is present | Inventory only. Keep security/ucode/key fuses outside the feature-unlock project |

### Recommended order

```text
electrical qualification
  -> clean per-card baseline
  -> bounded VFI tuning
  -> stable candidate capture
  -> offline topology plan and independent review
  -> complete 80 GB + compute topology transaction
  -> cold-boot functional validation
  -> Gen4 project
  -> NVLink / ECC / MIG research only after the card is fully characterized
```

Avoid a “one giant everything unlock” transaction. It makes cause, recovery and validation unknowable. Also avoid an incomplete memory/compute first pass: the public archive demonstrated that omitting dependencies can prevent GSP boot.

---

## 3. Evidence levels and terminology

This report uses the following labels:

| Label | Meaning |
|---|---|
| **Header-defined** | A register/alias is present in the recovered GA100 hardware header. This validates a coordinate/name relationship, not a safe programming recipe |
| **Source-derived** | Behavior follows from inspected source code at a pinned revision |
| **Single-card reported** | The archive owner reports a result on one card; it is not independently reproduced here |
| **Multi-card reported** | A source reports several specimens, but the user's cards were not tested here |
| **Inferred** | A relationship is consistent with observations but is not fully decoded |
| **Unknown** | Evidence is insufficient; a safe planner must refuse rather than choose a default |

Numeric certainty in section 24 refers to the **specific assertion in that row**, not to safety or probability of success on the owner's card:

| Score | Interpretation |
|---:|---|
| 95–100% | Direct GA100 primary code/header plus corroboration, or independently reproducible arithmetic over retained raw data |
| 80–94% | Direct GA100 empirical report or one strong GA100 implementation source, but not independently reproduced on the owner's card |
| 60–79% | Multiple consistent observations with a missing mapping, boundary, consumer or controlled comparison |
| 30–59% | Plausible GA100 inference, one-card correlation or inherited implementation whose GA100 binding is incomplete |
| 1–29% | Cross-architecture analogy, weak pattern matching or an untested feature claim |
| 0% | No mapping/evidence, or a proposition contradicted by the retained evidence |

Each material field is scored separately for the property actually established. For example, `NV_FUSE_OPT_ECC_EN` having a particular MMIO address can be 99% certain while “burning it enables working ECC” remains near zero. Cross-architecture evidence is named as such; it never silently inherits a GA100 score.

Important terms:

- **Conventional fuse:** a fixed physical primary/redundant field exposed through an option alias.
- **FF record:** a physical 32-bit record that assigns a 16-bit payload to a logical chain/block. Later effective records for the same chain/block replace earlier payloads.
- **RIR:** repair records that alter the interpreted value of selected conventional fuse bits. RIR capacity is finite and variant/card dependent.
- **OPT / CTRL_OPT / STATUS_OPT:** different views of a feature. They may differ because of fuse replay, shadow copy, software override or runtime processing.
- **DSOV:** disable-software-override gate; not the same register as `EN_SW_OVERRIDE`.
- **EFP / DFP:** enable-/disable-fuse-program status observations. Neither alone proves an executable, safe burn path.
- **SBFE:** secured-burn-feature enable. Its interpretation belongs in the complete gate model, not as a single “good/bad” bit.
- **PLM:** `PRIV_LEVEL_MASK`. Recovered documents invent several incorrect expansions; do not reuse them.

---

## 4. The four cards in `mycards.webp`

The image is a prediction table, not a source capture. Its arithmetic is internally consistent:

| Image BDF suffix | Current estimate | Predicted after complete topology unlock | Interpretation visible in image |
|---|---:|---:|---|
| `01:00.0` | 64 GB / 74 SM | 80 GB / 112 SM | Seven usable GPCs; one whole GPC appears defective |
| `41:00.0` | 64 GB / 74 SM | 80 GB / 124 SM | Two GPCs each appear to have one defective TPC |
| `82:00.0` | 64 GB / 74 SM | 80 GB / 124 SM | Same arithmetic, but not proof of the same physical mask |
| `c1:00.0` | 64 GB / 74 SM | 80 GB / 126 SM | One defective TPC predicted |
| **Total** | **256 GB / 296 SM** | **320 GB / 486 SM** | Prediction only |

The image does **not** contain full PCI domains, UUIDs, VBIOS hashes, raw rows, exact defect masks, RIR state, FF frontier, controller gates or capture conditions. Do not reconstruct hex masks from the displayed SM counts. Two dies can have the same count but different disabled locations and different neighboring block payloads.

The CMPGlitch archive also uses BDF `01:00.0`, but its bundled card reportedly has no GPC/TPC defects and reached 128 SM. It is not the user's `01:00.0`. Never use BDF equality as card identity or feed the archive's `ff.json` to a tool for this system.

---

## 5. Hardware and host preparation after soldering

### 5.1 Pico variant and build

At examined revision `66f49d7fb6d7fff21327dee02b13bede117b8d89`, upstream's official Pico 2 W package description is wrong. Both official Pico 2 and Pico 2 W use RP2350A. The official SDK board header defines `PICO_RP2350A 1` for `pico2_w`. Use:

```sh
# Official non-wireless Pico 2
cmake -S firmware -B build-pico2 \
  -DPICO_BOARD=pico2 -DBOARD_RP2350A=ON -G Ninja
ninja -C build-pico2

# Official Pico 2 W
cmake -S firmware -B build-pico2w \
  -DPICO_BOARD=pico2_w -DBOARD_RP2350A=ON -G Ninja
ninja -C build-pico2w
```

For the A package, upstream's default diagnostic ADC pin resolves to GP26, not GP42. A Waveshare or other RP2350 board must be identified from its actual package, schematic and exposed pins; its product name is not sufficient.

Start with the normal 150 MHz firmware. The diagnostic build raises the MCU clock and core voltage and overclocks the ADC; it is not a calibrated oscilloscope. Flash `pwmvid.uf2`, not `detect.uf2`, for the campaign.

Sources: [official Pico 2 W board header](https://github.com/raspberrypi/pico-sdk/blob/master/src/boards/include/boards/pico2_w.h), [pico-ga100vfi board selection](https://github.com/dalzyu/pico-ga100vfi/blob/66f49d7fb6d7fff21327dee02b13bede117b8d89/firmware/board.h), [CMake configuration](https://github.com/dalzyu/pico-ga100vfi/blob/66f49d7fb6d7fff21327dee02b13bede117b8d89/firmware/CMakeLists.txt).

### 5.2 Electrical qualifications that the repository does not prove

The four-wire approach directly connects a Pico GPIO to a reset net driven push-pull by U809. Upstream uses low-output/high-impedance release, which avoids deliberately driving 3.3 V high, but it still creates contention while U809 drives high and the Pico sinks low. A photograph of a working setup does not establish current or voltage compliance.

Before the first powered attempt, record:

- actual board revision and exact test pads/nets;
- continuity and absence of shorts with power removed;
- common ground quality;
- reset passive high voltage and loaded low voltage;
- SDA/SCL idle high and target VRM response at seven-bit address `0x25`;
- Pico GPIO voltage/current limits and U809 output characteristics;
- cooling that remains active even with the NVIDIA driver absent;
- a controlled whole-system/GPU power-removal method if VRM hand-back fails.

Do not silently improvise a resistor/transistor interface and assume upstream timing remains valid. Such an interface may be better electrically, but its thresholds and delays must be measured and the timing recalibrated.

### 5.3 Host isolation

Use a Linux host with SSH/serial console and another display adapter. For the one card under test:

```sh
lspci -Dnn -d 10de:
lspci -Dvv -s 0000:01:00.0
readlink -f /sys/bus/pci/devices/0000:01:00.0/driver
lsmod
ls -l /dev/serial/by-id/
```

Replace the sample BDF with the discovered full domain:BDF. The `driver` link must not resolve to NVIDIA or nouveau. Also stop or disable anything that can bind, reset or query the target during the experiment: display sessions, persistence daemon, fabric manager, DCGM, CUDA workloads, monitoring agents and the normal software-unlock service. Verify the final state instead of assuming an unload command succeeded.

Do not use bridge secondary-bus reset, Linux PCI remove/rescan or FLR as substitutes for the intended PEX_RST sequence. Upstream repository policy explicitly prohibits glitch/reset/FLR while GFW boot status is `0x01` and warns against PCIe secondary-bus reset after damage to a test card. The campaign does not enforce that rule in code; the operator must establish and record a permitted state externally.

### 5.4 Identity and baseline manifest

Create a directory per physical card, not per transient BDF. At minimum retain:

```text
physical label / slot / photograph
full PCI domain:BDF at capture time
PCI vendor/device/subsystem/revision
InfoROM serial and GPU UUID when available
VBIOS binary + SHA-256
host/kernel/driver/cmpunlocker commits
full PCI configuration space
lspci -vv before and under load
two matching raw 512-row fuse images
all option/status/CTRL_OPT values used by the planner
RIR raw words and decoded 16 slots
controller/debug/CRC_STATUS-H0/H1/gate/PLM state
temperature and power state
capture-tool commit and map digest
boot/session identifier and timestamp
```

A baseline copy is evidence, not an OTP backup. It cannot reverse a burn.

---

## 6. Pico host installation and the first bounded attempt

At the pinned Pico revision, host setup is:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e host/
```

Use the stable `/dev/serial/by-id/...` name if available. The firmware protocol is USB CDC, 115200 8N1. Status commands include `v` and `z`; `@s` scans. Do not experiment casually with raw-write or VRM-control commands.

The firmware's `u` path writes password `0x7c25` to vendor register `0xf2`, clears PMBus write protect at `0x13`, and writes config ID `0x1229` to `0x46`. A `MATCH` response only confirms the password response. It does not prove all following writes worked. If the VRM already appears unlocked, both the firmware and campaign may return early and skip the config-ID write. No PMBus store command appears in the normal campaign, but the exact persistence of vendor register `0x46` is not established by the source.

Collect Pico's small baseline only after isolation:

```sh
sudo .venv/bin/python -m ga100vfi baseline \
  --bdf 0000:01:00.0 > baseline-01.json
```

This captures only GPC status/defect, FBP status/defect and FBPA defect. It does not read the full physical array and the campaign does not load it for a shadow diff.

The documented `attempt` subcommand is broken at this revision: it accesses `args.fast` and `args.hold_ms`, which its parser does not define. `attempt --no-unlock` is also semantically misleading because that path never performs the intended unlock in either case. For a classified single shot, use the working campaign path:

```sh
sudo .venv/bin/python -m ga100vfi campaign \
  --bdf 0000:01:00.0 --port /dev/serial/by-id/REPLACE_ME \
  --budget 1 --v-dip 354 --t-dip -60 --v-restore 750 \
  --pulses 3 --pw 198 --gap 150 --delay 117 \
  --log goldilocks-01.jsonl \
  > shot-01.json 2> shot-01.stderr
```

These are one author's starting values, not a qualified limit for every card. `campaign` prepares the VRM, applies the timed sequence, waits for PCI config, maps BAR0, performs five checks and tries to return VRM control in a `finally` path. Its JSONL records successful profiles, so preserve stdout and stderr as well or failed attempts disappear from the record.

Do not use `--no-revert`. Confirm hand-back independently; the host ignores returned revert text, and firmware's revert success does not cover every VRM write.

The recovery implementation is weaker than a watchdog-backed guarantee. Core 1 feeds the watchdog independently, so a hung control core can leave the process alive without restoring the rail. Firmware startup does not automatically restore the VRM. `writes_failed` counts timed-table writes but omits unlock, fast-profile and later hand-back operations; the revert result also ignores the `VOUT_MIN` write when deciding success. Maintain an independent rail observation and controlled power-removal path.

---

## 7. Timing model and tuning method

### 7.1 What the parameters mean

Time zero is the firmware's **requested PEX_RST release**, not USB arrival, PCI enumeration or the measured rail edge.

| Parameter | Actual role |
|---|---|
| `--v-dip` | Requested voltage in mV, quantized by `round(mV / 6.25)`; 354 and 358 both request code 57, nominally 356.25 mV |
| `--t-dip` | Nominal dip placement relative to reset release; negative values begin before release |
| `--v-restore` | Voltage requested between dips; not the final stock rail |
| `--pulses` | Number of lows, clamped 1–16 |
| `--pw` | Command low interval in microseconds; explicit positive value is easier to reconstruct |
| `--gap` | Command high interval between lows |
| `--delay` | Subtracted from low/high command edges to compensate response latency; increasing it moves commands earlier |
| `--t-restore` | Only helps derive `pw` when `pw <= 0`; it does not move explicit-width edges |
| `--t-revert` | Lower bound on post-train restore placement; not the later 500 ms PWM-VID hand-back |
| `--restore-wait` | Host wait for PCI config return; cannot move the electrical pulse |
| fast profile | Six hard-coded transient settings, later replaced with six hard-coded “stock” settings—not a measured save/restore |
| `hold_ms` | Optional SCL-low hold; campaign uses zero; nonzero can wedge boot |

Each PMBus transaction has a minimum scheduled interval of about 36 µs at the configured 1 MHz bus. A NACK/stall and the regulator's physical response shift actual voltage edges. Measure NVVDD and reset together.

### 7.2 Reconstructed published timeline

For `t_dip=-60`, `delay=117`, `pw=198`, `gap=150`, `pulses=3`:

| Requested time relative to reset release | Action |
|---:|---|
| -1300 µs | Write register `0x1f = 0x20`; upstream prose confusingly makes `0x20` look like the register |
| -1200 µs | Write `E1 = 0xc2fa`, enter PMBus voltage control |
| -1000 µs | Assert reset low and request nominal 600 mV |
| -177 µs | Dip 1 command |
| 0 µs | Release reset to high impedance |
| +21 µs | Restore 1 command |
| +171 µs | Dip 2 |
| +369 µs | Restore 2 |
| +519 µs | Dip 3 |
| +717 µs | Restore 3 |
| +877 µs | Request stock code `0x7e` (nominal 787.5 mV in this conversion) |
| +927 µs | Restore minimum setting to `0x30` |
| +500867 µs | Automatic PWM-VID hand-back only if firmware `revert=1`; campaign instead calls `w` at exit |

These are command start times derived from source, not measured rail transitions.

### 7.3 Tuning protocol

Use a trial ledger with at least: card ID, boot/session ID, temperature, requested and encoded voltage, all timing values, reset/NVVDD trace reference, serial status, PMBus failures, PCI return time, five classifier readings, wider gate snapshot and recovery action.

Tune in this order:

1. **Transport first.** Establish consistent reset assertion/release, VRM acknowledgements, safe rail restoration and PCI return with one bounded shot.
2. **Re-establish a known start before every shot.** Classification writes `EN_SW_OVERRIDE`, and a failed glitch can leave unexplained state. Do not launch another shot until independent measurement confirms rail hand-back and the card is back in a documented cold/normal session. Never continue a sweep from an unexplained prior state.
3. **Hold timing fixed; probe one voltage code.** Repeat a small number of independent observations at the published timing. Do not count 354 and 358 mV as different if both encode to 57.
4. **Move voltage conservatively.** With healthy transport, DSOV still 1 is consistent with an under-glitch in the model. DSOV 0 plus either non-good `CRC_STATUS` half is consistent with too much disruption. Neither label proves a unique physical cause.
5. **Diagnose link loss.** A lost link may be an over-glitch, wrong reset state, VRM error, BAR/config issue or damaged boot state. Stop the automated loop until the cause is understood.
6. **Change one timing dimension only after a measured voltage search fails.** First shift train placement with either `t_dip` or `delay`; then change pulse width; then gap. Changing `t_dip` and `delay` in compensating directions can create the same first edge and is not an independent experiment.
7. **Stop on the first complete candidate.** Extra sweeps can destroy the state you needed to capture.

Adaptive mode changes only voltage. It does not learn placement, width, gap or pulse count. Its “lost link = over” and DSOV/CRC-status classifications are model assumptions; its large success table is simulated. If used at all, bound it narrowly only after manual measurements:

```sh
sudo .venv/bin/python -m ga100vfi campaign \
  --bdf 0000:01:00.0 --port /dev/serial/by-id/REPLACE_ME \
  --adaptive --min-v 350 --max-v 375 --budget 20 \
  --log goldilocks-01.jsonl \
  > campaign-01.json 2> campaign-01.stderr
```

The range and budget above are an example of bounding the experiment, not a safe specification.

---

## 8. What a Pico “success” does and does not prove

Pico's classifier requires:

| Check | BAR0 offset | Candidate expectation | Limitation |
|---|---:|---:|---|
| DSOV status | `0x00820084` | `0` | This is not `EN_SW_OVERRIDE` and does not prove programming enable |
| selected FPF readability | `0x00824314` | not `0xffffffff` | One readable word does not validate the physical image |
| software override write/read | `0x00820040` | `1` | Classifier itself writes this and leaves it enabled |
| FUSEOPT PLM | `0x008200fc` | `0xffffffff` | Other controller/write-data PLMs are not checked |
| CRC status | `0x00820070` | `0x55` | Packed parsed results, not the image's CRC value; does not prove payload or program timing correctness |

`0x55` needs precise wording. GA100 defines `CRC_STATUS` as two three-bit parsed-result fields, H0 and H1. Value 5 in each field means “CRC present, no errors”; the combined register therefore reads `0x55`. It is a dual status code, not a checksum to recalculate or compare with the fuse payload.

`baseline` and `classify` are not completely passive: BAR restoration can rewrite PCI config, and classify writes `EN_SW_OVERRIDE=1` even if earlier checks fail. Never use them while a driver owns the card.

A candidate must then be expanded into this matrix:

| Observation | Known register | Required handling before any program design |
|---|---:|---|
| FUSECTRL | `0x00820000` | State `[20:16]` must be 4 and command `[1:0]` clear; sample twice; exact `0xe0040000` is a specimen policy, not a universal encoding |
| FUSEADDR | `0x00820004` | Preserve/restore or explicitly account for controller address mutations |
| FUSERDATA | `0x00820008` | Read result only under a validated controller sequence |
| FUSEWDATA | `0x0082000c` | Never touch during capture |
| EN_SW_OVERRIDE | `0x00820040` | Must be explicitly known; distinguish a classifier-induced value |
| DEBUGCTRL / RWL | `0x00820060` | `NV_FUSE_DEBUGCTRL` must be understood and stable; unexpected RWL is a stop condition |
| CRC_STATUS | `0x00820070` | Decode H0/H1 separately; each must be 5, twice, with no intervening reset |
| EFP status | `0x00820078` | If zero, stop; no universal public next step is established |
| DFP status | `0x0082007c` | Must not indicate a programming prohibition; exact state belongs in eligibility model |
| BYPASS_FUSES status | `0x00820080` | Capture; do not infer it from EFP/DFP |
| DSOV status | `0x00820084` | Expected zero in candidate state |
| FUSEWDATA PLM | `0x008200f4` | Must be open for the intended access; do not infer from FUSEOPT PLM |
| FUSECTRL PLM | `0x008200f8` | Independently verify |
| FUSEOPT PLM | `0x008200fc` | Expected open observation used by Pico |
| secure WDATA option | `0x0082048c` | Volatile shadow semantics and readback must be understood |
| SBFE | `0x00821108` | Must match the validated path and physical aliases; do not toggle speculatively |
| ring/global status | `0x00120060` | Capture for controller-analysis consistency |

Kate's current library deliberately reports `ff_burn_eligibility: Unproven`, even when its direct register indicators are favorable. That is the correct epistemic state.

The full GA100 header also places a dense security/gate word in conventional primary row 0 and redundant row 1. Capture both raw rows and the corresponding effective options:

| Row-0/1 bit(s) | Named function |
|---:|---|
| 0 | enable fuse program (EFP) |
| 1 | disable fuse program (DFP) |
| 2 | bypass fuses |
| 3 | bypass-fuses control |
| 4 | JTAG direct-access disable |
| 5 | disable software override (DSOV) |
| 6 | debug-feature software-override enable |
| 7 | IST debug enable |
| 10:8 | privilege-key access disable |
| 11 | secure PRI-source isolation |
| 12 | privilege security enable |
| 30 | secured-burn feature enable (SBFE) |

No single one of these is “write permission.” Their primary/redundant sense rule, RIR repairs, effective status, PLMs and the won VFI latch must be reconciled together.

### Candidate-state branch

```text
Pico says goldilocks
  |
  +-- CRC_STATUS H0/H1 is not 5, controller not idle, debug unexpected, or reads unstable
  |      -> stop; preserve logs; restore/power down safely; no controller experiments
  |
  +-- DSOV != 0
  |      -> not the desired candidate; tune only after transport diagnosis
  |
  +-- EFP == 0
  |      -> stop and preserve. Do not blindly issue SENSE from an older recipe
  |
  +-- EFP == 1, DFP/SBFE/PLMs/security aliases consistent and repeatable
         -> candidate for a separately reviewed volatile WDATA-gate transition,
            followed by two complete captures; still not permission to PROGRAM
```

The CMPGlitch one-card report started with EFP=1 and a restricted WDATA PLM (`0xffffff8f`), then used software override plus the secure-WDATA shadow to obtain an open WDATA mask. Older Kate-state narratives had EFP=0 and re-sensed. These are different states, so the plan must branch on measurement.

The archive's `open_wdata_plm.py` only warns if DSOV is wrong and does not enforce `EN_SW_OVERRIDE=1`; its mutation form must not be used unmodified. Its read-only mode can be used as source-guided observation after review, but even “read-only” opens writable BAR mappings and may perform controller/config operations.

---
## 9. Preserve the candidate before doing anything irreversible

Immediately after a complete candidate:

1. Stop the campaign. Do not seek a “better” candidate.
2. Do not reset, rebind a driver, rescan the PCI bus or run the old sweep harness.
3. Confirm the rail is at a safe normal value/control mode using independent observation, not only the firmware's `OK` text.
4. Save `v`/`z` serial output, stdout, stderr, JSONL, exact command, Pico UF2 hash, temperature and scope trace.
5. Read the wider state twice. Any mismatch, timeout or transport/MMIO sentinel pattern makes the capture incomplete; a stable row-specific `0xffffffff` in the physical array is a legitimate invalidated record.
6. Collect two complete 512-row images in the same preserved session, with exact read errors and state before/after.
7. Hash and make the capture directory immutable/read-only. Work on copies.

The local `ffdump.zip` is the best starting point in this workspace for a conservative acquisition tool because its code:

- accepts an explicit BDF;
- insists on driver-unbound `20c2`;
- checks a controller-idle model and RWL;
- performs two matching 512-row reads;
- issues only address and read commands, not WDATA/PROGRAM/SENSE;
- uses a fixed-width volatile C MMIO helper;
- refuses to overwrite output;
- restores PCI memory-decoding/power-policy state before publishing output.

It is still not proof of an authoritative image. It reads option/status words once, has an incomplete gate/alias set, rejects a changed `2080` identity, and cannot prove that a glitched latch is the factory value. Its README references tests and `REFERENCE-AUDIT.md` that are absent from the three-file ZIP. Treat it as source to finish and review, not a pre-certified utility.

The CMPGlitch `tools/ff_dump.py` is weaker: it warns but continues on non-idle/CRC-invalid states, continues after row timeouts, can publish incomplete data and does not require two passes. Do not use its output directly as burn authority.

### Capture-state separation

Do not merge these into one JSON object and call them “the fuses”:

| State | Why retain separately |
|---|---|
| clean cold-boot baseline | Best evidence for original physical defects and ordinary replay |
| post-glitch candidate | Shows which gates/latches the VFI changed |
| post-volatile-WDATA-opening | Shows the intended access transition and every collateral change |
| post-shadow test | Shows whether proposed effective fields can be validated reversibly |
| immediate post-program | Shows raw physical result and partial-write behavior |
| clean cold boot after program | Shows real sense/replay and boot compatibility |

Every capture needs its own boot/session ID. A pair of equal captures proves repeatability of that state, not necessarily that the state represents original factory OTP.

---

## 10. GA100 fuse architecture reconstructed from the available evidence

### 10.1 Four coordinate systems

Never mix these:

1. **Physical row/bit:** controller address 0–511 and bit 0–31.
2. **FF chain/bit:** logical destination reconstructed from records.
3. **Option-alias MMIO bit:** a feature's field in a 32-bit BAR0 register.
4. **CTRL_OPT/STATUS_OPT/runtime state:** the effective value after replay and overrides.

The Gen4 gate illustrates the trap: logical **chain 2, block 47, bit 3** corresponds to MMIO **MAGIC_BITS_D bit 25** at `0x00820520`. Bit 3 is not the MMIO field. Upstream ffcalc incorrectly uses several FF coordinates as if they were MMIO bits.

### 10.2 FF record encoding, replay and invalidation

The completed `private recovered source (location withheld)` extraction contains NVIDIA's GA100-era `private recovered source`, not just generated register headers. It confirms that an ordinary FF record is:

```text
encoded[31:16] = data payload (16 bits)
encoded[15:6]  = destination block (10 bits)
encoded[4:0]   = destination chain (5 bits)
encoded[5]     = type: 0 for FF, 1 for IFF
```

Equivalent expression:

```text
encoded = (data << 16) | (block << 6) | chain
```

For a known destination block:

```text
new_payload = (old_payload & ~edit_mask) | (target & edit_mask)
```

For FF, chain 0 is null/blank and chain `0x1f` is invalidated. A physical word of `0xffffffff` is also an invalidated row. The decoder scans from descriptor-supplied `fuselessStart` through `fuselessEnd`, skips all-one rows, and stops FF decoding at the first non-invalidated word with bit 5 set. Everything from that boundary onward belongs to IFF. Within the FF prefix, physical order is authoritative: a later record for the same chain/block replaces the earlier 16-bit payload.

All neighboring bits must be preserved. Physically, OTP is monotonic:

```text
after_physical_row = before_physical_row | programmed_ones
```

An exact requested physical word is possible only if:

```text
(before_physical_row & ~requested_after) == 0
```

The encoder has two distinct update cases:

- if the effective record already exists and changing its 16-bit payload needs only physical 0→1 transitions, it may add those bits to that same physical row;
- if any logical payload bit must change 1→0, or a nonzero target has no prior record, it appends a new record. An absent all-zero block needs no record.

Clearing a disable bit therefore normally means appending a later *logical payload* in a new physical row; it never erases the earlier OTP bit. A later effective record can replace an earlier logical payload, but this is not rollback in the ordinary sense: it consumes one-way capacity and only works while replay order, parser state, controller access and boundary space remain valid.

The source also implements an ordered-record maintenance mode. When sorting would otherwise be violated, it can invalidate old FF records by changing their chain ID toward `0x1f`, copy the still-effective values into new sorted records, and retain the last duplicate. That operation is OTP-representable because the chain field is only driven toward ones. However, GA100's factory construction uses the generic encoder without calling `ForceOrderedFFRecords(true)`; its normal path appends. A planner for this card must decode existing chain-`0x1f` and all-one invalidation correctly, but must not invent a compaction/invalidation transaction merely to save space.

The full tree still does **not** contain the GA100 fuse-definition descriptor that supplies `fuselessStart`/`fuselessEnd`. MODS explicitly selects `ga100_f.json`; its parser takes `FuseRecordStart` and, for Ampere's merged macro, derives the end from descriptor metadata before passing both bounds to the FF/IFF encoders. Exact archive and filesystem searches found no such file or equivalent GA100 fuse-map JSON; the GA100-named JSON files are unrelated OOB/test configurations. The 9-bit `FUSEADDR`/IFF fields prove addressability through row 511, not the end of the FF region.

Therefore a universal claim that row 487 is intrinsically either FF or IFF is wrong. FF grows upward and IFF grows backward inside one descriptor-defined shared interval. In the retained 512-row image, row 487 is zero and the first live IFF command begins at 488, so row 487 is presently blank shared capacity; that does **not** prove it is safe to allocate without the missing descriptor bounds, complete replay, reserve policy and post-image collision proof. Upstream ffcalc's 486 endpoint and CMPGlitch's 487 endpoint are both unjustified as universal constants. Stop on any descriptor/image ambiguity.

#### 10.2.1 IFF records

The same extraction establishes the IFF grammar. IFF records are early-reset register patches stored at the end of the shared fuseless region. The first valid bit-5=1 row starts the IFF suffix; its order is not freely rearrangeable. The encoder allocates from `fuselessEnd` backward, invalidates mismatching obsolete rows with all ones, checks that the suffix does not collide with FF plus any reserved rows, and treats all later rows as IFF.

The GA100 `private recovered source (location withheld)` and `private recovered source` implementation define these low-five-bit opcodes:

| Opcode | Meaning | Physical rows | GA100 tool behavior |
|---:|---|---:|---|
| `0x00` | null | 1 | skipped |
| `0x1b` | poll dword | 3 | class can decode it, but the GA100 generic encoder rejects it as unsupported |
| `0x1c` | modify dword | 3 | command, AND mask, OR mask |
| `0x1d` | write dword | 2 | command, data |
| `0x1e` | set field | 1 | limited register spaces and up to six data bits |
| `0x1f` | invalid | 1 | skipped/invalidation form |

IFF dword addresses are encoded in four-byte units. `SET_FIELD` supports a bounded space selector rather than arbitrary BAR0: PMC, PBUS, PEXTDEV, PCFG0/1, PPRIV_SYS, XP3G0–3, PTRIM7, PVTRIM0, PTRIM8 and PGC6. This is enough to reject the earlier idea that bit 5 was an unknown generic “special” flag. It is not enough to construct a safe patch: the exact reset-time allowlist, target-register semantics, physical boundary and existing IFF suffix must all be decoded first.

Do not invent an IFF checksum. The base GA100 `private recovered source (location withheld)` returns unsupported, `SetSwIffFuses` explicitly leaves its CRC argument unused, and no GA100 `OPT_SECURE_IFF_CRC_CHECK` field was found. This is separate from the main macro's `CRC_STATUS` parsed-result register.

The recovered encoder is not production-safe by inspection: while matching a multi-row record near exhaustion, it can index preceding rows before its later aggregate collision check proves those rows remain above `fuselessStart`. A repaired implementation must preflight the full command length before any index or mutation.

#### 10.2.2 Software IFF is a promising but presently bounded-off lead

`private recovered source (location withheld)` exposes an internal software-IFF route. It enables `EN_SW_OVERRIDE`, obtains the real fuseless bounds from the missing descriptor, sets `IFF_RECORD.START/LAST` at `0x820050`, loads records through `FUSEADDR`/`FUSEWDATA`, toggles `IFF_SW_FUSING` at `0x820088`, waits for idle and reads every row back. It does **not** issue the normal OTP `CMD_WRITE` in this path, so the method name, redirection bit and control flow strongly indicate a volatile software image. That volatility is an inference to verify on hardware, not a license to experiment blindly.

This may eventually provide a much better reversible validation mechanism than ad-hoc late runtime overrides because IFF acts early in reset. For now it is a no-go: the internal routine requires NVIDIA-network security level in MODS; the descriptor and exact row bounds are missing; `FUSEWDATA`/PLM access is sensitive; reset/application behavior on a production CMP board is unproven; and a malformed early-reset patch could strand the won glitch session or the device until a full power cycle. Its generic `VerifySwIffFusing` hook also returns success unconditionally, so API success is not independent verification even though the setter performs immediate raw readback. First reproduce it in an offline emulator and a nonpersistent, recoverable session with exact bounds and a deliberately harmless readable target.

### 10.3 Empirical FF field map

This is a logical coordinate map, not a list of free physical rows:

| Field | Chain | First bit | Width | Destination blocks | Confidence/notes |
|---|---:|---:|---:|---|---|
| FBIO_DISABLE | 1 | 83 | 24 | 5–6 | Public calculators and one-card archive agree |
| FBPA_DISABLE | 1 | 107 | 24 | 6–8 | Overlaps FBIO's block 6 |
| GPC_DISABLE | 1 | 131 | 8 | 8 | Shares block 8 with FBPA |
| TPC_GPC0_DISABLE | 1 | 187 | 8 | 11–12 | Per-GPC eight-bit mask |
| TPC_GPC1_DISABLE | 1 | 195 | 8 | 12 | |
| TPC_GPC2_DISABLE | 1 | 203 | 8 | 12–13 | |
| TPC_GPC3_DISABLE | 1 | 211 | 8 | 13 | |
| TPC_GPC4_DISABLE | 1 | 219 | 8 | 13–14 | |
| TPC_GPC5_DISABLE | 1 | 227 | 8 | 14 | |
| TPC_GPC6_DISABLE | 1 | 235 | 8 | 14–15 | |
| TPC_GPC7_DISABLE | 1 | 243 | 8 | 15 | |
| PES_DISABLE | 1 | 251 | 24 | 15–17 | Required in the complete topology model |
| FBP_DISABLE | 1 | 307 | 12 | 19 | Shares block 19 with ROP/L2 and unknown neighbors |
| ROP_L2_DISABLE | 1 | 319 | 24 | 19–21 | Omission caused the reported first-pass boot failure |
| NVLINK_DISABLE | 1 | 368 | 3 | 23 bits 0–2 | Three IOCTRL-group disables, not three individual links; field sufficiency is unproven, while Kate's reported NVLink result also involved separate board/ROM work. Her published `NV12` topology is not itself a traffic test |
| PERLINK_DISABLE | unknown | unknown | 12 | unknown | Separate MMIO option exists; no physical FF coordinates recovered |
| SYS_PIPE_DISABLE | 1 | 372 | 8 | 23 bits 4–11 | Block 23 also contains unknown bit 3 and neighbors |
| PCIE_DEVIDA | 2 | 593 | 16 | 37–38 | Identity conversion; defer |
| PCIE_DEVIDB | 2 | 609 | 16 | 38–39 | Identity conversion; overlaps block 38 |
| Gen3 candidate A | 2 | 625 | 1 | 39 bit 1 | FF position unresolved |
| Gen3 candidate B | 2 | 633 | 1 | 39 bit 9 | FF position unresolved; do not clear both by default |
| Gen4 disable | 2 | 755 | 1 | 47 bit 3 | Maps to MAGIC_D MMIO bit 25 |
| boot Gen2/3 disable | 2 | 790 | 1 | 49 bit 6 | MMIO option bit 0 |
| boot Gen3 disable | 2 | 791 | 1 | 49 bit 7 | MMIO option bit 0 |

Block overlaps are not cosmetic. For example:

- block 19 bits 3–14 hold FBP disable;
- block 19 bit 15 begins ROP/L2 disable;
- block 19 bits 0–2 are outside FBP disable;
- block 23 bits 0–2 hold NVLink;
- block 23 bit 3 is unresolved here;
- block 23 bits 4–11 hold SYS_PIPE;
- block 23 bits 12–15 are other/unknown.

An FBP-only or NVLink-only whole-block zero can silently alter another feature.

### 10.4 Header-confirmed MMIO offsets

The selected GA100 headers extracted from `private recovered source (location withheld)` provide strong local evidence for register names and bit fields. They do not provide the empirical FF chain map.

| Register/option | BAR0 offset | Relevant fact |
|---|---:|---|
| FUSECTRL | `0x00820000` | controller/state/commands |
| FUSEADDR | `0x00820004` | controller address, not controller state |
| FUSERDATA | `0x00820008` | read data |
| FUSEWDATA | `0x0082000c` | program data |
| EN_SW_OVERRIDE | `0x00820040` | software override enable |
| IFF_RECORD | `0x00820050` | live IFF interval/control metadata: start `[8:0]`, last `[24:16]`; also repurposed for software-IFF RAM selection; not OTP or sole boundary authority |
| DEBUGCTRL | `0x00820060` | `NV_FUSE_DEBUGCTRL`; includes RWL bit |
| CRC_STATUS | `0x00820070` | H0=5 and H1=5 (“present, no errors”), packed as `0x55` |
| EFP status | `0x00820078` | enable-fuse-program status |
| DFP status | `0x0082007c` | disable-fuse-program status |
| BYPASS_FUSES status | `0x00820080` | separate bypass status |
| DSOV status | `0x00820084` | disable-software-override status |
| IFF_SW_FUSING | `0x00820088` | software-IFF load control |
| FUSEWDATA PLM | `0x008200f4` | write-data privilege mask |
| FUSECTRL PLM | `0x008200f8` | controller privilege mask |
| FUSEOPT PLM | `0x008200fc` | option privilege mask |
| SM DP speed select | `0x00820224` | one-bit conventional issue-rate selector |
| ECC_EN | `0x00820228` | conventional option alias |
| SW_SMC_DISABLE | `0x0082029c` | named software-SMC/MIG gate; semantics need A/B evidence |
| Gen3 disable | `0x00820250` | MMIO bit 0, not ffcalc's bits 1/9 |
| ROP/L2 disable | `0x008202c4` | option-alias disable mask, not STATUS_OPT |
| GPC disable | `0x00820350` | option-alias disable mask, not STATUS_OPT |
| FBP disable | `0x00820364` | option-alias disable mask, not STATUS_OPT |
| FBPA disable | `0x00820368` | option-alias disable mask, not STATUS_OPT |
| FBIO disable | `0x0082036c` | option-alias disable mask, not STATUS_OPT |
| SYS_PIPE disable | `0x008203a4` | option-alias disable mask, not STATUS_OPT |
| secure WDATA option | `0x0082048c` | conventional/shadow security option |
| PCIE_DEVIDA | `0x008204d8` | identity option |
| MAGIC_D | `0x00820520` | Gen4 disable is bit 25 |
| PCIE_DEVIDB | `0x0082056c` | identity option |
| boot Gen2/3 disable | `0x0082057c` | MMIO bit 0 |
| boot Gen3 disable | `0x00820580` | MMIO bit 0 |
| TPC disable words | `0x00820760`–`0x0082077c` | per-GPC option-alias masks, not STATUS_OPT |
| NVLink disable / defect | `0x00820684` / `0x0082068c` | separate disable and defect |
| NVLink per-link option | `0x008207f0` | distinct 12-bit link disable; FF location unknown |
| NVLink per-link control/status | `0x00820820` / `0x00820c20` | 12-bit runtime/effective views |
| PES disable / defect | `0x00820690` / `0x00820698` | separate disable and defect |
| SBFE | `0x00821108` | secured-burn-feature option |
| feature readout / issue-rate readout | `0x00823814` / `0x00823818` | effective ECC/features and SM-rate state |
| SM-rate feature overrides | `0x0082381c` / `0x00823820` | volatile throughput controls, not FF coordinates |

### 10.5 Conventional primary/redundant aliases

The recovered header defines these physical aliases. They are useful for cross-checking the credibility of clean option reads. They are **not recommended burn targets**.

| Field | Option MMIO | Primary physical row:bits | Redundant physical row:bits |
|---|---:|---|---|
| SM_SPEED_SELECT_DP | `0x00820224` | `0x6:[26]` | `0x7:[26]` |
| SM_SPEED_SELECT_DP_CONTROL | no option-register macro recovered | `0x6:[27]` | `0x7:[27]` |
| ECC_EN | `0x00820228` | `0x6:[28]` | `0x7:[28]` |
| ECC_EN_CONTROL | no option-register macro recovered | `0x6:[29]` | `0x7:[29]` |
| SW_SMC_DISABLE | `0x0082029c` | `0xe:[11]` | `0xf:[11]` |
| SW_SMC_DISABLE_CONTROL | no option-register macro recovered | `0xe:[12]` | `0xf:[12]` |
| GLOBAL_POISON_DIS | `0x0082039c` | `0x12:[8]` | `0x13:[8]` |
| GLOBAL_POISON_DIS_CONTROL | no option-register macro recovered | `0x12:[9]` | `0x13:[9]` |
| SYS_PIPE_DEFECTIVE | `0x008203ac` | `0x12:[18:11]` | `0x13:[18:11]` |
| TPC_GPC0_DEFECTIVE | `0x008205c8` | `0x1a:[15:8]` | `0x1b:[15:8]` |
| TPC_GPC1_DEFECTIVE | `0x00820508` | `0x16:[10:3]` | `0x17:[10:3]` |
| TPC_GPC2_DEFECTIVE | `0x0082050c` | `0x16:[18:11]` | `0x17:[18:11]` |
| TPC_GPC3_DEFECTIVE | `0x00820514` | `0x16:[28:21]` | `0x17:[28:21]` |
| TPC_GPC4_DEFECTIVE | `0x00820564` | `0x18:[10:3]` | `0x19:[10:3]` |
| TPC_GPC5_DEFECTIVE | `0x008205ac` | `0x18:[28:21]` | `0x19:[28:21]` |
| TPC_GPC6_DEFECTIVE | `0x00820b84` | `0x2e:[16:9]` | `0x2f:[16:9]` |
| TPC_GPC7_DEFECTIVE | `0x00820b80` | `0x2e:[8:1]` | `0x2f:[8:1]` |
| GPC_DEFECTIVE | `0x008205c4` | `0x1a:[7:0]` | `0x1b:[7:0]` |
| FBP_DEFECTIVE | `0x008205cc` | `0x1a:[27:16]` | `0x1b:[27:16]` |
| FBPA_DEFECTIVE | `0x008205d0` | `0x1a:[31:28]`, `0x1c:[19:0]` | `0x1b:[31:28]`, `0x1d:[19:0]` |
| FBIO_DEFECTIVE | `0x008205d4` | `0x1c:[31:20]`, `0x1e:[11:0]` | `0x1d:[31:20]`, `0x1f:[11:0]` |
| ROP_L2_DEFECTIVE | `0x008205e8` | `0x1e:[31:22]`, `0x20:[13:0]` | `0x1f:[31:22]`, `0x21:[13:0]` |
| NVLINK_DEFECTIVE | `0x0082068c` | `0x22:[19:17]` | `0x23:[19:17]` |
| PES_DEFECTIVE | `0x00820698` | `0x22:[31:20]`, `0x24:[11:0]` | `0x23:[31:20]`, `0x25:[11:0]` |
| SBFE | `0x00821108` | `0x0:[30]` | `0x1:[30]` |
| secure re-sense disable | `0x00821058` | `0x0:[28]` | `0x1:[28]` |
| secure WDATA write | `0x0082048c` | `0x14:[15]` | `0x15:[15]` |

Other crucial conventional aliases:

- EFP: primary row 0 bit 0, redundant row 1 bit 0;
- DSOV: primary row 0 bit 5, redundant row 1 bit 5;
- SBFE: primary row 0 bit 30, redundant row 1 bit 30.

Do not apply a guessed OR/XOR redundancy rule. Compare clean primary/redundant values, decoded option aliases, RIR contents and known sense semantics.

### 10.6 Even NVIDIA's generic conventional encoder is not sufficient here

The recovered `ColumnFuseEncoder` validates the user's concern about logical tools ignoring already-burned state. It decodes only primary aliases and carries an explicit TODO for redundant fuses. For enable/disable-style fuses it can collapse a set undo bit to logical zero, then later attempt to decide burnability using the already-collapsed logical representation. It also states an assumption that RIR can repair everything. Those shortcuts are unsuitable for a nearly full GA100 RIR macro and can hide a redundant or undo bit that blocks the requested future state.

This is not evidence that NVIDIA's production flow necessarily uses those shortcuts unchanged; it is evidence that possessing internal source does not make a path safe. The project planner must reconstruct raw primary, raw redundant, every RIR entry, undo/control fields and their exact sense precedence before proposing any conventional-fuse change. A decoded option value alone is never enough.

---

## 11. The complete memory/compute dependency target

For this project, the logical target rule is:

```text
every requested DISABLE mask must retain every bit in the corresponding DEFECTIVE mask
```

In other words, at minimum:

```text
target_disable & known_defective == known_defective
```

Missing defect data is **unknown**, never zero.

For 80 GB plus SMs, plan all of these together:

- `GPC_DISABLE`
- all eight `TPC_GPCn_DISABLE`
- `PES_DISABLE`
- `FBP_DISABLE`
- `FBPA_DISABLE`
- `FBIO_DISABLE`
- `ROP_L2_DISABLE`

The exact relationships include more than equal bit counts. Memory partitions, subpartitions, interfaces and L2/ROP paths must be mutually consistent. Compute topology must preserve defective GPC/TPC/PES relationships. A capacity formula based only on enabled FBPs is a prediction, not validation of HBM addressing.

The completed archive now supplies NVIDIA's GA100 floorsweep consistency model in `private recovered source (location withheld)`. It models maxima of 8 GPCs, 64 TPCs, 12 FBPs, 24 FBIOs, 24 ROPs, three PES per GPC, 12 NVLinks, 2 uGPUs, 8 system pipes, 18 PCEs, 10 LCEs, 5 NVDECs, 1 NVJPG and 1 OFA. The three PES groups contain TPC0–2, TPC3–5 and TPC6–7 respectively. Compute closure is bidirectional: disabling a PES disables its TPC group; disabling every TPC in a group implies that PES is disabled; and a disabled GPC, all PES disabled or all TPCs disabled closes the entire GPC/PES/TPC bundle. For memory it gives two distinct pairings:

| HBM site | Its two FBPs | L2-NoC pairing |
|---|---|---|
| A | F0, F2 | F0↔F3; F2↔F5 |
| B | F1, F4 | F1↔F4 |
| C | F3, F5 | F3↔F0; F5↔F2 |
| D | F7, F9 | F7↔F8; F9↔F10 |
| E | F6, F11 | F6↔F11 |
| F | F8, F10 | F8↔F7; F10↔F9 |

Only A, C, D and F are marked as supporting a half-HBM site (`0x7ad` FBP mask). The consistency routine propagates a defect in any FBP/FBIO/ROP-L2 member to the whole local FBP bundle, expands unsupported half-site defects to the other FBP in that HBM, and—when both uGPU domains remain active—disables each affected L2-NoC mate as well. It can also force a whole uGPU/GPC domain off for otherwise unusable memory combinations. This is the first strong local explanation for why “number of enabled FBPs × capacity” and a per-field defect-subset check are still insufficient.

This model explains one recurring reference value without making it universal: `FBP_DISABLE=0x840` is F6+F11, the two halves of HBM site E and also an L2-NoC pair. Its corresponding FBPA/FBIO and ROP/L2 bits are 12, 13, 22 and 23, or `0x00c03000`. That tuple is topology-consistent **if** a specimen's actual defects require site E off; it is not evidence that the user's cards share that defect. Never copy it without the raw per-card defect planes.

Do not port the Python file wholesale. Its loader initializes some internal “defective” memory masks from already-combined disable masks, which loses the option/defect distinction. A later recursive branch tests all 12 FBPs disabled while its comment says one HBM remains enabled in each uGPU; the condition and comment conflict. Quarantine that branch. The inherited GP10x NVLink iterator also treats the three GA100 group bits like per-link bits, contradicting the direct GA100 12-bit per-link field.

The repaired planner should port only the independently corroborated dependency rules into a small tested topology model, feed it the specimen's raw **defective**, option, control and effective-status planes separately, and compare its closure with the requested disable masks. Do not copy one reference mask: the closure changes with the actual GPC and memory defects. Also do not assume the Python model alone proves production bootability; use it as a necessary-consistency oracle and confirm the same relationships in live status/firmware behavior.

The CMPGlitch archive supplies valuable negative evidence: its author's first nine-record pass changed GPC/TPC/FBP/FBPA/FBIO but omitted PES and ROP/L2, and GSP failed to boot. A later three-record completion restored boot and reportedly produced 80 GB/128 SM with software support. Therefore do not intentionally stage an incomplete first pass unless a separately validated recovery environment and all remaining records are already available—and even then, avoiding the broken intermediate state is preferable.

The user's targets from the image should be treated as upper bounds subject to testing:

- `01:00.0`: retain the whole defective GPC and its dependent topology; predicted 112 SM.
- `41:00.0`: retain the two defective TPCs at their actual per-GPC positions; predicted 124 SM.
- `82:00.0`: independently recover its actual positions even if the count matches `41`.
- `c1:00.0`: retain its actual one defective TPC; predicted 126 SM.

Do not “test” a factory-defective unit by burning it enabled. If defect classification itself is disputed, explore only through a reversible, tightly scoped shadow experiment and error isolation—not permanent FF.

---

## 12. Feature-specific fuse analysis

### 12.1 PCIe Gen4 x16

At least three layers are involved:

1. board lane population/signal integrity—the owner already performed the x16 capacitor modification;
2. fuse/boot gates, including Gen4 and boot-generation options;
3. PHY/firmware/driver training and endpoint/root-port capability.

There is also an identity/policy side effect hidden in those boot gates. The only RM CMP predicate found, the GV100 implementation, returns true only when both `PCIE_BOOT_GEN3_DISABLE` and `PCIE_BOOT_GEN23_DISABLE` are asserted. GA100 provides both readers and no GA100 override was found, so it appears to inherit this predicate, though the generated HAL binding is absent. Clearing either may therefore make RM stop classifying the device as a CMP SKU even before device-ID conversion. Capture `isCmpSku`/driver behavior before and after any reversible override; never treat the two gates as speed-only bits.

The single-card archive reports that clearing known speed flags changed advertised capability but did not by itself establish sustained Gen4. It later cleared additional `MAGIC_D` values and used runtime/firmware training. Its die-specific observations include:

- chain 2 block 47 from `0x0051` to zero, collectively affecting MMIO MAGIC_D bits 22, 26 and 28 in addition to the known Gen4 relationship;
- chain 2 block 46 bit 13 associated with MAGIC_D bit 19.

The completed NVIDIA tree proves only `MAGIC_D[25]` as the Gen4-disable field; its generated header labels the remaining published portion reserved. It does not validate bits 19/22/26/28 as portable Gen4 controls. Those are one-card empirical hypotheses, not map entries. Clearing an entire reference block on another die can erase unrelated or reserved bits. A safe Gen4 plan needs clean A/B captures across multiple dies or a decoded map, plus a reversible runtime test before permanent inclusion.

The separate PCIe-lane disable field is only two bits, so it is not a literal 16-lane bitmap; the unit-to-bit mapping remains unresolved in this snapshot. Do not derive x8/x16—or assert that the bits select particular XP/controller instances—without that mapping. RM also checks VBIOS/registry/fuse and remote/root-port policy, and 16 GT/s requires successful equalization; zeroing the known Gen4-disable bit is necessary, not sufficient.

Validation requires `LnkSta` at 16 GT/s x16 under load on both endpoints, not just `LnkCap`/maximum or a target-speed request. NVIDIA's documentation also distinguishes current link generation/width from maximum values: [nvidia-smi reference](https://docs.nvidia.com/deploy/nvidia-smi/index.html).

### 12.2 NVLink

Logical chain 1 bits 368–370 / block 23 bits 0–2 are reported as `NVLINK_DISABLE`; the corresponding defect alias exists. The full GA100 tree clarifies the granularity: hardware defines 3 IOCTRL instances and 12 NVLinks, and the floorsweep implementation masks the low three bits of `STATUS_OPT_NVLINK` to the IOCTRL count. The option/CP/defect inputs are 3-bit fields, but `CTRL_OPT_NVLINK` and `STATUS_OPT_NVLINK` are distinct 16-bit registers. Each option fuse bit therefore controls a four-link IOCTRL group, not one link; this does not make the full effective-status register a 3-bit field.

There is also a **separate** 12-bit `OPT_PERLINK_DISABLE` at `0x8207f0`, with control at `0x820820` and status at `0x820c20`. Its physical FF location is not present in the recovered header or public calculators. Consequently, clearing chain-1 bits 368–370 is not even a complete fuse prerequisite: a trustworthy NVLink plan must capture and reconcile group disable/defect, all twelve per-link option/control/status bits, IOCTRL discovery and physical board population. If the per-link FF mapping cannot be found, permanent NVLink work stops.

The archive did not demonstrate trained links. [Kate's November 10 blog](https://blog.kate.land/posts/using-voltage-glitching-to-unlock-the-a100/) shows `NV12` topology on two modified 8-GB cards and reports that the bridge works after U11 and ROM changes; it gives no link counters, traffic or bandwidth measurement. Her separate [November 16 report](https://discord.com/channels/1518634379604136178/1534501623471145011/1571979522448957480), catalogued by the [CMP Wiki NVLink revision](https://cmp.wiki/wiki/NVLink), describes a trained link and bandwidth test without a figure or explicit card variant. The exact bypass and board procedure are not available as complete public, audited instructions. There is also an electrical warning about tying 3.3 V domains between independently powered boards. Do not infer that “NVLink core initialized” or a changed fuse means active links.

Require: correct board BOM/bridge hardware, safe shared-power design, trained link state, `nvidia-smi topo` evidence, peer-copy correctness, bandwidth attributable to NVLink and repeated reset/cold-boot behavior.

### 12.3 ECC

The header exposes `ECC_EN` at MMIO `0x00820228`, conventional primary row 6 bit 28 and redundant row 7 bit 28. It separately names `ECC_EN_CONTROL` at row 6/7 bit 29 even though this header does not emit a corresponding option-register macro. That is evidence of two physical inputs, not a recommendation to burn either. Public software can make ECC appear enabled, while actual correction behavior and all domains remain contested.

The newly available GA100 RM implementation makes the gap concrete. Its ECC queries do not rely on `ECC_EN` alone; they read domain fields in `NV_FUSE_FEATURE_READOUT` for FBPA DRAM, LTC, SM L0/L1 instruction cache, GCC L1.5, GPC MMU, GPCCS, FECS, SM register file, SM L1 data, SM L1 tag/miss-latency FIFO/pixel register file, SM CBU and HUB MMU. Some API answers are an OR over several domain bits. Thus a displayed global mode or one conventional option cannot establish that all storage arrays, scrubbing, initialization and reporting paths are active.

Capture the ECC override/readout planes as well: override registers at `0x82380c`/`0x823810`, effective readout at `0x823814`, and the second readout/override pair at `0x823828`/`0x82382c`. The exact role of conventional `ECC_EN_CONTROL` remains unresolved; do not guess it from the adjacent `ECC_EN` bit.

Before any permanent ECC change, establish:

- initialization succeeds across GSP/driver versions;
- current and pending modes are understood;
- DRAM and SRAM domains/counters are meaningful;
- correctable and uncorrectable reporting paths work;
- controlled error injection or an equivalent documented mechanism demonstrates correction, not merely a displayed bit;
- no capacity/topology interaction makes part of HBM inaccessible.

Until then, leave the conventional ECC fuse untouched.

### 12.4 MIG, SYS_PIPE, NVDEC and NVJPG

Current recovered experiments show limited MIG behavior—one large GI/CI rather than the normal A100 profile set. The full driver tree confirms that MIG is not a single fuse: RM manages SMC/MIG as runtime mode and persistent scratch state, while available partitions are constrained by physical `SYS_PIPE` and GPC floorsweeping. The GA100 floorsweep model has eight system pipes and rejects a state with system-pipe 0 disabled. Thus clearing a reported `SYS_PIPE_DISABLE` field cannot by itself create normal A100 profiles; firmware policy, GPC/engine placement, VBIOS tables and reset persistence still matter.

The header also exposes a previously omitted `OPT_SW_SMC_DISABLE` at `0x82029c`, with conventional primary/redundant aliases at row `0x0e/0x0f` bit 11 and a separate control at bit 12. No consumer beyond the header was found in this snapshot, so the exact boot-stage semantics are not established. Capture option, both raw aliases and runtime SMC scratch/mode state on CMP and known A100 references before blaming only SYS_PIPE. Do not burn either SMC bit.

SYS_PIPE has a reported FF location in block 23, but its neighboring semantics and all firmware dependencies remain incomplete. The diagnostic topology contains five NVDECs, one NVJPG and one OFA. Separate `HS_DIS_NVDEC1..4` fields also exist without a normal floorsweep consumer in this snapshot; treat them as possible high-security-mode gates, not synonyms for `OPT_NVDEC_DISABLE`. NVDEC/NVJPG/OFA have no complete validated public permanent plan. Exclude all of them from the first transaction.

NVIDIA's normal A100 documentation is useful only as a validation reference: it describes supported profiles and the fact that enabling MIG on Ampere can initiate a GPU reset. A CMP identity with patched firmware is not automatically a supported A100 configuration. See the [NVIDIA MIG guide](https://docs.nvidia.com/datacenter/tesla/mig-user-guide/latest/getting-started-with-mig.html).

### 12.5 Device-ID and A100 VBIOS conversion

The archive reports changing chain 2 blocks 37/38 and flashing a signed A100 ROM. It also reports that native A100 firmware floorswept to 124 SM, while 128 SM and full FP32 behavior still needed volatile/driver overrides. This proves that identity, VBIOS, unit enablement and throughput policy are separate.

The reviewed 80-GiB PCIe reference is byte-identified as
`A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom`, exactly 1,048,576 bytes, SHA-256
`4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`.
This is a byte identity, not a universal compatibility claim. The current XRAY
planner selects it only when the defect-preserving projection is exactly
80 GiB; 64- and 96-GiB projections stop for a separately matched signed image.
The proprietary bytes are not redistributed. A matching digest does not prove
signature validity, board compatibility, flash authorization, recovery or
safe operation.

Identity conversion also changes driver binding, recovery assumptions and BAR/platform requirements. It may leave the card unusable with the CMP ROM between stages. Do not include DEVID records in an 80 GB/SM plan. Treat conversion as a separately reviewed project after recovery hardware and a compatible ROM path are established.

The internal ID tables distinguish, among others, `20B5` A100 PCIe 80 GB, `20B2` A100 SXM4, `20F1` A100 PCIe variants, `20B0` A100 variants and `20B7` A30; `2080`–`2083` remain generic GA100/GA100GL labels in this snapshot. None of those IDs alone proves HBM capacity, NVLink hardware or enabled topology. Software DEVID override is itself fuse-gated, so identity observations must retain the override gate and effective versus physical ID separately.

### 12.6 SM issue-rate throttles are separate from SM enablement

The full RM source confirms a second dimension behind “more SMs” versus “full A100 throughput.” `FEATURE_READOUT_1` carries nine independent issue-rate selections: IMLA0–4, FMLA16, FMLA32, FFMA and DP. The first eight are three-bit codes. IMLA0–4 define codes 0–6 as full through 1/64; FMLA16, FMLA32 and FFMA define codes 0–5 as full through 1/32. DP is a separate one-bit full/reduced selector. RM can drive the feature-override pair at `0x82381c`/`0x823820`.

This corrects two recovered claims: these fields are throughput controls, not per-SM enable masks, and “all nine equal `0x5`” is structurally impossible because DP is one bit. The header exposes conventional primary/redundant physical aliases only for DP (row 6/7 bit 26, with a control at bit 27); it does not expose FF locations for the other eight fields. Therefore:

- compute-unit FF work should preserve the issue-rate state unless a separately validated volatile test changes it;
- SM count alone does not prove A100-class FP32/FP64/tensor throughput;
- no MMIO offset or observed override value should be converted into a permanent FF payload without the missing physical mapping.

### 12.7 Additional fields surfaced by the full-path pass

These are investigation targets, not an extra “unlock everything” list:

| Field/family | Direct GA100 evidence | What remains unknown |
|---|---|---|
| `FPF_SKU_CONVERSION` | 16-bit option at `0x8242ec`; direct FPF rows `0xbe/0xbf` bits 15:0 | Encoding, consumer and whether changing it is safe or useful |
| `FPF_TPC_ENABLED_COUNT0/1` | two 8-bit fields at `0x8242f0/0x8242f4`; rows `0xbe/0xbf` bits 23:16 and 31:24 | Whether they are informational, enforced, signed-policy inputs or stepping-specific |
| `FPF_OVERLOCK_INFO` | header spelling; four bits at `0x8242f8`; rows `0xc0/0xc1` bits 3:0 | No behavioral consumer or value encoding was recovered; the name does not establish an OC unlock |
| `FEATURE_FUSES_OVERRIDE_DISABLE` | option at `0x8203f0`; rows `0x12/0x13` bit 20 | Exact boot effect and whether burning it would permanently disable needed reversible testing |
| `OPENGL_EN` / control | rows `0x06/0x07` bits 18/19; Ampere diagnostic consumer reports effective state | Product policy, firmware and practical benefit on a headless CMP board |
| `NVS_EN` / `VGX_EN` | direct GA100 RM consumers plus conventional aliases | Licensing, firmware, SR-IOV/vGPU stack and platform prerequisites |
| `VP8_VP9_DISABLE` / control | rows `0x16/0x17` bits 1/2; GA100 RM says it disables both codecs | NVDEC presence, floorsweep masks, firmware and actual codec operation |
| `NVENC_THROTTLE` | option `0x820610` and GA100 RM consumer | Physical location and encoding; register order is not a fuse map |
| NVDEC/NVENC/NVJPG/OFA disables | direct option widths and defective/CP companion fields | Mostly no conventional alias or physical FF coordinate; defective is not disable |
| `HEVC_ENC_DISABLE` / `HEVC_DEC_DISABLE` | direct aliases at rows `0x2e/0x2f` bits 29/31 plus GA100 RM/media consumers | Necessary codec policy inputs, not proof that physical engines, firmware and ordinary floorsweep gates work |
| BAR1 / ReBAR | `BAR1_SIZE` exists; GA100 source says VBIOS programs resizable BAR1 and RM repairs XVE state after reset | No physical FF coordinate; primarily VBIOS/PCI-host/platform work, not a speculative fuse shortcut |
| Display/head fields | Names exist, but recovered RM config explicitly builds GA100 as `Displayless` | Functional display unlock is only a 5% hypothesis; names do not create absent display hardware/firmware |
| `DEBUG_FEATURE_SW_OVERRIDE_ENABLE` | direct rows 0/1 bit 6 | Candidate for reversible research only; GA100 CMP behavior is unconfirmed and it is not a performance fuse |
| `MCHIP_EN` and NVLIPT reset gates | direct named registers/aliases for MCHIP; reset-gate names exist | No GA100 consumer ties MCHIP to NVLink, and no physical map/sequence makes the reset gates actionable |
| Calibration/power families | GPC2CLK cap, ATE/SRAM Vmin, SPEEDO/CPM, GC6 thresholds/island, half-FBPA/LTC names exist | Characterization/reliability inputs; mostly no physical mapping and ≤5% confidence as useful unlocks |
| Row remapper and WPR/VPR | direct aliases exist | Reliability/security state to preserve; 0% performance-unlock value and explicitly excluded from feature burns |

The direct primary/redundant FPF aliases above are not the missing FF descriptor. They belong to a separately protected macro and cannot be converted into FF row coordinates. The FUB source admits row addresses `0xc0–0xdd`; SKU/TPC-count rows `0xbe/0xbf` are outside it. `FPF_OVERLOCK_INFO` co-locates with admitted rows `0xc0/0xc1`, and the primitive enforces a row range rather than an interpreted per-field mask, but that is only a source-level admission hazard—not decoded semantics, an authorized payload or a public executable path. Security, key, anti-rollback and microcode-revocation fields remain outside the feature-unlock scope.

---

## 13. Why the 10 GB RIR route is not the 8 GB VFI route

The 10 GB **DSOV/full-override route discussed here** begins with an irreversible OTP step: suitable RIR entries repair both physical DSOV copies so later volatile overrides become possible. Other narrower 10 GB software behavior should not be conflated with this route. Its sequence is conceptually:

1. read and decode all RIR entries;
2. prove two appropriate empty slots;
3. program primary and redundant DSOV repairs;
4. cold boot and verify DSOV zero;
5. enable software override while preserving every unrelated shadow;
6. reapply volatile feature changes after resets.

The current GA100 RIR tool implements a 16-bit entry as:

```text
record[0]    = enable
record[1]    = repaired data value
record[15:2] = 14-bit absolute physical fuse bit address

absolute_bit = main_row * 32 + bit
record = (absolute_bit << 2) | (data << 1) | 1
```

Eight 32-bit RIR words contain 16 halfword entries. The physical DSOV aliases are absolute bits 5 and 37; their explanatory entries are `0x0015` and `0x0095`, commonly combined as `0x00950015`. This arithmetic is **not an instruction for the user's 8 GB cards**.

The full NVIDIA tree independently confirms this GA100/TSMC7 halfword layout: two records per 32-bit row, address in `[15:2]`, repaired data in bit 1 and enable in bit 0. It gives absolute bit 584 as `0x0921` for data 0 or `0x0923` for data 1. The GA100 header identifies that target, row 18 bit 8, as the primary conventional alias of `OPT_GLOBAL_POISON_DIS`; row 19 bit 8 is the redundant alias and bits 9 are the corresponding controls. The RIR entry's function is therefore not unknown, although the complete primary/redundant/control sense rule and stepping-dependent poison behavior remain unresolved. Redirecting it discards a known poison-related repair, not an anonymous bit. Format and identity still do not establish that redirecting it is safe.

There is an important internal contradiction to resolve correctly. `private recovered source` provides an eight-row raw `private recovered source` but deliberately supplies no Ampere RIR encoder. The generic `private recovered source::CreateRirRecord` uses an older scrambled TSMC address mapping and must not be transplanted to GA100. Separate GA100 code advertises poison-RIR support and constructs the linear format directly. Even that poison example is stepping-specific: RM changes the poison/TTU feature path from GA100 subrevision P/A01P onward. Bind chip subrevision before interpreting such records.

The raw RIR accessor is not a production recipe either. It asserts `DEBUGCTRL.RWL`, writes rows directly and verifies a full eight-row target, but reports security disabled/clock zero through its interface and does not use the Ampere main-macro GPIO-19 path. Those omissions are implementation facts, not proof that production CMP RIR programming needs no other electrical or security prerequisite.

The history contains a particularly important warning. An earlier inherited Maxwell-format payload, `0x15011401`, targeted the wrong GA100 physical bits and could not be transformed into the intended records afterward because that would require clearing programmed address bits. The later implementation fixed the layout. This is a real example where a command can program and read back exactly what was requested yet still permanently affect the wrong fuses.

The [RIR issue report](https://github.com/lixiangwuxian/170hx-rir-tool/issues/1) found 15 of 16 slots already used on the studied 8 GB/`20c2`, leaving too little room for a two-entry DSOV repair. Suitable room was demonstrated on `2082` samples. It does not prove every 8 GB card has exactly 15 used slots, but it invalidates the assumption that the 10 GB route can simply be copied.

The separate `ga100-fuse-re` sample also has fifteen all-one/spent entries plus `0x0923`. Its proposed `0x0923 -> 0x8fa7` retarget is arithmetically correct for that exact physical layout: newly programmed record bits `[2,7,9,10,15]` select row 287 bit 9 and remove logical chain 2/block 39 while a later block-47 record remains effective. An independent offline enumeration reproduced all 2,048 monotonically reachable target addresses and found none that changes chain 1/block 19 on that captured die. This is not universal: physical FF placement varies, and `ga100-fuse-re` issue #1 reports another `20c2` whose block-39 record is at unreachable row 294. Never turn a logical field map into a physical RIR recipe without the target card's raw rows.

### Problems in the pinned RIR tool

At revision `03a612af5f6ebfdd8df50fe9e88cacce7c512a54`:

| Problem | Consequence |
|---|---|
| Printed usage denominator says 8 while code iterates 16 entries | Summary can mislead; keep raw words and decode independently |
| “Offline” encode opens a GPU before dispatch | Do not use it as a pure calculator |
| `--sw-enable` does not first seed all CP shadows from current options | Unknown/stale shadow contents can alter unrelated state |
| `--sw-write` may enable global override before its confirmation prompt | Cancelling does not imply no state change |
| Generic and Gen4 paths print readback but can return success without equality | Exit zero is not proof |
| Values are silently truncated | Invalid input can be transformed rather than refused |
| Final verify checks one row | No proof that untouched rows stayed unchanged |
| Reads still write controller address/read-command state | “Read only” means no OTP program, not no MMIO mutation |

The recovered internal utilities are not automatically safer. One GA100 RIR helper builds a fresh all-zero target vector, invalidates selected slots and only then asks the raw accessor to burn deltas and verify the whole image. On an already-used RIR macro, impossible 1→0 expectations may be detected only **after** new irreversible bits were programmed. This is a source-level inference, but it is enough to require a pre-burn monotonic proof for every RIR halfword and preservation of every existing bit.

The current `170hx_tips` Gen3 work was tested on `2082`, not this 8 GB VFI flow. It usefully distinguishes fuse allowance, internal GPU state and negotiated link, but does not establish 8 GB programming access.

---

## 14. Audit of `cmp170hx-ffcalc`

Examined full-history revision `ad4586840891b9a29ed840c2b373478296dd4118`. All 33 upstream tests pass. Additional synthetic tests nevertheless reproduce correctness failures that matter for OTP.

### 14.1 Coordinate confusion

`ffcalc/data/ga100-fuses.json` extracts:

- Gen3 from MMIO bits 1 and 9;
- Gen4 from MMIO bit 3;
- boot generation flags from MMIO bits 6 and 7.

Those are inferred FF positions, not the option-alias fields. The recovered GA100 header defines:

- Gen3 disable at MMIO bit 0;
- Gen4 disable at MAGIC_D bit 25;
- both boot-disable aliases at MMIO bit 0.

A synthetic snapshot with every true MMIO disable asserted decodes all of them as zero in ffcalc. This can falsely report PCIe readiness and derive wrong targets.

### 14.2 A known-defective target is only a warning

With `FBP_DEFECTIVE=0x840`, target `fbp_disable=0` still produces a plan. The simulator returns no errors and the analyzer advertises a larger capacity with only a warning. A programming planner must reject such a target by default. A warning that can be ignored is not an OTP safety invariant.

### 14.3 Programming eligibility is absent

Synthetic state with SBFE=1, DSOV=1, EFP=0, DFP=1 and CRC=0 still yields a plan. This is acceptable only if output is unmistakably “logical payload hypothesis”; it cannot be called verified or burn-ready.

### 14.4 Physical replay order is not simulated

If row 300 already contains a record for block 19 and an imported plan puts a new record in the earlier blank row 299, the logical planner applies the plan-list value last and reports it effective. Real physical-order replay reaches row 300 afterward, so the old value wins. The generated path usually appends, but the simulator's acceptance of imported/changed plans is not evidence of actual effect.

### 14.5 Other material gaps

- Absent logical blocks default to zero, even though a nonzero base/default may exist.
- STATUS/override-derived targets are not fully reconciled to raw FF replay.
- Option, defect, copy/control and effective-status planes are not modeled as distinct inputs.
- FF row extent is hard-coded; the now-confirmed all-one/chain-`0x1f` invalidation, first-IFF boundary and multi-row IFF grammar are not modeled.
- Completeness checks membership, not authentic double capture; an all-zero supplied range can satisfy it.
- Most experimental fields are burnable by default, including ambiguous Gen3/NVLink/SYS_PIPE.
- Memory is estimated from FBP count alone without HBM/L2-NoC closure; SM count omits GPC/TPC/PES closure.
- Its 64-bit “fingerprint” hashes only defect values/SBFE and is not a unique physical identity.
- Its shell capture path can select stale dmesg records and runs around a loaded driver.

The project improved row coverage and neighboring-bit merging in its third commit, but those changes do not resolve the above failures. Keep it as an exploratory decoder, not a source of burner input.

---

## 15. Audit of local `ffplan.py3`, `ffdump.zip` and `170hx_sweep.py`

### 15.1 `ffplan.py3`

This local planner is more conservative than upstream ffcalc:

- requires two equal full 512-row images for complete planning;
- requires packed CRC status `0x55` (both parsed halves good);
- reconciles selected live fields to replay;
- requires defects to be subsets of disables;
- refuses edited blocks without explicit originals;
- binds output to input/map digests;
- replays the modified physical image in row order;
- excludes unresolved Gen3;
- reserves 16 rows as a software policy;
- explicitly reports programming eligibility false.

It is still not a burner or a complete model. It infers an FF/IFF boundary from bit 5 and deliberately refuses all-one or chain-`0x1f` records rather than implementing the now-confirmed invalidation semantics. It also does not decode the multi-row IFF suffix, obtain authoritative descriptor bounds, reconstruct conventional/RIR security state, calculate controller integrity state or model partial programming. It omits several requested features and uses a schema incompatible with the local collector and upstream ffcalc. Its refusal behavior is safer than guessing, but it means a real image containing legitimate invalidation cannot be planned. Do not fabricate a second capture or missing identity while converting schemas.

### 15.2 `ff_message1.txt` and `ff_message2.txt`

`ff_message1.txt` is a two-pass option/status collector, not a fuse calculator. It contains no raw 512-row dump and only one of the needed defect families. `ff_message2.txt` contains observations for `0000:11:00.0` and `0000:e1:00.0`, with 40 GB/RIR-style state; they are not source data for the four screenshot cards.

### 15.3 `170hx_sweep.py`

Do not run it unmodified after winning a glitch:

- its FLR code accesses PCIe capability `+0x0a`, Device Status, rather than setting Initiate FLR in Device Control at `+0x08`;
- a real reset would destroy the won volatile state, while a failed reset invalidates its isolation assumptions;
- it defaults around `2081/2082` and 10 GB/40–48 GB geometry;
- it omits TPC masks from verification;
- standalone FBPA tests do not coordinate FBIO/L2;
- its Torch fallback overflows without a reference comparison and tests only a small memory fraction;
- BDF normalization can select the wrong GPU;
- its memory-total query is not target-scoped on a multi-GPU host;
- its mapping/restoration behavior is not proof of a clean state.

It is a useful collection of experimental ideas, not a preservation-critical harness.

### 15.4 `ff_message3.txt`: valid caution, invalid recovery proposal

The user-supplied [`ff_message3.txt`](ff_message3.txt) is 2,187 bytes, SHA-256
`7ca85220d8de760b06d53de7d2c8e19d35fd7c5be4d6e2eda7ca6ecaf2d91833`. It has no author, URL,
date, message ID, card identity or attached capture, and exact-phrase searches did not locate an
attributable source. It is a warning narrative, not independent corroboration. The complete
claim-by-claim disposition is
[`research-evidence/ff-message3-audit-2026-11-17.md`](research-evidence/ff-message3-audit-2026-11-17.md).

Three general cautions in it are independently correct: the first valid physical bit-5 row starts
the IFF suffix; a logical FF correction consumes one-way physical capacity; and spare rows are
needed for correction or re-disabling a unit found bad. Its incident-specific story conflicts with
the retained evidence:

- the pre-burn `ff.json` has row 303 blank, while the documented row-303 burn is
  `0x00000401`, chain 1/block 16 with type bit 5 **clear**;
- rows 252 and 289 are chain-2 records (`0xd9ed0582` and `0x2ab01342`), not proved
  chain-1-to-31 invalidations;
- the retained pre-burn blank tail is rows 293–487, not exactly 306–487;
- the retained specimen reports no defective GPC and FBP defects 6/11, so the statement that
  GPC1 plus FBP6/11 were defective appears to mix specimens or sessions;
- the documented completed image consumes rows 293–312 and leaves 313–487 blank.

These conflicts do not prove that a later, unretained destructive experiment never happened. They
prove that the message cannot be merged into the archived specimen history without a separately
identified post-event 512-row image.

Most importantly, its proposed repair—write `IFF_RECORD.START=488` and then place FF records in
rows 306–487—is rejected. `NV_FUSE_IFF_RECORD.START/LAST` at `0x820050` can report a live physical
execution interval and is also overwritten to select the volatile software-IFF RAM window used with
`EN_SW_OVERRIDE` and `IFF_SW_FUSING`; the hardware-fusing setup clears that live window/control
state. It is not the OTP row array and cannot erase or reclassify a physical word whose bit 5 is set.
On the next physical replay, such a word still terminates the FF prefix, and nominal FF words after
it are not reclaimed by changing the live pointer.

**Hard rule:** if two complete captures show an unexpectedly early valid bit-5 row, freeze that
specimen. Do not place a nominal FF record at or after the row, do not treat accepted
`IFF_RECORD.START/LAST` writes as recovered physical space, and do not try an invalidation or
`STATUS_OPT` write without raw before/after evidence and an independently verified full replay.
GA100 headers mark the relevant `STATUS_OPT` views read-only. A physical invalidation of an
offending row is only a structural forensic hypothesis; safety and recoverability for this alleged
state are 0% established.

---

## 16. The CMPGlitch 2026-11-15 archive: what it adds and why its tools are not safe as-is

The [CMPGlitch archive page](https://cmp.wiki/wiki/CMPGlitch_fuse_research_archive) publishes a 3,462,656-byte ZIP with SHA-256:

```text
2ab2e92effeca688acf59cfc04ae587cf3d01f16795d50fcbdbeade13e4a5e76
```

The local copy matches and contains 343 retained members. The wiki states that the documents/scripts are LLM-generated and tested on one card, and that its publication review checked archive integrity/privacy—not program behavior or hardware results. The included owner's experiment used a separate RP2040 PWMVID rig whose firmware is not in the bundle. It does not prove that Pico obtains the identical post-glitch state.

The report identifies one 8 GB Hynix card, initially 70 SM, and claims 80 GB, Gen4 x16 and up to 128 SM after hardware work and permanent changes. It distinguishes 124 SM under A100 firmware from 128 with an additional override, says full FP32 still needs a driver patch, and leaves ECC and real NVLink bring-up untested. This is important single-card evidence—not a general map.

### 16.1 Useful new evidence

- a pre-burn dump and register snapshot;
- actual FF records and a post-burn history;
- a confirmed dependency failure when PES/ROP were initially omitted;
- a volatile route that opens the WDATA privilege after a favorable candidate;
- an empirical Gen4 path and its remaining firmware/PHY needs;
- evidence that A100 identity conversion is separate from full unit/throughput behavior.

### 16.2 Calculator failures reproduced offline

`tools/ff_derive.py` uses `defects.get(name, 0)`. With the bundled FF input and an empty defect dictionary, it emits nine records that enable all unknown defect families and reports `verified=True`. This is the worst possible default for factory defects.

It can also allocate holes before newer records, and its verification does not establish physical row order. If blanks run out, a row may become `None` while logical verification still succeeds. Other scripts hard-code the author's PES/ROP targets, default NVLink defects to zero and clear both unresolved Gen3 candidates.

### 16.3 Burner failures reproduced offline

`ff_burn.py` checks several useful observations and requires explicit confirmation, but:

- it accepts arbitrary raw encoded words rather than a bound, signed/hashed plan;
- it ignores `verified`, old/new data, chain/block consistency, capture hashes, UUID and defect masks;
- it permits any row in a fixed 222–487 range without resolving the die-specific boundary;
- input outside 32 bits is silently masked by the BAR writer;
- after detecting busy controller, bad CRC status or RWL=1, `check_prereqs` still issues controller/address/CMD_READ mutations;
- checks occur before an unbounded human prompt and are not repeated immediately before PROGRAM;
- an unexpected later RWL is cleared and programming continues rather than aborting;
- it does not require driver absence, exclusive ownership, DFP, EN_SW_OVERRIDE, full PLMs, physical locks, append frontier or full replay;
- it never establishes the fuse-enable condition used by NVIDIA's GA100 MODS path, which asserts GPU GPIO 19 before `CMD_WRITE`;
- post-write raw equality proves only the selected row's readback, not the logical effect, CRC, cold boot, untouched rows or function.

A fake in-memory test with controller busy, CRC-status register zero and RWL set confirmed that the checker still wrote controller state/address/read command. Its message “No write performed” means no PROGRAM command, not no MMIO mutation.

The archive's suggested “no-op zero-risk mechanism test” is neither zero-risk nor a no-op physically. It consumes irreversible capacity, depends on the old block value being complete/current and does not prove a later different record will program safely.

### 16.4 Other tool-specific hazards

| Tool | Hazard |
|---|---|
| `ff_derive_pes.py` | Hard-codes PES=0 and ROP=`0xc03000` from the author's die |
| `ff_derive_nvlink.py` | Missing defect defaults zero; arbitrary starting row; stale input risk |
| `ff_derive_pcie.py` | Clears both unresolved Gen3 candidates and assumes zero defaults |
| `ff_dump.py` | Warns/continues on invalid state and timeouts; no two-pass requirement |
| `ff_magic_derive.py` | Skips read failures, selects first hole even before latest record, permits whole undocumented block clearing |
| `ff_restore.py` | Restores only its narrow first-pass model; cannot reverse OTP or all six reported passes |
| `open_wdata_plm.py` | Warns on DSOV mismatch but still writes; does not require override already enabled |

Use the archive to reconstruct hypotheses and compare a known working history. Do not copy its card's rows, payloads, block-wide MAGIC values or defect targets.

### 16.5 What NVIDIA's two internal programming paths add

The completed extraction contains two different GA100 programming contexts. Neither is a drop-in tool for this card, but together they show why a bare BAR0 `ADDR/WDATA/CMD_WRITE` sequence is not an adequate electrical specification.

The diagnostic/MODS `private recovered source (location withheld)` path:

1. requires an internal NVIDIA-network unlock level;
2. disables software override and clears IFF start/last state;
3. clears `FUSECTRL` and checks privilege security;
4. compares a cached full 512-row image with the requested full image and programs only `requested & ~cached` bits;
5. raises GPU GPIO **19** before the first write, then performs `FUSEADDR`, `FUSEWDATA`, `CMD_WRITE` and idle polling for each changed row;
6. lowers GPIO 19 and verifies the entire expected 512-row image.

This source does **not** make the public workflow turnkey. Its `IsFusePrivSecurityEnabled` predicate checks only `PRIV_SEC_EN` plus an L0 write lock on WDATA or FUSECTRL; it does not prove the full EFP/DFP/bypass/DSOV/SBFE/secure-clock graph. The generic `LowerFuseSecurity()` it calls only warns that lowering is not implemented and returns success. More importantly, “GPIO 19” is a GPU-internal GPIO index, not permission to attach or drive Pico GPIO 19. Its board routing, polarity, voltage and relationship to any programming-supply condition on CMP 170HX are unresolved. Directly copying that number could damage the board or fail silently.

The loop also has no obvious scope guard around GPIO assertion. A polling error after GPIO 19 goes high can take an early `CHECK_RC` exit before the normal low operation. A repaired backend needs an unconditional, independently verified cleanup path; internal source is evidence, not a safety-certified implementation.

The header initializes an internal program width of `0xfb` ticks, and the Ampere accessor documents a 50 MHz/20 ns fuse clock; their product is about 5.02 µs. That is evidence about the controller's OTP programming pulse, **not** the Pico boot-event voltage-glitch width or placement. Do not use it to tune VFI.

The high-security Fuse Utility Binary (FUB) addendum documents FPF spare-fuse use and the primitive limits row addresses to `0xc0–0xdd`, not arbitrary FF rows. That is a row-only range, not a per-bit allowlist; `FPF_OVERLOCK_INFO` co-locates in `0xc0/0xc1`, so the source is not permission to change every admitted bit. The common control flow contains NVVDD-check and 1.8 V VQPS enable/wait/disable hooks, but the architecture HAL table maps all three to `FUB_OK` stubs for Ampere-and-later; the concrete voltage-shift implementation is Turing-only. Do **not** cite those common calls as proof that GA100 needs, exposes or internally switches 1.8 V VQPS. What GA100 FUB does provide is real PLM protection, address range enforcement, write/poll, re-sense, verification and register cleanup. `ga100gpu.cpp` also marks GA100 as supporting FPF through FUB and names both `fub_ga100.bin` and `frb_ga100.bin`.

An internal JavaScript front end separately says its FPF/FUB operation expects NVVDD in an 800–880 mV range. That is a wrapper precondition for the secure FPF utility, not the Pico boot glitch voltage and not proof of the analog requirement for direct FF writes; the GA100 HAL voltage-check hook is still a stub.

FUB therefore cannot simply be repurposed for FF row 222+, and it does not resolve what GPU GPIO 19 electrically controls on this board. The reported one-card CMPGlitch success used a separate RP2040 PWMVID setup whose firmware is absent, so it also does not close that gap.

**New hard stop:** no permanent FF command until the actual CMP board's fuse-enable/programming condition is identified from GA100/CMP-specific schematic-level evidence or non-destructive measurements, its expected timing and voltage behavior are bounded, and a programmer asserts and verifies it with fail-safe cleanup. Do not substitute a guessed VQPS requirement, external wire or GPIO operation.

### 16.6 Original xPatrik-attributed ZIP versus the hosted publication copy

The newly supplied root [`CMPGlitch.zip`](CMPGlitch.zip) is not byte-identical to the retained
hosted ZIP, but its identity is no longer ambiguous. It is 3,560,291 bytes with SHA-256
`e395005c6f163ff858d5902b4ce8025ce80b58dc8994f5d3826608f7eced21f5`; those exact size/hash
values were recorded in the hosted copy's `CMPWIKI_NOTE.txt` and retained archive-page HTML as
the original supplied by `@._.patrik`. This establishes archive identity at 100%. Human authorship
remains publication/Discord attribution, not cryptographic authentication: the original ZIP has no
signature, author field or archive comment. The full comparison is
[`research-evidence/cmpglitch-xpatrik-comparison-2026-11-17.md`](research-evidence/cmpglitch-xpatrik-comparison-2026-11-17.md).

The original has 462 ZIP entries: 364 regular files and 98 explicit directories. The hosted copy
has 343 regular files. A path-and-content comparison found 340 shared regular paths:

- 335 are byte-identical;
- four PNGs differ only in ancillary encoding/metadata and have identical decoded pixels;
- the remaining shared difference is the documented replacement of an all-zero UUID placeholder
  with `[redacted]00`;
- the original has 24 files deliberately omitted from publication: 16 from an older
  `ga100-fuse-re` snapshot, four `gpcprobe` files and four ST startup/system sources;
- the publication copy adds a GPL license copy plus its note and hash manifest.

The 16 restored `ga100-fuse-re` files correspond to older commit
`7a101722bfd8ebe0672026362162ff9e1c5ae2d3` after line-ending normalization and do not supersede
the separately audited current commit. The four `gpcprobe` files match upstream commit
`048c8f21d6c077f27066101a67a1e5ecb2da1df8` after normalization, but their prose/table is not an
authoritative GA100 map. Direct headers disprove at least five concrete claims:
`OPT_PCIE_LANE_DISABLE` at `0x820394` and `CTRL_OPT_PCIE_LANE` at `0x82082c` are two-bit fields,
not 16-lane bitmaps; `0x820580` is `OPT_PCIE_BOOT_GEN3_DISABLE`, while
`OPT_DISABLE_GEN3_SPEED` is `0x820250`; `CTRL_OPT_PERLINK` at `0x820820` is 12 bits, not three;
and `OPT_SPARE_FS` is 32 bits, not 16. Its kernel module performs only BAR0 reads, but concurrent
raw `ioremap` access and fixed-width interpretations still require review.

Most of the bundled `ga100vfi` tree was already present in the hosted copy. The four newly restored
vendor startup/system files do not add a programming executor. The original's own `cmp_burn.md`
again says that the successful RP2040 glitcher firmware is **not included**. Therefore the original
adds provenance and restores omitted dependencies; it does not close the per-card map,
programming-enable/electrical, ordering or verification blockers. Preserve both archives and never
silently replace one with the other.

---

## 17. Recovered repositories and deleted history: evidence quarantine

The local audit covered all relevant UTF-8 working-tree text and all unique reachable text blobs in the smaller recovered repositories. After the initial selected extraction, a second pass reconciled and searched the **archive-path-complete** 75.82 GiB `private recovered source (location withheld)` tree. That pass used broad path/extension selection and targeted GA100+fuse/floorsweep/HBM/NVLink/PCIe/ECC/MIG content searches. It does **not** claim whole-archive byte verification or a human semantic review of every unrelated source or opaque binary.

Historical trees inspected include:

- `170HX/170th-Street` and the composite `170th-Street-complete` reconstruction;
- all local refs in `170HX/cmpunlocker`;
- `170HX/research/repos/d3dx9-cmpunlocker`;
- `unlock-cmp-170hx`, `deepseek-v4-cmp170hx`, and targeted `working_ds4_speed` searches;
- the restored-file manifest and deleted documentation/blobs;
- current full-history clones of `170hx-rir-tool`, `170hx_tips` and the JRex286 gist.

Useful recovered observations include:

- a sample with FBP defect `0x840` and FBPA/FBIO/ROP-L2 defect `0xc03000`, illustrating that all of those masks can need to match on one card—never a universal target;
- the distinction between factory-defective and merely-disabled partitions;
- corrections separating NVLink module initialization from trained links;
- evidence that mismatched NVML/kernel versions invalidated some memory reports;
- one-card MIG experiments limited to a single large GI/CI;
- reset/passthrough behavior that can erase volatile geometry and confuse results.

Claims that must remain quarantined:

| Claim | Why rejected |
|---|---|
| HULK keys can unblow OTP | Authorization and physical one-way state are different; FF/RIR append records rather than erase cells |
| NVLink automatically merges two cards/memory | Devices and memory remain explicitly managed even with peer links |
| 8 GB means only two HBM stacks populated | Contradicted by later usable-capacity evidence |
| Gen4 x16 is 64 GB/s each direction | About 31.5 GB/s raw payload ceiling per direction before transaction overhead; 64 is bidirectional aggregate shorthand |
| `0x820004` is controller state | Header identifies FUSEADDR; state is a FUSECTRL field |
| Every speed-select field is the same 3-bit value | DP differs; the claim is internally inconsistent with observed data |
| PLM means invented power/program modules | Header/register context defines privilege-level mask |
| speed-select registers are per-SM enable masks | Throughput selection and GPC/TPC floorsweeping are different controls |
| a whole-block byte pattern decodes HBM capacity | Geometry and topology are not established by that extrapolation |

Some recovered PCIe branches are actively unsafe as references. One maps only `0x90000` bytes and then accesses BAR0 offset `0x820250`, well out of range. Another labels Device Status/Control fields incorrectly. Commit messages that say “verified” do not override source defects or missing hardware evidence.

The archive manifest contains 456,323 unique paths, all path-present in the extracted tree. The live tree has 26 extra local artifacts (`.DS_Store` and IDA files) and zero missing archive paths; the earlier 235 selected files all exist and byte-match. This proves archive-path completeness, not byte integrity for every one of the other 404,000-plus files. The second-pass search inventoried 10,246 relevant path candidates across 18 source/structured extensions, including 10,015 outside the first selection, then content-filtered 438 GA100-relevant files; it inventoried/searched all 73 files in the FUB subtree.

This pass validates the FF/IFF record machine, corroborates specific GA100 topology-closure rules, and adds controller programming scaffolding, RIR-format and register-alias evidence. It does not validate the quarantined floorsweep-model branches. It still does **not** provide the named empirical FF chain map or authoritative range: MODS selects `ga100_f.json`, but that descriptor is absent both from the archive manifest and the extracted tree. A generic internal comment that an Ampere RIR encoder was unsupported describes that tool's intended scope; raw GA100 RIR access and separate poison-RIR support are present elsewhere and confirm that the silicon feature exists.

### 17.1 Adversarial audit of `ga100-fuse-re`

The requested repository was cloned with full reachable history and refreshed against its remote. The audited HEAD is `74dfb1666e35d87c9460c99c8d209330700a5aee` (root tree `3a1769672a83a634493ef0e5a26a49c3ab054653`): five commits, 17 tracked files, no tags/releases/submodules and no unreachable Git objects. The complete audit is [`research-evidence/ga100-fuse-re-audit-2026-11-17.md`](research-evidence/ga100-fuse-re-audit-2026-11-17.md).

Its strongest evidence is the retained two-card 512-row/RIR JSON, the exactly matching 145-record CSV and several correct arithmetic observations. It is not a programming authority. Material defects include:

- prose and decoder code call bits `[5:0]` a six-bit chain, while GA100 source proves chain `[4:0]` plus IFF type bit 5; the sample hides the error because every selected FF record has bit 5 clear;
- the decoder is hard-coded to `<specimen-workdir>/fuse_dump_results.json` and cites five generated outputs that are absent from Git; they can be regenerated, but its top heuristic score ties a truncated alternative and is not a probability;
- `vram-sweep.md` cites an absent script and result JSON. The narrow 2,048-case result was independently reproduced, but not the author's missing artifact or provenance;
- the README links a nonexistent `fbp-append-96gb-path.md`, while the renamed file retains a stale 96-GB title and obsolete opening discussion before later corrections;
- its hardware dumper has no burn opcode or WDATA write, but is not operationally read-only: `--help` is ignored, `/dev/mem` is opened read/write, controller/debug registers are mutated, controller/address state is not fully restored, and the output JSON is overwritten;
- `0x820580` is boot-Gen3-disable, not `OPT_DISABLE_GEN3_SPEED`; the latter is `0x820250`;
- the three expanded masks are separately mapped FBIO, FBPA and ROP/L2 fields, not mysterious redundant copies;
- “Kate burned nine of ten cards” is stronger than the primary source. Kate reports that nine of ten examined specimens appeared 80-GiB-capable and visibly documents two example devices; nine separate burn/cold-cycle logs are not public;
- its old “analog evidence missing” gate is superseded by Kate's related GA100 result, but its overall per-card no-go remains correct because payload completeness, physical placement, execution and validation are separate gates.

The repository's `0x420004c1` word is 100% correct arithmetic for replacing **only** the sampled FBP-disable payload `0x852 -> 0x840`. Its certainty as a complete 80-GiB transaction is 0%: separate FBIO, FBPA and ROP/L2 records, topology closure, geometry, training and functional validation remain necessary. Its raw card data must never stand in for one of the owner's specimens.

### 17.2 What “every GA100 file” means in this pass

The pasted `find . -name '*ga100*'` transcript contains 1,052 logical records despite `wc -l` reporting 1,051 because its final line has no newline. Two records are shell prompts and the remaining 1,050 unique paths exactly match the live basename query: 1,017 files and 33 directories.

That command has a material blind spot: `-name` tests only the basename. A case-insensitive full-path query contains 1,618 paths—1,556 files and 62 directories—and exactly matches the RAR manifest. The 568 omitted paths include 539 files under GA100 directories whose generic basenames do not contain “ga100”, including core fuse headers/access maps and netlist assets. The binary and source audits therefore use the 1,618-path full-path population, not only the pasted list.

“Every file” here means complete archive/live path reconciliation, extension/magic classification and targeted format-aware scanning of every relevant class. It does not mean that every byte of 1,556 files was manually understood, or that opaque/signed/encrypted firmware was decompiled successfully. The binary report records `inventoried`, `triaged`, `disassembled` and `semantically understood` as separate states.

### 17.3 Binary, firmware and ROM disposition

The format-aware report is [`research-evidence/ga100-binary-rom-audit.md`](research-evidence/ga100-binary-rom-audit.md). Its strongest negative findings are operationally important:

- all 104 GA100-path `.rom` files are MODS simulator/emulator/FPGA resources; every one has a bounded PCIR/BIT structure and valid legacy checksum, but none advertises CMP device ID `20c1` or `20c2`. Their packaging, IDs and board assumptions make them **non-retail flash candidates** at 99% confidence;
- all 49 GA100-path `.bin` files were classified. The two fuse utilities are complete-length Falcon containers, not truncated extracts, but FUB and FRB are different programs and neither supplies the missing CMP FF descriptor;
- the recoverable GA100 FUB source documents spare-fuse use and enforces FPF row addresses `0xc0`–`0xdd`, PLM checks, write/poll, re-sense, verification and cleanup. The primitive has no per-bit allowlist, so the range also admits co-located `FPF_OVERLOCK_INFO` bits; that overlap is not decoded or authorized. Source behavior is 97% certain; binding the exact blob to that source is only 65%. A general arbitrary-FF-writer interpretation is unsupported (5%);
- three RISC-V ELFs were disassembled with LLVM. Thirty-three Falcon ELFs were triaged using the 30 available vendor-generated listings because the local LLVM does not decode machine `0xfa1c`. SEC2 exposes FPF anti-rollback/version reads, not a topology-burn API;
- generated disassembly/symbol artifacts contain no lexical SBFE, GPIO-19 or secure-WDATA hit. That lexical result is exact for the scanned files, but it is **not** semantic proof of absence: numeric/inlined/stripped/encrypted code remains possible;
- `dev` and `integ` are distinct snapshots: among 473 same-relative-path GA100 files, only 229 are byte-identical and 244 differ. A finding must name the variant; absence from one side is not extraction failure.

This audit deliberately does not claim that encrypted or proprietary firmware was fully decompiled. Two SEC2 encrypted payloads and several custom descriptors remain opaque. No binary result closes the physical FF map, per-card defect state, safe ordering, board-specific programming-enable circuit or exact VFI executor gaps. In particular, a checksum-clean simulator VBIOS is not evidence that it is signed, board-compatible or safe to flash.

### 17.4 Consensus-Protocol hardware wiki: useful July history, not November fuse authority

The requested `Consensus-Protocol/cmp170hx` wiki is pinned locally at commit
`2b7e527ab047704d09d8e43be89e42a662a515fe` (tree
`19d3d43e118f0446b90359bc89b25ccfa0439c60`). Its 13-commit history contains 55 content pages plus
the sidebar. The detailed report is
[`research-evidence/consensus-protocol-wiki-audit-2026-11-17.md`](research-evidence/consensus-protocol-wiki-audit-2026-11-17.md).

This is a high-value secondary source for the pre-VFI period, not a current permanent-fuse source.
Its methodology freezes the evidence corpus at 2026-07-28, discloses that the first two synthesis
passes were produced by language-model agents, and says the main physical fuse survey covers only
two 10-GB cards; no 8-GB card received the full survey. Partial edits through July 30 left direct
contradictions—for example, Gen2 is simultaneously described as merged and absent from `master`.

Carry forward only narrow, independently bounded observations:

- lane width and link generation are separate; the reported x16 capacitor modification uses 24
  0402 220-nF X7R parts rated at least 6.3 V, with Taiyo Yuden
  `MAASJ105SB7224KFCA01` reported working;
- the board power connector is EPS 8-pin, not PCIe 8-pin;
- BADF/context handling, BAR observations and address-sensitive no-fold memory tests are useful
  acquisition/validation lessons;
- direct GA100 headers corroborate `STATUS_OPT_FBPA=0x820c18`,
  `STATUS_OPT_FBIO=0x820c14`, `MAGIC_D[25]`, a three-bit NVLink group field and a distinct 12-bit
  per-link field.

Quarantine the wiki's raw masks, 8-GB HBM population claims, no-defect generalizations,
`DEVIDB=DEVIDA+0x40` prediction, whole-register MAGIC_D values and every burn payload inference.
Its July conclusions that fuse writing, more than 70 SMs, Gen3/4, NVLink and device-ID conversion
were closed are historically useful but superseded by later primary VFI evidence. Its ECC warning
remains directionally useful only at the feature-outcome level: a mapped conventional field
does not prove initialization, scrub or correction.

One direct correction is operationally important: the wiki calls `0x820078/0x82007c` programming
registers, while the GA100 header names them read-only enable/disable-programming **status** fields.
They are observations, not write commands. `FUSECTRL`, `FUSEADDR` and `FUSEWDATA` are the controller
interface, and even those names do not provide a safe executor.

---

## 18. Requirements for a planner and burner that could be trusted

No current tool in this folder meets all of these requirements. This is the acceptance specification for repairing one or writing a new one.

### 18.1 Immutable evidence inputs

The planner must accept one explicit capture bundle, never “latest file in directory,” and require:

- two matching 512-row reads from the same preserved session;
- no read errors, timeouts or transport/MMIO sentinel patterns; a stable in-range `0xffffffff` row is legal FF invalidation and must be decoded, not discarded;
- clean full-width unsigned values;
- capture-tool and map hashes;
- full card identity: physical label, PCI IDs, InfoROM serial/UUID if readable, VBIOS hash, original full-array hash;
- controller/CRC/debug state before and after capture;
- every defect family needed by selected features;
- conventional primary/redundant aliases and complete RIR;
- raw option, raw defect, copy/control (`CTRL_OPT`) and effective (`STATUS_OPT`) planes labeled separately for every selected feature;
- FF/IFF boundary evidence rather than a universal constant.

The planner must fail closed if a field is absent. No `get(name, 0)`, no zero-filled missing block and no inferred “healthy” unit.

### 18.2 Complete replay model

The offline model must:

1. parse physical rows in actual replay order;
2. implement the confirmed FF replay rules (all-one and chain-`0x1f` invalidation, chain-0 nulls, later-record wins) and the first-valid-IFF boundary, or refuse the image;
3. reconstruct every destination block touched by the plan;
4. reconcile replay with clean option aliases and explain differences;
5. preserve every unknown neighbor bit;
6. require each target disable to retain known defects;
7. calculate vetted GPC/TPC/PES and FBP/FBPA/FBIO/ROP-L2/HBM/L2-NoC closure from raw defects, then prove the requested disables equal a valid closed state;
8. prove the chosen physical rows are blank, in the correct region, after the effective frontier and before any parser boundary/terminator;
9. prove physical monotonicity—no required 1→0 transition;
10. replay the **resulting full physical image**, not simply apply planned records last;
11. verify every untouched row remains identical in the expected post-image;
12. retain an evidence-based reserve of later effective rows, without pretending that reserve guarantees recovery.

If IFF rows are present, the model must additionally parse opcode length and operands, reject truncated multi-row records, preserve physical order, and prove that an FF append cannot collide with the IFF suffix. If the boundary descriptor remains unavailable, “the first observed IFF row” is an upper bound—not proof that every earlier zero is allocatable.

It must produce separate conclusions:

```text
logical target internally consistent: yes/no
known defects retained: yes/no
physical append representable: yes/no
post-image replay matches target: yes/no
controller programming eligibility: unknown/yes/no
functional bootability: unproven/validated-in-volatile-test
```

“Plan verified” cannot be a single Boolean.

### 18.3 Dependency- and prefix-safe ordering

A multi-record transaction is physically sequential, not atomic. Power loss, controller failure or a partially programmed word can leave any prefix. The plan must simulate each prefix, not only the final image.

For memory/compute, derive an order in which dependencies are prepared before their consumers become visible, and prove each intermediate state through the best available shadow/runtime experiment. Do not assume that enabling support units while their parent remains disabled is harmless. If no order can be shown boot-safe for every prefix, document the residual “mid-batch power loss can brick boot” risk explicitly and do not describe the batch as safe.

The public archive's failed first pass demonstrates why final-state-only simulation is insufficient.

The recovered internal high-level flow confirms there is no hidden transaction: it programs fuse macros sequentially, re-senses non-main macros first and leaves the main macro until last because it may enable security. There is no rollback. Treat each physical row and each macro transition as a possible terminal prefix after power loss or error.

### 18.4 Specimen-bound manifest

A non-executable manifest should look conceptually like this before an execution backend is even considered:

```yaml
schema: ga100-ff-plan-v1
mode: analysis-only
card:
  physical_label: REQUIRED
  pci_identity: REQUIRED
  gpu_uuid_or_inforom_serial: REQUIRED
  vbios_sha256: REQUIRED
  original_rows_sha256: REQUIRED
session:
  capture_bundle_sha256: REQUIRED
  boot_id: REQUIRED
  controller_state_digest: REQUIRED
maps:
  ff_map_sha256: REQUIRED
  mmio_map_sha256: REQUIRED
selection:
  features: [memory_compute]
  target_source: per-card-defects
preconditions:
  all_defects_present: true
  two_raw_passes_equal: true
  crc_status_h0: PRESENT_NO_ERRORS
  crc_status_h1: PRESENT_NO_ERRORS
  controller_eligibility: UNPROVEN
records:
  - sequence: REQUIRED
    physical_row: REQUIRED
    before_word: 0x00000000
    encoded_after_word: REQUIRED
    chain: REQUIRED
    block: REQUIRED
    old_payload: REQUIRED
    new_payload: REQUIRED
    edit_mask: REQUIRED
    neighbor_bits_preserved: true
    prefix_replay_digest: REQUIRED
post_image_sha256: REQUIRED
recovery_reserve:
  rows: REQUIRED
  guarantee: false
approvals:
  independent_review_1: REQUIRED
  independent_review_2: REQUIRED
```

This example deliberately contains no payloads. The values must come from the actual card capture, not this document.

### 18.5 Execution backend invariants

The eventual programming backend must:

- contain a fixed allowlist for the approved manifest only—no arbitrary row/word CLI;
- acquire exclusive process and PCI ownership;
- verify driver absence and disable runtime power transitions;
- bind to the full identity and original-image digest;
- identify and verify the board's actual fuse-enable/programming mechanism; do not equate NVIDIA GPU GPIO index 19 with Pico GPIO 19, and do not import Turing's VQPS behavior into GA100;
- establish any required rail/programming condition from GA100/CMP-specific evidence before a write and guarantee fail-safe cleanup on every exit;
- re-read all gates, controller commands, target blankness and identity **after** the final confirmation and immediately before each program action;
- abort without controller commands when a precondition already failed;
- never clear an unexpected debug/RWL state and continue;
- use fixed-width checked integers and reject truncation;
- record every MMIO operation and monotonic timestamp;
- never auto-retry PROGRAM after a timeout or mismatch;
- after each row, read the whole relevant state and simulate the new physical image before the next row;
- on any deviation, stop and preserve state—no guessed “repair” write;
- after completion, compare all 512 rows to the exact expected image and retain the raw result before reset.

Re-sense/reset is its own reviewed operation. NVIDIA's Ampere accessor notes that hot and fundamental reset are decoupled and attempts to couple them before sensing, then performs a reset after the sense sequence. A script must not issue `SENSE_CTRL`, toggle `PRIV2INTFC`, or reset merely to “refresh” values while the VFI state is precious; it needs a state-specific reason, exact expected effects and a recovery path.

Human confirmation should display the card identity, session, image hash, exact next record and remaining records. A long prompt creates a time-of-check/time-of-use gap, so all volatile prerequisites must be repeated afterward.

### 18.6 Security/lock graph

Treat these as graph nodes that can affect future reachability:

- EFP/DFP and their physical aliases;
- DSOV and RIR repairs;
- SBFE;
- secure WDATA and re-sense controls;
- FUSECTRL/FUSEWDATA/FUSEOPT PLMs;
- PTRIM secure fuse-clock/JTAG-interface write permission, which RM checks separately;
- row/chain/IFF/terminal controls;
- FF capacity and ordering frontier;
- GPIO/fuse-enable and any GA100-specific programming-supply state still to be identified;
- ability to regain the VFI state;
- identity/VBIOS compatibility;
- any programming-voltage/timing control not yet mapped.

Never hide a security or lock change inside a feature transaction. Do not permanently “open” a convenient gate until proving it cannot close off later required operations or create an unacceptable security state.

---

## 19. Staged go/no-go plan for one card

### Stage 0 — screen candidate cards

Screen each physical card by identity and stable normal function. Do not yet claim that one has the “cleanest capture”; raw baselines belong to Stage 1. Do not rank solely by the highest predicted SM count or by BDF.

**Go only if:** normal 64 GB software-unlocked operation and Gen2 x16 are already stable under full memory/compute load, so new failures can be attributed.

### Stage 1 — separate baselines, then select the specimen

Keep two baseline sessions distinct:

1. a driver-loaded, software-unlocked 64 GB functional session for capacity, load and error behavior;
2. a separate clean-cold, driver-unbound session for identity, VBIOS, PCI configuration, physical rows, conventional aliases, RIR and option/control/status evidence.

Give each its own boot/session ID; never merge their register values. Repeat the raw acquisition within the unbound session. Then select the specimen with the cleanest evidence, most clearly decoded defect topology and most favorable **observed** record space, while retaining the descriptor-boundary uncertainty as a blocker. If its VFI window later proves irreproducible or excessively deep, return to specimen selection rather than weakening the stop rules. If cards are otherwise equivalent, choosing the one whose loss has the lowest impact is an economic decision, not a technical safety property.

**Stop if:** raw passes differ, either `CRC_STATUS` parsed half is not 5, controller state is abnormal, any defect family is missing, the card has existing unexplained errors, or identity cannot be bound robustly.

### Stage 2 — electrical and Pico qualification

Verify the reset interface and VRM without a broad glitch campaign. Confirm safe hand-back and the emergency-off procedure.

**Stop if:** I²C intermittently NACKs, reset levels are out of specification, the rail does not reliably return, Pico/USB hangs can leave the rail altered, or GFW/reset state is not understood.

### Stage 3 — bounded VFI search

Use `campaign --budget 1` and the tuning ledger. Voltage-code search first; timing dimensions one at a time. Bound adaptive mode narrowly only after manual evidence.

**Stop if:** link loss is recurrent/unclassified, either CRC-status half remains non-good, the normal state cannot be restored, temperatures drift materially, or the candidate requires a progressively more destructive pulse.

### Stage 4 — preserve and qualify the candidate

On the first complete candidate, freeze resets and collect the full matrix twice. If EFP is already 1, do not re-sense by habit. If WDATA PLM is restricted, review and harden a volatile shadow-opening operation with enforced DSOV/override/gate checks before using it.

**Stop if:** EFP=0, DFP/SBFE/PLMs are inconsistent, controller is not fully idle, RWL/debug changes, full physical reads are unstable, or an operation needed for access is based only on a different source state.

### Stage 5 — offline plan only

Generate a memory/compute-only candidate from the exact specimen. Require two independent reviews: one of decoding/topology and one of physical/controller execution. Compare output from independently implemented replay code. Do not use the CMPGlitch archive's target values.

**Stop if:** the FF/IFF boundary is unresolved at any proposed row, an edited block lacks an authoritative old value, any known defect would be enabled, any neighbor changes, the row is before the frontier, capacity is marginal, or prefix states are not understood.

### Stage 6 — reversible shadow validation

Do not spend the only preserved candidate on driver/GSP loading or a reset. Reach this stage only after the candidate is reproducible, then create a **fresh sacrificial candidate session**, capture its full state again and use that session for functional shadow validation. Loading a driver or performing any required reset ends the preserved capture session and requires a new complete before/after bundle.

Where the boot path permits in that fresh session, apply the same intended effective masks through volatile override, with all known current options seeded into shadows first. Validate full memory addressing and compute correctness. This does not prove OTP programming safety, but it can disprove topology targets without consuming rows.

The newly recovered software-IFF mechanism is a candidate for applying selected patches early in reset and may be more representative than late register writes. It is **not** ready to use: first obtain authoritative bounds, emulate the exact record stream, prove that it uses only the software redirection path, understand reset cleanup, and validate one harmless readable patch in a recoverable session. Until those conditions hold, keep it disabled and use already-understood shadow mechanisms only.

**Stop if:** GSP boot requires unexplained additional masks, any partition aliases another address range, Xids/AER/errors occur, one predicted unit is unstable, or the shadow result differs from replay expectations.

Do not use `170hx_sweep.py` unmodified for this stage. Repair its FLR, identity, target scoping, TPC verification, memory tests and reset-preservation model first.

### Stage 7 — execution readiness review

Only proceed when a repaired execution backend satisfies section 18 and the glitch state can be reproduced. Print and archive the final manifest and expected post-image. Ensure that the programming sequence does not rely on loading a driver during an incomplete state.

There is no truly safe “test burn.” A duplicate/no-op FF record still consumes OTP and exercises the same unknown analog path. Do not use one merely for confidence.

**Current project verdict:** **NO-GO for permanent programming with the tools as supplied.** This is not a claim that GA100 cannot be programmed; the one-card archive indicates it can. It means the user's per-card evidence and execution safeguards are not yet sufficient.

### Stage 8 — first permanent memory/compute transaction

This stage begins only after the no-go items are resolved. Keep it limited to the complete memory/compute topology. Do not mix Gen4, NVLink, ECC, SYS_PIPE or identity. Program the approved sequence with full revalidation around every row and no automatic retry.

After the final expected physical image is captured, perform an orderly cold power cycle. Do not depend on the Pico glitch or software override for the first persistence test.

### Stage 9 — cold-boot validation and observation period

Require multiple clean boots and long functional tests before touching another feature or another card. Re-run the physical-array capture and compare the only allowed changed rows. If one card succeeds, recalculate all other cards independently; never reuse its rows, record words or timing profile blindly.

### Stage 10 — later projects

Proceed in separate review cycles:

1. Gen4 gates plus measured training path;
2. optional identity/VBIOS conversion, only if actually needed;
3. NVLink hardware/ROM/link work;
4. ECC correction research;
5. MIG/SYS_PIPE/media engines.

Each cycle gets a new clean baseline and new capacity/frontier calculation.

---

## 20. Validation after a permanent change

A successful command and `nvidia-smi` enumeration are only the start.

### 20.1 Identity, boot and kernel log

Pin all queries to BDF or UUID:

```sh
lspci -Dnn -s 0000:01:00.0
lspci -Dvv -s 0000:01:00.0
nvidia-smi -i 00000000:01:00.0 -q
journalctl -k -b | rg -i 'NVRM|Xid|AER|pcie|nvlink|ecc|gsp'
```

Normalize domains; NVIDIA tools may print eight-digit domains while sysfs/lspci often show four. Confirm UUID/BDF after every enumeration. Do not fall back to GPU index zero in scripts.

### 20.2 Memory capacity and correctness

Acceptance requires more than allocating 80 GB or filling it with one repeated byte. Use an address-sensitive test that:

- covers the full exposed allocation in chunks while leaving a small operating reserve;
- writes values derived from the absolute GPU address/chunk index;
- reads back and compares every region;
- repeats complementary and walking patterns;
- catches aliasing between the old 64 GB and newly exposed 16 GB;
- exercises concurrent traffic and long-duration thermal load;
- repeats after cold boots.

Record usable bytes rather than only marketing GiB. Monitor Xids, ECC counters (even if disabled/unsupported), AER and thermals throughout.

### 20.3 SM and numerical correctness

Use CUDA's `deviceQuery` to record `multiProcessorCount`; NVIDIA describes it as a device-property enumerator in the [CUDA Demo Suite](https://docs.nvidia.com/cuda/demo-suite/index.html). A count alone is insufficient. Run:

- a workload distribution test that observes as many physical SM IDs as possible;
- FP32/FP64/integer/tensor correctness against CPU or known-good GPU results;
- sustained load at conservative clocks first;
- per-unit/error isolation if failures cluster;
- repeat tests after temperature equilibrium and cold boots.

A one-block-per-nominal-SM kernel does not guarantee every physical SM executed, and a benchmark score does not prove error-free computation.

### 20.4 PCIe Gen4 x16

Under active transfer load, confirm both GPU and upstream port:

```sh
lspci -Dvv -s 0000:01:00.0 | rg 'LnkCap|LnkCtl2|LnkSta'
nvidia-smi -i 00000000:01:00.0 -q
```

`LnkCap` is capability, `LnkCtl2` is a target request, and `LnkSta` is negotiated speed/width. Power management can downshift an idle link, so sample under load. Use CUDA `bandwidthTest` for host/device transfer context, inspect the root-port AER status and repeat across warm/cold boots. Gen4 x16's theoretical link-data budget after 128b/130b encoding is about 31.5 GB/s per direction before TLP/protocol overhead and software/platform effects—not 64 GB/s each direction.

### 20.5 NVLink

If eventually attempted, require:

```sh
nvidia-smi topo -m
nvidia-smi nvlink --status -i 00000000:01:00.0
```

Then run a bidirectional P2P correctness test and CUDA `p2pBandwidthLatencyTest`, compare with PCIe-only behavior, and prove traffic used the reported link. A module initialization line is not link training.

### 20.6 ECC

Inspect detailed state and counters:

```sh
nvidia-smi -i 00000000:01:00.0 -q -d ECC
```

Distinguish current versus pending, volatile versus aggregate, corrected versus uncorrected and DRAM versus SRAM domains. A displayed Enabled state is not proof of correction. Do not claim success without a controlled, documented error-detection/correction experiment.

### 20.7 MIG

Only after the card is otherwise stable, list profiles rather than simply toggling mode:

```sh
nvidia-smi -i 00000000:01:00.0 -mig 1
nvidia-smi mig -lgip
nvidia-smi mig -lcip
```

On Ampere, enabling MIG can trigger a reset and persist in InfoROM according to NVIDIA's supported-product flow. This can disrupt an experimental state. Verify actual GI/CI creation, isolation, memory/SM accounting and workloads; one accepted command is not full A100 MIG support.

---

## 21. Stop conditions and failure handling

Stop immediately—without a guessed retry—on any of these:

- controller not fully idle or command bits unexpectedly set;
- either `CRC_STATUS` parsed half is not 5 (packed register not `0x55`);
- RWL/debug differs from the approved state;
- EFP/DFP/DSOV/SBFE/PLM/security alias changes between checks;
- target row not exactly the approved blank value;
- the first valid physical bit-5 row is earlier than the approved captured IFF suffix, or the two
  captures disagree about that boundary;
- identity, VBIOS or original-image digest mismatch;
- a read timeout or a transport/MMIO sentinel pattern such as uniform failed reads; a stable row-specific `0xffffffff` value is a legal invalidated FF row and is not by itself a stop;
- a partial or different programmed word;
- any non-target physical row changes;
- replay differs from the expected prefix;
- USB/serial/Pico failure before verified rail hand-back;
- unexpected PCI disappearance, GSP failure, Xid or AER;
- inability to explain a discrepancy from raw evidence.

An early physical IFF boundary is not repaired by writing `IFF_RECORD.START/LAST`. Do not program
a nominal FF record at or after that row. Do not accept a claimed chain-to-`0x1f` or all-one
invalidation without raw before/after words proving only 0→1 transitions and a replay of every
intermediate prefix. Do not promote a `STATUS_OPT` write to an override route unless direct evidence
overcomes the GA100 read-only definitions.

On a program mismatch, do not automatically reissue PROGRAM. Preserve power/state if electrically safe, capture all gates/controller/rows, and analyze the actual partial word. A second pulse may worsen over-programming or consume the only viable correction path.

If a cold boot fails after a complete reported transaction, do not assume a “restore record” is available. Appending a logical old value may be impossible because of lost VFI access, boundary/capacity, changed identity/ROM, protected state or physical damage. Recovery must be designed from the actual post-failure image.

---

## 22. Open questions that must remain open

1. Where can the missing `ga100_f.json` descriptor or independently authoritative `FuseRecordStart`/end bounds be obtained for each revision?
2. What does internal GPU GPIO 19 control on the CMP board, and what exact hardware conditions and pulse/timing requirements make PROGRAM reliable across specimens?
3. Which security/gate observations are sticky across re-sense and which reload from conventional/RIR state?
4. Can the WDATA privilege be opened consistently from a Pico-obtained candidate without SENSE on all relevant revisions?
5. What order of memory/compute records keeps every physical prefix bootable?
6. Are all predicted non-defective GPC/TPC/PES/FBP/FBPA/FBIO/ROP units functionally good at sustained load?
7. Which Gen4 MAGIC_D bits are universal fields versus die-specific neighboring data?
8. Which of the two Gen3 FF candidate positions is correct, and are both ever meaningful?
9. What additional DevInit/PHY/firmware steps are essential for stable Gen4?
10. What is the physical FF mapping of 12-bit `PERLINK_DISABLE`, and what exact ROM-check bypass and board-power design are required for working NVLink?
11. Does ECC merely initialize/report, or can all relevant memory/cache domains demonstrably correct errors?
12. What are the boot-stage semantics of `SW_SMC_DISABLE`/control, and which SYS_PIPE/MIG/media-engine fields are present and safe on CMP firmware?
13. Does a later append truly recover from every plausible partial batch? Almost certainly not; quantify the subset.
14. How card-specific is the successful pulse profile across the four boards and temperatures?
15. Where are the FF mappings for the eight three-bit SM issue-rate fields, and can their full-speed states be validated purely through volatile feature override?
16. Can software IFF be bounded, emulated and proven nonpersistent on this production CMP path without losing the won state?
17. What encodings and consumers, if any, give `FPF_SKU_CONVERSION`, `FPF_TPC_ENABLED_COUNT0/1` and the header-spelled `FPF_OVERLOCK_INFO` operational meaning on production GA100?
18. Does `FEATURE_FUSES_OVERRIDE_DISABLE` affect the CMP boot path, and can it permanently foreclose the reversible tests needed later?
19. Where are the physical FF coordinates and policy dependencies for NVDEC, NVENC, NVJPG, OFA and `NVENC_THROTTLE`, and which engines are physically present on each board?
20. Are the recovered simulator ROMs related to any production signing lineage? Their current PCIR IDs and provenance say “do not flash,” and no retained artifact answers this.
21. Does the incident alleged by `ff_message3.txt` belong to a separate card/session, and where are
    its complete before/after 512-row images, controller/gate state, defect aliases and boot logs?
    Until supplied, its row-303 event and recovery narrative remain unmerged and non-actionable.

An honest `unknown` is a safety feature. None of these should be resolved by choosing zero, copying the reference card or taking the widest published row range.

---

## 23. Source inventory and pinned evidence

### 23.1 Public sources requested by the owner

- [sayhellotojungle/cmp170hx-ffcalc](https://github.com/sayhellotojungle/cmp170hx-ffcalc), current audited pin `94a16e5572a7b4464ca38073cc399919dcc1895e`
- [Kate Temkin: Using voltage glitching to unlock the A100](https://blog.kate.land/posts/using-voltage-glitching-to-unlock-the-a100/)
- [kate-land/ga100vfi](https://github.com/kate-land/ga100vfi), current redirect/withdrawal tree `39b7bfe5a148731d90a052b13cad6d69188c59bf`; original technical tree preserved at `b71e3990cc652a07cdbb5c6d1192e3e8116692d2`
- [dalzyu/pico-ga100vfi](https://github.com/dalzyu/pico-ga100vfi), current audited pin `8be8296afe2a8a62a9d6ab76f641567f96b0323f`
- [portz3r0/pico-ga100vfi-console](https://github.com/portz3r0/pico-ga100vfi-console), current audited pin `aba33dc63466f6ca013bc7860cee24cdec6d5c4d` (the historical 2026-11-23 code-level classifier analysis remains pinned to `d89f072df481ce2c1215269b11af9296e89b24fe`)
- [lixiangwuxian/170hx-rir-tool](https://github.com/lixiangwuxian/170hx-rir-tool), audited at `03a612af5f6ebfdd8df50fe9e88cacce7c512a54`
- [lixiangwuxian/170hx_tips](https://github.com/lixiangwuxian/170hx_tips), audited at `0d30567c012d0b03b0bb1e003a5b64dc68f0d740`
- [JRex286 fuse-reference gist](https://gist.github.com/JRex286/0480d2b2b35ad594e57b6543952be307), audited at `0db3baa71954009c4e2269544b6b74a67f1fa08e`
- [ahnguyen17/ga100-fuse-re](https://github.com/ahnguyen17/ga100-fuse-re), adversarially audited at `74dfb1666e35d87c9460c99c8d209330700a5aee`
- [Consensus-Protocol/cmp170hx hardware wiki](https://github.com/Consensus-Protocol/cmp170hx/wiki),
  pinned from its wiki Git remote at `2b7e527ab047704d09d8e43be89e42a662a515fe`
- [matstatman/gpcprobe](https://github.com/matstatman/gpcprobe), audited at
  `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b`
- [kprinssu/ga100-ff-tools](https://github.com/kprinssu/ga100-ff-tools), adversarially audited at
  `594e83ddd336469aea303d466d0c1d2a1edb2d05`
- [CMP Wiki unlock status](https://cmp.wiki/wiki/Unlocks)
- [CMPGlitch fuse research archive](https://cmp.wiki/wiki/CMPGlitch_fuse_research_archive)
- [CMP Wiki: cmp170hx-ffcalc](https://cmp.wiki/wiki/Cmp170hx-ffcalc)
- [CMP Wiki: ECC](https://cmp.wiki/wiki/ECC)
- [CMP Wiki: NVLink](https://cmp.wiki/wiki/NVLink)
- [CMP Wiki: 8 GB compute and HBM limits](https://cmp.wiki/wiki/8_GB_compute_and_HBM:_limits_and_open_questions)
- [CMP Wiki: unlock internals and next steps](https://cmp.wiki/wiki/Unlock_internals:_status_and_what_is_next)

As of this research date, CMP Wiki explicitly labels the archive as one-card, LLM-generated work not hardware-validated by the wiki. Its general unlock table still contains older/stale statements in places; dated primary evidence and the archive's own limitations take priority.

### 23.2 Local research copies

- [`research-sources/pico-ga100vfi/`](research-sources/pico-ga100vfi/)
- [`research-sources/ga100vfi/`](research-sources/ga100vfi/)
- [`research-sources/ga100vfi-current/`](research-sources/ga100vfi-current/)
- [`research-sources/portz3r0-pico-ga100vfi-console/`](research-sources/portz3r0-pico-ga100vfi-console/)
- [`research-sources/cmp170hx-ffcalc/`](research-sources/cmp170hx-ffcalc/)
- [`research-sources/170hx-rir-tool/`](research-sources/170hx-rir-tool/)
- [`research-sources/170hx_tips/`](research-sources/170hx_tips/)
- [`research-sources/JRex286-fuse-gist/`](research-sources/JRex286-fuse-gist/)
- [`research-sources/ga100-fuse-re/`](research-sources/ga100-fuse-re/)
- [`research-sources/Consensus-Protocol-cmp170hx-wiki/`](research-sources/Consensus-Protocol-cmp170hx-wiki/)
- [`research-sources/matstatman-gpcprobe/`](research-sources/matstatman-gpcprobe/)
- [`research-sources/kprinssu-ga100-ff-tools/`](research-sources/kprinssu-ga100-ff-tools/)
- [`research-sources/darkmaniac7-cmp170hx-8gb-vfi-tools/`](research-sources/darkmaniac7-cmp170hx-8gb-vfi-tools/)
- [`research-sources/dev-boz-cmp170hx-testsuite/`](research-sources/dev-boz-cmp170hx-testsuite/)
- [`research-sources/EthanZhangCN-cmp170hx-final-crack/`](research-sources/EthanZhangCN-cmp170hx-final-crack/)
- [`research-sources/Zagitta-gpu-unlock-3.0.0-beta/`](research-sources/Zagitta-gpu-unlock-3.0.0-beta/)
- [`research-sources/matstatman-hbmmon/`](research-sources/matstatman-hbmmon/)
- [`research-sources/dstoro-2026-11-17-fuse-dumps/`](research-sources/dstoro-2026-11-17-fuse-dumps/)
- [`research-sources/dstoro-2026-11-21-unlock-tools/`](research-sources/dstoro-2026-11-21-unlock-tools/)
- [`research-sources/cmpglitch-archive/CMPGlitch/`](research-sources/cmpglitch-archive/CMPGlitch/)
- [`research-sources/local-ffdump/`](research-sources/local-ffdump/)
- [`research-sources/SOURCE_INDEX.md`](research-sources/SOURCE_INDEX.md) — canonical commit lock and interpretation policy

Recovered local repositories inspected:

- [`170HX/170th-Street/`](170HX/170th-Street/)
- [`170HX/170th-Street-complete/`](170HX/170th-Street-complete/)
- [`170HX/cmpunlocker/`](170HX/cmpunlocker/)
- [`170HX/research/repos/d3dx9-cmpunlocker/`](170HX/research/repos/d3dx9-cmpunlocker/)
- [`170HX/research/repos/unlock-cmp-170hx/`](170HX/research/repos/unlock-cmp-170hx/)
- [`170HX/research/repos/deepseek-v4-cmp170hx/`](170HX/research/repos/deepseek-v4-cmp170hx/)
- [`170HX/research/repos/working_ds4_speed/`](170HX/research/repos/working_ds4_speed/)

### 23.3 Local evidence

- [`research-evidence/CMPGlitch-20261115-cmpwiki.zip`](research-evidence/CMPGlitch-20261115-cmpwiki.zip)
- [`CMPGlitch.zip`](CMPGlitch.zip) — original xPatrik-attributed archive, identity matched to the
  publication record; authorship is not cryptographically authenticated
- [`research-evidence/cmpglitch-archive-page.html`](research-evidence/cmpglitch-archive-page.html)
- private recovered source (location withheld)
- private recovered source (location withheld)
- private recovered source (location withheld)
- private recovered source (location withheld)
- [`research-evidence/ga100-complete-file-audit.md`](research-evidence/ga100-complete-file-audit.md)
- [`research-evidence/ga100-binary-rom-audit.md`](research-evidence/ga100-binary-rom-audit.md)
- [`research-evidence/ga100-fuse-re-audit-2026-11-17.md`](research-evidence/ga100-fuse-re-audit-2026-11-17.md)
- [`research-evidence/cmpglitch-xpatrik-comparison-2026-11-17.md`](research-evidence/cmpglitch-xpatrik-comparison-2026-11-17.md)
- [`research-evidence/ff-message3-audit-2026-11-17.md`](research-evidence/ff-message3-audit-2026-11-17.md)
- [`research-evidence/consensus-protocol-wiki-audit-2026-11-17.md`](research-evidence/consensus-protocol-wiki-audit-2026-11-17.md)
- [`research-evidence/gpcprobe-and-ga100-ff-tools-audit-2026-11-17.md`](research-evidence/gpcprobe-and-ga100-ff-tools-audit-2026-11-17.md)
- [`research-evidence/170hx-ray-ai-ws-helper-bar-read-2026-11-17.json`](research-evidence/170hx-ray-ai-ws-helper-bar-read-2026-11-17.json)
- [`research-evidence/170hx-ray-ai-ws-maintenance-attempt-2026-11-17.md`](research-evidence/170hx-ray-ai-ws-maintenance-attempt-2026-11-17.md)
- `170HX-RAY/` — historical RAY 3.3.0 path; the later final pre-XRAY research tree is in the [verified RAY archive](release-backups/pre-xray-3.7.0-2026-11-23/170HX-RAY-3.7.0-pre-XRAY.tar.gz)
- `170HX-RAY-SANITIZED/` — historical RAY 3.3.0 path; the later final pre-XRAY shareable tree is in the [verified sanitized archive](release-backups/pre-xray-3.7.0-2026-11-23/170HX-RAY-SANITIZED-3.7.0-pre-XRAY.tar.gz)
- [`research-evidence/170hx-ray-certified-crosscheck-2026-11-23.md`](research-evidence/170hx-ray-certified-crosscheck-2026-11-23.md) — current four-card replay and controller-plane correction
- [`research-evidence/new-tools-repo-audit-2026-11-23.md`](research-evidence/new-tools-repo-audit-2026-11-23.md)
- [`research-evidence/dstoro-dump-audit-2026-11-23.md`](research-evidence/dstoro-dump-audit-2026-11-23.md)
- [`research-evidence/discord-priority-audit-2026-11-23.md`](research-evidence/discord-priority-audit-2026-11-23.md)
- [`research-evidence/README.md`](research-evidence/README.md) — evidence index and synchronization contract
- private recovered source (location withheld) — 75.82 GiB archive-path-complete tree

Both CMPGlitch SHA-256 values are recorded above. The original-attribution statement comes from
the retained publication note/page, not a digital signature. The 19 GB RAR manifest contains
456,323 unique paths and the second pass proved all paths are present. Only the original 235-file
selected set was byte-compared end-to-end; it remains useful as a small evidence bundle but is no
longer the scan boundary.

Highest-impact full-extraction-only sources include:

- private recovered source (location withheld) and private recovered source (location withheld);
- private recovered source (location withheld) and private recovered source (location withheld);
- private recovered source (location withheld);
- private recovered source (location withheld);
- private recovered source (location withheld) and private recovered source (location withheld).

These are local historical/proprietary evidence and may carry licensing/confidentiality restrictions. Do not republish them or the included opaque firmware casually. The recovered `fub_ga100.bin` is 5,332 bytes, SHA-256 `72a0c26c9e3598218375d1129477859697bb70078c41fd16cf3caf2a85fc748a`; `frb_ga100.bin` is 4,792 bytes, SHA-256 `275c8f10ae84b82e31ad1bf206173269b26d7343631c998c004b81e28e74176b`. Their presence is not an audited execution path.

### 23.4 Local owner files audited

- [`mycards.webp`](mycards.webp)
- [`ff_message1.txt`](ff_message1.txt)
- [`ff_message2.txt`](ff_message2.txt)
- [`ff_message3.txt`](ff_message3.txt)
- [`ffplan.py3`](ffplan.py3)
- [`ffdump.zip`](ffdump.zip)
- [`170hx_sweep.py`](170hx_sweep.py)
- [`170hx_sweep_README.md`](170hx_sweep_README.md)
- [`170hx_debug.txt`](170hx_debug.txt)
- [`170hx_keys.webp`](170hx_keys.webp)
- private recovered source (location withheld)
- [`170HX/RESTORED-FILES-MANIFEST.md`](170HX/RESTORED-FILES-MANIFEST.md)

`170hx_keys.webp` and `170hx_debug.txt` concern debug-key/firmware leads, not a complete fuse map or permission to program fuses. They do not change this runbook's no-go conclusion for a current burn.

### 23.5 Scan coverage

The recovered-history audit scanned:

- 45 text files / 867,018 bytes in the complete 170th-Street reconstruction;
- 29 / 139,940 bytes in the cmpunlocker working tree;
- 3,381 / 82,715,047 bytes in the local research subtree;
- 125 unique relevant history blobs / 1,371,337 bytes in 170th-Street;
- 253 / 1,563,994 bytes in cmpunlocker;
- 158 / 1,078,161 bytes in d3dx9-cmpunlocker;
- 10 / 253,463 bytes in unlock-cmp-170hx.

The completed `private recovered source (location withheld)` reconciliation and targeted second pass covered:

- 404,077 archive files and 52,246 archive directories, zero missing;
- 404,103 live files and 52,246 live directories, the difference being 21 `.DS_Store` and 5 IDA artifacts;
- 79,506,132 KiB allocated (75.822956 GiB), stable across repeated counts;
- all 235 original selected paths, with zero byte mismatches;
- 10,246 broad relevant-path candidates across 18 source/structured extensions, 10,015 outside the original selection;
- 438 targeted GA100+feature content hits, 423 outside the original selection;
- all 73 files in the recovered FUB subtree inventoried/searched;
- 11,213 structured files searched for a GA100 fuse-map/descriptor, with no `ga100_f.json` or equivalent map found.

The filename-independent GA100 pass additionally covered:

- the user's attached transcript: 1,052 logical records, consisting of two shell prompts and 1,050 unique basename-matched paths;
- a full-path population of 1,618 entries: 1,556 files and 62 directories, exactly reconciled to the archive manifest;
- all 1,556 files mechanically inventoried by family, extension and magic, including 104 ROMs, 49 `.bin` files, 33 Falcon ELFs, three RISC-V ELFs and their available generated listings;
- PCIR/BIT/checksum parsing for all 104 ROMs and class-level triage for all 49 `.bin` files;
- explicit opaque boundaries for encrypted SEC2 images, proprietary descriptors and firmware functions without a local decoder.

This is complete archive-path reconciliation plus broad targeted source/history and format-aware binary coverage, not a claim that every opaque binary or unrelated implementation was manually reverse-engineered.

### 23.6 Full-extraction evidence anchors

All paths below are relative to `private recovered source (location withheld)`:

| Finding | Primary local anchor |
|---|---|
| MODS selects missing `ga100_f.json` | `private recovered source (location withheld)` |
| Descriptor supplies merged-macro record bounds | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| FF format/null/invalidation constants | `private recovered source (location withheld)` |
| FF replay/update/order behavior | `private recovered source (location withheld)` |
| IFF opcodes and row lengths | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| IFF backward allocation/collision logic | `private recovered source (location withheld)` |
| GA100 IFF bit fields and spaces | `private recovered source (location withheld)` |
| CRC status is H0/H1 parsed results | `private recovered source (location withheld)` |
| Main programmer, GPIO 19 and reset caveats | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| Generic security lowering is unimplemented | `private recovered source (location withheld)` |
| Software-IFF load path | `private recovered source (location withheld)` |
| GA100 linear RIR format | `private recovered source (location withheld)` |
| Eight-row raw RIR accessor | `private recovered source (location withheld)` |
| GA100 HBM/L2-NoC consistency closure | `private recovered source (location withheld)` |
| GA100 diagnostic-model shortcuts/conflicting branch | `private recovered source (location withheld)` |
| Site-E `0x840` and companion `0x00c03000` mapping | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| GPC/PES/TPC grouping and closure | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| NVLink group mask versus 12-link topology | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| 12-bit per-link option/control/status | `private recovered source (location withheld)` |
| ECC runtime domain readouts | `private recovered source (location withheld)` |
| SW-SMC conventional aliases | `private recovered source (location withheld)` |
| SM issue-rate readout and modifiers | `private recovered source (location withheld)` |
| FPF SKU/TPC-count/OVERLOCK aliases | `private recovered source (location withheld)` |
| VGX/NVS/media consumers | `private recovered source (location withheld)` |
| Displayless GA100 build selection | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| BAR1/ReBAR VBIOS/XVE handling | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| FUB common calls versus Ampere stubs | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| FPF/FUB JavaScript voltage precondition | `private recovered source (location withheld)` |

Line numbers refer to this recovered snapshot and may differ in other branches.

---

## 24. Per-field certainty register

This register covers every material field or gate presently tied to a requested unlock. It is not a transcription of all 672-plus names in the generated header. A percentage applies only to the narrow assertion in its row; it is **not** the probability that programming the field is safe or that a feature will work on the owner's card.

### 24.1 Evidence keys

| Key | Evidence class |
|---|---|
| `GA-HDR` | Recovered GA100 `dev_fuse*.h` definitions and direct primary/redundant aliases |
| `GA-ENC` | Recovered NVIDIA GA100-selected FF/IFF/RIR encoder, accessor and programming source |
| `GA-RM` | Recovered GA100 RM, MODS and floorsweep implementation |
| `KATE` | Kate's executed GA100 voltage-glitch/fuse work and published differential map |
| `RAW2` | Two raw cards in `ga100-fuse-re`; specimens, not a SKU-wide dataset |
| `RE-AUDIT` | Independently reproduced claims in the dedicated skeptical audit |
| `BIN-AUDIT` | Format-aware ROM, ELF, Falcon, FUB/FRB and `.bin` audit |
| `NATIVE20B0` | Scott P's 15 September 2026 one-pass native A100 SXM4 40-GB MAIN/shadow capture, SHA-256 `bde29f45…a8e7b3`; no separate RIR or cold repeat |
| `NATIVE20B5` | Kimjang's 20 July 2026 native A100 PCIe 80-GB shadow/MMIO capture, SHA-256 `5d21d726…15197ed371a0`; no MAIN/RIR |
| `CMPPAIR` | Retained two-CMP MAIN/RIR artifact, SHA-256 `39c5ff95…e03216`; one pass, not an electrical qualification |
| `HULK-STATIC` | Bounded CMP/A100 decrypted public-debug-key identity comparison; instruction evidence, not a production runtime trace |
| `XPATRIK` | Original CMPGlitch ZIP as hash-matched to the retained publication record; human attribution is not a signature |
| `CONS-WIKI` | Pinned July 2026 Consensus hardware-wiki synthesis; secondary and pre-VFI |
| `WARN3` | Unattributed `ff_message3.txt`; incident claims unverified and recovery proposal rejected |
| `XARCH` | GV100, GP10x, Turing or another architecture; never direct GA100 proof |

### 24.2 Record machine and programming gates

| Field or assertion | Certainty | Sources and reasoning |
|---|---:|---|
| Main macro is addressable as 512 32-bit rows | 99% | `GA-HDR`, `GA-ENC`, accessors and retained raw captures agree. |
| FF format is chain `[4:0]`, type bit 5, block `[15:6]`, data `[31:16]` | 100% | Direct `GA-ENC` and `KATE`. The six-bit-chain interpretation in `ga100-fuse-re` is wrong. |
| Ascending replay; later same-chain/block FF record replaces the earlier payload | 99% | Direct `GA-ENC` decode/append logic and executed replacement evidence. |
| Chain `0x1f` and all-one physical rows are invalidating/spent forms | 99% | Direct `GA-ENC`. Public decoders that ignore this are incomplete. |
| Examined-family FF start is physical row 222 | 96% | `KATE`, both `RAW2` images and `NATIVE20B0` agree; the authoritative descriptor remains absent. |
| Rows 222–331 are the whole FF pool | 5% | This is only a third-party scan window; retained images and source contradict a hard end there. |
| Exact last allocatable FF row on an arbitrary GA100 image | 0% without that image and descriptor | The pool is shared: FF grows upward and IFF backward. In the retained image, row 487 is blank and the first live IFF starts at 488; `ga100_f.json`, reserve policy and a target-image collision proof are still missing, so this is not a portable endpoint. |
| IFF type, opcode values and multirow lengths | 99% | Direct `GA-ENC`; production-CMP applicability of every opcode remains separate. |
| Software-IFF route is non-OTP/volatile | 75% | `GA-ENC` uses SW override/`IFF_SW_FUSING` without normal PROGRAM; reset/power-cycle confirmation is still absent. |
| `IFF_RECORD.START/LAST` can move, erase or repair the physical OTP FF/IFF boundary | 0% | The live register can mirror the active physical-IFF interval and is repurposed for volatile software-IFF RAM redirection, but neither role changes the underlying OTP words or erases a physical type bit. |
| With software override/fusing inactive, `IFF_RECORD` can report the live active physical-IFF interval | 98% | Four CMP captures read `488–507`, matching their records; `NATIVE20B0` reads `490–507`, matching its 18-word suffix, and `NATIVE20B5` shadows read `488–507` without underlying rows. The interval is specimen-specific, not permission to allocate or proof of a universal endpoint. |
| The retained CMPGlitch row 303 is an IFF/type-bit canary | 0% | `XPATRIK` pre-burn row is zero and the documented burn is `0x00000401`, whose bit 5 is clear. |
| `WARN3` proves a separate later row-303 incident occurred | 10% | No author, card/session identity, raw word, full image or before/after capture accompanies it. It may describe an unretained event, but cannot be merged. |
| Retained rows 252/289 prove chain-to-`0x1f` invalidation | 0% | Their raw words decode as ordinary chain-2/block-22 and chain-2/block-77 records. |
| Glitch-window writes to `STATUS_OPT` are a demonstrated volatile override | 2% | `GA-HDR` marks relevant status views read-only; no positive capture exists and prior high-secure writes bounced. |
| GA100 RIR is eight 32-bit rows / sixteen 16-bit entries | 99% | Direct accessor and raw captures. |
| RIR entry is absolute bit address `[15:2]`, data bit 1, enable bit 0 | 99% | Direct GA100 source. The older generic scrambled encoder is inapplicable. |
| `0xffff` RIR entry is invalidated/spent | 98% | Direct invalidation source plus OTP monotonicity. |
| `0x0923` targets row 18 bit 8, data 1, enabled | 100% | Exact arithmetic. `GA-HDR` identifies it as primary `GLOBAL_POISON_DIS`. |
| Row 19 bit 8 is the redundant poison alias and bit 9 is control | 99% identity; 45% complete sense semantics | Direct `GA-HDR` names/aliases; full primary/redundant/control combination is unresolved. |
| `0x0923 -> 0x8fa7` is valid for the captured physical layout | 100% | `RE-AUDIT` exhaustively enumerated all 2,048 reachable supersets and replayed them. |
| `0x8fa7` is universal for 8 GB cards | 0% | Physical placement varies; another `20c2` report puts the target record at an unreachable row. |
| FUSECTRL/FUSEADDR/FUSERDATA/FUSEWDATA/DEBUGCTRL register model | 100% | Direct `GA-HDR` plus accessor use. |
| `CRC_STATUS=0x55` means both parsed halves are 5, “present/no errors” | 99% | Direct field definitions; this is status, not a payload checksum. |
| EFP, DFP, bypass and DSOV status addresses/fields | 99% | Direct `GA-HDR`. Their values are gates, not independent proof of write safety. |
| SBFE at `0x821108`, rows 0/1 bit 30 | 99% | Direct `GA-HDR`. |
| Secure-WDATA option at `0x82048c`, rows `0x14/0x15` bit 15 | 99% | Direct `GA-HDR`. |
| FUSEWDATA/FUSECTRL/FUSEOPT PLM addresses and masks | 99% | Direct `GA-HDR`; permissive access is necessary, not sufficient. |
| A favorable VFI state can expose a usable GA100 write state | 90% | `KATE` demonstrates related successful programming and functional results; exact executor/electrical detail is not public. |
| Pico's five-condition classifier proves write eligibility | 10% | It omits several status, PLM, raw-alias, controller/debug and electrical prerequisites. |
| Internal Ampere writer asserts GPU GPIO index 19 | 98% | Direct `GA-ENC` accessor source. |
| GPU GPIO 19 is Pico GPIO 19 or a known owner-accessible board point | 0% | Different namespaces; routing, polarity, voltage and programming-supply role are unresolved. |
| Checked-in GA100 FUB source documents spare-fuse use and bounds addresses to FPF rows `0xc0–0xdd` | 97% | Direct source/addendum. The row-only primitive also admits co-located `FPF_OVERLOCK_INFO`; this is not field authorization. |
| Exact `fub_ga100.bin` is proven built from that exact source | 65% | Loader/profile alignment exists; reproducible build/signing provenance does not. |
| FUB is a general arbitrary main-FF writer | 5% | Its source range and macro semantics contradict that interpretation. |
| Complete public, audited CMP170HX FF executor exists | 0% | Public code acquires/classifies VFI states but does not supply a complete specimen-bound executor. |
| Root `CMPGlitch.zip` is the byte-exact original recorded by the publication copy | 100% identity | Size and SHA-256 exactly match the retained note/page; `XPATRIK` human attribution remains non-cryptographic. |
| That original ZIP contains the successful RP2040 glitch firmware/executor | 0% | Its own `cmp_burn.md` says the firmware is not part of the release. |
| `CONS-WIKI` is authoritative for November 2026 permanent-fuse status | 0% | Its corpus freezes in July, is internally inconsistent after partial edits, and is superseded by later primary evidence. |

### 24.3 Memory and compute

Logical FF coordinates are field hypotheses; their effective physical rows are reconstructed per die.

| Field or assertion | Coordinate | Certainty | Sources and limitation |
|---|---|---:|---|
| `FBIO_DISABLE` | chain 1 bits 83–106 | 95% | `KATE` differential map and raw correlations; no official FF descriptor. |
| `FBPA_DISABLE` | chain 1 bits 107–130 | 95% | Same evidence; a separate consumer despite recurring equal masks. |
| `GPC_DISABLE` | chain 1 bits 131–138 | 97% | `KATE`, correlations and exact header width agree. |
| `TPC_GPC0..7_DISABLE` | chain 1, eight bits/GPC from bit 187 | 93% | `KATE` map and compute results; direct descriptor missing. |
| `PES_DISABLE` | chain 1 bits 251–274 | 91% | `KATE` map and GA100 topology source. |
| `FBP_DISABLE` | chain 1 bits 307–318; block 19 bits 3–14 | 98% | `RAW2` correlation and executed replacement evidence. |
| `ROP_L2_DISABLE` | chain 1 bits 319–342 | 95% | `KATE` map, expanded masks and failed-then-completed topology evidence. |
| Conventional `*_DEFECTIVE` aliases | rows/widths in `GA-HDR` | 99% identity | Direct aliases. Factory classification must be preserved even though failure mode is unknown. |
| GPC/TPC/three-PES closure | topology relation | 96% | Direct `GA-RM` floorsweep implementation; incomplete-plan boot evidence corroborates it. |
| HBM-site/FBP/FBPA/FBIO/ROP-L2/L2-NoC closure | topology relation | 94% | Direct `GA-RM` plus observed failure; one conflicting recursive branch is quarantined. |
| `0x420004c1` changes captured FBP `0x852 -> 0x840` | one FF word | 100% | Exact record arithmetic. |
| That word is a complete 80-GiB recipe | — | 0% | It changes only FBP and omits dependent memory masks. |
| `CFG1=0x02779000`, `LMR=0x28b`, target `0x1400000000` bytes form a coherent declaration | software configuration | 92% | Arithmetic/configuration agree; they cannot create healthy paths. |
| Nine of ten examined 8 GB specimens appeared 80-GiB-capable | reported sample | 75% | `KATE` states the screening result; it is not nine public burn logs. |
| Nine public, separately documented permanent/cold-cycle validations exist | reported sample | 0% | Only two examples are visibly documented; no public per-card evidence bundle establishes nine. |
| A particular owner card can sustain 80 GiB | per-card outcome | 0% before capture | Depends on raw defects, FF placement, RIR, HBM health and training. |
| Predicted or enumerated SM count proves stable extra SMs | per-card outcome | 20% | Count alone omits unit health, numerical correctness, issue rates and sustained load. |

### 24.4 PCIe, identity and ROM

| Field or assertion | Coordinate | Certainty | Sources and limitation |
|---|---|---:|---|
| `PCIE_DEVIDA` | chain 2 bits 593–608 | 98% | Exact extraction and `KATE` map. |
| `PCIE_DEVIDB` | chain 2 bits 609–624 | 96% | Exact extraction with fewer differentiating samples; `NATIVE20B0` FF replay matches its B shadow. `HULK-STATIC` establishes a consumer, not fuse necessity or feature role. |
| Gen3-disable field exists in chain 2 block 39 | bit 9 | 99% for tested option field | A later isolated cold-boot lab result restored bit 1 while clearing bit 9 and observed the option read zero; the older bit-1 ambiguity is superseded. Portability and complete Gen4 path remain separate. |
| `OPT_DISABLE_GEN3_SPEED` address | `0x820250` | 99% | Direct `GA-HDR`; `0x820580` is a distinct boot gate. |
| `MAGIC_D[25]` is Gen4 disable | chain 2 block 47 bit 3 | 97% | `KATE` differential/functional evidence plus direct header identity. Both native A100 shadows read `0x00200000` (bit 25 clear, bit 21 set); bit 21 is not thereby mapped. |
| MAGIC_D bits 19/22/26/28 are portable Gen4 prerequisites | one-card hypothesis | 30% | One-card correlation; exposed header region is reserved. |
| `PCIE_BOOT_GEN23_DISABLE` | chain 2 block 49 bit 6 | 96% | `KATE` map plus header. |
| `PCIE_BOOT_GEN3_DISABLE` | chain 2 block 49 bit 7 | 96% | `KATE` map plus header. |
| PCIe-lane-disable option exists and is two bits | option alias | 99% existence; 20% encoding | Direct header; it is not a 16-lane bitmap. |
| Clearing the known Gen4 bit alone guarantees 16 GT/s x16 | end-to-end result | 5% | Board, root port, equalization, firmware and training remain prerequisites. |
| GV100 `isCmpSku` boot predicate is unchanged on GA100 | inherited implementation | 45% | `XARCH` only; GA100 readers do not prove the same generated binding. |
| `FPF_SKU_CONVERSION` at `0x8242ec`, rows `0xbe/0xbf` bits 15:0 | FPF alias | 98% existence; 10% semantics | Direct `GA-HDR`; no behavioral consumer/encoding. |
| `FPF_TPC_ENABLED_COUNT0/1` at `0x8242f0/0x8242f4` | FPF alias | 98% existence; 20% boot semantics | Direct fields; interaction with FF topology unknown. |
| DEVID alone makes the board an A100 | product outcome | 0% | Identity, VBIOS, topology, rates, board wiring and policy are separate. |
| Audited GA100-path ROM is a retail CMP/A100 flash candidate | 104-ROM corpus | 1% | `BIN-AUDIT`: all are sim/emu/FPGA resources; none advertises `20c1/20c2`. |
| All 104 ROMs have bounded PCIR/BIT and valid legacy checksum | structure only | 99% | Exhaustive parser; this does not establish signature or board compatibility. |

### 24.5 NVLink, ECC, MIG and media

| Field or assertion | Coordinate/register | Certainty | Sources and limitation |
|---|---|---:|---|
| `NVLINK_DISABLE` | chain 1 bits 368–370 | 94% | `KATE` map plus GA100 width. |
| Three bits control IOCTRL groups, not twelve links | group topology | 96% | Direct `GA-RM` floorsweep topology. |
| `OPT_PERLINK_DISABLE` is 12 bits | `0x8207f0`; control `0x820820`; status `0x820c20` | 100% register identity/width | Direct `GA-HDR`. |
| Full NVLink control/status planes are 16 bits | control `0x8209b8`; status `0x820db8` | 100% register identity/width | Direct `GA-HDR`; do not conflate these with the 3-bit option/CP/defect plane. |
| Physical FF coordinate of per-link disable | unknown | 0% | No descriptor or validated differential map. |
| Kate's two modified 8-GB cards reported `NV12` topology | topology readout | 98% | Her November 10 blog includes the `nvidia-smi topo -m` output; topology alone does not prove trained traffic or bandwidth. |
| Kate's modified bridge carried trained traffic on 8-GB cards | end-to-end result | 60% | Her November 10 blog says the bridge works after U11/ROM changes but gives no traffic result. A separate November 16 report describes a trained link and bandwidth test without a figure or explicit card variant; the two observations must not be merged into one measured 8-GB result. |
| U11/ROM bypass is publicly reproducible | — | 0% | Exact audited procedure and board details are absent. |
| `ECC_EN` | `0x820228`; rows 6/7 bit 28 | 99% coordinate | Direct `GA-HDR`; `NATIVE20B0` reads both column data bits 1 and ECC option 1, whereas `CMPPAIR` reads column data 0. No isolated functional proof. |
| `ECC_EN_CONTROL` | rows 6/7 bit 29 | 99% identity; 35% sense semantics | Direct alias; complete sense rule absent. |
| ECC feature readouts/overrides and named DRAM/SRAM domains exist | runtime state | 99% address/bit identity | Direct `GA-RM` consumers; `FEATURE_READOUT` at `0x823814` has ECC_LTC/DRAM at bits 15/16. Both native A100 shadows read `0xef8ff100` and four CMP captures read `0xec8ff233`, all with those bits 1, despite CMP `OPT_ECC_EN=0`. These readout bits are not an ECC-function discriminator in this sample. |
| `ECC_EN` alone provides working end-to-end ECC | feature outcome | 5% | Initialization, scrub, domain gates, counters and correction are separate. |
| `SW_SMC_DISABLE` | `0x82029c`; rows `0xe/0xf` bit 11, control 12 | 99% identity; 40% MIG relation | Direct header; decisive GA100 consumer not recovered. |
| `SYS_PIPE_DISABLE` | chain 1 bits 372–379 | 94% | Later exact append, direct/status delta, PTOP and eight-pipe MIG report strengthen the original `KATE` mapping; one reported specimen is not population proof. |
| Clearing SMC/SYS_PIPE yields normal A100 MIG profiles | feature outcome | 10% | Runtime mode, GPC topology, VBIOS, firmware and reset policy also participate. |
| NVDEC(5), 2-bit NVENC register slots, NVJPG(1) and OFA option fields exist | option aliases | 98% register existence | Direct `GA-HDR`; NVENC slot names do not establish physical engines. NVIDIA documents production A100 without NVENC. |
| NVENC physical-ceiling inventory exists | `PTOP_SCAL_NUM_NVENCS` at `0x2244c`, `VALUE[4:0]` | 99% register identity; 0% unlock authority | Read-only population inventory; it is not a physical fuse coordinate or plan input. |
| Permanent main-FF coordinates for those media disables | feature-specific | 90% NVDEC bits 139–143; 88% paired NVJPG/OFA set {146,371}; 0% individual NVJPG/OFA attribution or NVENC | Later reported append, direct/status and workloads support the NVDEC coordinate and an inseparable NVJPG/OFA pair. Exact one-bit attribution and NVENC coordinate remain unknown. |
| `HS_DIS_NVDEC1..4` equal ordinary NVDEC floorsweep disables | inferred relation | 20% | Names imply high-security gates; normal consumer relation is absent. |
| `VP8_VP9_DISABLE` / control | rows `0x16/0x17` bits 1/2 | 97% mapping; 90% RM meaning | Direct header and GA100 consumer. |
| `NVENC_THROTTLE` at `0x820610` | register/consumer | 94% existence; 20% physical source | Direct RM read; no physical alias or FF coordinate. |
| Media option change guarantees functioning engines | feature outcome | 5% | Presence, firmware, clocks, licensing and defects are untested. |

### 24.6 Throughput, OC and other surfaced fields

| Field or assertion | Certainty | Sources and limitation |
|---|---:|---|
| Nine separate SM issue-rate selections exist | 98% | Direct `GA-RM`/header readout and override paths. |
| IMLA0–4/FMLA16/FMLA32/FFMA are multibit; DP is one bit | 98% | Direct definitions; “all nine = `0x5`” is structurally impossible. |
| DP speed select/control is row 6/7 bits 26/27 | 99% coordinate; 35% control/undo sense | Direct `GA-HDR`; `NATIVE20B0` reads `0/0`, `CMPPAIR` reads `1/0`, while their IFF suffixes match. The control bit remains invariant and has no isolated test. |
| SS0/SS1 reported IFF words and rows 484–487 are universally placeable | 95% words; 0% universal placement | A conditioned specimen supports the word/value pair, but the live IFF interval and collision/reserve checks control placement. Native `20b0` begins at 490; this does not authorize rows 484–487 on another die. |
| Permanent FF coordinates for the other eight rate selectors | 0% | No descriptor or validated differential map. |
| More SMs automatically gives A100-class throughput | 10% | Rates, clocks, firmware and VBIOS policy remain separate. |
| `FPF_OVERLOCK_INFO` exists at `0x8242f8`, rows `0xc0/0xc1` bits 3:0 | 98% existence | Direct header spelling and alias. |
| `FPF_OVERLOCK_INFO` is an OC-enable or its encoding is known | 10% | No behavioral consumer or experiment. Its sharing the FUB row range is not authorization. |
| CP-bin, Vmin, NAFLL, P-state and frequency policy exist | 95% existence | Broad direct GA100 source coverage. |
| Safe fuse-only OC recipe is known | 5% | No complete mapping, encoding, dependency or voltage/thermal validation. |
| `FEATURE_FUSES_OVERRIDE_DISABLE` rows `0x12/0x13` bit 20 exist | 98% existence; 35% boot effect | Direct header; it may be an irreversible override lockout. |
| `OPENGL_EN` / control rows 6/7 bits 18/19 | 96% mapping; 75% high-level meaning | Header plus Ampere diagnostic consumer. |
| `NVS_EN` / control aliases | 97% mapping; 90% RM label | Direct GA100 header/consumer; product enablement untested. |
| `VGX_EN` / control rows `0x16/0x17` bits 19/20 | 97% mapping; 90% RM label | Direct header/consumer; not proof of vGPU licensing/support. |
| Named display/head fuses can create functional display on GA100 | 5% | `GA-RM` explicitly configures GA100 as `Displayless`; names are inventory evidence only. |
| `HEVC_ENC_DISABLE`/`HEVC_DEC_DISABLE` aliases and RM consumers exist | 98% mapping; 20% end-to-end enablement | Direct rows `0x2e/0x2f` bits 29/31, but ordinary engine floorsweep, firmware and VBIOS policy remain. |
| `BAR1_SIZE` is a fuse-only ReBAR recipe | 10% | Register exists, but GA100 source assigns sizing to VBIOS/XVE/host-platform policy and supplies no physical map. |
| `MCHIP_EN` or NVLIPT reset-gate names provide an NVLink recipe | 5% | Direct names exist; no GA100 behavioral binding, physical map or safe sequence supports the inference. |
| Calibration/Vmin/SPEEDO/GC6/half-FBPA/LTC fields are safe OC/capacity shortcuts | 5% | Names and some high-level consumers exist; most mappings and dependencies do not, and wrong values threaten V/F or power-state stability. |
| Row-remapper and WPR/VPR aliases are performance unlocks | 0% | They are reliability/protected-region state and must be preserved. |
| BAR1, display, SR-IOV/vGPU, security/debug and ucode-key fields exist | 95% existence | Direct inventory; board/firmware usefulness is not established. |
| Security, anti-rollback, key or debug fuses belong in this feature transaction | 0% | They add brick/security risk and no requested feature has a demonstrated need. |

---

## 25. Goal strategies and tool sequence

### 25.1 Replace partial public tools with a state machine

A trustworthy implementation must separate these modes and artifacts:

1. **Acquire:** bind the physical label, full domain:BDF, UUID/serial, revision and VBIOS hash; require both drivers unbound; take two matching 512-row images, eight RIR rows, conventional aliases, option/control/status views, PCI config and controller/security state. Capture mode must not write WDATA, PROGRAM, SENSE or reset.
2. **Normalize:** retain physical rows, FF, IFF, RIR, conventional aliases and runtime shadows as different coordinate systems; retain unknown bits and read failures; never default missing data to zero.
3. **Reconstruct:** replay all rows in order, including null/invalidating records; find the observed FF/IFF boundary; reconcile logical output with option aliases and primary/redundant/RIR state; reject contradiction or truncation.
4. **Plan by feature:** derive targets from that specimen's defects and topology closure, preserve every neighbor, and separately report logical consistency, physical representability, row reserve and controller eligibility.
5. **Simulate every prefix:** produce the exact image after every possible interrupted prefix and label bootability/recoverability as proven, disproven or unknown.
6. **Validate reversibly:** on a fresh reproducible candidate, test reviewed shadow or bounded SW-IFF hypotheses before OTP. Volatile success validates topology only, not analog write safety.
7. **Seal a manifest:** hash the original image, maps, planner, expected image and every prefix; allowlist only that sequence; require independent topology and execution reviews.
8. **Execute fail-closed:** immediately recheck identity, image, controller idle, CRC halves, EFP/DFP/DSOV/bypass, SBFE, PLMs, secure WDATA, DEBUGCTRL/RWL, programming-enable condition and target row before each write. Log every MMIO transition; never auto-retry; full-readback and replay after each row.
9. **Verify:** preserve immediate post-write state before a separately reviewed re-sense/reset; then cold-cycle, recapture everything, compare only allowlisted physical changes and run feature-specific tests.

Main FF programming, FPF/FUB update, volatile SW-IFF load, OTP RIR update and re-sense/reset are five distinct operations. A tool that collapses them is not acceptable.

### 25.2 Voltage glitching to a write-capable state

| Item | Strategy |
|---|---|
| Likely gates | DSOV, EFP, DFP, bypass, SBFE, secure WDATA, WDATA/CTRL/OPT PLMs, secure fuse clock/JTAG permission, DEBUGCTRL/RWL, raw rows 0/1 aliases and RIR |
| Search | Bounded Pico shots; voltage code first, then one timing dimension at a time. Stop on unstable transport, CRC change, thermal drift or progressively deeper pulses. |
| Candidate proof | Stable BAR; controller idle twice; both CRC halves 5 twice; DSOV 0; EFP 1; coherent DFP/bypass/SBFE/PLMs/raw aliases; stable repeated full rows; known rail hand-back. |
| Preservation | Stop the campaign immediately; no driver, reset or rescan; retain build, command, serial, scope, temperature and full capture hashes. |
| Verdict | VFI acquisition and related GA100 writing are empirically supported; exact public executor/electrical eligibility is not. Do not guess a permanent “write-enable fuse.” |

### 25.3 Feature goal matrix

| Goal | Likely fields and prerequisites | Required checks and strategy | Current verdict |
|---|---|---|---|
| 80 GB HBM | `FBP_DISABLE`, `FBPA_DISABLE`, `FBIO_DISABLE`, `ROP_L2_DISABLE`; matching defects; HBM-site/L2-NoC closure; CFG1/LMR/size | Derive only from per-card defects; test address aliasing, retained/random patterns, DMA, thermal load and repeated cold boots over the whole 80 GiB | Demonstrated on related cards; no universal payload. Per-card OTP remains no-go before capture and reversible closure test |
| More SMs | `GPC_DISABLE`, eight `TPC_GPCn_DISABLE`, `PES_DISABLE`, defects; possibly unresolved FPF TPC counts | Preserve defective units, close every bundle, verify physical-unit coverage and numerical correctness per GPC; measure issue rates separately | Logical family is well mapped; target is die-specific. Never enable a factory-defective unit as a test |
| PCIe Gen4 x16 | `MAGIC_D[25]`, unresolved block-39 Gen3 field, boot Gen2/3 gates, lane option; board x16 mod, root port, SI/equalization | Reversible A/B; endpoint and root-port `LnkCap/LnkSta`, AER/equalization, load and cold boots | End-to-end evidence exists, but portable minimum fuse set does not. Never clear whole blocks/reserved MAGIC bits |
| NVLink | Three IOCTRL-group disables, defect state, 12-bit per-link option/control/status; routing/bridge, power safety, U11/ROM policy | Stop without per-link map and audited board path; require trained links, topology, bidirectional correctness/bandwidth, counters and cold boots | Kate shows `NV12` topology on two 8-GB cards and separately reports a trained-link test without a figure or card variant; exact public U11/ROM work and per-link FF map are missing |
| ECC | `ECC_EN`, control, feature overrides/readouts and all DRAM/SRAM domains | Establish initialization/scrub, current/pending, counters, corrected/uncorrected behavior and controlled correction evidence | Aliases are direct; complete enable recipe is unknown. Displayed “Enabled” is insufficient |
| MIG | `SW_SMC_DISABLE`/control, `SYS_PIPE_DISABLE`, GPC/pipe topology, possibly VGX/NVS/policy; RM/GSP/VBIOS/reset state | Compare known A100 reference; enumerate/create/destroy expected GI/CI profiles; test isolation and persistence | Not one fuse. One large GI/CI does not prove normal A100 MIG |
| NVDEC/NVJPG/NVENC/OFA | Ordinary disable, defect and CP fields; HS NVDEC gates; `VP8_VP9_DISABLE`; `NVENC_THROTTLE` | Recover physical FF map; distinguish every plane; verify discovery, firmware, clocks, codecs, errors and sustained work | Register existence is strong; permanent map and function are unconfirmed. Exclude from initial OTP |
| A100 DEVID/VBIOS | `PCIE_DEVIDA/B`, override gate, perhaps `FPF_SKU_CONVERSION`; exact signed board ROM and recovery programmer | Prove signature/board/HBM compatibility, driver binding, BARs, topology and rate policy; retain recovery | Separate high-risk project. The 104 audited ROMs are simulator resources, not flash candidates |
| OC/frequencies/full rate | Nine issue-rate selectors, DP conventional bit, `FPF_OVERLOCK_INFO`, bin/Vmin/NAFLL/P-state and VBIOS policy | Reversible rates/clocks first; benchmark every arithmetic class; validate voltage, thermals, HBM and throttling | Runtime controls exist; safe fuse-only OC recipe does not. Do not experiment by burning bin/Vmin |
| Other candidates | `OPENGL_EN`, `NVS_EN`, `VGX_EN`, HEVC, BAR1, SR-IOV/vGPU, display, MCHIP/reset gates, SKU/TPC counts, override-disable | Require a consumer, physical map and reversible test. GA100 is explicitly `Displayless`; BAR1 is VBIOS/XVE/host-driven; MCHIP is not proven NVLink policy | Header presence only. Preserve calibration/power/remapper state and keep WPR/VPR/security/debug/key/anti-rollback fuses out of scope |

For every goal, a field named `DEFECTIVE` is evidence to preserve, not a synonym for a user-selected `DISABLE` mask. Likewise, a register address is never converted to a physical fuse coordinate by ordering or visual similarity.

---

## 26. Final decision record

### What is supported now

- Build and operate the Pico 2 with corrected board selection.
- Run a bounded, classified VFI shot and tune it methodically.
- Recognize the difference between a favorable glitch and a programming window.
- Preserve a candidate and acquire the missing per-card evidence.
- Reconstruct a conservative offline memory/compute hypothesis.
- Audit and repair the capture/planner/execution tools.

### What is not supported yet

- Any exact permanent record for the four cards.
- Any FF append that depends on guessed row 487 or an inferred replacement for missing `ga100_f.json` bounds.
- Any `CMD_WRITE` until the CMP-specific meaning and safe control of internal GPU GPIO 19/programming-enable are established.
- Use of `ffcalc` or CMPGlitch output as direct burner input.
- Treating `IFF_RECORD.START/LAST` as a physical boundary repair or planning FF rows after an
  unexpectedly early valid bit-5 record.
- Treating the restored `gpcprobe` table or the July Consensus wiki as an authoritative GA100
  physical map or current VFI status source.
- A universal SENSE sequence after Pico success.
- Whole-block Gen4 MAGIC clearing copied from the reference die.
- Permanent NVLink, ECC, MIG or device-ID conversion as part of the first pass.
- The claim that an append-based restore is a guaranteed rollback.

### The next concrete input needed

For the selected first card, obtain and retain:

1. a clean-cold-boot two-pass 512-row capture;
2. a candidate-state two-pass 512-row capture;
3. all defect aliases listed in section 10.5;
4. full controller/gate/PLM/security state, twice;
5. complete raw RIR;
6. UUID/InfoROM/VBIOS/PCI identity and hashes;
7. exact Pico build and successful-shot record;
8. `PERLINK_DISABLE`, SW-SMC, feature-readout and SM issue-rate option/control/status state;
9. a reversible shadow-validation result for the proposed complete topology;
10. independent evidence resolving the FF/IFF bounds and GPIO-19 electrical role before execution-backend work.

With those artifacts, the next work product should be an **analysis-only, per-card manifest plus an independently implemented replay diff**, not a burn command. Permanent execution should remain disabled until the no-go items in section 18 are resolved.

---

## 27. Contradiction ledger, IFF calculation and four-card observation baselines

This section is the 2026-11-17 synchronization delta produced after the completed `private recovered source (location withheld)`
extraction, the initial query-only `ai-ws` session, the later zero-write Level-2 helper capture and the
evidence-preserved maintenance transition. The complete, source-by-source ledger is
[`research-evidence/ga100-public-rnd-contradictions-iff-live-audit-2026-11-17.md`](research-evidence/ga100-public-rnd-contradictions-iff-live-audit-2026-11-17.md).
That report is normative when an older paragraph in this runbook or a retained third-party file uses
different terminology. The retained third-party files remain unedited so that their mistakes remain
auditable.

### 27.1 What the initial metadata/query-only pass did—and did not do

The session used SSH, sysfs/procfs and PCI capability reads, `nvidia-smi`/NVML queries, and an
O_RDONLY availability probe of each sysfs PCI resource. It performed no GPU workload, reset, FLR,
unbind, module load, user-issued PCI/config/BAR or runtime-PM write, fuse-controller
command, RIR operation, flash or OTP program. NVIDIA driver/NVML queries were used; their internal
MMIO or wake behavior is not observable here and is not described as zero-MMIO.

The word **read-only** must therefore be qualified:

| Operation | Writes OTP? | Directly mutates controller/BAR/config? | Allowed in this busy-card pass? |
|---|---:|---:|---:|
| sysfs/PCI metadata and NVML query | no | no user-issued write; driver internals opaque | yes |
| curated BAR register load through an already-present safe mapping | no | no direct write, but ownership/wake risk remains | not installed during the initial pass; later completed through RAY helper |
| physical FF row read | no | **yes:** `FUSEADDR` plus `FUSECTRL.CMD_READ` | no |
| physical RIR read | no | **yes:** controller clear/address/read plus `DEBUGCTRL.RWL` | no |
| SENSE, software override, CP seed or SW-IFF load | no OTP in the intended path | **yes**, materially changes device state | no |
| PROGRAM/FF/RIR/FPF update | yes | yes | no |

`private recovered source (location withheld)` proves that a raw-row read writes `FUSEADDR` and
`FUSECTRL.CMD_READ`; `private recovered source` additionally toggles `DEBUGCTRL.RWL`. Consequently the requested
strict no-controller-write 512-row/RIR dump was impossible. `/dev/gpcprobe` was absent in the initial
pass. The tested
O_RDONLY sysfs-resource read method returned `EIO` on all four bound cards; this proves only that the
tested method returned no bytes, not that every possible BAR mapping mechanism is impossible. No
mmap, unbind, module-load or `/dev/mem` workaround was attempted in that initial pass. The later
integrated-helper and maintenance evidence is recorded in section 30.

### 27.2 Exact live identity and current state

The remote host was `ai-ws`, kernel `6.12.116+deb13-amd64`, remote Python 3.13.5, with NVIDIA
driver/firmware 615.71.09. Every CMP function was driver-bound and runtime-active.

| BDF | NVML index | UUID | PCI identity | Memory | NVML cores / derived SM | VBIOS |
|---|---:|---|---|---:|---:|---|
| `0000:01:00.0` | 0 | `GPU-e5c0668e-51da-3eb0-8fb9-77041e7dbc54` | `10de:20c2`, subdevice `10de:1585`, rev a1 | 65,536 MiB | 4,736 / 74 | `92.00.6D.00.0A` |
| `0000:41:00.0` | 1 | `GPU-c94e781c-4c48-2f9f-5fb8-a5b7cb0ed788` | same | 65,536 MiB | 4,736 / 74 | same |
| `0000:82:00.0` | 3 | `GPU-4d9ed7a5-e70f-a745-442c-6852eb063cd9` | same | 65,536 MiB | 4,736 / 74 | same |
| `0000:c1:00.0` | 4 | `GPU-b5e43db6-e080-be45-f5b1-898bfffadf0c` | same | 65,536 MiB | 4,736 / 74 | same |

NVML index 2 is a Blackwell card. This is direct proof that a tool which silently maps “GPU 0,”
enumeration position, CUDA device and BDF can act on or validate the wrong device. Every artifact
must carry the full domain:BDF and UUID; a physical label and VBIOS digest are still required for a
permanent maintenance session.

The 74-SM calculation has unusually strong support. NVML reports 4,736 GA100 cores; recovered RM
calculates core count from active TPCs, GA100 has two SMs/TPC and 64 FP32 cores/SM, and
`4736 / 64 = 74` SM (`37` TPC). This is the currently exposed state, not a defect map.

All four cards also showed:

- PCIe `LnkCap` and `LnkSta` 5 GT/s x16, `LnkCap2` only 2.5–5 GT/s, target 5 GT/s: current and
  advertised Gen2 x16;
- ECC current/pending Enabled and zero volatile/aggregate corrected/uncorrected counters;
- MIG current/pending Disabled, with one advertised `MIG 1g.64gb` profile: 63 GiB usable, 70 SM,
  five copy engines, no P2P, DEC, ENC, JPEG or OFA allocation;
- NVLink unsupported and PCIe-only topology;
- current graphics clocks 1455–1485 MHz across the snapshot, HBM clock 1728 MHz, reported maxima
  1695/1728 MHz and active power limit 150 W—policy observations, not OC-headroom evidence;
- no compute process at the instant queried, which is **not** used as evidence of exclusive ownership
  because the owner said the system was busy.

### 27.3 Live mismatches that are not fuse conclusions

| Apparent contradiction | Correct interpretation | Certainty |
|---|---|---:|
| sysfs `max_link_speed=2.5 GT/s` while the same link is currently 5 GT/s | collection/API mismatch; direct PCI config proves the current Gen2 state | 100% snapshot |
| 74 device SM versus 70 MIG-profile SM | whole-device active count versus profile allocation; the four-SM difference is not decoded | 100% quantities differ; 0% cause |
| 64 GiB device versus 63 GiB profile versus name `64gb` | reserved/profile memory plus deliberate naming/rounding; not evidence of a missing 1-GiB fuse | 99% |
| MIG disabled but profile enumerable | capability metadata can exist without active instances | 100% |
| ECC enabled and all counters zero | mode enabled plus no recorded errors; no injection/correction validation occurred | 100% |
| NVLink unsupported on a 12-link GA100 design | architectural maximum differs from product/board/firmware-effective availability | 100% current state; 0% board conclusion |
| all four expose 74 SM although predicted ceilings differ | a common software mask hides distinct latent defects | 100% |
| x16 but Gen2 | width and generation are independent; the capacitor change solved width | 100% |
| O_RDONLY sysfs-resource read returned `EIO` | no bytes through that method; not universal proof against mmap/maintenance access | 100% |

### 27.4 Hard-evidence IFF theory and exact retained-image calculation

The corrected model is one shared descriptor interval:

```text
S = MacroInfo.FuseRecordStart
E = MiscInfo.FuselessEnd / 32                 # merged GA100 macro
B = first r in [S,E] where row[r] != 0xffffffff and (row[r] & 0x20) != 0
    or E + 1 when no such row exists

[S,B)  = FF replay prefix, allocated upward
[B,E]  = IFF command stream, allocated backward
```

`S=222,E=511` is an empirical hypothesis consistent with the retained captures; it is not a recovered
`ga100_f.json` descriptor fact. Zero words between the FF frontier and IFF suffix are shared capacity,
not permanently typed rows. Internal zero holes before a later FF record are not append locations.

The exact FF format is chain `[4:0]`, type bit 5, block `[15:6]`, payload `[31:16]`. Replay is
ascending; later reachable `(chain,block)` wins; chain 0 is null; chain 31 is FF invalidation; an
all-one word is skipped before IFF-boundary detection. A current record can be extended in place only
when `(old_payload & ~new_payload) == 0`; otherwise a later complete record is needed. Before any
physical action, every row must satisfy `(old_word & ~new_word) == 0` over the **entire** candidate
image, not merely the next row.

For the retained image under that explicit `222..511` hypothesis:

```text
FF occupied prefix       222..292 = 71 words
blank shared interval    293..487 = 195 words
first live IFF B         488
active IFF               488..507 = 20 words / 9 commands
invalidated IFF          508..511 = 4 spent words
shared interval          222..511 = 290 words
```

The decoded active stream is:

| Rows | Operation |
|---|---|
| 488–489 | WRITE `0x000d568 = 0x0000ef8f` |
| 490–492 | MODIFY `0x008c2c0`, AND `0xff7fdffb`, OR `0x00802004` |
| 493–494 | WRITE `0x0088ff4 = 0xffffff8f` |
| 495–496 | WRITE `0x00122434 = 0x009a4000` |
| 497–498 | WRITE `0x001226b4 = 0x0003c000` |
| 499–500 | WRITE `0x001224b4 = 0xfc001fff` |
| 501–502 | WRITE `0x00122634 = 0x00000008` |
| 503–505 | MODIFY `0x0000020c`, AND `0xdffffff3`, OR `0x2000000c` |
| 506–507 | WRITE `0x0008d170 = 0xa0802007` |
| 508–511 | four IFF invalidations (`0xffffffff`) |

The spent all-one tail cannot become active commands without forbidden 1→0 changes. For this
**unchanged snapshot only**, the 71-word FF span, 24-word occupied/spent IFF suffix and recovered
five-row policy reserve give `71 + 24 + 5 = 100` out of 290, or 190 rows beyond the policy reserve.
The physical zero gap is 195 rows. This arithmetic is not a general candidate allocator: when an IFF
request is shortened or removed, the recovered encoder invalidates every surplus nonzero old IFF row
to `0xffffffff`. Those rows remain OTP-spent and, on the next scan, advance the FF-side frontier; none
is reclaimed. A correct planner must first materialize every proposed write/invalidation on a clone,
then recompute `B_final` (first live type-1 word, or `E+1`) and `F_final` (one past the last nonzero row
before `B_final`) and require `B_final - F_final >= reserve`. The recovered encoder checks capacity
*before* surplus invalidation, so an IFF-shrink/removal request can pass a stale undercount. The five
reserve rows are MATHS/IST software policy, not a GA100 format law. The second retained card's current
snapshot has FF through row 295, 192 blank rows and 187 after that policy reserve; it is likewise not a
portable future-allocation promise.

`IFF_RECORD` at `0x820050` is a live interval/control register, not the OTP storage that creates the
physical boundary. On all four owner cards it read `START=488,LAST=507` while `EN_SW_OVERRIDE=0` and
`IFF_SW_FUSING=0`; that exactly matches the active command interval in the retained image and is 95%
evidence that the register can report the latched active physical-IFF interval. Recovered
`SetSwIffFuses()` also overwrites START/LAST to select a software-IFF RAM redirection window after
enabling override; GA10x raw reads deliberately disable that window and hardware-fusing setup clears
it. A nonzero value alone is therefore neither redirection evidence nor physical-boundary authority.
A GA100 controller capture must retain entry/exit `EN_SW_OVERRIDE`, START/LAST and
`IFF_SW_FUSING`, require the two software controls inactive, and prove interval stability. Writing
START/LAST cannot erase a physical type bit or reclaim a spent OTP row. There is also no evidence for
a synthetic GA100 IFF CRC: the base GA100 calculator returns unsupported, Ampere ignores the argument,
and the explicit CRC machinery appears on Hopper. Main-macro `CRC_STATUS` is a different parser/ECC
status.

The recovered implementation is evidence, not certified tooling. It contains an IFF pre-bounds
index, unsigned exhaustion underflow, mutation before capacity validation, error-code/length type
confusion, a spare-row setter routed to the wrong private recovered source, an FF-only reserve bypass, row-by-row
programming before global illegal-clear validation, possible GA100 SW-IFF redirection, an empty-IFF
`E+1` overflow, a no-op generic SW-IFF verifier, and the shrink/removal capacity undercount above.

### 27.5 Master public-tool contradiction disposition

The detailed report gives path/line evidence and certainty for every item. This table is the compact
operational replacement:

| Source/tool | Wrong, contradictory or incomplete conclusion | Correct version |
|---|---|---|
| `170hx_tips` Gen3 code | claims a complete CP seed but omits FBP, FBPA, FBIO and ROP/L2; uses 16-bit NVLink and oversized ECC masks | seed every affected CP plane or refuse global override; NVLink group mask is 3 bits; ECC masks must follow the three defined register masks |
| `cmp170hx-ffcalc` | mixes logical FF and MMIO bit coordinates; fixed `222..486`; no IFF/invalidation; missing=zero; defects warn; count=capacity | separate coordinates; full-row replay and shared boundary; missing/defect mismatch hard-fail; prove complete topology and functional capacity |
| local `ffplan.py3` | rejects legitimate invalidations, fills absent blocks with zero, weak identity, calls logical transform complete | implement exact invalidation/IFF semantics; unknown stays unknown; bind specimen/session; logical success is non-operational |
| local `ffdump` | collapses fused/status planes and calls controller/config-mutating collection read-only | preserve each plane and label it non-programming but operationally mutating; use only in maintenance state |
| `170hx-rir-tool` | mutates before complete preflight, restores debug imprecisely, reports `/8`, truncates input, overstates readiness | full non-mutating preflight, exact restore/freeze on surprise, 16 entries, reject range/mismatch, narrow gate labels only |
| JRex gist | treats runtime override as permanent closure, misnames secure-write policy as damage, mixes BDF/device 0, conflates NVLink widths | DSOV/PLM/CP/security are separate; bind exact device; keep 3/12/16-bit NVLink planes distinct |
| `ga100-fuse-re` | six-bit chain, `222..331` pool, equal masks=same field, universal RIR rewrite, `0x820580` main Gen3, one FBP word=80 GiB | bit 5 is IFF; full shared interval; FBIO/FBPA/ROP-L2 are distinct; RIR is per layout; main Gen3 is `0x820250`; one FBP word is only FBP |
| CMPGlitch `ff_dump.py` | warns and proceeds, one fixed-range pass, incomplete decoder, zero holes called free | hard preflight, two complete passes, exact replay/IFF, frontier plus collision proof |
| CMPGlitch `ff_burn.py` | incomplete gates, mutable precheck, arbitrary row/word, stale prompt, raw-only verification, no-op called harmless | immutable signed manifest, global preflight immediately before action, prefix-safe plan, replay plus cold functional verification; every pulse consumes OTP |
| CMPGlitch derive scripts | missing defects/blocks=zero, omit dependencies, newest file=identity, fixed rows | missing blocks/defects hard-fail; include PES/ROP/L2 and closure; hash-bound identity; allocate from reconstructed image |
| CMPGlitch PCIe/NVLink | burns both unresolved Gen3 candidates, calls three groups links, uses one-card reserved MAGIC bits | unresolved fields remain excluded; distinguish IOCTRL groups/per-link/control; only MAGIC_D bit 25 has direct Gen4 meaning |
| CMPGlitch restore | calls later append a rollback to pre-burn physical state | OTP cannot be restored; a later logical supersession may be possible only with capacity and intact parser/access |
| CMPGlitch final/aux tools | mixes BDF with device 0, accepts weak thresholds, active tests, whole-register CYA writes and false causal inference | exact target identity, exact Gen4 x16 checks, separated passive/active validation, field-masked reversible experiments only |
| Pico classifier | calls option PLM “both PLMs,” equates phenotype with eligibility, mutates override without CP seed, ignores supplied baseline | read WDATA/FUSECTRL/option PLMs separately; classifier result is only a phenotype; observation does not mutate; require baseline/stability |
| Pico docs | DSOV or spare field is enough; link loss means too-deep glitch; Pico 2 W is RP2350B; 14% is portable | complete gate/electrical matrix; loss is ambiguous; official Pico 2/2 W are RP2350A; timing is setup-specific |
| current Kate `ga100vfi` | direct-indicator set omits EFP/BYPASS | add indicators, but current `Unproven` eligibility is appropriately conservative and no burner is supplied |
| `gpcprobe` table | wrong lane/per-link/spare widths and wrong main Gen3 name | lane control is 2 bits, per-link 12, spare 32; `0x820250` is main Gen3, `0x820580` boot gate |
| Consensus wiki | July 10-GB survey closes programming, >70 SM, Gen3/4, NVLink and identity | later VFI evidence supersedes those closures; the wiki remains useful history, not 8-GB fuse authority |
| `ff_message1/2/3` | option samples called full dump; RIR `/8`; narrow gates overcalled; START/LAST proposed as physical repair | option data is one plane; RIR `/16`; gates are necessary only; START/LAST is live interval metadata/control also used for volatile redirection, and cannot repair OTP |
| recovered NVIDIA source | sometimes treated as a complete safe executor | it is highest-grade record-machine evidence but has the defects listed above and lacks the GA100 descriptor and CMP electrical proof |

No public output is direct burner input. The corrected rule is: **a register address proves a field
exists; a decoder proves how its implementation interprets bits; only complete same-specimen
before/after evidence plus dependency and functional validation can support a feature conclusion.**

### 27.6 Goal disposition after the live pass

| Goal | What the live data establishes | Required next evidence | Present decision |
|---|---|---|---|
| 80 GiB | exactly 64 GiB is exposed on every card; ECC mode is on; physical FF/RIR is captured | FBP/FBPA/FBIO/ROP-L2 defect/control/status decode, HBM-site/L2-NoC closure and no-fold memory test | blocked; raw evidence exists but no validated per-card payload |
| more SMs | 74 exposed SM/37 TPC on each | per-card GPC/TPC/PES/SYS_PIPE defects and complete topology; numerical/stress validation | predicted 112/124/124/126 remain hypotheses |
| Gen4 x16 | width x16, endpoint/current Gen2 | four distinct generation fields, VBIOS/RM policy, root port, equalization and SI | separate later project |
| NVLink | no effective/trained link | 3-bit group, 12-bit per-link, 16-bit status/control, board/power/connector/ROM/firmware path | no fuse-only plan |
| ECC | current and pending already Enabled, counters zero | injection/correction/scrub and newly exposed memory-domain tests | do not burn ECC merely to “enable” it |
| MIG | mode disabled; one restricted profile is enumerable | SW-SMC, SYS_PIPE, topology, VBIOS/firmware/profile policy and reset-aware testing | not a one-bit target |
| media | current profile allocates no media | effective status/defect/CP plus physical presence, firmware and functional tests | unknown; field existence is not engine proof |
| A100 ID/VBIOS | still `20c2:1585`, CMP VBIOS | both device-ID planes, signed board-compatible ROM, subsystem/topology/policy alignment | separate high-risk conversion |
| OC/frequency | current driver/VBIOS policy only | reversible offset/power-limit tests, VBIOS tables and V/F/thermal characterization | keep Vmin/bin/NAFLL/calibration fuses out |

The initial passive pass could not determine whether a VFI state was present. The later Level-2
capture did acquire EFP, DFP, bypass, DSOV, SBFE and selected privilege aliases on all four cards, but
those values are necessary observations rather than proof of a writable glitch state. Physical MAIN
rows and RIR are now captured, but program-source/electrical state and validated card-specific defect
closure remain absent. The four distinct MAIN hashes prove that identical public/controller state
does not imply identical factory state.

### 27.7 Replacement observer and planner boundary

`170HX-RAY.py` was the canonical standard-library-only Python 3.9–3.15 CLI at
this historical snapshot; its later final pre-XRAY tree is in the
[verified RAY archive](release-backups/pre-xray-3.7.0-2026-11-23/170HX-RAY-3.7.0-pre-XRAY.tar.gz).
[`ga100_readonly_audit.py`](ga100_readonly_audit.py) remains frozen as the audited v1.0.3 predecessor.
RAY keeps five capability levels inside one distribution: `passive`, `bar-read`, requested-default
`semantic-read`, `volatile-write`, and `otp-write`. Legacy `read-write` aliases the offline-only
volatile level; access spelling `full-write` aliases OTP readiness. This does **not** mean that the
release exposes a generic write primitive. Semantic-read requires the integrated ABI-5 helper and an
unbound maintenance state; volatile `apply` is dry-run; OTP `full-write` always stops at
`EOPNOTSUPP`. Standalone manifests, nonempty operations and execution are refused. Missing rows,
fields, defects and dependencies remain unknown and yield an empty operation list, never an inferred
zero.

Query-only NVML/`nvidia-smi` is permitted in passive mode on an already-active inference GPU. It
launches no CUDA workload and invokes no setter, but RM/GSP locks, MMIO and wake behavior are opaque,
so RAY records internal side effects as `not_provable`. This is materially different from issuing
`FUSEADDR`/`FUSECTRL.CMD_READ` or toggling `DEBUGCTRL.RWL`: those mutate global controller state and
have no demonstrated lock shared with the proprietary driver. They require an unbound maintenance
window and an atomic kernel-side transaction. The restored upstream `gpcprobe` supplies only
INFO/READ32, omits PCI domain and controller locking, uses a wrong 64-bit BAR test and assumes 16 MiB.
RAY's integrated GPL helper fixes those defects and exposes only allowlisted reads plus atomic
MAIN/RIR observation. Section 29 specifies ABI 5 and its no-OTP boundary.

Historical one-time reproduction commands are retained below. The listed evidence paths are already
occupied. The Python tool uses exclusive creation for its own outputs; shell redirection does not, so
enable shell `noclobber` and choose fresh dated output paths before reproducing them.

```sh
set -o noclobber

# Offline safety/decoder/planner checks; also pass under optimized Python.
python3 170HX-RAY/170HX-RAY.py self-test

# Full machine schema, fields, five-level policy and goal blockers.
python3 170HX-RAY/170HX-RAY.py schema \
  --output research-evidence/170hx-ray-schema-2026-11-17.json

# Historical metadata capture command; use a fresh output name on reproduction.
RAY_SHA=$(shasum -a 256 170HX-RAY/170HX-RAY.py | awk '{print $1}')
ssh ai-ws "python3 - capture --access semantic-read --owner-busy --backend metadata \
  --passes 3 --invoked-source-sha256 $RAY_SHA" \
  < 170HX-RAY/170HX-RAY.py \
  > research-evidence/170hx-ray-ai-ws-capture-2026-11-17.json

# Offline example only: retained third-party image, explicit empirical bounds and provenance.
python3 170HX-RAY/170HX-RAY.py analyze-rows \
  research-sources/ga100-fuse-re/artifacts/ga100-fuse-dump-2026-10-02.json \
  --card GPU2 --fuseless-start 222 --fuseless-end 511 \
  --sparse-policy reject --row-view unknown \
  --provenance 'retained third-party GPU2; empirical bounds; SW-IFF state unknown; not owner hardware' \
  --rir-input research-sources/ga100-fuse-re/artifacts/ga100-fuse-dump-2026-10-02.json \
  --rir-card GPU2 \
  --rir-provenance 'same retained third-party artifact; one RIR pass only; not owner hardware' \
  --output research-evidence/170hx-ray-retained-analysis-2026-11-17.json

# Evidence-gated, per-card plan; operations remain empty and executable=false.
python3 170HX-RAY/170HX-RAY.py plan \
  research-evidence/170hx-ray-ai-ws-helper-bar-read-2026-11-17.json \
  --output research-evidence/170hx-ray-plan-2026-11-17.json

# Hash/integrity validation only; never touches a GPU.
python3 170HX-RAY/170HX-RAY.py apply research-evidence/170hx-ray-plan-2026-11-17.json \
  --access volatile-write --output research-evidence/170hx-ray-apply-dry-run-2026-11-17.json

# Confirmation-only/readiness path. No OTP backend exists.
python3 170HX-RAY/170HX-RAY.py full-write \
  research-evidence/170hx-ray-plan-2026-11-17.json --access otp-write \
  --output research-evidence/170hx-ray-full-write-readiness-2026-11-17.json
```

The streamed source passed `self-test` on remote Python 3.13.5. It passed compile/self-test on local
Python 3.14 and 3.15, passed again under `python -O`, and parsed with Python 3.9's grammar. A Python
3.9 runtime was not installed locally, so 3.9 is syntax/static compatibility rather than a claimed
executed runtime. The exact tested source SHA-256 is recorded in the synchronized source index.

Retained historical and current RAY artifacts are:

- [`170hx-ray-ai-ws-capture-2026-11-17.json`](research-evidence/170hx-ray-ai-ws-capture-2026-11-17.json):
  four metadata-only cards, zero direct user MMIO writes, zero controller read commands, driver-query
  side effects explicitly `not_provable`, requested semantic-read/effective passive, every goal blocked;
- [`170hx-ray-schema-2026-11-17.json`](research-evidence/170hx-ray-schema-2026-11-17.json):
  curated observations, mechanical direct-header aliases, complete IFF/RIR machine schema, logical
  field catalog, goal dependencies and five-level contract;
- [`170hx-ray-ai-ws-helper-bar-read-2026-11-17.json`](research-evidence/170hx-ray-ai-ws-helper-bar-read-2026-11-17.json):
  immutable RAY 3.0 two-pass allowlisted helper capture, reclassified as Level-2 `bar-read`; 1,208
  reads, zero device-MMIO writes/controller/OTP commands, and identical four-card `IFF_RECORD=488..507`
  with software override/fusing inactive;
- [`170HX-RAY-3.0.0-ai-ws-source.py`](research-evidence/170HX-RAY-3.0.0-ai-ws-source.py):
  deployed 3.0.0 source snapshot recovered from `ai-ws`, SHA-256
  `4f293d84c6cdc3968affb3b04a0c98ea2ac6c923a028aefada9e582d4b2aa8e7`; it matches the capture's
  version/register/ABI surface, but the JSON has no source hash and the recovered timestamp is later,
  so this is high-confidence provenance rather than a cryptographic source-to-capture binding;
- [`170hx-ray-ai-ws-maintenance-attempt-2026-11-17.md`](research-evidence/170hx-ray-ai-ws-maintenance-attempt-2026-11-17.md):
  exact evidence that NVIDIA unbind stalled before the helper physical transaction, plus recovery and
  clean-retry requirements;
- [`170hx-ray-retained-analysis-2026-11-17.json`](research-evidence/170hx-ray-retained-analysis-2026-11-17.json):
  complete supplied-vector replay under explicit empirical bounds, row 293 first observed zero after
  the FF frontier, first live IFF at 488, 195-row observed gap, complete IFF parse, uncertified
  physical/SW-IFF provenance, final-frontier capacity scan, all 30 catalog entries without missing-
  block zero fill, all 547 direct-header alias groups as unassembled pieces, and a conditional cloned
  post-RIR conventional-fuse sense view. RIR is not applied to or used to re-decode FF/IFF; a target
  inside the descriptor FF/IFF interval is flagged anomalous under the recovered GA100 model. The
  matching BDF binds the two retained inputs, but one RIR pass and no atomic-
  helper attestation mean that neither the derived view nor any field decode has planning authority;
- [`170hx-ray-plan-2026-11-17.json`](research-evidence/170hx-ray-plan-2026-11-17.json) and
  [`170hx-ray-apply-dry-run-2026-11-17.json`](research-evidence/170hx-ray-apply-dry-run-2026-11-17.json):
  per-card evidence/blocker manifests with zero physical operations, canonical integrity hash, and an
  offline `INTEGRITY_ONLY_BLOCKED` dry run;
- [`170hx-ray-full-write-readiness-2026-11-17.json`](research-evidence/170hx-ray-full-write-readiness-2026-11-17.json):
  blocked OTP lifecycle/readiness report, no backend invocation and zero writes.

### 27.8 Synchronized decision

The public/register baselines and certified physical MAIN/RIR images are now known with high
confidence. Each card has two complete matching 512-row MAIN and eight-word RIR passes with physical
view provenance, stable software-IFF controls and exact restoration. The next step is offline
card-specific replay and closure of option/CP/status/defect/security dependencies. Every feature
target remains analysis-only and `executable:false` until those interpretations, descriptor bounds,
electrical qualification and a separate safe executor exist.

---

*The first sysfs unbind stalled before any MAIN/RIR ioctl. After the authorized reboot, the corrected
maintenance procedure captured all four cards with the ABI-5 observation helper. It issued only the
narrow controller/RWL writes required for reads and exact restoration; no `FUSEWDATA`, `CMD_WRITE`,
firmware flash or OTP program was performed. See section 30.*

## 28. Complete GA100 FF/IFF machine model

This section is the canonical FF/IFF specification for this project. It replaces fixed-row public-tool
assumptions and the earlier shorthand capacity equation. It reconstructs the machine from direct GA100
headers, the GA100-selected recovered NVIDIA encoder/accessor paths, and arithmetic over the retained
512-row image. It is a format and validation model, not a burn recipe.

### 28.1 Evidence boundary and terminology

Three similarly named concepts must remain separate:

- **FF** means fuseless-fuse records. They write 16-bit blocks of logical JTAG-chain state.
- **Fuse IFF** means variable-length early-reset register-patch records stored at the high end of the
  same descriptor-defined interval.
- **PBUS IFR** means the init-from-ROM execution engine exposed through `PBUS_IFR_STATUS*`,
  `PBUS_IFR_ERROR`, and `PBUS_IFR_INFO0`. Its status helps establish whether early-init execution ran,
  but it is not the physical IFF row array and a clear error register does not prove intended effects.

| Claim class | Certainty | Basis |
|---|---:|---|
| FF/IFF word fields and GA100 SET_FIELD IDs | 100% | Literal GA100 `private recovered source (location withheld)` definitions. |
| FF upward / IFF backward shared interval | 100% | Recovered GA100-selected FF/IFF encoders. |
| First non-all-one type-1 word is the boundary | 99% | Repeated recovered encode/decode implementation; the authoritative descriptor is absent. |
| Exact GA100 interval bounds | Unknown | Missing `ga100_f.json`; `222..511` is an empirical retained-image hypothesis. |
| SET_FIELD page bases | 97–99% | Direct GA100 block ranges plus recovered inherited mapping and address construction. |
| Retained-image decode | 100% conditional on the supplied words and `S=222,E=511` | Reproducible arithmetic; physical/SW-IFF provenance is not certified. |
| No synthetic GA100 IFF CRC should be supplied | 95% | Base calculator unsupported, Ampere argument unused, explicit implementation Hopper-only. |
| Safe physical programming sequence | 0% complete | Electrical, descriptor, prefix-recovery, per-card row/RIR and controller-ownership evidence remain missing. |

Primary anchors are GA100 `private recovered source (location withheld)`, `private recovered source.{h,cpp}`,
`private recovered source (location withheld)`, `private recovered source (location withheld)`, `private recovered source (location withheld)`,
`private recovered source:66-84`, `private recovered source (location withheld)`,
`private recovered source (location withheld)`, `private recovered source (location withheld)`, and RM
`bus_gm107.c:3825-3871`.

### 28.2 Source selection and one shared interval

GA100 selects `private recovered source`, `private recovered source`, and base `private recovered source (location withheld)`; FF and IFF receive
the same descriptor bounds:

```text
S = MacroInfo.FuseRecordStart
E = MiscInfo.FuselessEnd / 32          # merged Ampere macro

B = first r in [S,E] where
      rows[r] != 0xffffffff
      and (rows[r] & 0x20) != 0
    otherwise E + 1

F = 1 + last r in [S,B) where rows[r] != 0
    otherwise S
```

Therefore:

```text
[S,F)  consumed FF-side prefix
[F,B)  currently appendable zero suffix
[B,E]  physical IFF suffix

(F-S) + (B-F) + (E-B+1) = E-S+1
```

The last term includes live commands, continuation words, typed NULLs and invalidations. Exact
`0xffffffff` is skipped while finding `B`, but it is nonzero and advances `F` if it lies before the
new boundary. Internal zero holes before a later nonzero FF record are not append points. Zero rows
after `B` are IFF NULL records, not shared FF space. Any live bit-5 word fixes the boundary even when
its opcode later proves invalid.

The missing `ga100_f.json` prevents authoritative numeric bounds. `S=222,E=511` is a strong
retained-image hypothesis, not a universal constant.

### 28.3 FF format, replay and monotonic updates

```text
bits  4:0   chain_id
bit     5   type: 0=FF, 1=IFF
bits 15:6   10-bit block_index
bits31:16   16-bit payload
```

Replay scans upward. Chain 0 is NULL; chain `0x1f` is the FF invalidation form, whose other bits need
not all be one. Later reachable `(chain,block)` records replace earlier payloads. An existing record
can be extended in place only when:

```text
old_data & ~new_data == 0
```

Otherwise a later complete record is required, including a zero-payload record when logically
replacing an older nonzero payload. For every complete physical word:

```text
illegal_clear = old_word & ~new_word
burn_mask     = new_word & ~old_word

require illegal_clear == 0
require new_word == old_word | burn_mask
```

This proof covers the entire proposed 512-row image before any pulse. A logical diff or append list is
not enough.

### 28.4 IFF grammar and strict parsing

The first word has opcode `[4:0]` and normally the IFF marker at bit 5. Continuation words are opaque
data and must never be decoded independently.

| Opcode | Name | Total words | GA100 disposition |
|---:|---|---:|---|
| `0x00` | NULL | 1 | Skipped; a typed NULL has bit 5 set. |
| `0x1b` | POLL_DW | 3 | Generic parser recognizes the length; GA100 encoder rejects emission. |
| `0x1c` | MODIFY_DW | 3 | Command, AND mask, OR mask. |
| `0x1d` | WRITE_DW | 2 | Command, data. |
| `0x1e` | SET_FIELD | 1 | Compact page-relative masked field update. |
| `0x1f` | INVALID | 1 | Canonical invalidation is `0xffffffff`. |
| other | Unknown | Unknown | Stop; never guess a length or resynchronize. |

A truncated command, unknown opcode, missing type bit or malformed operand is not partial success.
RAY also marks POLL_DW forensics-only/invalid for a GA100 plan. This is deliberately stricter than the
recovered `private recovered source` constructor, which only warns when bit 5 is clear; silicon handling of that case
is unconfirmed.

WRITE/MODIFY address decoding is:

```text
address = ((command >> 6) & 0x003fffff) << 2
```

The address must be dword-aligned and lies in `0x000000..0xfffffc`. Bits `[31:28]` are outside the
header's `[27:6]` address field and are unconsumed by the recovered decoder. Report them as
noncanonical/unknown; the available evidence does **not** prove a silicon-reserved-bit rule.

MODIFY applies `new = (old & and_mask) | or_mask`. Addressability never by itself proves that a write
is safe or sufficient on CMP firmware.

### 28.5 SET_FIELD encoding and every GA100 space

```text
fieldspec = (word >> 6)  & 0x7f
bit_index = (word >> 13) & 0x1f
space     = (word >> 18) & 0x0f
offset    = (word >> 22) << 2

width = floor(log2(fieldspec))
value = fieldspec & ((1 << width) - 1)
mask  = ((1 << width) - 1) << bit_index

new = (old & ~mask) | (value << bit_index)
absolute_target = space_base[space] | offset
```

The highest set `fieldspec` bit is the width marker and lower bits are the value. `fieldspec=0` is
invalid. `fieldspec=1` is a header-defined zero-bit/no-op encoding; it is not a useful operation and a
planner must not invent it. Width is 0–6. Require `space<=0xd`, `offset<=0xffc`,
`bit_index+width<=32`, a target inside the direct block range, and a reviewed register/field allowlist.

| ID | GA100 name | Page base | Direct valid range | ID certainty | Base certainty |
|---:|---|---:|---:|---:|---:|
| `0x0` | `NV_PMC_0` | `0x000000` | `0x000000..0x000fff` | 100% | 99% |
| `0x1` | `NV_PBUS_0` | `0x001000` | `0x001000..0x001fff` | 100% | 99% |
| `0x2` | `NV_PEXTDEV_0` | `0x101000` | `0x101000..0x101fff` | 100% | 99% |
| `0x3` | `NV_PCFG_0` | `0x088000` | `0x088000..0x088fff` | 100% | 99% |
| `0x4` | `NV_PCFG1_0` | `0x08a000` | `0x08a000..0x08afff` | 100% | 99% |
| `0x5` | `NV_PPRIV_SYS_0` | `0x122000` | `0x122000..0x1227ff` | 100% | 97% |
| `0x6` | `NV_XP3G_0` | `0x08b000` | `0x08b000..0x08bfff` | 100% | 99% |
| `0x7` | `NV_XP3G_1` | `0x08c000` | `0x08c000..0x08cfff` | 100% | 99% |
| `0x8` | `NV_XP3G_2` | `0x08d000` | `0x08d000..0x08dfff` | 100% | 99% |
| `0x9` | `NV_XP3G_3` | `0x08e000` | `0x08e000..0x08efff` | 100% | 99% |
| `0xa` | `NV_PTRIM_7` | `0x137000` | `0x137000..0x137fff` | 100% | 99% |
| `0xb` | `NV_PVTRIM_0` | `0x00e000` | `0x00e800..0x00ffff` | 100% | 97% |
| `0xc` | `NV_PTRIM_8` | `0x138000` | `0x138000..0x138fff` | 100% | 99% |
| `0xd` | `NV_PGC6_0` | `0x118000` | `0x118000..0x118fff` | 100% | 97% |

IDs and names are literal GA100 `private recovered source (location withheld)`. Bases combine direct GA100 block ranges with
recovered GM10x/GP10x/GV100 mapping and `base|offset` construction. PVTRIM demonstrates the range
trap: its IFF page is aligned to `0xe000`, but the block begins at `0xe800`. PPRIV_SYS also occupies
only half a page. Legal space ID plus page offset is therefore insufficient.

Recovered GV100 diagnostic code mislabels ID 5 as `NV_PTRIM_8` while using the correct
`NV_PPRIV_SYS` address. The direct GA100 name and address resolve this as a label bug, not an
alternative mapping.

### 28.6 Backward allocation, reuse and invalidation

The recovered allocator starts at `currentRow=E` and moves down:

1. Take the last still-unplaced desired command.
2. Compare its words in reverse against physical words ending at the cursor.
3. If all old ones remain ones, place/reuse it there.
4. If any word requires 1→0, invalidate the current nonzero row to `0xffffffff`, decrement the
   cursor, and retry the same command earlier.
5. Write a multiword command backward while descending so final ascending order remains
   command-first followed by continuation words.
6. Preserve desired execution order. A later command already present cannot be reused ahead of an
   earlier missing command.
7. Invalidate surplus old IFF rows after placing the requested stream.

All-one rows are spent and cannot become ordinary commands without illegal clears.

### 28.7 Correct capacity proof and the recovered shrink/removal bug

The old shorthand `FF_span + requested_IFF_rows + reserve <= interval_size` is unsafe. The recovered
encoder validates `newRows + (F-S) + reserve` **before** invalidating surplus old IFF. A shorter or
empty requested stream can pass, then spend old rows that the check treated as if reclaimed.

A correct planner must clone the entire image, apply every intended extension and invalidation, reject
every `old & ~new != 0`, and only then rescan:

```text
B_final = first live non-all-one type-1 row, else E+1
F_final = one past the last nonzero row in [S,B_final), else S
gap_final = B_final - F_final

require gap_final >= policy_reserve
```

Every `0xffffffff` before `B_final` advances `F_final`. Consequences:

- shortening IFF does not automatically reclaim capacity;
- removing all live IFF can leave the entire old suffix spent, with `B_final=E+1`, `F_final=E+1`,
  and zero reclaimed gap;
- a shorter surviving suffix can have invalidated old rows drive `F_final` up to `B_final`;
- capacity is a property of the fully materialized post-image, not logical command count.

The default reserve of five rows is recovered MATHS/IST/Bug 2737459 policy, not GA100 format.
`private recovered source (location withheld)` routes the setting to FF while IFF performs its own aggregate
check, and FF-only requests can bypass IFF collision checking. A safe planner uses one immutable
global policy and validates every intermediate programming prefix as well as the final image.

### 28.8 Exact retained-image result

Conditional on empirical `S=222,E=511`:

```text
FF occupied prefix       222..292 = 71 words
F                         293
blank shared interval    293..487 = 195 words
first live IFF B                488
active IFF               488..507 = 20 words / 9 commands
invalidated IFF          508..511 = 4 spent words
physical IFF suffix      488..511 = 24 words
shared interval          222..511 = 290 words

71 + 195 + 24 = 290
```

| Rows | Decoded operation |
|---|---|
| 488–489 | WRITE `0x000d568 = 0x0000ef8f` |
| 490–492 | MODIFY `0x008c2c0`, AND `0xff7fdffb`, OR `0x00802004` |
| 493–494 | WRITE `0x0088ff4 = 0xffffff8f` |
| 495–496 | WRITE `0x00122434 = 0x009a4000` |
| 497–498 | WRITE `0x001226b4 = 0x0003c000` |
| 499–500 | WRITE `0x001224b4 = 0xfc001fff` |
| 501–502 | WRITE `0x00122634 = 0x00000008` |
| 503–505 | MODIFY `0x0000020c`, AND `0xdffffff3`, OR `0x2000000c` |
| 506–507 | WRITE `0x0008d170 = 0xa0802007` |
| 508–511 | Four `0xffffffff` invalidations |

For this unchanged image, the five-row policy leaves `195-5=190` rows beyond reserve. The equivalent
`71+24+5=100 of 290` arithmetic is descriptive only; it must not be generalized to a replacement or
shrink. Row 487 is blank shared capacity here, not a portable endpoint. The second retained image has
FF through 295, 192 current blanks and 187 after the same policy reserve; neither image says anything
conclusive about the owner's four dies.

### 28.9 Live IFF interval register and software-IFF redirection

`NV_FUSE_IFF_RECORD` at `0x820050` contains 9-bit `START[8:0]` and `LAST[24:16]`. It is a live
interval/control register, not the OTP row array. The four-card Level-2 capture observed
`0x01fb01e8` (`START=488,LAST=507`) on every card while `EN_SW_OVERRIDE=0` and
`IFF_SW_FUSING=0`. That interval exactly matches the active physical commands in the retained image
(488–507; 508–511 are invalidations). The raw observation and field decode are 100% certain; the
interpretation that it reports the latched active physical-IFF execution interval is 95% because the
four owner cards' physical rows have not yet been acquired.

Recovered Ampere loading enables `EN_SW_OVERRIDE`, gets descriptor bounds, selects a tail window,
writes each row through `FUSEADDR`/`FUSEWDATA` and `IFF_SW_FUSING`, polls idle, then issues controller
reads to check the redirected contents. GA10x physical reading temporarily writes `START=1,LAST=0`,
reads the main array, and restores the fields. This directly proves that an otherwise ordinary
controller read can be redirected.

Every capture therefore retains entry and exit `EN_SW_OVERRIDE`, `IFF_RECORD`, `IFF_SW_FUSING`, and
exact row-view provenance. A nonzero stable interval with both software controls inactive is normal
and is not SW-redirection evidence. Conversely, interval equality alone cannot prove a physical view.
START/LAST cannot erase a type bit, repair OTP or reclaim a row. Software-IFF loading is non-OTP but
operationally writeful and is not safe to race against a bound proprietary driver without proven
arbitration.

Calling the accessor directly with an empty vector computes `START=E+1`; at `E=511`, 512 does not fit
the 9-bit field. The normal recovered `private recovered source` call flow skips an empty vector, so the bug is a direct-
accessor edge rather than proof that every normal empty request triggers it. Base generic SW-IFF
verification is a no-op; returned success is not independent effect verification. Reset lifetime and
CMP production policy remain unconfirmed.

### 28.10 CRC conclusion

Do not synthesize or import a Hopper IFF CRC. Base `private recovered source (location withheld)` returns unsupported,
Ampere marks its loader argument unused, and explicit sequence-RAM expected-CRC machinery appears on
Hopper. Confidence is 95% that the recovered GA100 path wants no generated IFF payload CRC. This is
separate from `NV_FUSE_CRC_STATUS`, which is main-macro parse/ECC state, and does not rule out an
unknown secure policy outside the recovered base path.

### 28.11 PBUS IFR execution observability

These are direct read-only PBUS observations and require no fuse-controller command:

| Register | Address | Fields |
|---|---:|---|
| `PBUS_IFR_STATUS0` | `0x1720` | `ROMADDR[20:0]` |
| `PBUS_IFR_STATUS1` | `0x1724` | `BAR0ADDR[23:0]`, `IFF_DONE[27]`, `IDLE[29]`, `LASTEXEC[30]`, `READINRMW[31]` |
| `PBUS_IFR_ERROR` | `0x1728` | `BADSIG[0]`, `FAILSAFE_TIMEOUT[1]`, `BADPARITY[8]`, `BADROMLEN[12]`, `BADCHECKSUM[16]`, `BADFORMAT[20]`, `PRI_ERROR[21]`, `IFF_RESENSE_TIMEOUT[23]`, `IFF_BADFIELDSPEC[24]`, `IFF_BADSPACEID[25]`, `IFF_BADFUSELEN[26]`, `IFF_BADCMDOP[27]`, `IFF_PRI_ERROR[29]` |
| `PBUS_IFR_INFO0` | `0x172c` | `ROMLEN[19:0]` |

Recovered RM uses `STATUS1.LASTEXEC` for successful IFR completion and separately tests
`ERROR.BADSIG` for IFR presence. `IFF_DONE` alone is therefore not a success criterion. Strong
post-reset evidence combines a true cold reset, exact pre-reset rows/redirection provenance,
`LASTEXEC`, appropriate idle/done state, zero relevant errors, consistent last addresses, readback of
every target register and feature-specific functional testing. It still does not prove electrical
safety or recovery. `PBUS_DEBUG_3` restart is a hazardous write trigger and is not an observation.

### 28.12 Complete recovered-implementation defect ledger

| Recovered behavior | Required correction | Certainty |
|---|---|---:|
| Multiword placement indexes `currentRow-i` before proving the span fits above `S` | Preflight the complete span before access. | 100% |
| Unsigned downward exhaustion can underflow | Checked signed/range arithmetic. | 100% |
| Candidate words and request records mutate before aggregate validation | Isolated clone; commit only after every check. | 100% |
| Capacity check precedes surplus-IFF invalidation | Materialize invalidations and rescan final `B/F`. | 100% |
| Unknown-opcode error crosses a `UINT32` length API | Tagged status plus length; stop. | 100% |
| Truncation warns and can return a partial prefix as success | Any truncation is a hard failure. | 100% |
| Decoder clears records but does not reset `m_HasIff=false` when empty | Reset all decode state first. | 100% |
| Generic POLL length exists while GA100 emission rejects it | Forensic decode only; never emit. | 100% |
| JSON `sequence` is parsed but unused for ordering | Explicitly validate and order once. | 100% |
| JSON `ATE:`/`dontCare` information is lost in `private recovered source` conversion | Preserve semantic tags or reject them. | 100% |
| `Getprivate recovered sources()` does not clear its destination vector | Clear/own output state. | 100% |
| `Validateprivate recovered sources()` sets false on mismatch but never true on success | Return an explicit result independent of caller initialization. | 100% |
| Rework encoding clears IFF rather than transforming it | Preserve and validate full source/destination streams. | 100% |
| Spare-row setter reaches only the FF private recovered source | One shared immutable reserve policy. | 100% |
| FF-only orchestration can skip IFF collision checking | Always run a final global interval validator. | 99% |
| Physical fuser lacks global illegal-clear preflight | Validate all old/new words before row 0. | 100% |
| Base GA100 reads can be SW-IFF redirected | Certified capture provenance or authorized physical-view procedure. | 99% |
| Empty direct SW-IFF accessor computes `E+1` | Explicit empty-stream disable semantics. | 100% |
| Generic SW-IFF verification is a no-op | Independent readback plus cold execution checks. | 100% |
| No recovered end-to-end GA100 safety/power-loss tests | Synthetic prefix tests and hardware-qualified executor. | 100% |

### 28.13 RIR boundary relevant to FF planning

GA100's directly evidenced linear RIR format uses sixteen 16-bit entries across eight 32-bit rows:
address `[15:2]`, forced data bit 1, enable bit 0. Exact `0xffff` is spent. The recovered evidence in
this corpus does **not** establish which enabled record wins when two entries target the same absolute
bit. RAY therefore reports duplicate-address groups and refuses effective replay instead of assuming
“later wins.” An FF plan must first obtain two coherent RIR passes, reject ambiguous duplicates, and
apply every unambiguous effective repair to its conventional-fuse view. The older generic scrambled
RIR encoding is not silently substituted for GA100's linear format.

### 28.14 Planner invariants

A corrected planner must:

1. require two matching, collector-attested physical 512-row captures;
2. require two matching RIR captures and resolve/reject duplicate targets;
3. bind full BDF, UUID, PCI/subsystem/revision, VBIOS and capture hashes;
4. retain complete old and proposed images;
5. reject every global 1→0 transition and every no-op pulse;
6. use explicit descriptor bounds, never fixed public constants;
7. stop on unknown opcode, truncation, malformed SET_FIELD, POLL_DW, redirection ambiguity or defect ambiguity;
8. preserve IFF execution order and materialize every invalidation on a clone;
9. recompute final `B`, `F` and reserve after mutation;
10. replay every programming prefix, not only the final image;
11. validate every SET_FIELD page, direct block range and register/field allowlist;
12. leave missing rows, fields, defects and dependencies unknown, never zero;
13. bind an independently reviewed recovery journal and electrical/controller eligibility evidence;
14. keep `executable:false` until a separate armed executor and every gate are proven.

### 28.15 What remains unconfirmed

- Authoritative GA100/CMP `S` and `E` and the complete name-to-FF descriptor.
- The owner's physical rows, RIR, redirection state and per-die defects.
- Proprietary RM/GSP arbitration for the global fuse controller.
- Silicon treatment of type-clear commands, POLL_DW and unconsumed high address bits.
- Any integrity policy outside the recovered base GA100 path.
- Per-target reset-domain and dependency ordering.
- Safe OTP supply, pulse timing, interruption behavior and prefix recovery.
- Whether any requested feature requires IFF at all.
- Electrical and functional health of any newly exposed unit.

The format and allocator are substantially reconstructed. The descriptor, same-specimen state,
dependency closure and safe executor are not. That supports a rigorous decoder and fail-closed
planner, not a burn.

## 29. `170HX-RAY` observer, decoder and fail-closed planner

`170HX-RAY.py` was the single user-facing CLI requested for observation,
offline decoding and goal planning at this historical snapshot. Its GPL-2.0
observation helper was under `170HX-RAY/kernel`; the final pre-XRAY tree is in
the [verified RAY archive](release-backups/pre-xray-3.7.0-2026-11-23/170HX-RAY-3.7.0-pre-XRAY.tar.gz).
“All in one” means one distribution and evidence format with
strict capability separation. It does not mean bypassing kernel ownership from Python or hiding an
arbitrary BAR/OTP writer behind a mode flag.

### 29.1 Five access levels

| Requested access | What RAY may do | Busy or NVIDIA-bound GPU | Current implementation |
|---|---|---|---|
| `passive` | OS/sysfs/proc/PCI metadata and optional query-only NVML/`nvidia-smi`; no direct BAR access | Allowed on an already-active device. No RAY MMIO write, module load, PM change or PCI-command change. | Implemented; `--no-driver-queries` removes opaque RM/NVML calls. |
| `bar-read` | Everything passive plus fixed-allowlist `readl()` through the integrated helper (or legacy `gpcprobe`) | May observe a bound active/D0 card. It performs no device-MMIO write/controller command; ABI 5 takes/releases a non-waking runtime-PM software reference when enabled. | Implemented. |
| `semantic-read` (default request) | Level 2 plus atomic two-pass MAIN and RIR controller transactions | Supported posture is an exclusively owned, unbound maintenance card. Bound/busy requests fail closed or downgrade; no RM-shared lock exists. | Implemented by helper ABI 5; no successful owner-card transaction yet. |
| `volatile-write` | Would change software override, software-IFF RAM/window or another live configuration | Never executed by capture/apply. | Named policy level plus offline dry-run only. Legacy alias: `read-write`. |
| `otp-write` | Would assert a qualified source and irreversibly program OTP | Never exposed by the observation helper. | Readiness/refusal report only. Access alias: `full-write`; command: `full-write`. |

Every capture records both requested and actual per-card access and separates direct reads,
operational MMIO writes, `CMD_READ` commands issued, completed-data lower bounds, counter completeness,
PCI-config writes, runtime-PM power-state writes and OTP commands. The current
contract is:

```text
Level 1 passive:       no direct BAR access
Level 2 bar-read:      allowlisted readl, zero device-MMIO writes; non-waking PM ref possible
Level 3 semantic-read: FUSEADDR/CMD_READ and temporary RWL, journaled/restored
Level 4 volatile:      backend absent; capture downgrades, apply is dry-run
Level 5 OTP:           backend absent; full-write returns EOPNOTSUPP
```

`passive` describes the operations RAY asks for, not proof that an opaque driver performs no internal
MMIO. Use `--no-driver-queries` when even supported RM/NVML query calls are outside the desired
observation boundary. RAY 3.0.0 used `passive` for direct allowlisted reads; preserved 3.0 artifacts
are explicitly reclassified as Level-2 `bar-read` under this five-level model.

Backend selection is a hard capability boundary: `metadata` never opens a BAR helper;
`gpcprobe`/`sysfs` stop at Level 2; only `ray-helper`/`auto` may request Level 3. One exact target is
the default controller scope. `--all-targets` is a separate acknowledgement for a sequential survey,
which stops on the first uncertified transaction.

### 29.2 Is `nvidia-smi` the same kind of “read that writes”?

Only at a very broad abstraction level. Query-only `nvidia-smi` uses NVML/RM control APIs and may
take locks, communicate with GSP/PMU, perform internal MMIO or wake a runtime-managed device. User
space cannot prove zero internal writes. On an already-active inference GPU, the selected identity,
core-count, ECC, MIG, PCIe, clock/power and NVLink status queries are normal low-risk telemetry; they
launch no GPU kernel and call no state setter. A small control-plane latency effect remains possible.

That is not equivalent to a physical fuse read. A main-array read explicitly writes `FUSEADDR` and
`FUSECTRL.CMD_READ` for each row. An RIR read additionally changes `DEBUGCTRL.RWL`, a global read-view
selector. Recovered RM code shows that fuse access may coordinate clocks/JTAG and an internal GPU
mutex. A raw external helper cannot acquire the proprietary driver's private lock. RAY therefore
allows query-only `nvidia-smi` during inference but refuses FF/RIR controller transactions until the
card is unbound and idle in a maintenance window.

Setter commands remain outside passive mode: reset, persistence changes, MIG creation/configuration,
ECC mode, clock/power limits, drain, retrain, driver bind/unbind and any flash or fuse operation.

### 29.3 Why existing `gpcprobe` is insufficient

The restored upstream module exposes only INFO and arbitrary READ32. It has no BAR write or atomic
controller ioctl, its identity ABI omits PCI domain, it tests the 64-bit BAR type as `0x02` instead of
PCI value `0x04`, assumes a fixed 16 MiB mapping, has no `CAP_SYS_RAWIO` check/serialization, and maps
concurrently without a shared NVIDIA lock or runtime-PM lifecycle. Its Python tables also contain
directly disproved field widths/names. The full adversarial audit is
[`gpcprobe-and-ga100-ff-tools-audit-2026-11-17.md`](research-evidence/gpcprobe-and-ga100-ff-tools-audit-2026-11-17.md).

Python alone cannot safely work around `STRICT_DEVMEM`, an owned PCI resource or kernel MMIO rules.
RAY therefore now includes `170hx_ray.ko`, a GPL-2.0 attributed independent implementation. ABI 5
provides:

- full domain:BDF, vendor/device/subsystem/revision, BAR resource/length, PCI command,
  driver-ownership state and a generation token;
- kernel-curated `READ32`, not an arbitrary sweep;
- one atomic two-pass 512-word `DUMP_MAIN_FF` transaction;
- a separate atomic two-pass eight-word `DUMP_RIR` transaction;
- kernel-initialized entry/exit snapshots, bounded command and cleanup-idle polling, exact
  address/RWL restore flags and a preserved poison-causing journal;
- `CAP_SYS_RAWIO`, exclusive open, per-card serialization, nonblocking PCI device-locking, active/D0
  non-waking runtime-PM pinning, exact BAR/presence/memory-decode revalidation and an unbound
  transaction-time BAR claim;
- native-64-bit structure/offset assertions and ABI 5 rejection of obsolete ABI-3/4 semantics; and
- no generic `WRITE32`, no `FUSEWDATA`, no `CMD_WRITE`, no GPIO/source/timing/reset action and no OTP
  programming surface.

Default module parameters permit allowlisted reads while bound but refuse controller transactions
while any driver owns the card. An explicit bound-controller escape hatch exists only for controlled
experiments and is not safe merely because it compiles: a helper-local mutex cannot acquire
proprietary RM/GSP locks. The observation helper deliberately remains separate from any future
manifest-only irreversible executor.

### 29.4 Required semantic-read transaction

When the helper exists and the card is in an authorized unbound maintenance state, a physical capture
must be a kernel-side transaction rather than hundreds of user-space read/write races:

1. Bind full-domain BDF, UUID/serial, IDs, revision and expected manifest.
2. Require exclusive ownership; refuse a bound card or active client.
3. Require present/online/D0/runtime-active state, unchanged BAR resources and memory decode; hold the
   PCI device lock, non-waking PM reference and unbound BAR region for the transaction.
4. Snapshot controller/address/debug/override/IFF-window/CRC/privilege state.
5. Require command NONE, controller IDLE, `RWL=0`, `EN_SW_OVERRIDE=0`, and
   `IFF_SW_FUSING=0`; retain a nonzero stable `IFF_RECORD` rather than mistaking it for redirection;
   never “clean up” an unexplained entry state.
6. For each row, field-write the address, issue one bounded READ command, poll and capture data.
7. Stop on any sentinel change, timeout, error or unexpected state; never auto-retry.
8. Before any cleanup write, prove the controller idle with a separate bounded signal-insensitive
   poll; poison and preserve the causal journal if idle/restoration/context cannot be proven.
9. Restore only fields with documented restoration semantics; never blindly replay a raw FUSECTRL.
10. For RIR, field-mask RWL and restore the exact prior debug value.
11. Capture two complete passes and retain both; mismatch is evidence, not something to majority-vote.
12. Retain software-IFF redirection provenance. Never disable redirection on a running GPU merely to
    obtain a preferred view.

The helper returns a journal/attestation that binds PCI identity/generation, both raw-vector hashes,
entry/exit state and every operational write/command count. Python independently rejects malformed
ABI/identity/kind/count/snapshot/coherence responses. It certifies a physical view only after helper
success, two coherent passes, exact restoration, driver-unbound entry, inactive override/software
fusing at both ends and stable `IFF_RECORD`. A caller-provided `--row-view physical` on an external
file remains only a declaration. The first owner-card maintenance attempt did not reach this ioctl:
NVIDIA unbind stalled first, so no owner physical image is certified yet.

### 29.5 Commands and current safety behavior

```sh
# Level 1: metadata only; no driver queries and no direct BAR reads.
python3 170HX-RAY/170HX-RAY.py capture \
  --access passive --backend metadata --no-driver-queries --output ray-metadata.json

# Build/load the ABI-5 observation helper. This does not create an OTP surface.
make -C 170HX-RAY/kernel
sudo insmod 170HX-RAY/kernel/170hx_ray.ko \
  allow_bound_controller=0 allow_bound_read32=1

# Level 2: fixed allowlist readl; zero device-MMIO writes/controller commands.
sudo python3 170HX-RAY/170HX-RAY.py capture \
  --access bar-read --backend ray-helper --no-driver-queries \
  --controller-helper /dev/170hx_ray --output ray-bar-read.json

# Level 3 is maintenance-only. Stop clients/display/persistence, unload RAY,
# cleanly unbind one verified card, then load ABI 5 only after detach. Unload RAY
# again before rebind; see 170HX-RAY/README.md and section 30.
sudo python3 170HX-RAY/170HX-RAY.py capture \
  --access semantic-read --backend ray-helper --no-driver-queries \
  --controller-helper /dev/170hx_ray --bdf 0000:c1:00.0 \
  --passes 2 --output ray-c1-physical.json

# Decode an external main-row image under explicit bounds/provenance.
python3 170HX-RAY/170HX-RAY.py analyze-rows rows.json \
  --fuseless-start 222 --fuseless-end 511 \
  --sparse-policy reject --row-view unknown \
  --rir-input rows-and-rir.json --rir-provenance 'exact source and pass count'

# Assess one or all goals without synthesizing operations.
python3 170HX-RAY/170HX-RAY.py plan capture.json \
  --goal 80gb_hbm --goal more_sms --output plan.json

# Level 4: verify only canonical hash/minimal blocked structure; zero writes.
python3 170HX-RAY/170HX-RAY.py apply plan.json \
  --access volatile-write --output apply-dry-run.json

# Level 5 readiness/refusal. --execute only tests typed confirmations and still
# stops at EOPNOTSUPP before any write.
python3 170HX-RAY/170HX-RAY.py full-write plan.json \
  --access otp-write --output full-write-readiness.json

# Machine-readable formats, field evidence and IFF/RIR specification.
python3 170HX-RAY/170HX-RAY.py schema

# Existing/integrated helper capabilities; the command never loads a module.
python3 170HX-RAY/170HX-RAY.py helper-info

# Offline regression and safety invariants.
python3 170HX-RAY/170HX-RAY.py self-test
```

`analyze-rows` auto-discovers the retained GA100 `private recovered source (location withheld)`; `--header` selects a different explicit
copy. Its offline output enumerates all 30 curated logical-field hypotheses without filling an absent
FF block with zero, decodes all 547 direct-header conventional alias groups as independent literal
pieces without inventing primary/redundant sense or piece order, and can clone a conditional post-RIR
conventional-fuse sense view. Recovered `private recovered source (location withheld)` explicitly excludes fuseless fuses from
RIR, so FF/IFF is not re-decoded through that clone and any in-interval target is flagged anomalous.
Duplicate enabled RIR addresses refuse replay because precedence is unknown. Even a
derived view with matching BDF/UUID remains uncertified without atomic-helper attestation; a single
retained RIR pass is conditional evidence only.

`apply` returns `INTEGRITY_ONLY_BLOCKED`. Its canonical unkeyed hash detects accidental
changes within the artifact; it is not a signature, reviewer approval, authenticity proof or semantic
validation. Nonempty physical operations are refused because this release has no operation validator
or live write backend. `--execute` is always rejected. `full-write` produces a complete blocked
readiness/lifecycle report; `full-write --execute` requires a TTY and exact plan hash, target list and
irreversibility phrase, then unconditionally returns `EOPNOTSUPP` with zero writes. Confirmation UX is
not a hidden executor.

### 29.6 What the planner emits per goal

For fuse-write eligibility, 80 GiB, more SMs, Gen4 x16, NVLink, ECC, MIG, media engines, A100
identity/VBIOS and OC/frequencies, the plan contains:

- exact specimen identity available in the capture;
- observed, suspicious/unusable and missing registers kept separate;
- relevant option/control/status/defect planes;
- likely logical fields with per-field certainty, sources and reasoning;
- any offline catalog value together with its exact raw/conditional view and non-authoritative status;
- dependency closure and named unknowns;
- row/RIR/redirection/descriptor blockers;
- required capture, clone, replay, monotonicity, final-frontier and cold-validation sequence;
- an empty physical-operation list and `executable:false`.

The manifest skeleton reserves fields for complete old/new images, logical edits, every physical
operation, prefix replays, monotonicity proof, RIR replay, final IFF frontier, recovery reserve and
identity/hash binding. Null is never treated as zero. A suspicious all-one register read is observed
but unusable, not silently accepted.

### 29.7 Goal-specific planning boundary

| Goal | Likely planes/fields | Required closure before any operation |
|---|---|---|
| Voltage glitch / fuse-write state | FUSECTRL/DEBUGCTRL; EFP/DFP/bypass/DSOV/SBFE; WDATA/FUSECTRL/OPT/clock privilege; raw aliases | Stable glitch phenotype, exclusive controller ownership, programming-source electrical proof, complete target and interruption journal. |
| 80 GiB HBM | FBP/FBPA/FBIO/ROP-L2 option, CP, status and defects; HBM-site/half-site state | Exact per-card topology, RIR, L2/NoC and VBIOS geometry closure, cold training and no-fold memory test. |
| More SMs | GPC/TPC/PES/SYS_PIPE option, CP, status and defects | Enable only non-defective topology-consistent units; power/clock/routing closure and numerical/stress tests. |
| Gen4 x16 | main Gen3 gate, MAGIC_D[25], boot Gen2/3 gates, lane fields | Resolve the uncertain block-39 bit; root-port, firmware, equalization and signal-integrity validation. |
| NVLink | global three-bit group, 12-bit per-link, option/control/status/defects | Physical bridge/power/routing plus ROM/GSP/driver policy and peer training. |
| ECC | conventional ECC enable/control plus feature override/readout domains | Preserve primary/redundant semantics; scrub, injection, detection/correction and new-memory-domain validation. |
| MIG | SW_SMC, SYS_PIPE and full compute topology | VBIOS/GSP/driver policy, reset behavior, profile enumeration and isolation tests. |
| NVDEC/NVJPG/NVENC/OFA | option/CP/defect/status and HS/power gates | Recover physical mappings, prove engine population/firmware exposure and run codec tests. |
| A100 ID/VBIOS | DEVIDA/B, subsystem, SKU-conversion candidates and signed ROM | External recovery, signed board/HBM-compatible ROM and identity/topology/policy consistency. |
| OC/frequencies | issue-rate selectors, Vmin/bin/NAFLL, power and thermal policy | Reversible characterization first; calibration/reliability fuses remain excluded. |

This table identifies investigation targets, not proposed writes.

### 29.8 Validation completed for this snapshot

The current source passed:

- normal and optimized self-tests under Python 3.15.2;
- `py_compile`, `tabnanny`, and Python 3.9 grammar parsing; no 3.9 runtime was installed;
- five-level schema assertions, legacy-alias tests, dry-run `apply`, blocked `full-write`, and
  noninteractive-confirmation refusal;
- stable nonzero `IFF_RECORD` provenance and active-override negative certification tests;
- malformed/truncated/unknown/POLL IFF, SET_FIELD range, final-frontier shrink, duplicate-RIR,
  manifest-tamper and no-write-backend negative tests;
- missing-FF-record non-zero-default, unassembled conventional-alias pieces, non-mutating offline RIR
  clone, malformed-object JSON and impossible-bounds-even-with-disagreeing-passes tests;
- strict backend/access-matrix, exact helper/sysfs identity, D0/runtime gate, ABI/structure/identity/
  kind/count/controller-snapshot mutation, MAIN-before-RIR fail-stop and LAST non-certification tests;
- remote Python 3.13.5 metadata/query capture and the separate helper Level-2 BAR-read artifact.

The synchronized historical release identity is preserved inside the
[verified RAY archive](release-backups/pre-xray-3.7.0-2026-11-23/170HX-RAY-3.7.0-pre-XRAY.tar.gz)
as `170HX-RAY/RELEASE_HASHES.md`. Its recorded form separates the
3.2.0 source from the historical 2026-11-17 live-capture identities. At that historical snapshot,
the final Python 3.1.1 source was SHA-256
`c6fabbb2077b25395d0dbc326961f7e19cec4aabca45c1f543aa19de37298198`. The manifest records both
3.1.1 ABI-5 builds: the first post-incident module that was compiled but deliberately never loaded,
and the fresh post-reboot build that was actually loaded around each unbound card's read. The older
plan/apply/full-write artifacts remain pinned in the evidence/source indexes rather than the current
release-manifest table. These hashes establish byte identity only; they do not authorize a live
transaction.

The preserved Level-2 artifact used the pre-five-level RAY 3.0 label `passive`, but its actual backend
was `170hx-ray-helper-allowlisted-read32`; under RAY 3.1.1 it is `bar-read`. Across four cards it made
1,208 allowlisted reads, zero device-MMIO writes and zero controller/OTP commands; proprietary
driver/runtime side effects were not asserted. All four returned controller idle,
debug zero, `CRC_STATUS=0x55`, EFP 1, DFP/bypass 0, software override/fusing 0, and
`IFF_RECORD=0x01fb01e8` (`488..507`). The immutable artifact and incident report are named in section
30.

The first attempted Level-3 acquisition did not execute a helper transaction. NVIDIA's `c1` sysfs unbind
blocked in `nv_pci_remove_helper()` on a nonzero internal usage count after removing the card from its
public list. GDM and ancillary NVIDIA modules were stopped, but the count did not clear and the core
driver entered an incomplete unload state. No `FUSEADDR`, `CMD_READ` or RWL write occurred in that
attempt. The subsequent authorized reboot and clean-owner ABI-5 retry succeeded on all four cards;
the exact immutable evidence is linked in section 30.

### 29.9 Deliberately absent capabilities

RAY 3.1.1 contains no arbitrary offset/value command, no generic `write32`, no module loader, no driver
bind/unbind automation, no PCI-command or runtime-power-state mutation/resume, no software-IFF loader, no volatile
override executor, no `FUSEWDATA`/`CMD_WRITE`, no GPIO/program-source control, no timing setter, no
re-sense/reset and no OTP executor. The kernel helper implements only the narrowly journaled writes
needed for semantic MAIN/RIR reads. The five-level interface defines capability boundaries; it does
not pretend the missing high-risk implementation is complete.

## 30. `ai-ws` helper evidence, recovered host and physical survey

The failed-attempt chronology, hashes and recovery checklist are preserved in
[`170hx-ray-ai-ws-maintenance-attempt-2026-11-17.md`](research-evidence/170hx-ray-ai-ws-maintenance-attempt-2026-11-17.md).
The successful post-reboot acquisition, immutable hashes and restoration evidence are in
[`170hx-ray-ai-ws-physical-survey-2026-11-17.md`](research-evidence/170hx-ray-ai-ws-physical-survey-2026-11-17.md).
This section records the synchronized decision.

### 30.1 Completed evidence

- Integrated helper BAR discovery found exactly the four `10de:20c2` functions and excluded the
  unrelated Blackwell GPU.
- The helper was loaded with bound-controller transactions disabled and bound allowlisted reads
  enabled. Its observation ABI had no OTP/generic-write surface.
- Two allowlisted register passes per card were coherent: 302 reads/card, 1,208 total, zero helper
  writes and zero controller/OTP commands.
- The immutable artifact is
  [`170hx-ray-ai-ws-helper-bar-read-2026-11-17.json`](research-evidence/170hx-ray-ai-ws-helper-bar-read-2026-11-17.json),
  SHA-256 `54aa57ca135049f02fe5df9a52e314b1ef1844fe2a5bcaf7dec33204ad039a0e`.
- It was generated by RAY 3.0.0/ABI 3 before the five-level naming and ABI-5 hardening lock. Its raw
  data remains valid; the recorded `passive` label means current Level-2 `bar-read`.
- The first post-incident ABI-5/3.1.1 module was compiled against the same `ai-ws` kernel but
  deliberately never loaded. Its SHA-256 is
  `e3a2603a8a438b8125c1e42d4d7858f92ad9defaf3794af55def2425e6ca8730`. It was superseded by the
  fresh post-reboot build SHA-256
  `08518cc2af7bf4b3e39959eae76c560d006ddbab1ca25d8d8822a82066505291`, which was loaded only around
  each unbound card's successful read transaction as documented in section 30.3 and the current
  release manifest.

### 30.2 IFF correction established by the live registers

All four cards returned:

```text
IFF_RECORD       0x01fb01e8  -> START=488, LAST=507
EN_SW_OVERRIDE   0x00000000
IFF_SW_FUSING    0x00000000
```

The raw equality and field decode are 100% certain. The exact match to the retained image's active
physical IFF commands at 488–507 is 95% evidence that the live register can report the latched active
physical-IFF interval when software override/fusing are inactive. It does not prove identical owner
row images, and it does not turn the register into OTP. Recovered code proves that software-IFF
loading repurposes the same START/LAST fields after enabling override. Therefore:

1. nonzero `IFF_RECORD` alone is not software-redirection evidence;
2. a certified capture requires inactive override/fusing at entry and exit plus stable interval and
   exact helper restoration;
3. START/LAST is corroborating live metadata/control, not sole descriptor/boundary authority; and
4. writing it cannot repair, erase or reclaim physical OTP rows.

ABI 5 exists specifically so helpers with the obsolete “`IFF_RECORD` must equal zero” semantic, the
pre-hardening cleanup/journal behavior, or the older command-counter meaning cannot be silently
paired with current Python.

### 30.3 Failed maintenance transition, not failed fuse access

The first target was `0000:c1:00.0`. NVIDIA's unbind path printed:

```text
NVRM: Attempting to remove device 0000:c1:00.0 with non-zero usage count!
```

and remained in the driver's 500 ms wait loop. The helper dump was after that command in the shell
and never ran. Stopping GDM/Xorg and unloading ancillary modules did not clear NVIDIA's internal
count; `nvidia-smi` then lost communication while the core module was mid-unload. Forcing an internal
kernel counter, issuing controller commands to the half-removed function, trying the next card, or
loading the bound-controller escape hatch would all discard the evidence-preserving safety model.

That stop rule was correct for the damaged driver state. The owner then authorized a clean reboot.
On the retry, persistence and every display/client/ancillary owner were removed before unbind; each
card was captured, rebound and validated separately. The helper was unloaded across every bind
transition. No use-count warning, Xid, helper poison/failure or AER fault occurred, and all original
services were restored.

### 30.4 Physical survey and write status

- Four-card locked-controller MAIN images: **acquired and certified; two coherent 512-row passes/card**.
  Conventional/FF rows are physical-controller evidence; active IFF is state-qualified.
- Four-card physical RIR images: **acquired and certified; two coherent eight-word passes/card**.
- Per-card FF/IFF decode and defect-safe goal plans: **raw inputs complete; authoritative bounds,
  field/defect closure and safe operation synthesis remain blocked**.
- Volatile write backend: **absent**.
- OTP/full-write backend: **absent; readiness command returns `EOPNOTSUPP`**.
- Permanent changes made by this research pass: **zero**.

## 31. 2026-11-23 controlling update: new raw evidence, current tools, DSOV and RAY 3.2.0

This section supersedes any conflicting operational conclusion in sections 1–30.
Older sections remain intact so the evolution of the model and the exact 2026-11-17
evidence cutoff are auditable.

### 31.1 Date and evidence policy

Every newly supplied item was ordered by its embedded message/capture/commit time,
not filesystem mtime. Newer evidence receives a higher prior only when it measures
the same thing under a comparable state. A new README claim does not override an
older raw capture; a newer raw before/after can correct an older inference.

Current source pins include:

| source | pin/date | controlling disposition |
|---|---|---|
| `portz3r0/pico-ga100vfi-console` | `f21dfdf5…`, 2026-11-23 | TPC ceiling source fixed; ordinary dump/planner still hard-codes 222..487 and lacks RIR |
| `darkmaniac7/cmp170hx-8gb-vfi-tools` | `6d6f37dd…`, 2026-11-22 | strongest retained difficult-card timing/passive-classifier lessons; fixture-specific |
| supplied `@dstoro` unlock tools | dated 2026-11-21 | strong capture/journal ideas plus raw persistent append; verifier/plane/RIR/prefix defects remain |
| `dev-boz/cmp170hx-testsuite` | `c86cf873…`, 2026-11-21 | useful functional tests; two SM paths can overstate full coverage |
| `EthanZhangCN/cmp170hx-final-crack` | `feb61e25…`, 2026-11-21 | useful evidence; missing defect keys fail open to zero and plans are weakly bound |
| `dalzyu/pico-ga100vfi` | `8be8296a…`, 2026-11-20 | real 3-D adaptive search; classifier still writes `EN_SW_OVERRIDE=1` |
| `kprinssu/ga100-ff-tools` | `594e83dd…`, 2026-11-20 | current fixed-487/no-structured-IFF-or-RIR limitations remain |
| `Zagitta/gpu-unlock` beta | `50c30a31…`, 2026-11-19 | valuable volatile reapply/ECC/PCIe software evidence; not OTP planning |
| `matstatman/hbmmon` | `59735878…`, 2026-11-18 | runtime display/probes; dead pairing unknown and exception restore incomplete |
| `cmp170hx-ffcalc` | `94a16e55…`, 2026-11-17 | current A100 whole-word target explicitly experimental; not a burner plan |

Kate's current `ga100vfi` upstream is the rewritten `39b7bfe5…`, which withdraws
the obsolete PCB/firmware and redirects readers to maintained community
implementations. All technical analysis of Kate's original hardware, firmware and
captures in this runbook refers to the separately preserved historical tree
`b71e3990…`; the current redirect is not evidence that those historical bytes remain
upstream or are presently recommended.

The full line-level audit is
[`new-tools-repo-audit-2026-11-23.md`](research-evidence/new-tools-repo-audit-2026-11-23.md).
The priority-channel timestamp audit is
[`discord-priority-audit-2026-11-23.md`](research-evidence/discord-priority-audit-2026-11-23.md).

### 31.2 Danylo raw before/after: what is now proved

The checksum-verified supplied corpus contains one card with two matching passes in
each phase and exactly 16 persistent FF appends at rows 294–309. Before, `F=294`;
after, `F=310`. Every old word was zero, every new word matches the sealed plan, and
the same records remain after cold boot. The records update the expected memory,
compute, NVLink and PCIe option shadows.

This proves, on that specimen:

- the ordinary `data[31:16] | block[15:6] | type[5]=0 | chain[4:0]` grammar;
- last-wins block replacement for the exercised records;
- persistence of those 16 words and their cold-latched shadow effects;
- empirical `S=222`, pre/post `F=294/310`, locked `B=488`, live last 507;
- exact agreement of the locked 488–511 suffix and RIR vector with all four
  independent `ai-ws` cards.

It does **not** prove 80-GiB functional memory, 108 stable SMs, NVLink traffic or
negotiated Gen4. No such functional logs are in the package.

The full audit is
[`dstoro-dump-audit-2026-11-23.md`](research-evidence/dstoro-dump-audit-2026-11-23.md).

### 31.3 The IFF-plane correction

The most important new negative result is decisive. Danylo's immediate post-program
view has `DSOV=0`, `EN_SW_OVERRIDE=1`; its locked cold view has `DSOV=1`,
`EN_SW_OVERRIDE=0`. `IFF_RECORD` remains `0x01fb01e8` (488–507), yet every controller
word 488–507 changes and the deltas contain both 0→1 and 1→0 transitions. This cannot
be monotonic OTP programming.

Correct model:

1. A controller `CMD_READ` is not an invariant immutable-OTP observation for the
   active IFF interval across unlike DSOV/override planes.
2. The four `ai-ws` captures remain valid locked-plane evidence because they attest
   `EN_SW_OVERRIDE=0`, `IFF_SW_FUSING=0`, stable IFF_RECORD and exact restore.
3. Compare conventional and FF regions exactly within qualified captures.
4. Compare active IFF only like-for-like, with DSOV, EFP, EN_SW, software fusing,
   DEBUG/RWL, IFF_RECORD, controller entry/exit and hashes attached.
5. A whole-512 hash is useful identity for one row view but is not a physical-OTP
   invariant. Use separate conventional, occupied-FF, gap, active-IFF and tail hashes.

The 2026-11-21 Danylo verifier would reject its own legitimate DSOV0→locked-plane
transition. The correction is not to waive arbitrary suffix differences; it is to
validate each plane under its own attested controls.

### 31.4 Final `S/F/B/L/E` disposition

| symbol/assertion | certainty | correct meaning |
|---|---:|---|
| physical controller address indices 0–511 | 99% | addressable range in all retained readers/captures |
| `S=222` | 95% empirical, 0% descriptor | shared FF/IFF scan origin on five raw cards/reconstructed layout |
| `F` | 100% per complete image | first append candidate after classifying that card's observed FF history |
| `B=488` | 99% for five locked cards | first active type-1/IFF candidate in those qualified views; not universal |
| `L=507` | 99% for those cards | live IFF_RECORD last, distinct from physical/candidate end |
| rows 508–511 | 99% observed locked suffix | all-one spent/padding tail; not reusable free capacity |
| `E=511` | 85% empirical, 0% descriptor | candidate merged-macro/physical maximum, not last appendable FF row |
| row 487 universally allocatable | 0% | being zero is not allocation authority; conservative tools reserve it |

The snapshot equation is `occupied FF + zero gap + active/spent IFF = E-S+1`, but
capacity decisions require a complete clone, exact OTP deltas, invalidation effects
and a final rescan. Eight zero rows are not a termination rule.

IFF invalid terminology is now reconciled: opcode `INVALID` is low-five-bit `0x1f`;
with mandatory type bit 5 set, the low six bits are `0x3f`. Public descriptions using
those two numbers may describe the same encoding. This does not make bit 5 itself an
“invalidation flag”; it is the FF/IFF type discriminator in the recovered model.

### 31.5 Persistent DSOV is still unsolved

Current evidence supports DSOV surviving repeated reads and one same-powered
`SENSE_CTRL` while EFP returns. It does not show DSOV surviving GSP reset, FLR,
secondary-bus/PEX reset, warm reboot or true slot/AUX power loss. Danylo's cold view
returns DSOV to one.

Furthermore, current `dalzyu/pico-ga100vfi` calls
`wr32(0x00820040,1)` inside every classification. That register is
`EN_SW_OVERRIDE`, not the physical DSOV status. On one bench EN_SW survived later
PEX resets, contaminating subsequent shots. A persistence experiment must therefore
classify passively first and test write-back only once on a preserved candidate.

The required reset-domain matrix, predicates and stop rules are in
[`goals_persistent_dsov0.md`](research-evidence/goals_persistent_dsov0.md).

### 31.6 Glitch search: current best model

The search is card-, fixture-, temperature- and firmware-specific and at least three-
dimensional: PMBus dip code, reset-relative delay and pulse width. Current dalzyu code
implements a real hierarchical 3-D planner, but its strongest documented live result
hit at the seed timing; high-delay tables are primarily simulation. The newer difficult-
card corpus supplies stronger bench warnings:

- group voltage by actual 6.25-mV PMBus code;
- use firmware echo/applied values rather than requested widths;
- one measured PMBus write was ~47 µs while a scheduler assumed 36 µs;
- reject a shot when a blocking voltage write shifts/crosses PEX release;
- first shots, probe leads, thermal state and prior poison can materially change results;
- CRC 0x75/0x57 can guide a local model but has no proven architectural distance
  meaning;
- stop on partial/Goldilocks/poison rather than shooting through by default.

The LLM may propose a bounded next batch from immutable telemetry; a deterministic
runner must validate bounds, identity, timing, temperature and stop rules. The LLM
never receives authority to sense, arm, burn, retry poison or power-cycle a preserved
candidate. See
[`goals_glitch_tuning.md`](research-evidence/goals_glitch_tuning.md).

### 31.7 Current public-tool contradiction ledger

| public conclusion/tool behavior | corrected disposition |
|---|---|
| Current port TPC ceiling is wrong | stale: fixed at `ceb4ea9…`; current HEAD uses the eight physical defect sources |
| Direct option/defect registers are “FF-region words” | namespace error: registers are observations, not physical row coordinates |
| FF is universally 222..487 | false/unproved; ordinary port/Ethan/kprinssu planners retain this unsafe fixed boundary |
| missing defect data may default to zero | fatal fail-open; unknown must abort |
| Goldilocks five checks authorize burn | false; row 0, complete PLMs/gates/controller/identity/target and payload safety remain |
| whole MAIN must match across cold DSOV planes | false for active IFF; compare regions and like planes |
| copied pre-burn RIR proves post-burn RIR unchanged | false; require fresh readback |
| clearing candidate PCIe bits affects only Gen3 speed | false on Danylo: `XVE_10B_TAG_REQUESTER_DISABLE` also changes |
| final plan validation is enough | false; validate every interruption prefix |
| `MAGIC_D=0x00200000` is universally correct | unproved; conflicts with functional `0x14680000` report and lacks Danylo link test |
| A100 ID+VBIOS unlocks all SMs | contradicted on one converted card; SS0/SS1 software policy remains separate |
| hbmmon default is passive/self-restoring | default probes write; exception paths can skip restoration |
| dev-boz PASS proves every SM | not in two current paths; require exact observed-ID coverage equality |
| A100 OC utility is persistent/fuse-based | false; live utility is runtime RM control and hard-coded to GPU0 |
| VIX loader flashes or persists a ROM | false; it is validated in-memory transport |

### 31.8 VBIOS and OC archive findings

The VIX loader archive matches current upstream `8a6b9e3…`. It accepts the relevant
A100 identity (`20b5`), rejects CMP `20c2`, and requires live/payload ID agreement.
It does not flash, burn or persist DSOV.

The supplied A100 editor transformation was reproduced exactly offline. Its output
passes the canonical loader for `10de:20b5`, but the editor's own claimed equivalent
validator accepts a crafted wrong-vendor payload that the loader rejects. Other code
defects include unchecked clock-domain count, knowingly writing invalid power ordering,
device-ID-only fixed offsets and incomplete bounds checks. The live `ga100_oc` utility
uses private runtime RM clock controls, is hard-coded to GPU0, can resubmit unrelated
domains, ignores advertised ranges and can return success after rejected writes.

Keep `IDENTITY_OTP`, `VBIOS_FLASH/LOAD`, `SOFTWARE_SM_POLICY`, runtime OC and
`VALIDATION` as separate plans with separate artifacts. Full audit:
[`archives-oc-vix-audit-2026-11-23.md`](research-evidence/archives-oc-vix-audit-2026-11-23.md).

### 31.9 RAY 3.2.0 changes and limits

RAY 3.2.0 now:

- independently validates native capture envelopes, recomputes pass hashes/counts,
  identity, ABI/kind/status, entry/exit state and exact restores;
- automatically consumes same-artifact RIR when present;
- states that unsigned JSON is structurally verified, not cryptographically authenticated;
- emits separate conventional, occupied-FF, zero-gap, active-IFF and tail hashes;
- certifies a locked controller MAIN view rather than claiming the active IFF interval
  is immutable OTP;
- models persistent DSOV by reset domain;
- includes secure WDATA/resense observations;
- records the `0x1f`/`0x3f` IFF encoding reconciliation;
- observes physical TPC defects, disable, RECONFIG, control, RECONFIG override,
  disable-extend and effective status as distinct layers;
- evaluates the current status formula only when control and disable-extend are zero;
- retains five access levels and has no generic MMIO-write, volatile executor or OTP
  executor.

At this section-31 snapshot, the helper ABI remained 5 and helper source was 3.2.0
because its Level-2
allowlist was expanded for the TPC layers; the historical 2026-11-17 captures remain
bound to the preserved 3.1.1 helper/source and are verified as historical artifacts.

The exact four-card envelope, region hashes and same-artifact RIR replay are pinned in
[`170hx-ray-certified-crosscheck-2026-11-23.md`](research-evidence/170hx-ray-certified-crosscheck-2026-11-23.md).
The separately hashed shareable edition and its intentionally bounded provenance-only
differences are verified in
[`170hx-ray-sanitized-validation-2026-11-23.md`](research-evidence/170hx-ray-sanitized-validation-2026-11-23.md).

Nothing in 3.2.0 authorizes an OTP action. `full-write --execute` still stops at
`EOPNOTSUPP` with no WDATA/CMD_WRITE/GPIO/timing surface.

### 31.10 Goal documents and staged decision

The controlling goal plans are:

- [`goals_persistent_dsov0.md`](research-evidence/goals_persistent_dsov0.md);
- [`goals_read_everything.md`](research-evidence/goals_read_everything.md);
- [`goals_permanent_unlock_planning.md`](research-evidence/goals_permanent_unlock_planning.md);
- [`goals_a100_conversion_sm_unlock.md`](research-evidence/goals_a100_conversion_sm_unlock.md);
- [`goals_glitch_tuning.md`](research-evidence/goals_glitch_tuning.md).

The A100 path is four milestones: permanent defect-safe memory/compute topology,
device-ID migration, matching signed A100 VBIOS with tested recovery, then separate
software SS0/SS1 policy. Each milestone may consume only a cold-verified artifact from
the previous milestone. Do not combine first identity burn, first VBIOS flash, memory
unlock and OC.

### 31.11 Current go/no-go

| activity | decision |
|---|---|
| Offline verification of the four retained MAIN/RIR artifacts | **GO**; complete under locked-plane semantics |
| Level-1/2 observation on an active card | **GO only under the selected risk policy**; no live action was run in this update |
| New Level-3 controller acquisition | **GO only in an explicit maintenance window with the card unbound** |
| Passive/adaptive glitch R&D with immutable telemetry | **GO as a separate controlled experiment** |
| Persistent-DSOV claim beyond the tested reset class | **NO-GO** |
| Any permanent owner-card plan | **NO-GO** pending field/alias/prefix/electrical/recovery closure and independent review |
| RAY OTP execution | **unsupported / NO-GO** |

The best next action remains offline: review per-card topology targets against the
certified captures, repair functional test coverage, and design a reset-domain DSOV
experiment. No evidence added on 2026-11-23 makes a permanent burn safe.

## 32. 2026-11-23 final reconciliation: RAY 3.3.0, expanded live survey and feature gates

This section supersedes conflicting conclusions in sections 1–31 while preserving
their evidence chronology. It incorporates the final source pull, the generated
register inventory, a second non-disruptive four-card survey, strict format testing,
the newest raw media result and the target-ROM firmware identity correction.

### 32.1 Evidence ordering and current pins

Recency is a prior, not a substitute for evidentiary quality. For the same claimed
phenomenon the controlling order is: raw card/API artifact with identity and hashes;
current executable code; named and bounded bench report; screenshot; prose; relayed
or LLM-generated prose. A newer screenshot cannot erase an older raw failure without
showing a distinct card state or mechanism.

At this section's 2026-11-23 freeze, the `portz3r0/pico-ga100vfi-console` pin was
`d89f072df481ce2c1215269b11af9296e89b24fe`. The five commits after
`f21dfdf` are UI/documentation work: the corrected TPC sources remain, but the
ordinary FF path is still fixed to 222..487, RIR is absent, and classification still
writes `EN_SW_OVERRIDE=1` while describing the action as a DSOV write. The current
`dalzyu/pico-ga100vfi` pin remains `8be8296afe2a8a62a9d6ab76f641567f96b0323f`.
Section 49.1 supersedes only the phrase “current pin”: the later 2026-11-26 head
is `aba33dc63466f6ca013bc7860cee24cdec6d5c4d`. It does not retroactively alter
the code bytes or conclusions audited here.
The current gpcprobe lineage pin is
`c68e7fc05df6fba27e2ee8c5caad82bc70adf03b`; RAY keeps only the licensed kernel
BAR/ioctl lineage and independently hardens identity, BAR validation, ownership,
allowlists, transaction accounting and recovery.

### 32.2 Complete safe-read registry and the live result

RAY 3.3.0 generates one registry instead of maintaining divergent Python and kernel
lists. It contains 1,091 unique primary addresses. Of those, 1,066 are classified as
pure-read and present in the exact helper allowlist; 25 I1500 `DATA` ports are
catalogued as read-to-advance and excluded. The recovered GA100 shadow manifest
contains 771 names at 770 primary addresses; aliases are retained and conflicting
definitions fail closed. Manifest hashes are:

- core: `6da9cf...7554`;
- options: `6bd9a4...646c`;
- status: `1342ed...0301`.

The cumulative capture profiles are `core` 209, `fuse-reference` 250,
`shadow-full` 874, `hbm-static` 322, `hbm-i1500-latches` 442 and `all-safe` 1,066.
`all-safe` means that a read has no known device-state-advancing effect; it does not
promise that every value is stable or architecturally available.

On boot ID `7a9b34e1-ab2e-473a-8a48-c89df1dc2e49`, kernel 6.12.116, RAY performed
three `all-safe` passes on all four CMP cards while NVIDIA remained bound and the
existing `anemone` allocations remained present. It issued 13,080 allowlisted
`readl()` calls, zero direct MMIO writes, zero controller commands and zero OTP
commands. No card was unbound, reset, power-cycled or rebooted; the helper was removed
after the capture and no new Xid appeared. The raw artifact is
[`bound-all-safe-root.json`](research-evidence/170hx-ray-ai-ws-live-2026-11-23/bound-all-safe-root.json),
SHA-256 `9e0eedcbf1f413f8e47798f9f609e3a9cf70eed0dc7d2618081f6973366f94e7`.
The deployed source was SHA-256
`c3db2eecb3942f33516bd80d23486c066451f0677357be716afd75e64099291e`;
the Linux-built module was
`799da7f4e08e1a56d2970d9857e099c5868eadfc2764cc71982ce8f955160f7b`.
The deployed self-test and exact 1,066-offset Python/kernel audit both passed.

The immutable raw artifact says `coherent=false` only because the deployed classifier
treated repeatable availability responses as errors: four private-SFK shadows returned
all ones and empirical `PMC_BOOT_42` returned `0xbadf1100`. The final classifier marks
those unavailable. No required-stability register or sentinel changed. Volatile HBM
latches did change on two cards, confirming why value stability and read side effect
are separate properties. The raw artifact was not rewritten.

The exact final 3.3.0 release was then rebuilt and the safe survey repeated. Python
source SHA-256 is
`9631ecb7b2944f2acc0e0dc4d292dfbc1619bdd54547e4185955cc1c5faedf56`,
kernel source is
`003513e974c961aebfe27639a280bc1aba2aae74f2fd161c2591878b0833f4c0`,
and the Linux module is
`a6f721a30389a6fd8899ef1758a4e23ff3bb59114c64f120997106b842998982`.
The final artifact
[`final-bound-all-safe-root.json`](research-evidence/170hx-ray-ai-ws-live-2026-11-23/final-bound-all-safe-root.json),
SHA-256 `2d2b063f112faaff6c35527132df6bc0b61e72b18e340b73843a52075a826d65`,
again records 13,080 reads and zero writes/controller/OTP commands. All four cards
classify coherent with zero read errors, required-stability changes or sentinel
changes; card 01 has five explicitly volatile I1500 shadow-WDR changes and the other
three have none. The helper was removed and the pre-existing allocations remained.
This is the controlling final-release Level-2 artifact; the first capture remains the
classifier chronology.

### 32.3 Four-card control, topology and `S/F/B/L/E` cross-check

All four live cards directly read `DSOV=1`, `EN_SW_OVERRIDE=0`,
`IFF_SW_FUSING=0`, `CRC_STATUS=0x55`, idle `FUSECTRL=0xe0040000`, EFP=1,
DFP=0, bypass=0 and `IFF_RECORD=0x01fb01e8` (start 488, last 507). Their FBP
option/defect masks are `0x852/0x840`; FBPA, FBIO and ROP/L2 are
`0xc0330c/0xc03000`. GPC option/defect pairs are card-specific:
`01=0x23/0x01`, `41=0x49/0`, `82=0x15/0`, `c1=0x85/0`.

This Level-2 survey did not issue `CMD_READ` and therefore does not supersede the
certified 2026-11-17 MAIN/RIR captures. Together, the two evidence sets retain the
section 31.4 disposition: `S=222` is a 95% empirical scan-origin hypothesis and 0%
authoritative descriptor; `F` is exact only for one complete classified image;
`B=488` and `L=507` are 99% for the five qualified locked views, not universal;
508–511 are a spent/all-one tail in those views; `E=511` is 85% empirical and 0%
descriptor authority. Row 487 has 0% universal-allocation authority. Active IFF rows
remain state-qualified; conventional/occupied-FF/gap/IFF/tail hashes must be compared
separately and only between like control planes.

### 32.4 Feature gates after direct observation and newest raw evidence

| Goal | Strongest current result | Correct planning consequence |
|---|---|---|
| NVLink | All four cards: 3-bit global option `7`, 16-bit effective status `7`, defect/CP/control `0/0/0`; 12-bit per-link option/control/status `0/0/0`; PTOP at `0x2246c` advertises 12 links. | Global C1 bits 368–370 are not the per-link/PTOP map and do not redefine the 16-bit status/control plane. There is 0% direct functional owner-card proof. The separate hypothesis that global clearing plus still-unknown board/firmware prerequisites could become sufficient remains only 5–10%. Require MINION boot/training, board U11 clock/terminations/routing, peer enumeration, bidirectional traffic and error telemetry. |
| NVDEC/NVJPG/OFA | All four show NVDEC `0x1f`, NVJPG/OFA `1`, and separate security gates. A raw 2026-11-21 archive on a 20b5/80-GiB/126-SM/Gen4-x16 card reports NVDEC count 0/all codecs unsupported and NVJPG hardware `ARCH_MISMATCH`. | Physical FF coordinates remain 0%. The raw negative is 95% for that card. Later screenshot/prose is 15–25% behavioral and below 10% mechanism evidence. Emit no burn. |
| NVENC | All four read option/defect/CP `0/0/0` but effective status `3`. | Direct proof that obvious input planes are insufficient and likely no usable GA100 target has been demonstrated. Inventory PTOP/firmware/security/power; do not infer enablement from zero option/defect. |
| MIG | All four already have `SW_SMC_DISABLE=0`; SYS_PIPE option/status is `0xfe`; one die has defect `0x80`. | SW_SMC-zero is insufficient and target-zero is invalid. Require DevInit scratch, SYS_PIPE/GPC/engine topology, profiles, reset, free partitionable memory and isolation/workload proof. Screenshot create/destroy is 60–70% behavior, 5–10% mechanism. |
| ECC | Conventional aliases are well identified, but no physical FF coordinate or sufficient OTP recipe is established. Current software route coordinates overrides, FBPA/HBM/L2/poison/scrub and InfoROM request. | “No matching FF half” proved only that no backing was found in the mapped subset. Do not burn ECC. Validate correctable/uncorrectable injection, OS telemetry, scrub and HBM counters. |
| PCIe Gen4 x16 | Magic-D bit25 semantic confidence is 99%. Danylo reports an exact whole-word route on eight 8-GB cards (six x16, two x8), full-buffer/60-second transfers and no new AER/Xid, but supplies no raw logs or cold/long soak. | Keep isolated-bit and Danylo-exact routes as named/date-bound profiles. Extra whole-word bit meanings are only 10–30%; never globally normalize Magic-D. Width remains board/capacitor/platform dependent. |
| A100 ID/VBIOS | DEVIDA/DEVIDB coordinates are ~98/96%; one raw converted 20b5 card is strong behavioral evidence. | Migration is staged. Current Zagitta recipe selection changes from full `ga100` on 20c2 to reduced `ga100_hbm` on 20b5, potentially dropping CMP SM/ECC/PCIe/relink/handoff policy. `post_identity_software_policy_diff` is a hard gate. |
| OC | Runtime RM offsets, VBIOS ceilings/in-memory override and HBM FBPA PLL NDIV are distinct mechanisms. | No bin/Vmin/clock fuse burn is justified. Treat runtime clock offset, in-memory VIX load, persistent flash and HBM NDIV as separate experiments. |

The raw media archive is
`discord-export/1520424135245693040/1571932068181577919/media/nvmedia-test-results-pve1-2026-11-21-e3933d01012650cc.zip`,
SHA-256 `cbef5cd0bf7f79db3f5c969ec3936341856af605f684c602b2a03862bc776df2`.

### 32.5 Persistent DSOV and temporary redirection

No retained artifact demonstrates persistent non-OTP `DSOV=0`. The GA100 mapping
places DSOV in conventional primary row 0 bit 5 and redundant row 1 bit 5; its status
register is read-only. Software IFF uses volatile SRAM loaded through
`EN_SW_OVERRIDE`, IFF range, controller address/data and trigger state; the recovered
sequence explicitly clears the enable/range and requires a fundamental reset to
resense. Therefore a one-time RAM setting cannot make DSOV cold-persistent.

The only currently plausible non-OTP persistence model is operational replay: gain an
early trusted/exploited writer on every boot/reset and reapply software-IFF/override
policy before consumers. That is not fuse persistence. A same-powered glitched DSOV0
session may be useful for temporary map experiments, but every reset class must be
tested separately and cold power remains the rollback. Passive baseline capture must
precede the current console classifier because it mutates `EN_SW_OVERRIDE`.

### 32.6 Target-ROM firmware identity correction

The target/user cards are subsystem `1585` and use VBIOS `92.00.6D.00.0A`. The
retained target image is `cmp-wiki/files/CMP170HX_92.00.6D.00.0A.rom`, SHA-256
`789e8f8d4c70dc9eb114c9fdcef6ed2d00aedf15a1eca522519de02042818723`.
The separately retained `cmp170hx-1586-92006D0001-stock...rom`, SHA-256
`573a3f6862c5ff56fd3250e9d432fa33484ebdfd0c8a888de8f57c3cb871abac`,
is subsystem `1586` / VBIOS `92.00.6D.00.01`, which current cmp.wiki identifies
as a 32-GB variant; it is corroborating evidence, not the target stock ROM. Both
images contain the same FWSEC secure ciphertext and decrypt to SHA-256
`54a5e3ddc50f2c809b2b28901a2f532c61f84368f742c59aadb1dca60e09f108`,
a June 3, 2021 build. That build is not the March 5, 2021 10-GB FWSEC used in
older notes. Every March-build function offset or gadget claim must be re-anchored
before use. The HULK debug payload is also byte-identical across the compared
images, SHA-256
`f082231558f5515d860f0a1aa8a0aa7da35c9369599d1067a47c0e2013af8004`.

The strongest standalone decrypted artifact remains `ga100_secure...dec`, 34,304
bytes, SHA-256 `0a1f5bda54da70d51bd552319f55ddbff3c40acdbfa524bb241d8d04bb86f0e8`.
Its supplied disassembly reconstructs the plaintext exactly, and the public debug AES
key independently decrypts the retained July ciphertext to the same bytes. No complete
decrypted target GSP/SEC2/DevInit container was found; this remains a material gap.
The exact Booter/HULK/GSP/SEC2 inventory, ROP contradiction and per-artifact
certainties are in
[`decrypted-firmware-inventory-2026-11-23.md`](research-evidence/decrypted-firmware-inventory-2026-11-23.md).
The corresponding standalone
[`firmware artifact bundle`](research-evidence/ga100-firmware-artifacts-2026-11-23/README.md)
retains the complete bounded 203-file GA100 binary/container population, 141
disassembly/symbol/section companions, two directly related new-WPR comparisons,
four canonical card ROMs, descriptor-bounded encrypted/decrypted module slices and
the complete ROP archive under aggregate SHA-256 manifests. The A100 comparison
offsets are descriptor-derived: FWSEC `0x14a64/0xb600` and HULK
`0x2ca1c/0x3700`; their public-debug-key plaintext hashes reproduce exactly.
The newly identified July `app_0_code` is an exact 23,552-byte secure app from one
generated GA100 Booter build, but is distinct from the later 34,304-byte Booter.
The older file named as a production Booter header extracts to the same
all-plaintext bytes as the reconstructed debug image and has a zero production
signature; its filename is not production-image evidence.
No retained artifact binds a successful patched-GSP hardware boot to the absent
29,381,504-byte image whose claimed stock SHA-256 is
`d157e3b7dd5da2ca8d1ccb6ca98958f9e35d10a9ef7326277ebac133e4b0d1a7`, so that
claim remains testimony rather than reproducible proof.

### 32.7 RAY 3.3.0 format, planner and access contract

The access ladder is now six explicit levels: passive metadata, allowlisted BAR read,
semantic controller read, offline plan, volatile write policy and OTP write policy.
Level 4 was added so planning is not mislabeled as mutation. Levels 5/6 still have no
executor; `apply --execute` is refused and `full-write --execute` ends at an
unconditional `EOPNOTSUPP` checkpoint after typed confirmations.

The planner provides `evidence-only`, `public-model`, `cross-checked-theory` and
`compare`. External plans are inventoried by hash/schema/declarations only and never
imported as operation authority. Every goal produces zero physical operations.

Strict import/export now distinguishes authentic current/legacy Danylo backups,
RAY's explicitly nonconformant Danylo projection, generic MAIN/RIR JSON, RAY,
xPatrik/kprinssu, ga100-fuse-re, ffcalc, indexed text, JSONL and raw u32le. It
recomputes row hashes, preserves actual identity/controller claims, never fabricates
missing read errors, records losses and refuses sparse-to-full coercion. Burner-shaped
ffcalc, xPatrik and Danylo projections require `--allow-unsafe-projection`; the flag
permits serialization only and creates no planning, validation or write authority.
Real fixture round trips and the full Python 3.15 self-test passed.

The controlling four-card compare plan is now hash-bound to the final coherent
Level-2 artifact (`2d2b063f...26d65`), not to the earlier classifier chronology.
All four specimen evidence states are coherent; all 11 goals remain non-executable
and the plan emits zero operations. Four additional RAY 3.3.0 compare plans exercise
the certified per-card complete-MAIN/repeated-RIR analyses: each records a coherent
512-row controller image, exact repeated RIR and GA100-semantic validity, but still
emits zero operations because descriptor, monotonicity, prefix, IFF-frontier and
recovery proofs are incomplete. The exact artifacts and hashes are in
[`170hx-ray-3.3.0-validation-2026-11-23.md`](research-evidence/170hx-ray-3.3.0-validation-2026-11-23.md).
The former plan/apply/readiness trio bound to the earlier `coherent=false` capture is
retained with `-pre-final-capture-` filenames as historical regression evidence only.

### 32.8 Final operational decision

RAY 3.3.0 improves observation and prevents evidence laundering; it does not make an
irreversible plan complete. The current decisions are:

- Level 1 metadata and Level 2 allowlisted reads: **GO** within their declared side-
  effect model; the new four-card artifact demonstrates the bound Level-2 path.
- Level 3 MAIN/RIR: **GO only in a true maintenance window on one cleanly unbound card**;
  reuse the certified existing images while workloads are active.
- Offline decode/format conversion/planner comparison: **GO**, with strict loss and
  provenance gates.
- Passive adaptive glitch research: **GO only as a separately instrumented experiment**;
  stop on Goldilocks/partial/poison and preserve the session.
- Persistent DSOV, temporary-map claims across untested reset classes, any permanent
  owner-card plan or RAY write execution: **NO-GO / unsupported**.

The exact test record is
[`170hx-ray-3.3.0-validation-2026-11-23.md`](research-evidence/170hx-ray-3.3.0-validation-2026-11-23.md).
The final
[`non-destructive/recoverable proposal`](research-evidence/non-destructive-recoverable-write-test-plan-2026-11-23.md)
and [`nice-to-have evidence/lab list`](research-evidence/nice-to-have-evidence-and-lab-access.md)
are separate documents; neither authorizes a hardware write or OTP burn.

## 33. RAY 3.4.0 hardening, candidate planning and firmware correction (2026-11-23)

This section is the correction layer over section 32. It does not relabel the 3.3.0
artifacts or the 2026-11-17 controller captures. Exact hashes, commands and residual
gaps are in
[`170hx-ray-3.4.0-validation-2026-11-23.md`](research-evidence/170hx-ray-3.4.0-validation-2026-11-23.md).
It records the pre-Level-3/full-dump 3.4.0 freeze; section 34 was the next
same-day release update and section 35 now controls current status.

### 33.1 Parser, registry and access result

RAY now fails closed on literal duplicate JSON keys, numeric row aliases, trailing
indexed-text garbage, empty embedded RIR passes, ambiguous MAIN/RIR carriers,
Danylo content-digest mismatches and malformed/lost ffcalc `option_words`. All eight
declared MAIN output formats re-import, with explicit loss/unsafe-projection gates.

The registry audit covers 1,091 unique addresses: 1,066 fixed pure-read offsets and
25 excluded stateful I1500 DATA ports. Python and kernel allowlists match 1,066/1,066.
This is a mechanical safety-set result, not semantic completeness: 461 entries still
lack interpretation confidence, 60 use generic source anchors, 330 safe addresses
are outside the selected direct header and no register is thereby granted planning
authority. Read/attestation accepts `20b5`, `20c2` and `2080`; discovery stays
`20c2` by default, and `20b5` controller access has a separate default-off gate.

The exact 3.4.0 bound-driver Level-2 run on `ai-ws` made 13,080 allowlisted reads
over four cards and three passes. All cards are coherent; there were zero direct or
helper MMIO writes, controller commands, OTP commands, stable-field/sentinel errors
or new Xids, and allocation CSVs before/after are byte-identical. This validates the
integrated helper Level 2. The active-owner Level-3 request deliberately fell back
to passive with zero operations. A later exclusive unbound maintenance campaign
then completed two `core` Level-3 MAIN/RIR transactions per installed `20c2` card,
with checked restoration, zero OTP commands and cross-session/cross-boot physical
hash equality. Legacy backend parity, live `20b5`/`2080`, controller fault injection
and KASAN/KCSAN/lockdep remain untested.

The final helper-hardening campaign subsequently completed 330,000 successful
allowlisted Level-2 reads across GCC/Clang release, userspace ASan+UBSan and
userspace TSan harnesses plus 25 load/read/refuse/unload cycles. GCC `W=1`, sparse,
Clang, clang static analysis and exhaustive cppcheck passed. Exclusive-open,
capability, identity, malformed-request and bound-controller refusal gates passed;
KFENCE recorded no bug or zombie and the bounded kernel-log delta was clean. These
results are a GO for that exact bound-driver Level-2 surface, not for a controller
transaction. The booted kernel has KASAN, KCSAN and lockdep disabled, so those
kernel checks remain **not run**; Level-3 timeout/poison/hot-remove/fault/race
campaigns also remain untested. The exact boundary and raw-log manifest are in
[`170hx-ray-kernel-hardening-2026-11-23.md`](research-evidence/170hx-ray-kernel-hardening-2026-11-23.md).

### 33.2 Decoder corrections

The old TPC status calculation was wrong. For the restricted state observed on the
four cards, the supported expression is:

```text
disable | (reconfig & ~reconfig_override)
```

It matches 32/32 retained GPC samples; `(disable | reconfig) & ~override` matches
only 8/32. Neither expression is promoted when control or disable-extend is nonzero.
The architectural maximum remains 64 TPC/128 SM, separate from effective state and
defect ceilings.

GA100 RIR continues to use the Ampere-specific linear format: address bits 15:2,
data bit 1, enable bit 0. The generic address-permuting encoder is not wired on
Ampere. Every card's active `0x0923` therefore means slot 14, address 584, forced
data 1. Duplicate-address precedence and arbitrary non-poison programming remain
unknown and fail closed.

FF/IFF validation now rejects wrong opcode lengths/first-word mismatches, distinguishes
physical and execution order, and partitions the full interval into FF span, zero
gap and IFF-side span including spent suffix. For empirical `S=222,E=511`, the four
cards remain `F=296/297/298/297`, `B=488`, IFF last 507, spent suffix 508..511.
These are strong population observations, not an official GA100 descriptor.

### 33.3 Real candidate-plan models, not write authority

The workspace companion planner now emits ten profiles per specimen across
`public-corrected`, `specimen-derived` and `ray-best-evidence`, while keeping
`public-faithful`, `comparison` and `recovery` separately typed. Each profile has a
complete old/proposed 512-row image, exact append list, all `n+1` prefixes, field and
co-resident-bit accounting, active-IFF and eight-word-RIR preservation, row-487
quarantine, recovery reserve, hypothetical append-only restoration and lifecycle
checks. An independent implementation reconstructs the images, records, frontiers,
prefix hashes, RIR, recovery and defect ceilings and rejects re-signed semantic
tampering.

The four empirical topology projections are 80 GiB and SM ceilings
112/124/124/126. They are not functional promises. The historical/cross-date
candidate artifact is SHA-256
`4fc7f9766a66049e0d8c82bf637de1dd8f4a3bc81d75826598b867c728934985`;
the later canonical `release-final-v2` same-capture Level-3 artifact is
`d2a163eed2f9f341ba97d19ba329ebe95850afc8b6b4d0c244169273b39f5f1f`,
derived from semantic capture
`81cb860a823b52fe04783b2e080a1e507b6eb9a205c0139d3a9968f60cacffd9`.
Every profile says `executable=false` and `execution_authorized=false`.
Same-capture evidence closes the cross-date input gap; it does not supply an
official descriptor, electrically qualified controller/program-source sequence,
cold-prefix result or OTP backend. The built-in plan/apply/full-write surfaces
remain zero-operation, `INTEGRITY_ONLY_BLOCKED` and `EOPNOTSUPP` respectively.

The public-faithful auditor normalizes four retained record histories and pins every
input hash. For that explicitly historical RAY 3.x reproduction, PLAN-01 is also
closed at the retained executable-algorithm level:
every distinct offline planner lineage was run against all four certified captures,
with 16/16 machine assertions and 12/12 tests passing on Python 3.14 and 3.15.
The decoder-only ga100-fuse-re corpus is inventoried separately rather than called a
planner.

That reproduction proves the following source behaviors, not hardware safety:

- ffcalc default emits no PCIe records when the captured current option words exist;
- Ethan adds the isolated PCIe trio but treats absent defect keys as zero;
- kprinssu reaches Danylo's final block map but wastes one same-value no-op row;
- Danylo's 17/21 November planners are identical, and its displayed SM count is four
  below each direct defect ceiling because it omits the observed RECONFIG override;
- public ffplan v2 refuses the one reserved-chain specimen rather than inventing its
  meaning;
- CMPGlitch primary+PES works as an ordered two-stage flow, while naively combining
  four independently allocated scripts collides at row 305; and
- its PES script hard-codes zero and would omit card 01's measured `PES_DEFECTIVE=7`.

The complete report is
[`170hx-ray-public-plan-reproduction-audit-2026-11-23.md`](research-evidence/170hx-ray-public-plan-reproduction-audit-2026-11-23.md),
with committed reproduction artifact SHA-256
`b2f7d2b6f0a54a3e47340414eaafd87d161c924d11212073f2c2babd59b9bc42`
and 12-case regression-test SHA-256
`37d012f72a9495427a104577276e0dd3e37333d926468c442c5bf59c6a636e02`.

### 33.4 Firmware/DSOV correction and emulation boundary

The repeated target-ROM tuple at absolute `0x6896` is not an EN_SW write. Exact
LS-UDE table bounds and the 12-byte `CONDITION_ENTRY` handler make it condition 147:

```text
<0x00820040, 0x00000001, 0x00000000>
(read32(EN_SW_OVERRIDE) & 1) == 0
```

Bytes/index are exact and predicate semantics are 99%; selection of condition 147
and the operation it gates remain unresolved. The named SEC2 production DSOV check
dispatches on GA102-and-later and is a success stub on GA100 in the retained tree
(99% for that tree). Target FWSEC has a validated CRC-status gate plus device-ID and
NVLink consumers, but no direct DSOV/EN_SW/IFF immediate. Literal absence is not
proof against computed or table-driven access.

The bounded scan covered 470 artifacts with zero scanner errors and 36 ELFs; no
inspected artifact proves cold-persistent non-OTP DSOV=0. Raw-slice emulation was
not run because IMEM entry/base, DMEM relocation/state, MMIO, privilege/authentication,
mailbox and reset state are incomplete. Inventing them would manufacture reachability,
not evidence. The source-qualified report and 47-row hash-verified source map are
[`ga100-firmware-dsov-boot-chain-re-2026-11-23.md`](research-evidence/ga100-firmware-dsov-boot-chain-re-2026-11-23.md)
and
[`ga100-firmware-dsov-source-map-2026-11-23.tsv`](research-evidence/ga100-firmware-dsov-source-map-2026-11-23.tsv).

### 33.5 Test matrix and final decision

Research/sanitized suites pass 52/52 and 50/50 respectively on Python 3.14 and
3.15; the complete companion-tools suite passes 63/63 on both. The
historical/cross-date candidate oracle passes 11/11 and the
same-capture oracle 9/9 on both. Built-in self-tests, real-fixture parity, Python
3.9 grammar parsing, exact allowlist comparison, the current Linux build and
`W=1` build pass. No real Python 3.9 runtime was available.

Therefore the accurate answer to “is every part fully tested and verified?” is
**no**. Declared parsing, read-registry, fail-closed access, decoder, conversion,
full-dump and offline candidate-plan semantics are deeply regression-tested, and
exact-current `20c2` Level 3 is verified on the four installed cards. Controller
failure recovery, live converted/glitch IDs, official descriptor authority,
KASAN/KCSAN/lockdep and Level-3 controller fault/race stress, electrical
programming, partial pulses, cold
boot/recovery, VBIOS transition and feature stability are not verified. No
volatile or OTP write was performed.

## 34. Final RAY release, full-dump and OTP-spec boundary (2026-11-23)

The audit that controlled the 3.4 freeze is
[`170hx-ray-final-release-audit-2026-11-23.md`](research-evidence/170hx-ray-final-release-audit-2026-11-23.md).
Current source identities are normal
`8c9c40f4766ea0d82093f8b51312952272a0fd8c6878aa4b0f5a90acce6d35ac`
and shareable
`4b9326e50d47ff47c594ab3189c0d5b653d48a677d19b03b4d2f8404480153d0`.
The then-current historical RAY 3.4 offline planner was version 0.2.0,
`2aaabe61e5cda08eefea08d8500e78efdfcad955c40e7407c92a4fdd37049682`.

The canonical layout-v2 `release-final-v2-bound-all-safe` passive/Level-2 bundle
is `COMPLETE`: 8 specimens, 99 artifacts and 100 manifest entries; its index and
manifest hashes are respectively
`dbd65c89f3e1fcb9441ea204caa79985a865e8afe86b11a8b6e3bad6fa464b55`
and `4558ab71982431bb313e1be3f4d7f9572e0c9619d341fcbc354c4131539a0c06`.
The canonical `release-final-v2-unbound-core` passive/Level-2/Level-3 bundle is
`COMPLETE`: 12 specimens, 248 artifacts and 249 manifest entries; its index and
manifest hashes are respectively
`1f30cfb0b7d81935c61d9621116bfa09c675a46ee9cc63d5e5604f0565996643`
and `5f1fdfd57598a047b22602b84bbef904aa0db4a22ea36bfd02e6c1979b6634f2`.
Earlier `release-final-*`, `final-*`, `exact-final-*` and unqualified iterations
are retained but superseded. Both normal
and shareable verifiers accept both local copies; direct manifest checking
accepts every entry; permissions are `0700` directories and `0600` files. The
unbound Level-3 products are exact-current `20c2` evidence. Optional MAIN/RIR
products for passive/Level-2 specimens are explicitly unavailable rather than
fabricated and are not completion failures.

The unbound semantic capture reports 4,160 controller `CMD_READ` operations and
8,336 operational MMIO writes used to select/read/restore the controller. These
are real operational state changes, not programming writes: the bundle reports
zero programming writes and zero OTP commands. The layout-v2 release oracle
re-imports all 64 MAIN exports and 32 RIR exports and validates all 48 plan-model
instances. `ffcalc` and `xpatrik` intentionally project rows 222..511; every other
MAIN format retains all 512 rows.

The hardware-inert OTP transaction specification now models sealed manifests,
independent review receipts, monotonic/nonblank preflight, one-attempt tokens,
timeout quarantine, journal recovery and negative production-build gates. Its
15-test Python/C suite passes on Python 3.14 and 3.15. This is a safety scaffold,
not a production write ABI: it contains no device writer and does not establish
the CMP board's electrical source, timing, privilege lowering, reset/resense or
cold-recovery behavior.

Forty exact-current staged manifests (ten candidate profiles per card) were also
compiled and verified against the matching pass-1 MAIN and RIR bytes from
`release-final-v2-unbound-core`. All retain `executable=false`,
`execution_authorized=false` and `hardware_backend_invoked=false`; their fresh-byte
attestation closes only the retained-capture mismatch. They still contain 24
distinct hard blockers, including the absent qualified electrical source/timing,
official descriptor, cold recovery, reviewed real ABI, trust root and final
authorization. Their inventory is
[`170hx-ray-otp-manifests-exact-current-2026-11-23/`](research-evidence/170hx-ray-otp-manifests-exact-current-2026-11-23/README.md),
with manifest SHA-256
`b7bf60eeb2778fa6a442b10999a81c70e1c47e59f158b77f90ef7976ccc4af83`.

The final go/no-go split is therefore:

| Claim | Decision |
|---|---|
| Exact-current four-card `20c2` Level 1/2/3 observation | **GO** within the recorded host/helper/profile boundary |
| Offline conversion, full-dump verification and candidate replay | **GO** for research; candidates remain non-executable |
| Live converted `20b5` capture | **NO-GO / specimen unavailable** |
| Live glitch-state `2080` capture | **NO-GO / specimen unavailable** |
| Official physical descriptor and authoritative numeric `S/E` | **NO-GO / unavailable**; `S=222,E=511` remain empirical/model bounds |
| Bound-driver Level-2 helper stress/static/KFENCE campaign | **GO** for the exact tested 3.4.1 surface: 330,000 reads; no controller transaction |
| KASAN/KCSAN/lockdep and Level-3 controller failure/race stress | **NO-GO / unavailable or untested** |
| Electrical fuse programming, volatile executor or OTP executor | **NO-GO / not implemented or qualified** |

An exact-current controller read is not a controller write qualification. A
same-capture plan that passes every offline oracle is still not an authoritative
burn plan. These distinctions are evidence boundaries, not revocations of the
owner's authorization to perform future experiments after the missing hardware
and electrical prerequisites are independently closed.

## 35. Controlling RAY 3.6.1 release, exact-current full dump and v2 execution boundary (2026-11-23)

This section supersedes sections 31–34 **only as the current status and release
boundary**. Those sections remain dated records of what was known and implemented
at each freeze. In particular, statements there that all `full-write` operation is
unconditionally `EOPNOTSUPP`, that no backend exists, or that the 3.4 bundles are
the current release do not describe RAY 3.6.1. The legacy v1 path still refuses;
the separately sealed v2 path is a narrow experimental blank-main-array-FF append
implementation with much stronger live gates. No retained evidence says that a
real pulse has been attempted.

The controlling validation record is
[`170hx-ray-3.6.1-validation-2026-11-23.md`](research-evidence/170hx-ray-3.6.1-validation-2026-11-23.md).
The exact-current hardware evidence is
[`170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/`](research-evidence/170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/README.md).

### 35.1 Exact implementation and evidence identities

| Item | SHA-256 |
|---|---|
| normal RAY 3.6.1 | `25c88f47f3793cd95e959c67871d603e6de887dd80df0167032ba4a27ab97dca` |
| shareable RAY 3.6.1 | `2a0423dbc0f44333f4386610977690bd01fbb6da107660c800a81f9cbc3e0b87` |
| helper source 3.6.1 | `c7e43f4f5ee445089ee405eeea7dff40c700a28fecea44c35bc29554997a4690` |
| helper UAPI ABI 5 | `ff29fcb6d6af5ea7e15b690dd0c484d189d5be1d7c32df8bd1461cb3eeb8ef74` |
| module built on `ai-ws` | `6246744f971defdcbd498d3db13b229298003823d29f5b95d6290b00e1cefb9e` |
| candidate planner | `1c8f2fbf66bb057cbc07cb8808b539ff7f35ea8aaa684f24f8a2dfae8ccf1ce5` |
| v2 manifest compiler 0.3.1 | `1a6741f5035752e2df0aecd63d4c1a773bb559da13f2bbdfc62c79fd9125159e` |
| normal/shareable v2 backend | `dc146ed3373ff2ede1cfdc464e2f3ec4f53d1fb165409a9b4af073d4d9e0fe81` |
| controlling four-card candidate | `95552f739b016f17cc65146462bd6ceee9b10d01032dd42777afb68d5452e4a6` |
| semantic capture | `a33a8d25d7c874ffffa48fa7222e00e171236d074822f028fe990fd1cb6437b2` |
| full-dump index | `4078f8fa0e08944289dd7073e5b55b334f5dd968b04296f50164313e40491b46` |
| full-dump `SHA256SUMS` | `7399c5ddc24fcaa6fa3b4265282e633f1fb2612fa825fb33917e3bf6af355f92` |

The normal and shareable front ends intentionally have different source hashes
because provenance text differs. Their backend and helper logic are byte-identical.
Hashes establish the tested identity, not feature semantics or electrical safety.

### 35.2 Failed-closed discovery and corrected exact-current acquisition

The first 3.6.0 all-safe campaign stopped before a controller transaction. Six
optional graphics-runtime registers returned stable `0xbadf...` availability
responses on every pass, but the catalog still classified any such response as a
read error. The retained failed campaign proves safe refusal: it issued no
controller command, programming write or OTP command. RAY 3.6.1 corrected only
those six entries to the explicit `availability` class. A `BADF` value at a
required, controller, sentinel or otherwise unexpected coordinate still fails
closed; the fix did not create a global ignore rule.

The rerun used the exact 3.6.1 sources above, four explicit BDFs, profile
`all-safe`, three direct-register passes and every observation level through
semantic MAIN/RIR. It produced:

| Observation | Cards | Direct reads | Controller reads | Operational helper writes | Programming writes / OTP commands |
|---|---:|---:|---:|---:|---:|
| passive | 4 | 0 | 0 | 0 | 0 / 0 |
| Level 2, all-safe BAR | 4 | 13,080 | 0 | 0 | 0 / 0 |
| Level 3, semantic MAIN/RIR | 4 | 13,080 | 4,160 | 8,336 | 0 / 0 |

The sealed layout-v2 bundle is `COMPLETE`: three observations, 12 specimens, 248
artifacts and 249 manifest entries, with zero requested failures and zero
fabricated rows. Its 16 unavailable products are the intentional MAIN/RIR
projections for passive and Level-2 specimens, which never claimed controller
rows. Every compatible semantic MAIN and RIR format was emitted and independently
re-imported. Target-host, normal-local and shareable-local verification all report
`valid=true`, zero errors and 249 matching entries.

Each card has two identical complete MAIN passes and two identical complete RIR
passes, exact idle `FUSECTRL=0xe0040000`, checked entry/exit restoration and bound
helper/card identity. After acquisition all four devices remained `10de:20c2`,
unbound, runtime-active, PCI command `0x0002`, on the same boot, with no new Xid or
helper failure. Services were intentionally not restored and the host was not
rebooted.

This is a **GO** for exact-current observation and covered conversion on those four
cards. It is not a converted-identity, held-glitch, OTP, cold-persistence or
functional-unlock result.

### 35.3 Historical 3.6.1 freeze: ten research profiles, six admitted profiles and 24 manifests

This subsection records the 3.6.1 freeze and is superseded by Sections 41 and
43 for current counts. Its files remain immutable evidence rather than being
silently relabelled as the later 11/7/28 result.

The controlling candidate contains ten non-executable research profiles per card.
They preserve alternatives and contradictions for comparison; they are not ten
ways to enter the backend. The independent v2 compiler admits only six exact
field/stage sets:

- `specimen-80gb-hbm` (historical artifact ID) / `specimen-hbm-to-defect-ceiling` (accurate CLI alias): 64/80/96 GiB is calculated per specimen and the name never forces 80 GiB;
- `specimen-more-sm`;
- `specimen-nvlink-global`;
- `specimen-pcie-gen4-isolated`;
- `specimen-a100-20b5-identity`; and
- `specimen-sys-pipe-to-defect-experimental`.

All four cards times those six profiles produced 24
`170hx-ray-otp-sealed-manifest-v2` files. Every file passed compiler and runtime
policy verification and is bound to candidate SHA-256 `95552f...e4a6` and native
capture SHA-256 `a33a8d...37b2`. Their status words must be read literally:

```text
execution_eligible      = true
execution_authorized    = false
hardware_backend_invoked= false
```

Eligibility means the manifest passed schema, source, replay, blank-row,
monotonicity and allowlist checks. It does not assert that the named feature is
correct or that a pulse is safe. The identity profile additionally requires an
atomic two-operation DEVIDA/DEVIDB policy and forbids the ordinary one-row test
shape. The other five profiles permit—but do not make safe—the one-row, cold,
recapture and replan lifecycle.

The v2 live backend requires a unique BDF and profile, exact canonical ownership,
a fresh same-session two-pass native `DSOV=0` held-state capture, equal hard/FF
rows through 487, exact RIR, a bound IFF suffix, initial-EFP branch selection, an
armed-plane two-pass recapture, independent receipt, controlling-TTY phrases, a
create-only durable journal, two complete expected-image passes after each row and
a native post-cold capture with physical-power attestation. It exposes no generic
address/value programming API, automatic retry or resume. The observation kernel
helper still has no OTP or generic-write ioctl.

No retained owner card satisfies the held-state prerequisites. Therefore v2
offline compilation, verification, refusal and policy logic are implemented and
testable; a real electrical pulse and its recovery behavior are **not yet
demonstrated**.

### 35.4 Public-plan contradiction: `0x0580` is not the current isolated result

The newest timestamp-qualified evidence changes the isolated PCIe chain-2 block-39
transition for the measured `0x0782` baseline. Older public planners reproduce
`0x0782 -> 0x0580`, clearing bits 9 and 1. The current isolated plan uses
`0x0782 -> 0x0582`, clearing bit 9 while preserving bit 1. The reproduction audit
now records this as `public_only {2:39: 0x0580}` versus
`candidate_only {2:39: 0x0582}`; it no longer calls the old output a match.

This correction is strong for that evidence lineage and baseline, not a universal
cross-die authorization. A planner that silently emits `0x0580`, ignores the
current option word, or overwrites the whole block remains unsafe for the isolated
Gen4 objective.

### 35.5 Earliest-DSOV persistent-skip result

The expanded boot-chain, firmware, ROM-condition, source and current physical-image
audit found **no earlier persistent fuse or policy predicate that skips DSOV
population**. Confidence is 92% for absence of an established mechanism in the
bounded retained corpus, but only 45% for global absence: immutable ROM/RTL is
missing and computed or table-loaded accesses can evade literal scans.

The directly evidenced persistent mechanism remains repair of both conventional
DSOV aliases through suitable RIR records; that changes sensed fuse state rather
than bypassing its population. The owner cards have no two usable RIR records, and
their occupied `0x0923` record cannot monotonically encode either required
force-zero repair. The ROM condition-147 tuple is a read predicate over
`EN_SW_OVERRIDE`, not a persistent write, and its selected action is unresolved.
The named SEC2 production DSOV check is a GA100 success stub in the retained tree,
so it is not the sought earlier GA100 gate.

Consequently, “glitch once, set a different fuse, then skip DSOV on later boots”
has no supported target in this corpus. A new immutable-ROM/RTL disclosure or a
controlled differential cold-boot specimen would be needed to reopen it as an
execution strategy.

### 35.6 Current evidence decisions

| Claim or surface | Controlling decision |
|---|---|
| Exact-current four-card `20c2` passive/Level-2/Level-3 observation | **GO** for the recorded host, helper, profiles and state |
| Full-dump sealing, all compatible JSON/JSONL/text/raw-u32 projections, strict re-import and offline candidate replay | **GO** for the covered formats and models; lossy formats remain explicitly labeled |
| 3.6.0 unexpected optional-availability behavior | **Closed by fail-closed evidence and the narrow 3.6.1 catalog correction** |
| `20b5` and `2080` input acceptance/refusal paths | **GO for software validation and fixtures; live evidence awaits an actual converted or held-glitch specimen** |
| Live post-conversion `20b5` or held-glitch `2080` capture | **External specimen prerequisite not met**; authorization cannot synthesize that state |
| Ten-profile research planning and six-profile v2 admission | **GO for offline consistency and comparison**, never blanket field authority |
| 24 exact-current v2 manifests | **GO as eligible, unauthorized offline artifacts**; zero backend invocation |
| Legacy v1 `full-write` | **Refuses with `EOPNOTSUPP` by design** |
| Experimental v2 backend | **Implemented and fail-closed**; live/electrical/cold execution remains unqualified |
| Universal GA100 physical descriptor and official `S/E` | **Not established**; `S=222,E=511` are empirical/model bounds, not official constants |
| Every register/field semantic | **Not established**; retain the per-field confidence/source register and refuse unknown planning authority |
| Static/helper hardening | **GO only for the exact completed compiler/static/ABI/fault/refusal matrix** |
| KASAN/KCSAN/lockdep Level-3 stress | **Environment prerequisite not met** on the booted kernel; no claim of runtime coverage |
| Earliest persistent DSOV-population skip | **Bounded negative** (92% corpus, 45% global); no executable mechanism identified |
| Real OTP pulse, partial-pulse recovery, cold persistence, A100 VBIOS migration and post-unlock stability | **Not demonstrated**; each requires its own retained evidence and cannot be promoted by wording |

The operational rule is therefore narrower than either “everything is blocked”
or “authorization makes everything GO.” Observation, conversion, planning,
compilation and refusal have earned their stated GO boundaries. Irreversible and
post-conversion claims become GO only after the corresponding physical specimen,
electrical transaction, cold capture and functional result exist.

## 36. Layered HBM/SM oracle and dated floorsweep correction (2026-11-23)

The controlling formula audit is
[`ga100-topology-capacity-formula-audit-2026-11-23.md`](research-evidence/ga100-topology-capacity-formula-audit-2026-11-23.md).
The dated Discord/source audit is
[`discord-topology-floorsweep-media-provenance-2026-11-23.md`](research-evidence/discord-topology-floorsweep-media-provenance-2026-11-23.md).
They supersede every earlier use of one unqualified “unlockable” capacity or SM
number.

### 36.1 Exact-current results and formulas

| BDF | HBM effective | HBM disable | HBM defect target | SM effective | SM disable | SM defect ceiling |
|---|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 64 GiB | 64 GiB | 80 GiB | 74 | 74 | 112 |
| `0000:41:00.0` | 64 GiB | 64 GiB | 80 GiB | 74 | 74 | 124 |
| `0000:82:00.0` | 64 GiB | 64 GiB | 80 GiB | 74 | 74 | 124 |
| `0000:c1:00.0` | 64 GiB | 64 GiB | 80 GiB | 74 | 74 | 126 |

For the Hynix 8-GB-card geometry only:

```text
expand2(FBP)[2*i +: 2] = 0b11 when FBP[i] is set, else 0
require FBPA == FBIO == ROP_L2 == expand2(FBP) for an exact whole-FBP class
HBM_GiB(layer) = 8 * (12 - popcount(FBP_layer & 0xfff))
```

Four disabled FBPs give 64 GiB, two give 80 GiB and zero give the 96-GiB
architectural arithmetic. The four owner cards are exactly pair-closed at every
captured defect/disable/status plane. A working 96-GiB 8-GB CMP specimen is not
present in the retained evidence. If companion planes disagree, exact capacity is
**unknown**; the lowest scalar count across planes is diagnostic only and is not a
joint-topology lower bound because mismatches can be disjoint.

For compute, use GPC and TPC masks from the same layer:

```text
SM(layer) = 2 * sum(
    0 if GPC_layer[g] else 8 - popcount(TPC_layer[g] & 0xff)
    for g in 0..7
)
```

This gates TPCs by their parent GPC and never subtracts PES as another SM loss.
PES/ROP-L2 remain required routing/dependency closure. With zero control and
disable-extend, the 32 retained per-GPC samples support:

```text
TPC_STATUS = TPC_DISABLE | (TPC_RECONFIG & ~TPC_RECONFIG_OVERRIDE)
```

The public `(DISABLE | RECONFIG) & ~OVERRIDE` form is contradicted because it
would allow an override to erase a hard/FF disable. No formula is promoted for
nonzero control or disable-extend.

### 36.2 Permanent versus software floorsweep

The permanent defect-preserving target, current native count and later
RECONFIG/GSP override are three different states. Current multi-card evidence
shows four additional SMs after the pre-GSP `0x820a40 + 4*gpc <- 0xff` override
on the sampled cards, but “minus four” is not an architectural constant. A future
VBIOS/GSP can repopulate RECONFIG differently. Therefore every plan must report:

1. current effective/status count;
2. permanent defect-preserving fuse ceiling;
3. post-fuse native count with the selected VBIOS/GSP policy; and
4. measured software-visible count after any EFI/driver override.

GPC/TPC/FBP-only edits are incomplete. xPatrik's retained single-card history
failed GSP boot until PES and ROP/L2 dependencies were completed. The CMP path
also required software memory geometry plus Gen4 PHY/retrain work. The one-card
A100 path supplied native 80-GiB geometry and Gen4, but still needed a 124-to-128
RECONFIG override and FMA-speed policy; another reported conversion disappeared
from the bus. These are path-specific observations, not universal promises.

### 36.3 Public-tool corrections and provenance

- The newest ffcalc scalar SM result is a physical/defect ceiling because it omits
  the later RECONFIG layer; it is not the guaranteed native post-fuse count.
- The current pair-closed FBP calculator is arithmetically correct for 64/80/96,
  but missing defect fields cannot establish an unlock ceiling and must not become
  zero by default.
- “8 GiB per stack” is the wrong unit here: the observed Hynix density is 8 GiB
  per FBP and two non-contiguous FBPs per 16-GiB physical site.
- `CMPGlitch.zip` is xPatrik's Discord attachment at message
  `1571680867695464580`, SHA-256
  `e395005c6f163ff858d5902b4ce8025ce80b58dc8994f5d3826608f7eced21f5`.
- `ff_message3.txt` is RazK's question/attachment at message
  `1572044176890011789`, SHA-256
  `7ca85220d8de760b06d53de7d2c8e19d35fd7c5be4d6e2eda7ca6ecaf2d91833`.
  It reflects Samuel Hayden's preceding safety warnings but is not his authored or
  endorsed plan.
- The newest NVDEC/NVJPG evidence is a 2026-11-22 screenshot/report, not a
  reproducible source/binary/raw log. It does not claim NVENC; no GA100 NVENC
  execution evidence was found.

RAY now fails closed on missing or inconsistent topology planes, emits architecture,
defect, disable and effective layers separately, and retains 0% confidence that a
clear defect bit alone proves functional health. The historical profile ID
`specimen-80gb-hbm` remains stable for sealed v1 artifacts; the CLI alias
`specimen-hbm-to-defect-ceiling` is preferred, and the computed target—not the
legacy name—controls whether a coherent specimen is 64, 80 or 96 GiB.

## 37. Dual end-state plans, firmware-derived register mining and EN_SW (2026-11-23)

The full ordered plans are
[`170hx-ray-dual-unlock-paths-2026-11-23.md`](research-evidence/170hx-ray-dual-unlock-paths-2026-11-23.md).
They share one defect-preserving topology foundation and then deliberately diverge:

1. **A100 path:** topology and isolated PCIe policy first; cold validation as `20c2`;
   redundant device-ID A/B records as the final fuse commit group; matching signed
   A100 80-GB ROM; native memory/Gen4 validation; then a separately hashed pre-GSP
   RECONFIG/rate policy for any remaining eligible SMs.
2. **CMP path:** topology and isolated PCIe policy first; retain `20c2` and the CMP
   ROM; then use target-capacity-specific memory geometry, pre-GSP RECONFIG/rate
   policy, reviewed PHY field writes, endpoint/root-port target-speed changes and one
   bounded retrain sequence.

The order is a safety dependency, not styling. FBIO/FBPA/ROP-L2 precede the FBP
activation boundary; TPC/PES/ROP-L2 precede GPC activation; both identity records are
one non-interruptible commit group; identity follows topology so a topology failure can
still be diagnosed on the known CMP boot path; the A100 ROM follows fused identity
because its boot gate is identity-bound. Neither path is “fuses only,” and a copied
fixed-row plan is invalid for another die.

### 37.1 Register constants recovered from executable dataflow

The controlling evidence report is
[`ga100-firmware-en-sw-register-mining-2026-11-23.md`](research-evidence/ga100-firmware-en-sw-register-mining-2026-11-23.md).
It searched every retained readable/decrypted GA100 artifact while keeping target CMP
firmware, comparison ROMs and development/integration ELFs in separate evidence
classes. Exact-dword scanning alone is insufficient. Three independently validated
instruction forms recover additional references:

```text
Falcon array:        (quarter_address + index) << 2
RISC-V absolute:     (lui_upper << 12) + signed_addi_low
LS-UDE BAR0 window:  0x14000000 + bare_register
```

Target FWSEC directly or synthetically references these material topology arrays:

| Array | Address rule | Executable evidence | Certainty |
|---|---:|---|---:|
| `CTRL_OPT_TPC_GPC[g]` | `0x820838 + 4*g` | quarter `0x20820e`, add, shift | 99% |
| `RECONFIG_OVERRIDE_TPC_GPC[g]` | `0x820a40 + 4*g` | direct loop plus quarter `0x208290` | 99% |
| `STATUS_OPT_ROP_L2_FBP[i]` | `0x820d70 + 4*i` | quarter `0x20835c`, add, shift | 99% |
| `CTRL_OPT_ROP_L2_FBP[i]` | `0x820970 + 4*i` | quarter `0x20825c`, add, shift | 99% |
| `STATUS_OPT_TPC_GPC[g]` | `0x820c38 + 4*g` | quarter candidate `0x20830e`; dereference dataflow incomplete | 90% |
| `DISABLE_EXTEND_OPT_TPC_GPC[g]` | `0x822800 + 4*g` | quarter `0x208a00`, add, shift | 99% |

The target also contains a predicate-gated clear: only one branch clears GPC control,
the 32-dword range `[0x820838,0x8208b8)`, and the 16-dword PES-control range
`[0x8209bc,0x8209fc)`. “FWSEC always clears every control” is therefore false. The
predicate's product meaning remains unknown.

The symbol-bearing PMU comparison ELF confirms the RISC-V synthesis rule for
`STATUS_OPT_GPC 0x820c1c`, `STATUS_OPT_NVDEC 0x820c24`,
`STATUS_OPT_NVENC 0x820d68`, `STATUS_OPT_SEC 0x820c28`,
`STATUS_OPT_FBIO 0x820c14`, `OPT_GC6_ISLAND_DISABLE 0x820568`,
`OPT_PRIV_SEC_EN 0x820434` and `OPT_TS_DIS_MASK 0x821004`. These are 99%-certain code
references in that ELF but only 55%-certain evidence for the production firmware
deployed on the owner cards.

LS-UDE proves a separate read/conditional-write path:

```text
if (read32(0x820148 /* OPT_DEBUG_FEATURE_SW_OVERRIDE_ENABLE */) & 1)
    write32(0x820520 /* OPT_PCIE_MAGIC_BITS_D */, 0x00200000);
```

`0x00200000` is bit 21. The descriptor's `GEN4_SPEED_DISABLE` is bit 25,
`0x02000000`. Calling this branch a write to the documented Gen4-disable bit is a
one-bit-position and one-hex-digit error. The meaning of bit 21 remains unknown.

### 37.2 EN_SW is a selector/gate, not an OTP or DSOV write

The narrowest model consistent with all retained code and captures is:

```text
physical conventional rows --RIR/sense/physical IFF--> logical OPT/status shadow
                                                              ^
direct OPT writes or a volatile SW-IFF image -----------------+  when EN_SW is allowed

physical FPF rows ----------------------------> separate FPF shadow/override path
```

This is an inferred mux model, not an official block diagram. The implementations
nevertheless prove distinct operations:

- direct software OPT override enables `EN_SW_OVERRIDE`, writes logical OPT MMIO and
  reads it back;
- software IFF enables EN_SW, selects an IFF interval, writes volatile row data with
  `IFF_SW_FUSING`, and verifies it through the controller;
- physical row read still uses `FUSEADDR`, `FUSECTRL.CMD_READ` and `FUSERDATA`;
- physical sense disables EN_SW before sense/reset;
- OTP separately enables its programming source and issues `FUSECTRL.CMD_WRITE`;
- FPF has its own controller and sense sequence.

Consequences and confidence:

| Claim | Correct disposition | Certainty |
|---|---|---:|
| EN_SW makes DSOV zero | no evidence; the controls are distinct | 0% |
| EN_SW burns or repairs OTP | false for the recovered software paths | 99% |
| raw physical reads switch to an alternate map merely because EN_SW is set | not established; the API is unchanged | 10% for the claim |
| EN_SW can feed caller-supplied logical floorsweep values when policy/PLMs permit | implementation-backed, but firmware consumption is field-specific | 95% API / 60% production effect |
| EN_SW is cold-persistent | no evidence; resense disables it | 0% evidence / 98% likely nonpersistent |
| EN_SW redirects FPF | unsupported; FPF is separate | 5% |
| physical RIR is bypassed by EN_SW | unknown; no target trace establishes the mux point | 35% model confidence |

The target VBIOS tuple at condition index 147 is also a read predicate, not a write:

```text
(read32(0x820040 /* EN_SW_OVERRIDE */) & 1) == 0
```

The tuple is byte-identical in the four compared ROMs, so it is not an 8-GB/A100
discriminator. Its schema/predicate interpretation is 99–100% certain, but evidence
that it executes on every target boot is only 20%; the gated operation is unknown.

### 37.3 Earliest persistent DSOV skip: bounded negative

No target FWSEC, HULK, Booter or bounded LS-UDE code path recovered in this pass proves
an earlier fuse that causes a later boot to skip DSOV population. Exact-literal absence
alone would be weak, so quarter-address, BAR0-window, table and RISC-V synthesis paths
were also considered. The remaining possibilities are a table-driven DevInit path,
hardwired fuse-macro behavior before the retained firmware, or an opaque/missing stage.
The correct status is therefore **0% confirmed**, not “impossible.” A glitched-state
trace of `0x820040`, `0x820084`, `0x820050`, `0x820088`, physical rows, logical shadows
and RIR before/after resense is the shortest discriminating experiment.

### 37.4 Mining rules and false-positive controls

Future scans must require instruction dataflow, not a numerically plausible constant:

- a Falcon `0x208xxx` becomes an address only with the index-add/left-shift use;
- a RISC-V `lui` must be paired with the signed low operation and a read/write consumer;
- a BAR0 window subtraction is valid only for a corroborated engine/addressing mode;
- an exclusive loop sentinel is not itself a register;
- address comparison in a membership helper is not a dereference;
- absence of a direct literal is not semantic absence when tables, arguments or RPCs
  can carry addresses.

All newly recovered addresses are observation inputs. They do not gain fuse-planning
authority solely because executable code refers to them.

## 38. Reconciled OTP controller model and two explicit VFI strategies (2026-11-23)

The adversarial implementation comparison is
[`ga100-otp-burn-sequence-adversarial-2026-11-23.md`](research-evidence/ga100-otp-burn-sequence-adversarial-2026-11-23.md).
It distinguishes three lifecycles that older notes had incorrectly blended:

- a held-DSOV0 CMP VFI append to a verified blank main-array FF row;
- a generic diagnostic physical-image lifecycle using a board-program-source/GPIO,
  full delta programming, post-sense and reset;
- volatile software-IFF loading under EN_SW.

Only the first is represented by the experimental RAY executor. The generic
GPIO/resense lifecycle is retained as a non-executable reference model until its
electrical routing and reset behavior are measured on this board. Software IFF is not
OTP and is never selected by the FF append backend.

### 38.1 Correct controller fields and timing interpretation

| Field | Correct definition | Certainty |
|---|---|---:|
| `FUSECTRL.CMD` | bits `[1:0]`: idle 0, read 1, write 2, sense 3 | 100% |
| `FUSECTRL.STATE` | bits `[20:16]`; state 4 idle, write states 9–14 | 100% |
| exact-current idle | `0xe0040000` on the qualified `20c2` captures | 100% specimen / not architectural universal |
| `FUSEADDR` | `0x820004`, rows `[8:0]` | 100% |
| `FUSERDATA` / `FUSEWDATA` | `0x820008` read-only / `0x82000c` write-only | 100% |
| resense-disable | `0x821058` bit 0; read/gate only | 100% definition |

Public prose that calls CMD the low five bits is wrong even though values 0–3 happen
to be correct. `0xe00c0000` decodes to state 12 (`WRITE_PROGRAM`), not state 3.
RAY's architectural idle predicate is `CMD[2:0]==0 && STATE==4`; its full-word
`0xe0040000` requirement is an additional exact-current specimen policy.

The generic accessor base reports 40 ns, but Ampere overrides the virtual clock-period
method with 20 ns. The generated default program-width value `0xfb` therefore maps to
5.02 us in that source model, not 10.04 us. This is a call-graph/arithmetic correction,
not an analog measurement. `SetFuseBlowTime()` is a separate explicit API and the
ordinary `BlowFuseRows()` path does not call it. Both RAY strategies snapshot
`0x820010`, `0x820014`, `0x820018`, `0x82001c` and `0x820054` and prohibit timing
writes. Certainty that a caller-selected alternative is electrically safe remains 0%.

### 38.2 Strategy A: `public-direct-compat`

This is an explicit comparison strategy, never a default. It keeps the public
sense-before-EN order while enclosing it in RAY's exact identity, sealed manifest,
complete-image, poison, one-shot journal and cold-verification shell:

1. exact unbound BDF ownership, controller-first validation, DSOV0/CRC55, canonical
   IFF/RWL/PLMs, two equal MAIN/RIR images and blank sealed targets;
2. require `RESENSE_DISABLE 0x821058 == 0`, then issue exactly one unconditional
   `CMD_SENSE=3` while EN is still zero;
3. require exact idle, `FUSE_SENSE_DONE` bit 30, EFP1 and DFP0; record the post-sense
   resense-disable value, require the observed one-shot transition to one, and never
   write it;
4. set/read EN1, clear/read SBFE, clear/read secure WDATA and require the WDATA PLM
   open;
5. bind two equal armed-plane images;
6. for each sealed blank row, persist intent, write exact address/complete word, issue
   command 2 once, never retry, verify the row, the entire prefix and two complete
   MAIN passes;
7. do not sense, reset, restore volatile gates or bind a driver afterward; park for
   complete slot/AUX power removal and independent cold verification.

It deliberately does not reproduce public `--force`, target-only matching, blind
resume or “already landed, skip” behavior.

### 38.3 Strategy B: `evidence-led-guarded`

This is the recommended experimental specification, also never implicit:

1. use the same sealed plan and passive images;
2. set/read EN1 and re-prove every gate;
3. if the sealed initial EFP is zero, first require `RESENSE_DISABLE==0` and issue
   exactly one sense; if EFP is one, skip sense and merely record the bit;
4. after a sense require exact idle, sense-done, EFP1 and DFP0;
   require `RESENSE_DISABLE==1` as the consumed one-shot witness;
5. clear/read SBFE and secure WDATA, bind the armed plane, then use the same one-shot
   per-row program boundary with ownership re-attestation immediately before command 2;
6. verify two full images and the exact prefix after every row; any poison, timeout,
   bus loss or mismatch makes the session terminal and forbids cleanup MMIO;
7. close only through an independently attested cold power removal, two equal cold
   MAIN/RIR images, exact expected image, no-op re-plan and later feature tests.

Both strategies are now emitted as deterministic dry transaction traces by the v2
`full-write` path. Execution additionally requires an explicit
`--write-strategy public-direct-compat` or
`--write-strategy evidence-led-guarded`, and the selected value is bound into the
typed TTY confirmation, runtime authorization and durable journal. Strategy selection
changes setup/verification cadence only; it cannot change rows, words or fields.

### 38.4 Verification layers and present boundary

1. Immediate row readback proves only that row's same-session view.
2. Complete prefix/MAIN/RIR equality bounds collateral physical changes.
3. Cold equality plus a no-op re-plan establishes persistence/application.
4. HBM/SM/PCIe/NVLink/media tests establish requested functionality.
5. repeated cold/stress telemetry establishes stability.

No layer may be renamed as a later one. The implementation and fake/poison/journal
tests are GO; electrically qualified OTP execution is not established by software
tests and was not performed during this research pass.

## 39. Live four-card diagnostic matrix and media-engine state

The non-OTP diagnostic campaign is preserved in
`research-evidence/170hx-ray-ai-ws-diagnostics-2026-11-23/` and summarized in
`research-evidence/170hx-ray-ai-ws-diagnostics-2026-11-23.md`.  The final inventory
joins CUDA and NVML identities by normalized full PCI BDF instead of assuming their
ordinal namespaces coincide.  All four current-state `20c2` devices report 74 SMs,
64 GiB, a 4096-bit bus at 1728 MHz, and negotiated Gen2 x16.

### 39.1 Device-memory bandwidth

The verified CUDA copy kernel counts one global-memory read plus one write.  Its
per-device decimal GB/s results are:

| BDF | FP16 | BF16 | FP32 | FP64 | average/max power W | maximum temperature C |
|---|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 757.617 | 840.030 | 1252.076 | 1512.082 | 144.428 / 180.496 | 37 |
| `0000:41:00.0` | 746.012 | 844.716 | 1254.848 | 1512.475 | 144.943 / 194.417 | 40 |
| `0000:82:00.0` | 789.858 | 836.836 | 1250.225 | 1512.627 | 148.848 / 184.580 | 36 |
| `0000:c1:00.0` | 785.421 | 826.829 | 1243.088 | 1511.145 | 141.658 / 175.661 | 37 |

Element width changes the generated load/store mix, so these are kernel/codegen
measurements rather than four separate physical-HBM modes. GA100 has no native FP8
arithmetic; byte traffic is not labeled FP8.

### 39.2 Direct and host-staged P2P

All four CMP links tied at Gen2 x16 and every CMP pair was `NODE`; the two lowest
BDFs, `01:00.0` and `41:00.0`, were therefore the deterministic selected pair. CUDA
peer access was available both ways. Across every power-of-two size from 4 KiB to
1 GiB, direct throughput reached 6.701770 GB/s at 1 GiB and pinned host staging
reached 3.379230 payload GB/s. Host staging is D2H plus H2D and counts the payload
once although it crosses PCIe twice. This explains the approximately two-to-one
plateau and must not be described as a single-transfer host link rate.

### 39.3 cuFile path

The selected CMP was `41:00.0`; the selected storage device was the topologically
nearby Samsung 9100-class Gen5 x4 NVMe at `42:00.0`, mounted at `/mnt/nvme_4tb`.
Verified GPUD transfers covered 4 KiB through 16 GiB. Sustained 16-GiB results were
5.087544 GiB/s write and 5.031078 GiB/s read; the verification read reached
5.391646 GiB/s.

This is a verified cuFile GPUD result, not proof of an exclusively peer-DMA data
path. `gdscheck` reported cuFile 1.20, `nvidia_fs` 2.31, compatibility mode true,
PCI P2P DMA false, IOMMU enabled/pass-through, and ACS warnings. The one-operation
small-size runs printed zero average latency; retained wall time, rather than that
zero, is the valid latency evidence. The generated scratch directory was removed
after hashing/copying the evidence.

### 39.4 NVENC, NVDEC and NVJPEG

The attachment-derived media suite found zero supported NVDEC codecs and hardware
NVJPEG returned `ARCH_MISMATCH` on every card. Its GPU-hybrid JPEG control succeeded,
so the asset and non-hardware path were functional. Independently, the retained
GPL driver-API session probe from `kprinssu/ga100-ff-tools` reported
`nvenc_engines=0,nvdec_engines=0` on all four devices while also reproducing the
74-SM/64-GiB/Gen2-x16 identity.

The current-state verdict is therefore NVENC absent, NVDEC absent and hardware
NVJPEG absent. It does not identify whether fuse topology, identity/VBIOS policy,
firmware policy or multiple layers impose the result, and it cannot be extrapolated
to an unavailable converted `20b5` specimen.

### 39.5 Safety and evidence boundary

The orchestrator passed 10 focused tests, ran under Python 3.15 and remote Python
3.13, and parsed under Python 3.9 grammar. It does not use BAR0, fuse access,
driver bind/unbind, reset, `sudo`, VBIOS flash or reboot. No OTP operation occurred.
The current diagnostics are GO for the exact captured state only; live `20b5`, live
`2080`, post-OTP, NVLink and long-duration post-unlock stability remain state-specific
campaigns rather than claims inferred from this matrix.

## 40. Read/dump layout-v3 and the isolated glitch-state branch

RAY now retains the original six ordinal authority levels and adds `glitch-read` as
an isolated Level-2G branch. This branch is deliberately not a controller-row reader:
it performs only allowlisted `READ32` snapshots, requires `--no-driver-queries`, and
issues zero device-MMIO/config/runtime-power writes. MAIN and RIR are unavailable in
that literal zero-write contract because their acquisition necessarily writes
`FUSEADDR`, `FUSECTRL.CMD_READ` and masked RWL state.

Qualification requires repeated stable evidence for all of the following:

- PCI identity `2080`;
- DSOV zero;
- EN_SW inactive;
- IFF software fusing inactive;
- RWL inactive;
- controller `CMD[2:0]=0` and `STATE=4`; and
- coherent entry/exit passes.

Either `2080` or DSOV zero alone is insufficient. Successful qualification explicitly
denies OTP eligibility, persistence and causal attribution to voltage glitching. A
live `2080` specimen was not available in this pass; positive and negative synthetic
phenotypes are regression-tested.

### 40.1 Complete-disposition unknown census

“All unknowns” means every retained candidate is read or receives an explicit
non-read reason; it does not mean sweeping arbitrary BAR0 space. The catalog contains
1,091 candidates: 1,066 evidenced pure reads (83 decoded-field words and 983 raw-only
words) plus 25 I1500 data ports whose reads advance hidden state. The latter remain
enumerated and deliberately unread by ordinary/glitch-safe levels. Uncatalogued
offsets remain out of scope because an unknown address can be read-to-clear,
read-to-advance, FIFO, write-only or unmapped.

### 40.2 Level-local artifact layout and transports

Full-dump layout version 3 places every observation and derivative under
`levels/<level>/`; imports use `levels/imported-NNN/`. Semantic verification rejects
cross-level specimen references. Each compatible level exports all applicable
representations:

- MAIN: native JSON, native JSONL, indexed text, raw u32le, ffcalc JSON, xPatrik
  JSON, ga100-fuse-re JSON, Danylo-shaped JSON and Danylo JSONL;
- RIR: JSON, JSONL, text and raw u32le;
- register snapshots: JSON, JSONL, text and binary address/value records;
- observations: JSON, JSONL, text and binary card/address/value records; and
- plans: JSON, one-record JSONL, text and canonical-JSON bytes marked as metadata,
  never opcodes.

Ordinary `--max-access semantic-read` produces passive, BAR-read and semantic-read
levels separately. `--level glitch-read` captures only Level-2G; mixing it into an
ordinary ladder is refused so an earlier controller transaction cannot contaminate
the zero-write claim. `--all-targets` covers the hard device allowlist
`20c2/20b5/2080`; repeatable exact BDF selection remains available. A device outside
that allowlist fails before access.

The final pre-XRAY implementation passed 154 normal-tree, 155 sanitized-tree and
123 companion-tool tests on CPython 3.9, 3.14 and 3.15. The retained layout-v2
bundle also replays, so layout-v3 does not silently reinterpret prior sealed
evidence. Final package identities are recorded in each 3.7.0 release ledger.

## 41. Combined permanent-topology execution profile

This section supersedes the earlier current-count wording of “ten research/six
admitted profiles.” The planner now emits eleven research profiles and the v2
compiler/runtime admit seven exact policies. The new admitted policy is
`ray-common-permanent-topology`. The former generated 3.6.1 candidate and its 24
manifests remain historical; the controlling 3.7.0 regeneration is the four-card,
eleven-profile candidate SHA-256
`d9a7fcbbd6e36bbe84b7c9e98cb1ab7a06056ad5695aab9d7354541d75710d98`
and the 28-manifest matrix under
`research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.7.0-r3-2026-11-23/`.

The combined profile is the shared irreversible foundation for both final paths:

1. `memory-and-shared-prerequisites`: FBIO, FBPA, ROP/L2;
2. `compute-prerequisites`: TPC0..7, PES;
3. `memory-activation`: FBP; and
4. `compute-activation`: GPC.

It excludes PCIe, NVLink, device identity and VBIOS. This lets topology receive a
separate full-image/cold/functional verdict before a later transition changes the
firmware stack or link initialization. Compiler stage ranks and the independently
implemented runtime tuple reject reordered stages. A fresh exact-current specimen-01
candidate compiled to ten append-only operations and validated under both explicit
write-strategy transaction traces without invoking hardware.

The A100 branch also no longer assumes that every target uses an 80-GiB ROM. A
64-, 80- or 96-GiB calculated topology requires an authentic signed `20b5` PCIe ROM
with matching HBM density, topology and exact capacity; absence of that match is a
stop condition. Using an 80-GiB image for a 64- or 96-GiB target is not a fallback.

The combined profile passed compiler/runtime-policy equality, fail-closed stage
reorder, append-only reconstruction and both-strategy authorization tests. This is
GO for offline policy consistency only. It does not establish official coordinates,
electrical safety, bootability, health, cold persistence or feature sufficiency.

## 42. Reproducible textual-disassembly register miner

The firmware-register pass now has a frozen, self-contained reproduction bundle at
`research-evidence/ga100-disassembly-register-miner-2026-11-23/` and a detailed
interpretation report at
`research-evidence/ga100-disassembly-register-miner-evidence-2026-11-23.md`.
The miner is offline and evidence-only: it neither executes firmware nor accesses a
GPU.

Across the target CMP 1585 FWSEC, target descriptor-bounded LS-UDE and a
development/integration PMU RISC-V disassembly, it emitted 127 findings and retained
three rejected/unproved candidates with zero parse errors:

- FWSEC: 84 direct literals and six proved `(quarter + index) << 2` address chains;
- LS-UDE: 23 proved BAR0-window dereferences (21 reads and two writes) plus one
  literal without a proved dereference; and
- PMU: ten `lui`/signed-`addi` constructions with recognized read-call consumers
  plus three reconstructed addresses without a proved consumer.

Those counts are deliberately not collapsed into “register reads.” The 84 direct
FWSEC literals include near-call candidates, non-dereferenced literals, range ends
and membership comparisons. The isolated `0x20830e` quarter literal remains an
unproved candidate, and two LS-UDE `0x208000` ordinary-data uses remain rejected.
This reproduces the hand-audited false-positive boundaries rather than weakening
them.

The copied and repository test suites both pass 20/20 focused tests. Instruction
identity/arithmetic for the locally proved chains is 99%-confidence evidence;
field semantics still require an exact GA100 descriptor or independent source/live
corroboration. The PMU file is a development/integration build, so its addresses are
99%-confidence code references but only 55%-confidence evidence of production
deployment. Static output does not establish reachability, boot-stage execution,
reset behavior or electrical safety. Completeness remains 0% because table-driven,
relocated, interprocedural, opaque and raw-binary-only accesses are outside this
straight-line textual analyzer.

## 43. RAY 3.7.0 complete planning freeze

RAY 3.7.0 closes the generated-artifact gap left by Sections 40–41. The
controlling candidate is
`research-evidence/170hx-ray-specimen-plans-exact-current-level3-native-v3.7.0-r2-2026-11-23.json`,
SHA-256
`d9a7fcbbd6e36bbe84b7c9e98cb1ab7a06056ad5695aab9d7354541d75710d98`.
It binds all four exact native Level-3 specimens to eleven research profiles
per card. The independent oracle now reconstructs the combined topology result
instead of trusting planner labels: strict 12-FBP/24-subpartition pairing,
64/80/96-GiB Hynix classes, eight GPCs, three `3/3/2` PES groups per GPC,
eight TPCs per GPC and two SMs per TPC, capped at the architectural 128 SMs.

For the retained cards the current state is 64 GiB and 74 SMs. Their physical
defect ceilings are 80 GiB on every card and respectively 112, 124, 124 and
126 SMs. With the current RECONFIG plane active but no override, the calculated
software-visible compute scenarios are 108, 120, 120 and 122 SMs. These are
three distinct layers: a permanent defect-preserving target, an early-boot
policy target, and an observed post-boot count. A planner must not substitute
one for another, and an unasserted defect bit is not a health guarantee.

### 43.1 Seven admitted policies and 28 manifests

The v2 compiler/runtime admit exactly seven field/stage policies:

1. `specimen-80gb-hbm` (canonical historical ID; target is dynamically
   64/80/96 GiB);
2. `specimen-more-sm`;
3. `ray-common-permanent-topology`;
4. `specimen-nvlink-global`;
5. `specimen-pcie-gen4-isolated`;
6. `specimen-a100-20b5-identity`; and
7. `specimen-sys-pipe-to-defect-experimental`.

All four cards × seven policies compiled and passed independent runtime-policy
verification. The matrix is under
`research-evidence/170hx-ray-otp-v2-manifests-exact-current-v3.7.0-r3-2026-11-23/`;
its `SHA256SUMS` file hashes to
`4be93bf9afa1a61daab8e0660ffb753bb5e926579a708d8b13edc546e499a08b`.
This r3 file uses the standard two-space checksum delimiter and passes
`shasum -c`; the superseded r2 object is retained as evidence of the generator
defect rather than silently rewritten.
Every manifest remains `execution_authorized=false`. Structural eligibility is
not an electrical qualification or a request to program.

The compiler now accepts the descriptive input alias
`specimen-hbm-to-defect-ceiling` but seals the canonical
`specimen-80gb-hbm` identifier. This keeps old artifact policy IDs stable while
preventing the name from forcing an 80-GiB target.

### 43.2 Complete read-and-plan package

`tools/170hx_full_release_bundle.py` joins already-generated evidence without
executing a planner, touching a GPU or invoking the VFI backend. The controlling
package is
`research-evidence/170hx-ray-complete-read-plan-bundle-v3.7.0-r5-2026-11-23/`:

- the entire verified 3.6.1 read bundle and every native/public-compatible
  JSON, JSONL, indexed-text and raw-binary transport;
- passive, BAR-read and semantic-read observations for all four cards;
- 44 candidate profiles, each with proposed MAIN in JSON, JSONL, indexed text
  and raw u32le;
- all 28 sealed-v2 manifests; and
- 547 manifest entries, including the exact packager implementation, all verified.

The bundle index SHA-256 is
`8dbd3db84dcb281fdc7795e2411f529a2c5161a615bba5a999f181d77ff70283`;
its `SHA256SUMS` SHA-256 is
`bafb3cba4a8dd43e98d577d4417b62f8904984617313560bc6931ed1f59cf6fd`.
It records glitch-read as unavailable and `fabricated=false`, so overall
read-level coverage is intentionally not called complete. No live qualified
`2080`/`DSOV=0` specimen existed; the user-directed decision to skip that
external-state blocker does not permit a synthetic observation.

### 43.3 Remaining evidence boundary

The current GO scope is exact `20c2` observation, strict decoding/conversion,
independent topology arithmetic, deterministic candidate replay, host-tested
write-state machines, and complete offline packaging. The following still need
their actual external state before they can become specimen-level results:

- a live held-glitch `2080` capture;
- a live converted `20b5` capture;
- an electrically instrumented OTP pulse and cold recovery;
- a capacity-matched authentic signed A100 VBIOS migration; and
- post-unlock memory, all-SM, Gen4, NVLink, media and long-duration stability
  results.

Code paths and plans for those states are testable; the states themselves were
not fabricated or executed in this freeze.

The final pre-XRAY validation record is
[`170hx-ray-3.7.0-validation-2026-11-23.md`](research-evidence/170hx-ray-3.7.0-validation-2026-11-23.md).
It records 154/154 research, 155/155 sanitized and 123/123 companion tests on
CPython 3.9, 3.14 and 3.15; compiler 0.3.3 cwd-independent path resolution; the
r3/r5 artifact identities; and an exact Linux 6.12.116 helper build/ABI-5 pass
without loading the module or touching a GPU.

## 44. XRAY 4.0.0 identity migration and current artifact freeze

XRAY 4.0.0 is the current software/offline release. It deliberately breaks the
live helper identity from RAY 3.7.0: helper 4.0.0 uses ABI 6, ioctl magic `X`,
module/device identity `170hx_xray` and `/dev/170hx_xray`. ABI-5/RAY helpers are
not live-protocol compatible. Known immutable RAY envelopes remain accepted
only through explicit offline normalization; historical paths, prose, raw bytes
and recorded hashes are never rewritten and remain labeled historical.

The migration was made after a checksum-verified freeze at
`release-backups/pre-xray-3.7.0-2026-11-23/`. Its canonical `SHA256SUMS` hashes
to `000d117a26d84147e147c710a193da9ae5a0009c670e63a7b7c464478b211ae9`.
The three verified archives are:

- control surface/evidence:
  `deca8af39ca5aca9efee079a6b6a73c913058ac7cc48d8933400f723d288b39d`;
- research RAY package:
  `565ba82a70b012c4bc2bc41db72a2a6dcdac8561a5a354ed4ad55e6e58dc521c`;
- sanitized RAY package:
  `a50b8314b25e4892dc8fe9c2380445fdfde888dc1b65b66eb4dbae0d55e57282`.

### 44.1 Current four-card planning and topology arithmetic

The controlling XRAY candidate is
`research-evidence/170hx-xray-specimen-plans-exact-current-level3-native-v4.0.0-2026-11-23.json`,
SHA-256
`21716beb9b9b9cb85e55a8f3078ee9c66dc5a843b995e0c26abe6ce92388ed9a`.
It is a byte-preserving replay of the exact-current native Level-3 evidence,
not a new hardware capture and not write authorization. Its independent public
lineage reproduction hashes to
`0eb245229cbdf7e1947f040609ad30cb4f2ed5a5e0392d4c137c5c6928dcff32`.
The corrected compatibility pass preserves the immutable source-tool identity
as RAY 3.6.1; it never invents an impossible XRAY 3.x producer label.

The planner derives capacity and SM ceilings from each specimen's defect masks;
it does not hard-code 80 GiB or a fixed SM total. The four retained cards remain
64 GiB/74 SM in the captured state. Their defect-preserving projections are:

| BDF | HBM class | SM defect ceiling | no-override projection |
|---|---:|---:|---:|
| `0000:01:00.0` | 64→80 GiB | 112 | 108 |
| `0000:41:00.0` | 64→80 GiB | 124 | 120 |
| `0000:82:00.0` | 64→80 GiB | 124 | 120 |
| `0000:c1:00.0` | 64→80 GiB | 126 | 122 |

The same geometry admits 64/80/96-GiB classes and at most 128 SM only when the
particular masks permit them. A defect ceiling is a proposed
defect-preserving topology, not proof that every unmasked unit is functional.
The A100-identity/VBIOS branch may still require EFI or driver floorsweep
changes to expose the SMs; the CMP-retaining branch may instead require a
software PCIe-Gen4 policy change. Those software-policy stages are separate
from the permanent-topology proposal.

### 44.2 Sealed matrix and complete package

All four cards × seven admitted v2 profiles compile into the current matrix at
`research-evidence/170hx-xray-otp-v2-manifests-exact-current-v4.0.0-2026-11-23/`.
All 28 objects pass strict verification and `shasum -c`; its canonical
`SHA256SUMS` hashes to
`c81315b15acfa8ece2995b9d00c58a28e356dec55716b14e1e9a7e9122dd6d74`.
Every manifest remains `execution_authorized=false`.

The controlling hardware-inert aggregate is
`research-evidence/170hx-xray-complete-read-plan-bundle-v4.0.0-2026-11-23/`.
Its 552 entries verify, including after relocation, and the index hashes to
`3b50f1ded6376a1d9433d8a9efe19d1fd3cbe4248815ed99899b5d9be24ccaeb`,
and its `SHA256SUMS` hashes to
`5119106993dae7286b2c88168081fd212f1aff51fc693d6ffe24ab681a4acb2f`.
It contains the byte-identical retained read transports, all 44 XRAY candidate
profiles in every covered format, all 28 manifests and the exact packager.
Glitch-read is represented as unavailable with `fabricated=false`, so the
ordinary three-level read set is complete but total glitch-state coverage is
not claimed.

The exact companion identities are planner 0.4.0
`9377843e54e44d62cfee04f281f7682606cac2174eaecf5c896704b1d33ea17f`,
compiler 0.4.0
`a51651f800740f3aa67a3c9b4adbd6e9986789f80802a547b39d9266af13c6d3`,
executor 0.2.0
`1eb1001af5929fe6421c4d80628bef5297a7a45e9d216216a6b14125fdb45fd2`,
packager 0.3.0
`9a9e9bececac8389354df8a7ac78a4eea098a13b99ab52b9a21d34654e5518f0`,
public-reproduction tool
`f0fd6422cfe5823edf9bfd400ba6037626499ac244f82f44918094d7a837e25d`,
and VFI append backend
`093c5cf9aa270dfcda0f87b52e5e5b0a508cf5b7e583e396be3801cdc13fe7dd`.

### 44.3 Validation and unchanged evidence boundary

The exact helper source builds against Linux `6.12.116+deb13-amd64`; module
4.0.0, ABI-6 layout, `X` ioctl encodings, vermagic and the inert OTP oracle
pass without loading the module or accessing a GPU. CPython 3.9-slim,
3.14-slim and local 3.15.2 each pass 169/169 research tests, 170/170 sanitized
tests, 147/147 companion-tool tests and both frontend self-tests.

The final research and sanitized identity ledgers hash respectively to
`3d81b1e6d8ffd355974237ef104ded41cfc1abcbe5c3aa8fb0e9379a452b5075`
and
`5bfc828f80577a1b0032f12bba44b1f4de2c31f8d11bb2517cf077cca0980d95`.
Their exact inventories and per-file hashes replay 27/27 and 28/28.

This makes XRAY identity, offline decoding/conversion, exact-current planning,
manifest construction, state-machine refusal behavior, deterministic packaging
and Linux buildability GO within their tested scope. It does not turn absent
external states into evidence. Still unavailable and not fabricated are a live
held-glitch `2080`, live converted `20b5`, an official universal GA100
descriptor or official `S/E`, an electrically qualified OTP pulse/interruption
recovery/cold result, signed A100 VBIOS migration and post-unlock
HBM/SM/Gen4/NVLink/ECC/MIG/media/stability proof. The detailed release record is
[`170hx-xray-4.0.0-validation-2026-11-23.md`](research-evidence/170hx-xray-4.0.0-validation-2026-11-23.md).

## 45. Final XRAY 4.0.0 active-diagnostics replay

The controlling non-persistent functional baseline is
[`research-evidence/170hx-xray-ai-ws-diagnostics-v4.0.0-final-2026-11-23/`](research-evidence/170hx-xray-ai-ws-diagnostics-v4.0.0-final-2026-11-23/).
Its strict `full.json` hashes to
`3a6ec00360178ea545fd3e8dee03dfa4b7e41fa9514b147ff73fa5a2dceb2b87`
and records `completed` with no component failures and verified cleanup. The
runner/source identities are diagnostics 1.1.0
`6efa6d2950736d465b1b7a1e13288b8e33b19f7ec78d15291dfa0900ec611d87`
and CUDA helper source
`91bb7fd9b415f92e07dfacccb9f5da60e98f88ef6115cfd7d12e0243637b6fd6`.
The orchestrator rejects duplicate JSON keys and non-finite input constants,
emits strict JSON, and the CUDA helper rejects non-positive or non-finite timing
denominators. The focused diagnostics suite is 22/22 in each edition; its source hashes to
`c6a6b22452fab682b5eb989d7802f8635ecf7f30ee10f80ffaa96eabfc9dbd18`.

All four stock-identity `20c2` cards reported 74 SMs and 68,070,735,872
CUDA-visible bytes. Every FP16/BF16/FP32/FP64 bandwidth result passed the
poisoned-destination, full-buffer verifier. With all endpoints tied at Gen2 x16,
the deterministic P2P selector used `0000:01:00.0` and `0000:41:00.0`; direct
peer and pinned-host staged copies passed in both directions for every power of
two from 4 KiB through 64 MiB. At 64 MiB the two direct directions measured
6.673 and 6.694 decimal GB/s, while host-staged payload rates were 3.375 GB/s.

The joint topology selector chose GPU `0000:41:00.0` and Gen5 x4 NVMe
`0000:42:00.0`, sharing PCI root `pci0000:40` and NUMA node 0. Verified cuFile
GPUD transfers covered 4 KiB through 256 MiB; the 256-MiB result reached
4.452201 GiB/s write and 4.157658 GiB/s read. Compatibility mode,
`use_pci_p2pdma=false`, IOMMU pass-through and ACS warnings mean this establishes
a cuFile GPU-buffer path, not necessarily pure PCI peer DMA.

Media replay again found zero supported NVDEC codecs and no decoded frames;
the NVJPEG hardware backend returned `ARCH_MISMATCH` while the CUDA-hybrid
control passed. NVENC was skipped because the installed ffmpeg did not expose
`h264_nvenc`; the earlier independent driver-session negative remains separate.

This final replay supersedes Section 39 for current diagnostic mechanics and
stock-state measurements. It did not touch BAR0 or fuse interfaces, program
OTP, reset a GPU, flash a VBIOS, change driver binding or claim a `2080`/`20b5`
state. It is not post-unlock stability evidence and does not establish
80/96-GiB, additional-SM, Gen4, NVLink, ECC, MIG or media-unlock safety.

## 46. Integer-storage extension and GA100 thermal census (pre-final helper pass)

The new raw evidence is under
[`research-evidence/170hx-xray-ai-ws-integer-temperature-v4.1.0-2026-11-23/`](research-evidence/170hx-xray-ai-ws-integer-temperature-v4.1.0-2026-11-23/).
Its README is the controlling interpretation for this preliminary live pass;
the register, firmware, current-public-tool and timestamped-Discord audit is
[`ga100-cmp170hx-temperature-telemetry-evidence-2026-11-23.md`](research-evidence/ga100-cmp170hx-temperature-telemetry-evidence-2026-11-23.md),
with a machine-readable register companion at
[`ga100-cmp170hx-temperature-registers-2026-11-23.tsv`](research-evidence/ga100-cmp170hx-temperature-registers-2026-11-23.tsv).

### 46.1 Fourteen typed storage-traffic classes

The verified 512-MiB, 50-iteration CUDA copy now covers FP16, BF16, FP32,
FP64, packed INT4, packed UINT4, INT8, UINT8, INT16, UINT16, INT32, UINT32,
INT64 and UINT64. Every destination was poisoned after warm-up and checked over
the full buffer. Representative signed-integer results in decimal GB/s are:

| BDF | INT4 | INT8 | INT16 | INT32 | INT64 |
|---|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 485.708205 | 485.915278 | 849.338250 | 1243.567343 | 1499.550930 |
| `0000:41:00.0` | 486.226218 | 486.257767 | 849.475846 | 1243.036617 | 1499.851210 |
| `0000:82:00.0` | 483.259297 | 483.116797 | 845.625820 | 1240.918345 | 1500.065746 |
| `0000:c1:00.0` | 475.941844 | 476.023944 | 835.185969 | 1234.141523 | 1498.865004 |

This is physical storage traffic from typed load/store kernels, counting one
read and one write. It is not signed arithmetic, Tensor Core INT4/INT8 TOPS or
a native four-bit scalar instruction benchmark. Each packed INT4 byte carries
two logical nibbles, so INT4 and INT8 exercise equivalent byte storage here.
The width-dependent rates reflect generated memory instructions, not different
HBM operating modes. Certainty for the recorded results and this scope is 100%;
certainty that they describe arithmetic throughput is 0%.

### 46.2 Physical endpoints, derived channels and population masks

GA100 exposes 8 GPC indices × 3 BJT indices through the snapshot selector, or
24 architecturally addressable endpoints. All four owner cards had exactly 15
valid endpoints: every BJT 0, 1 and 2 on five non-floorswept GPCs. The earlier
same-date all-safe capture independently records `OPT_TS_DIS_MASK=0` and these
GPC-disable masks:

| BDF | `STATUS_OPT_GPC` | valid GPCs observed by all three BJTs |
|---|---:|---|
| `0000:01:00.0` | `0x23` | 2, 3, 4, 6, 7 |
| `0000:41:00.0` | `0x49` | 1, 2, 4, 5, 7 |
| `0000:82:00.0` | `0x15` | 1, 3, 5, 6, 7 |
| `0000:c1:00.0` | `0x85` | 1, 3, 4, 5, 6 |

Inverting each eight-bit GPC mask predicts exactly the live snapshot set, and
the zero 24-bit TS-disable mask predicts all three BJTs in each active GPC.
Observed and predicted population therefore agrees for all 60 valid endpoints
and all 36 invalid floorswept-GPC endpoints. This is 100% specimen-level
agreement, not proof that every CMP 170HX has the same mask.

Eight aggregate thermal registers were valid on each card. They include source,
constant, max, average and offset-derived readouts, so eight valid words do not
mean eight further physical diodes. Likewise, NVML's board-level slots and
thresholds are API surfaces, not aliases for the 24 GPC/BJT selectors.

### 46.3 Six HBM sites, four live sites and 24 latch views

The exact GA100 site mapping has six physical HBM site ordinals. In the current
64-GiB topology, firmware ordinals 0, 2, 3 and 5 were live; ordinals 1 and 4
were absent. XRAY's sequential presentation labels the live set A, C, D and F;
public `hbmmap` labels those same memberships A, B, C and D. Firmware defines
ordinals and candidate-FBPA membership, not letters, so neither presentation
label set is physical authority.
Each site has four candidate FBPA apertures, producing 16 live latch views on
these cards. Thus:

- six is the architectural physical-site count;
- four is the present/live physical-site count in this capture;
- 24 is the unicast address/view count; and
- 16 is the present context-qualified latch-view count.

Neither 24 nor 16 is a physical-sensor count. A latch was decoded only when
CFG1 was live, `INSTR=0x0f`, `MODE=0x08` and shadow opcode `0x0f`. This passive
pass did not acquire the IEEE1500 mutex or start a fresh HBM-temperature
transaction. Context and DATA are sequential firmware-owned observations;
their correlation is strong enough to label a current temperature latch, but
not to prove freshness or age. Certainty is 99% for the GA100 mapping and
100% for which apertures responded in these captures; freshness remains 55%.

### 46.4 Correct GPC snapshot sequence and the public bit error

Every GA100 GPC definition places `TS_AUTO_CONTROL.AUTO_POLLING` at bit 15.
Current public hbmmon uses `1 << 17`. Applied to the observed `0x005a8834`,
the public operation writes `0x00588834`: auto-poll remains enabled and the
polling interval changes. That contradiction is 100% certain.

The corrected live experiment avoided `TS_AUTO` entirely. Per card it issued
one global trigger, selected all 24 GPC/BJT combinations, and restored the
entry selector: 26 writes total. All four records report selector restoration,
unchanged autopoll values, unchanged HBM sentinels and no post-run Xid. The
public helper used for this preliminary pass remains domain-less, broadly maps
NVIDIA display devices and lacks the new dedicated transaction ABI; those are
tool-boundary defects even though the retained values are valid. A final run
through the full-domain fixed-operation helper must be recorded separately.

### 46.5 Preliminary direct NVML visibility

A same-host manual direct-NVML query, pending retention by the integrated final
collector, found:

- field 82 memory temperature: 47, 48, 48 and 47 °C for BDFs 01, 41, 82 and
  c1 at that instant;
- `TemperatureV(GPU)` success and one GPU-internal/GPU-target thermal-settings
  slot on every card;
- `TemperatureV(GPU_MAX)` and margin temperature unsupported;
- shutdown/slowdown/memory-max/GPU-max thresholds 98/95/95/85 °C;
- acoustic/GPS thresholds unsupported; and
- field 308 subdegree GPU temperature returning per-field invalid argument.

Every unsupported/invalid value remains null with its exact NVML return code.
The combined field-82 temperature is not a six-site inventory, and the manual
result is not yet an immutable artifact. Query-only public APIs also cannot
prove that proprietary RM/GSP internals are zero-write.

### 46.6 Current boundary

The integer JSON and preliminary thermal JSON are immutable and hash-indexed.
They establish current `20c2` typed storage traffic, all 8×3 selector outcomes,
aggregate registers and context-qualified HBM latch views. They do not establish
native integer arithmetic throughput, HBM-latch age, an external board sensor,
a converted `20b5`, a glitch-state `2080`, post-unlock stability or any
electrical/OTP programming property. No fuse-write conclusion changes as a
result of this census.

### 46.7 Final fixed-helper and direct-NVML validation

The preliminary public-probe artifact above remains immutable and is not
relabelled. Final thermal authority for XRAY 4.1.0 is the separate
[`170hx-xray-ai-ws-thermal-helper-final-v4.1.0-2026-11-23/`](research-evidence/170hx-xray-ai-ws-thermal-helper-final-v4.1.0-2026-11-23/)
capture and the controlling
[`4.1.0 validation record`](research-evidence/170hx-xray-4.1.0-integer-thermal-validation-2026-11-23.md).

The dedicated helper is a fixed-operation interface, not a generic MMIO
proxy. It attests the full PCI domain/BDF, generation, exact GA100 device IDs
and BAR size; requires `CAP_SYS_RAWIO` and exclusive open; maps a fixed 10-MiB
BAR window; and has exactly two semantic write sites: trigger `0x0002085c`
and selector `0x00020840`. Bound-driver semantic capture is off by default and
requires both module and caller opt-in. It never writes `TS_AUTO_CONTROL`.

The final pure capture completed 206 reads and zero writes per card. The final
semantic capture completed 345 reads and exactly 26 writes per card: one
trigger, 24 selector programs and one mandatory restore. All four journals
record trigger self-clear, completion, no selector race, equal entry/exit
selector, unchanged autopoll words, unchanged HBM sentinels and exact
population-mask agreement. Both diagnostics envelopes completed with empty
validator-error arrays. Xid logs before and after are empty, and the helper was
unloaded cleanly.

The direct ctypes NVML collector retained exact return codes and found:

- field-82 combined memory temperatures of 47/48/48/47 °C in the pure pass
  and 47/48/48/45 °C in the later semantic pass;
- `TemperatureV(GPU)` at 31/33/31/31 °C;
- one GPU-internal/GPU-target thermal slot per card;
- shutdown/slowdown/memory-max/GPU-max thresholds 98/95/95/85 °C;
- unsupported `GPU_MAX`, margin and acoustic/GPS surfaces; and
- invalid-argument field 308.

Unsupported results remain null, not zero. Field 82 is a combined memory
channel, not a per-site inventory. The valid sensor taxonomy is therefore:

| Class | Architecture-wide address space | Exact-current population/result |
|---|---:|---|
| GPC/BJT | 24 (8 × 3) | 15/card; 60/60 predicted live endpoints across four cards |
| GPC aggregate/provider | 8 words/card | valid configuration/derived channels, not eight extra diodes |
| HBM physical sites | 6 firmware ordinals | ordinals 0, 2, 3, 5 live; XRAY labels A,C,D,F |
| HBM FBPA latch views | 24 | 16 live/context-qualified aliases/card, four per live site |
| NVML thermal slots | API-defined | one GPU-internal/GPU-target slot/card plus combined field-82 memory channel |

The public `matstatman/hbmmon` commit `59735878…` bit-17 write remains a
confirmed defect: GA100 `AUTO_POLLING` is bit 15. With observed
`0x005a8834`, the public operation yields `0x00588834`, leaves auto-polling on
and changes the interval. The final helper avoids that register completely.

XRAY 4.1.0 passes 210/210 research-package and 211/211 sanitized-package tests
plus both frontend self-tests on CPython 3.9-slim, 3.14-slim and local 3.15.2.
The focused diagnostics/temperature suites pass 54/54 in each edition and the
thermal-helper contract suite adds 9/9. The forced Kbuild reproduces loaded
module SHA-256
`eb1ce6045b22069acde74aac6e01854f1352b10c12b4f7d0387f51ec6224710e`.

The final artifact manifest is SHA-256
`95cc643cbf13ffe4499aa35c6e3c31f908fbeb39a5bdb910fd765e74950430b7`.
Its pure/semantic standalone JSON hashes are respectively
`21553d399e3b324c2476b21c2ffaac71d06bb59afacc57e8305ccd9055814690`
and `d171f3778256c6e2790c333da428d90e63b1f8828a3036b0e1fa32dd5b497e51`.
This closes the exact-current thermal-helper transaction and decoder boundary
for these four `20c2` cards. HBM-latch freshness, external board sensors,
`20b5`/`2080` populations, arithmetic TOPS, post-unlock stability and OTP
safety remain unproved.

## 47. XRAY 4.2.0 integer-width telemetry and complete thermal-channel closure

The controlling validation is
[`research-evidence/170hx-xray-4.2.0-validation-2026-11-24.md`](research-evidence/170hx-xray-4.2.0-validation-2026-11-24.md).
Its integer live input is the sealed
[`bandwidth-v3`](research-evidence/170hx-xray-ai-ws-per-dtype-telemetry-v4.2.0-2026-11-24/)
folder. The retained
[`temperature-census-v4`](research-evidence/170hx-xray-ai-ws-thermal-v4-contract-v4.2.0-2026-11-24/)
folder is historical stateful-read evidence, not the corrected passive seal.
Section 46 remains the immutable 4.1 chronology; this section supersedes its
software version, validator and final-contract status.

### 47.1 Integer request: what is now measured

The bandwidth kernel covers the complete requested storage-width matrix:
FP16, BF16, FP32, FP64, packed signed/unsigned INT4, and native signed/unsigned
INT8, INT16, INT32 and INT64. There are 14 ordered results per card and all
56 card/type pairs passed a poisoned-destination full-buffer host scan.
INT4/UINT4 carry two logical nibbles in one physical byte. Every rate counts
physical bytes for one read plus one write; these are typed global-memory
load/store rates, not integer arithmetic, quantized inference or Tensor Core
TOPS. That boundary is mechanically validated and cannot be relabelled by a
producer string.

Bandwidth schema v3 gives each dtype its own NVML bracketing window. For every
window it retains total/valid/failed sample counts and average/maximum power,
SM clock, memory clock, GPU temperature, GPU utilization and memory
utilization. Root telemetry is a count-weighted aggregate of fourteen disjoint
windows; its span is a synthetic sum and is never presented as one continuous
wall-clock sample. The final all-four orchestrator replay used 512 MiB and 50
iterations/type, verified exact BDF mapping and all 56 results, and collected
100/100/102/104 samples for BDFs 01/41/82/c1. Its wrapper SHA-256 is
`476307aa78c4f08fa19f3e1403a76562b6c2bc0183c666b7e40f8a74ffd94b2e`.

### 47.2 “Dozens of sensors”: the bounded 32-endpoint census

The complete register-definition, PMU/RM implementation, VBIOS-table,
public-project, timestamped-Discord and four-card pass supports a maximum of 32
hardware-backed *logical* endpoints:

| Hardware-backed logical class | Architectural maximum | Exact-current interpretation | Confidence |
|---|---:|---|---:|
| GPC/BJT endpoints | 24 = 8 GPC × 3 BJT | Individually selectable; live population is reduced by GPC and TS-disable fuses. The four current cards each produced 15 valid endpoints in the semantic campaign. | 99% |
| Central SYS TSENSE | 1 | Central analog sensor/provider represented by `0x20008..0x200f4` context and the aggregate path. | 99% functional; 95% physically distinct macro |
| GPU_SCI MINI_TSENSE | 1 | Distinct SCI-internal sensor at `0x118b90..0x118bb0`; `0x118bb0[16:8]` is signed integer Celsius and has no architected valid/source bit. | 99.5% |
| HBM site maxima | 6 | Six firmware site ordinals. A site value may itself aggregate physical die sensors. | 99.5% logical site count |
| **Maximum logical total** | **32** | **Not a claim of 32 physical diodes.** | — |

The following are views or context and must not be added to 32: the eight
aggregate/provider words at `0x20460..0x2047c`; the 24 FBPA apertures; indexed
and snapshot latches; direct GPC analog/configuration words; SCI/THERM byte
mirrors; statistics accumulators; thresholds; and NVML/hwmon presentation
channels. The direct GPC blocks at `0x10c084/88/f0/f4 + g*0x100` expose mux,
adjustment, override and auto-poll context for the 24 GPC/BJT endpoints rather
than 32 additional sensors. The fixed contexts retained by schema v5 also
include SYS `0x20008,0x2000c,0x20010,0x20014,0x2001c,0x200f0,0x200f4`, indexed
THERM `0x206cc,0x206d0,0x206d8,0x206dc,0x206e4`, derived/statistical
`0x20448,0x20510,0x20514`, aliases `0x20400,0x20444,0x2044c,0x20450`, and
provider configuration `0x204a0,0x204a4`.

The statement in community cooling documentation that the *driver exposes*
GPU and memory temperatures describes the ordinary NVML/`nvidia-smi` surface.
It neither exposes nor refutes the internal BAR0 channels. Conversely, internal
addressability does not imply public-driver support or prove that every endpoint
is physically populated. NVML field 82 remains one combined memory-temperature
channel, not a six-site inventory.

### 47.3 Public-project and Discord reconciliation

The current repositories were fetched again on 2026-11-24. Public
`matstatman/gpcprobe` HEAD `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b`
contains no thermal implementation. The separate `matstatman/hbmmon` HEAD
`59735878cd99f80be185f3449856bdb09bb56f63` (commit date 2026-11-18) does.
Its useful register discovery is not an authoritative sequence: `hbmmap.py`
defines `TS_AUTO_POLL = 1 << 17` and clears that bit before every shot, while
the exact GA100 `AUTO_POLLING` bit is 15. Bit 17 is part of the interval field;
the public operation therefore changes interval state and leaves auto-polling
enabled. XRAY does not copy it.

The strongest shared GPC artifact is
`discord-export/.../1527286633643380797/media/gpc-temp-discovery-b4c69c3b23c3c5f1.md`.
It was forwarded in Discord message `1572650547696115814` on 2026-11-18 but is
internally dated 2026-10-10. Its register list is valuable; its population
tables contradict one another and its bit-17 operation is wrong. The HBM archive
was posted by `catcat0458` in message `1557776623091327106` on 2026-10-08.
Petri Krohn's newer 2026-11-21 message `1573811843116568597` says the older
tool likely paired FBPs incorrectly, so the older screenshot is below 10%
confidence as evidence for five physical stacks. The fixed six-site membership
from the firmware implementation is authoritative:
`[0,1,4,5]`, `[2,3,8,9]`, `[6,7,10,11]`, `[14,15,18,19]`,
`[12,13,22,23]`, and `[16,17,20,21]`.

Four examined VBIOS thermal-device tables independently contain one GPU
provider, one GPU_SCI provider, HBM sites 0 through 5, and an HBM-combined
record. No active optional external-I2C sensor classes `0x41..0x46` occur in
those tables. This is strong population evidence for those ROMs, not a claim
about every GA100 board.

The board VRM is a separate class. Newer VFI code identifies an MP2888B at
PMBus address `0x25` and uses `READ_TEMPERATURE_1` command `0x8d`. The command
use is confirmed, but the proposed `0.125` and `0.1` °C/LSB scales remain
unresolved for this board (below 30% conversion confidence). A future Pico/I2C
mode may retain the raw word and provenance, but must not invent Celsius or add
the VRM to the GA100 BAR0 endpoint count.

### 47.4 Schema-v5 passive/stateful boundary

The earlier thermal-v4 files are immutable historical evidence, but their
“pure” label meant zero explicit `writel()` calls. They read all 24 unicast
IEEE1500 `DATA` ports at `0x900000+n*0x4000+0x3cbc`; that register is
read-to-advance. Those captures are therefore stateful observations and no
longer define XRAY's passive profile.

Thermal helper 1.2.1/native-LP64 ABI 2 and temperature schema v5 enforce two
additional boundaries:

- default capture omits every HBM `DATA` port, emits `hbm_data_read_mask=0`,
  and leaves HBM Celsius null;
- a DATA read is admitted only with the semantic snapshot plus a separate
  explicit stateful-HBM acknowledgement, and the returned 24-bit mask proves
  exactly which ports were consumed;
- selectors `0x206d4`, `0x206d0`, `0x206cc`, and `0x20840` are inspected for
  `READINCR` bit 30 before any dependent read. A set bit causes a fail-closed
  group skip recorded in `readincr_skipped_mask`; and
- BADF-pattern and all-ones values are unavailable, never temperatures or
  proof of a live endpoint; and
- before the first semantic write, multiple independent fixed BAR sentinels
  must pass the helper's liveness gate. A dead or incoherent aperture fails
  closed before the trigger or selector can be changed.

Let `C`, `O`, `H`, and `S` be 1 when the current, override, hotspot-offset, or
snapshot dependent group is skipped. Then `skip = 3*C + O + H + 2*S`. Pure
capture issues `261-skip` reads and zero writes. A normal semantic snapshot
issues `389+poll-skip` reads, where `poll` is 1..1000, and exactly 26 writes
(one trigger, 24 selector programs, one restore). Explicit stateful HBM DATA
adds 24 reads: `413+poll-skip`. Entry/exit auto-poll and sentinel comparisons
cover the whole ioctl, not merely the selector walk.

The strict validator independently recomputes this accounting, every SFP9.5
state and payload, GPC population from both fuse masks, GPU_SCI signed-9-bit
payload, FBPA/member addresses, DATA-observed masks, selector journal,
restoration, and direct-NVML/null-on-error contracts. The legacy domain-less
public probe has no authoritative completion journal and is read-only fallback
only; semantic mode requires the dedicated helper.

### 47.5 Evidence boundary

The sealed bandwidth evidence remains authoritative for the 14 storage classes:
all 56 card/type pairs passed and the manifest is
`62b6f222eb15f272279cc766dfdcf11f3c8ac7879fccc52b69e7ecc47f05d153`.
The previous thermal-v4 manifest and wrapper hashes remain valid hashes of
their bytes, but are superseded for passive-safety claims. A final thermal-v5
live seal must record the helper/source hashes, exact skip and DATA masks,
per-card read/write counts, module unload, device-node removal, Xid window, and
post-capture utilization; until that seal is present, no v4 hash should be
quoted as proof of the corrected passive contract.

This closes the static inventory of currently known GA100/CMP 170HX thermal
families and the requested integer-width storage measurement. It does not
establish integer arithmetic TOPS, physical placement of every diode, the VRM
conversion scale, `20b5`/`2080` behavior, post-unlock stability or OTP safety.

## 48. 2026-11-26 media/MIG and speed-select update

This section supersedes the earlier statements that the permanent physical
coordinates for NVDEC, NVJPG and OFA were wholly unknown. The exact input pins,
hashes, source dates and contradiction analysis are in
`research-evidence/release-source-delta-2026-11-26.md`.

### 48.1 Newly supported candidate coordinates

The one-card `repeaterdroid/cmp170hx-mig-nvdec-nvjpg-ofa-unlock` report at
commit `e3826fee39583f1e8f03ef97c1914f3631f1c005` supplies the following
single-campaign result:

| Direct field | Candidate Chain-1 coordinate | Confidence | Qualification |
|---|---:|---:|---|
| `OPT_NVDEC_DISABLE` | bits `139..143`, block 8 bits `15..11` | 90% | Exact append record, direct/status delta, PTOP enumeration and five working decoder sessions are reported. |
| `OPT_NVJPG_DISABLE` and `OPT_OFA_DISABLE` as a set | bits `{146,371}` | 88% | Both fields changed and both engines worked after the two records and one reset. The individual attribution was not separated. |
| `OPT_SYS_PIPE_DISABLE` | bits `372..379`, block 23 bits `11..4` | 94% | Earlier differential mapping now has a reported direct/status delta, PTOP result and 8-pipe MIG function. |

Bit 146 must not be named NVJPG or OFA individually, and the same applies to
bit 371. Until an intermediate reset separates them, a functional candidate
may clear only the pair while explicitly preserving the ambiguity. NVENC has
no recovered physical coordinate or demonstrated GA100 engine population in
this result and remains `not-yet-supported` for permanent planning.

### 48.2 Defect-plane correction to current public planning

The 2026-11-25 ffcalc `--mig` implementation has a safety-relevant logical
error. It says the three media engines have no defect registers and treats
`STATUS_OPT_* == OPT_DISABLE` as proof of zero defects. GA100 has explicit
defect words:

| Field | Direct register | Width | Conventional physical aliases |
|---|---:|---:|---|
| `OPT_OFA_DEFECTIVE` | `0x008202f0` | 1 | row 16/17 bit 11 |
| `OPT_SYS_PIPE_DEFECTIVE` | `0x008203ac` | 8 | row 18/19 bits 18..11 |
| `OPT_NVJPG_DEFECTIVE` | `0x008205bc` | 1 | row 24/25 bit 31 |
| `OPT_NVDEC_DEFECTIVE` | `0x008205e0` | 5 | row 30/31 bits 19..15 |

When a stock disable word is all ones, `disable OR defective` equals disable
for every possible defect mask. Equality is then tautological, not evidence of
zero defects. The first XRAY specimen provides a concrete counterexample in
the SYS_PIPE family: disable `0xfe`, defect `0x80`, status `0xfe`. A planner
that inspected only disable/status would falsely promise eight pipes.

XRAY therefore requires the distinct defect word from the same coherent
specimen, preserves every defect bit and computes the attainable count per
die. For media fields it also requires direct option, defect and status
observations. The newer ffcalc field coordinates are useful comparison input;
its `proof_keys` predicate is not an acceptable safety gate.

### 48.3 SS0, SS1, FP64 and ECC correction

The current register interpretation is:

- `FEATURE_OVERRIDE_SM_SPEED_SELECT` at `0x0082381c` is the broad SS0-style
  override for IMLA0-3, FMLA, FFMA and DP speed selection;
- `FEATURE_OVERRIDE_SM_SPEED_SELECT_1` at `0x00823820` is the SS1-style
  override for IMLA4, not the dedicated FP64 control;
- `OPT_SM_SPEED_SELECT_DP` at `0x00820224` is the one-bit FP64 speed selector,
  with primary/redundant aliases at row 6/7 bit 26;
- adjacent row 6/7 bit 27 is named
  `OPT_SM_SPEED_SELECT_DP_CONTROL` and is a plausible undo/control fuse, but
  the local static samples leave it invariant. Its isolated mechanism is 65%
  confidence until a controlled functional and cold result exists; and
- ECC enable/control occupies row 6/7 bits 28/29 with 99% coordinate
  confidence, but this does not establish all memory-domain dependencies or a
  complete safe enable sequence.

The 2026-11-26 portz3r0 external recipe adds exact IFF *candidate* bytes for the
two feature-override targets: SS0 uses `0x082381fd, 0x88888888` to write
`0x82381c = 0x88888888`, reported at rows 484/485; SS1 uses
`0x0823823d, 0x00000008` to write `0x823820 = 0x8`, reported at rows 486/487.
Confidence is 85% that these are the exact tested recipe pairs and targets.
Confidence is 0% that rows 484..487 are a portable allocation: they are
occupied IFF placement in one recipe and overlap the shared FF/IFF address
space. XRAY exposes them only as non-executable IFF catalog/public-model
candidates, emits no physical operation for them, and cannot pass them to its
FF-only v2 append backend. They do not make DP/ECC conventional rows 6/7
executable.

The older phrase “SS1 unlocks FP64” is rejected. Tensor arithmetic is not
proven by any scalar speed-select name and must be benchmarked independently.

### 48.4 Functional and execution boundary

The new campaign materially raises confidence in the candidate logical map;
it does not supply an official GA100 FF descriptor or an electrically
qualified universal burn sequence. Before any candidate becomes executable,
XRAY still requires exact-current repeated MAIN/RIR captures, complete
last-wins replay, per-prefix monotonicity and recovery reserve, direct defect
closure, neighboring block preservation, reset/cold verification and the full
MIG/NVDEC/NVJPG/OFA functional matrix. A report must label absent NVENC or any
unsupported operation instead of omitting it.

## 49. 2026-11-26 release reconciliation: profiles, routes, hosted guide and ABI-5 boundary

This section is the current correction layer for Sections 43, 47 and 48. The
older sections remain immutable chronology: their eleven-profile,
seven-manifest-class, temperature-v5/helper-ABI-2 and “unknown media
coordinate” statements describe the software/evidence available on their
dates. They must not be quoted as current implementation counts. Exact pins,
file hashes and the longer adversarial argument are in
[`release-source-delta-2026-11-26.md`](research-evidence/release-source-delta-2026-11-26.md)
and
[`ga100-ff-tools-release-coverage-2026-11-26.md`](research-evidence/ga100-ff-tools-release-coverage-2026-11-26.md).

### 49.1 Source lock and recency discipline

| Source | Pin/date | Current use | Authority boundary |
|---|---|---|---|
| `repeaterdroid/cmp170hx-mig-nvdec-nvjpg-ofa-unlock` | `e3826fee39583f1e8f03ef97c1914f3631f1c005`, authored 2026-11-22 | SYS_PIPE, NVDEC and paired NVJPG/OFA candidate coordinates plus one-card functional outcomes | Strong one-campaign evidence, not an official descriptor or independently sealed raw campaign. |
| `sayhellotojungle/cmp170hx-ffcalc` | `3d157f254991904674fb0f47d5e236ac4f9b5ce7`, authored 2026-11-25 | Current public coordinate/planner comparison | Its `STATUS==DISABLE` zero-defect proof is logically false; never use it as a safety gate. |
| `portz3r0/pico-ga100vfi-console` | `aba33dc63466f6ca013bc7860cee24cdec6d5c4d`, authored 2026-11-26 | Current glitch-console/search comparison | Adds a default 10-second inter-shot cooldown after a reported 100-shot/2-minute fatigue event, refuses a failed VRM unlock instead of firing silent no-op attempts, and retains a firmware-campaign rollback report. These are bounded implementation/field safeguards, not electrical qualification; a classifier hit and fixed ordinary-row bounds remain neither planning nor write authority. |
| `kprinssu/ga100-ff-tools` | `594e83ddd336469aea303d466d0c1d2a1edb2d05`, authored 2026-11-20 | Capture, journal, confirmation and public-plan comparison | Fixed `222..487`, warning-only raw-read precondition, prefix-only fingerprint, no-op canary and split burn transaction are rejected. |
| `darkmaniac7/cmp170hx-8gb-vfi-tools` | `1e59fd5acedd22df0ea7fef2108156d9f7f0778b`, authored 2026-11-25 | Seven-card field guide, glitch heuristics, CMP-retained Gen4 path and 10-FBP driver geometry | Detailed field report, not universal timing, boundary, descriptor or electrical qualification. |
| JRex286 gist | `0db3baa71954009c4e2269544b6b74a67f1fa08e` | Direct-register/override name comparison | Useful empirical register map, not a physical FF descriptor. |
| Supplied `Double_Precision__SS1.txt` | SHA-256 `f1dce77f6a911deeca779f820409ccdbb05e5c2ce6349027e880ff50dc0d9327`, local mtime 2026-11-26 09:18:46 +0100 | Static bit-26/bit-27 differential reconciliation | Confirms that bit 26 tracks the supplied specimens' DP selector; bit 27 is invariant and the file correctly says static non-vendor data cannot establish its undo/control behavior. |
| Supplied `allspark.md` | SHA-256 `8fded81fc28a994441c5a776bcad70009e30b57da0dd849f4a7d97ad037cf671`, local mtime 2026-11-26 04:27:49 +0100 | Petri Krohn community synthesis dated 2026-11-18 through 2026-11-20 | Secondary guide, not write authority; its hosted `docs/ALLSPARK.md` body is the same source rather than an independent vote. |

The supplied `allspark.md` is the hosted `docs/ALLSPARK.md` body; the hosted
copy adds only a five-line author/hosting preamble. They are one source, not two
votes. Newer evidence receives a higher prior only when it addresses the same
specimen/control plane with equal or stronger raw support.

#### 49.1.1 Latest console campaign-safety delta

The current console head changes campaign mechanics in three release-relevant
ways. Commit `7a3c7a3` makes the `EN_SW_OVERRIDE` classifier write opt-in; the
default current classifier is read-only, while opting in contaminates later
same-boot persistence and physical-row experiments. Commit `aba33dc` inserts a
default 10-second, stop-aware delay between
shots in both CLI and GUI paths (clamped to 0–120 seconds) after the author
reported that 100 shots in about two minutes fatigued one VRM and turned voltage
classification into noise. Commit `b403679` makes the one-shot CLI attempt call
the VRM unlock path first, correcting earlier silent no-op shots on a locked
VRM. Commit `c5261fa` records an exhausted lab firmware campaign and rollback to
the dalzyu build, with A/B validation still pending; `58094bb` separately fixes
missing CLI arguments that previously crashed `attempt`.

Certainty is 100% for those source-code and commit-history facts. Confidence is
70% that inter-shot rest is a prudent default for the reported hardware class,
but 0% that 10 seconds is an electrically qualified universal value: no rail
waveform, component-temperature trace, independent reproduction or board-wide
limit accompanies the commit. XRAY does not generate glitch pulses, and a
console classifier remains transient-state evidence rather than authorization
to plan or program fuses.

The `222..486` interval in XRAY's xPatrik compatibility-projection self-test is
not a GA100 descriptor: that projection is explicitly unsafe and caller-bound.
The `ga100-ff-tools` interval is `222..487`; the guide compares `0..487` and an
observed `488..507` suffix. Certainty is 100% for these three implementation/
prose facts and 95% that none can replace a measured same-specimen 512-row/RIR
frontier; an official universal GA100 `S/B/E` remains unconfirmed.

### 49.2 Current field ledger

| Item | Current result | Certainty | Source and reasoning |
|---|---|---:|---|
| `OPT_NVDEC_DISABLE` direct/defect/status registers | `0x820378` / `0x8205e0` / `0x820c24`, width 5 | 100% identity/width | Direct GA100 descriptors and four-card reads. |
| NVDEC Chain-1 bits | 139..143, block 8 bits 15..11 | 90% coordinate | Exact append plus direct/status/PTOP/API result in the pinned repeater report; no independent raw campaign bundle. |
| `OPT_NVJPG_DISABLE` direct/defect/status | `0x820370` / `0x8205bc` / `0x820c0c`, width 1 | 100% identity/width | Direct descriptors and four-card reads. |
| `OPT_OFA_DISABLE` direct/defect/status | `0x8202d8` / `0x8202f0` / `0x820e34`, width 1 | 100% identity/width | Direct descriptors and four-card reads. |
| NVJPG/OFA physical set | Chain-1 bits `{146,371}` map to the unordered set `{NVJPG,OFA}` | 88% set; 0% individual attribution | Both records were followed by one reset and both engines changed/worked; no intermediate reset distinguishes the two bits. |
| `OPT_SYS_PIPE_DISABLE` physical field | Chain-1 bits 372..379, block 23 bits 11..4 | 94% coordinate | Differential mapping plus append/direct/status/PTOP/8-profile report. |
| `OPT_SYS_PIPE_DEFECTIVE` | `0x8203ac`, width 8 | 100% identity/width | Direct descriptor. One current die reads `0x80`, so eight pipes are impossible for that specimen. |
| `FEATURE_OVERRIDE_SM_SPEED_SELECT` (SS0-style) | `0x82381c`; broad IMLA0-3/FMLA/FFMA/DP override; reported IFF pair `082381fd/88888888` at rows 484/485 | 95% identity; 85% exact recipe; 0% universal placement | Direct name/consumer evidence plus one external recipe. Non-executable catalog candidate; not proof of Tensor speed. |
| `FEATURE_OVERRIDE_SM_SPEED_SELECT_1` (SS1-style) | `0x823820`; IMLA4 override, not dedicated FP64; reported IFF pair `0823823d/00000008` at rows 486/487 | 95% identity; 85% exact recipe; 0% universal placement | Direct name/consumer evidence plus one external recipe. It corrects the old “SS1 equals FP64” statement but does not authorize those rows. |
| `OPT_SM_SPEED_SELECT_DP` | `0x820224`; row 6/7 bit 26 | 99% coordinate | Direct alias and CMP/A100 differential. |
| `OPT_SM_SPEED_SELECT_DP_CONTROL` | row 6/7 bit 27, plausible DP undo/control | 65% mechanism | Name, adjacency and current lab reports agree; local static specimens do not vary it and no isolated cold functional result is sealed. |
| ECC enable/control | row 6/7 bits 28/29 | 99% coordinate; 45% complete enablement | Direct aliases fix the coordinates; domain policy, row remapper, firmware behavior and corrected-error proof remain incomplete. |
| NVENC permanent coordinate/function | Not supported | 0% physical coordinate | Direct option/status names do not prove an engine exists; neither the repeater campaign nor current raw tests demonstrate a usable GA100 NVENC. |

The ffcalc claim that media `STATUS_OPT_* == OPT_*_DISABLE` proves zero
defects is rejected at 100% logical confidence. With an all-one disable mask,
`disable OR defect == disable` for *every* defect mask. The current SYS_PIPE
counterexample (`disable=0xfe`, `defect=0x80`, `status=0xfe`) demonstrates the
same information loss. Correct planning reads the distinct defect word and
preserves every defect bit.

### 49.3 Capacity arithmetic and current planning matrix

For the retained `20c2:1585` package population, the qualified density is
8 GiB per FBP. Let `D_fbp` be the coherent 12-bit FBP defect mask after
cross-checking FBPA, FBIO and ROP-L2 companion planes. The candidate ceiling is

`HBM_GiB = (12 - popcount(D_fbp)) * 8`,

accepted only when the result is exactly 64, 80 or 96 GiB and half-FBPA state
is coherent. Confidence is 96% for the retained population and below 50% if
density is inferred from `20b5` identity alone. A VBIOS/driver geometry and
full memory training/test remain separate gates.

| Coherent defective FBPs | Active-FBP ceiling | Capacity ceiling | Interpretation |
|---:|---:|---:|---|
| 4 | 8 | 64 GiB | Supported exact class; 96% arithmetic confidence after companion-plane closure. |
| 2 | 10 | 80 GiB | Supported exact class; 96% arithmetic confidence after companion-plane closure. |
| 0 | 12 | 96 GiB | Architecture class, not a retained owner-card specimen; 96% arithmetic confidence and 0% owner-card functional proof. |

Other popcounts are reported rather than rounded or coerced, but are not an
admitted 64/80/96 target class. For compute, first close the GPC, PES and TPC
defect masks to a fixed point. Each GA100 GPC has PES groups covering TPCs in a
3/3/2 split: a defective GPC removes all descendants, a defective PES removes
its group, and a defective TPC removes that TPC exactly once. Sum the remaining
TPCs and multiply by two SM/TPC. The architecture ceiling is 128 SM. Confidence
is 96% as topology arithmetic but not as silicon-health, GSP/VBIOS policy or
workload-stability proof. The retained exact-current
ceilings are 112, 124, 124 and 126 SM for BDFs `01`, `41`, `82` and `c1`;
all four have an 80-GiB HBM ceiling. The first has seven nondefective SYS_PIPE
bits; the other three have eight, at 65% confidence that this count alone maps
to usable MIG system pipes.

The current planner emits **12** separated research profiles. The new
`specimen-media-mig-to-defect-experimental` profile stages SYS_PIPE, then
NVDEC, then the inseparable NVJPG/OFA pair, each gated by same-specimen direct
defect evidence. The v2 compiler admits **8** execution-profile classes, so a
four-card matrix contains 32 manifests. The immutable 2026-11-23 candidate and
manifest folders remain historical eleven-profile/seven-class/28-manifest
artifacts. Current counts describe implementation/static tests until a new
exact-current matrix is sealed; all manifests remain unauthorized.

Historical sections that say “no OTP backend exists” or that every
`full-write --execute` path unconditionally returns `EOPNOTSUPP` describe the
frozen v1 interface and remain true for legacy-v1 manifests. The current
release has a distinct, narrow experimental v2 blank-FF append transport with
same-capture, receipt, held-state, journal, prefix and cold-verification gates.
It is not a general OTP backend: it accepts no arbitrary row, RIR,
conventional-fuse or IFF program, and it has not been electrically executed or
qualified on the owner cards. No volatile-write executor exists. Thus the
correct current statement is “v1 refuses; v2 is implemented and software-
validated but unauthorized/unexecuted,” not the stale blanket “OTP backend
absent.”

### 49.4 Why the two permanent routes are ordered differently

Both routes begin with the same evidence and topology phase:

1. bind one exact card/session, all 512 MAIN rows, repeated RIR, direct
   option/defect/status/control planes and the measured FF/IFF frontier;
2. compute defect-preserving memory and GPC/PES/TPC targets, retain every
   neighboring logical field, and verify every append prefix;
3. stage prerequisites before activation records (GPC last for compute, FBP
   last for memory), because an activation record must never expose a unit
   before its companion planes are coherent;
4. cold-capture and functionally validate the common topology before changing
   identity or relying on a new software geometry; and
5. treat NVLink, SYS_PIPE/MIG and media as optional later domains, never as a
   side effect of HBM/SM success.

**Route A — A100 identity/VBIOS.** Only after common topology cold-verifies,
place `20b5` identity in its own final commit domain. Then migrate to an
authentic signed A100 image whose memory geometry matches this die. A100 policy
normally supplies Gen4/memory behavior, but current reports show that identity
and VBIOS do not necessarily expose every defect-preserving SM; apply a
pre-GSP/EFI or patched-driver floorsweep only within the measured ceiling.
Identity comes last because a premature ID/VBIOS change can remove the known
CMP recovery path without proving the underlying topology.

**Route B — retain CMP identity/VBIOS.** Keep `20c2` and the original CMP ROM,
then apply per-boot CMP memory geometry, PCIe Gen4 and any needed software
floorsweep. This route can expose the fuse-enabled SM topology while the CMP
stack still restricts HBM geometry/PCIe. The pinned 80-GiB driver patch is
fail-closed for exactly 10 active FBPs and named driver revisions; it has no
96-GiB branch. The hosted guide's `0..487` comparison and `488..507` IFF prior
are specimen observations, not official universal `S/B/E`.

This sequence is an 85%-confidence fail-closed planning strategy from the
pinned multi-card guide, software-unlock behavior and irreversible
dependency/prefix analysis, but 0%-confidence owner-card cold functional proof
until executed and sealed. Route A's A100-policy/software-SM-follow-up model is
75%-confidence report evidence. Route B's CMP-policy follow-up is 80% for the
named driver/guide stack and exact geometry, not for arbitrary revisions. The
guide explicitly requires one-card-at-a-time testing; neither the guide nor the
patch supplies a multi-GPU atomic migration or rollback.

### 49.5 Full report and thermal ABI-5 status

The full-report engine exists and fail-closes each requested read, dump, plan
and benchmark component as `completed`, `failed`, `skipped`,
`not-yet-supported`, or `not-requested`. It binds
the full raw NVIDIA/system inventory, exact-current candidate/manifests when
provided, typed bandwidth/P2P/GDS/media diagnostics, ArchBench option A and
per-family requested/enforced/restored power-limit plus sampled minimum,
maximum and arithmetic-mean draw. This is an implementation statement: no
final four-card report is accepted as release evidence yet.

The exact-current bound-driver Level-1/2 bundle is separately sealed at
[`bundle/index.json`](research-evidence/170hx-xray-ai-ws-current-passive-bar-v4.2.0-2026-11-26/bundle/index.json).
Both requested observations completed on all four cards: passive made zero
direct MMIO reads/writes, and BAR-read made 13,080 allowlisted reads with zero
direct/helper/config/runtime-PM writes, controller commands or OTP. The outer
207-entry manifest (SHA-256
`3ab5ee57ea5e2b6270e3ceab33966c1d540562c00cedd22a62786c69e2ef5c70`)
replays. The bundle status is correctly `PARTIAL`, not failed: no physical
MAIN/RIR source was requested/available, so physical-row transports and plans
derived from them cannot be complete. Certainty is 100% for those captured
operational counters and 0% for any physical-row or OTP conclusion from this
Level-1/2 bundle.

The current thermal implementation is helper module **1.5.1**, native LP64
ABI **5**, temperature schema **v8**, collector **1.7.0**, diagnostics
**2.0.0**. Pure mode requires `O_RDONLY`; semantic/HBM modes require `O_RDWR`
and the kernel independently requires `FMODE_WRITE`. Seven selector-dependent
reads are now unconditionally omitted (`mask=0xf`). Thus pure capture is 255
fixed reads; semantic capture is `385 + polls`; acknowledged HBM DATA is
`409 + polls`. Static address/stride/ABI parity, strict mutation tests and
normal/sanitized suites pass. Diagnostics 2.0.0 also emits
`170hx-xray-ga100-feature-census-v1`; its
`170hx-xray-ofa-api-probe-v1` sub-probe observes only the host library's maximum
API version and is neither device-bound nor a functional OFA test. The focused
normal and sanitized diagnostics suites each pass 54/54. A separate query-only
four-card feature census completed with zero requested reset, MIG configuration,
ECC injection or OTP commands; its sealed JSON is
[`feature-census.json`](research-evidence/170hx-xray-ai-ws-feature-census-v2.0.0-2026-11-26/feature-census.json)
(SHA-256 `e410a4813078cb33da08155eb4dc1196912345a5adc16924138cb81f5e21a13d`).
It is not a full report or thermal-helper capture. Certainty is 100% for the
implemented/tested interface and exact captured query results, and 0% for
inferring functional media/MIG/OFA support from an API query alone. The older
ABI-2 live evidence remains historical and **does not validate ABI 5**. At the
initial Section 49 synchronization, a fresh exact-current four-card ABI-5
capture, module unload/Xid window and post-state checks remained required;
Section 50 supersedes that capture-status statement with the later live seal.

### 49.6 Current decision boundary

- **GO:** static/offline decode, complete-image/RIR import/export, the 12-profile
  candidate model, 8-class manifest compiler, defect arithmetic, strict report
  and thermal ABI-5 implementation tests; the exact sealed four-card Level-1/2
  observations and query-only diagnostics-2.0.0 feature census.
- **Conditional:** current `20c2` live observation after the final ABI-5 module
  is loaded in a qualified maintenance window; functional MIG/ECC/media/OFA
  benchmarks when their hardware/software capability gates pass.
- **NO-GO as demonstrated fact:** a live converted `20b5`, held-glitch `2080`,
  96-GiB owner specimen, universal official `S/E`, individual attribution of
  bits 146/371, NVENC, isolated DP_CONTROL effect, complete ECC/MIG behavior,
  cold A100 migration and post-unlock stability.
- **Implemented candidate, not authorized execution:** every OTP manifest. No
  static test, public guide, prompt, checksum or fuse-protection assumption is
  electrical qualification or permission to pulse OTP.

## 50. 2026-11-26 exact-current Level-3 and live thermal ABI-5 seal

This addendum supersedes only the Section 49.5/49.6 statements that a fresh
exact-current Level-3 source and live helper-1.5.1/ABI-5 thermal capture were
still absent. It does not rewrite the historical chronology or relax any OTP,
conversion, cold-boot or functional-unlock boundary.

### 50.1 Exact-current four-card semantic capture

The four per-card XRAY 4.2.0 artifacts in
[`170hx-xray-ai-ws-current-semantic-v4.2.0-2026-11-26/`](research-evidence/170hx-xray-ai-ws-current-semantic-v4.2.0-2026-11-26/)
each record 1,040 controller `CMD_READ` transactions, 2,084 operational helper
MMIO writes needed to perform those reads, and zero OTP-program commands. Each
artifact contains two coherent MAIN passes with equal per-card hashes and two
coherent RIR passes with equal hashes. These are semantic read transactions,
not operationally zero-write observation.

| BDF | Artifact SHA-256 | Repeated MAIN pass hash | Repeated RIR pass hash | Defect ceiling | Certainty, source and reason |
|---|---|---|---|---:|---|
| `0000:01:00.0` | `41f107c421e3b9f8a0aaeeab4363edb9b66b990a67c7d424eca08f6ad6dd0050` | `742e092933db82c9d55ee4fa4012feb31c99dc098c5cb3c593ffa7427c6b28d3` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | 80 GiB / 112 SM | 100% for artifact identity, pass equality and counters from the sealed JSON; 96% for retained-population defect arithmetic; unconfirmed as a cold functional unlock. |
| `0000:41:00.0` | `dda42b879454891c07062ff8b5ded1eab50c56e135c549bd35cff936965b1d7b` | `e09528d4b848bc3b0300ed6862a117c8b9ce35a5afab0a9a0d9475ccad452c37` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | 80 GiB / 124 SM | Same boundary and reasoning. |
| `0000:82:00.0` | `b67f692586a7cd6db216d9318d6220bf7bd1190894f975427a5bbdf109040c39` | `d85433334f4bfe7997ebb90424275b3c4ed11cc6e65b6e21df53151652819a8b` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | 80 GiB / 124 SM | Same boundary and reasoning. |
| `0000:c1:00.0` | `b0ccf365f99fe0117228009c090ecaaf8424e5782026be687b02af6c8047d572` | `feb8d4bc9fa78c1ddf0a096af12264237afe1ab6e9c28f14b672142938f549c9` | `2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928` | 80 GiB / 126 SM | Same boundary and reasoning. |

The same-capture candidate product
[`candidate-plans-all-profiles.json`](research-evidence/170hx-xray-ai-ws-current-semantic-v4.2.0-2026-11-26/candidate-plans-all-profiles.json)
has SHA-256
`88ab64248bb5ee695371ab5b0d8b187cf5a31ebd497ffcdd3814d79aa0e2f888`,
contains 12 profiles for each of the four cards, and records both
`executable=false` and `execution_authorized=false`. Certainty is 100% for
those serialized facts and 0% that the product itself grants electrical or
OTP authority. The ceiling figures remain defect-preserving planning limits,
not health, firmware-policy or post-burn stability proof.

### 50.2 Live helper-1.5.1/ABI-5 thermal capture

The loaded module is helper **1.5.1**, ABI **5**; the retained module SHA-256
is `d3948eaf024c625f6ca3331b3028d119e47cc34ba470b7a1b8e9e5679ce49f5a`.
Both retained products use temperature schema v8 and collector 1.7.0 and have
top-level status `pass` for all four cards:

| Mode and artifact | Per-card transaction facts | Result | Certainty, source and reason |
|---|---|---|---|
| [Pure capture](research-evidence/170hx-xray-ai-ws-thermal-abi5-live-2026-11-26/temperature-abi5-pure-all.json), SHA-256 `46c884f51b34a59d453e3d88e1f4b77c6ae94c1158a937bdf6b328c30fe994a2` | 255 reads, zero writes; no acknowledged HBM DATA reads | `pass`; per-card `error=null` | 100% for the retained schema, counts and result; it does not establish selector/HBM behavior because pure mode deliberately omits it. |
| [Acknowledged semantic + HBM capture](research-evidence/170hx-xray-ai-ws-thermal-abi5-live-2026-11-26/temperature-abi5-semantic-hbm-all.json), SHA-256 `6b6fa634e69f2e0e4b67c0e27954a3b1692a27283c95acbba6a3b4c5b28ce081` | 410 reads and 26 operational writes: 24 selector programs, one trigger and one restore; HBM read mask `0x00ffffff` | `pass`; population masks match 15 observed valid endpoints per card; per-card `error=null` | 100% for these exact acknowledged transactions and captured matches; unconfirmed as a universal physical-sensor count or semantic map outside this four-card state. |

This closes the earlier ABI-5 *live-capture* gap. It does not turn the
selector-dependent observation into passive read-only access: semantic/HBM
mode explicitly acknowledges selector writes and read-to-advance HBM DATA.
Nor does it prove workload stability, feature unlocks, thermal calibration on
another GA100 population, or a complete accepted four-card full report.

### 50.3 Updated decision boundary

- **GO:** exact-current four-card `20c2` Level-1/2 observation; exact-current
  four-card Level-3 MAIN/RIR observation at the recorded transaction counts;
  and the two recorded helper-1.5.1/ABI-5 thermal modes.
- **GO for offline planning only:** the exact-current 12-profile-per-card
  candidate product and the 80-GiB / 112, 124, 124, 126-SM defect ceilings.
- **Still conditional or unconfirmed:** a final accepted full report,
  generalized sensor semantics, functional MIG/ECC/media/OFA behavior and
  any post-conversion or held-glitch observation.
- **Still NO-GO as demonstrated fact:** electrically qualified OTP execution,
  cold persistence/recovery, live converted `20b5`, held-glitch `2080`, A100
  VBIOS migration and post-unlock stability. No artifact in this section is
  permission to burn fuses.

## 51. 2026-11-26 accepted four-card full report and controlling release boundary

This append-only section is the controlling status for the final demonstration
report. It explicitly supersedes the report-absent statements in Sections
49.5, 50.2 and 50.3 and the corresponding historical sentence in the evidence
index. It also reaffirms Section 48 as the correction to older Sections 3,
12.4 and the intervening field tables that described all NVDEC/NVJPG/OFA
physical coordinates as unknown. It does **not** rewrite those dated snapshots
or relax any electrical, conversion, cold-recovery or functional-unlock gate.

### 51.1 Artifact and provenance seal

The accepted report directory is
[`research-evidence/170hx-xray-ai-ws-full-report-v0.4.1-final-2026-11-26/`](research-evidence/170hx-xray-ai-ws-full-report-v0.4.1-final-2026-11-26/).
Tool `170hx_full_report` 0.4.1 has SHA-256
`b8eb592f0f188ae88cc1f073d65e5ffeca99648cd07c44d433d3305b2387797b`.
The report started/generated at `2026-11-26T11:10:37.966354+00:00`; the last
benchmark completed at `2026-11-26T11:43:47.515964+00:00`, and the root
manifest mtime closes the retained campaign at
`2026-11-26T11:43:48.285481409+00:00` (about 1,990.319 seconds).

| Object | SHA-256 | Verified scope |
|---|---|---|
| [`report-index.json`](research-evidence/170hx-xray-ai-ws-full-report-v0.4.1-final-2026-11-26/report-index.json) | `4fd314991d8b3201924a232ba17f37d0a228c7b15cb5b75ede4f0dc58368c882` | Schema `170hx-xray-full-report-v1`; status `complete-with-explicit-skips` |
| [`170HX-XRAY_REPORT_20261126T111037Z.md`](research-evidence/170hx-xray-ai-ws-full-report-v0.4.1-final-2026-11-26/170HX-XRAY_REPORT_20261126T111037Z.md) | `d6f082bb698f4654ba2782cf8fe38cf0ec88ab63b07ad85acd58b02311540cf1` | Human-readable rendering of the indexed report |
| [`SHA256SUMS`](research-evidence/170hx-xray-ai-ws-full-report-v0.4.1-final-2026-11-26/SHA256SUMS) | `e5bdb1dd9c8675c79e60cdc7a20de31d67cf58fa1d02baf298379c59a24b247e` | 2,575/2,575 entries, including nested manifests, verify; 2,576 regular files and 88,172,580 bytes including the self-excluded root manifest; zero missing, extra, symlink or special entries; directories `0700`, files `0600` |
| [Source/runtime attestation](research-evidence/170hx-xray-ai-ws-full-report-v0.4.1-final-2026-11-26-attestation/) | source `87b1d9964c3e2cd00378d21914a737de4a1c0b91b2e1846291649bb2a4e7a016`; runtime `e5dabfd17389db5c223cca8c753d42063a4f790fffba475d5ebe0dbf14ab6083`; run log `34d0a74652e7a771f40dd6a340467fd268f75a55d6c90ad3e9ec8b7b6f93d7bf` | 87 source and 116 runtime entries; diagnostics media-suite input SHA-256 `e798e47aec26a9f98c0361b140a1e776b049bf4251060a5242968f7c1b7aa96c` |

### 51.2 Exact scope and explicit non-execution

The selected exact-current functions are `0000:01:00.0`, `0000:41:00.0`,
`0000:82:00.0` and `0000:c1:00.0`. Eight components completed: host inventory,
driver-patch assessment, benchmark power-limit handling, ordinary read/dump/
plan import, exact-current permanent-plan generation, guarded experimental
manifest compilation/verification, diagnostics/benchmarks and ArchBench
acceptance-235. The ordinary imported bundle contains completed passive and
BAR-read observations and explicitly skips its absent semantic observation;
separate same-capture Level-3 inputs feed the exact-current candidate component.
The 32 guarded manifests compile and verify, but every one remains
`execution_authorized=false`.

| Status | Component and exact reason |
|---|---|
| `not-requested` | `glitch-read-dump-plan`: no transient glitch branch was requested or imported |
| `not-yet-supported` | `ecc-injection`: state is inventoried, but destructive injection is not implemented |
| `not-yet-supported` | `nvenc-permanent-coordinate`: direct planes are readable, but no defensible GA100 physical coordinate is known |
| `skipped` | `otp-vbios-reset`: the report campaign is non-irreversible observation and benchmarking |
| `failed` | None |

For every selected card, ArchBench records 235 selected, 235 recorded, 225
numerically validated `ok`, 8 `unsupported`, 2 `measurement_only`, zero failed
and zero missing. This is broad option-A correctness/capability coverage, not
the 404,129-case catalogue or sustained-peak proof. The diagnostics component
retains bandwidth, P2P, GDS, media, temperature and feature results plus
per-scope power evidence; a completed media harness preserves negative and
unsupported engine outcomes rather than proving those engines available.

Safety counters are zero OTP commands, zero VBIOS writes and zero GPU resets.
Power restoration completed and the four CMP functions were re-read at 150 W;
the synchronized cleanup check found the helper unloaded, persistence mode
enabled on all four CMP cards, and no Xid, BUG, WARNING, KASAN, KCSAN or
lockdep event in the checked post-run kernel window. These are exact campaign
cleanup facts, not long-duration stability or cold-recovery evidence.

### 51.3 Controlling media-coordinate correction

The historical “physical coordinates wholly unknown” statements are no longer
the current conclusion. The bounded current candidate map remains:

| Field | Current physical conclusion | Certainty and limit |
|---|---|---|
| `OPT_NVDEC_DISABLE` | Chain-1 bits `139..143` (block 8 bits `15..11`) | 90%; one reported append/direct/status/PTOP/API campaign, not an official descriptor or independent owner-card burn |
| `OPT_NVJPG_DISABLE` / `OPT_OFA_DISABLE` | Unordered physical set `{146,371}` | 88% for the set, 0% for individual attribution; neither bit may be named alone without a separating experiment |
| `OPT_SYS_PIPE_DISABLE` | Chain-1 bits `372..379` (block 23 bits `11..4`) | 94%; strong candidate evidence, still subject to per-die defect preservation and cold validation |
| NVENC permanent coordinate | Unknown / not supported | 0%; the accepted report explicitly retains this as `not-yet-supported` |

The accepted report carries the media/MIG candidate profile and preserves the
coordinate uncertainty above. It did not execute those manifests and therefore
does not convert candidate coordinates into electrically qualified programming
authority or a functional unlock result.

### 51.4 Controlling decision boundary

- **GO:** the accepted exact-current four-card report, its explicit skips, all
  2,575 sealed entries, the completed diagnostics in their recorded state, and
  four 235/235 ArchBench acceptance inventories.
- **GO for offline planning only:** same-capture 12-profile candidates and the
  32 compiled/verified experimental manifests. Compilation is not execution
  authorization.
- **Still conditional or unconfirmed:** generalized sensor semantics,
  post-conversion `20b5`, held-glitch `2080`, isolated bit-146/371 attribution,
  functional ECC/MIG/media/NVLink/Gen4/80-GiB/SM unlock behavior, package parity
  and publication.
- **Still unexecuted / NO-GO as demonstrated fact:** voltage glitching in this
  campaign, OTP pulses, VBIOS writes, GPU resets, ECC injection, cold
  persistence/recovery, A100 migration and post-unlock stability. No report,
  manifest or user authorization supplies the missing electrical and recovery
  evidence.

## 52. 2026-11-26 final package and private-publication seal

This section supersedes only the package-parity and publication-pending clauses
in Section 51.4. It does not promote an offline candidate to write authority or
change any unexecuted hardware boundary.

### 52.1 Package identity and sanitized parity

The research package contains 2,630 regular files. Its 2,628-entry
[`SHA256SUMS`](170HX-XRAY/SHA256SUMS) replays and has SHA-256
`06aab309086d5237204131d992085e1525022ba2cbd801a3a47476ce57d68d15`.
The sanitized package contains 2,631 regular files. Its 2,629-entry
[`SHA256SUMS`](170HX-XRAY-SANITIZED/SHA256SUMS) replays and has SHA-256
`b8afb1d2f613f3d4b97469b4cf36b23a08f45412f1f29978df6ec153bb675eb3`.
Both ledgers intentionally exclude themselves and `RELEASE_HASHES.md` to avoid
self-reference.

The sanitized demonstration report has the same 2,576-path set as the research
report: 2,204 files are byte-identical and 372 provenance- or
integrity-dependent files differ, with zero additions/removals. Its index,
rendered Markdown and report-manifest hashes are respectively
`72660782d29ccf31b520bf7a713324042e7feecea1e14c00953081da0ece8271`,
`d6f082bb698f4654ba2782cf8fe38cf0ec88ab63b07ad85acd58b02311540cf1`
and `3df741b588faa1ae676e9bbc8431763b6e315eba444b67b678ea3f993edc801f`.
Its nested bundle verifies, all 32 guarded manifests verify, all 421 checked
index artifact hashes/sizes match, and its 2,575-entry outer manifest replays.
The complete sanitized tree passes the private-provenance regex/binary guard,
contains no cache, symlink or special file, and passes 288/288 Python 3.15
tests. These are packaging properties, not evidence that a fuse operation is
safe.

### 52.2 Validation and publication

The frozen source validation matrix is research/sanitized 287/288 tests on
CPython 3.9, 3.14 and 3.15; MyPy reports zero findings over the 11 operational
Python files in each edition. Linux 6.12.116 passes helper ABI 6, thermal ABI 5,
the inert OTP state-machine test, GCC Kbuild `W=1` with `-Werror`, sparse and
the selected clang-tidy checks. The explicit Clang Kbuild remains a documented
toolchain refusal caused by Debian-header flags, and the Linux v6.12
clang-format dry run retains 780 differences across eight files; neither is
misreported as a pass. Ruff, Pylint, Bandit and Semgrep were not installed and
are likewise not claimed.

The research edition is published as a **private** repository at
<https://github.com/anoane/170HX-RAY>, branch `main`, commit
`17e7cbccc14876028decb912df5fea7e3594b4f2`. Local and remote heads match. A
fresh GitHub clone is clean, contains 2,630 tracked files, replays the 2,628
package entries and 2,575 report entries, and validates the 202-entry nested
bundle after restoring owner-only report modes. The sanitized edition remains
local and was not published. No repository-wide license was selected or added.

Daybreak access exists, but its post-push bootstrap reports
`githubConnected=false` with no connector or authorized repository IDs.
Therefore the Daybreak scan is **blocked**, not clean; no absent scan result is
counted as security evidence.

### 52.3 Final decision boundary

- **GO:** the frozen source/package identity, accepted exact-current report,
  sanitized provenance boundary, private Git transport and clean-clone replay.
- **GO for offline review only:** the 12-profile planning model and 32
  compiled/verified guarded manifests. They remain
  `execution_authorized=false`.
- **Still unexecuted / unconfirmed:** a held-glitch capture, OTP programming,
  cold persistence/recovery, VBIOS migration, converted `20b5` behavior,
  ECC injection, and functional post-unlock HBM/SM/Gen4/NVLink/MIG/media
  stability. Publication does not change those facts.

## 53. 2026-11-26 post-4.2 planner, NVLink/NVENC, report and toolchain correction

This is the controlling source statement after the frozen Section 52 release.
It supersedes current-tense 12-profile/eight-class/32-prospective-manifest,
single-full-report, three-bit-NVLink-status, unavailable-linter and blocked-
Clang statements. It does not rewrite the immutable 4.2 package, its accepted
0.4.1 report, or its 32 historical report manifests.

The code-level plan is now mirrored in
[`UNLOCK_PLAN.md`](170HX-XRAY/UNLOCK_PLAN.md). The public-tool comparison is
[`TOOL_COMPARISON.md`](170HX-XRAY/docs/TOOL_COMPARISON.md), and the detailed
evidence correction is
[`xray-followup-planner-nvlink-nvenc-report-2026-11-26.md`](research-evidence/xray-followup-planner-nvlink-nvenc-report-2026-11-26.md).

### 53.1 Why XRAY is not `ga100-ff-tools` with a new name

The current audited `kprinssu/ga100-ff-tools` pin is
`594e83ddd336469aea303d466d0c1d2a1edb2d05` (2026-11-20). It adds useful
planning, confirmation, journal, readback and benchmark ideas. The following
differences are nevertheless direct source facts:

| Area | Current upstream result | XRAY correction |
|---|---|---|
| Controller precondition | `ff_dump.py:16-17` says non-idle/bad-CRC reads are refused, but lines 183–192 only warn and continue | Level 3 refuses before the first transaction and binds entry/exit/restoration |
| Extent | fixed MAIN rows 222–487 | complete 512-word MAIN plus the complete eight-word RIR vector; measured `F/B/gap/S/E` |
| State model | no structured IFF/RIR/repair/frontier model | raw MAIN/RIR, FF, state-qualified IFF, repair provenance and uncertainty stay separate |
| Mechanism test | can consume a new row for an unchanged logical value | no-op/canary OTP records are rejected |
| Plan coverage | SM/HBM, PCIe and three global NVLink bits | 18 typed candidates/reviews, including SS0/SS1/DP/ECC/MIG/media/identity and explicit unsupported results |
| Bench evidence | useful tests without XRAY's complete power envelope | requested/enforced/restored limit plus sampled minimum/maximum/mean per executed family |

Certainty is 100% for these implementation facts at the pinned commit. They do
not prove that XRAY's physical coordinates are official or that its experimental
backend is electrically safe.

### 53.2 Corrected NVLink planes and current disposition

| Register | Address | Width | Exact-current four-card raw value | Certainty and meaning |
|---|---:|---:|---:|---|
| `OPT_NVLINK_DISABLE` | `0x00820684` | 3 | `7` | 100% identity/width; three IOCTRL/global groups, not three links |
| `OPT_NVLINK_DISABLE_CP` | `0x00820688` | 3 | `0` | 100% identity/width |
| `OPT_NVLINK_DEFECTIVE` | `0x0082068c` | 3 | `0` | 100% identity/width |
| `CTRL_OPT_NVLINK` | `0x008209b8` | 16 | `0` | 100% identity/width, 99% retained value; never truncate to the option width |
| `STATUS_OPT_NVLINK` | `0x00820db8` | 16 | `7` | 100% width, 99% retained value; raw 7 does not make the field three bits |
| `OPT_PERLINK_DISABLE` | `0x008207f0` | 12 | `0` | 100% identity/width; links 0–11 |
| `CTRL_OPT_PERLINK` | `0x00820820` | 12 | `0` | 100% identity/width |
| `STATUS_OPT_PERLINK` | `0x00820c20` | 12 | `0` | 100% identity/width |
| `PTOP_SCAL_NUM_NVLINK` | `0x0002246c` | 5-bit count | `12` | 100% identity/width, 99% retained value; architectural ceiling only |

Production A100 documentation independently says GA100/A100 exposes 12 third-
generation links. GA100 topology logic separately creates three IOCTRL units
and up to 12 PERLINK elements. The two planes therefore cannot be collapsed.

For these exact cards, a zero per-link option/status means a per-link edit is
not presently indicated; it does **not** prove board pads, routing, power,
clocks, terminations, ROM/GSP/driver policy or training. CMP Wiki revision
`oldid=2488` (modified 2026-11-25) reports a trained-link experiment after
board power work but includes no sealed numeric capture and retains stale
contradictory prose. Confidence is 94% for the Chain-1 368..370 global-group
candidate, 0% for a physical per-link edit map, and 0% for direct functional
owner-card NVLink proof. A distinct 5–10% hypothesis remains that global
clearing could become sufficient only after the unknown board/firmware
prerequisites are independently satisfied.

`specimen-nvlink-global` therefore remains an explicit offline candidate. It
and `OPT_NVLINK_DISABLE` are absent from compiler and runtime allowlists and
from every broad HBM/SM/identity composite. The zero-operation
`review-nvlink-per-link-unsupported` profile makes the remaining evidence gap
visible.

### 53.3 NVENC: named registers do not imply an encoder

Current source inventories:

- `OPT_NVENC_DISABLE` `0x00820414`, width 2;
- `OPT_NVENC_DISABLE_CP` `0x0082045c`, width 2;
- `OPT_NVENC_DEFECTIVE` `0x008205dc`, width 2;
- `OPT_NVENC_THROTTLE` `0x00820610`, width 1;
- `CTRL_OPT_NVENC` `0x00820968`, width 2;
- `STATUS_OPT_NVENC` `0x00820d68`, width 2; and
- `PTOP_SCAL_NUM_NVENCS` `0x0002244c`, width 5, for future direct census.

The four retained cards read option/copy/defect/throttle as zero and status as
three. Those values show that the obvious option and defect inputs are not a
usable encoder-unlock explanation. NVIDIA's A100 whitepaper, Ampere article and
current Dynamo table explicitly say production A100 has five NVDECs and no
NVENC. Confidence is 99% for production A100's usable-engine absence, 97% for
the four retained CMP boards, 90–95% for transistor-level macro absence before
an exact-current PTOP count is captured, and 0% for a supported permanent
NVENC target. `review-nvenc-unsupported` consequently emits zero operations.

### 53.4 Planner, formats and one-to-one documentation

The current candidate language has **18** profiles:

- 12 physical/comparison candidates;
- six zero-operation review profiles: SS0 IFF, SS1/IMLA4 IFF, conventional DP,
  conventional ECC, unsupported NVENC and unsupported per-link NVLink; and
- seven independently compiler/runtime-admitted FF classes: HBM, SM, combined
  topology, isolated CMP PCIe, paired `20b5` identity, SYS_PIPE experimental,
  and media/MIG experimental.

The old eighth execution class was global NVLink and is deliberately removed.
A newly compiled four-card executable-class matrix is therefore 28 manifests,
not 32. Historical 32-object report folders remain immutable chronology.

Candidate physical input is `auto` or declared native Level-3 JSON; separate
live context is `auto` or declared Level-2 JSON. Explicit declarations are now
checked against the immutable on-disk schema/tool identity before legacy
normalization. A mismatch fails. Public-shaped formats remain observation
imports/projections only because they cannot carry the required transaction,
RIR and register binding.

Every candidate can be exported as sorted JSON, one-record JSONL, a marked
human text wrapper and canonical-JSON bytes in a `.bin` file. All four decode
to the same document; the binary transport is not an OTP-native stream.
`--export-all-dir` is private, create-only and rejects symlink targets.

`UNLOCK_PLAN.md` names every goal, profile, stage, field, input/output format,
target rule, order, blocker and execution disposition. Its canonical JSON
appendix is generated from the complete normalized frontend/planner/compiler/
runtime contract; the test parses it and requires exact object equality,
including profile/stage/field associations. A digest alone or token presence
is not accepted as 1:1 proof. The HBM calculation accepts only
coherent 64/80/96-GiB classes for the retained 8-GiB-per-FBP population. SM
arithmetic closes GPC/PES/TPC masks to a 3/3/2 fixed point before counting two
SM per surviving TPC, up to 128; it does not ignore PES defects.

### 53.5 Fast report versus report plus benchmarks

`full-report` is now the fast inventory/read/dump/plan contract. It performs no
workload benchmark and rejects benchmark-only flags before host access. The
diagnostics, ArchBench and benchmark-power components remain explicit
`not-requested` rows.

`full-report-bench` (alias `full-report+bench`) produces the same report plus
diagnostics, ArchBench, transient 150-W-by-default limit control and sampled
power envelopes. This split is orchestrator 0.5.0 behavior. It does not rewrite
the accepted historical 0.4.1 four-card report.

### 53.6 Linters, security review and solved kernel blockers

The former Section 52.2 waivers are superseded:

- Ruff 0.17.6 error classes `E9,F` pass after five substantive fixes. The
  unrestricted default profile reports 1,755 mostly style/modernization items,
  which were not mass-applied.
- Pylint 4.1.4 with astroid 4.3.4 passes errors-only with one worker in both
  editions. Python 3.15 multiprocessing mode itself crashes through dill's
  removed `co_lnotab`, so that tool defect is not disguised as a source error.
- Bandit 1.9.4 reports zero high, two medium and 20 low findings in each
  edition, over 37,933 research and 37,889 sanitized lines. The two medium
  boundaries are local `nvidia-smi` XML parsing and
  execution of hash-verified local sibling bytes; both remain explicit review
  boundaries.
- Semgrep 1.187.0 reports ten false-positive warnings that call owner-only
  mode `0700` “widely permissive.” The final 60-second-per-rule run had zero
  timeouts; two partial-parse errors on Linux module macros remain a coverage
  qualification. There is no substantive reported finding.

Clang-format 19.1.7 applied the official Debian/Linux 6.12.116 style to exactly
the eight first-party kernel C/H files in both editions; dry-run is now zero,
not 780. An official Debian 6.12.116 source tree was configured and fully built
with `LLVM=1`, eliminating the incompatible GCC-header flag mix. The formatted
modules pass LLVM Kbuild `W=1 KCFLAGS=-Werror`, GCC Kbuild against the running
headers, sparse `C=2/CF=-Wsparse-error`, clang-tidy-19 `linuxkernel-*`, both
ABI tests and the inert OTP host test. Stripped pre/post-format module objects
and both ABI executables are byte-identical; the OTP test differs only in
assertion line metadata and passes with both compilers. No module was loaded
and no GPU state was touched by this toolchain audit.

Daybreak bootstrap is accessible and local security is enabled, but
`githubConnected=false` and `githubConnectorIds=[]`. A repository scan cannot
be launched without a connector/repository ID. This remains **blocked**, not a
zero-finding result; the local Ruff/Pylint/Bandit/Semgrep/Kbuild audit is the
completed half of the requested two-in-one review.

### 53.7 Current decision boundary

- **GO:** current source/static planner contracts; four lossless candidate
  output formats; fast/report-plus-bench split; corrected NVLink/NVENC read
  registry; normal/sanitized offline tests; and the solved Linux formatting,
  GCC/Clang/sparse/clang-tidy/ABI build surfaces recorded above.
- **GO as immutable historical evidence:** the accepted 4.2/0.4.1 four-card
  report and its 32 then-admitted manifests. They describe that frozen source,
  not current compiler admission.
- **GO for offline review only:** all 18 current candidates, including global
  NVLink and six zero-operation review profiles. Candidate output is not write
  authorization.
- **Still not demonstrated:** a fresh held-glitch `2080` specimen, electrical
  OTP qualification, any owner-card OTP pulse, cold recovery, converted `20b5`
  capture, VBIOS migration, or post-unlock HBM/SM/Gen4/NVLink/ECC/MIG/media
  stability. User authorization changes scope; it cannot manufacture those
  missing measurements.

### 53.8 Local 4.3.0 source seal

The final current-source matrix passes on Python 3.9 in a network-disabled
Docker container, Python 3.14.8 and Python 3.15.2: 306/306 research tests and
307/307 sanitized tests at every runtime. `PYTHONDONTWRITEBYTECODE=1` was used;
the plan-contract generator `--check`, exact canonical appendix equality,
sanitized provenance boundary and `git diff --check` also pass.

After removing caches, both complete package manifests verify:

| Edition | Regular files | Manifest entries | Root `SHA256SUMS` SHA-256 |
|---|---:|---:|---|
| Research | 2,635 | 2,633 | `d830ea9116a47205624c757fd31b062a55e2c28a8668b0f7c9736e35dbce277f` |
| Sanitized | 2,636 | 2,634 | `4b630e0042bf3e6079c5510634fc829128d8c1c77868eedb589e6f57cdbd92e6` |

Each manifest excludes only its own root `SHA256SUMS` and the non-self-
referential `RELEASE_HASHES.md`; nested report/bundle manifests are covered.
There are no cache directories, bytecode files, symlinks, special files,
kernel build products or objects above 90 MiB. The current 4.3.0 source is
local and unpushed. Private commit
`17e7cbccc14876028decb912df5fea7e3594b4f2` remains historical 4.2-era
transport evidence, not this source identity.

## 54. 2026-11-28 controlling upstream and executor-hardening reconciliation

This section supersedes the *current-state conclusions* in Sections 49–53.
Those sections remain immutable dated history for the 2026-11-26 release. It
does not retroactively upgrade old artifacts, reports or manifests.

### 54.1 Date-weighted upstream freeze and disposition

The local upstream audit fetched every retained worktree before comparing
content. Short commit identifiers below are identities, not statements that a
repository is correct. The detailed line-by-line reconciliation is retained in
[`170HX-XRAY/docs/UPSTREAM_RECONCILIATION_2026-11-27.md`](170HX-XRAY/docs/UPSTREAM_RECONCILIATION_2026-11-27.md)
and the adversarial behavior comparison in
[`170HX-XRAY/docs/TOOL_COMPARISON.md`](170HX-XRAY/docs/TOOL_COMPARISON.md).

| Project | Current audited revision | Useful delta | XRAY disposition |
|---|---|---|---|
| `sayhellotojungle/cmp170hx-ffcalc` | `e28e03a` | five additional runtime observations and updated burn discussion | raw pure-read observations imported; its planner remains non-authoritative because missing input blocks become zero, warnings do not stop output, fixed row assumptions remain, and companion/dependency ordering is incomplete |
| `portz3r0/pico-ga100vfi-console` | `e9e9a33` | an inert-record-then-activation two-step programming idea and a richer campaign UI | idea represented only as a non-executable trace; no new fuse coordinate promoted; free-row-on-read-error, reserve bypass, plane-gate bypass, abort/re-entry and cleanup defects are explicitly rejected |
| `darkmaniac7/cmp170hx-8gb-vfi-tools` | `f422f80` | reported RECONFIG/last-SM, speed-select and conventional-field candidates | represented as zero-operation review profiles only; card-specific allocation and independent reproduction are absent |
| `sayhellotojungle/cmpunlocker` | `8b6c556` | eleven HBM/firmware/power diagnostic reads and runtime link-training telemetry | reads imported as raw observations; the experimental two-ended Gen3 → E1/equalization → Gen4 ladder is documented as runtime-only and supplies no fuse authority |
| `sayhellotojungle/esp32-ga100vfi` | `37d14e9` | conservative monotonic-bit policy and updated glitch implementation | policy recorded as a planning cross-check, not as a physical last-record-wins law; stale FF/IFF bounds and the proposed real-row canary remain rejected |

No audited delta establishes a new execution-grade fuse field, universal FF
row, safe OTP waveform, or persistent DSOV bypass. The executable profile
allowlist therefore remains seven classes. New coordinates are catalog or
review evidence until a specimen-bound allocator, complete-image proof and
independent cold validation exist.

### 54.2 Read-surface extension: 16 observations, zero new controls

The current catalog adds the following 16 `READ32` observations. They are
present in both the Python and kernel read allowlists, are marked non-planning,
and do not add adjacent SET/CLEAR, transition, controller or write ports.

| Source | Name | BAR0 address | Identity / interpretation confidence |
|---|---|---:|---:|
| ffcalc `e28e03a` | `FBPA_CSTATUS_RAMAMOUNT_BROADCAST` | `0x009a020c` | 95% / 65% |
| ffcalc `e28e03a` | `FBPA_HBM_PLL_COEFF_MULTICAST` | `0x0098bc98` | 95% / 70% |
| ffcalc `e28e03a` | `FBPA_HBM_PLL_PRIV_LEVEL_MASK` | `0x009a3c7c` | 90% / 55% |
| ffcalc `e28e03a` | `MMU_LOCAL_MEMORY_RANGE` | `0x00100ce0` | 95% / 70% |
| ffcalc `e28e03a` | `GFW_BOOT_PROGRESS` | `0x00118234` | 95% / 60% |
| cmpunlocker `8b6c556` | `GSP_RISCV_STATUS` | `0x00111240` | 95% / 70% |
| cmpunlocker `8b6c556` | `FB_STOP_OUTPUT` | `0x0010a7c0` | 95% / 65% |
| cmpunlocker `8b6c556` | `FB_STOP_INPUT` | `0x0010a7c4` | 95% / 65% |
| cmpunlocker `8b6c556` | `PMU_IDLE_THRESHOLD` | `0x0010be00` | 90% / 55% |
| cmpunlocker `8b6c556` | `PMU_IDLE_MASK0` | `0x0010be40` | 90% / 50% |
| cmpunlocker `8b6c556` | `PMU_IDLE_MASK1` | `0x0010be80` | 90% / 50% |
| cmpunlocker `8b6c556` | `PMU_IDLE_MASK2` | `0x0010bec0` | 90% / 50% |
| cmpunlocker `8b6c556` | `PMU_IDLE_COUNT` | `0x0010bf80` | 90% / 50% |
| cmpunlocker `8b6c556` | `PMU_IDLE_CONTROL` | `0x0010bfc0` | 90% / 45% |
| cmpunlocker `8b6c556` | `HBM_PLL_CFG_MC2` | `0x0098bc90` | 90% / 50% |
| cmpunlocker `8b6c556` | `PRI_FENCE` | `0x001211fc` | 95% / 55% |

The confidence split matters: a high-confidence address does not make an
observed value a fuse semantic, a safe transition value or proof of usable HBM.
The registry now has 1,109 catalogued addresses, of which 1,084 are admitted by
the all-safe read profile.

### 54.3 Planner inventory and review quarantine

The candidate inventory is now 24 profiles: 12 operational/offline candidates
and 12 zero-operation review-only profiles. Six newly explicit review profiles
cover the reported per-specimen TPC RECONFIG record, an FF speed-select proposal,
and conventional row-remapper, VGX, OpenGL and TTU/poison fields. A review-only
profile emits no operation, is absent from compiler/runtime allowlists and
cannot be converted into write authority by changing an output format.

The optional A100 route remains segmented: topology/memory first, then the
identity pair, then a capacity- and identity-matched signed A100 VBIOS, then
reversible EFI/driver policy for RECONFIG or speed-select behavior. The new
two-ended PCIe ladder is a runtime validation strategy only. It does not
identify a Gen4 fuse and cannot be used as evidence that a permanent link plan
is correct.

### 54.4 Sealed-v3 executor boundary

The current experimental execution contract is deliberately incompatible with
the earlier v2 manifest. A v2 artifact is refused and must be recompiled from
the unchanged reviewed candidate into sealed v3. The compiler/runtime row
domain is the same (`222..487`), the live backend is version-bound, and the
armed state must reproduce the **entire held 512-row image exactly**. A changed
prefix, active-IFF interval, unused suffix or tail is a stop; the backend no
longer rebinds an altered suffix after arming.

The MAIN/RIR certificate is **helper-serialized, not a hardware-atomic
snapshot**. Current certificates must say that both passes occurred in one
serialized helper transaction and must explicitly say
`hardware_atomic_snapshot=false`. A legacy field cannot launder an artifact
which explicitly claims hardware atomicity.

The public inert-then-arm idea has a two-substep trace model, but the strategy is
trace-only: it is absent from executable strategies, cannot reach `run_live`,
and has no authorization or journal path. It remains useful for reviewing
prefix failure states without pretending the two OTP commands are atomic.

Kernel read/controller failures, DEBUG/RWL latch failures and two-pass RIR
mismatches now poison the helper session. Reloading the module clears its
in-memory poison state, so reload is **not** evidence of electrical recovery or
a cold-safe controller. More importantly, the irreversible transport still
uses a userspace `resource0` mapping: driver bind/remove ownership can race that
mapping. Until the transport is kernel-owned and closes that TOCTOU, live OTP
execution remains electrically and architecturally unqualified even if every
offline oracle passes.

### 54.5 Controlling decision record

- **GO:** pure-read collection of the 16 new allowlisted observations; offline
  decoding; 24-profile candidate generation; 12 review-only quarantines; and
  sealed-v3 offline compilation/replay for the seven admitted classes.
- **GO for analysis only:** the runtime two-ended Gen4 ladder and the
  inert-then-arm transaction trace.
- **NO-GO as fact or write authority:** every newly reported fuse coordinate,
  the current public planners' default output, a persistent DSOV mechanism, a
  hardware-atomic capture claim, or any plan inferred from another card.
- **NO-GO for live OTP:** there is still no held owner-card `2080` specimen,
  electrically qualified pulse/program sequence, kernel-owned irreversible
  transport, cold recovery proof or post-unlock stability result.

The 2026-11-28 reconciliation improves observation coverage and makes failure
states harder to misclassify. It does not turn public activity or newer dates
into physical proof, and it deliberately adds no new executable fuse field.

## 55. 2026-11-28 final 4.4.0 hardening and release closure

This section is the controlling addendum to Section 54. It records defects
found after the upstream model freeze, their exact disposition, and the final
non-destructive release evidence. It does not change the electrical boundary:
no glitch, GPU access, module load, VBIOS action or OTP command was performed.

### 55.1 Final upstream freshness result

The last sweep fetched/pruned 47 retained worktrees representing 38 normalized
GitHub/Gist remotes. Forty-six succeeded and no default or tracked non-default
branch moved. The unavailable `ggualerz/cmp170hx10g-to-80g` remote remains the
only failure; retained commit `7c8525579f98` is historical only. The controlling
heads in Section 54 therefore remain current. There is no unreviewed later fuse
coordinate, register, plan profile, unlock route or transaction change to
import.

### 55.2 Additional defects found and fixed

| Defect | Risk | 4.4.0 correction |
|---|---|---|
| A changed `(chain, block)` absent from effective replay could be confused with a zero starting word | Destroying unknown co-resident bits | Every changed block must exist in effective replay; absence refuses planning |
| Capacity arithmetic exposed coherent diagnostic 72/88-GiB values as if they were target classes | Selecting a non-architectural HBM target | Only exact density-scaled 16/20/24-subpartition classes are admissible: 64/80/96 GiB at 4 GiB/subpartition |
| Full-release manifests accepted noncanonical filename separators | Ambiguous BDF/profile binding during relocation | Packager 0.6.0 derives and enforces exactly `<BDF-slug>__<profile>.json` before output |
| The public ArchBench worktree and lock could change while the parent gitlink remained stale | A report could bind three different dependency identities | The test failed closed; gitlink, lock, tree and 104-file content manifest now agree at `6209b36` |
| Eight unused ArchBench imports/locals failed the all-Python Ruff gate | Hidden first-party release-hygiene drift | Removed in the separately published AGPL ArchBench commit `6209b36`; 134 host tests, 532,480 transitions and 3 CTests pass |
| Six Pylint errors in XRAY test doubles relied on analyzer exceptions | Static gate covered operational code but not the full test corpus | Overrides now use conventional `self`/`super()` and the mutated CUDA mapping is checked type-safely; errors-only passes all tests |
| NVML API 13 deprecated the old temperature call | CUDA 13.5 warnings-as-errors failure | Diagnostic uses `nvmlDeviceGetTemperatureV()` for API 13+ with a compile-time legacy fallback |
| The expanded controller helper accumulated 1,065 Linux-format diagnostics | Review and reproducibility noise | Exact Linux 6.12.116 clang-format policy applied; LLVM/GCC/Sparse/clang-tidy/ABI outputs remain qualified |

The current backend also rejects extra policy keys, retired manifest labels,
partial armed-plane equality and monolithic A100-conversion sessions. A helper
certificate must state `hardware_atomic_snapshot=false`: serialization of two
passes under one ioctl is not hardware atomicity. Any uncertain controller
latch/read/restore or pass disagreement poisons the helper session.

### 55.3 Final planner and four-card replay

At this November 28 checkpoint, the inventory was 24 profiles per card: 12 operational/offline and 12
zero-operation review-only profiles. Seven profile classes are admitted by
both compiler and runtime. New community RECONFIG, speed-select,
row-remapper, VGX, OpenGL and TTU claims remain quarantined beside SS0, SS1,
DP, ECC, NVENC and per-link NVLink. An output-format conversion cannot promote
one of them.

The external source-only replay at
`170HX-XRAY-FULL-OUTPUT-2026-11-28/release-bundle-final` verifies:

- 96 candidates (four cards times 24), including 48 review-only;
- 576 per-profile plan/image files: two plan and four proposed-image transports
  for each of 96 profiles (384 proposed-image files);
- 28 sealed-v3 manifests (four cards times seven), all compiled and
  independently verified;
- 824/824 release checksum entries;
- bundle `index.json` SHA-256
  `787f5f8bd46e15093d3fa56d2ad19d44304440804eba3a80b786e5e294f37358`;
- bundle `SHA256SUMS` SHA-256
  `a8685e69f849ea5a70d11bdfcba8de47fa77424bc449c224bec31fc2ee7f29f6`;
- `hardware_access_performed=false`, `otp_backend_invoked=false`, and zero
  programming writes.

Every generated manifest is execution-eligible but explicitly unauthorized.
The historical source bundle missing candidate-capture checksums, the
capture-only bundle missing contained cold baselines, and noncanonical
manifest filenames all refused before an authorizing artifact was created.

For all four retained cards, the defect-preserving HBM target is 80 GiB from a
current 64-GiB class; 96 GiB is an architectural class but not
defect-preserving for these specimens. SM projections close all GPC/PES/TPC
dependencies before counting two SM/TPC: ceilings are 112/124/124/126, while
the no-RECONFIG post-target projections are 108/120/120/122 respectively.
These are planning ceilings, not health or stability proof.

### 55.4 Final software and static matrix

Research, sanitized and public editions pass 342/343/345 tests respectively,
with one intentional skip each, on CPython 3.9.25, 3.14.8 and 3.15.2. Each
edition also passes 28 self-test checks, generated `UNLOCK_PLAN.md` equality,
and exact Python/kernel registry parity: 1,109 catalogued addresses and 1,084
kernel-safe reads.

Ruff `E9,F` passes every Python source including ArchBench. Pylint errors-only
passes both operational and complete test corpora. Bandit reports zero high,
two bounded medium and 19 low findings. Semgrep's ten results are the reviewed
false claim that owner-only mode `0700` is permissive. Sanitized/public
prohibited-provenance scans, targeted secret scans and edition-parity checks
are clean. Controller and thermal ABI tests, inert OTP state tests, LLVM/GCC
Kbuild, Sparse, pinned Linux formatting, `linuxkernel-*` clang-tidy and strict
CUDA 13.5 SM80 compilation pass. Checkpatch remains explicitly advisory and
non-clean: zero errors, 57 warnings, 78 checks.

### 55.5 Controlling decision boundary

- **GO:** source-only 4.4.0 observation, decoding, all export formats,
  specimen-bound offline planning, review-only quarantine, sealed-v3 offline
  compilation/replay, self-contained bundle verification and the documented
  static/runtime gates.
- **GO as historical evidence only:** retained 20c2 read captures and prior
  live diagnostics, with their original versions and acquisition limits.
- **NO claim:** every register/field semantic is authoritative, a calculated
  unit is healthy, or a public fuse coordinate is execution-grade.
- **Still electrically unqualified:** a held owner-card 2080 transaction,
  pulse/timing/source waveform, kernel-owned irreversible transport, any real
  OTP pulse, cold recovery, converted 20b5 capture, signed A100 VBIOS migration,
  and post-unlock HBM/SM/Gen4/NVLink/ECC/MIG/media stability.

The remaining NO-claim items cannot be converted to GO by additional offline
tests. They require new physical evidence. User authorization expands permitted
work; it does not substitute for those measurements.

### 55.6 Publication and clean-clone closure

The source-only public edition was committed and pushed to public GitHub at
`9411a314912cff12a533ec6f8891ca884f2c61d6`. The separate public ArchBench
repository remains pinned at `6209b36e3c40a5a964842194c4851bdcdf79bcff`.
The final package identities are:

| Edition | Regular files | Manifest entries | `SHA256SUMS` SHA-256 |
|---|---:|---:|---|
| research-local | 2,748 | 2,746 | `51dcb279bf3220e834dfd52bd6f607054e9c302ac1ecac202fa1396278f28066` |
| sanitized-local | 2,749 | 2,747 | `4fa6dda65ef404f810e0c510c4d9ce3ba924662fcbc81106bf973803621b3f1d` |
| public parent repository | 69 | 67 | `6bc749a6db638a4c501fc9511f7fc96884dbcd733288301b2325c30be60c7c6a` |

The public parent count excludes the mode-160000 ArchBench gitlink. That
dependency is separately bound to its URL, commit, tree and 104-file content
manifest.

A new recursive clone from the public URL checked out those exact parent and
submodule commits, verified all 67 parent checksums, discovered all 345 public
tests and finished with 64 explicit standalone-release skips and zero failures.
The 64 skips are the documented absence of workspace-only peer editions and
retained hardware/raw-source fixtures; the in-workspace public tree had one
intentional skip in the three-runtime matrix. The clone also passed the
28-check self-test, exact 1,109/1,084 registry audit, generated plan-contract
check and a clean Git-status check.

Daybreak bootstrap was retried after publication. Access and workflows are
available, but the current workspace still reports `githubConnected=false`
with no connector ID. No repository scan was launched and no zero-finding
claim is made; GitHub must be connected in the opened Daybreak setup UI first.

## 56. 2026-12-02 upstream reconciliation and signed-plan compatibility

The controlling detailed audit is
`170HX-XRAY/docs/UPSTREAM_RECONCILIATION_2026-12-02.md`. Public revisions were
refreshed to ffcalc `2a438ba1`, dalzyu Pico `f342d996`, portz3r0 console
`2a07acca`, the unchanged JRex gist `0db3baa`, and newly audited
`scrameta/cmpunlocker_fused@8d28f2f`. The force-rewritten console was placed in
a separate detached worktree so its older evidence-bearing tree was not
destroyed. `allspark.md`, both feedback files and
`RUNBOOK_CORRECTION_2026-11-28.md` were reread and reconciled.

The correction raises the exact SS0/SS1 IFF words to roughly 95% conditioned
confidence, but it does not make rows 484–487 portable. Their use remains
conditional on four blank rows, live IFF start 488, a valid complete suffix,
and exact collision/replay checks. Universal placement remains 0%. The direct
column coordinates are TTU control (rows 2/3 bit 21), ECC enable (rows 6/7 bit
28) and row-remapper enable (rows 48/49 bit 5); compound-plan co-occurrence is
not DEVID causality. One local compound set survived cold boot, but isolated
ECC behavior, correction, population safety and identity necessity remain
unproved. The two additional claimed cards still lack native artifacts.

The current console contains two materially different planners. Its typed
Python planner recognizes more neighbors while the web “Master burn plan”
still zeros newly recognized media/PCI/security/NVLink neighbors and unknown
blocks. The service path also retains timeout-as-absence, generic conventional
rows, a false universal `column ^ 1` RCHK rule, missing-defect-to-zero, fixed
fallback boundaries and cleanup after command uncertainty. Public HEAD deleted
the tests and evidence its present claims cite. None of those paths is
execution authority.

Current ffcalc adds valuable hard-row, RIR, FB-geometry, rate-selector and
media work, but retains fixed FF/IFF boundaries, missing-block-to-zero,
reserve-free lexical allocation, a generic userspace writer, an unsafe media
default, an unproved whole-word MAGIC_D target and disputed PCIe bits. Its 173
tests pass; that establishes software consistency only. The new
`cmpunlocker_fused` is a volatile SW-IFF/driver continuation, not a signed
permanent planner. Its SM target omits PES parent closure, its HBM coherence
gate omits ROP/L2, and master ECC “working” behavior fabricates reporting state
without injection/correction evidence.

### 56.1 New read-only GA100 artifact verifier

`170HX-XRAY/xray_ga100_artifacts.py` and the
`inspect-ga100-artifact` frontend now independently implement:

- GA100DMP v1/v2 nested frame SHA-256 verification, exact
  META/CARD/DONE ordering/counts, complete register address sets, two equal
  512-row MAIN passes, IDV2, and v1 two-pass RIR checks;
- GA100DMP import through the row analysis/conversion pipeline;
- GA100PLN v2 exact sections `IDV2/BASE/RCHK/COND/STEP/POST`, BASE identity,
  ordered strict-addition replay, POST identity and conflicting-mask refusal;
- typed RCHK adjacency for TTU 20/21 and ECC 28/29 without inventing an
  adjacent bit for row-remapper bit 5;
- optional independent Ed25519 verification using a supplied public PEM;
- an explicit invariant that a valid signature never implies correctness,
  independent review, authorization or execution eligibility.

Eight new tests cover synthetic Ed25519 signing, wrong keys, tampering,
missing RCHK, typed adjacency, conflicting masked conditions, GA100DMP/IDV2/RIR
integrity and differential decoding of GA100DMP, ffcalc,
xPatrik/ga100-ff-tools, console and public-capture shapes. These fixtures prove
the parser implementation, not any historical burn. No native GA100PLN/public
key pair was supplied, so no two-card execution claim has been promoted.

### 56.2 Ordered roadmap boundary (historical checkpoint; superseded by §58)

Phase 1 is now **in progress**, not complete: exact writer/round-trip adapters
for every producer variant and native artifacts from the correction author are
still needed. Authenticated native generation, a kernel-owned sealed executor,
complete glitch adapters, typed FF/FPF/IFF/SW-IFF execution, automatic
multi-epoch advancement, integrated UI and physical qualification remain later
phases and must proceed in that order. RIR mutation remains non-executable
until polarity, precedence and recovery are physically proven.

External blockers are explicitly deferred, not silently closed: held `2080`,
converted `20b5`, measured programming waveforms, fault-injected power loss,
cold recovery after each storage plane, per-link NVLink routing and independent
reproduction. Authorization to investigate does not substitute for these
measurements.

## 57. 2026-12-02 compatibility levels and authenticated-roadmap implementation (historical checkpoint; superseded by §58)

The first implementation pass after §56 corrects the word “round trip.” XRAY
now uses six explicit guarantees:

- `B0`: validated, byte-identical unmodified artifact preservation;
- `B1`: lossless producer container, including unknown members and errors;
- `B2`: physical MAIN/RIR/register/unknown-row equivalence;
- `B3`: independently replayed decoded FF/IFF state equivalence;
- `B4`: complete physical BASE/POST replay under the codec's supported
  ordered operations and conditions; target semantics are a separate gate;
- `P`: projection only, with enumerated losses.

A row projection is not a producer container, and an encoded record is not a
plan-equivalence proof. In particular, B4 is never emitted without a complete
caller-supplied 512-row expected post image.

`xray_ga100_artifacts.py` now supports B0-only GA100DMP/GA100PLN re-emission.
It does not edit binary artifacts or carry a stale signature across a change.
`bind-ga100-plan` joins a DMP card to a plan card only when verified IDV2 and
all 512 BASE words agree. `plan` and `full-dump` accept exact
`PLAN=public-key.pem` bindings and can require every binary reference signature
to verify. These signatures still set neither correctness nor authority.

`xray_format_ir.py` adds lossless source preservation and strict baseline-bound
record replay for current ffcalc, CMPGlitch, ga100-ff-tools, pico-console and
Danylo JSON variants. Timeout rows remain unknown. Encodings, occupied target
rows, old decoded values, duplicate blocks, producer fingerprints, identities
and policies are checked where their source format carries them.

`xray_dstoro_bundle.py` validates a Danylo backup as a directory: safe manifest
paths, manifest closure, every file hash, backup MAIN/RIR hashes, and both
complete equal MAIN JSONL passes. The retained `before`, `after-program` and
`after-cold-boot` bundles all pass. This is container/physical-state evidence,
not execution authority and not a claim that Danylo's feature policy is safe.

Phase 1 remains open until producer-native validators accept the exported JSON
variants, console planner journals/queues have separate codecs, native
correction-author DMP/PLN specimens arrive, and cross-tool B4 differential
targets cover topology/HBM, PCIe, NVLink, no-op, direct-column and IFF cases.
Phase 2 and the kernel-owned Phase 3 are being implemented as separate gates;
hardware programming remains disabled pending physical qualification.

## 58. 2026-12-02 controlling roadmap implementation status

This section supersedes the phase-status statements in §§56.2 and 57. It also
supersedes the older 85% SS0/SS1 recipe wording in §§46–48. Those paragraphs
remain as dated history showing what was known at that checkpoint; they are not
the current confidence or implementation boundary. The detailed, testable
software status is in
`170HX-XRAY/docs/UPSTREAM_RECONCILIATION_2026-12-02.md`.

### 58.1 SS0/SS1 correction and exact scope

The current disposition is approximately **95% confidence in the four words
and their demonstrated conditioned placement**:

```text
484 = 0x082381fd
485 = 0x88888888
486 = 0x0823823d
487 = 0x00000008
```

That confidence applies only when rows 484–487 are blank, the live IFF start is
488, the complete retained suffix is valid, and exact collision and replay
checks pass. Universal allocation authority remains **0%**. In particular,
row 487 is conditionally usable as this IFF operand; it is not thereby a
universal FF endpoint. SS0 targets the broad IMLA0–3/FMLA/FFMA/DP override;
SS1 targets IMLA4 and must not be relabeled as the dedicated FP64 selector.
The typed planners and native-plan-v2 capsule bridge represent this conditioned
intent, but representation does not qualify or authorize its execution.

### 58.2 Ordered phase status

| Phase | Current software result | Boundary still open |
|---:|---|---|
| 1. Format and plan compatibility | Strict GA100DMP/GA100PLN verification, B0–B4/P compatibility levels, console snapshot/plan/queue/journal codecs, Danylo bundle closure and cross-format differential replay are implemented for the available corpus. | The correction author's promised native DMP/PLN/key artifacts and same-target cross-producer topology/PCIe/NVLink fixtures were not supplied and cannot be manufactured. |
| 2. Authenticated native plans | V1 blank-FF and domain-separated typed v2 plans use detached author/reviewer Ed25519 approvals, an external root pin, validity/revocation/rollback policy, complete MAIN/RIR replay and exact card/helper/waveform bindings. Separate v1 and v2 capsule bridges produce the shared 13-section outer envelope; the v2 bridge supports FF, FPF, IFF, SW-IFF and VBIOS review profiles and refuses RIR. | The kernel does not parse v2 semantics, approvals, trust policy or typed replay. Persistent highest-seen epoch, threshold/root-rotation operations and HSM deployment remain external. |
| 3. Kernel-owned executor | A sealed-manifest UAPI, capsule/hash parser primitives, refusing misc-device contract and hardware-free identity/generation/D0/BAR ownership/fault model exist. The ABI exposes no generic MMIO or row writer. | There is no real PCI owner, BAR mapping, durable journal, command backend or electrical interlock. Every well-formed progress request is refused with `EOPNOTSUPP`; malformed/unreadable/ABI-invalid arguments may fail earlier with typed errors. |
| 4. Glitch bench | Hardware-inert Pico 2, Pico/RP2040, ESP32 and PMBus profile/frame/transcript models, fixed/adaptive-3D/reset-overlap campaigns, telemetry binding and fail-stop loopback replay are implemented. Public-output parsers are observation-only. | No serial/USB/GPIO/I2C/PMBus transport or pulse path exists, and no waveform has been electrically qualified. `successful_glitch` remains distinct from `eligible_to_burn`. |
| 5. Typed storage planes | FF append, FPF columns, IFF prefix/retarget/empty initialization, SW-IFF save/apply/readback/restore and RIR review grammars are separate, complete-image-bound and reserve/collision checked. | No storage plane has a qualified physical executor. RIR remains non-plannable until polarity, precedence, exhaustion and cold recovery are physically proven. |
| 6. Planner coverage | The shared evidence engine covers HBM, SM, PCIe, A100 identity, global/per-link NVLink, MIG, NVDEC/NVJPG/OFA, SS0, SS1, DP, ECC, RECONFIG, speed selectors, remapper, VGX, OpenGL, TTU, SR-IOV and OC. Plan, full-dump and full-report recompute specimen/profile/card/route matrices. | Unknown coordinates stay review-only. “Plannable” means structurally plannable under offline replay and grants no planning or execution authority. |
| 7. Multi-epoch routes | Retain-20c2 and convert-20b5 route state machines require exact prior receipts, fresh independently signed complete captures, cold rebases, unchanged RIR, monotonic MAIN state, board/digest-bound VBIOS migration and a post-epoch validation gate. | XRAY does not perform the physical stages, cold power removal, VBIOS flash or EFI/driver continuation. Each later epoch still requires new evidence and approvals. |
| 8. Functional validation | A strict content-closed evidence contract covers full HBM, per-SM operation classes, endpoint/root PCIe, P2P, GDS, NVLink, MIG, media, ECC, power/clock/thermal envelopes, stability and repeated cold boots, including sampled power min/max/average. | The validator checks supplied artifacts; it does not run or scientifically validate the workloads, observe rails or create a physical pass. |
| 9. Operational UX | A loopback-only authenticated web/API foundation provides typed offline preflight/recovery guidance, private append-only history, VBIOS backup inventory and closed support bundles. | It has no command runner, driver/rail control, adapter transport, flash path, MMIO writer or OTP executor. Hardware workflows remain manual-only or unsupported. |
| 10. Physical evidence | The required artifact envelope and experiment program are specified. | Real held-2080 and converted-20b5 specimens, measured programming waveforms, fault-injected power loss, plane-specific cold recovery, isolated feature A/B tests, per-link NVLink routing and independent reproduction remain external blockers. |

### 58.3 Non-authority boundary

The software foundations in phases 1–9 are implemented and testable offline;
this does not convert phase 10 into a software checkbox. The following remain
separate verdicts throughout XRAY:

```text
signature valid
  != semantically correct
  != independently reviewed
  != policy-authorized intent
  != exact-current execution-eligible
  != physically validated
```

A valid GA100PLN or native-plan signature authenticates bytes to a reviewed
key. A capsule hash proves container integrity. A structurally plannable result
proves bounded offline replay. None proves that a live glitch is still held,
that a programming source and waveform are electrically safe, that an OTP
command completed, or that the resulting HBM/SM/PCIe/NVLink/ECC/MIG/media state
works and survives cold boot. RIR mutation and every irreversible path remain
non-executable in the new sealed kernel contract until their exact physical
evidence gates close.

## 59. 2026-12-02 final software freeze, validation and local seals (historical; superseded by §60)

The normal and minimally sanitized post-roadmap 4.4.0 trees reached a local
software freeze after the §58 implementation. This section records software
identity and validation only; it does not supersede any physical blocker in
§58.2.

### 59.1 Final source and runtime checks

The requested upstream HEADs were rechecked at `2026-12-02T12:44:31Z` and
remained ffcalc `2a438ba1`, dalzyu Pico `f342d996`, portz3r0 console
`2a07acca`, JRex gist `0db3baa` and `cmpunlocker_fused` `8d28f2f`.

The complete normal tree passed 577 tests on CPython 3.15.2 and 3.14.8 with
three platform/edition skips, and 577 tests in the official CPython 3.9.25
container with two environment skips. The sanitized tree passed 579 tests on
each runtime with the analogous skip counts. Its additional total is the
provenance-boundary substitution, not additional hardware authority. The
sanitized boundary itself passed 3/3 and a binary-safe scan found no prohibited
private-source name, path, class or file token.

The final type-hardening pass removed 30 errors without ignores; Mypy
`--check-untyped-defs` passes all 17 first-party `xray_*.py` modules. Ruff
critical, first-party Pylint errors-only and Bandit high-severity gates pass.
Pip-audit reports no known vulnerability for pinned `cryptography==50.0.2`.
Semgrep's 153-rule scan reports twelve reviewed false positives caused by its
inverted `0700`/`0644` permission advice and two Linux-macro partial-parser
warnings; this is explicitly not called a zero-finding pass.

GCC 14.2.0 and Clang/LLVM 19.1.7 strict Kbuild pass against Debian
`6.12.118+deb13-arm64` headers for the controller/thermal modules, sealed
contract and KUnit objects. Host ABI/model tests pass, including the fixed
offset and seven-`u32` width of `plane_maximum_supported_stage`. Clang-format
19 passes every first-party kernel C/header under the exact Linux v6.12 policy
SHA-256 `32679a26a81ca0346045382f17c1e3af78922cc7f09ae0a65914a5958f55da44`.
The module was not loaded and its ioctl was not exercised against a live
device.

### 59.2 Local package identities

| Edition | Regular files | Manifest entries | Root `SHA256SUMS` SHA-256 |
|---|---:|---:|---|
| normal local research | 2,819 | 2,817 | `bfe833c0c631d6d0ba5b90fbaf28fb4e2cd36e00c009ccff5d7ad35032a0977d` |
| minimally sanitized source | 244 | 242 | `7c184dfae56f3ee415b7ae54d93b58d5ed81eceb3a8c05966b85b90a6a2375ca` |

Each manifest excludes only its own root `SHA256SUMS` and
`RELEASE_HASHES.md`; every listed entry verifies. Both trees were stripped of
caches, bytecode, build output, symlinks and macOS metadata before sealing.
The normal tree intentionally retains the historical report/evidence, while
the sanitized tree does not.

The sanitized source embeds the reviewed ArchBench bytes as ordinary files.
It must not be mislabeled as the public submodule package. No 2026-12-02
candidate was pushed by this validation pass. A future public release must be
rebuilt from the public tree with the pinned `anoane/archbench` gitlink and
`.gitmodules`, then receive a new clean-clone matrix and independent seal.

### 59.3 Final decision boundary

- **GO:** strict offline parsing, authentication, replay, evidence-stage
  modeling, typed-plane review, multi-epoch state tracking, evidence-package
  validation, loopback operational UX and the recorded source/runtime/kernel
  gates.
- **GO only as historical observation:** the retained exact-current `20c2`
  four-card captures and prior diagnostic/benchmark reports, with their
  original acquisition limits.
- **Not execution authority:** a valid public/native signature, capsule hash,
  structural plan, approval pair, favorable glitch classification or sealed
  local source package.
- **Still external and unclosed:** a real kernel-owned irreversible executor,
  live adapter transports, held `2080`, converted `20b5`, measured programming
  waveforms, controlled power loss, cold recovery after FF/FPF/IFF, isolated
  feature A/B evidence, NVLink board routing and independent reproduction.

Detailed current records are
`170HX-XRAY/docs/RELEASE_VALIDATION_2026-12-02.md`,
`170HX-XRAY/docs/STATIC_AND_KERNEL_VALIDATION_2026-12-02.md` and
`170HX-XRAY/docs/UPSTREAM_RECONCILIATION_2026-12-02.md`.

## 60. 2026-12-02 public rebuild and pre-glitch closure

This section supersedes only the software-build, module-load, publication and
next-step statements in Section 59. It does not supersede any physical blocker
or convert missing laboratory evidence into a pass.

### 60.1 Public-tree reconstruction

The release is now built from the public Git tree rather than from the copied
sanitized directory described in Section 59. The parent repository retains
`.gitmodules` and the mode-`160000` ArchBench entry. The dependency is restored
only at the pinned public commit `4bf8a70e3885030881c4d6bafaa11d0af416698a`
and tree `69f471fdf58f14c52620d773dcb67ebc82d9e051`, then checked independently
against the parent-owned 104-file path/mode/content manifest. That ArchBench
commit also disables Python bytecode before local imports, and its 134-test
self-test now leaves the initialized submodule release-clean without relying
on an external environment variable or post-test cleanup.

`xray_public_release.py` provides a fail-closed release gate. It requires the
canonical parent and submodule origins, exact parent gitlink, initialized and
clean submodule, clean parent index/worktree, exact root and R&D manifests, no
ignored cache/report/build payload, and a public-provenance/absolute-path/secret
scan over both repositories. Every admitted file is opened descriptor-relative
without following path-component symlinks, and an identity or metadata change
during verification is refused. The gate is source/package validation only; its
machine result always denies hardware, glitch, volatile-write and OTP authority.

The release procedure freezes a review commit, pushes it to a review branch,
clones that exact public commit into a new directory, restores the locked
submodule, reruns the runtime/static/kernel/ArchBench matrix, and promotes that
same commit without rewriting it. This closes the "future public release must
be rebuilt" action from Section 59 while preserving its warning that a package
seal proves bytes and tested software behavior, not hardware safety.

The controlling standalone-clone discovery is 649 tests: CPython 3.15.2 and
3.14.8 each pass 576 and explicitly skip 73 unavailable-fixture/platform
integrations; a read-only clean CPython 3.9.25 Linux container passes 577 and
skips 72 because it can run the applicable Linux C/memfd probes. The
fixture-enriched audit workspace passes 644 with five skips on each newer
runtime, but that supplementary result is not mislabeled as reproducible from
the public tree alone. Missing retained evidence and sibling producer
checkouts remain explicit skips rather than synthetic passes.

### 60.2 Kernel live boundary corrected

Section 59 recorded only compile/model evidence. The optional sealed-contract
module has since been built against Debian arm64 `6.12.118+deb13-arm64`, loaded
in an isolated QEMU `virt` guest with no GPU or PCI passthrough, and exercised
through the real misc-device ABI. A static userspace probe checked capabilities,
initial state, wrong-digest refusal, immutable sealed-memfd capsule/signature
admission, bound digest query, rebind refusal, and typed refusal of every
unimplemented progress operation. The session stopped at `CAPSULE_LOADED` with
all authority bits clear and unloaded cleanly.

This is a live ioctl/parser integration result, not a GPU result. The module
still has no PCI registration, BAR mapping, MMIO path, command backend,
programming source, persistent journal, signature/trust verifier or executable
transition. The exact guest evidence and artifact hashes are recorded in
`project-docs/KERNEL_LIVE_IOCTL_VALIDATION_2026-12-02.md`.

### 60.3 DSOV-only qualification before any storage experiment

The first future physical objective is a reliably held DSOV-open state, not a
fuse burn. The hardware-inert glitch model now has a separate DSOV qualification
schema/evaluator. It binds the exact board, adapter firmware/profile, waveform,
campaign and two distinct full held-state captures. It requires chronological,
hash-chained telemetry, controller idle, inactive write/program controls, the
complete DSOV/CRC/device phenotype and an explicit stop condition. Ordinary,
partial, timeout, link-loss and controller-uncertain outcomes cannot be promoted
to Goldilocks, and Goldilocks is still not burn eligibility.

No live serial/GPIO/I2C/PMBus transport or pulse is claimed by this release.
Those are deliberately postponed until a physical session can supply measured
waveforms and an authentic held specimen.

### 60.4 SW-IFF theory sandbox

The next stage after an authentic held-state read is reversible SW-IFF testing.
The new offline sandbox represents complete save, apply, readback and restore
images; binds exact device/boot/helper/profile identities; chains every event;
and models deterministic interruption, stale-state and recovery faults. It
cannot address a device and exposes no live write surface. Its purpose is to
make future experiments reviewable and to prevent a digest-only "backup" or a
successful apply from being confused with a proven restore.

The intended physical sequence is therefore:

```text
ordinary exact-current capture
  -> DSOV-only glitch and held-state qualification
  -> additional read-only observation
  -> reversible SW-IFF save/apply/readback/restore experiments
  -> isolated functional A/B validation of uncertain fields
  -> irreversible fuse work only if still necessary
```

Any reset, restore mismatch, state ambiguity or controller poison stops the
sequence. SW-IFF results may raise or lower a field's behavioral confidence;
they do not establish OTP polarity, electrical programming safety or cold
persistence.

### 60.5 Offline operational admission and physical-evidence intake

The loopback operational service now admits already-generated candidate plans
and reports without generating, promoting or executing them. Candidate
admission verifies a bounded strict JSON envelope, exact native self-digest,
identity/profile structure and a negative authority boundary; it is not a plan
correctness verdict. Full-report admission performs two independent
descriptor-relative tree captures, verifies manifest closure and all bytes,
recomputes component/status/skip invariants and stores an immutable summary.
The API can list admitted records only.

A separate machine-checkable physical-evidence tool covered eight campaigns
at this point (the later volatile ninth is documented in §68):
held `2080`, same-die converted `20b5`, electrical programming waveforms,
fault-injected power loss, FF/FPF/IFF cold recovery, isolated feature A/B,
per-link NVLink mapping/routing and independent reproduction. It validates
declared structure, content closure, digests and chronology. It explicitly
does not authenticate an operator, calibrate an instrument, prove causality or
turn an artifact into execution authority.

### 60.6 Controlling decision boundary

- **GO:** fresh-public-tree reconstruction, locked ArchBench restoration,
  public release admission, complete offline runtime/static checks, the
  GPU-free loaded-ioctl test, DSOV qualification logic, transcript-only SW-IFF
  sandbox, offline plan/report admission and physical-evidence intake.
- **GO only for retained state:** the dated four-card `20c2` captures and full
  report remain useful with their original acquisition limitations. Admission
  proves their byte closure, not present hardware state.
- **Not yet performed:** an XRAY glitch, a held-state capture, a live SW-IFF
  apply/restore, a VBIOS migration or any OTP command.
- **Still physically open:** real held `2080` and same-die converted `20b5`
  specimens, calibrated electrical measurements, controlled power loss at
  every transaction boundary, cold recovery after each storage plane,
  isolated feature A/B evidence, per-link NVLink board routing, post-change
  functional/stability validation and independent reproduction.

The roadmap is therefore software-complete only to the pre-glitch boundary.
Its physical half remains an experimental program, not documentation debt that
can be closed without the required hardware states and measurements.

## 61. 2026-12-05 upstream SW-IFF and fuse-plan corrections

The dated repository inventory, source comparisons and revised test/plan
grammar are in
[`research-evidence/GA100_UPSTREAM_SW_IFF_FUSE_RECONCILIATION_2026-12-05.md`](research-evidence/GA100_UPSTREAM_SW_IFF_FUSE_RECONCILIATION_2026-12-05.md).
The retained research source inventory contains 25 Git checkouts representing
21 distinct external sources; its 2026-11-26 index is a historical pin, not
an assertion of current upstream HEAD. New material revisions include ffcalc
`06d1431` (Dec 4), portz3r0 console `9dd9ef0` (Dec 3), darkmaniac7 CiMP
`6cd5807` (Dec 4), Zagitta beta `9c121fc` (Dec 2) and scrameta fused
`d3dad99` (Dec 5). Portz3r0 and the RIR tool have diverged histories, so
the new trees require snapshot comparison.

ffcalc's Dec 4 *measured* `swiff` rehearsal did not change IFF window-row
readback, `IFF_SW_FUSING` or `STATUS_OPT_*`. That path writes ordinary FF words into a
single-row software IFF window without the complete factory command stream.
It is not a validated burn preview. The separate scrameta method uses typed
IFF `WRITE_DW` command/value pairs plus the complete stock stream and an FLR;
a first-person `2082` result exists, but native paired captures are absent and
transfer to a transiently glitched `20c2` is unproven. XRAY's sandbox remains
offline and does not yet compose a complete bootable stock-plus-payload
stream. The proposed next experiment is a no-feature equivalence control,
reset-domain measurement, then one typed target with exact save/readback/cold
restore; no OTP command belongs to it.

The same ffcalc update reports a destructive one-card FBP experiment: a
programmed row and good CRC coexisted with GSP boot failure and repeated
SENSE stalls after the plan cleared defect-backed disable bits. Therefore a
hard effective-defect floor is required for every memory and compute target;
storage readback does not establish a successful unlock. Its new per-GPC
RECONFIG derivation improves representational coverage but has missing-field
fallbacks and partially extrapolated coordinates. It cannot be imported as
execution authority. Full defect/PES/RECONFIG/latch closure and measured
post-reset SM IDs are required.

ffcalc also reports one card on which rows 335/336 were burned and
cold-persisted, with eight `ss_*` readouts changing from 5 to 0 while DP
remained 1. This supersedes the older blanket “0% permanent FF coordinates”
entry in §24.6 for this specific row/readout experiment. It does not prove
performance parity, tensor behavior or portability to another die; keep those
as separate validation gates. See the [dated source report](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/06d143113983d1fc6ca2faa474a7bc630da81b54/docs/BURNING_en.md#L150-L161).

The canonical XRAY identity candidate is now a **known model conflict**:
`UNLOCK_PLAN.md` and `tools/170hx_candidate_plan.py` target both DEVID halves
at `0x20b5` and equate equality with consistency. JRex's comparative native-A100
BAR0 table reports DEVIDA=`0x20b5`, DEVIDB=`0x20f5`; its underlying
raw capture is not retained here; current ffcalc
and CiMP model that native pair. A reported converted `20b5/20b5` card could
enumerate/NVFlash, but that is not native-pair equivalence or route proof.
A-only, paired-`20b5` and native-pair-`20f5` must be separate, same-die
review branches; the current XRAY emitted identity target must not be used as
an authoritative OTP plan. Code and canonical-plan correction remain open.

The portz3r0 console derives a shifted bit-5 terminator inside its fixed
222–487 scan, but does **not** read authoritative live `IFF_RECORD.start−1`
for allocation. Its normal known-value path also bypasses buffer and reserve
checks, while row-read errors can be skipped. The
darkmaniac7 December 4 snapshot (`6cd5807`) implements opt-in Red
column actions and synthetic tests, while that snapshot's guide says the
columns were contested and not burned by its lab. The December 9
`ac5d30e` guide later claims lab column burns and reports a remapper/ECC
adverse interaction; its raw same-die artifacts are not retained here. The
README's eight-card full-conversion/ECC claims still lack tracked same-die
raw pre/post/cold, journals and ECC injection artifacts.
Keep ECC/DP/remapper columns and uncertain media/NVLink identity targets
review-only until their physical evidence gates close. Do not retry an
ambiguous OTP pulse on the basis of a plausible journal alone.

## 62. 2026-12-06 CiMP full source reconciliation

The CiMP snapshot reviewed on December 6 was
[`6cd58076c8e44c5baa9253470d5d86ab6814ac7d`](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/tree/6cd58076c8e44c5baa9253470d5d86ab6814ac7d),
authored December 4. A detailed, public-safe code/claim/test matrix is in
[`../docs/CIMP_RECONCILIATION_2026-12-06.md`](../docs/CIMP_RECONCILIATION_2026-12-06.md).
The source contains useful read-only A100 identity alternatives, rate-selector
and RECONFIG comparisons, cross-field hard-defect checks, and operator
workflow ideas. Its burner remains a stock-layout, userspace `resource0`
implementation with no physical RIR capture. It can continue programming
after a journal write/`fsync` failure and can retry a partial row after an
ambiguous pulse on the strength of a small journal fragment. The latter two
behaviors violate the required durable journal-before-command and
poison-on-uncertainty transaction policy; neither is imported into XRAY.

CiMP's JS planner displays other HBM capacity possibilities, while its Python
burn verifier accepts memory-changing plans only for the exact ten-FBP
pair-expanded 80-GiB layout. Its SM arithmetic does not close PES,
RECONFIG/runtime latch and measured functional-SM dependencies. It sets all
eight RECONFIG bytes to zero in its Red plan, although only GPC3/4/5/7 have
specimen-supported coordinates in the newest ffcalc work. Its original
stock-window-only scope must not be generalized to shifted IFF specimens.

The December 4 README claims eight complete A100 conversions with ECC, MIG
and media; tracked source lacks same-die native before/after/cold MAIN/RIR,
journals and ECC injection/media workload artifacts. The December 4 fuse guide
claimed no lab column burn was done and that CiMP did not offer one, while
that revision's code already offered opt-in Red column actions. The December 9
`ac5d30e` guide instead claims lab column burns and records a one-die
remapper/ECC adverse interaction; the underlying raw same-die artifacts are
not retained here. The earlier guide also called media proven and unproven
in adjacent paragraphs. These are provenance/claim conflicts, not evidence
that the author's hardware results did not occur. CiMP's InfoROM EEN/ECC
edit is an enable request, not proof of correction. The A100 ROM hash pin
matches our known image bytes, but does not prove card compatibility.

The updated XRAY review path retains A-only, paired-B=`20b5`, and
native-table-B=`20f5` as separate hypotheses, with no identity row words
promoted by the new comparative source alone. A full-stream SW-IFF control
and same-die cold validation remain prerequisites for behavioral claims;
the one-row FF-word preview claim is not supported by the newer negative
ffcalc bench observation. Offline CiMP tests passed 86/86 burner simulations
and 25 Red tests with four real-artifact skips, but those fixtures cannot
qualify irreversible operations.

This section supersedes the open code-correction item in §61: the public XRAY
planner now exposes the A-only and reported native-pair alternatives as
zero-operation reviews, labels the legacy paired-`20b5` candidate as an
artifact-compatibility model, and adds a hardware-inert rate/RECONFIG field
review. The historical paired-ID profile remains structurally representable;
its execution is not physically qualified. Host fault tests now cover journal
failure and ambiguous retry policy, while the independent CiMP burner still
fails those gates.

## 63. 2026-12-06 CMP Wiki glitch-lab results recheck

The [live wiki lab-results revision 2685](https://cmp.wiki/w/index.php?title=Voltage-glitch_unlock:_lab_results_and_fuse_findings&oldid=2685)
was edited on 2026-11-27: newer than the local 2026-11-21 mirror, but older
than the December CiMP/ffcalc work. Its seven-card fleet status is historical.
It adds no independently retained same-die MAIN/RIR, journal or workload proof
that changes the fuse-write authority conclusion. The isolated chain-2 block-39
bit-9 PCIe experiment, defect-preserving HBM layouts and distinction between
fuse ceiling, cold SM count, software RECONFIG gain and trained PCIe are already
represented in XRAY.

Its useful new operational details are card-specific: actual NVVDD troughs
may differ materially from commanded voltage; first-shot VRM ownership can
change the waveform; later CRC `0x57`/`0x75` partials localized block reads
without changing DSOV in one card; and a zero `0x820410` option-shadow sentinel
before SENSE was reported in a genuine held candidate, so zero alone must not
mean poison. A reported card E success used a restore write in flight across
PEX_RST release. That supersedes the older blanket rejection of all overlaps
in [`goals_glitch_tuning.md`](research-evidence/goals_glitch_tuning.md): only
*unprofiled* overlap is categorically rejected. The offline reset-overlap
strategy remains hardware-inert; any live adapter needs exact profile binding,
qualified rail measurement and independent state validation. The lab's choice
to continue after partial frames is not imported into XRAY's stop-and-preserve
campaign policy.

## 64. 2026-12-10 complete reference and wiki search refresh

The controlling [December 10 source reconciliation](../docs/UPSTREAM_RECONCILIATION_2026-12-10.md)
records exact Git revisions, source-code contradictions, claim dates and
confidence limits. The requested [CMP Wiki search](https://cmp.wiki/w/index.php?title=Special:Search&limit=500&offset=0&profile=default&search=Voltage-glitch+unlock)
had 169 entries representing 138 distinct pages; all 138 latest revisions
were captured with IDs, UTC edit times and verified SHA-256. The
[public-safe page index](research-evidence/cmp-wiki-voltage-search-index-2026-12-10.md)
covers every page. December 8 page edits often import older Discord reports;
this section uses the underlying post date wherever available.

### Fuse, topology and software conclusions

1. New ffcalc `30f46ff` (Dec 7) adds FP64-control, ECC-enable and remapper
   column proposals and per-GPC RECONFIG bytes. Its columns are author-labeled
   unburned; its FF allocator still assumes 222–487 while live IFF can start
   earlier. RECONFIG GPC0/1/2/6 are stride inference, and missing defect reads
   can become zero in the upstream module. These are reviewable field models,
   not row or column write authority.
2. CiMP `ac5d30e` (Dec 9) reports a converted die whose remapper burn with
   ECC control set broke runtime ECC/GSP boot. Its new checker requires ECC
   enable or same-plan ECC and refuses that control state; ffcalc lacks this
   condition. This one-specimen contraindication leaves remapper and ECC
   conventional columns review-only. CiMP's corrected SYS_PIPE-to-defect
   target already matches XRAY's target, while its site-map and `PARTIAL_STACK`
   reporting offer a useful future read-only cross-check.
3. A Dec 6 wiki-indexed `20c2` owner report says a card marked with HBM defect
   mask `0x852` reached 80 GiB through **volatile** SW-IFF overrides of both
   disable and defective fields, with a large memory test and no OTP. Raw
   captures are absent here. XRAY's 64-GiB target for that mask is the
   conservative *defect-preserving permanent candidate*, not a theorem that
   the physical fifth stack cannot work. Do not copy the volatile defect
   override into an irreversible plan.
4. A Dec 8 report separates physical crossbar FBP pairs from the FF decoder's
   FBP-to-two-subpartition expansion. Reported pairs `(0,3)`, `(2,5)`,
   `(7,8)`, `(9,10)` are incomplete as a global map. XRAY records a
   per-plan caution and calls for exact-card volatile topology and memory
   tests before review of any pair-changing permanent target.
5. New `a100-unlock-lite` and `cmpunlocker` December software paths are useful
   for converted `20b5` review: one reports 122 SM and volatile RECONFIG,
   SS0/SS1/ECC/P2P readback, while the combined driver path explicitly has
   no live card test. Neither proves FP64 rate, P2P traffic, ECC correction,
   or a permanent fuse coordinate.

### Glitch and migration conclusions

CiMP's December 9 trough hunter adds slow-edge timing variation and bounded
stall/hot-wall pruning. The tests validate deterministic state-machine
behavior, not a measured reduction in real attempts. A December 6 one-card
report found a pulse-width collision workaround, while ESP32's Gen1 link
speedup remains unmeasured. Use these as card/VRM/firmware-specific candidate
heuristics and compare bounded A/B traces with measured NVVDD and reset
edges. Console's December 6 receipt and software timing additions do not
prove a rail dip. XRAY's classifier now stops on a non-`0x55` CRC even with
DSOV still one, covering reported `0x57`/`0x75` partial-block reads.

A Dec 6 SW-IFF report says setting `EN_PROGRAM=1` made later volatile writes
stop landing until cold reboot. This remains a one-member sequence warning:
perform SW-IFF before and isolated from OTP arming, with same-session
readback and complete restoration. December 7–8 A100 reports show differing
BAR1/MMIO host requirements, one Gen1 recovery after a disappeared `20b5`
endpoint, and both working and nonworking NVLink after apparently similar
fuse/board preparation. These are preflight and functional-validation gates,
not universal recovery or NVLink recipes. No tested 96-GiB 8-GB card was
found in this wiki snapshot.

## 65. 2026-12-10 end-to-end stage-completeness audit

The [staged workflow](../docs/STAGED_UNLOCK_WORKFLOW.md) now distinguishes
normal full dump, first Goldilocks, held-state capture, one reversible SW-IFF
hypothesis, functional A/B and restoration, cold recapture, **a second fresh
Goldilocks**, irreversible review, and post-cold validation. The first held
window is not a reusable authorization for the later burn window.

The implementation audit found that `full-dump` and `verify-full-dump` are
substantial and offline-tested, but `COMPLETE` is relative to requested levels;
the default is passive. A physical full baseline must explicitly request
semantic Level-3 reads for every selected card and verify two coherent full
MAIN/RIR passes. Only four ordinary `20c2` specimens have retained live
Level-3 evidence; held `2080` and converted `20b5` equivalents remain open.

The glitch compiler/classifier and DSOV handoff are hardware-inert. The newer
timing and trough-search ideas have no measured same-card speedup. Native
reply and electrical trace digests in inert transcripts are metadata: the
verifier does not rehash retained raw reply/trace bytes or bind them to a
physical shot. A real adapter needs exact boot/device generation, measured
rail/reset, source-low and controller/partial-state interlocks.

The SW-IFF transcript has **no live apply/restore transport** and its named
targets are SS0/SS1 only. It cannot yet stage 64/80/96-GiB HBM, SM topology,
PCIe, media, MIG, ECC or NVLink trials. The 22-family cold-epoch validator
checks external evidence; it does not run full-range memory, per-SM-ID,
media/OFA, MIG, ECC-injection or NVLink workloads, and its cold receipt model
does not certify a volatile held-window A/B test. The experimental userspace
v3 blank-FF append backend exists, but kernel ownership and electrical,
power-loss, cold-recovery and independent-reproduction gates remain absent;
the kernel sealed executor refuses execution. Therefore no complete
**physically qualified** end-to-end unlock sequence is available today.

## 66. 2026-12-10 extended roadmap and completion criteria

The [extended roadmap](../docs/ROADMAP_COMPLETION_2026-12-10.md) retains the
original ordered ten phases and adds two explicit integration phases:
reversible end-to-end qualification and conditional permanent convergence in
a second Goldilocks window. It records current implementation, remaining
software work, physical blockers and per-phase acceptance conditions. The
phase numbering is a work order, not a claim that later-looking offline
artifacts satisfy earlier physical gates.

Phase 1 now exercises the current ffcalc FF-plus-column plan format and the
current console typed format in addition to the four-producer conventional-
FF differential. The earlier synthetic Danylo fifth member was invalid; its
retained real plan is validated separately under a pinned policy. The missing
original correction-author signed DMP/PLN/key
pair and broader same-target producer fixtures remain external evidence. The
kernel sealed module stops at `CAPSULE_LOADED`, live glitch and
SW-IFF transports are absent, functional runners are incomplete, and the
physical campaigns have not been independently closed. These open conditions
must stay explicit in plans, reports and release descriptions.

One specific authentication gap changes the order's implementability. Native
v1/v2 plans bind `waveform_binding.glitch.held_capture_sha256`, the telemetry
artifact digest, exact shot parameters and outcome inside the signed payload;
the capture-binding list can also include the held artifact. These
future second-window observations are unknowable when
the post-restore cold-baseline intent is approved. The experimental userspace
v3 manifest separates a pre-reviewed baseline from the execution-time held
capture, but it does not supply kernel trust or production authorization. The
native design must separate signed cold-baseline intent from a tightly
constrained fresh held-state attestation, and the kernel must verify both.
Until then, the proposed preapprove-then-re-glitch route is a design target,
not an executable authenticated sequence.

## 67. 2026-12-10 current-format adversarial compatibility pass

The [compatibility contract](../docs/FORMAT_COMPATIBILITY.md) and focused
tests now cover ffcalc `30f46ff`'s current ordered hard-row `column` entries
alongside a conventional FF append. XRAY checks the three named redundant
groups, one-bit before/after chain, captured factory rows, DP/ECC guards and
complete post image. It refuses a half pair, stale or reordered entry, an
unknown group and malformed numeric input. Source-declared `incomplete`
families remain an explicit loss and prevent B4 even when listed operations
match a supplied 512-row post image. Native ffcalc `simulate` independently
matched the synthetic good vector and rejected the adversarial mutations.
This establishes **format replay only**, not that FP64, ECC, remapping or the
NVLink example will function or that any burn is safe.

The ffcalc snapshot parser now uses its producer's decimal/hex grammar,
accepts equal-value logical row aliases and keeps all uncaptured rows unknown.
The shared public FF dump decoder no longer lets `blank_rows` invent a missing
raw row. Generic physical FF replay permits later same-block supersession in
ascending rows, while ffcalc's own native-plan importer rejects duplicate
chain/block entries to match its simulator's original-baseline check. These
are intentionally distinct claims.

The console's December 10 typed `Snapshot`/`Plan` source is byte-identical to
the previously tested revision; its new `/api/hbm` response is telemetry using
FBPA `DATA`, not a fuse snapshot. A native GA100DMP parser now rejects repeated
CARD BDFs even when their full images and IDV2 hashes differ. Conversely, it
allows distinct BDFs with the same IDV2: that value hashes the MAIN image and
does not identify a die. The GA100PLN CARD grammar carries no BDF, so exact
state binding still cannot prove signer intent for one physical card. Original signed
DMP/PLN bytes and the correction author's public key are still unavailable,
so independent producer-byte parity remains open.

A later same-day Danylo audit withdrew the earlier synthetic five-way B4
claim. That fixture had FF records but no declared field changes; the native
validator would refuse it. XRAY now checks every declared change against
before/after FF replay and runs an independently implemented, pinned read-only
Danylo policy validator before awarding B4. The retained real 16-record plan
agrees with the native validator's FF-only post image, 80-GiB geometry ceiling
and 108-SM RECONFIG-retained estimate. The retained after-cold MAIN differs
from that FF-only image at IFF rows 488–507; a complete post-cold physical
match is therefore **not** claimed from this plan. A separate four-producer
multi-block differential covers representative HBM/SM/PCIe/NVLink FF blocks,
with ga100-ff-tools' three modes kept separate. These are format/decoded-state
checks, not proof of each named feature's effect.
The Danylo policy deliberately ends FF replay at row 486, so a row-487 IFF
operand is not interpreted as an FF command even if its payload resembles
one. XRAY's validator is stricter than the pinned native validator on repeated
chain/block records and prediction fields. The native differential uses
retained sources and specimen artifacts outside the public tree and skips
in a standalone public clone without them.
An additional synthetic current ffcalc/console comparison reaches the same
complete post image for paired DP-control and ECC factory-column writes and
rejects an incomplete pair in both formats. The console's typed adjacent
RCHK list is checked. These are source-format relationships; no physical DP
rate, ECC correction or programming result follows from this fixture.
GA100PLN public-key verification now captures one bounded regular-file PEM
image, verifies against a private copy and reports the hash of the same bytes;
the caller's path is only a source label. A deterministic test replaces that
path before OpenSSL runs and checks the reported digest remains bound to the
verified key. Synthetic one-bit (LSB) corruption sweeps cover sampled GA100DMP
envelope offsets and every byte offset of the GA100PLN signed region. This is parser
integrity evidence, not an original correction-author signature test.

## 68. 2026-12-10 volatile SW-IFF A/B evidence envelope

The physical-evidence intake now has a ninth, separate `swiff-volatile-ab`
campaign type. It requires content-addressed normal and held double-pass
MAIN/RIR, held registers, waveform/controller output, a claimed pre-held
SW-IFF hypothesis (`swiff-intent`) and a later saved image, apply-command evidence, applied and post-FLR/rebind/dwell
readback, baseline and applied workloads, restore-command evidence, a full
save/apply/restore command transcript, restored readback, two post-cold captures, a cold
power attestation and independent review. Its claim grammar requires exactly
one hypothesis ID, a named feature and target set, same-die continuity,
zero permanent burns, no controller uncertainty and equal restored/cold
states. A negative or missing claim remains `INCOMPLETE`; missing required
artifacts are refused. `REVIEW_READY` checks role presence, a partial order of
declared timestamps, declared conditions and artifact hashes. A claimed FLR or
driver rebind also requires a transition log; `none` may omit it. The intake
does not parse the SW-IFF hypothesis, target IDs or command transcript, establish physical chronology or
compare images. A separate byte-semantic volatile A/B validator and actual
test runners remain required before Phase 11 can pass.
The current SW-IFF sandbox request binds held capture and later
readback/restore observations. It is a retrospective replay input, not a
pre-held hypothesis artifact.

## 69. 2026-12-10 preapproved cold intent and held evidence, offline v3

The new [cold-intent v3 design](../docs/COLD_INTENT_RUNTIME_ATTESTATION_V3.md)
splits pre-reviewed `20c2` cold intent from later caller-supplied `2080` held
evidence. The signed canonical intent preserves typed native-v2 replay over
complete 512-word MAIN and eight-word RIR pre/post images, card/PCI identity,
VBIOS and SPI hashes, exact cold-capture digest declaration, campaign, expiry,
adapter/VRM/firmware and bounded waveform profile. Only plannable typed MAIN
FF/FPF/IFF OTP grammars enter this second-window contract; RIR, SW-IFF and
VBIOS actions have separate evidence routes. Detached author and independent
reviewer Ed25519 approvals use a v3-only domain and the existing pinned
trust-root/keyset grammar. Later held binding checks both signatures, exact
intent hash, full double-pass preimages, card/helper/PCI identities, claimed
DSOV0/CRC `0x55`/idle/D0/link/source-low conditions, freshness, Goldilocks
outcome and discrete waveform bounds without changing signed bytes.

`tools/170hx_cold_intent_v3.py` exposes offline `build`, `inspect`,
`request-approval`, `emit-signing-preimage`, `assemble-approval`, `verify` and
`bind-held`; it never reads private keys or hardware and refuses output-file
overwrite. `verify` reports offline approval consistency, **not** execution
authorization. The underlying cold-capture bytes are not supplied to this
module; its hash is a signed declaration. Held bytes, current time, rollback
floor, prior nonce history and raw waveform bytes are also caller supplied.
An old trace can be paired with a fabricated new session. No result proves
the physical card, electrical waveform, trusted clock, persistent anti-replay
state, programming profile or a safe fuse sequence. Every execution,
eligibility and physical-verdict flag remains false. A kernel-owned trusted
capture and electrically qualified per-plane executor are still missing.

## 70. 2026-12-10 ffcalc RECONFIG plan compatibility correction

The current ffcalc simulator at pinned `30f46ff663fe6d631a70b42d0399926aab06b943`
special-cases Chain-1 blocks 24–28: for each such burn record it re-derives a
per-die justified clear mask from the snapshot's RECONFIG, TPC status,
disable, defective and override readouts. XRAY's generic FF row replay did
not implement that producer-specific eligibility check. It could therefore
report complete physical post-image equality (`B4`) on a syntactically valid
record that ffcalc itself would refuse. A synthetic block-24 plan with no
RECONFIG readout demonstrates the divergence against the pinned native
simulator.

XRAY now retains `B0/B1` preservation and inspect-only physical replay for
such plans, but emits an explicit unsupported-grammar loss and withholds
`B4` for every Chain-1 block-24–28 record, even when a caller supplies a
matching complete post image. It does not infer a 0 mask or accept a copied
record. This is a conservative compatibility boundary, not a proof that a
particular RECONFIG bit cannot be cleared. An independent implementation of
the per-card mask and native differential on complete real readouts remains
needed before the producer grammar can be promoted.

## 71. 2026-12-10 offline volatile SW-IFF A/B byte semantics

`xray_sw_iff_ab_semantics.py` and its CLI read a canonical, byte-closed
`swiff-volatile-ab` package. The `swiff-intent` role is a typed **pre-held
hypothesis** with target IDs and desired words. The existing SW-IFF sandbox
request binds held capture and later readback/restore observations, so the
verifier constructs that request retrospectively after reading the submitted
normal, held, saved, applied, post-transition, restored and post-cold roles.
It requires complete 512-word MAIN and eight-word RIR images, double-pass
equality, declared normal `20c2` → held `2080` → post-cold `20c2` identity,
distinct device epochs, a distinct post-cold power epoch, exact SW-IFF visible
words and modeled restoration. A typed command transcript binds save, apply,
optional transition and restore events to declared raw transport bytes,
timestamps, owner generation and observation hashes. Only the existing
SS0/SS1 sandbox target policy is model-accepted.

`OFFLINE_SEMANTIC_MATCH` means only that retained normalized bytes agree. The
verifier does not authenticate the card, waveform, command transport or
workloads, and it does not prove a feature effect or physical restoration.
Every execution, eligibility and physical-validation flag remains false. See
[the exact normalized schema](project-docs/SW_IFF_AB_SEMANTICS.md). A live
typed SW-IFF transport, real same-die held specimen, genuine cold restore,
feature-specific workloads and independent review remain Phase-11 gates.

## 72. 2026-12-10 binary cold-intent trust boundary

The kernel trust-consumption design chooses a separately signed binary
production profile. Existing v3 JSON signatures cannot authorize a translated
binary. The new `XRAYCIF0` fixed binary-core codec is a **review-only fixture**:
it carries complete MAIN/RIR pre/post images and selected cold, PCI, epoch,
time, policy, waveform and programming-profile digests, with a bounded exact
layout and internal hash checks. It omits typed operation grammar, detached
approval statements, trust root, rollback floor, kernel owner, live captures
and measured electrical evidence. Its source-JSON digest is a declaration
until those source bytes are independently supplied and checked. It is not a
signable or executable production format. The current kernel remains at
`CAPSULE_LOADED` and refuses progress and execute ioctls with `EOPNOTSUPP`.
See [the trust design](project-docs/KERNEL_COLD_INTENT_TRUST_V3.md).

## 73. 2026-12-10 broad recurring source watch

The December 10 refresh ledger's 57 checkout rows now have an explicit
read-only watch: 56 aliases map to 45 unique checkable Git URL/refs and one
historical checkout remains local-only because its remote was unavailable.
The exact pin manifest uses full 40-digit cached origin hashes, validated
against each ledger abbreviation and configured URL; that construction was
not itself a fresh remote observation. A local live recheck at 14:55 UTC
reported 45 current refs, zero changed and zero remote errors. The earlier
nine-priority-ref public manual Actions run on commit `6a38b24` also returned
`NO_CHANGE`. The first manual hosted broad run on exact commit `58c0e5d`
likewise returned `NO_CHANGE` on all 45 refs; scheduled runs and actual
drift/error notifications remain unobserved. See
[the broad watch evidence](research-evidence/all-upstream-tip-watch-2026-12-10.md).
Neither watcher imports a fuse coordinate or establishes physical truth.
Wiki, Discord, nongit pages and later-discovered refs need separate dated
review.

## 74. 2026-12-10 follow-up: source watch, native replay, binary trust and journal

The [138-page CMP Wiki revision watch](research-evidence/cmp-wiki-revision-watch-2026-12-10.md)
adds read-only revision-ID and timestamp checks to the Git-tip watches above.
Its first local query found all 138 pinned revisions current. A later repeat
hit HTTP 403 even for a single page and returned `REMOTE_ERROR`; the checker
stops further probes after such a denial. Neither result discovers new Wiki
pages or verifies a fuse claim. Changed pages still require a dated source diff
and independent reconciliation.
The first [hosted manual run](https://github.com/anoane/170HX-RAY/actions/runs/48581950511)
on public commit `d3f22c6` subsequently returned `NO_CHANGE` for all 138 pages
with zero transport errors. The scheduled trigger and a real drift/error alert
remain unobserved.

A separate [API-search discovery adjunct](research-evidence/cmp-wiki-api-discovery-2026-12-10.md)
received a hosted baseline candidate on exact public commit `41f3347`: 31
namespace-0 title/page-ID pairs, all already in the 138-page inventory. The
other 107 inventory pages were absent from this narrower API query. The 31
pairs are pinned for weekly/manual exact-set comparison. The first
[hosted normal comparison](https://github.com/anoane/170HX-RAY/actions/runs/48591808542)
on commit `3433a88` returned `NO_CHANGE` on all 31, with zero new/missing
hits; the first scheduled run remains unobserved. Neither a matching API set nor a
missing API hit proves the original HTML search or the entire Wiki is complete.

A pinned native ffcalc replay check found a concrete compatibility boundary:
ffcalc rejects a baseline FF row with the IFF bit set, including an all-ones
word. XRAY had previously accepted such an image and could produce a false
empty-plan compatibility verdict. The importer now refuses that baseline.
The [dated local evidence](research-evidence/ffcalc-native-iff-boundary-2026-12-10.md)
contains the source pin and synthetic differential. Its native-source fixture
is skipped in a fresh public checkout lacking the external reference tree;
this is locally verified parity, not a public-CI proof.

A separate pinned ga100-ff-tools comparison closed five producer-shape gaps:
fixed mode/order and consecutive row grammar, raw-only dump admission at `B2`,
the native forbidden device-ID and mode-specific field/PCIe record sets, and
native occupancy refusal for any bit-5 row in 222–487, plus a no-op gate that
requires baseline chain-1 block 7 to exist. The
[dated differential](research-evidence/ga100-ff-tools-mode-raw-2026-12-10.md)
states the exact source pin and synthetic counterexamples. A matching complete
post image can justify physical-row replay `B4`; it does not prove that native
defect-target derivation, a feature effect or a burn is valid.

The [XRAYCIB1 candidate](project-docs/BINARY_COLD_INTENT_V1.md) supersedes
the fixed-core-only representation gap described in §72 **for accepted bounded
v3 inputs**. It embeds the same complete-image core and a typed FF/FPF/IFF
intent, rejects ambiguous NUL strings, and verifies two detached Ed25519
approvals in a new binary-only domain. It is an offline reference, with
caller-supplied root pin/time/epoch floor. There is still no independent
kernel **trust consumer**, immutable trust root, rollback-resistant floor,
card-owned cold/held bytes, or execution authority. A separate
[hardware-inert C parser](project-docs/CIB1_C_PARSER_FOUNDATION.md)
checks exact binary/image shape, canonical source hashing and a bounded
subset of typed FF/FPF/IFF MAIN-image replay. The later §77 work closed the
specific typed storage-result-digest disagreement for all five grammars;
the earlier fully rehashed false-digest C-accept/Python-reject case is now a
reject-by-both regression. Outer v3 proof, identity, validity and policy
semantics are still incomplete in C. The parser does not consume signatures
in the kernel or issue a trust verdict. The separately found whitespace-only
text and inactive IFF-null-marker disagreements have been fixed and
regression-tested; replay success still cannot become authorization.

The [kernel journal foundation](project-docs/KERNEL_JOURNAL_FOUNDATION.md)
adds a fixed 96-byte record/replay grammar, a declared anchor-pair cut matrix
for partial commits and paired rollback, and host/KUnit fault models. It is
not connected to the live OTP module and has no qualified persistent sink or
authenticated anti-rollback anchor. `ATTEMPT_FLUSHED` remains a modeled assertion; no real
command can be admitted on that basis. The module still refuses progress and
execution with `EOPNOTSUPP`, and all unqualified physical operations remain
**NO-GO**.

## 75. 2026-12-10 extended roadmap checkpoint and new offline checks

The [13-phase completion roadmap](project-docs/ROADMAP_COMPLETION_2026-12-10.md)
extends the original ten-phase order with a recurring upstream gate and two
explicit windows: one reversible SW-IFF A/B qualification, then a separate
conditional permanent-convergence window. Ordered acceptance gates do not
prevent offline development of later components; they prevent software tests
from being relabeled as physical proof. A normal Level-3 complete dump,
first measured Goldilocks, held capture, one typed SW-IFF hypothesis and
restore, genuine cold recapture/rebase, preapproved second-window intent,
fresh held attestation, typed operation only if qualified and post-cold
validation remain the intended sequence, not a completed route.

Phase-1 decoder hardening snapshots mutable bytes-like inputs before parse
and re-emission, validates PCI slot bounds, rejects contradictory masked
conditions and preserves exact unknown GA100DMP tag identity in JSON. The
[adversarial parser evidence](research-evidence/ga100-binary-parser-adversarial-2026-12-10.md)
uses synthetic edge cases. A separate
[ga100-ff-tools declaration replay](research-evidence/ga100-ff-tools-declared-fields-2026-12-10.md)
checks declared SM/HBM/NVLink targets, unchanged fields, bit deltas and pinned
PCIe literals against complete baseline/post images. Semantic replay and
exact native hex spelling are reported separately. Neither check proves
the physical correctness of a declared target or an unlock effect. The
correction author's original signed DMP/PLN/public-key pair is still missing.

The [raw glitch evidence checker](project-docs/GLITCH_RAW_BINDING.md)
rehashes retained public-format adapter reply bytes and independently
reparses them, then checks a normalized ADC CSV's hash, uniform time grid
and statistics. It does not authenticate a native oscilloscope export,
measurement source, board, electrical source-low state or a real pulse.
The [volatile A/B checker](project-docs/SW_IFF_AB_SEMANTICS.md) likewise
validates retained normalized images and declared command bytes only. No
live SW-IFF effect, workload pass or physical restore is inferred from it.

The immediate unresolved software gates are full native producer parity,
complete C/Python typed-plan parity, a trusted kernel verifier and durable
device-owned journal, measured live adapters with electrical interlocks,
typed plane-specific transport, automatic cold-rebased routes, actual
full-range/per-SM/media/MIG/ECC/NVLink runners and an integrated live UX.
Physical acceptance additionally needs same-die held `2080` and converted
`20b5` specimens, measured programming/glitch waveforms, controlled power
loss and recovery, cold persistence, isolated feature effects and independent
reproduction. Volatile and OTP execution remain **NO-GO** for the staged
workflow; the live kernel execution ioctls continue to refuse.

## 76. 2026-12-10 repeated source watch and Phase-1 native-plan cross-checks

The [second Phase-0 source check](research-evidence/upstream-watch-repeat-2026-12-10.md)
again found all 45 pinned Git refs and all nine priority refs unchanged.
The CMP Wiki revision and search APIs returned HTTP 403; neither call
verified the 138-page inventory or 31-hit discovery baseline. Four rendered
priority-page permanent links matched their pinned revisions, a bounded
four-page observation only. Source recency and source agreement do not
promote a fuse coordinate or write policy.

The [GA100PLN condition check](research-evidence/ga100pln-cond-snapshot-2026-12-10.md)
now compares each signed plan masked `COND` predicate against both retained
GA100DMP `REGB` and `REGA` snapshots. A missing register is `NOT_CAPTURED`,
never zero; each observed value is historical and cannot attest a later held
window. The plan's row-range plane label is marked unverified because its
producer convention is not an authoritative physical-plane descriptor.
The original correction-author signed DMP/PLN/public-key pair is still
absent, so this is synthetic signed-artifact coverage rather than native-byte
parity with an original specimen.

The [pinned ffcalc target differential](research-evidence/ffcalc-declared-target-replay-2026-12-10.md)
adds 36 producer-defined target positions and independent decoded-value
checks. It distinguishes a pending unchanged target from a target contradicted
by a changed record, refuses non-opt-in collateral changes and a newly
inconsistent four-word FBP-disable geometry, and marks unknown or irrelevant
field attributions as losses. Fixed-seed 240-case one-record and 300-case
two-record native simulator differentials found no acceptance disagreement.
The field-list
overlap check is deliberately one-way; completeness against the native
generator is reported false. These software tests neither validate GA100
electrical programming nor prove an unlocked feature or undamaged silicon.

## 77. 2026-12-10 scoped C/Python typed-result parity and its trust boundary

The hardware-inert [XRAYCIB1 C parser](project-docs/CIB1_C_PARSER_FOUNDATION.md)
independently reconstructs the typed storage-result SHA-256 after bounded
MAIN-image replay for FF append, FPF columns, IFF prefix, IFF retarget and
IFF empty initialization. The summary flag is
`storage_result_digest_verified`, deliberately narrower than a full v3
document verdict. The parser is unlinked from the OTP module and does not
authorize any physical operation.

An independent [differential review](research-evidence/cib1-five-kind-result-digest-parity-2026-12-10.md)
found no C-accept/Python-reject result across 924 fully rehashed mutations
inside those five typed transactions, plus 745 generated IFF layouts and
Unicode/control-string vectors. This finite corpus supports the *scoped*
serializer and replay claim only. A fully rehashed document with an empty
`proofs.storage_policy_sha256` passed the C structural/typed-result check at
this historical checkpoint while the Python full validator rejected it. The
later outer-v3 pass in §80 closes that specific gap, while complete proof,
identity and timestamp parity remain unestablished. Therefore no C parser result is a
trusted identity, two-person approval, live eligibility or write command.
Full-v3 parity, independent wire review and a production trust boundary
remain Phase-2 gates.

## 78. 2026-12-10 journal replay context and cold-pause correction

The [hardware-inert journal regression](research-evidence/journal-replay-fresh-pending-cold-2026-12-10.md)
closed a model false recovery: a failed `accept()` could leave `invalid=true`,
after which an empty replay with a zero declared floor overwrote that flag
and reported `NO_RECORD`. Replay now requires a fresh initialized context;
calling it on a dirty or failed one poisons and refuses. An independent
review also found an exact CRC-correct sequence-zero record that a zeroed
context had accepted, and an initialized context that reported `NO_RECORD`
without a storage lookup. Initialization guards and an `UNCHECKED` state
close those model gaps. A valid
`PENDING_COLD` journal prefix receives a distinct read-only classification
matching the Python cold-rebase model, while an ambiguous incomplete setup
prefix remains poison. Neither classification permits a same-session command
or automatically advances the next epoch.

The anchor-pair matrix now covers exact prefixes through `COMPLETE` and
one-sided partial commits through `PENDING_COLD`; the modeled final event
does not prove an actual cold-power-cycle witness.

Host ASan/UBSan tests and ARM64 kernel-object compile pass for these model
changes. No real persistent journal, rollback-resistant anchor, measured
power-loss behavior, PCI ownership or OTP transport was added; Phase 3 and
the physical gates remain open.

## 79. 2026-12-10 pinned ffcalc/console FF-plus-column intersection

The [synthetic producer differential](research-evidence/ffcalc-console-native-bundle-2026-12-10.md)
compares a pinned native ffcalc generator output with a separately constructed
console typed plan against the same complete 512-row baseline and post image.
The ffcalc output has one conventional NVLink-named FF record and six ordered
DP-control, ECC and remapper column entries. Its simulator reports no errors,
while four PCIe targets remain pending and are reported as such. Console
typed replay requires the selected adjacent RCHK columns. A missing RIR
capture remains a named collision-gate loss even when the complete physical
post image reaches `B4`.

This established a bounded FF-plus-FPF *format* intersection at that
checkpoint, before the later native-to-native result in §82. A shared
label or bit pattern does not prove a feature effect. No NVLink, FP64, ECC,
remapper, PCIe, silicon-health or irreversible-write claim is promoted.

## 80. 2026-12-10 reproducible outer-v3 C/Python differential

The [retained outer-v3 corpus](research-evidence/cib1-outer-v3-adversarial-parity-2026-12-10.md)
rebuilds the source, core and payload digests for every synthetic mutation
and compares the unlinked C parser with Python's v3 binary decoder. It
contains 737 outer single-leaf or immediate-key changes, 179 nested-key
deletions and 31 list or cross-field changes for each of five typed transaction
kinds. Both implementations rejected 3,625 and accepted 1,110 across 4,735
mutations, with zero acceptance disagreements. Thirty fractional timestamp
cases also agree, as do 60 explicit-seconds grammar cases across the five
kinds and a separate 700-case microsecond chronology sweep. A 1,134-case
created-timestamp grammar sweep found zero false C accepts but 396
Python-accepted/C-rejected spellings on CPython 3.15 at this checkpoint.
Section 84 records the later cross-version parity correction. The standing
tests make both observations reproducible with their respective revisions.

The bounded result corrects the earlier 313 C-accept/Python-reject cases in
the first 737 mutations. It is not complete semantic parity across all
accepted timestamp spellings, all typed storage-plane combinations, signed
approvals, real captures or a live trust boundary. The parser is still
unlinked from the OTP module; a digest or parse success remains neither
execution authorization nor physical validation.

## 81. 2026-12-10 candidate-route component inventory gate

The [offline route regression](research-evidence/route-component-inventory-gate-2026-12-10.md)
found that a missing `profile_id` in a multi-epoch route could be silently
discarded before feature-stage aggregation. Another included profile could
then supply the same HBM/SM/PCIe floors and make the incomplete route appear
passed. The frontend now rejects duplicate profile or route IDs and stale embedded
component metadata, and names absent referenced profiles as route blockers.
The card, profile and route summaries are recomputed from the same inventory.

This is a report-integrity correction only. It does not derive a permanent
payload, accept a cold rebase, or promote any feature to execution-eligible.

## 82. 2026-12-10 pinned ffcalc/console native-to-native FF-plus-FPF intersection

The [standing two-generator differential](research-evidence/ffcalc-console-two-native-generators-2026-12-10.md)
calls pinned ffcalc `plan/simulate` and console `Snapshot.validate/make_plan`
on the same complete synthetic post-ECO 512-row baseline. Both independently
emit the same one FF record and six ordered DP-control, ECC and remapper
columns. XRAY's distinct importers replay both to the identical full post
image at `B4`; neither is execution-eligible. This is stronger than the
earlier ffcalc-native/console-constructed fixture in §79.

Four ffcalc PCIe targets remain pending. The zero RIR words and option
readouts are synthetic, so no real collision, feature effect, silicon health,
electrical programming or cold persistence is established. The result
narrows a format gap only and does not authorize a live operation.

## 83. 2026-12-10 second pinned native-generator PCIe intersection

The [synthetic native PCIe differential](research-evidence/phase1-native-pcie-intersection-2026-12-10.md)
runs the pinned ffcalc and console generators independently from exact-commit
archives. ffcalc's selected bit-9/Gen4/boot subset and the console's `pcie`
selection each emit three FF records at rows 241–243, replaying to the same
complete synthetic `B4` post image. ffcalc leaves adjacent bit 1 pending.
Adding bit 1 changes row 241 from block-39 `0x0002` to `0x0000`; XRAY refuses
to match that broader plan to the console image. This is a concrete policy
divergence, not proof either producer's PCIe recipe is complete on a card.

The fixture has synthetic RIR and derived readouts. It establishes no Gen4
training, cold persistence, electrical safety or write authority. The
correction-author binary/key pair and live per-die readouts remain open.

## 84. 2026-12-10 Python 3.9/3.15 timestamp parity and host-only approval binding

The [cross-version timestamp differential](research-evidence/cib1-timestamp-cross-version-2026-12-10.md)
now checks the same 1,134 fully rehashed synthetic cold-intent timestamps
against the unlinked C parser on real Python 3.9 and 3.15 runtimes. Both
produce 486 accept-both, 648 reject-both and zero acceptance mismatches.
The shared Python parser normalizes the C-supported basic and ISO-week dates,
explicit-hour/minute/second syntax and fractional timezone seconds so a
runtime upgrade cannot silently change this bounded intersection. It also
rejects fractional hour/minute forms that Python 3.9 alone previously
accepted. The C parser independently checks exact UTC instants and ISO-week
arithmetic. Other timestamp spellings and the full v3 semantic grammar remain
open; this is a finite corpus, not proof of complete parity.

A separate [host-only approval-binding audit](research-evidence/cib1-host-approval-binding-2026-12-10.md)
checks exact detached approval bytes and two distinct Ed25519 signatures for
FF, FPF and three IFF synthetic types. It uses caller-supplied policy, key,
time and epoch facts, does not independently parse the trust root/keyset or
the CIB1 document, and is forbidden from linking into the live OTP module.
Nine focused tests and malformed-length sanitizer probes pass. An independent
review found and fixed a missing not-before check: a signed future-validity
intent now fails in both Python and the host-only C model. It reports
no execution authorization. Production root provisioning, trusted time,
rollback state, card-owned capture and kernel trust consumption remain open.

## 85. 2026-12-10 third pinned native-generator intersection: HBM

The [synthetic native HBM differential](research-evidence/phase1-native-hbm-intersection-2026-12-10.md)
runs exact-commit ffcalc and console generators independently on one full
512-word post-ECO baseline. Each emits the same four FF records, changing
blocks 5, 6, 19 and 20 at rows 241–244, and each XRAY importer reaches the
same complete `B4` post image. ffcalc's selected FBIO, FBPA, FBP and ROP/L2
targets match replay, while four unrelated declared PCIe targets remain
pending. Both imported plans remain execution-ineligible.

The older user-supplied CMPGlitch generator omits ROP/L2 from its target
table. It reports `verified=true` for a narrower three-record result that
leaves block 20 unchanged and uses earlier blank holes. This is a concrete
source-policy mismatch, not a third same-target HBM intersection. The
zero-defect synthetic input leads ffcalc to print 96 GiB, but provides no
evidence that any physical CMP card has the necessary populated, healthy HBM
geometry or a viable 96-GiB configuration. A real ceiling requires same-die
defect/disable, RIR, firmware and full-range memory evidence; no burn is
authorized by this differential.

## 86. 2026-12-10 five-kind CIB1 plane-metadata and relational correction

The [bounded, fully rehashed differential](research-evidence/phase2-cib1-plane-outer-pairwise-2026-12-10.md)
found a concrete C/Python disagreement: the unlinked C parser previously
accepted altered `planes.main/rir.encoding` or `word_count` metadata while
the Python decoder rejected it. Fifteen nonempty combinations across five
typed transaction kinds yielded 75 Python-rejected/C-accepted artifacts.
The C parser now checks `u32le`, MAIN count 512 and RIR count 8; all 75 reject
in both implementations. A separate 100-case relational corpus agrees in
both models, including 35 accepted products byte-identical to fresh native
Python encoder output. These fixtures use synthetic complete images and do
not establish full v3 parity, signer trust, device identity, physical effect
or execution authority. The parser remains unlinked from the OTP module.

## 87. 2026-12-10 fake PCI owner model: raw memory-decode invariant

The [hardware-inert model audit](research-evidence/otp-model-pci-mse-audit-2026-12-10.md)
found that an owner-policy mask omitting raw PCI COMMAND Memory Space Enable
(`0x2`) could pass revalidation after the raw bit cleared if a separately
derived `memory_decode=true` flag were stale. Initialization now requires
MSE in both the mask and expected value and checks that the initial raw
command word matches. The prior model fails the new negative regression;
the corrected model passes host sanitizer tests. This fixes an offline
invariant only. The optional contract still owns no PCI function, maps no
BAR and returns `EOPNOTSUPP` for progress and execution. Fresh config reads,
real device ownership, persistent journal and electrical qualification
remain open.

## 88. 2026-12-10 host-only trust root/keyset parser

The [bounded host trust-document audit](research-evidence/phase2-host-trust-doc-parser-2026-12-10.md)
adds a separate C parser for a strict canonical root/keyset subset. It
checks a caller-pinned root hash, root/keyset digest binding, exact policy,
SPKI-derived key IDs, epochs, validity and revocation timing, then returns
copied facts without an authority bit. Nine focused tests pass, including
full-position root and keyset mutation sweeps. It
conservatively refuses some Python-valid encodings and keysets, including
duplicate principals across keys. A later host-only composition connects
this parser with the CIB1 and two-role approval models, while the OTP
contract remains unlinked. Root provisioning, trusted time, persistent
rollback state, device-owned captures
and production kernel consumption are still absent; no irreversible action
becomes eligible.

## 89. 2026-12-10 fourth pinned native-generator intersection: one TPC

The [synthetic native SM differential](research-evidence/phase1-native-sm-intersection-2026-12-10.md)
runs exact-commit ffcalc and console generators on a complete 512-word
baseline with one FF-disabled TPC and synthetic zero hard-defect masks. Both
produce the same chain-1/block-11 change at row 241 and replay to the same
`B4` post image. ffcalc's selected TPC target matches, while unrelated PCIe
declarations remain pending and both imports are execution-ineligible.
ffcalc prints `sm_count=128` for the synthetic result but also reports
`reconfig.read=false` and no observed `sm_now`. A real core ceiling and
functional count require complete same-die defect/disable/RECONFIG state,
driver/firmware interpretation and per-SM-ID stress. This format agreement
does not authorize a TPC fuse write or establish 128 working SMs.

## 90. 2026-12-10 GA100DMP duplicated PCI identity consistency

The [synthetic regression](research-evidence/ga100dmp-pci-internal-consistency-2026-12-10.md)
found that a fully rehashed native dump could retain contradictory sysfs
identity fields and PCI configuration bytes, then pass DMP-to-PLN binding.
The importer now requires its six vendor, device, subsystem vendor, subsystem
device, revision and class values to agree with the 256-byte type-0 config
image. Matching copies are only internal consistency: both can be changed
and rehashed by the producer. This does not authenticate a die, prove a
current held state or authorize a plan.

## 91. 2026-12-10 trust-key SPKI and byte-position audit

The [host-only sweep](research-evidence/phase2-trust-spki-byte-sweep-2026-12-10.md)
found an untyped Python `UnsupportedAlgorithm` exception for a malformed
Ed25519 SPKI OID. The key loader now returns a typed `NativePlanError`.
Full-position single-byte mutations of the canonical keyset and root,
with selected replacement bytes and recomputed enclosing digests, produced
zero C acceptances of Python-rejected cases in the observed corpus. These
finite tests do not establish full grammar parity or a trusted signing root.

## 92. 2026-12-10 exact-kernel trust API boundary

The [Linux 6.12 source audit](research-evidence/phase2-linux-kernel-trust-api-audit-2026-12-10.md)
confirms the generic kernel `crypto_sig` interface, but the upstream
configuration/object list does not establish an Ed25519 provider. The
actual Debian configuration and any downstream provider need exact-build
tests before use. The current module has no pinned noncaller-controlled
root, trusted cross-boot time, durable rollback anchor or persistent
journal. Its sealed-byte admission can reach only `CAPSULE_LOADED`; progress
remains `EOPNOTSUPP`. A host-only approval result cannot be promoted to
kernel trust or irreversible eligibility.

## 93. 2026-12-10 host-only integrated CIB1 admission

The [offline composition](research-evidence/phase2-host-integrated-admission-2026-12-10.md)
connects the structural CIB1 parser, strict root/keyset parser and two-role
detached Ed25519 approval verifier in one host-only call. Policy, campaign,
transaction kind, epoch, validity and source expectations are derived from
the same parsed binary; signer keys and roles come from the parsed keyset.
Ten focused C/Python tests include changed-and-freshly-approved fields and
old-approval refusal. A standalone ASan/UBSan harness passes across five
typed kinds. The intermediate policy flag is named `policy_document_match`
because it is set before signature verification. The result always reports
`execution_authorized=false` and cannot link into the OTP module.

The root pin, clock, previously seen epoch, cryptographic callbacks and
input buffers are still caller supplied. The trust parser does not verify
`previous_keyset_sha256` against a retained prior digest. This composition
is a bounded acceptance test, not a production trust snapshot, held-card
attestation, physical validation or permission to write a fuse.

## 94. 2026-12-10 three native global-NVLink FF generators

The [pinned synthetic differential](research-evidence/phase1-native-three-way-global-nvlink-2026-12-10.md)
runs ffcalc, portz3r0 console and ga100-ff-tools native generators against a
complete 512-word baseline. All three request the same C1/B23 global
`OPT_NVLINK_DISABLE` change, append `0x002805C1` at row 241 and replay to the
same MAIN post-image digest. This establishes one representable **global** FF
plan intersection only. ffcalc and ga100-ff-tools omit RIR, all source
defects in this fixture are synthetic, and the separate 12-bit per-link
disable map is unknown. A global fuse clear neither trains a link nor proves
the CMP board has the required routing, power, clock and bridge. The plans
remain execution-ineligible; no per-link coordinate is promoted.

## 95. 2026-12-10 keyset rotation continuity remains host-only

The [rotation regression](research-evidence/phase2-trust-rotation-host-gate-2026-12-10.md)
shows that Python can accept a new root-pinned epoch-4 keyset even when its
`previous_keyset_sha256` does not match the retained epoch-3 digest. A new
separate C host model refuses that mismatch and allows only an unchanged
same-epoch keyset or a one-step epoch advance with an exact backlink. The
one-step rule is a conservative XRAY policy choice. The prior snapshot and
root pin are still caller supplied; there is no authenticated durable
high-water mark, kernel trust consumption or OTP linkage. The result always
has `execution_authorized=false`.

## 96. 2026-12-10 fake PCI owner COMMAND width

The [hardware-inert model test](research-evidence/phase3-pci-command-width-host-model-2026-12-10.md)
reproduced a false acceptance of a bit above the 16-bit PCI COMMAND register.
The initializer now refuses high bits in its mask, target or captured word,
and the before/after fake-command revalidation poisons on an observed high
bit. The real kernel owner, fresh config read, persistent journal and
electrical command boundary remain absent; `EOPNOTSUPP` and Phase-3 NO-GO
remain in force.

## 97. 2026-12-10 user BAR1 and ECC negative field notes

Two newly supplied text files are [indexed with exact byte hashes and
limits](research-evidence/user-bar1-ecc-field-notes-2026-12-10.md). The BAR1
note's filename says 128 MB but its text proposes a 128-GiB aperture after
A100 VBIOS flashing. CiMP `ac5d30e` checks a 128-GiB host PCI window and
Physical Resizable BAR before its flash command; a pass does not reserve a
future BAR assignment. Community reports include smaller BAR1 boot cases,
so 128 GiB is a board/image-dependent preflight target, not a universal
diagnosis. The note's full-word PCI COMMAND write and InfoROM patch are
state-changing proposals, not passive confirmation of the reported failure.
CiMP `ac5d30e` also calls every `20b5` BAR1 below 100 GiB “recovery” and
every one at or above 100 GiB “active” in its remote UI probe. Reported
deliberately reduced BAR1 use contradicts that threshold as a universal
firmware-state test; collect actual allocation and driver/firmware status
separately. This is a software classifier observation, not a new BAR fuse.

The ECC note reports one converted die with `(1,1)` ECC data/control grade,
previous runtime ECC, twelve concurrent OTP writes and subsequent booter
error `0x57` when the ECC runtime recipe was applied. A runtime-write
bisection cannot isolate which of the twelve irreversible changes caused the
failure. Its “no undo bit exists” claim is not an exhaustive physical map.
CiMP now refuses row-remapper writes on the `(1,1)` grade and requires ECC
bit 28 on both rows or in the same plan. This is a conservative caution,
not evidence that burning ECC first is safe, sufficient or portable. XRAY
retains ECC and remapper columns as review-only/NO-GO until full same-die
pre/post/cold, journal, InfoROM, booter and injection/counter evidence exists.
Neither supplied note had original Discord metadata or raw captures.

## 98. 2026-12-10 native media, identity, NVLink and parser-parity follow-up

The December 10 phase-one tests retain exact native producer outputs in
public-safe, SHA-256-pinned synthetic fixtures. A fresh public clone can
replay each fixture against a complete 512-word MAIN post image; when pinned
upstream checkouts are available, separate tests regenerate native output
and compare every field after normalizing only ffcalc's transient input
pathname. These tests are neither card captures nor execution plans:

| Field family | Exact synthetic format result | Confidence and limit |
|---|---|---|
| Global NVLink `C1/B23` | Pinned ffcalc, console and ga100-ff-tools emit the same one-row FF post image; see [native three-way evidence](research-evidence/phase1-native-three-way-global-nvlink-2026-12-10.md) | 99% for this pinned synthetic byte result; 0% for per-link mapping or link training from these bytes alone |
| MIG/SYS_PIPE | Pinned ffcalc and console emit the same one-record SYS_PIPE post image; see [media/MIG evidence](research-evidence/phase1-native-media-mig-intersections-2026-12-10.md) | 99% pinned synthetic replay; 0% physical MIG lifecycle from this fixture |
| NVDEC and NVJPG/OFA pair | Both pinned generators match one NVDEC record and a two-record paired media post image | 99% pinned synthetic replay; 0% individual NVJPG versus OFA bit attribution or workload proof from this fixture |
| A100 identity A/B | Both generators agree on an explicitly selected `20b5/20b5` legacy pair; ffcalc default `20b5/20f5` and A-only `20b5/20c2` are distinct full images; see [identity evidence](research-evidence/phase1-native-identity-route-divergence-2026-12-10.md) | 99% pinned synthetic route distinction; 0% electrical identity-conversion authorization |

The ffcalc media target gate only requires that named status keys exist. It
does not validate their values against physical defects. Even if
`STATUS=OPT_DISABLE`, an all-ones disable mask makes that equality true for
every possible defect mask. The source's zero-defect inference is therefore
unsound for those inputs. The console's individual NVJPG/OFA labels also do
not resolve ffcalc's explicitly unordered pair.

A separate [host-only C/Python parity differential](research-evidence/phase2-cib1-outer-scalar-edge-parity-2026-12-10.md)
fully rehashed 1,995 selected outer numeric/Unicode mutations across all
five typed XRAYCIB1 transaction kinds. Verdicts agreed on every case: 1,190
accept/accept and 805 reject/reject. Confidence is 99% in that finite test
result and **not** in complete v3 semantic parity, kernel trust or physical
authority. Every phase 0–12 acceptance gate remains open; the count is
thirteen because numbering starts at zero.

## 99. 2026-12-10 Phase-1 source provenance and per-link boundary

The current public console source proposes chain-1 bits **380–391** as a
read-only guard for the 12-bit `OPT_PERLINK_DISABLE` register. The
[per-link source audit](research-evidence/phase1-nvlink-perlink-source-candidate-2026-12-10.md)
dates this mapping to a November 30 console commit. It is a **35%-confidence
physical candidate**, not a verified descriptor or an execution target. Four
retained card captures agree only at zero FF bits versus zero register bits;
that cannot distinguish a real mapping from an unrelated zero-valued gap.
Current ffcalc has no per-link target, and scrameta refuses bit 380 as
unmapped. Earlier statements in this runbook that the physical FF location
is “unknown” retain their historical meaning: no location is physically
validated. They should not be read as saying no public source proposes a
candidate. Global three-bit group-disable planning remains separate from
per-link option/control/status and board clock, routing and training.
XRAY's field catalog and zero-operation per-link review profile now expose
that exact source-proposed tuple at 35% candidate confidence while preserving
`coordinate=None`, 0% validated physical-coordinate confidence, and no
planning or execution authority. No per-link write is generated.
A [pinned source-native synthetic guard test](research-evidence/phase1-native-perlink-guard-2026-12-10.md)
confirms that the console decodes nonzero `0x12a` when C1/B23 and B24 both
exist. It also confirms the console's `blocks.get(..., 0)` turns a missing
B24 into zero for its guard, while XRAY retains an unknown nested candidate
and a null top-level field. This is a source-policy difference, not a
same-die physical mapping proof.

The [bounded original-artifact search](research-evidence/phase1-ga100dmp-original-source-gap-2026-12-10.md)
found no correction-author GA100DMP/GA100PLN/public-key pair or original
`ga100_dump.py` collector in the examined public tree, history, attachment
cache and targeted archives. Historical `IDV1` is structurally parsed but its
exact digest formula remains unverified; deriving it from `IDV2` would be a
guess. This missing source pair is an explicit Phase-1 dependency.

The separate [zero-skip native provenance gate](research-evidence/phase1-native-zero-skip-provenance-gate-2026-12-10.md)
distinguishes source-native generator results from portable retained-output
replay. A fresh public clone may pass the latter while correctly failing the
former when exact pinned upstream checkouts are absent. A passing source
provenance gate still says nothing about a live fuse effect or a safe pulse.

## 100. 2026-12-10 native speed, DP, ECC and remapper policy boundary

Pinned ffcalc `30f46ff` and console `5575e2d` independently generate the
same two synthetic conventional FF rate-select records and two redundant
bit-27 DP-control column deltas. The complete 512-word posts match in the
[speed/DP differential](research-evidence/phase1-native-speed-dp-intersection-2026-12-10.md).
The result is 99% certain as a pinned synthetic byte comparison. Individual
rate-selector ordering, FP64 instruction throughput, tensor performance,
real-card defects and electrically safe writes are **not** established by
that result.

The [ECC policy differential](research-evidence/phase1-native-ecc-policy-divergence-2026-12-10.md)
uses four complete synthetic baselines. Both native generators emit rows 6/7
bit 28 plus 48/49 bit 5 for grade `(0,0)` and refuse an ECC bundle on `(1,1)`
or a mixed redundant pair. ffcalc nevertheless accepts **remapper-only**
rows 48/49 bit 5 on `(1,1)`; the console couples ECC and remapper, while
CiMP `ac5d30e` reports a one-die failure in that grade. This policy
divergence is 99% certain for the pinned synthetic code paths, not proof of
which fuse caused the reported booter failure. A conservative refusal of
`(1,1)` remapper-only is judged 90% appropriate pending isolated evidence.
No ECC correction, row-remapping function, cold persistence or safe sequence
has been physically validated. All selected column writes remain NO-GO.

## 101. 2026-12-10 shadow-only dump provenance correction

The [source-native negative test](research-evidence/phase1-shadow-only-provenance-boundary-2026-12-10.md)
runs two byte-identical pinned FF-dump producers and confirms that their
`shadow_only` branch omits physical `rows`, `blank_rows`, `read_errors`,
`chains` and `inferred_ff_options`. XRAY previously could award `B2/B3`
physical-image credit to a rowless shadow dump or to a contradictory document
that called itself shadow-only while carrying fabricated raw rows. The
importer now keeps a genuine rowless shadow dump at `B1`, refuses any of those
raw/decoded members in shadow-only mode and names the missing physical image
as a projection loss. An all-timeout raw-row vector may retain `B2` as an
unknown-row image but cannot claim decoded `B3` or a blank append target.
The five focused regression tests also preserve duplicate-JSON-key refusal
and a shifted IFF boundary guard. This is 99% certain for the pinned producer
branches and synthetic importer cases; no real-card provenance or write
authority follows.

## 102. 2026-12-10 normalized decoded-chain alias correction

The [before/after importer regression](research-evidence/phase1-logical-chain-alias-2026-12-10.md)
found a second false decoded-state equivalence: distinct JSON keys such as
`"0x1"` and `"1"` can denote the same logical chain, and `"0x7"` and `"7"`
the same block. XRAY previously normalized and assigned them into one
dictionary, allowing the last claim to overwrite a contradictory first
claim and earn `B3`. It now refuses duplicate **normalized** chains and
blocks before replay. Canonical single-key input still round-trips. The
pre-fix false acceptance and corrected synthetic refusal are directly
reproduced; neither is evidence of an upstream producer emitting aliases or
of a physical fuse effect.

## 103. 2026-12-10 bounded recurring upstream poll

The [21:51 UTC Phase-0 watch](research-evidence/phase0-upstream-watch-2026-12-10-2151.md)
retains raw JSON for all nine priority and 45 broad Git refs: no changed or
failed Git query was observed. CiMP `main` remained at `ac5d30e`. The Wiki
revision API returned HTTP 403 for all 138 pinned pages and the discovery
API remained inaccessible, so the Wiki set was **not verified** in this
pass. Four rendered priority pages matched their pinned Permanent-link
revisions, a bounded fallback that says nothing about the other 134 pages or
new pages. This repeats a software source check only; it cannot close the
recurring Phase-0 acceptance gate or any hardware stage.

## 104. 2026-12-10 Python/C UTC-epoch admission parity

The [bounded fully rehashed differential](research-evidence/phase2-cib1-utc-epoch-parity-2026-12-10.md)
reproduced a Phase-2 disagreement: the unlinked C `XRAYCIB1` parser rejected
UTC instants before 1970, while Python v3 accepted an otherwise valid
pre-epoch creation/capture. An ISO-8601 local timestamp written in 1970 with
`+01:00` but resolving to UTC 1969 had the same problem. Python v3 now
checks the actual UTC instants after required object-shape validation;
pre-epoch creation, capture and validity sources are refused before binary
projection. The two validity bounds must resolve to whole UTC seconds;
creation and capture retain representable fractional microseconds. Exact-epoch
and post-epoch controls remain accepted. This is 100% certain for the bounded
synthetic verdict difference and corrected cases, not full v3/C
parity. Trusted time, kernel root/rollback, real cold bytes and execution
authority remain absent; Phase 2 stays open.

## 105. 2026-12-10 pinned inferred-option claim boundary

The [source-native comparison](research-evidence/phase1-inferred-option-claim-boundary-2026-12-10.md)
finds the same 18-field `FF_OPTIONS` table in two byte-identical public
`ff_dump.py` copies. XRAY previously awarded `B3` when raw rows and decoded
chains agreed even if `inferred_ff_options` contradicted replay. Recognized
claims now require independent replay agreement; an unknown name retains the
`B2` raw image but withholds `B3`. A separate shape flag makes clear that
`B3` can validate a partial claim container without proving the exact native
18-field output shape. The pinned source test is the seventeenth member of
the zero-skip provenance gate. These are producer-format results, with 0%
physical field-map or burn authority.

## 106. 2026-12-10 host-only continuity composition

The [continuous-admission regression](research-evidence/phase2-host-continuity-composition-2026-12-10.md)
adds a distinct host C entry point that checks a caller-supplied retained
keyset snapshot before the existing CIB1 policy and two-role approval checks.
Wrong backlinks, missing prior state, skipped epochs, same-epoch replacement
and rollback are rejected in the bounded tests. The original diagnostic API
remains separate. The retained snapshot, root, time and epoch floor are still
caller supplied; no kernel-held trust or authority follows. Both host paths
remain unlinked from OTP and return `execution_authorized=false`.

## 107. 2026-12-10 fake-owner policy/device-generation binding

The [hardware-inert model regression](research-evidence/phase3-policy-device-generation-binding-2026-12-10.md)
found that a policy generation or device epoch could differ from the expected
device while two fake device snapshots agreed. The model now refuses this at
initialization and revalidates it before and after the fake command boundary.
Uncertainty poisons the model without retry. Linux host ASan/UBSan tests pass;
KUnit objects compiled against the tested Debian headers but module linkage
was unavailable because assertion symbols were not exported. The live
executor still returns `EOPNOTSUPP`; real PCI ownership, persistent poison
and electrical qualification are absent.

## 108. 2026-12-10 report-side SM parent closure and invariants

The [bounded before/after study](research-evidence/phase6-sm-pes-parent-closure-2026-12-10.md)
showed that the legacy report could call a GPC/TPC-only 128-SM count complete
while PES parents were unread. It now withholds aggregate and per-GPC ceilings
until complete GPC/PES/TPC witnesses close. If only RECONFIG is missing, a
valid defect ceiling remains visible while the policy count stays null.
Malformed successful readings become unavailable instead of aborting the
report. The normalized oracle now flags defect bits absent from effective
status, in addition to the prior defect/disable subset checks. Any such
contradiction marks the report inconsistent and blocks the candidate planner.
Four retained complete specimens still calculate 112, 124, 124 and 126 SMs.
Those numbers are topology ceilings; per-SM health and post-VBIOS policy
remain unverified, and no physical unlock is authorized.

## 109. 2026-12-12 public source refresh and SM health limits

The [dated refresh](research-evidence/upstream-refresh-2026-12-12.md) checked
the 45 pinned public Git references, two additional branches and one
unavailable historical repository. Forty-one pinned references were unchanged
and four advanced. CiMP's new commit adds a CUDA SM arithmetic diagnostic and
changes its hunt interface, while its firmware and fuse-writer Git trees are
unchanged. This update supplies no new physical fuse sequence or native A100
baseline. The pinned Console burnt-result `ABORT` branch stops its queue and
campaign. The pinned ffcalc SW-IFF bench attempt reported no observed effect
and did not perform a later SENSE, so reversible functional behavior remains
unresolved. These two source-level corrections supersede earlier imprecise
wording without relaxing any execution gate.

SM health claims require both a scheduling coverage observation and a
result-checking arithmetic workload over the SM IDs currently visible through
CUDA. Sparse numeric SM IDs are permitted by the PTX specification. A dense
`[0,N)` expectation can therefore produce a false failure. A pass on visible
SMs does not test hidden or disabled units, intermittent faults at other
clocks or temperatures, or the topology ceiling. The two reviewed tehroot
gists have no declared license, so XRAY's optional wrapper uses externally
supplied local copies and records their exact hashes.
The arithmetic checker's pinned revision had live GA100 validation for FP32
and F16 MMA only. Its six other suites remain experimental at that revision.

A fresh check of the substantive 18–20 November Allspark guide found proposed
answers that should be cited as hypotheses. It links one named Gen4 disable
bit to `PCIE_MAGIC_BITS_D`, calls DEVIDB an SR-IOV/vGPU identity and separates
SS1 from DP. It still supplies no native chain-2-block-81 image, whole
`MAGIC_D` explanation or isolated native ECC/DP/IFF comparison. Its generic
“undo bit” label is inaccurate for ECC bit 28, which pinned ffcalc identifies
as the data bit adjacent to control bit 29. Its two 96-GiB passages disagree
with each other. Later ffcalc and CiMP documents also disagree with its
DEVIDB ordering preference. Its universal pre-write `0xffffffff` MAIN-row
rule is not reconciled with its later FF example that requires a blank
`0x00000000` target; the rule cannot be transferred blindly between write
domains. Its 19 November single-pulse-only claim is also narrower than a
later card-specific overlapping-pulse report. The dated [source review](research-evidence/upstream-refresh-2026-12-12.md)
records those boundaries without promoting the guide to native evidence.

The December 12 [full CMP Wiki inventory](research-evidence/cmp-wiki-full-snapshot-2026-12-12.md)
supersedes the narrower 138-page search as a discovery corpus: 418 article
pages, 38 File pages with all uploaded bytes, and five Cargo tables were
captured at exact revisions and verified offline. All 138 old page revisions
match. The added targeted confirmation pages reuse 41 underlying Discord
message IDs already present in the old archive; repeated citations are not
independent corroboration. A newly captured 53-register masked `20c2` BAR0
specimen adds a comparison fixture but no unknown offset, physical MAIN/RIR
image, or functional unlock proof. No planner coordinate or irreversible
eligibility was promoted from this pass.
The new metadata-only 456-page watch reported no page, revision or upload
drift in a local December 12 run. Its hosted workflow and a real drift alert
remain unobserved, so it is a source-monitoring aid rather than a claim that
the underlying community findings are correct.

## 110. 2026-12-12 Phase 1 format additions and source boundaries

The signed GA100PLN reader now recognizes six extra direct-column `RCHK`
relations borrowed from the pinned Console producer grammar: DP-control rows
6/7 bit 27 require bit 26, OpenGL rows 6/7 bit 18 require bit 19, and VGX
rows 22/23 bit 19 require bit 20. This removes a false “unknown direct/extra
protected column” result for synthetic plans carrying those coordinates.
Each relation reports its source; `typed_complete` means the checked producer
grammar is represented, not that an original signed plan or physical undo
effect was observed. The unknown-column and no-generic-neighbor rules remain.
See the [dated regression](research-evidence/phase1-rchk-console-adjacency-2026-12-12.md).

CiMP's `fuseplan_export.js` JSON now has a separate read-only importer. It
requires all 512 caller-supplied MAIN words, validates typed record encoding,
logical old values, blank FF destinations, the source's row-486 endpoint and
the source's bit-5 refusal in that interval, and the exact ordered delta-only
column list. Its native `vfi_snap.py --rows` variant separately checks 512
typed rows and self-reported matching/stable read flags; it is not an
authenticated die capture. A producer can emit only the missing
row of a redundant pair if the other bit was already set; omitting one when
both were blank is refused. Complete physical `B4` requires a separately
supplied matching post image. Identity, targets, native policy and effects
remain unverified, and every plan remains non-executable. The retained fixture
is synthetic. The new read-only CLI variants have portable subprocess tests.
An exact-source follow-up ran pinned CiMP's native exporter and checker for
seventeen synthetic Green/Red selections, including media, SYS_PIPE,
NVLink and A100 identity shapes, and matched XRAY's ordered operations
and complete constructed 512-row post images. The media cases used
synthetic owner-untested sweep metadata, not functional engine evidence.
The upstream post-Green test
builder's reported nonzero-row count was inconsistent with its own rows;
the differential corrected that fixture metadata explicitly before parse.
The importer also now refuses reordered groups and invented operation-order
or target-value encodings. These are format and policy checks, not physical
burn or feature-effect evidence.
See the [CiMP format review](research-evidence/phase1-cimp-fuseplan-format-2026-12-12.md).

The older Wiki-hosted `ff_calc.py` is byte-identical to an existing Discord
attachment. Its distinct `FF-TABLE` text output has a seven-test, read-only
importer. It preserves exact bytes and claimed FF records, but all 512
physical rows remain unknown. Its 222–487 row interval is a rule of that
historical emitter, not a universal GA100 boundary. Printed `reg w` lines are
untrusted text. The 38 uploaded Wiki files and 520 decompressed members
contain no original GA100DMP/GA100PLN/public-key pair. See the
[attachment audit](research-evidence/phase1-wiki-attachment-ff-table-2026-12-12.md).

These additions improve offline format coverage. They do not answer the
native chain-2-block-81, whole `MAGIC_D`, DEVIDB-causality or isolated
ECC/DP/SW-IFF questions raised in the Discord reply. The substantive
18–20 November Allspark guide remains a dated synthesis with partial
candidates and the conflicts recorded in Section 109, not a complete native
A100 experiment.

## 111. 2026-12-12 host keyset continuity versus root transition

The host-only rotation check validates trust domain and keyset epoch,
SHA-256 and previous-keyset backlink. A synthetic case with the same keyset
and a separately caller-pinned root whose minimum epoch dropped from 3 to 0
still returned `continuity_valid=1`. This is consistent with the check's
actual **keyset-only** scope; it does not authenticate a root handoff or
weaken the invariant `execution_authorized=0`. The additive
`xray_td_rotation_scope` API now reports
`keyset-only;root-transition-unverified` for a positive result, with no
result-structure ABI change. Focused host tests and all-five-kind
ASan/UBSan passed. See the [dated scope regression](research-evidence/phase2-root-transition-scope-2026-12-12.md).

Do not treat this host diagnostic as an approved trust-root rotation. A
production path needs an authenticated handoff, durable prior root and epoch
state, independent time and live capture provenance before any execution
gate can be considered. A blanket rule requiring identical root hashes would
be wrong because ordinary keyset rotation changes the digest embedded in
the root document.

## 112. 2026-12-12 Allspark follow-up: native shadow baseline and volatile HBM report

The substantive 18–20 November Allspark guide offers candidate answers, as
bounded in Section 109: one named `PCIE_MAGIC_BITS_D` Gen4 bit, ECC and FP64
column names, the separate SS0/SS1 versus DP selectors, a claimed DEVIDB
SR-IOV role, and suggested InfoROM/reset sequencing. It neither identifies
native chain-2 block 81 nor explains the whole `MAGIC_D` word. Its claims of
reversible SW-IFF effects and DEVIDB causality are not accompanied by an
isolated native before/apply/sense/restore experiment. Its blanket "undo bit"
description remains wrong for the ECC data/control pair.

A newly read [27 July primary CSV](research-evidence/native-a100-cmp-shadow-csv-2026-12-12.md)
reports repeat shadow-register reads from one native A100 SXM4 80 GB
(`DEVIDA/DEVIDB=20b2/20f2`) and one native 8-GB CMP 170HX
(`20c2/20c2`). The A100 pair differs by `0x40`, as does the separately
reported PCIe A100 `20b5/20f5` pair. This supports a native shadow identity
pattern on the named specimens. It does **not** locate physical FF/IFF or
column bits, establish why DEVIDB differs, or show that B is necessary for
MIG/SR-IOV. `GEN23_DIS` and `GEN3_DIS` differ in the same CSV, while sampled
DSOV and feature-override status do not. The CMP FBPA_CFG1 sample was
explicitly changed by a memory-unlock patch; another FBPA register varies
across repeat reads. Neither is clean native capacity evidence. The 11-row
CSV has no immutable die identifiers or complete MAIN/RIR capture. No
planner coordinate or execution authority changes follow from it.

A 6 December [CMP Wiki report](https://cmp.wiki/wiki/Fuses_and_floorsweep_maps)
attributes to `@chui3705` a volatile SW-IFF experiment on an 8-GB `20c2`
card with a fifth HBM stack marked defective: both DISABLE and DEFECTIVE
masks were overridden, 80 GiB was reportedly mapped after GPU FLR, and
40 passes of a 77-GiB CUDA memory test completed without errors or OTP
burns. The cited Discord message and native before/after/restore artifacts
are absent from the retained export. This **secondary, one-card account**
qualifies any blanket claim that defect-marked stacks always fail; it does
not establish persistent DSOV, a safe permanent route, or a portable 80-GiB
ceiling for all 8-GB cards. The earlier pinned ffcalc SW-IFF bench attempt
had no observed effect and did not perform a later SENSE, so it remains a
distinct negative observation rather than a universal disproof.

This later one-card account also narrows Allspark's blanket rule that every
defect-marked HBM unit must be kept off: keep that restriction in a
conservative **permanent** plan, while allowing only a separately evidenced,
volatile diagnostic hypothesis. Allspark's per-FBPA `CSTATUS_RAMAMOUNT`
readback is a configuration check, not physical-capacity proof; the later
Wiki synthesis reports that it follows `CFG1`, and the July CSV's CMP `CFG1`
was explicitly patch-modified. Full address/data tests are still needed.

## 113. 2026-12-12 bounded parser hardening

An untrusted 5,000-digit numeric row token exposed an uncaught Python
integer-conversion exception in the format importer. The importer now
returns a typed `FormatIRError` for oversized or conversion-failing JSON
and mapping tokens. Five targeted regressions pass. A bounded 600-case
fully rehashed binary-artifact mutation pass and 400-case CMPGlitch pass
found zero uncaught exceptions and zero false execution-authority awards;
the accepted binary variants were benign for the tested semantic predicate.
This [offline regression](research-evidence/phase1-numeric-token-refusal-2026-12-12.md)
is parser robustness evidence only, not a physical field or fuse-plan
qualification.

## 114. 2026-12-12 Wiki Discord chronology pass

The full Wiki source catalog now derives Discord message creation time from
each linked Snowflake ID while keeping the cited report date and Wiki edit
time separate. The verified 456-page archive yields 27,118 distinct linked
Discord messages with derivable UTC time; 24 have at least one cited date
more than one UTC day away. Such a difference is a review flag, since a
citation may date the event described rather than the message. The July 27
A100/CMP CSV and December 6 volatile HBM report both match their linked
message's UTC day; the former is old primary shadow evidence and the latter
is newer secondary functional reporting, with different evidence strength.
See the [dated chronology result](research-evidence/cmp-wiki-snowflake-chronology-2026-12-12.md).
Chronology does not promote any coordinate or operation.

## 115. 2026-12-12 Phase 1 native grammar and RCHK boundary follow-up

Pinned CiMP `ea2878d` now has 17 synthetic Green/Red native export and
`ffcheck` cases matched against XRAY's ordered typed operations and complete
constructed 512-row post images. The added cases cover SYS_PIPE, global
NVLink, ECC+remapper, A100 identity and media plan shapes. The media tests
use explicitly synthetic owner-untested sweep metadata, not media workloads
or hardware attestation. XRAY now refuses mismatched extended/red opt-ins,
order and identity metadata, and inconsistent media sweep binding. This is
source grammar parity over the tested cases, not producer policy or feature
effect proof. See the [CiMP format review](research-evidence/phase1-cimp-fuseplan-format-2026-12-12.md).

The retained CMPGlitch generator emits `noop` and `unlock` modes in the
reviewed branches. XRAY previously could award physical `B4` to invented
modes or a multi-record/arbitrary-target `noop` when supplied a matching
constructed post image. It now refuses those native-format claims. A
marked exact-source test runs both branches on a synthetic complete image;
its [dated result](research-evidence/phase1-cmpglitch-native-mode-boundary-2026-12-12.md)
does not validate the full unlock policy or an OTP operation.

The signed-plan `RCHK` analysis previously labeled known required pairs
`typed_complete=true` even when an extra protected column had no typed
meaning. It now reports false typed completeness while preserving the
unknown coordinate for review. A wider [binary corpus audit](research-evidence/phase1-binary-corpus-rchk-extra-2026-12-12.md)
still found no original GA100DMP/GA100PLN/key/producer pair across the
bounded Wiki, Discord and completed Git-history searches; one ESP32 Git
history stalled and was not fully enumerated. These changes do not promote
an original signature, physical mapping or write authority.
The integrated offline Python suite passed 1,082 tests with five explicit
skips. The separate exact-source provenance gate passed 20/20 with no skips
and complete marker discovery. This is software and pinned-producer evidence
only; no live irreversible operation was run.

## 116. 2026-12-12 Wiki archive verifier and Allspark boundary

The full Wiki capture's offline verifier now binds each saved File page to
exactly one imageinfo inventory entry, checks the declared File/article
counts against the saved page entries, and refuses a complete archive whose
manifest drops a File record while adjusting its summary or inserts an
unexpected namespace. The 13 scraper
contract tests pass, including that tampered-manifest case. The source
catalog now invokes this offline verifier before counting references, so a
truncated 456-to-2-page manifest cannot retain a `complete` catalog label;
its eight focused tests pass. Imageinfo also refuses a File page whose
namespace or title changes during the upload metadata read. The unchanged
456-page December 12 snapshot still returns `verified-complete`; the
separate full-inventory watch accepts its 456 pinned identities. This closes
an **archive completeness** gap, not a hardware or fuse-map question. See the
[dated capture note](research-evidence/cmp-wiki-full-snapshot-2026-12-12.md).

Allspark's November 18–20 text remains a candidate guide rather than a
native A100 baseline. It names `MAGIC_D[25]` as a Gen4 disable but does not
explain the other set bits or native chain-2 block 81. A later pinned
[ffcalc account](https://github.com/sayhellotojungle/cmp170hx-ffcalc/blob/30f46ff663fe6d631a70b42d0399926aab06b943/README_en.md#L207-L217)
reports Gen4 training while retaining `MAGIC_D=0x14680000` after bit 25 was
cleared; it calls the whole-word `0x00200000` target unmeasured. Current
[CiMP documentation](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/ea2878da973e41f5e5006a3214693eb108fc13f9/docs/CIMP.md#L265-L276)
also locks the whole-word action. ffcalc reports chain-2 block 81 as equal
on three dies but unnamed; that repetition is not a field identity. Allspark's
DEVIDB, ECC and DP descriptions similarly lack native physical rows and
isolated causal tests. These newer comparisons do not change a planner
target or make any irreversible operation eligible.

The guide also leaves four sequencing claims unreconciled. Its one-session
burn recommendation reflects reported re-entry failures, but its optional
`DEVIDB` step comes only after `DEVIDA`, a cold boot and the A100 VBIOS flash;
that optional step needs another held write window. Its universal pre-write
`0xffffffff` MAIN-row rule conflicts with its own blank-`0x00000000` FF
example unless a domain-specific condition is supplied. Its claimed SW-IFF
test of the *entire* permanent plan has only an FF-like worked example and
does not establish physical-column or boot-latched feature equivalence. Its
sample stream puts PCIe, NVLink, speed and identity rows before the topology
rows; it does not prove topology-first ordering or safe partial-prefix cold
boots. These are high-confidence **textual observations** in the [dated
Allspark copy](core/allspark.md), not physical sequence findings. Treat the
order and reversible coverage as unresolved until same-die measurements
separate them.

Allspark also labels a single reported `SECURED_BURN_FEATURE_ENABLE` glitch
with DSOV still set as **unconfirmed**. Record both fields in a future held
read-only capture; this is a diagnostic hypothesis, not a persistent bypass
or write authorization. Its broad statement that testing cannot precede a
glitch concerns the fuse-write/SW-IFF path; the guide separately describes
ordinary volatile host overrides. See the [dated Allspark copy](core/allspark.md).

## 117. 2026-12-12 Phase 2 CIB1 parity and retained-keyset continuity

A complete, fully rehashed CIB1 artifact could previously carry an ASCII map
key containing NUL that Python accepted but the hardware-inert C structural
reader refused. The Python encoder and decoder now independently reject that
wire form. A [five-kind regression](research-evidence/phase2-cib1-nul-key-parity-2026-12-12.md)
checks FF append, FPF columns, IFF prefix, IFF retarget and IFF empty-init
artifacts after rebuilding source, core and envelope digests. This closes one
binary grammar disagreement, not full Python-v3/C semantic equivalence.
Standalone v3 JSON still permits the generic key, so a CIB1 compatibility
claim must use the CIB1 codec. A separate
[seeded nested-string/key differential](research-evidence/phase2-cib1-nested-string-key-differential-2026-12-12.md)
rehashed 835 five-kind artifacts: Python and C agreed on 825 accepts and ten
refusals. This bounded negative result leaves the larger parity gate open.

The Python v1/v2 offline approval path also accepted a changed keyset at the
same epoch when the caller supplied only an epoch floor and a matching new
root pin. An optional [retained-keyset continuity check](research-evidence/phase2-keyset-continuity-2026-12-12.md)
now requires the prior epoch, exact keyset SHA-256 and trust domain together.
It accepts exact same-epoch replay or a one-epoch advance with the exact
backlink, and refuses replacement, skipped epochs, wrong backlinks and
cross-domain chaining. The CLI exposes the three retained-fact flags on
`trust-status` and `verify`. These facts are caller supplied; XRAY has not
proved their durable provenance, root transition, trusted time or kernel
consumption. A passing detached approval remains separate from eligibility
for any physical command.

## 118. 2026-12-12 Phase 3 uncertain-owner handoff model

The hardware-inert OTP model previously allowed its fake session lock to be
released during an open command and after command return while the operation
was still uncertain. A second modeled owner could therefore enter before
idle, source-low and operation verification. The model now poisons a premature
handoff without reducing its abstract lock depth. Normal release is admitted
only at a closed-command `PENDING_COLD` state with durable journal,
consumed-attempt and source-low evidence. A poisoned setup has no modeled
release or retry path. [Host and KUnit regressions](research-evidence/phase3-uncertain-handoff-2026-12-12.md)
cover the old failure and accepted handoff; the host test ran on Linux and
under Mac ASan/UBSan, and KUnit objects compiled but the KUnit suite did not
run. The abstract lock depth is a quarantine token, not a Linux mutex held
across power loss. A real device owner, persistent poison journal, electrical
qualification and recovery mechanism remain absent; live execution still
returns `EOPNOTSUPP`.

## 119. 2026-12-12 Phase 3 pending-cold handoff and journal replay

After the initial model fix, a valid `PENDING_COLD` handoff could release
SESSION without a final device revalidation; a second adversarial case
changed board identity between SESSION and TRANSACTION releases. Both
handoffs could be modeled as clean. The hardware-inert owner model now
revalidates captured identity, BAR and generation under the remaining locks
before **every** handoff unlock, refuses relock during/after handoff, and
never lets direct revalidation rehabilitate a poisoned session. Duplicate
`ATTEMPT_CONSUMED` replay/accept fails closed in the version-1 journal
grammar. See the [dated regression](research-evidence/phase3-pending-cold-handoff-2026-12-12.md).
Linux host model/journal tests and Mac ASan/UBSan model tests passed; KUnit
objects compiled but the suite was not run. Unanchored journal replay is a
read-only description of supplied bytes, not an authority or rollback proof.
No live PCI owner, persistent high-water anchor, recovery or programming
source was added; hardware operations still return `EOPNOTSUPP`.

## 120. 2026-12-12 Phase 4 adapter transcript chronology

The hardware-inert glitch adapter replay previously let a fully rehashed
ordinary-to-Goldilocks transcript report `successful_glitch=true` when its
second observation time equaled or preceded the first. It now threads the
previous accepted timestamp into the base sample parser and refuses those
transcripts. The [52-test focused result](research-evidence/phase4-transcript-time-order-2026-12-12.md)
also retains a valid loopback. Its timestamps and hashes are caller supplied;
no physical waveform, trusted clock or controller state was authenticated.
The loopback has zero pulses and keeps `eligible_to_burn=false`.

## 121. 2026-12-12 Phase 5 IFF SET_FIELD suffix boundary

An active malformed one-word IFF `SET_FIELD` command in the physical suffix
could previously remain `representable=true`, letting a synthetic SS0
preserving prefix reach `plannable=true`. A structurally valid but unmapped
`SET_FIELD` was also omitted from target-state replay. The
[typed-plane regression](research-evidence/phase5-iff-set-field-suffix-2026-12-12.md)
now refuses zero-width/cross-dword commands and blocks typed prefix/retarget
planning when an active `SET_FIELD` effect lacks a named target mapping.
Twenty-two storage tests and 148 focused integration tests passed. This
conservative refusal may reject a real noninterfering suffix until its
physical meaning is proven; it does not add a live IFF executor.

## 122. 2026-12-12 Phase 6 explicit feature evidence

The candidate feature frontend previously treated missing or null
`all_observed_defects_remain_disabled` as sufficient to label HBM, SM,
global NVLink, MIG and media targets `plannable`, then asserted
`defect_floor_preserved=true`. The [frontend regression](research-evidence/phase6-explicit-defect-proof-2026-12-12.md)
requires explicit true for every mapped defect-sensitive target and
profile-wide defect preservation before any feature in a mixed profile
receives `plannable`. Unknown field targets also block that stage; dynamic
TPC names are limited to GPC0–7. An identity-only target remains exempt
because it has no defect counterpart. Thirty-five focused feature tests and
two report integration tests passed. Downstream execution eligibility
remained false before and after this correction. The backend manifest paths
were reviewed separately and already perform stricter per-field projection
checks, so their broad preliminary predicate was retained.

A separate [mixed-coordinate route regression](research-evidence/phase6-mixed-coordinate-route-2026-12-12.md)
closes a merge gap in the common stage engine: one known supporting coordinate
used to hide a second active unknown coordinate for the same feature. A route
including both profiles now remains review-only at `representable` until the
unknown record is explicitly superseded at its own stage. The correction
changes an offline evidence label and grants no programming authority.

## 123. 2026-12-12 Phase 7 signed-route chronology and freshness

A correctly re-signed offline receipt could previously claim completion
before the exact baseline capture while a separately signed post-capture
still advanced the route to generation 1. The
[route regression](research-evidence/phase7-epoch-chronology-freshness-2026-12-12.md)
now refuses that chronology. `next-plan-request` also requires the signed
baseline to be no more than 900 seconds old and not future-dated; CLI time
defaults to current UTC, while `--now` permits deterministic offline replay.
`inspect` remains archival. Thirty-eight route/validation tests passed. The
clock is caller supplied, signatures do not establish physical acquisition,
and a long validation can age out the baseline with no qualified in-route
refresh transition. These are planning-only controls, not live advancement
or OTP authority.

## 124. 2026-12-12 Phase 8 power-sample span consistency

The cold-epoch evidence validator previously returned package PASS for a
one-second test claiming one million power samples at 100-ms intervals.
It now requires `(sample_count - 1) * sample_interval_ms <= duration_ms` for
collected power data. The [17-test focused result](research-evidence/phase8-power-sample-span-2026-12-12.md)
accepts 11 samples at 100 ms over one second and refuses 12. This is only
internal timing feasibility: the raw trace is hashed but not parsed to
recompute count, extrema or mean, and no physical calibration or provenance
was established. `manifest.created_utc` has no documented finalization
meaning, so no unsupported creation-after-test rule was added.

A later December 12 [raw-trace verifier](research-evidence/phase8-power-trace-recomputation-2026-12-12.md)
supersedes the preceding opaque-trace limit: for a collected trace it now
requires canonical sampled JSONL and recomputes count, both min/max values
and integer-floor averages from the content-addressed bytes while checking
sample order and policy timing. This is arithmetic consistency of supplied
data. It does not authenticate the sensor or establish calibration, full
sampling, actual board power or physical feature behavior.

## 125. 2026-12-12 Phase 9 full-report admission coverage

The offline local API previously accepted a fully hash-closed folder with
only one inventory component and relayed its `status=complete` claim as a
complete full report. The [version-bound regression](research-evidence/phase9-full-report-completeness-2026-12-12.md)
now requires the current report producer marker and 17 invariant component
IDs, including the producer's fixed unsupported/skipped anchors, before an
unsigned report is admitted as `complete-with-explicit-skips`. A generated
report with explicit skips remains accepted; a handcrafted subset does not.
Forty focused UX tests passed. The producer marker is self-declared
and no underlying hardware or benchmark result is authenticated by this
structural check.

## 126. 2026-12-12 Phase 10 converted-package declared chronology

A canonical, content-closed synthetic `converted-20b5` package could
previously reach `REVIEW_READY` while its declared post-cold capture was
earlier than its pre and immediate-post captures. The
[physical-evidence grammar regression](research-evidence/phase10-converted-declared-chronology-2026-12-12.md)
now requires strict pre < immediate-post < post-cold capture times.
Independent-review time remains unconstrained because the schema does not
define whether that review precedes or follows the capture sequence. Thirty
focused tests passed. These timestamps remain untrusted claims, and no
converted `20b5` physical specimen, cold attestation or burn authority was
established.

## 127. 2026-12-12 Phase 11 SW-IFF baseline save direction

The offline volatile A/B verifier previously returned
`OFFLINE_SEMANTIC_MATCH` for a save event containing a read followed by a
declared write or control call. The [19-test regression](research-evidence/phase11-swiff-save-direction-audit-2026-12-12.md)
now requires every declared save transport call to be a read. This corrects
one phase-order contradiction without decoding raw command bytes or proving
that the supplied transcript is complete or physically sourced. Real SW-IFF
apply/readback/restore, cold restoration and execution eligibility remain
unproven.

## 128. 2026-12-12 Phase 12 permanent-route eligibility scope

The legacy experimental userspace v3 blank-FF append manifest reports
`executable=true` and `execution_eligible=true` after its structural
compiler checks. A retained-evidence compilation reproduced both flags even
though no post-restore cold rebase, second-window Goldilocks/held capture,
two-person pre-window approval, kernel-owned typed transaction, electrical
qualification or post-cold functional validation was supplied. These flags
are **backend admission only**, not a physically qualified permanent route.

The [Phase 12 readiness contract](../docs/PERMANENT_PHASE12_READINESS.md)
now gives sealed manifests and non-executing transaction traces a separate
`phase12_readiness` object. It keeps
`qualified_precommand_eligible=false` and
`permanent_route_complete=false`, names each absent gate and refuses a
resealed v3 manifest that promotes this verdict. The [dated offline
regression](research-evidence/phase12-legacy-eligibility-scope-2026-12-12.md)
passed all 95 VFI append tests. Post-cold validation is a terminal route
gate; it is not misrepresented as a precommand prerequisite. Legacy
experimental backend behavior was preserved, while the kernel irreversible
executor remains unavailable and no physical GO claim follows.

## 129. 2026-12-12 hosted source watch, native PCIe divergence and offline gates

The public [CMP Wiki full-inventory watch](research-evidence/phase0-github-full-watch-first-run-2026-12-12.md)
completed its first manual GitHub Actions run at source commit `5b69e7a`:
all 456 pinned article/File identities and upload metadata returned
`no_change`. This establishes that the hosted no-change check runs to
completion. Its daily schedule and real drift/error notification path have
not yet been observed, and no wiki text becomes physical fuse authority by
passing a metadata watch.

An exact-pin [CiMP/ffcalc PCIe differential](research-evidence/phase1-cimp-ffcalc-native-pcie-intersection-2026-12-12.md)
replayed one retained **synthetic** 512-row baseline through both native
generators. They emitted identical FF records at rows 251–253 and identical
physical post images. ffcalc additionally declared a bit-1 target with no
record and marked it pending, so the complete target sets are *not*
equivalent. The 21-test native-source provenance gate passed with zero skips.
No link training, physical row suitability or programming safety follows.

The hardware-inert [Phase 3 owner test](research-evidence/phase3-terminal-before-handoff-2026-12-12.md)
found that a policy marked terminal `COMPLETE` before its real owner handoff
could previously release fake locks without pending-cold revalidation after
a modeled AER event. The model now refuses release and retains the locks;
its previous committed version fails the new assertion. Linux host
ASan/UBSan passes and the KUnit object compiles, but no real PCI owner,
durable poison journal or live OTP command exists.

For functional evidence, the [power-trace verifier](research-evidence/phase8-power-trace-recomputation-2026-12-12.md)
now emits validation manifest/report v2. It parses canonical sampled JSONL
while hashing the same no-follow file, checks time coverage and recomputes
count and limit/draw min/max/floor mean. A legacy v1 manifest remains
readable and hash-verifiable but cannot declare complete. This closes a
numeric self-consistency gap; the test fixture still presents all 22
families in a synthetic one-second interval, and no sensor or workload
origin is authenticated. Physical feature validation remains open.

## 130. 2026-12-12 CIB1 signed UTC spelling and host admission parity

The [bounded host UTC differential](research-evidence/phase2-cib1-host-utc-parity-2026-12-12.md)
reproduced a Python/C composition mismatch: a signed FF cold intent with a
valid `Z` creation time passed Python and the C structural parser but failed
the C host's raw 25-byte timestamp assumption. A Python-valid basic
`HHMMSS` time also failed the C structural grammar. The C parser now handles
equivalent basic and extended UTC spellings, and the host converts the
signed creation/validity instants into its internal whole-second comparison
without changing signed bytes. Fractional creation rounds up for that
comparison so an earlier whole-second approval cannot become valid by
truncation. Five typed kinds, a 90-case timestamp differential, Python
3.9/3.15 comparison and host sanitizer tests passed in the documented
scope. Root/keyset and detached-approval time grammars remain narrower;
this is not full v3/C parity, a trusted clock, a kernel key store or OTP
authorization.

An independent 1,500-case CIB1-subset differential found no mismatch but
identified a pre-existing Python-only `+HHMMSS` timezone-offset fallback
that the C wire reader refused. The v3 binary encoder/decoder now requires
the CIB1 subset for all four signed document times; the shared v1/v2 parser
retains its broader behavior. This is a conservative source-byte refusal,
not evidence that the full root/keyset or approval grammar now matches C.
The final integrated offline suite passed 1,130 tests with five expected
skips. That suite does not run a real held card, electrical pulse, cold
recovery or irreversible transaction.

## 131. 2026-12-12 Allspark answer boundaries and renewed source watch

The [Allspark answer matrix](research-evidence/allspark-open-answer-matrix-2026-12-12.md)
reads its 18–20 November synthesis against the December open questions.
It supplies a candidate `MAGIC_D` Gen4 bit, candidate ECC/DP controls and a
proposed DEVIDB/SR-IOV role. It does **not** identify native chain-2 block 81,
provide physical native ECC/DP/IFF images, isolate DEVIDB, demonstrate a
SENSE-followed SW-IFF effect, or establish a cold-persistent DSOV bypass.
Its 96-GiB, generic pre-write row and one-session/late-DEVIDB instructions
also conflict internally. These remain review leads, not execution targets.
Allspark additionally proposes an IFF command/data pair for `NV_P2P`, but
supplies no raw pair, native physical image, isolated privilege readback or
two-card traffic result. That candidate has no portable payload or write
authority; see the [answer matrix](research-evidence/allspark-open-answer-matrix-2026-12-12.md).

Allspark's MIG list at [lines 544–551](core/allspark.md#L544) gives 40-GB
A100 names (`1g.5gb` through `7g.40gb`) while discussing an 80-GB
conversion. [NVIDIA's current A100 supported-profile guide](https://docs.nvidia.com/datacenter/tesla/mig-user-guide/latest/supported-mig-profiles.html)
instead names `1g.10gb`, `1g.10gb+me`, `1g.20gb`, `2g.20gb`,
`3g.40gb`, `4g.40gb` and `7g.80gb` for native A100-SXM4-80GB.
That catalog does not prove what a converted CMP PCIe card exposes or can
run. Profile claims require an exact-card driver query, then create/use/destroy
and memory-geometry checks after reset; the guide's list grants no MIG
functional or fuse-plan authority.

The [03:03 UTC full Wiki watch](research-evidence/phase0-local-wiki-full-watch-2026-12-12.md)
found no metadata drift across 456 pages and 52 requests. The
[four-ref Git review](research-evidence/phase0-upstream-delta-2026-12-12-0303.md)
records dated changes in CiMP, a100-unlock-lite, the driver-fuse updater and
cmpunlocker. The new CiMP CUDA diagnostic adds useful INT32, constant-bank,
SMEM and register tests, but treats `%smid` as contiguous and `%warpid & 3`
as a physical subpartition. Those assumptions are not guaranteed by PTX.
The a100-unlock-lite 64-GiB/Gen4/122-SM reports lack complete per-feature
functional evidence; its ECC correction claim remains unproven. No changed
source was imported into a fuse map, programming sequence or electrical
profile solely because it is newer.

## 132. 2026-12-12 bounded host trust-time parity

The [host trust-time differential](research-evidence/phase2-trust-zero-offset-parity-2026-12-12.md)
closes a specific Python/C admission disagreement: seven whole-second
zero-offset spellings now pass strict C root/keyset and detached approval
parsing. C compares normalized copied UTC seconds; pins and signatures still
cover original bytes. Thirty-five focused tests and a five-plane host
ASan/UBSan fixture passed. This does not give the kernel a trusted root,
clock, rollback anchor, live capture or OTP authority. Wider grammar and
semantic parity remain open.

## 133. 2026-12-12 journal same-context fail-stop

The [journal regression](research-evidence/phase3-journal-init-fail-stop-2026-12-12.md)
found that a second `xray_otp_journal_init()` call on the same host-model
object erased its accepted history or poison. Initialization now requires a
zero-initialized, never-used context and refuses same-object reuse. Strict
host and Clang sanitizer tests passed; the KUnit source was updated but not
run on macOS. A caller could still replace memory or restart the module.
Persistent rollback-resistant journal state, real PCI ownership and live
electrical qualification remain absent; the OTP ioctl still refuses.

## 134. 2026-12-12 signed route receipt age

The [route receipt-age regression](research-evidence/phase7-receipt-baseline-age-2026-12-12.md)
showed that an offline route advanced from a receipt completed 901 seconds
after its exact baseline if the post-capture was fresh. The tracker now bounds
receipt completion to 0–900 seconds after that baseline. The 900-second
synthetic boundary passes and 901 seconds refuses. This conservative v2 check
can reject a legitimate long-running transaction, because no fresh attested
pre-command capture or command-start timestamp is in that receipt. It cannot
prove physical continuity and grants no live authority.

## 135. 2026-12-12 visible-SM health coverage gate

The [SM health parser regression](research-evidence/phase8-sm-health-coverage-gate-2026-12-12.md)
found that the pinned arithmetic checker could print `RESULT PASS` after
reporting an unreached SM. XRAY now requires its CPU-anchor gate, positive
checked blocks for every reported SM and an empty `never reached` list.
Twelve focused tests passed. The source prints only count and roster edges,
so the middle IDs are not independently compared against the scheduling
probe in each arithmetic suite. The verdict remains `pass-observed` for
CUDA-visible SMs and the tested workloads, not proof about hidden units or
an automatically safe software mask or fuse plan.

After these bounded changes, the integrated offline suite completed **1,136
tests with five expected skips** on Python 3.15.3. The affected trust, route
and SM-health focused suites also passed independently. These results do not
close the live kernel, glitch, reversible SW-IFF, electrical or cold-recovery
gates.

## 136. 2026-12-12 CiMP object-input round-trip correction

The [Phase 1 regression](research-evidence/phase1-object-json-roundtrip-2026-12-12.md)
reproduced an in-memory CiMP plan with `NaN` in `analysis.sm_count` that
previously earned `B1/B3/B4` with a matching synthetic post image, although
its emitted JSON failed the strict importer. Mapping input now undergoes
strict JSON encoding and re-import before receiving any compatibility grade.
The pinned native synthetic fixture still replays. The correction validates
the format claim only; a `B4` replay is not a physical field, feature or
programming-safety proof. The broader Phase 1 gate remains open.

## 137. 2026-12-12 host root-transition consistency

The [Phase 2 regression](research-evidence/phase2-root-transition-consistency-2026-12-12.md)
shows that two fully re-signed candidate roots passed the earlier host
admission while lowering `minimum_keyset_epoch` or adding a policy during an
otherwise valid one-step keyset rotation. Continuous host admission now
requires a monotone minimum epoch, unchanged fingerprint and exact policy
ID/hash set; unchanged keyset state requires the same root digest. Policy
order alone may differ. The original keyset-only diagnostic remains scoped
to its name. The root pin and retained state are caller supplied, so this
does not authenticate a root handoff or create a kernel trust consumer.
`execution_authorized` remains false and Phase 2 remains open.

## 138. 2026-12-12 paired journal/anchor commit model

The [Phase 3 hardware-inert model](research-evidence/phase3-paired-sink-commit-model-2026-12-12.md)
checks the complete prior stored pair, appends and flushes a record, writes
and flushes the anchor, and re-reads both before advancing in-memory state.
Eleven modeled crash/corruption cuts poison the context, refuse a retry and
remain poisoned under read-only cold replay. The test sink can falsely claim
a flush or replay volatile bytes; it is not a persistent storage backend or
rollback-resistant high-water anchor. The model has no real PCI owner,
electrical interlock or command callback. The live OTP ioctl still returns
`EOPNOTSUPP`; physical power-loss safety and Phase 3 acceptance remain open.

## 139. 2026-12-12 opt-in allocatable HBM integrity runner

The [Phase 8 diagnostic](research-evidence/phase8-hbm-allocatable-integrity-2026-12-12.md)
holds an explicitly requested CUDA allocation span across every write/read
pattern and embeds a page-specific marker to detect allocation aliases.
Offline fake-CUDA fault tests pass. At this earlier checkpoint it had not yet
run on the occupied CMP GPUs. A PASS is bounded to the requested
CUDA-allocatable span and observed patterns. It does not prove complete
physical HBM addressing, ECC correction,
hidden-unit health or any permanent-unlock/OTP eligibility. Full-range
post-unlock testing remains a separate Phase 8 acceptance gate.

A later [Linux read-only CUDA preflight](research-evidence/phase8-cuda-driver-preflight-2026-12-12.md)
verified the committed runner's source hash, four `20c2` PCI identities,
required CUDA symbols, five-device BDF enumeration and query-only power
telemetry. It retained no context, allocated no GPU memory and performed no
copy or pattern test. The active profiler on every GPU kept real HBM data
validation open at that time; a later 64-MiB run is recorded in section 143.

## 140. 2026-12-12 source-range, trust-boundary and HBM-owner follow-up

The [03:52 upstream watch](research-evidence/phase0-upstream-watch-2026-12-12-0352.md)
observed the same four changed Git refs already reviewed at 03:03 UTC and no
metadata drift in 456 pinned Wiki pages and uploads. The scheduled priority
Git watch alarmed on CiMP drift; the hosted full Wiki no-change result was a
manual run. No fuse policy or physical coordinate changed from this watch.

The [CMPGlitch custom-range regression](research-evidence/phase1-cmpglitch-custom-range-2026-12-12.md)
accepts a source-native chain map built from every captured non-IFF row, then
withholds a physical FF projection grade when that map differs from XRAY's
row-222-to-first-IFF replay. The distinguishing extra row was mocked, so this
fixes parser compatibility without proving a GA100 physical row. The
[detached approval size differential](research-evidence/phase2-review-evidence-size-parity-2026-12-12.md)
aligns Python and C host admission at an inclusive 1-TiB maximum. It changes
metadata validation only; `execution_authorized` remains false.

The [HBM owner-gate preflight](research-evidence/phase8-hbm-owner-gate-2026-12-12.md)
on one occupied CMP returned `BLOCKED` before a CUDA context, allocation or
data workload. Twenty-eight offline cases cover the diagnostic and preflight
behavior. One `nvidia-smi` compute-process observation is not exclusive
ownership. This preflight alone claims no HBM integrity, ECC correction or
physical-map validation; the later bounded workload is recorded in section 143.

## 141. 2026-12-12 complete Wiki capture and upload-stability pass

The [Phase 0 capture](research-evidence/phase0-file-upload-drift-2026-12-12.md)
adds a final `imageinfo` requery for every captured File page. File uploads
can change independently of the page's wikitext revision; a mismatched
second observation now marks the archive incomplete. The live 04:20 UTC
capture saved 456 page texts and 38 uploads in 194 requests and found zero
drift or errors. Offline archive verification passed, and content/upload
hashes matched the prior complete snapshot. This verifies capture consistency
at two observation times, not any claimed GA100 field or physical operation.
The archive verifier now applies exact v1 Cargo/File path and token grammar
and walks every member through no-follow regular-file opens. Lexical path
escapes and file/parent-directory symlinks refuse; both retained complete
captures still verify. This is local archive integrity, not a remote source
signature.

## 142. 2026-12-12 v3/CIB1 zero-digest parity

The [Phase 2 differential](research-evidence/phase2-cib1-zero-core-digest-parity-2026-12-12.md)
closes a JSON/CIB1 mismatch: v3 validation now refuses an all-zero SHA-256
for cold capture, policy, waveform and programming-profile core bindings.
Twenty kind-by-field negative cases across five typed kinds, each with a
changed-nonzero positive control, agree with the binary encoder and C
structural reader. This finite parity check does not authenticate a source,
complete v3/C semantics or enable the kernel OTP path.

## 143. 2026-12-12 first live bounded CUDA HBM run

The [Phase 8 live report](research-evidence/phase8-live-hbm-64m-2026-12-12.md)
records an initial raced-owner refusal on one card, then two seven-pattern
`PASS` results over a 64-MiB CUDA-allocatable span on another `20c2` card.
The later result used revised source that checks exact-UUID compute owners
again after CUDA context release; both endpoint snapshots found zero other
compute PIDs. The raw JSON reports are retained outside this public tree and
bound by SHA-256 in the evidence note. The second run sampled 70.00–71.05 W
draw under a constant reported 150-W limit. These results validate a small
real transfer/pattern path, **not** full 64/80/96-GiB addressing, hidden
aliases, ECC correction, long-duration stability or fuse-plan safety.

## 144. 2026-12-12 opt-in query-only HBM owner API

The [Phase 9 addition](research-evidence/phase9-readonly-hbm-preflight-api-2026-12-12.md)
exposes PCI identity, power limit and compute-owner observation on the
authenticated loopback API only when `serve --enable-hbm-preflight` is set.
It accepts a bounded exact-BDF request, serializes queries and creates no CUDA
context or memory workload; it cannot check CUDA free capacity or reserve
satisfaction. The headless and default web capability remains
disabled. The API tests use mocked readers. An exact-source live loopback
HTTP call returned `BLOCKED` on one occupied `20c2` card with no CUDA context
or workload. A second exact-source authenticated call returned
`PREFLIGHT_CLEAR` for another `20c2` card with no visible compute PID.
Both prove only their bounded query result at the observed instant, not
capacity readiness or exclusive ownership. They grant no glitch, SW-IFF or
OTP authority.

## 145. 2026-12-12 MAIN binding, typed IFF, owner model and route evidence corrections

The [GA100DMP/GA100PLN scope check](research-evidence/phase1-dmp-main-rir-scope-2026-12-12.md)
narrows a signed artifact's complete input grade to **MAIN image binding**.
Native DMP v2 does not require RIR and the plan has no RIR BASE, so an exact
512-row MAIN match and a valid signature cannot certify the effective
RIR-corrected state. An incomplete protected-column `RCHK` receives only a
projection grade. The original signed author artifacts are still absent.

The [full-envelope C/Python differential](research-evidence/phase2-cib1-iff-set-field-parity-2026-12-12.md)
found that a correctly rehashed XRAYCIB1 IFF plan with an active, unmapped
`SET_FIELD` command passed the former C typed parser while Python refused
its target-state replay. The C typed-IFF admission now refuses that opcode
until a named effect mapping is established. This closes the demonstrated
disagreement, not all v3 semantic parity or physical IFF semantics.

The [hardware-inert owner-model regression](research-evidence/phase3-model-reinit-fail-stop-2026-12-12.md)
refuses same-object initialization after a fake command opens or the model
is poisoned. The old model fails the new assertion; strict-warning and
sanitized Linux host tests pass, and KUnit objects compile. Replacing the
memory object can still erase local state; only a trusted persistent journal
and high-water anchor can close that production gap. The live OTP ioctl
remains `EOPNOTSUPP`.

The [mixed-coordinate route regression](research-evidence/phase6-mixed-coordinate-route-2026-12-12.md)
prevents one known profile from making an included unknown-coordinate
feature look plannable. All active supporting coordinates must be known or
explicitly superseded. These are offline evidence and trust corrections;
none promotes a feature to execution eligibility or validates a burn.

## 146. 2026-12-12 retained revocations, journal pair absence and route refresh

The [host trust regression](research-evidence/phase2-revocation-carry-forward-2026-12-12.md)
refuses a fully signed, one-step keyset rotation that drops or delays an
existing revocation for a key retained by the next snapshot. An earlier
effective time is accepted. This compares two caller-supplied host snapshots;
it does not persist a revoked-key tombstone, authenticate a root handoff or
establish Python-v3/kernel admission parity.

The [paired journal/anchor model](research-evidence/phase3-paired-sink-commit-model-2026-12-12.md)
now treats one-sided residue as a stale session before its first append:
anchor data with a cleared presence marker, record bytes without an anchor,
or a present anchor with no records. Each poisons local model state. This
still relies on an honest callback and provides no physical durability or
rollback resistance; the live OTP ioctl remains `EOPNOTSUPP`.

The [signed baseline-refresh transition](research-evidence/phase7-signed-baseline-refresh-2026-12-12.md)
allows a stale offline planning route to accept a newly signed, same-state
capture bound to the exact prior state hash. It preserves complete MAIN/RIR,
identity, VBIOS, helper, boot and power-cycle facts; requires a new capture
transaction and later time; and refuses pending validation or a claimed cold
cycle. No epoch advances, and neither execution eligibility nor physical
validation changes. A second review fixed two proof-revalidation omissions:
the signed origin-capture digest is checked against the state, and the proof's
campaign, route and card bindings are checked again on state validation.

## 147. 2026-12-12 public plan grammar, v1 extension and exact kernel trust gates

The [public JSON extension regression](research-evidence/phase1-public-unknown-plan-members-2026-12-12.md)
prevents ffcalc, CMPGlitch, ga100-ff-tools and CiMP importers from granting
decoded-state `B3` or complete physical-plan `B4` when a plan carries a
detected unknown top-level, operation-entry, selected analysis/word-change or
nested-baseline member. A non-string ga100-ff-tools source label also loses
those grades. Deeper dynamic metadata remains outside this bounded guard.
Those bytes remain preserved for review. A matching replay of only the known
operations cannot certify the effect of an unknown member. This is a
compatibility grade correction; it identifies no new fuse coordinate.

The [GA100DMP v1 extension regression](research-evidence/phase1-ga100dmp-v1-extension-binding-2026-12-12.md)
keeps a legacy v1 capture with an inserted IDV2 frame at read-only `B0`, but
refuses v2 DMP-to-PLN binding. The legacy IDV1 digest formula and original
correction-author signed bytes remain unavailable.

The [exact ai-ws kernel probe](research-evidence/phase2-ai-ws-kernel-ed25519-probe-2026-12-12.md)
found the generic `crypto_sig` API on Debian `6.12.116+deb13-amd64`, but an
exact `ed25519` provider lookup returned `-ENOENT`. The temporary module was
unloaded and did not touch a GPU. Native approval verification cannot be
claimed in that running kernel; the XRAY root, rollback floor, trusted clock
and durable journal are also unqualified. The live OTP ioctl remains
`EOPNOTSUPP`.

## 148. 2026-12-12 native A100 physical and shadow captures recovered from Discord

The [primary-capture audit](research-evidence/native-a100-primary-dumps-2026-12-12.md)
corrects a broad absence statement in earlier dated sections. Scott P posted a
reported native A100 SXM4 40-GB (`20b0`) attachment on 15 September with one
512-word MAIN controller-read image, the `0x820000–0x826000` shadow aperture,
and raw IFF rows 490–507. It has no separate RIR image, second MAIN pass or
cold repeat. Kimjang posted a native A100 PCIe 80-GB (`20b5`) shadow/MMIO
attachment on 20 July, without physical MAIN, RIR or IFF words. These are
different dies and SKUs and cannot be combined into one complete specimen.

On the `20b0` image, rows 6/7 read `0x92540003`: DP data/control bits 26/27
are `0/0`, and ECC data/control bits 28/29 are `1/0`. Logical DP/ECC read
`0/1`. Row 287 reads `0x00201442`, structurally chain 2, block 81, data
`0x0020`; two retained CMP raw images read block 81/data `0x0040`, while
chain 2/block 77/data `0x2ab0` matches all three. This differential is
reproducible, but the block's meaning remains unknown. The changed data bits
are 5 and 6; they are outside ffcalc's separately discussed block-81
bits 10:8 rate word. An offline decode of
the 18-word active IFF interval yields eight commands, none directly targeting
the DP or ECC option register. Rows 490–511 are word-for-word identical in
the native A100 and both CMP images, while only the CMP images have a
rows-488/489 GPIO-out-26 privilege-mask WRITE. Their row-6/7 DP/ECC column
bits differ, so the common IFF suffix does not explain that observed
difference. The `20b0` IFF boundary starts at 490; the
`20b5` shadow boundary starts at 488. Both shadow specimens read
`MAGIC_D=0x00200000`, `DSOV=1`, `EN_SW=0`, DP `0`, ECC `1`, and per-link
disable `0`. Both native A100 captures have `FEATURE_READOUT=0xef8ff100`,
ECC_LTC/DRAM bits 15/16 set; four retained CMP `20c2` captures also have
both bits set (`0xec8ff233`) despite ECC option 0. Domain-readout bits do
not by themselves prove correction or discriminate effective ECC in this
sample. These values are native baselines, not isolated causal tests or
an electrically qualified CMP burn plan. A same-die `20b5` PCIe 80-GB
MAIN+RIR+IFF+shadow capture with repeated and post-cold reads remains missing.

## 149. 2026-12-12 bounded HULK identity branch and XRAY import check

The [binary audit](research-evidence/ga100-hulk-identity-comparison-2026-12-12.md)
traces two decrypted public-debug-key slices without claiming a deployed
production path. Both CMP and A100 HULK variants read live `DEVIDA`
(`0x8204d8`) and `DEVIDB` (`0x82056c`). They have a hardcoded
`20b0/20f0` special case and a separate comparison of a parsed 16-bit
identity entry with live A or B. The special branch compares an input-header first word
to `0x22` within an accepted `0x20–0x23` family. The header's meaning and
the nonmatch fallback are unresolved. B is a genuine identity-policy input
in these slices; an SR-IOV-only label, B-only necessity or burn order does
not follow. The retained slices are not a production-signed runtime trace.

XRAY's `ga100-fusedump-v1` offline `analyze-rows` path now emits an explicit
untrusted `public_native_iff_record_crosscheck`: native `20b0` named
`IFF_RECORD=490–507` matches its scanned eight-command interval when the
caller bounds end at 507. One pass, no RIR, no atomic-helper attestation and
no cold repeat leave capture certification and plan authority **false**.
The native `20b5` shadow-only JSON cannot be treated as a physical MAIN
input. This check compares a declared interval with a row scan; it does not
prove an uncorrected OTP view or a universal allocator bound.

| Narrow claim | Confidence | Why it remains bounded |
|---|---:|---|
| Native `20b0` MAIN row6/7, row287 and active IFF words were recorded as quoted | 99% | SHA-bound primary JSON; card identity is self-reported and reads may include repair. |
| Two retained CMP images have block81 `0x0040`, while native `20b0` has `0x0020` | 99% for these three raw captures | Different dies/SKUs, no isolated perturbation or native RIR. |
| Chain-2 block81 controls P2P, `MAGIC_D` or identity | 0% | No descriptor-backed mapping, consumer trace or isolated shadow delta. |
| `20b0` and two CMP IFF suffixes match at rows 490–511 | 100% byte comparison | It does not prove execution equivalence. |
| Conventional DP/ECC row aliases identify bits 26–29 | 99% coordinate | Native/CMP differential agrees, but adjacent control sense and feature function are unisolated. |
| `FEATURE_READOUT` ECC_LTC/DRAM bits 15/16 prove working ECC | 0% | Both bits are 1 on A100 and four CMP captures despite CMP ECC option 0; correction/injection untested. |
| HULK compares parsed identity entry with live A or B | 99% instruction reading | Static public-debug-key slices; no production trace or match outcome. |
| HULK `0x22` is an input-header discriminator within `0x20–0x23` | 95% dataflow reading; under 20% semantic label | Header schema and nonmatch path remain unknown. |
| Native `20b5` has a complete physical MAIN/RIR/IFF baseline here | 0% | Its available capture is shadow/MMIO only. |

The revised [open questions](DISCORD_FUSE_OPEN_QUESTIONS_2026-12-11.md)
and [answers](DISCORD_FUSE_ANSWERS_2026-12-12.md) distinguish those observed
bytes, candidate maps and remaining physical tests. All other section-24
confidence grades are retained; new cross-specimen agreement has not been
turned into irreversible execution eligibility.

## 150. 2026-12-13 field-note addendum: glitch distribution and ECC/remapper

A newly supplied, unattributed community [71-card report](research-evidence/goldilocks-71-card-field-report-2026-12-13.md)
claims 71/71 cards reached 80 GiB and provides Goldilocks settings for 69.
Its SM table is internally consistent: 40 cards with eight GPCs, 31 with
seven, and 8,400 reported SMs total (118.31 per card). The eight named
parameter groups cover 45 settings with `p=1,d=0`, while 24 “Other” settings
are undisclosed; 65.2% is therefore a lower bound from the displayed groups,
not an independently confirmed exact share. The exact three-tuple count,
recommended pulse-width order and per-attempt hit rate cannot be reconstructed
without the missing per-card and failed-shot records. The abbreviated tuple
also lacks a pinned firmware/board/VRM profile and a measured waveform. It is
a search prior only; XRAY's defaults, hardware-inert campaign boundary,
Goldilocks classifier and burn authority are unchanged.

The separate [ECC/row-remapper warning](research-evidence/ecc-row-remap-warning-2026-12-13.md)
sharpens an existing one-die negative report. “Software ECC” likely means
enabling GPU ECC through software in that context; the phrase does not establish
which correction mechanism was active. On one converted
`(1,1)` die, ECC configurations reportedly failed with Booter `0x57` after a
12-write burn containing the remapper; the compound write does not isolate
the causal bit. An ECC-enabled readout or same-session ECC+remapper plan cannot
establish that ECC correction works before remapper OTP becomes irreversible.
If native ECC correction is unavailable or unproven after cold boot, remapper
programming remains **NO-GO**. Both ECC and remapper columns remain
review-only with **0% execution authorization**. Any future review must first
establish same-die, post-cold correction and firmware/InfoROM behavior, then
evaluate remapper separately; this is a conservative qualification order, not
a proven burn sequence.

## 151. 2026-12-15 evening upstream and field-report correction

The [dated review](research-evidence/upstream-and-field-refresh-2026-12-15.md)
records an exact 45-ref Git refresh and seven newly supplied files. CiMP's
`b6ff1c1` adds source-tested detection of an uncounted first-shot boot tip and
a conditioning-shot workflow; it changes no fuse planner, writer, coordinates
or firmware. The conditioning voltage and a separate Card #4 dither/thermal
success are card-specific reports, not portable waveform defaults.

A newly supplied follow-up claims that one `20c2` die with
`OPT_FBP_DEFECTIVE=0x852` reached 80 GiB after volatile eight-word HBM
`DISABLE`+`DEFECTIVE` SW-IFF and GPU-only FLR, then remained at 80 GiB after
five permanent `DISABLE` FF records and a cold power cycle while the defect
shadow still read `0x852`. If authentic, its reported post-cold
`STATUS_OPT_FBP=0x840` disproves an **unconditional**
`STATUS=DISABLE|DEFECTIVE` rule. The prose lacks complete same-die MAIN/RIR
pre/post/cold captures, journals and raw workload logs, so this is not a
general defective-silicon unlock method. All earlier defect-mask-based
64/80/96-GiB calculations in this runbook and XRAY remain conservative
**permanent planning policy**, not a proven physical ceiling when a defect
shadow is set. No planner target or execution eligibility was relaxed.

A second reported 64-GiB card suffered GSP/Xid 140 errors for one candidate
and a host reboot for another despite driverless boot progress. Its physical
pair labels are reversed: `{7,8}=0x180`, expanded `0x03c000`, while
`{9,10}=0x600`, expanded `0x3c0000`. Without raw logs, the failure cannot be
assigned to the report's named pair. Full driver, memory/ECC/Xid and cold
return checks remain necessary even for a volatile trial. An HBM SW-IFF
experiment needs a separate offline policy; the current SS0/SS1 allowlist is
shared with permanent IFF planning and must not be widened casually.

The revised Allspark's claimed 43-card FF-population glitch model lacks its
raw campaign data here. Its 6,071-card SM/HBM yield table is arithmetically
consistent, but the cited `deced/CMP-170HX-GAMBLE` project is a randomized
game, not a population survey. Neither aggregate changes yield confidence or
the glitch search defaults. The one post-DEVID PCIe Gen1 recovery account is
confounded by a possible slot move; host Gen1 is a preflighted fallback, not
a guaranteed PCI flash path or an excuse to skip the post-ID capture gate.

## 152. 2026-12-15 HBM rail, InfoROM and diagnostic additions

The [pinned HBM/VRM/InfoROM source review](project-docs/HBM_POWER_RRL_RESEARCH_2026-12-15.md)
identifies candidate HBM VRM telemetry at MP2888B slave `0x26`, separate from
XRAY's existing Pico snapshot of the `0x25` rail. The cited tool's source
performs active voltage, timing, privilege and InfoROM writes. In particular,
it proceeds with timing writes after a voltage failure, can accept a previous
latched rail output as success for a new target, and has a claimed 1,320 mV
limit inconsistent with a 1,325 mV acceptance edge at a 1,300 mV request.
Those paths are neither XRAY control logic nor validated operating limits.
Any future `0x26` observation requires its own board/VRM identity, driverless
ownership, PMBus transaction audit and raw-versus-decoded telemetry record.

The source's InfoROM cleaner zeroes the entire non-header `RRL` payload and
flashes by default. A nonzero RRL byte is not evidence that the retired-row
record is dispensable. XRAY now provides an **offline whole-image IFR compare**:
it compares every raw byte, reports changes in object gaps separately, and
flags a nonzero-to-zero RRL payload transition without interpreting entries.
It cannot establish same-card identity; match sealed per-card backups first.
This adds no SPI writer, ECC claim or row-remapper authorization.

The [first-shot audit](project-docs/FIRST_SHOT_AUDIT.md) partitions retained
glitch logs by card, boot, shot number and conditioning/probe role. It detects
missing first shots and gaps, and deliberately leaves hit rate unknown because
a successful-settings collection cannot supply the failed-attempt denominator.
It does not operate a glitch controller or change the campaign defaults.

The [HBM SW-IFF review](project-docs/SW_IFF_HBM_REVIEW.md) is a separate,
offline eight-field pair hypothesis checker. It binds complete submitted
MAIN/RIR, the stock IFF interval and target mask arithmetic, then checks
submitted post-FLR and post-cold observations as **claims**. It does not
extend the permanent IFF allowlist, apply SW-IFF, establish healthy defective
memory, or authorize a later fuse write. Confirming memory, per-SM health,
ECC, Xid and long-run stability still needs same-die physical experiments.

## 153. 2026-12-20 public-source refresh and plan-policy intersection

The [dated exact-ref/source audit](research-evidence/upstream-refresh-2026-12-20.md)
queried all 45 tracked public Git references: 39 remained at the December 10
baseline, six advanced, and zero queries failed. Among the nine priority
fuse/glitch refs only CiMP advanced. The revised watch pins current remote
commits while preserving December 10 checkout hashes as historical baselines;
the 57 old checkout names are not represented as newly fast-forwarded source
trees. The public `Sacha-FALL/CMP-Pogo` and repeaterdroid HBM repositories,
tehroot SM-health gists, and locked ArchBench submodule were checked separately.

CiMP `d7a2332` includes [a combined Green/Yellow/Red/A100 plan and
BurnAll](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/tools/burn/vfi_burn.py#L913-L1026).
Its executable order is non-Red FF, factory columns, pure-Red FF, with
DEVIDA last. This is **99% source-code certainty** for that revision's order,
but **0% authorization** and no independent electrical or same-die cold
qualification for transplanting it into XRAY. A one-shot plan can satisfy a
logical Green target prerequisite without proving the target survived a cold
boot or that the next stage is safe. XRAY retains its separately rebased epochs.

CiMP's [December 16 column preflight](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/d7a2332a3aed758a2ead17917e49835702b8bd93/tools/burn/ffcheck.py#L663-L683)
rejects an ECC column when either row 6/7 bit 29 is set; it rejects a
row-remapper column when bit 29 is set or when both ECC bit-28 copies are not
already set and `col_ecc` is absent from the same plan. This rule has **99%
certainty as producer policy**, about **50% causal support** from the one
reported, confounded ECC/GSP failure, and **0% physical execution authority**.
It does not prove that bit 28 alone enables correction or that a simultaneous
ECC/remapper burn is safe. ffcalc `30f46ff` still generates remapper-only on a
synthetic ECC-locked baseline. Their source policies therefore have not
converged; XRAY keeps both column operations review-only. A new CiMP import
diagnostic reports whether a replayable plan would pass the current producer's
column preflight without changing its `B3/B4` physical meaning. The CiMP
importer still does not verify each FF `fields` label against changed bits;
its declared target and native policy flags remain false. A synthetic current
CiMP combined plan with 21 FF records and six columns imported losslessly,
including `B4` when supplied a separately reconstructed complete post image.

The new [a100-unlock-lite `8ba9301` geometry
code](https://github.com/sayhellotojungle/a100-unlock-lite/blob/8ba9301b4943b3a30178e84bb289bbd93ef23941/kernel/a100_unlock/cmp170hx.c#L63-L82)
supports volatile 40/64/80-GiB configuration pairs on native and burned CMP
identities; its post-RM PCIe ladder is a software continuation. The source
semantics are **99%** for those encoded pairs, but an explicit 80-GiB request
on eight observed partitions only warns and is **0% proof** of addressable,
healthy HBM. Its 512-MiB P2P microtest checks only three destination words,
and the new source does not establish full-range memory, FP64, P2P throughput
or ECC correction. The changed cmpunlocker tree adds HBM governor status
counters, not a fuse sequence. The additional CMP-Pogo documentation describes
contact and optional rail-sense setup without a measured timing improvement.

No FF/IFF/RIR coordinate, target, defect ceiling, seven-profile sealed
allowlist, live SW-IFF eligibility, or OTP execution authorization changed in
this release. The 20 December software update consists of dated source pins,
the source-policy diagnostic and synchronized comparison/runbook guidance;
no live GPU, glitch, SPI, VRM or fuse write was performed.

## 154. December 26 deep refresh: new tooling, unchanged 8 GB fuse map

The [45-ref refresh](research-evidence/upstream-refresh-2026-12-26.md) found
four advances and no errors. CiMP advanced 11 commits to `5ae5a44`; its frozen
8 GB planner/burner, FUSES, ALLSPARK and firmware are byte-unchanged. No new
physical 8 GB fuse coordinate or MP2888B vendor-bitfield decoding was established.
The two numerical hunter modules are now pinned under MIT in XRAY; 5,120
proposals/states matched native source. First-shot exclusion, distinct cliff
timings, lost/hot separation, overlap budgets and fallback bands are retained.
Stalled holds remain partial. Native fast3d can propose delay420 against
bound400, which XRAY refuses. Command voltages are not electrical measurements.

Source-derived new PCIe observations are BAR0 `0x88724` CYA size/write-enable,
`0x88DCC` BAR1 config, and source-specific REBAR `0x88BBC/0x88BC0` capability/
control. The 128-GiB source tuple is CYA=`0x31`, CFG=`0x8000000B`, size code17,
capability bit21. Confidence90% in exact source interpretation; no new local
readback. These are configuration observations, not fuses. Author-reported P2P
MATCH results lack raw immutable evidence; capability forcing alone previously
produced mismatching data. New offline review detects incoherent/undersized
apertures and keeps capability distinct from byte validation.

Version-bounded flat IFR EEN (112 bytes) odd parity of the first nonzero u32le
at object+8 requests ECC (confidence85% source interpretation), and IMG v1.0
device/vendor IDs are at object+24/+26 (confidence90%). Unknown versions and
exhausted EEN journals stay unknown. Neither EEN nor an ECC object proves
working hardware correction. Physical row6/7 b28/b29, VBIOS ECC expectations,
IMG metadata and post-cold functional validation remain separate prerequisites.
Per-card saved IFRs receive this review in backups/full reports.

New 10 GB native intake/FF/column/combined codecs independently replay supplied
plans. Source-derived keep-CMP/A100-40GB target reviews preserve GPC/PES/TPC and
FBP/child/raw-row defects plus exclusions and explicit unknowns. Capacity uses
4 GiB/FBP for that SKU, not the 8 GB model. Current source burn policy requires
**all columns** after A100 Pass1/cold/VBIOS, despite a stale standard-CMP FP64
docstring. Its direct RIR row0 `0x00950015` is a restricted `2082` source recipe,
not an 8 GB persistent-DSOV discovery and not a ported XRAY RIR executor.

The [three detailed audits](research-evidence/upstream-refresh-2026-12-26.md)
record coordinates, dates, source contradictions, confidence rationale and
test limitations. No live glitch/SW-IFF/VBIOS/InfoROM/RIR/OTP operation was run.
Offline 10 GB support does not extend the qualified live helper device IDs.

## 155. December 27 HBM auto-idle source: runtime evidence, no fuse discovery

`luannanxian/a100-hbm-auto` at `efffb69bfaeb7e9638652840a686ae8c8c881cf3`
(December 14) is an additional newly audited source outside the existing
45-ref baseline. The [full review](project-docs/A100_HBM_AUTO_REVIEW_2026-12-27.md)
and two source audits cover every file, with exact lineage and confidence.
It targets converted `20b5`, not stock `20c2` or `2082`/`20f1`; it changes
runtime PLL/refresh/privilege state, not fuses, VRM voltage or InfoROM.

Existing unicast FBPA addresses, PLL coefficient `+0x3c98`, permission `+0x3c7c`,
refresh `+0x2a0`, PLM `+0x168`, broadcast coefficient `0x0098bc98`, PRI fence
`0x001211fc` and TRAP31 PLM `0x0012277c` remain source-described runtime
recipes. They are not new safe-read authority. TRAP31 must already be open
for the loader's trap path; all-ones is a legitimate open PLM word and also
requires independent device/access validation. P2P shadow nonzero is not an
authenticated conversion identity. Confidence95% in shared runtime source
roles, no new electrical qualification or vendor VRM bitfield decoding.

The useful ideas are model-loading busy policy, per-session quiet thresholds,
and caching a sensor selector while reading fresh temperatures. Current related
cmpunlocker source instead requires a fresh per-card utilization/peer veto
because quiet PMU counters can occur under load. This source lacks that lease.
Other findings are preload ownership gaps, incomplete controller coverage,
unchecked/deferred restore, stale marker state and UNKNOWN-to-OFF script logic.
An actual-source C/MMIO simulation reproduced nominal378MHz on a permitted
MDIV2/busy_mhz0 profile rather than the advertised756MHz; no physical clock was
changed or qualified. The author's reported four-card averages at150W are
retained as observations, without raw sampled envelopes or ECC correction proof.

No live power backend, new MMIO allowlist, installer or upstream source was
imported into XRAY. Passive policy/fault inventory, profile/divider validation,
bound activity leases and full power/accuracy/recovery experiments are the
recorded follow-up work. Software remains4.6.4; this update adds research only.

## 156. December 27 SW-IFF/six-stack and remaining-question recheck

All45 tracked refs and nine priority refs remain unchanged; relevant extra
topic branches and issues are older material, not post-refresh progress.
The [new review](project-docs/SW_IFF_SIXSTACK_REVIEW_2026-12-27.md) reads all134
lines of the supplied `SW_IFF_6STACK_CHECK.md`, records its hash and confirms
the eight addresses, two-bit mask arithmetic and conditional38-word/start470
example. It does not establish universal placement or a healthy96GiB result.
The note describes a failed all12 case and claimed recovery; its successful
24-window example is hypothetical and referenced raw program/capture artifacts
were not located. Logical crossbar pair visibility is not physical HBM health.

The failed ffcalc one-word trial, public iff_apply's complete address/data
stock stream with reset, and CiMP's direct eleven-shadow probe are different
experiments. No later SENSE is inferred as a fix for the no-SENSE protocol.
Public iff_apply performs controller READs, so idle snapshots are not an
idle-only transaction trace. Offline exact-source mocks also expose ignored
wait/install failures and premature pointer activation; no writer was ported.
An all-ones E0 prerequisite is not universal across separately reported OTP
cases, and neither an FSM duration nor GFW1 establishes an electrical diagnosis.

Current Allspark is the December14 edition committedDecember16. Its proposed
D19/SR-IOV and full-block47/MSI-X effects are now acknowledged, with raw isolated
evidence still missing. DEVIDB ordering still conflicts. An older reported A30
fragment adds A/B20b7/20f7 and block81data0040; it is only72 FF rows, not full
MAIN/RIR, and does not identify P2P. Its failed capacity target has additional
topology/direction questions under the CMP source model, not a proven single
hardware failure cause. Native PCIe80 complete captures, ECC correction,
physical NVLink routing and electrical sequence qualification remain open.

The open-question and answer sheets are updated together. No new functional
code, MMIO allowlist, live SW-IFF, memory unlock or permanent target was added.

## 157. December 27 four-account source discovery

An [account-wide recheck](project-docs/ACCOUNT_WIDE_SOURCE_RECHECK_2026-12-27.md)
screened other public repositories, gists and relevant branches from `dalzyu`,
`darkmaniac7`, `kprinssu` and `Zagitta`, beyond the already tracked main
projects. Exact commit dates prevent an old hardware recipe from becoming
"new" merely because repository metadata changed. No newly evidenced GA100
fuse coordinate, SW-IFF activation rule, InfoROM field meaning or electrically
qualified OTP sequence was found. Consequently the target map, candidate plans
and execution eligibility remain unchanged.

`dalzyu/ga100-stress` provides independent workload ideas but does not prove
all expected SM IDs, every allocatable HBM address, a selected physical NVJPG
engine or ECC correction. `kprinssu/170tune` corroborates held-resident HBM
anti-alias testing already present in XRAY; its runtime clock setter and
restore logic are not qualified for import. `darkmaniac7/cmp-wiki-data` is a
dated, attributed cross-check index, while its `dsv41-flash-a100-recipe` is a
DeepSeek inference recipe rather than GPU flashing. Zagitta's selected BAR1,
reset and unmerged clock-switch reports improve failure classification, not
fuse attribution. A scoped public InfoROM wrapper names a PROM aperture and
ROM address-offset register, but supplies no new proven payload field and
must not turn missing object data into zero defects. These are source
observations, not live-card validation.

## 158. Per-card free-row arithmetic and the reserve boundary

The [twelve-card row audit](research-evidence/row-budget-audit-2026-12-27.md)
shows `B=488` in the retained captures but different FF frontiers `F=294..329`.
Nominal `B-F` therefore ranges from 159 to 194; after quarantining row 487,
the current zero append span `F..486` ranges from 158 to 193 rows **before**
the planned writes, recovery records and sixteen-row hard reserve. Earlier
zero holes do not replenish the append frontier. The eight later ffprobe
captures include MAIN and an IFF register but no RIR, so they cannot qualify
an irreversible route. The four earlier native MAIN+RIR views are historical
and still require a fresh exact-current capture.

Source review found that candidate plans check per-card `F`, `B`, target zero
words and recovery margin; the sealed compiler/backend previously accepted a
sixteen-element blank list without independently proving a contiguous usable
tail. Compiler, spec and runtime checks now require a contiguous stable tail.
Public-format round trips
and signed-plan validation remain review-only and do not imply this reserve.
No current per-stage check guarantees enough rows for all future epochs; a
cold rebase and new row budget are required before each later stage.

## 159. 29 December upstream delta: recovery and 10 GB pair status

The [exact-ref audit](research-evidence/upstream-refresh-2026-12-29.md)
found 43 unchanged and two advanced refs among 45, with zero remote errors.
Only CiMP's `00ae163` changes an unlock workflow. Its commit changes no 8 GB
fuse map, burner, firmware, physical coordinate or VRM profile; the other
advanced ref is unrelated inference-serving work. Thus no new 8 GB fuse
target or programming order is promoted.

CiMP now warns that a faulted, lost, killed or pending burn can leave row
state uncertain. XRAY treats this as a journal-first **uncertainty policy**:
stop controller access and retry, preserve powered state when electrically
safe, and obtain independent review before controlled cold recovery. The
journal's missing terminal event does not prove a particular row is partly
programmed. CiMP's own cycle warning is not a hard interlock, so its continuation
path is not imported.

The new CiMP 10 GB completion check considers FP64 and row-remapper
primary/redundant column symmetry. XRAY also reports ECC pair symmetry but
requires a complete 512-word image; absent rows are refused rather than
accepted as parity. A one-sided bit blocks XRAY from treating the pair as
finished. These
are raw source-coordinate observations, not ECC correction, remapping or
FP64 functional tests. 8 GB plans, Goldilocks electrical qualification and
permanent write authority are unchanged.

## 160. 29 December six-die single-pulse timing report

The [dated evidence note](research-evidence/single-pulse-six-die-report-2026-12-29.md)
preserves an owner-supplied, otherwise unattributed six-die claim near
`pulses=1`, `t_dip=+50 µs`, `delay≈117 µs`, `pw≈196 µs` and requested
`v_dip≈355 mV`. Its original timestamp, per-shot logs, firmware/VRM
binding and physical traces are missing. Pinned Pico source schedules its
first dip *command* at `t_dip−delay=−67 µs` and restore at `+129 µs`
relative to requested reset release. The reported “after release” wording
can describe only the intended rail effect, which is not measured here.
Requested 355 mV maps to VID57, nominally 356.25 mV, not a measured trough.

The older one-card Allspark account supports this candidate family; its
later 43-card model explicitly reports three-pulse successes by overlap.
The blanket “only one pulse” and “delay always dominates voltage” claims are
not established. XRAY's generic `delay_ns` cannot substitute for Pico's
rail-lead compensation. No live waveform default, unlimited repeat rule,
Goldilocks proof or burn eligibility follows from this report. Partial,
poisoned, timeout, link-loss and controller-uncertain outcomes still stop a
bounded campaign.
The separate hardware-inert `pico-timing-review` command calculates the
pinned source's nominal command schedule while marking the missing evidence;
it does not alter the generic campaign grammar or issue Pico commands.

## 161. 30 December console 2.0: plan, read, glitch and maintenance reconciliation

The [narrow source ledger](research-evidence/upstream-refresh-2026-12-30-console.md)
pins `portz3r0/pico-ga100vfi-console` at
`160ae9a518e1b96299ed14c429a21f5ecf0de369`, committed 2026-12-30
14:16:42 UTC. Only this repo was freshly reviewed in this addendum; the other
priority tips retain their December 29 observation dates. The
[line-level source audit](research-evidence/portz3r0-console-v2-audit-2026-12-30.md)
and [glitch audit](research-evidence/console-glitch-v2-audit-2026-12-30.md)
separate visible code behavior from absent native result artifacts. The public
release has no tracked tests, signed plan bytes, complete same-die pre/post/cold
MAIN/RIR captures, per-step journals or measured rail/reset waveforms.

**IFF and columns.** The source's exact SS0/SS1 four-word IFF proposal is
`484=0x082381fd`, `485=0x88888888`, `486=0x0823823d`,
`487=0x00000008`. A new XRAY typed-console append requires those four rows
blank and live IFF start 488; an already exact tuple needs no duplicate
append. Partial or foreign tuples refuse. This raises confidence in the *source target encoding*, not universal
row allocation, cold compute effect or post-A100 stability. The new source's
granular conventional-column diagnostics cover ECC row 6/7 bits 28 and 29,
SM_TTU row 2/3 bits 20 and 21, DP row 6/7 bits 26 and 27, row remapper row
48/49 bit 5, OpenGL row 6/7 bits 18 and 19, and VGX row 22/23 bits 19 and 20.
Primary/redundant mismatch and a spent or preexisting undo bit are field-level
refusals. Adjacent RIR collision checks matter. Row-remapper review must also
refuse if ECC undo bit 29 is set or ECC is neither active nor separately
planned; this does not prove that ECC correction works or that remapper is safe
with software ECC. There is still no isolated cold injection/counter test in
this public source.

**Plan and ordering.** The source sorts memory child FF blocks before their
parents and DEVID last *among FF records*. Its queue places IFF after those
FF identity records, so the phrase “DEVID last” is not a universal OTP order.
More seriously, `ga100_ff.py` allocates from a global blank FF suffix while
the normal `service.py` known-value queue permits per-block holes and bypasses
buffer, SM and revert-tail reserves. They are not equivalent admission rules.
The service also inserts all-zero whole-block targets at chain-1 blocks
9/26/27 based on private comparisons unavailable in the public tree. XRAY
retains separate topology, PCIe and identity epochs and does not silently
accept those records or reserve-bypassing row placement. Its append backend
remains narrow and no console plan gains execution authority through import.

**Captured state.** With locked DSOV, `guarded.py` can tolerate disagreement
in fixed rows 488–511 and label them untrusted. `service.py` drops that label
when it saves a bound `dump.json`, then marks the one-vector output stable.
XRAY round-trips those raw bytes but refuses a single-vector console saved
dump as an exact-current MAIN/IFF planning baseline, regardless of a
`read_stable` flag. The console's CFG1 `0x009a0204` table is useful as a
runtime geometry witness: on the same board stock `0x02449000` and a
software-unlocked `0x02779000` describe different configured capacities.
Neither value proves physical package density or addressability; XRAY keeps
defect/disable/effective topology and package-density provenance separate.

**Glitch and maintenance.** The new Hunt schedule, shot ACK, software timing
steps, near-miss sentinel and per-host-boot ledger are recorded as offline
diagnostics. The short one-pulse candidate is a board-unbound hypothesis; a
controller ACK is not a physical trough measurement. The source's poison
continuation and automatic short-pulse schedule are not XRAY live defaults.
InfoROM flat offsets 136/140 correspond to IMG+24/+28 only when the IMG
object begins at 112; XRAY resolves the object directory and reviews external
identity/EEN/ECC candidate files without flashing. The source's patcher is
GPL-2.0-only and stays external to this AGPL project. BAR resize, PCI
remove/rescan, OC/PLL controls, DKMS memory-clock changes, active InfoROM
flash and the quick OpenCL smoke suite are separate operational work, not
new fuse-map evidence. The console still assumes FF rows 222–487 and has no
public GA100PLN/Ed25519 parser. Its one-card ECC/HBM/SM outcome remains an
author report until complete same-die and functional evidence is supplied.

## 162. 30 December three-source live-path integration and physical boundary

The [source and date ledger](research-evidence/three-source-live-integration-2026-12-30.md)
compares the current console, dalzyu Pico and CiMP checkouts without treating
their distinct firmware replies, OTP pulse sequences or operation orders as
interchangeable. XRAY 4.8.0 now exposes separately gated live Pico, typed OTP
review/experimental execution, InfoROM/VBIOS, BAR1 and NVML maintenance
commands. The [capability matrix](../docs/LIVE_UPSTREAM_INTEGRATION_2026-12-30.md)
and [usage guide](../USAGE.md) describe their exact command boundaries.

The integration's tests are synthetic and exercise framing, source binding,
create-only artifacts, digest/identity checks, journal-before-command behavior
and refusal on ambiguous readback. They do **not** establish a measured
NVVDD trough, a successful `2080` hold, an electrically qualified OTP pulse,
post-cold fuse state, ECC correction, or any of the planned feature unlocks.
Console direct-column pulses require a GPIO19 strobe that the CiMP-style
direct-delta path does not supply. The two procedures are not cross-source
substitutes. A controller ACK or an imported third-party plan is not a burn
authorization. A missing or unresolved typed journal also blocks subsequent
execution until independently reviewed.

An independent BAR review corrected the Resizable BAR entry count to Control
bits 7:5, selected size to bits 12:8, and post-rescan placement to actual
BAR0/BAR1 resources with an exact BAR1 span. Direct memory-PLL and CiMP
Gen4/E1 writes remain outside the live release because XRAY's current kernel
contract cannot own those driver-coordinated register transactions; their
source procedures and the missing ownership/readback/cold-recovery gates are
recorded in the [maintenance guide](../docs/LIVE_MAINTENANCE_2026-12-30.md).
The GA100 `FUSECTRL.CMD` field is bits 2:0; current poison-first capture,
coherence checks and glitch qualification now reject command bit 2 as well.

## 163. 30 December live-path adversarial corrections and typed cold closure

The final 4.8.0 software pass added distinct, source-shaped operations:
Console GPIO19/EN direct-column, blank-FF inert-then-arm, and exact four-word
SS IFF pulses; CiMP column-only delta pulses and an explicit stock-held park;
offline CiMP E1/Gen4 and console memory-PLL register plans; and a read-only
typed OTP cold verifier. These are **synthetic-test coverage**, not an
electrically qualified fuse recipe. CiMP mixed FF/columns/red FF remains
review-only, as do Console DEVID identity FF, unknown FF blocks (including
chain-2 block 81), remapper, in-place IFF retarget and direct PLL/Gen4 writes.
See [OTP import](../docs/LIVE_OTP_IMPORT.md),
[typed cold verification](../docs/LIVE_TYPED_OTP_COLD.md), and
[volatile source plans](../docs/CLOCK_PCIE_SOURCE_PLANS.md).

The typed verifier deliberately separates the held `DSOV=0` MAIN suffix from
the signed cold MAIN suffix. It rechecks the exact held capture hash, signed
tool/backend digests and detached author/reviewer signatures, expands Console
FF into two physical pulse records, validates the one-shot journal and final
in-session image, then requires an operator-attested complete power-cycle record
and a helper-certified two-pass 512-row MAIN/eight-row RIR post-cold capture.
The exact signed post-cold PCI identity is used. The result is conditional on
truthful power attestation and shows row persistence only; no-op replanning and functionality tests are still
needed before another epoch. No real typed post-cold specimen was available
for this code pass.

Three release-critical software corrections were made after independent
review: the Resizable BAR count uses Linux's Control bits 7:5 (not 5:3),
the Pico shot ledger fsyncs each intent before controller I/O, and CiMP UF2
extraction archives the literal reviewed commit rather than mutable `HEAD`.
All XRAY live CLI write paths now cooperate on one host lock before their
per-route locks. Independent tools remain outside that exclusion and the
userspace BAR ownership race remains. A `revert=1` Goldilocks classification
describes the logical GPU state after firmware has returned the rail to
PWM-VID; it does not mean PMBus stock-held rail control. The separate CiMP
park command reestablishes and checks that hold before recovery PCI access.

## 164. 30 December independent cold-evidence and host-exclusion audit

The first typed cold verifier could accept a held `DSOV=0` image as a supposed
post-cold capture if its physical MAIN words already matched the intended
target. The corrected verifier checks the native capture's UTC root generation
and target-card start against the attested power-on time, requires their actual
producer order, and requires cold `DSOV=1` in both MAIN and RIR controller
envelopes for a post-cold `20c2`. The older v3 blank-FF cold verifier has the
same chronology check and the `20c2` DSOV check. Both
revalidate the condition when reopening a receipt. These checks reject stale
captures; they do not instrument the power rails or independently establish
that the operator's power-loss statement is true. The post-cold functional
tests remain separate.

The typed read-only OTP preflight now takes the same host lock as live Pico,
OTP and maintenance actions before its per-device lock, preventing two XRAY
commands from overlapping controller reads with a voltage shot. The Pico
ledger and per-run journal now fsync their file and parent directory entries
before a shot can reach the controller. An external process that does not take
XRAY's lock can still race the userspace BAR mapping; kernel-owned PCI
transactions remain the architectural answer. Firmware flashing continues to
rely on an explicit operator assertion that the card is parked; XRAY has not
measured the rail or qualified that assertion for a live board.

## 165. 31 December Console 2.1 operational update

The [nine-ref read-only check](research-evidence/upstream-refresh-2026-12-31-console.md)
observed Console commit `18d36920e896ccbff45aea7e720834c9bfede17f` and
no change in the other eight priority Git refs. The [source reconciliation](../docs/UPSTREAM_RECONCILIATION_2026-12-31.md)
is scoped to the single Console 2.1 commit after `160ae9a`. The changed files
add sustained memory/FP64 workload tests, multi-boot system logs, private
support case data, a 300/325/350 W driver ROM override choice, and a core
clock ordering correction. The commit does not change the fuse map, FF/IFF
planner, OTP executor, InfoROM patcher, Pico firmware, glitch transport or
BAR maintenance code. **No new fuse coordinate or irreversible sequence was
discovered in this update.** Confidence in that Git-diff statement is 99%; it
is not a claim about unpublished hardware results.

XRAY 4.9.0 independently adds a bounded, opt-in CUDA HBM-retention/FP64
consistency diagnostic, summary-first Xid/AER/journal observations, a private
host support ZIP without raw backups or log messages, and an exact-image
offline review of the six Console power override records. The ROM review
reproduces all 300/325/350 W wire records and driver option text, with the
1,024-byte option limit, but does not install them. The pinned 1 MiB A100 ROM
hash is `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`;
the two identical embedded 0x42400-byte VBIOS images start at raw `0x5e00`
and `0x65e00`. Console virtual offset `0x40c2d` maps to raw `0x46a2d` and
`0xa6a2d`, where the **original** low/default/high values are
150/300/300 W. Its first record is the desired **after-image** of
100/300/300 W, not a missing preimage. The virtual checksum byte at
`0x423ff` maps to raw `0x481ff` and `0xa81ff`. Applying all six records in
order to each embedded image makes the full 0x42400-byte additive checksum
zero after record indices 1, 3 and 5 for 300, 325 and 350 W. This strongly
supports the exact-ROM byte mapping and source record arithmetic, with 99%
confidence by bytewise tests. It does **not** show which copy the live driver
loads, whether the override is accepted on a particular card, or whether the
board can safely sustain its new high power limit. Those questions remain
unqualified. XRAY has a separate experimental host-stage route that requires
an exact current-kernel initramfs, fresh double NVFlash backups, and archive
byte closure of six records plus the driver option. It does not reload the
driver, change the power limit, establish die UUID while unbound, or prove
which image the bootloader and NVIDIA driver use. Post-load checks can observe
the driver option and the 100 W/selected-maximum NVML range; they do not prove
board power safety. No live host stage was run in this source-integration pass.

XRAY's volatile NVML path now stages a requested clock above the current
maximum: set the current maximum first, apply the selected offset, re-read
NVML's maximum, and issue the final clock only if the new live maximum admits
it. Synthetic tests cover refusal when the maximum fails to move. A driver
acknowledgement is not frequency-under-load or long-run stability evidence.
The optional stress workload requires an exact BDF/UUID, idle-owner checks,
observed power limit and thermal sampling; its memory coverage is restricted
to allocated bytes, and FP64 consensus cannot detect every correlated error.
It does not establish hidden-SM health, ECC correction, NVLink routing, MIG,
media capability or post-cold unlock persistence. No live GPU stress or
350 W board qualification was performed in this source-integration pass.

## 166. 1 January 2027 Console 2.1.1 delta and XRAY 4.10.0 boundary

The public Console advanced from `18d36920` to `f0b199bd` in seven commits.
The exact [source ledger](research-evidence/upstream-refresh-2027-01-01-console.md)
and [integration audit](project-docs/UPSTREAM_RECONCILIATION_2027-01-01.md)
identify all changed files. Confidence is **99%** that this public diff adds no
new fuse coordinate or physical GA100 descriptor: neither fuse-map catalog nor
Pico firmware changed, and the changed controller/InfoROM logic was inspected.
This does not exclude private research after the public tip.

`CTRL_PLM` (`0x008200f8`) can be *attempted* as a volatile controller-access
mask when source-observed bit 4 is set. Confidence that Console implements
this code path is **100%** by direct source reading. Confidence that it safely
opens all cards is **below 50%** without an exact-card electrical trace. A
partial mask with a successful `FUSEADDR` latch is address-latch evidence only,
not proof that `CMD_READ` or OTP programming works. XRAY's new typed helper
operation is disabled by default, unbound-only, and never issues a fuse
command; its returned mask and snapshot-validity flags must be read literally.
The normal two-pass 512-row MAIN/RIR capture remains a separate command-read
test. The OTP append backend still requires `CTRL_PLM=0xffffffff`.

The never-write floor now rejects physical rows 0/1, FF words with bit 5 set,
and IFF WRITE_DW targets `0x823824` (row remapper override) and `0x823808`
(Quadro override). Confidence in the source's exact software prohibition is
**100%**; confidence that this list exhausts dangerous targets is **0%**.
Typed direct option-column bit 5 is unaffected. XRAY enforces the floor in
plan/queue import and again before experimental typed OTP dispatch.

The source's P2P tail view writes `EN_SW_OVERRIDE=0` temporarily while
reading rows 488–511. Confidence that this is an operational write is
**100%** from source. XRAY uses its existing double-pass physical MAIN image
for offline startup/P2P interpretation and does not add that store to passive
read. P2P fuse interpretation is **conditional** on a complete valid IFF
suffix; it does not demonstrate trained links or traffic.

The source's Hunt bridge workaround clears PCI Command `0x0400` as “SERR#”.
That mask is INTx Disable; SERR# is `0x0100` (`PCI_COMMAND_SERR`). Confidence
in the bit mismatch is **100%** against the Linux PCI definitions. XRAY only
emits a read-only exact-ancestor snapshot and proposed masked deltas/rollback;
it does not silence bridge errors during a campaign. The current source also
does not restore its bridge edits before reboot.

Console now scans 24 FBPA PLL instances because partition zero may be off.
Confidence in the 24-entry source algorithm is **100%**; confidence that a
given card's active PLL can be safely changed is **unqualified**. XRAY's v2
offline PLL review requires all 24 observations and active-multiplier
agreement. Its historical partition-zero-only v1 input remains importable
with an explicit blocker. The source's native aligned 32-bit BAR store also
replaces its earlier `struct.pack_into`; XRAY's narrow userspace append
transport now uses the same store shape. No claim of electrical waveform
qualification follows from this software change.

Driver ROM overrides now have a source-stated minimum NVIDIA driver 615.
Confidence that the new public source enforces a numeric threshold is **100%**;
confidence that every 615+ driver accepts the override on this board is
**unproven**. XRAY additionally refuses unknown/malformed versions and binds
the installed module and post-load observed version.

The new two-flash ECC InfoROM reset is a **source hypothesis**: remove EEN/ECC,
flash, then restore EEN plus blank ECC, because one blank ECC flash reportedly
retains old lifetime counters. Confidence in the source's proposed sequence
is **100%**; confidence in physical effect, safety and power-loss recovery is
**below 50%** without same-die native before/after IFR and counter evidence.
XRAY provides only a byte-preserving offline two-stage image/review bundle;
live execution returns `EOPNOTSUPP`. The source's driver-hold creation can
fail without aborting, so that behavior must not be copied.

Console's HBM temperature path reads FBPA `+0x3cbc` DATA latches. XRAY retains
its **read-to-advance** classification; temperature decoding accepts separately
supplied maintenance samples with exact-card provenance rather than treating
that latch as an ordinary passive register. Full physical validation of the
new paths remains open: no held `2080`/converted `20b5` specimen, electrical
waveform, cold recovery, HBM/ECC stress or independent reproduction was added
by this software merge.

## 167. 2 January 2027 Console 2.1.2 delta and XRAY 4.11.0 boundary

Console advanced from `f0b199bd` to `6afdf815` in three public commits.
The [source ledger](research-evidence/upstream-refresh-2027-01-02-console.md)
and [adversarial reconciliation](project-docs/UPSTREAM_RECONCILIATION_2027-01-02.md)
record the exact changes. Confidence that this diff contains **no new fuse
coordinate, Pico firmware, OTP waveform or independently proven burn sequence**
is **99%**: the changed files and `ga100_ff.py` were compared against the
previous tip, and the new row-description module uses existing field tables.
The remaining 1% allows for a missed implication in the changed source; it
does not suggest a hidden new map.

The new row-description UI is useful for review, but its prose is not physical
truth. Console overlays journaled burn words on a later physical scan, which
can conceal a contradiction, and its FF supersession key retains payload bits
instead of using `(chain, block)`. Confidence in both source behaviors is
**100%** by direct code inspection. XRAY 4.11.0 adds a separate offline row
classifier that never overlays history, uses the FF address as its replay key,
requires explicit card selection from multi-card captures, and certifies a
physical image only from two agreeing complete 512-row passes. Its named
fields remain observation labels; the chain-1 positions 146 and 371 are an
ambiguous NVJPG/OFA pair, not independently validated feature switches.

Console's keyless legacy journal reconciliation can clear malformed-journal
doubt after a later matching `verified` event. Confidence is **100%** for the
reproduced source-code case, but no claim is made about every possible live
journal. XRAY's strict chain treats a malformed line as permanent uncertainty
for that attempted execution; a focused regression prevents later terminal
events from downgrading it. Any uncertain pulse still needs exact-card physical
readback and cold evidence.

The new Console Hunt helper checks the immediate upstream link before BAR0
access, then broadens PCIe error suppression on ancestor bridges. Its
`quiet_link_errors()` result is discarded before subsequent shots, so a failed
mask application need not stop the campaign. It still clears PCI Command
`0x0400` as “SERR#”, although SERR# is `0x0100`. Confidence in these code
paths and bit mismatch is **100%**. XRAY instead checks reporting-capable
ancestors root-first before kernel endpoint config/BAR access and refuses a
reported-down bridge before a read-only endpoint-config snapshot. Links with
no DLL Link Active reporting remain **unknown**, and no software precheck can
guarantee the link stays up during a shot. XRAY does not apply the broad host
bridge masks or claim host-crash prevention.

Console now exports raw saved-crash records and hardware-error text in support
bundles. XRAY adds bounded pstore filename/content hashes to private host
`system-diagnostics support-collect` bundles while omitting raw crash text by
default. An empty or unavailable
pstore is never proof that no crash occurred. The visible XRAY console version
and on-disk source SHA-256 are provenance aids, not signatures or write
authority. Console's new blacklist/initramfs sync, direct memory-clock lowering,
normal-restart ECC instruction and InfoROM flash progress remain source
behaviors without new same-die physical, functional or recovery evidence.
