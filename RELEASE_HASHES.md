<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# 170HX-XRAY 4.11.0 public source identity

## 2027-01-02 Console 2.1.2 integration (current)

`portz3r0/pico-ga100vfi-console` advanced from `f0b199bdb0c44999f9668da016d5604b67c6fa0f`
to `6afdf81594f35ce2d0d6761694eb0aa8ee5c449b` in three public commits.
The [source ledger](R&D/research-evidence/upstream-refresh-2027-01-02-console.md)
and [dated reconciliation](docs/UPSTREAM_RECONCILIATION_2027-01-02.md)
record the 20 changed files and individual claims. No newly established fuse
coordinate, Pico firmware, OTP waveform or cold-persisted conversion specimen
entered this source range.

XRAY 4.11.0 adds offline MAIN row annotations with explicit multi-card
selection, a measured FF boundary input, strict two-pass 512-row certification
and no burn-history overlay of physical truth. Its kernel helper 4.4.0 checks
reporting-capable upstream links root-first before endpoint PCI/BAR access;
the read-only bridge snapshot refuses a reported-down link before endpoint
config reads. Host support collection now inventories bounded pstore hashes
without exporting raw crash text. The offline web console displays the
on-disk frontend version and source SHA-256 without granting execution
authority. A regression covers a malformed legacy journal line that Console's
new keyless reconciliation can incorrectly downgrade.

The broad 2.1.2 ancestor-bridge error masks, live InfoROM/ECC/flash claims,
blacklist/initramfs UI, self-updater and memory-PLL write path were not
imported as automatic operations. The source still clears PCI Command
`0x0400` as “SERR#” although SERR# is `0x0100`; its Hunt path can continue
after a per-shot bridge-mask failure. XRAY keeps host bridge mutation and the
two-stage ECC InfoROM reset review-only. No live GPU, glitch, PCIe bridge
write, InfoROM flash or fuse program ran in this integration.

The Linux 6.12.116 Debian module and ABI-6 layout test passed on `ai-ws`.
One working-tree module build had SHA-256
`ffce0cdfaea6d346a2b14f7f67e239026cb416f2bf595c6f553a0904230b379d`;
the fresh public-clone build had SHA-256
`902fc174fc57695b7d1989867fc0f7010c848437c9bab4925dc48d8167455051`.
The source and ABI checks passed; these module binaries are not byte-identical.
Changed kernel lines pass the Linux 6.12 clang-format style. Ruff `E9,F`,
Mypy, Pylint errors-only and Bandit medium/high passed. Semgrep `p/python`
and `p/c` reported three existing `0700` directory-permission findings in
unchanged frontend lines; `0700` restricts those directories to their owner.
The full workspace suite passed 1,602 tests on Python 3.9 (18 expected
skips) and 1,602 on Python 3.15 (8 expected skips) before the final bounded
row-input reader; its subsequent 41 focused row/bridge/system tests, Mypy,
Ruff, Pylint, Bandit and Semgrep checks passed. The exact public-review clone
at `76efcf6b3f99f57f72a8b43e92aedb026ba2e54b` restored the locked
ArchBench submodule, passed the public release integrity gate, and passed
1,603 tests on Python 3.9 and 1,603 on Python 3.15 (126 skips in each; the
public clone lacks private external research checkouts). Its 244 Python files
passed Mypy and Ruff `E9,F`; its separately built kernel module passed the
ABI-6 layout test. The final documentation-only commit changes no tested
code. Its exact source identity and checksum closure are verified separately.

| Indexed regular files | Root manifest entries | R&D Markdown | Gitlinks | `SHA256SUMS` SHA-256 | `R&D/SHA256SUMS` SHA-256 |
|---:|---:|---:|---:|---|---|
| 782 | 780 | 344 | 1 | `a9350ac57d9a95bdcf842bbdc1b337045e4ab872ee37778398269f57bc8bb07f` | `6b444c69a356debf8f827d4604f3e20e93be602b234bb402fd41243f563c8372` |

## 2027-01-01 Console 2.1.1 integration (previous)

`portz3r0/pico-ga100vfi-console` advanced from `18d36920e896ccbff45aea7e720834c9bfede17f`
to `f0b199bdb0c44999f9668da016d5604b67c6fa0f`. The reviewed range has
seven commits across 17 files. A second exact-ref query during release work
still returned `f0b199b`. The source adds no newly proven fuse coordinates or
new Pico firmware. The [dated reconciliation](docs/UPSTREAM_RECONCILIATION_2027-01-01.md)
and [source ledger](R&D/research-evidence/upstream-refresh-2027-01-01-console.md)
record the individual changes and their evidence limits.

XRAY 4.10.0 adds a disabled-by-default typed kernel controller-mask/address
latch probe, strict never-write guards, complete-row startup/P2P and SM
observation, 24-partition HBM PLL review, a driver 615+ gate for host ROM
override staging and requested NVML offsets, aligned native-u32 BAR store,
read-only ancestor-bridge error-mask review, and offline two-stage InfoROM ECC
reset review. The bridge review corrects Console's `0x0400`/SERR# mismatch.
The InfoROM reset remains execution-ineligible; XRAY's separate single-image
InfoROM flash path does not imply a qualified two-stage reset. Source-specific
GUI and self-update behavior are documented without weakening XRAY's release
gate.

No live controller access, GPU workload, bridge mask, memory PLL store,
InfoROM flash, glitch or fuse program ran in this integration. The typed ioctl
was compiled and ABI-tested, but not loaded or exercised against a GPU. Its
address-latch result is distinct from a proven controller read or burn window.
Live thermal sampling remains a stateful maintenance action; offline candidates
do not prove a fresh reading from the same die and boot.

Pre-release software validation: the complete suite passed **1,580 tests**
on Python 3.9 (18 expected skips) and **1,580 tests** on Python 3.15 (8
expected skips). Ruff `E9,F`,
Mypy across 242 Python files, Pylint errors-only, Bandit medium/high and
targeted Semgrep `p/python` passed; Semgrep found zero results in eight changed
source files. `UNLOCK_PLAN.md` generated contract, exact-ref manifests,
R&D mirrors and both checksum manifests passed. The Linux 6.12.116 Debian
module and ABI-6 layout test passed on `ai-ws`; the final module SHA-256 is
`fa9565151c7ebf5c1d5711911bfb6b03462a7d3b9045fd5d404144beb2c78349`.
Changed kernel lines pass the Linux 6.12 clang-format style; clang-tidy passes
the ABI host test. The complete module clang-tidy audit is not claimed.

| Indexed regular files | Root manifest entries | R&D Markdown | Gitlinks | `SHA256SUMS` SHA-256 | `R&D/SHA256SUMS` SHA-256 |
|---:|---:|---:|---:|---|---|
| 775 | 773 | 341 | 1 | `5b3242b7bea85fa1210d76539c912764c1075fe324a9b450c8e031f056fba1a2` | `565e76ebb773c9fce5110d1f9030dce4aee53217109d921b6694c8fc3047a5be` |

## 2026-12-31 Console 2.1 integration (previous)

`portz3r0/pico-ga100vfi-console` advanced from `160ae9a` to release 2.1.0
commit `18d36920e896ccbff45aea7e720834c9bfede17f`. The exact diff adds
stress testing, multi-boot system logs, support data, 300/325/350 W driver
ROM override choices and a two-stage clock/offset order. It does not change
the fuse map, glitch transport, OTP executor, InfoROM patcher or planner.
All nine priority refs still matched their reviewed tips at final drift check;
the 45-ref broad manifest was validated without new remote claims. The
[dated reconciliation](docs/UPSTREAM_RECONCILIATION_2026-12-31.md) and
[source ledger](R&D/research-evidence/upstream-refresh-2026-12-31-console.md)
preserve the exact scope.

XRAY 4.9.0 adds an optional exact-card CUDA HBM/FP64 stress diagnostic,
bounded read-only host-log and backup inventory, a private summary-first
support ZIP, exact-ROM override record review, an experimental guarded host
stager with post-load range observation, and the two-stage NVML clock path.
The host stage has synthetic tests but has **not** been run on a GPU host.
It does not reload the driver or raise a power limit. UUID while unbound,
bootloader-selected initrd, loaded driver VBIOS bytes, and board power safety
remain unproven. No GPU workload, host override stage, VRM, fuse, SPI or
InfoROM write was run during this release.

The complete Python suite passed **1,542 tests** on Python 3.9 (17 expected
skips) and **1,542 tests** on Python 3.15 (7 expected skips). Ruff `E9,F`,
Mypy across 237 indexed/new Python files, Pylint errors-only, Bandit
medium/high and targeted Semgrep `p/python` passed; Semgrep found zero
findings in eight affected source files. The CUDA worker is clang-formatted
and compiled on ai-ws with CUDA 13.5 `nvcc` from source SHA-256
`d53c04dc86081462faf97347c2e272a22d744babfc4a2f5d80ce2d74e1bf3dba`;
the temporary binary SHA-256 was
`e921acf6e7a91aecd2f9977db250602c15832a8f563787ecbbb92bdfdd7eea80`.
It was not executed on a GPU. The available LLVM 19 clang-tidy cannot parse
CUDA 13.5 headers, so its CUDA audit is toolchain-blocked rather than passed.
The generated unlock-plan contract, self-test, registry audit, documentation
mirrors, public provenance boundary and both checksum manifests passed.

| Indexed regular files | Root manifest entries | R&D Markdown | Gitlinks | `SHA256SUMS` SHA-256 | `R&D/SHA256SUMS` SHA-256 |
|---:|---:|---:|---:|---|---|
| 754 | 752 | 334 | 1 | `5564618bb69dcbfbb5508890a8961e620ed8864b873852a56860e762e951a65f` | `02e07f5a6cecff2318b0c9776c3026a4ac061bf621b49bd5319c725ef609e2eb` |

## 2026-12-30 three-source live-path integration (previous)

The public console, dalzyu Pico and CiMP sources are pinned at
`160ae9a518e1b96299ed14c429a21f5ecf0de369`,
`f342d996c02b63a09430febb7a725c271ef13591`, and
`00ae163296bfd2f23e58e493fc73ee523fb99a0b`; all three `main` tips were
rechecked on 2026-12-30. XRAY adds source-specific
Pico transport, CiMP UF2 flashing, typed console/CiMP plan review,
experimental CiMP direct-column and console GPIO19 direct/FF/SS IFF paths,
and a read-only typed journal cold verifier. InfoROM/VBIOS, BAR1 and NVML
routes are separately guarded. Full CiMP burn-policy parity, live identity
FF, memory PLL and Gen4/E1 writes, and physical qualification remain open.
No GPU, VRM, fuse or SPI write was run during this release. The
[R&D ledger](R&D/research-evidence/three-source-live-integration-2026-12-30.md)
and [capability matrix](docs/LIVE_UPSTREAM_INTEGRATION_2026-12-30.md) retain
the source and validation limits.

Final software validation in the evidence-bearing development tree: Python
3.9 passed **1,490 tests (17 skips)** and Python 3.15 passed **1,490 tests
(7 skips)**. The fresh public GitHub clone with ArchBench restored passed
**1,490 tests (124 skips)** on each runtime. The additional public skips are
explicitly conditioned on retained hardware/candidate evidence absent from
the distributable tree; the clean-checkout verifier passed again after those
tests. A separate Linux container passed
all **25 Pico transport tests**. Full Mypy passed 226 source/test files; the
required Ruff `E9,F` set, Pylint errors-only, and Bandit high-severity scan
passed. Semgrep `p/python` found zero findings in eight new live modules.
The generated unlock-plan contract, self-test, registry audit, documentation
mirrors, public provenance boundary, and both checksum manifests passed.
No live hardware path was exercised. The source-shaped pathways remain
electrically and physically unqualified; the typed cold receipt depends on
truthful operator power attestation and cannot certify feature function.

| Indexed regular files | Root manifest entries | R&D Markdown | Gitlinks | `SHA256SUMS` SHA-256 | `R&D/SHA256SUMS` SHA-256 |
|---:|---:|---:|---:|---|---|
| 734 | 732 | 328 | 1 | `ad00f36a9380b9705bbb1afaa40349f6998d17147ee68d3b047e621b5c3c8cab` | `559fcec92fc8431052af488319f8f494c620a18bd7b06fe751920cecc3f0a53f` |

## 2026-12-30 pico-console 2.0 reconciliation (previous)

The public `portz3r0/pico-ga100vfi-console` source is pinned at
`160ae9a518e1b96299ed14c429a21f5ecf0de369`. The dated source and glitch
audits inspect six commits since `5575e2d`; all nine priority upstream refs
were rechecked with no tip drift. The new offline compatibility paths review
typed SS0/SS1 and grouped master-plan artifacts, native option columns,
runtime HBM CFG1, complete InfoROM candidate deltas, and retained Pico shot
receipts. Source claims and imported confidence labels do not grant physical
burn, flash, voltage, clock or BAR-write authority. The console's GPL-2.0-only
InfoROM patcher is kept external to this AGPL tree.

Frontend **4.7.0** adds source-shaped tests for direct-column rebasing and
the distinct optional-group baseline, TTU/DP serialized undo-bit semantics,
IFF-tail row trust, SS tuple collision, and candidate byte-delta refusal.
The final full Python suite passed **1,380 tests with six expected skips**;
135 focused Python 3.9 tests also passed. Changed Python paths passed Ruff,
Mypy and Pylint errors-only; new offline modules passed Bandit. The
generated-plan contract and checksum manifests passed their checks. No live GPU,
voltage, PMBus, reset, SPI or OTP operation ran during this integration.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 697 | 695 | 1 | `09cefbe6fa03ebb6b1350a6ff4c1db0b186ab3d5cf1bddd381d11c4bf99e3e27` |

The R&D archive contains 321 Markdown files; its manifest SHA-256 is
`c1a8c27894b8b7a376e2c27c06088114ab546683bfec9c009ad4b0c2f01bd7d2`.

## 2026-12-29 single-pulse timing review (previous)

A newly supplied six-die claim motivates a separate hardware-inert Pico
timing review. Its original author, date, shot log, firmware/VRM binding and
measured waveform are absent. The pinned public firmware schedules the
reported first dip command at −67 µs and restore at +129 µs relative to
requested reset release; requested 355 mV encodes as VID57, nominally
356.25 mV. Those are source-command calculations, not measured rail edges
or a validated Goldilocks profile. The later Allspark multi-pulse evidence
prevents promoting one pulse as a universal default.

Frontend **4.6.6** adds `pico-timing-review` to the hardware-inert glitch
CLI. It accepts pulse count and Pico-specific timing fields, reports omitted
profile evidence, issues zero pulses, and always leaves burn eligibility
false. It neither changes the generic campaign grammar nor adds a live Pico,
PMBus, reset or OTP transport. The evidence and limits are in
`R&D/research-evidence/single-pulse-six-die-report-2026-12-29.md`.

Offline validation: 67 focused Python tests passed with one expected skip,
covering the new command, glitch bench/adapters, CiMP replay and generated
plan contract. Mypy on changed source/tests, Pylint errors-only, Ruff
E9/F63/F7/F82, generated-plan check and Git whitespace checks passed.
No live GPU, voltage, PMBus, reset, SPI or OTP operation ran.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 686 | 684 | 1 | `37f62cefb428b6da78ffe82724a890115a2dd69db5c93ee3d5205282453a9bfc` |

The R&D archive contains 317 Markdown files; its manifest SHA-256 is
`ed73ee6f0618f00c0b57fd865c79e6e240f9518431b14cfe7525373b0d5b8655`.

## 2026-12-29 exact-ref refresh and interrupted-journal hardening (previous)

The broad watch found two advances among 45 tracked refs and the priority
watch found one among nine; after review and pin updates both returned all
current with no remote errors. CiMP advanced to `00ae163`, adding 10 GB
column-pair completion checks and interrupted-burn warnings. Its 8 GB fuse
map, burn core, Pico firmware and physical targets did not change. Anemone's
other advanced commit affects inference serving, not XRAY hardware paths.
The source audit is in `R&D/research-evidence/upstream-refresh-2026-12-29.md`.

Frontend **4.6.5** requires a complete 512-word image for 10 GB ECC, FP64
and row-remapper primary/redundant review. Backend **1.1.2** quarantines
exceptions after live setup, rejects a terminal state on the wrong journal
event, and treats incomplete journals as unresolved. The CLI reports an
ambiguous hold for missing, invalid or nonterminal execution journals and
for raw runtime exceptions, without guessing physical row state. Source
format imports remain review-only. No GPU, voltage, PMBus, SPI, volatile
write or OTP operation was performed in this refresh.

Validation: the full Python suite passed **1,336 tests with six expected
skips**; the final focused CLI, plan-contract and 10 GB suite passed 45 tests
with one expected skip. Mypy passed changed source and test files in separate
module groups, Pylint errors-only and Ruff E9/F63/F7/F82 passed, and Git
whitespace and generated plan-contract checks passed. The full suite began
before a lint-only frontend local-variable edit; the affected focused tests
were rerun after it.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 683 | 681 | 1 | `a3573bbfd6e5c1f7c07c59fd63694b14b5af43006d3d07247fcbff98339a3524` |

The R&D archive contains 316 Markdown files; its manifest SHA-256 is
`66bb0a9ec82bb2bb59b019ec456bd848e34de4f9763414811473805ca1fe6f41`.

## 2026-12-27 finite FF row-budget hardening (previous)

The candidate planner is 0.6.3, the sealed compiler is 0.6.1 and the
experimental append backend is 1.1.1. A twelve-card historical capture audit
found FF frontiers from 294 to 329 with observed IFF start 488. Under the
current row-487 quarantine, those cards show 158–193 contiguous zero append
rows before any proposed operations, recovery records or reserve. The later
eight MAIN-only captures lack RIR; none of these captures authorizes a burn.

The planner now counts only the stable contiguous tail and refuses recovery
outside it. Compiler, independent spec and runtime recompute the operation,
recovery and sixteen-row blank reserve budget from complete images, rejecting
old zero holes and rows beyond the stable prefix. The route still requires a
fresh cold capture and replan for every later epoch; a single-stage plan does
not reserve the entire conversion route. Public-format imports remain
review-only. No GPU, voltage, SPI or OTP operation was performed.

Offline validation: 1,321 Python tests passed with six expected skips; the
focused row/plan suite passed 142 tests with two expected skips. Mypy passed
the four touched source files; Pylint errors-only, Ruff E9/F63/F7/F82, the
generated plan contract and Git whitespace checks passed.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 675 | 673 | 1 | `1e65fe14ffe9cfdfcd8f794f5c531ff2c0b6616bc59d0402de69fe428602bd20` |

The R&D archive contains 314 Markdown files; its manifest SHA-256 is
`a4116d95053207d423c804c66316dfb0c57d029cea561a5ac6d8d136a18ef192`.

## 2026-12-27 four-account source discovery (previous)

Public repository and gist inventories for dalzyu, darkmaniac7, kprinssu and
Zagitta were checked beyond the tracked projects. Exact branches, dates and
selected source paths add workload, InfoROM-backup and failure-diagnosis
observations, but no new qualified GA100 fuse coordinate, SW-IFF activation,
OTP sequence or execution authority. The new source recheck is synchronized
between `docs/` and `R&D/project-docs/`, with the functional-validation guide,
runbook, R&D index and source manifest updated. This is documentation only;
software remains 4.6.4, and no GPU or irreversible action ran.

The functional code baseline remains `7b8ce9b` with its earlier 1,316 tests,
118 expected skips, 134 ArchBench tests and 201-file Mypy pass. This update
requires public-source boundary/hash verification; those historical test
figures are not presented as a fresh hardware or full-suite run.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 674 | 672 | 1 | `151bbc3a8f6bc5722b45986db8ed8f64a13a235a176583b0cfd3f53f01143e8e` |

The R&D archive contains 313 Markdown files; its manifest SHA-256 is
`198e72b552243bc3f8fa1b1a06d7c8c16746a49f61a6cd93c1fae5cf16260007`.

## 2026-12-27 SW-IFF, six-stack and open-question documentation recheck (previous)

The renewed exact-ref checks found45/45 tracked refs and9/9 priority refs
unchanged with no errors. Extra source branches/issues and the supplied
134-line six-stack note refine protocol/evidence classification but provide
no newly qualified hardware route. Two detailed source audits, the consolidated
review, public mock/ref evidence, open questions, answers, comparison, credits
and runbook were synchronized. No functional source, helper ABI, read allowlist,
plan target or execution eligibility changed; software remains4.6.4.

Actual-source offline mocks distinguish ffcalc's one-word negative attempt
from iff_apply's full instruction/reset stream, reproduce38-slot arithmetic
and identify ignored failures/58READ transactions. A selected A30 fragment
adds a reported A/B pair and block81 value, not a complete nativeA100 image.
December14 Allspark's proposed capability attributions are acknowledged without
promoting their physical confidence. This audit remains at the read-only
source/evidence level; no hardware procedure, reset, controller, voltage
or fuse operation was executed.

The independently tested code baseline remains `7b8ce9b` (1,316 tests,
118 expected skips;134 ArchBench tests;201-file Mypy). This documentation-only
change requires public-source boundary/hash verification, not new hardware tests.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 672 | 670 | 1 | `14e803d6ac1655dd6afdb52c4511846d58dcb3ab713228e868d13a340fee1c17` |

The R&D archive contains 312 Markdown files; its manifest SHA-256 is `2d94f7cf961a79a7f3d715f060bf981fad1c3537320ab4183a58ffd116e85f3b`.


## 2026-12-27 a100-hbm-auto research update (previous)

Documentation-only audit of `luannanxian/a100-hbm-auto` at `efffb69` (December
14), including every source/script/service file, exact lineage, two detailed
audits and a consolidated review. It adds no executable code, driver module,
hardware read allowlist or operating target. Software remains 4.6.4 and report
producer 0.8.2. The complete functional validation of commit `7b8ce9b` remains
the code baseline: 1,316 tests (118 expected skips), 134 ArchBench tests,
Mypy across 201 files and release admission. This documentation update requires
fresh public-tree boundary/hash verification, with no repeat hardware test.

The audit compiled actual upstream `hbm.c` with strict userspace MMIO stubs
and reproduced a divider-dependent lower nominal clock. Three Python helper
experiments used fake files and a fake thermal callback. No GPU, NVAPI,
module/service installation, runtime clock/voltage change or fuse operation ran.
Reported power figures remain author observations without raw sampled envelopes
or independently reproduced ECC correction and stability.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 662 | 660 | 1 | `630d78b9434898b39fcbe873d8bebc235cdc048f9bfd3096b49ae49fad7ba1a3` |

The R&D archive contains 309 Markdown files; its manifest SHA-256 is `5b1d5ccc729e915c0398aee1f5ebc1c6ea0cc497f3041c09fb735b83a7c3ab58`.


## 2026-12-26 source audit, finalized 2026-12-27 (previous)

45 tracked refs were checked, four advanced, and refreshed broad/priority
watches returned NO_CHANGE with no remote errors. The 11-commit CiMP delta
adds a 10 GB engine and hunter/InfoROM/UX work; its 8 GB map, frozen planner,
burner and firmware are unchanged. Extra cmpctl and CMP-Pogo sources were
reviewed with exact hashes and contradictions retained in the dated audits.

Frontend 4.6.4 adds native 10 GB plan replay/route targets, pinned MIT pure
numerical hunter replay, version-bounded EEN/IMG inspection and BAR1/P2P review.
Report producer 0.8.2 reviews saved IFR bytes and explicitly records partial
decoding. Operational admission retains reviewed 0.8.1 compatibility. The
observation helper ABI and seven sealed execution classes are unchanged.
No live GPU, voltage, PMBus, VBIOS, InfoROM or OTP write was performed.

Focused validation passed 29 native 10 GB codec tests, 14 strategy tests,
six IFR semantic tests, ten PCIe/P2P tests, three adverse I/O tests, 50 full
report tests and 46 operational UX tests. All 62 new codec/strategy/IFR/P2P/I/O
tests also passed on Python 3.9. Numerical source differential matched 5,120
proposals/states; actual native pure plan differentials reproduced complete
synthetic POST images for both a 3-FF/six-column plan and a 29-FF/38-field plan.
Independent review fixes cover phase inversion, forbidden Gen2 mutation,
asymmetric FP64, missing IFF boundary, special-file reads and zero active HBM.
The first development-wide run exposed an obsolete fast3d expectation and an
unsynchronized report-version marker; the focused corrected paths passed.

Promotion requires the final exact commit to pass release admission and the
complete Python suite from a fresh public GitHub clone with locked ArchBench.
Ruff E9/F, Mypy, Pylint and Bandit gates apply to the final source. Historical
Semgrep findings are not a clean finding set. No C source changed; the prior
Debian 6.12.122 optional OTP-contract export limitation remains unresolved.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 658 | 656 | 1 | `abbeae305544b07b07af6ab9c80e8fe776c2880589f99c6a57d1068a9f56f149` |

The R&D archive contains 306 Markdown files; its manifest SHA-256 is `86b5cb5c3edfe48a4c2c568d5d3f2df257adc7a9c6bc2147b377944d64baefc3`.


## 2026-12-20 upstream refresh and CiMP policy diagnostic (previous)

The December 20 exact-ref check found six advanced refs among 45 tracked
sources and one advanced priority ref among nine, with no remote errors. The
updated source watches then returned `NO_CHANGE` on all 45 and nine current
pins. Their broad manifest keeps each December 10 checkout hash as a separate
baseline. The dated public R&D note audits CiMP's combined plan and
ECC/remapper guard, the changed software-unlock and driver trees, and the
unchanged fuse/Pico/console references.

Frontend 4.6.3 adds a read-only CiMP `d7a2332` column-policy diagnostic to
its format importer. A current synthetic 21-FF/six-column plan replayed to
the same complete post image. A shape-valid remapper-only plan can still be
imported as physical bytes, but the report now says current CiMP would
refuse it when ECC prerequisites fail. `B3/B4` never imply feature effect or
write authority. CiMP FF `fields` labels remain a documented producer-policy
parity gap. XRAY's candidate targets and seven sealed execution classes did
not change. No live GPU, glitch, voltage, SPI or fuse operation occurred.

The local Python suite passed 1,253 tests with six skips. Ruff E9/F, Mypy
over 189 files, Pylint errors-only, and Bandit high-severity gates passed.
Semgrep reported 14 findings in unchanged code paths; none is in a changed
line, and the scan's zero exit status is not recorded as a clean
finding set. The public review clone passed release admission, but a Python
test then scanned ignored kernel build artifacts created by the Linux build.
The provenance test now scans the exact Git-indexed parent and ArchBench
source files, so build order cannot change its result. Standard kernel
modules and OTP object targets compiled on Debian ARM64; the optional OTP
contract module failed at modpost because that kernel does not export
`shmem_file`. This is a build limitation, not evidence of an executable OTP
path. A fresh public-clone validation of the corrected test is required
before promotion.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 633 | 631 | 1 | `7ef77159bffc7fcb2ad295cc960e500d0a0df5360f64058fe59ab15a4a72a29f` |

The R&D archive contains 302 Markdown files; its `SHA256SUMS` SHA-256 is
`032074406224bee3d583e730bb0a6207c85236b6aa6af83bd47bde37ffa86d75`.

## 2026-12-15 HBM/InfoROM diagnostic update (previous)

Frontend 4.6.2 adds three offline review paths: per-boot first-shot glitch-log
audit, fixed-field HBM SW-IFF capture review, and whole-byte InfoROM comparison.
The retained `repeaterdroid/cmp170hx-hbm-vhbm-timings-remapper` source is
audited at commit `b6c2b169a58e6f784fd44aeb2b467e1da6e6a70c`. Its HBM
power/timing, BAR0 clock, and InfoROM flash control paths were not imported.
The new reviewers have no hardware transport; no fuse or volatile-write
eligibility changed. The R&D archive, runbook, README, usage and credits were
synchronized with this exact candidate.

The complete XRAY Python suite passed on local Python 3.15.3 (six skips), as
did focused first-shot, HBM SW-IFF, InfoROM backup/compare and public CLI
tests. Ruff E9/F, Mypy across 189 first-party Python files, Bandit high
severity for the new paths, and full Pylint errors-only passed. The generated
unlock-plan contract and diff checks passed. No live GPU, glitch, SPI, VRM
write, power change or fuse operation was performed. A fresh public checkout
and release-admission check are required before promotion.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 628 | 626 | 1 | `f12ff7b574a0ca08d2cd25ed9b7a2ef3d3860437c12d9c34db9e7e553fc44af0` |

The R&D archive contains 301 Markdown files; its `SHA256SUMS` SHA-256 is
`93afd55936e6e8d0948d43c3627664c06eee878b2fda29fd3e738ef6514dd796`.

## 2026-12-15 evening source and field-report review (previous)

This documentation-only candidate records the 19:43 CET upstream ref check,
CiMP's first-shot hunter change, and seven newly supplied field documents.
It adds evidence-graded SW-IFF, defective-HBM, Gen1-recovery and glitch
telemetry notes. The reported post-cold defect-marked 80-GiB result is not
promoted into XRAY's conservative permanent planner. No XRAY code, source
watch pins, fuse coordinate, physical write grammar or execution authority
changed; frontend and component versions remain 4.6.1 and their prior pins.

The focused public-release, unlock-plan, SW-IFF and glitch-bench tests passed
(76 tests, one skip), and the generated unlock-plan contract check passed.
A fresh public checkout and release admission gate are required before this
candidate is promoted.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 615 | 613 | 1 | `ae3bdd6a3b15dbbf604f4a10a636f9c9b22b51d89f9072c74f412c0254d11eaf` |

The R&D archive contains 298 Markdown files; its `SHA256SUMS` SHA-256 is
`ff34901a2aba9598b8db05318f06cf5e160b61c012f590b1895751452768b3d8`.

## 2026-12-15 upstream source refresh (previous)

The public source now includes a dated read-only audit of all 45 checkable
upstream references in the 10 December watch, a machine-readable exact-ref
result, and review of the new CiMP ECC/media/UI commit plus relevant omitted
hardware and burn branches. No XRAY runtime, planner, glitch firmware, fuse
coordinate, burn sequence or execution authority changed. Frontend and
component versions remain 4.6.1 and their prior pins. The new CiMP
per-FBPA ECC read is recorded as a candidate diagnostic, not as evidence of
functional correction or burn eligibility.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 613 | 611 | 1 | `b5b40d2f64eea6461b96f9308a3113c758817c8484d087ff4fbed7184892ff58` |

The R&D archive contains 297 Markdown files; its `SHA256SUMS` SHA-256 is
`e016e738567d049c4e43a0fa3f6d63851671d2d8b43bbebdfbd295b055d3a29b`.

## 2026-12-13 research-only field-note update (previous)

The public source now retains the owner-supplied 71-card Goldilocks/yield
aggregate and an ECC/row-remapper warning in dated R&D notes, with cross-links
from the runbook, glitch-bench guide and answer sheet. The aggregate's
arithmetic was checked; its author, original post, individual attempts,
waveforms and functional outcomes have not been independently verified. The
warning and prior one-die adverse report do not isolate remapper causality.
No source code, glitch default, planner eligibility or irreversible authority
changed. Frontend and component versions remain 4.6.1 and their prior pins.

The focused glitch, ECC-policy and public-release tests passed (43 tests), as
did the generated unlock-plan contract check. A fresh public checkout and the
release admission gate remain required before promoting this document-only
candidate; the preceding 4.6.1 C/Python validation below applies to the
unchanged implementation, not to new physical evidence.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 611 | 609 | 1 | `1b5ca92362bb6188fa8325f7ae3047f8e2df6ebe7e05da14aa1cc6ea6804365d` |

The R&D archive contains 296 Markdown files; its `SHA256SUMS` SHA-256 is
`c2f195e9359d7f6fde0e8de4d0f74e85ecf8a728c8d1d7adb921decf7440c27d`.

## 2026-12-12 frontend 4.6.1 typing and C validation (previous)

The public frontend reports **4.6.1**. The first-party Python production and
test modules received type corrections and annotations for the checked
`mypy --check-untyped-defs` scope. The Linux helper sources were brought into
the pinned Linux 6.12 formatting policy; the C build, host-test and static
validation scope belongs to the frozen-candidate release record. These source
changes do not establish any new GPU or fuse-write authority. The candidate
planner remains 0.6.2, and the Linux helper, ArchBench submodule and hardware
protocols retain their separate versions.

The final source passed the complete 1,228-test XRAY suite on Python 3.15.3
(6 skips), Python 3.14.11 (6 skips), and Python 3.9.25 in an isolated
public-only container (117 skips where private companion fixtures and Linux
facilities were absent). The unchanged pinned ArchBench submodule passed its
own 134 host tests on Python 3.15.3. The generated unlock-plan contract,
XRAY self-test and register audit passed. No live GPU, glitch, flash or OTP
action was performed for this release.

One genuine C defect was corrected: thermal identity comparison previously
included four implicit tail-padding bytes of the ABI struct. It now compares
the defined identity fields and reserved bytes; a compiled C regression
accepts differing padding while rejecting a changed device or reserved byte.
Python 3.9 compatibility fixes replace `int.bit_count()` in the Danylo plan
review, tolerate its earlier rejection of invalid CIB1 timezone spelling in
the test, and avoid closing a synthetic HTTP error without a response stream.
Script imports now have one canonical package path, allowing a single Mypy
invocation to check all 182 tracked first-party Python files without errors.

The final static gates passed: Mypy `--check-untyped-defs` on 182 files,
Ruff E9/F, Pylint errors-only, Bandit high-severity, Python 3.9 grammar,
Python compileall, and pip-audit on the pinned cryptography requirement.
Semgrep reported 24 triaged advisory matches in Python and three Linux-macro
parse warnings; its permission matches recommend weakening intentionally
private `0700` directories, and its SHA-1 matches refer to MediaWiki metadata
or fixtures rather than a security decision. Full Ruff and Mypy strict remain
legacy advisory debt, not release gates.

The C matrix passed GCC 14 and Clang 19 kernel builds with `W=1
KCFLAGS=-Werror` against Debian Linux 6.12.118-1 source/config, Sparse C=2,
GCC and Clang host ABI/model/journal/CIB1 tests, exact Linux clang-format on
all kernel C/H, and CUDA 13.5 `nvcc` compilation of the diagnostic source.
Clang-tidy's kernel analyzer/core checks found no remaining source defect;
broader bugprone checks retain advisory warnings. Checkpatch on changed kernel
files reported zero errors, 31 style warnings and 81 style checks. Clang-tidy
could not parse CUDA 13.5 vendor headers with the available Clang 19, so the
CUDA tidy gate is unqualified; the NVCC compile was compile-only.

| Clang-built module | SHA-256 |
|---|---|
| `170hx_xray.ko` | `7fd7b49e20c57d3a626b580ebc3ed2241712b0120cc1d4b00a0506ce0546441c` |
| `170hx_xray_therm.ko` | `39f7a32c02e5da4fad392eb91e5216175c7b8d63d40dbfe0682ce974c735ebcb` |
| `170hx_xray_otp_contract.ko` | `3acc80191d661c0beec4cdb99419228975c060f2ad56515279c05065a9e67c32` |

These are build-instance hashes; embedded build paths make kernel module bytes
path-dependent. The source package is identified by the manifests below.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 609 | 607 | 1 | `dfc0db2d0c1c6a1ad53e81ea7452b2b7dcb279c881f13ab5215d925e23bcea14` |

The R&D archive contains 294 Markdown files; its `SHA256SUMS` SHA-256 is
`dfb94a97949143229a8b7f92cb0f1eb591e50e01237e572ed7b273838c827753`.
A fresh GitHub clone with the locked ArchBench submodule restored passed the
public release admission check both before and after testing. In that
public-only checkout, XRAY passed 1,228 tests on Python 3.15.3 with 118
expected skips, and ArchBench passed 134 host tests. Mypy on all 182 files,
Ruff E9/F, Pylint errors-only, Bandit high-severity, the generated plan
contract, self-test, register audit, Clang kernel builds and C host tests also
passed from the clone. The public-only skip count does not replace the local
fuller fixture runs above. These hashes bind source bytes, not authorization
or hardware behavior.

## 2026-12-12 frontend 4.6.0 and identity/PCIe question correction (previous)

The public frontend reports **4.6.0** in place of 4.5.0. README version text
and the generated `UNLOCK_PLAN.md` contract, including its R&D mirror, were
refreshed to match. The candidate planner remains 0.6.2, and the Linux helper,
ArchBench submodule and hardware protocols retain their separate versions.
This version change adds no decoder, planner, glitch, flash or OTP execution
behavior. Earlier dated validation records preserve their historical labels.

The public open-question and answer sheets now distinguish Allspark's
`DEVIDB`-after-flash proposal from CiMP's paired pre-flash proposal under its
claimed stock strap. Neither has a matched isolated cold-card proof of a
required order. For `MAGIC_D`, the documented CMP `0x16680000` example and
native A100 `0x00200000` shadow value differ at bits 19, 22, 25, 26 and 28;
only bit 25 has the identified Gen4-disable meaning here. A native SXM40 MAIN
read gives chain-2 block 81 data `0x0020`, while retained CMP images give
`0x0040`; no P2P attribution or native PCIe80 MAIN/RIR image follows. A
targeted CiMP refresh reached `b0af266`, whose last update changed hunt and
telemetry code rather than the fuse writer or physical evidence. These are
source and evidence-boundary corrections, not new burn authority.

The post-bump Python 3.15.3 regression suite passed **1,227 tests with five
expected skips** in 345.194 seconds. The generated unlock contract check,
Ruff critical E9/F, Mypy on both backup modules, Pylint errors-only on the
frontend and backup modules, Bandit high-severity, and XRAY self-test passed.
The R&D source review passed independently. No live hardware capture or
irreversible action was part of these checks.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 609 | 607 | 1 | `48f0d661fb28a2687904c5c52b6b2dc4629924427aeae054e684729c6e01b0ca` |

The R&D archive contains 294 Markdown files; its `SHA256SUMS` SHA-256 is
`98417131b9d262f1f907595dd3cc6a26796d750db5e9665f9b611d857a084e03`.
These hashes bind source bytes, not authorization or hardware behavior.

## 2026-12-12 per-card backup capture and open questions (previous)

XRAY's opt-in `full-dump` backup path now keeps each live card in a separate
private directory with caller-supplied serial, two-pass fuse-row fingerprint
when qualified, and current BDF. It materializes qualified MAIN/RIR images,
conditional IFF decode, named BAR/shadow observations, PCI config/VPD, and
separate NVFlash IFR/VBIOS and Pico MP2888B profile artifacts. Each requested
area has an explicit coverage status; interrupted accessory exports retain
their partial bytes. Verification replays the card-private image, IFR and VRM
bindings and refuses contradictory completion claims. The public R&D questions
now ask for same-card IFR/SPI/VRM evidence rather than treating an export as a
complete physical backup.

NVFlash IFR/VBIOS and Pico PMBus capture require an explicit semantic-read
maintenance request. The live NVFlash and Pico paths have not yet been run on
the target hardware; the Pico result is a selected live-register snapshot, not
controller NVM, and the NVFlash `.rom` may not be a full SPI image. A supplied
serial or Pico-port mapping is a caller claim, not hardware attestation. No
glitch, flash, volatile write or OTP qualification changed.

The stable Python 3.15.3 regression suite passed **1,226 tests with five
expected skips** in 270.162 seconds. The focused full-dump, IFR and VRM suite
passed 42 tests. Python 3.9 grammar, Ruff critical E4/E7/E9/F/B023, full Ruff
lint/format for the new standalone modules and tests, Mypy for the two new
modules, Pylint errors-only, Bandit high-severity and `git diff --check`
passed. Semgrep reported three private-directory `0700` chmod findings; the
suggested `0644` mode is unsuitable for card backups, so those findings were
triaged as false positives. No live hardware capture was part of these tests.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 609 | 607 | 1 | `a2e319bf18e59be8ce385332672c4d7b520977fddc8ebed837ac996e4a01e09f` |

The R&D archive contains 294 Markdown files; its `SHA256SUMS` SHA-256 is
`8c76f2cc334f1e39fa85f5bc787d6624f1708a96819288309100b4cf6797fb70`.
These hashes bind source bytes, not authorization or hardware behavior.

## 2026-12-12 native A100/CMP comparison and bounded firmware trace (previous)

A recovered native A100 SXM4 40-GB primary capture adds one complete
512-word MAIN controller-read pass, shadow apertures and raw IFF words. A
separate native PCIe 80-GB capture supplies shadow/MMIO values only. The
native image and two retained CMP images differ at chain-2 block 81 while
their block 77 words and rows-490–511 IFF suffix match. The physical
meaning of block 81, native RIR corrections, and a complete PCIe80 A100
MAIN/RIR baseline remain unknown. Both A100 shadows and four CMP captures
have ECC_LTC/DRAM feature-readout bits set, so those bits alone do not
demonstrate working ECC.

A bounded CMP/A100 HULK static trace shows both `DEVIDA` and `DEVIDB`
enter an identity-entry comparison. It does not prove a B-only conversion
effect or any OTP order. XRAY now decodes the two ECC readout bits and
cross-checks an imported public A100 dump's named IFF interval against its
row scan. The cross-check remains explicitly unauthenticated and
non-plannable; the `20b5` shadow-only file is rejected as a MAIN input.
The public R&D archive includes the current open questions, answer sheet,
primary-dump note and bounded binary note. The live irreversible ioctl
remains `EOPNOTSUPP` and no physical qualification gate changed.

The full Python 3.15.3 regression suite passed **1,202 tests with five
expected skips** in 228.404 seconds. The focused registry, contract,
decoder and native-import suite passed 34 tests with one expected skip.
Ruff E4/E7/E9/F, Python formatting for
the new test, source-manifest coverage and `git diff --check` passed.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 603 | 601 | 1 | `7416401f0048e3feef504cd08bf8bfccdb7658513ee39976e6bc92a36b0d1c33` |

The R&D archive contains 293 Markdown files; its `SHA256SUMS` SHA-256 is
`ed5b4657ea9ff521d29347fe17e3236a931b2e63a40e3d17a67d3d5f572fc9a6`.
These hashes bind source bytes, not authorization or hardware behavior.

## 2026-12-12 public-plan grammar and exact-kernel trust boundary (previous)

The December 12 Allspark answer matrix remains the bounded candidate account
for native chain-2 block 81, `MAGIC_D`, ECC/DP, DEVIDB and NV_P2P. The new
format pass closes two false grades: detected unknown members in ffcalc, CMPGlitch,
ga100-ff-tools or CiMP plans no longer earn decoded-state `B3` or physical
`B4`, and a v1 GA100DMP carrying an inserted IDV2 frame cannot earn a v2
DMP-to-PLN binding grade. These are source-container corrections, not new
field coordinates or fuse-effect validations.

An exact-host hardware-inert probe built and loaded on ai-ws Debian
`6.12.116+deb13-amd64`. The generic `crypto_sig` API was present, but its
`ed25519` provider lookup returned `-ENOENT`; the module was unloaded without
GPU access. Kernel trust consumption remains fail-closed. No rooted key,
rollback floor, trusted clock, persistent journal, electrical qualification,
held `2080`, converted `20b5` or cold-recovery evidence was established.
The live OTP ioctl still returns `EOPNOTSUPP`.

The final Python 3.15.3 suite passed **1,198 tests with five expected skips**
in 288.145 seconds. The pinned-source native provenance gate passed 22 tests
with zero skips, and focused compatibility and binary-artifact suites passed.
Ruff E9/F, Python formatting for the changed parser files, and
`git diff --check` passed. All 321 local links in the changed compatibility,
roadmap and new evidence documents resolve. The R&D archive contains 288
Markdown files;
its `SHA256SUMS` SHA-256 is
`3cc4894717e27a8185cb6d895bff881e7506fb4efb9dddf7f6304456ebb1dcda`.
These hashes bind source bytes and do not authorize a hardware action.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 597 | 595 | 1 | `0349322f01722321eb0b9bca6f3f7b3a4fc61c20e14c1b38df059ccd35894530` |

## 2026-12-12 Allspark boundary, trust continuity and route refresh (previous)

The dated Allspark guide supplies candidate Gen4, ECC/DP and DEVIDB answers,
plus an unmeasured P2P IFF retarget proposal. It does not identify native
chain-2 block 81, establish a whole-word `MAGIC_D` map, provide native
ECC/DP/IFF physical rows or isolate DEVIDB. The public answer matrix and
runbook record those limits without promoting a fuse target.

The host-only continuous trust guard now preserves revocations for retained
keys across one keyset rotation. The hardware-inert paired journal model
refuses orphaned journal/anchor state before a new session and allocates its
post-read image outside the kernel stack. The offline epoch tracker accepts
a separately signed, same-state baseline refresh after long validation;
its signed proof binds the original stage capture, exact campaign, route and
card. Two initially found provenance gaps were fixed and independently
retested. None of these changes authorizes a hardware command.

The final Python 3.15.3 suite passed **1,194 tests with five expected skips**
in 236.024 seconds. Sixty focused route/validation/host-continuity tests,
the Linux 6.12.116 hardware-inert host fault test and KUnit object build,
macOS Clang ASan/UBSan fault test, Ruff critical E9/F, Pylint errors-only,
Bandit high-severity and `git diff --check` passed. The live OTP ioctl still
returns `EOPNOTSUPP`; no held-state, electrical or cold-recovery claim changed.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 593 | 591 | 1 | `125ed4b612985691782f1123ae477a500a152c5922d3c8464050a70d433d65e2` |

The public R&D archive has 285 Markdown files. Its `SHA256SUMS` SHA-256 is
`218ddee883ec27eef7f69fbece747a3e6133d3125a8be9eabbf41bd284f4c429`.
These hashes bind source bytes, not hardware behavior. The remaining ordered
roadmap gates stay open.

## 2026-12-12 MAIN, typed-IFF, owner and route evidence correction (previous)

Four software-level reviews narrowed earlier claims and closed fail-open
paths. GA100DMP-to-GA100PLN binding now states its MAIN-only scope and
withholds a `B4` grade when protected-column `RCHK` coverage is incomplete.
The hardware-inert CIB1 typed-IFF parser now refuses active unmapped
`SET_FIELD` commands that Python target replay already refused, including a
previously accepted fully rehashed artifact. The fake kernel owner model
refuses same-object initialization after an open or poisoned command. The
feature-stage planner requires all active supporting coordinates known, so a
mapped route component cannot hide another included unknown target.

The owner Python 3.15.3 suite passed **1,189 tests with five expected skips**
in 217.831 seconds. Phase-1 artifact/adversarial tests (44), Phase-2 CIB1
tests (60), and Phase-6 feature/CLI/report tests (88) passed. The Phase-3
Linux host model test passed under GCC, Clang, AddressSanitizer and
UndefinedBehaviorSanitizer; KUnit objects and the updated CIB1 host/kernel
objects compiled against Linux `6.12.116+deb13-amd64`. Ruff critical E/F,
Pylint errors-only, Bandit high-severity, checksum checks and `git diff
--check` passed. A valid signature still gives no execution authority. No
real owner, persistent poison, electrical interlock, SW-IFF effect, full HBM
validation or OTP safety follows from these changes; the live irreversible
ioctl remains `EOPNOTSUPP`.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 591 | 589 | 1 | `6ba538b2ca6fe35061bc389884cd95d8e5c808370b51437f91c3a3604836db55` |

The public R&D archive has 283 Markdown files. Its `SHA256SUMS` SHA-256 is
`c20c10ddd8a8ba7e6d69c8351f4569bfded27257ea92996906fe5ffa86651f47`.
These hashes bind source bytes, not hardware behavior. The remaining ordered
roadmap gates stay open.

## 2026-12-12 Allspark MIG catalog correction (previous)

A source check of the dated 18–20 November Allspark guide found that its
80-GB conversion discussion lists the 40-GB A100 MIG profile names.
NVIDIA's current A100 supported-profile table gives a different 80-GB
catalog. The R&D answer matrix and runbook now record that distinction and
retain the need for an exact-card profile query, create/use/destroy test, and
post-reset memory-geometry validation. This is a documentation correction;
no fuse, glitch, SW-IFF, OTP or MIG hardware authority changed.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 586 | 584 | 1 | `4de605dfec23d1b8225436b4cd630620aa808a347b1c2b8b84638403bffea42a` |

The public R&D archive has 279 Markdown files. Its `SHA256SUMS` SHA-256 is
`2a8cb440d8b302d6b650b22fc8ab15cc5bfe4277f83ef6bc417409ab28594c06`.
These hashes bind source bytes, not hardware behavior. The remaining ordered
roadmap gates stay open.

## 2026-12-12 Wiki stability, plan parity and live read checkpoint (previous)

This checkpoint makes the CMP Wiki capture recheck File upload metadata at
the end of acquisition and makes its archive verifier reject traversal and
symlink members through bounded no-follow reads. A fresh 456-page,
38-upload capture completed and verified with zero drift. Python v3 plan
validation now agrees with the CIB1 encoder/reader on four all-zero core
binding digests across five typed kinds. The loopback operational API gains
an explicitly enabled, authenticated and CSRF-protected PCI/power/owner
preflight. Its default remains offline and it performs no CUDA workload.

The HBM diagnostic now checks exact-UUID compute owners again after CUDA
context release and downgrades an unshared `PASS` if a new owner or query
failure appears. Two real seven-pattern, 64-MiB CUDA-allocatable runs on one
`20c2` card reported `PASS` with zero mismatches; the later run had zero
visible compute owners in both endpoint snapshots. A separate exact-source
HTTP smoke returned `BLOCKED` on one occupied card and `PREFLIGHT_CLEAR` on
another. The raw local JSON and complete Wiki snapshot are retained outside
the public tree and bound by hashes in the R&D notes. These are bounded
reads and a small data test; they do not prove full 64/80/96-GiB HBM, ECC,
glitch, SW-IFF, electrical programming or OTP safety.

The owner Python 3.15.3 suite passed **1,184 tests with five expected skips**
in 225.063 seconds. Focused Wiki (46), v3/CIB1 (77), HBM (32), and
operational UX (45) suites passed. Ruff E4/E7/E9/F, Pylint errors-only,
Bandit high-severity, formatting for the changed files without pre-existing
whole-file debt, `git diff --check`, and the public private-reference scan
passed. The previous committed `xray_operational_ux.py` and
`tests/test_cib1_c_parser.py` already had Ruff whole-file formatting debt;
the new changes do not create it. The live OTP ioctl remains `EOPNOTSUPP`,
and physical acceptance gates remain **NO-GO**.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 586 | 584 | 1 | `f8a0b588094cb692b21f6b8efc6745fa703db69da1a6e3c90b2d4e1becf4bbc6` |

The public R&D archive has 279 Markdown files. Its `SHA256SUMS` SHA-256 is
`a862644e9672f540379258ad34350c7425afeeb76d53f7f292599a2569399fa1`.
These hashes bind source bytes, not hardware behavior. The remaining ordered
roadmap gates stay open.

## 2026-12-12 source-native range, trust boundary and occupied-GPU preflight checkpoint (previous)

This checkpoint reconciles a pinned CMPGlitch custom-range dump with its
all-captured-row chain decoder while preserving the distinct ga100-ff-tools
loader-only grammar. A fixed source-native registry covers the new producer
test. The C host trust reader now accepts the same inclusive 1-TiB signed
review-evidence size boundary as Python. The opt-in HBM integrity diagnostic
adds a fail-closed exact-UUID compute-owner preflight, an explicit shared-owner
override, and direct mutable/immutable CUDA transfer-adapter tests. Its normal
mutable-chunk path avoids an extra full-chunk host copy.

The exact final HBM script bytes, SHA-256
`191bf5ce373b68e1aaaf66dcc7af5b92973de0cfa4adf88b816fe01f4037f493`,
ran on a Linux host at 04:03:50 UTC. The selected CMP 170HX reported a
150-W power limit and one other compute owner, so `--preflight-only` returned
`BLOCKED` before any CUDA context or memory workload. The Linux driver-symbol
and five-device enumeration preflight is recorded separately. No live HBM
integrity, full physical map, ECC correction, glitch or irreversible operation
is claimed.

The owner Python 3.15.3 suite passed **1,173 tests with five expected skips**
in 263.660 seconds. The source-native/format focused set passed 42 tests; the
HBM fake-CUDA and preflight set passed 28. Ruff critical E/F and changed-file
format checks, Pylint errors-only, Bandit high-severity, `git diff --check`,
and the public private-reference scan passed. A first full-suite run exposed
an unregistered producer test and a loader-versus-dump B3 distinction; both
were corrected before the passing rerun. The live OTP ioctl remains
`EOPNOTSUPP`, and physical evidence gates remain **NO-GO**.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 582 | 580 | 1 | `785889a468b06e0238496b689407afda7b460b2dbf991f0904f873f9a549e796` |

The public R&D archive has 275 Markdown files. Its `SHA256SUMS` SHA-256 is
`6ed8c52f950bcdde222ccfb0b86556ad6bd64d6449ea1ccd14a338ea7755a484`.
These hashes bind source bytes, not hardware behavior. The remaining ordered
roadmap gates stay open.

## 2026-12-12 compatibility, trust, journal and HBM checkpoint (previous)

This checkpoint closes one strict CiMP in-memory JSON round-trip defect,
rejects host-only root policy/floor drift during key rotation, and adds a
hardware-inert paired journal/anchor commit model with eleven fault cuts. An
opt-in, exact-GA100-BDF CUDA HBM test now holds all requested allocations and
checks full-span address-keyed data and page markers. Its independent review
found and drove fixes for interior-only aliases, unsupported GPU labels,
output-name races and host-memory failure. The runner has **not** been run on
the occupied CMP cards; it proves no full physical HBM map or ECC correction.

The owner Python 3.15.3 suite passed **1,158 tests with five expected skips**.
The HBM fake-CUDA subset passed 20 tests. The paired-sink C host test passed
under strict warnings; the trust host suite and paired-sink fault model also
passed their focused and sanitizer checks. Ruff parse/name checks, Ruff full
E/F on the new HBM files, Pylint errors-only, Bandit high-severity, and the
public private-reference scan passed. KUnit and real CUDA HBM testing were
not available on this macOS host. No electrical measurement, live kernel OTP
admission, irreversible operation or cold recovery is claimed; the live OTP
ioctl remains `EOPNOTSUPP`.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 577 | 575 | 1 | `ac1f1c3cff1c0994d83a5527ef886101849fe3728c90daae795b933734a259ab` |

The public R&D archive has 270 Markdown files. Its `SHA256SUMS` SHA-256 is
`398963fa32b1976ad1e8828046cef7d52ac0a61243d9d55dc304362f297100e0`.
These hashes bind published bytes, not hardware behavior. The remaining
physical gates in the ordered roadmap stay open.

## 2026-12-12 Allspark, upstream and offline safety checkpoint (previous)

This checkpoint reconciles the 18–20 November Allspark synthesis with the
open fuse questions and reviews four Git refs that advanced on 11 December.
The complete 456-page CMP Wiki metadata watch still reports no change.
No new physical coordinate, waveform or irreversible operation was promoted.

The bounded software changes accept seven equivalent whole-second UTC
zero-offset trust/approval spellings in the C host model, refuse same-context
OTP journal reinitialization after local history or poison, bound offline
route receipt completion to 900 seconds after its exact baseline, and require
SM-health CPU-anchor and per-SM coverage before accepting an external
checker PASS. The live OTP ioctl remains `EOPNOTSUPP`.

The owner Python 3.15.3 suite passed **1,136 tests with five expected skips**
in 211.281 seconds. A focused trust/route/SM/validation run passed 93 tests,
and the journal host test passed with strict warnings and Clang ASan/UBSan.
KUnit was updated but could not run on this macOS host. Ruff critical
parse/name checks, `git diff --check`, new relative-link checks and the
public private-reference scan passed. Older links from the public runbook
and evidence index to excluded historical archive files remain unresolved
and are not claimed as portable artifacts.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 568 | 566 | 1 | `ceb928952fd56fd8cd887fdf92a7bc3344be4ac1ebf445ba60b5c950c358ffe6` |

The public R&D archive has 266 Markdown files. Its `SHA256SUMS` SHA-256 is
`034c6a20f35f8e55f542a81601faf2c4d7eeb0659b47a21d6c6b8546c5887143`.
The checksums bind published source bytes, not hardware behavior. The full
reversible/glitch route, electrical programming qualification, persistent
poison recovery and independent same-die reproduction remain open.

## 2026-12-10 source-watch, parser and UTC-admission checkpoint (previous)

This checkpoint retains a dated priority/broad upstream poll with raw JSON:
all nine priority and 45 broad Git refs were unchanged, while the CMP Wiki
revision API returned HTTP 403 for all 138 pinned pages. A decoded-chain
importer now refuses contradictory decimal/hex aliases before awarding `B3`.
The console's proposed per-link NVLink bit range is represented as a
read-only, 35%-confidence source candidate with a null authoritative field;
its planner profile still emits zero operations. A sixteenth exact-pin native
test contrasts the console's missing-block-to-zero policy with XRAY's
unknown-candidate policy. CIB1 v3 JSON now rejects UTC instants before 1970
and non-whole-second validity bounds, matching the tested binary/C parser
boundary while retaining fractional creation and capture instants.

The full owner Python 3.15 suite passed **1,008 tests with five explicit
skips**. The fixed source-native provenance gate passed **16/16 with zero
skips**. Focused Ruff E/F/I and format, Pylint errors-only, Bandit
high-severity, generated unlock-plan contract, checksum verification,
relative-link checks outside archival source references, and a read-only
independent patch review passed. These checks cover offline behavior only;
they do not prove a fuse mapping, feature effect, trusted plan, measured
glitch state or safe write. The irreversible kernel path remains
`EOPNOTSUPP`; all unqualified physical operations remain **NO-GO**.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 491 | 489 | 1 | `5b9d76712681fc7657e7bd02349decdf03834a4480c8d82ca6e9a956b38f97a5` |

The public R&D archive has 223 Markdown files; its checksum manifest
SHA-256 is `748be9798828ddd9cf7f0626a599da7165c4039e393cd979a552e84dfa4cb12e`.
Both manifests passed their full checksum checks. A fresh recursive public
GitHub clone of `5ee9ae6c9b4e40ecaa990c2a6529aadf05a5c0d4` restored the
ArchBench gitlink and passed the clean-tree public release checker. Its full
Python 3.15 suite passed **1,008 tests with 109 explicit skips** in 151.819
seconds. The separate 16-test native-source gate intentionally failed with
16 skips and a complete marker registry because external pinned checkouts
are absent from the public clone. Portable fixture replay is not source-native
provenance.

## 2026-12-10 Phase-1 source-provenance and shadow-boundary checkpoint (previous)

This checkpoint adds source-native synthetic intersections for the rate
selectors/DP control and the `(0,0)` ECC/remapper column bundle. It preserves
ffcalc's remapper-only `(1,1)` policy divergence as review-only and records
the console's proposed chain-1 bits 380–391 per-link NVLink mapping at 35%
physical-candidate confidence, 0% execution eligibility. An expanded bounded
search still lacks the correction-author GA100DMP/GA100PLN/key pair and
original collector. The FF-dump importer now withholds physical-row `B2/B3`
credit from rowless shadow-only captures and refuses contradictory raw-row
members. No device access or write-capable operation was performed.

The new source-native provenance gate runs fifteen exact-pin tests and
independently checks that every marked native test appears in its fixed
registry. The owner source workspace on Python 3.15 passed **15/15 with zero
skips, failures or errors**. Python 3.9 discovered all fifteen and
intentionally failed the gate with nine skips because pinned console source
requires Python 3.10's `int.bit_count()`; ordinary Python 3.9 importer tests
remain separate. The full Python 3.15 suite passed **998 tests with five
explicit skips** in 186.322 seconds. Ruff E/F/I and formatting for new
files, Pylint errors-only, Bandit high-severity, scoped public-source
sanitization and added Markdown relative-link checks passed. Independent
code and documentation reviews found and corrected the missing native-test
registry check, a stale runbook section count and one old long line.
A fresh recursive public GitHub clone at
`919c7178368ffd54134ca54c00ef246708f575ca` restored ArchBench
`4bf8a70e3885030881c4d6bafaa11d0af416698a` and passed the public
release checker. Its fourteen focused Phase-1 tests passed with four
explicit optional-source skips. The fifteen-test native-source gate
correctly exited `2` with fifteen skips and a complete marker registry:
that fresh clone does not contain the external producer trees or original
xPatrik archive, so it cannot make a native provenance claim. The fresh
clone's complete Python 3.15 suite passed **998 tests with 108 explicit
skips** in 156.430 seconds. This is portable regression evidence, not a
producer or physical qualification result.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 481 | 479 | 1 | `4f02379d36ac7cd53f25ce127570c7d95867a78a5cf90c1ebbce10d12969b588` |

The public R&D archive has 219 Markdown files; its checksum manifest
SHA-256 is `ac0a6eb447ce758ea89dc0d6de1fa131b5080507ed8b67da5793c0108b49d7c9`.
The fixed native gate authenticates the pinned source reruns only; neither
it nor the synthetic replay establishes a live feature effect, validated
fuse map, electrically safe operation or authority to write. The real kernel
executor remains `EOPNOTSUPP`, and every unqualified physical stage is
**NO-GO**.

## 2026-12-10 portable native media/identity/NVLink and CIB1 parity checkpoint (previous)

The ordered [13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md)
remains active with every end-to-end acceptance gate open. Three
SHA-256-pinned synthetic fixtures now let a fresh public clone replay native
global NVLink, media/MIG and three distinct identity-route outputs over full
512-word MAIN images. Separate exact-pin tests regenerate source-native
ffcalc, console and ga100-ff-tools outputs; only ffcalc's transient input
pathname is normalized, after checking the exact original path. This proves
the retained producer-format comparisons on these synthetic images, not a
physical feature effect or execution eligibility. A further host-only CIB1
differential found zero C/Python verdict disagreements in 1,995 fully
rehashed numeric/Unicode cases; full v3 parity and kernel trust remain open.

Both user-supplied BAR1/ECC notes remain unverified field leads. CiMP
`main` was still `ac5d30e` in the December 10 21:05 UTC source-tip check;
its local research checkout was fast-forwarded from the December 4 snapshot.
The updated source comparison records CiMP's useful HBM/Observer/media/hunt
changes and its BAR-size classifier, FF replay prose, partial-row recovery,
short memory-pass and userspace-journal limitations. No public writer was
imported or made execution-eligible.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 467 | 465 | 1 | `320c699962f0ef0f282ff2ed09b894fa46855f6a75e1df38514c6fd61086450d` |

The public R&D archive has 213 Markdown files; its checksum manifest
SHA-256 is `b4c73aed7681674da21d57a8bd7ee14f88c92487644e9c73587b455f7fe8079c`.
The full Python suite passed **984 tests with 5 explicit skips** before the
final test-only exact-source-path and timeout hardening. The five focused
native/CIB1 modules passed **8 tests, zero skips** on Python 3.15 after that
hardening; Python 3.9 passed the same eight with three explicit optional
upstream-generator skips. Changed Python tests passed Ruff critical and
format, Pylint errors-only and Bandit high-severity checks. The final
manifest and clean-public-clone checker are verified after commit. A fresh
recursive GitHub clone of `5738ea403bf1df34e27d751cd033f489fe8dd2c8`
restored the locked ArchBench submodule, passed the release checker, and
passed **984 tests with 104 skips**. External pinned upstream checkouts are
absent from that clone, so optional generator tests can skip; a green
fresh-clone fixture replay is not a producer-provenance rerun. The owner
source workspace's focused exact-pin run had zero skips. No GPU,
glitch adapter, volatile write, OTP or VBIOS operation was accessed. The
real kernel executor still refuses with `EOPNOTSUPP`; all unqualified
physical operations remain **NO-GO**.

## 2026-12-10 global NVLink, keyset continuity and BAR1/ECC field-note checkpoint (previous)

The ordered [13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md)
remains active, with all phase acceptance gates open. A pinned ffcalc,
console and ga100-ff-tools native-generator test now agrees on one synthetic
**global** NVLink FF append and complete 512-word MAIN replay; it neither
maps per-link fuses nor trains a real link. A separate **host-only** trust
rotation gate refuses a wrong `previous_keyset_sha256` against a
caller-supplied prior snapshot. Its accepted result always has
`execution_authorized=false`, and it is not linked to the CIB1 composer or
OTP module. The fake-owner model now enforces the 16-bit width of PCI
COMMAND and poisons on malformed high-bit observations. Two user-supplied
BAR1/ECC notes were hashed and assessed as leads, without original Discord
metadata or raw same-die captures; they do not promote any physical stage.
CiMP `main` remained at `ac5d30e` in the December 10 20:29 UTC poll.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 457 | 455 | 1 | `6ce0ac72b8e4700c3e7479473d7a8936356897b4956468cdede4605819c63f03` |

The public R&D archive has 210 Markdown files; its checksum manifest
SHA-256 is `7cc28917f15090c0a9fccc271f14f4ea7ec86bce5f481612632b34117f25c8df`.
Both checksum manifests verify. The final full Python suite passed **977
tests with 5 explicit skips**. Focused new tests passed on Python 3.15;
Python 3.9 passed eight rotation cases and explicitly skipped the native
NVLink generator test because the pinned upstream console source requires
`int.bit_count()` from Python 3.10. UBSan passed eight rotation tests; the
fake PCI owner host test passed. New/changed Python files passed Ruff critical
and format, Pylint errors-only and Bandit high-severity checks. The changed
C files passed Linux-style Clang Format and the host-only rotation build
guard remains enforced. Independent code/docs reviews found and resolved a
null-prior status flag, an outdated identity/BAR statement and mirrored
link paths. No GPU, glitch adapter, volatile write, OTP or VBIOS operation
was accessed. The real kernel executor still refuses with `EOPNOTSUPP`;
all unqualified physical operations remain **NO-GO**. The clean public
release checker must pass after this tree is committed.

## 2026-12-10 PCI identity and host-only CIB1 admission checkpoint (previous)

The ordered [13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md)
remains active. GA100DMP parsing now requires six sysfs PCI identity fields
to agree with its retained type-0 config image before DMP-to-PLN binding.
Fully rehashed contradictory synthetic files are refused; this does not
authenticate a capture producer or physical card. The Python trust-key loader
also returns a typed error for an unsupported SPKI algorithm. Full-position
keyset/root mutation sweeps found zero C false accepts in the bounded corpus.

The new **host-only** CIB1 admission composition joins structural binary
parsing, a strict root/keyset parser and two detached Ed25519 approvals. Its
ten differential tests and five-kind ASan/UBSan harness pass. It uses
caller-supplied pin, time, rollback floor, callbacks and bytes, and always
reports `execution_authorized=false`. It is forbidden from the OTP build.
The Linux v6.12 API review establishes generic `crypto_sig` but no confirmed
Ed25519 provider on the exact Debian build. A kernel-held trust root, durable
rotation/rollback/journal state, trusted time and live capture provenance
remain absent.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 449 | 447 | 1 | `8f83dd38da3d705c630bfa628266351b6bd8238d78eef9e92f34b653f252617c` |

The public R&D archive has 206 Markdown documents; its checksum manifest
SHA-256 is `bac628666fafed969dbc79179fde0fa63c595e4e9681a1d4ee09bf9adf72d44e`.
Both manifests verify. The full Python suite passed **968 tests with 5
explicit skips**. A Python 3.9 temporary environment passed 26 focused
new/affected tests; the same host admission suite passed ten tests with
UBSan. The rerunnable standalone five-kind ASan/UBSan command passed. Changed
Python files passed Ruff critical rules, Pylint errors-only and Bandit
high-severity checks; new test files and new C files passed their respective
format checks. Existing `tests/test_native_plan_auth.py` has unrelated
preexisting Ruff formatting differences and was not bulk reformatted.
No GPU, glitch adapter, volatile write, OTP or VBIOS operation was accessed.
The optional OTP contract still refuses progress/execution with
`EOPNOTSUPP`; all unqualified physical stages remain **NO-GO**. Daybreak
repository scanning remains unavailable because its GitHub connector is not
configured; no clean scan is claimed. The public release checker runs only
after committing this tree.

## 2026-12-10 native HBM/SM, CIB1 metadata, trust-document and PCI-owner audit (previous)

The ordered [13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md)
remains active. A late read-only upstream poll found all 45 broad and nine
priority Git refs unchanged; CMP Wiki revision/discovery APIs returned HTTP
403, so no complete Wiki freshness claim was made. Pinned native ffcalc and
console generators now independently agree on separate synthetic four-word
HBM and one-TPC SM plans and complete 512-word post images. The older
CMPGlitch HBM generator omits ROP/L2 despite its narrower `verified` result.
The synthetic 96-GiB and 128-SM printouts are not physical capacity or
health results. These optional native tests run in the owner source workspace
and skip in a fresh public clone until the pinned upstream checkouts (and,
for the older comparison, original ZIP) are supplied.

The unlinked CIB1 parser previously falsely accepted 75 fully rehashed
MAIN/RIR encoding or word-count mutations across five typed kinds. It now
rejects all 75 as Python does; another 100 coupled cases agree, including 35
positive native-encoder-identical products. A separate bounded host-only C
root/keyset parser passes eight focused tests under caller-supplied pin, time,
epoch and hash facts; it remains unlinked from the CIB1 parser, approval
model and OTP module. The fake PCI-owner model now requires raw PCI
COMMAND.MSE in its mask and expected value, closing a stale-derived-flag
gap. The corrected hardware-inert model test passes; real PCI ownership,
trusted kernel consumption and electrical qualification remain absent.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 439 | 437 | 1 | `54601a1ab1320ed2e8bc5db7893adf316b9952c17d92bce471fc97ba930a73bd` |

The public R&D archive has 202 Markdown documents; its checksum
manifest SHA-256 is `ac9b1689dd9561d245e1d174be6f4761ed5a343d96c097743efc4d4260160204`. The full Python suite passed
**950 tests with 5 explicit skips**. Focused new tests passed after Linux
style Clang Format and Ruff formatting; changed Python files passed Ruff
critical rules, Pylint errors-only and Bandit high-severity checks. The new
host trust-document C files pass strict compilation, Clang static checks and
ASan/UBSan; the changed CIB1/parser and fake-owner model passed their focused
sanitizer tests. No GPU, glitch adapter, volatile write, OTP or VBIOS operation
was accessed in this checkpoint. The optional OTP contract still refuses
progress and execution with `EOPNOTSUPP`; all unqualified live stages remain
**NO-GO**. The public release checker is run on the committed tree.

## 2026-12-10 native PCIe, cross-version timestamp and host approval addendum (previous)

The ordered [13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md) remains
active; all hardware acceptance gates remain open. Pinned ffcalc and console
native generators now match a second, narrow synthetic target: three PCIe FF
rows for bit 9 plus Gen4/boot flags. Selecting ffcalc's adjacent bit 1
changes row 241, and XRAY refuses to equate that wider post image with the
console plan. The native test passed six cases. No link training or real-card
RIR clearance was observed.

The unlinked CIB1 parser and shared Python timestamp parser now agree on all
1,134 standing synthetic cases on real Python 3.9.6 and 3.15.3 runtimes:
486 accept-both, 648 reject-both, zero mismatch. Exact UTC instants,
ISO-week/leap arithmetic, fractional offsets and the Python UTC upper bound
have direct tests. A separate host-only C model checks two detached Ed25519
approvals for five typed kinds against caller-supplied policy/key/time facts;
its eight focused tests and malformed-length sanitizer probes passed. An
independent review found and fixed a signed-intent not-before mismatch. That
model is not linked to the OTP module and grants no authority.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 428 | 426 | 1 | `1245060bddb4d5b53f92d8f4a16c53cf02bb2bd3f2e319b42102a147f154e3e7` |

The public R&D archive has 196 Markdown documents; its checksum
manifest SHA-256 is `8e44c6e81aca88e24007578cd489e8e720ef46a9b17313a2f5952bfbd34cc401`. The full Python suite passed
**936 tests with 5 explicit skips**. The final CIB1
timestamp/outer focused suite passed on Python 3.9 and 3.15. A preceding C
revision passed 43 ASan/UBSan CIB1 tests; the final post-offset upper-bound
change passed direct ASan/UBSan boundary cases and C static/format checks.
Changed Python code passed Ruff critical checks, Pylint errors-only, Bandit
high-severity and Python 3.9 grammar checks. No GPU, glitch adapter,
volatile write, OTP or VBIOS operation was accessed; all unqualified live
stages remain **NO-GO**. The public release checker is run on the committed
tree.

## 2026-12-10 two-native FF/FPF, five-kind v3 parity and route gate addendum (previous)

This checkpoint continues [the ordered 13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md).
The fourth local December 10 source poll found all 45 broad and nine priority
Git refs unchanged; local CMP Wiki APIs returned HTTP 403, so only four
rendered priority-page permanent links were checked, not the complete Wiki
inventory. No source claim was imported into a programming allowlist.

Pinned ffcalc and console **native generators** now independently emit the
same one FF record and six ordered FPF columns on a complete synthetic
post-ECO image. Their distinct XRAY codecs reach identical `B4` full post
images, with execution eligibility false. Native tests execute temporary
`git archive` exports of their exact pinned commits; a dirty tracked and
untracked checkout regression proves mutable files cannot change the run.
Four ffcalc PCIe targets remain
pending; real RIR, feature effects and electrical safety remain untested.

The unlinked C parser now agrees with Python on 4,735 fully rehashed outer-v3
mutations across all five typed storage kinds, 90 boundary/grammar cases and
a separate 700-case microsecond chronology sweep. A 1,134-case timestamp
grammar sweep found zero false C accepts but 396 Python-valid/C-rejected
spellings on CPython 3.15. This closes a real Python-accept/C-reject microsecond
chronology gap and a C-accept/Python-reject fractional-hour/minute gap;
alternate accepted timestamp spellings and full trust consumption remain
open. The candidate feature frontend now rejects duplicate profile/route IDs
and stale component metadata. A missing referenced profile makes the route
fail even when the included profile supplies all feature-stage floors; the
full-report route row carries the named blocker. Malformed profile and route
inventory members now receive a controlled refusal.
An explicitly present malformed feature-stage contract also fails instead of
silently selecting the historical no-contract report path.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 420 | 418 | 1 | `b01a0b2dfdcdf200cf5c1933f876cbf19de07a5eed7763cd84d76f7ee992ef85` |

The public R&D archive has 193 Markdown documents; its checksum
manifest SHA-256 is `550d43f5361244dc6001e783b7f84bb6901de4484c9b4ff5533ffec29599a3e7`. The full Python suite passed
**922 tests with 5 explicit skips**. The C parser's
42 host tests passed under Clang ASan/UBSan; Cppcheck, Clang static analysis,
Debian ARM64 kernel-object `-Werror` compile and the pinned Linux v6.12
clang-format policy passed. Changed Python code passed Ruff critical checks,
Pylint errors-only, Bandit high-severity and Python 3.9 grammar checks.
No GPU, glitch adapter, volatile write, OTP or VBIOS operation was accessed;
all unqualified live stages remain **NO-GO**. The public release checker is
run on the committed tree.

## 2026-12-10 native intersection, outer-v3 differential and journal addendum (previous)

This checkpoint advances the [13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md)
without promoting a physical acceptance gate. The third same-day local source
poll found all 45 broad and nine priority pinned Git refs unchanged; local CMP
Wiki APIs remained HTTP 403, so no complete current Wiki claim is made.

Phase 1 now retains a pinned native ffcalc FF-plus-FPF bundle: its one FF
record and six paired columns replay to the same complete post image as a
separately constructed console typed plan. Four PCIe targets remain pending,
and missing RIR is an explicit loss. This does not show two native generators
producing the same target or establish feature effects.

Phase 2 now has selected outer-v3 C checks in addition to five typed
storage-result digests. A committed, fully rehashed 947-case synthetic
C/Python corpus found 725 reject-both, 222 accept-both and zero acceptance
disagreements around one FF fixture. The parser is unlinked from OTP and has
no trusted root, card, signer, time or execution verdict. Phase 3's hardware-
inert journal model now refuses dirty/fresh-uninitialized replay and a forged
sequence-zero record, distinguishes `UNCHECKED` from `NO_RECORD`, and pauses
read-only at `PENDING_COLD`. The anchor cut matrix reaches modeled `COMPLETE`;
no real cold witness or durable device-owned journal exists.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 416 | 414 | 1 | `0c94011091056b79c3bed4b60e286537637b59ea2be9e9258a2aa41369855eb3` |

The public R&D archive has 190 Markdown documents; its checksum
manifest SHA-256 is `5dc31dc68dccfee6d6ac7df854c7a543c96be81269157f6ebbd04a296ee08c68`. The full Python suite passed **910 tests
with five explicit skips**. The focused changed-code suite passed **41/41**;
the journal host ASan/UBSan fault tests passed. The unlinked C parser passed
34 C/Python host cases under Clang ASan/UBSan; Cppcheck, Clang static analysis,
Debian ARM64 kernel-object `-Werror` builds and the pinned Linux v6.12
clang-format policy passed. Ruff, Pylint, Bandit and Python 3.9 grammar
checks passed for changed Python tests. No GPU, glitch adapter, volatile
write, OTP or VBIOS operation was accessed; all unqualified live stages
remain **NO-GO**. The public release checker is run on the committed tree.

## 2026-12-10 five-kind storage parity and native-plan replay addendum (previous)

This checkpoint keeps the [13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md),
README, USAGE and public R&D runbook aligned. A second local upstream check
found 45/45 unique Git refs and nine/nine priority refs unchanged. The CMP
Wiki APIs returned HTTP 403; only four named priority pages were checked by
rendered permanent-link fallback, with no broader current-Wiki claim.

Phase-1 checks now compare signed GA100PLN masked conditions against retained
DMP `REGB`/`REGA` snapshots without treating a missing address as zero or a
historical match as live authority. Pinned ffcalc target replay checks 36
producer fields, named changed-bit attributions, non-opt-in collateral changes
and four-word FBP-disable geometry. Fixed-seed 240 one-record and 300
two-record native simulator differentials found no acceptance disagreement.
Three older synthetic cross-producer fixtures were corrected to match native
producer rules; no importer check was relaxed. Field-list completeness,
feature effects and physical safety remain unverified.

The hardware-inert XRAYCIB1 C parser now reconstructs and checks the typed
storage-result SHA-256 for all five FF/FPF/IFF transaction kinds. Independent
review found no typed-transaction C-accept/Python-reject result in 924 fully
rehashed mutations and 745 generated IFF layouts. A fully rehashed malformed
outer proof or identity can still pass C while Python rejects it, so the
`storage_result_digest_verified` flag is **not** a full v3 validator, trust
verdict or execution permission. The parser remains unlinked from the OTP
module. No GPU or glitch adapter was accessed; live glitch, volatile SW-IFF,
OTP and VBIOS operations remain **NO-GO**.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 411 | 409 | 1 | `9b4cc3b9f5a3a612c4bd7affb6b7fa850fd7927b802364e0a408272adbbd1db0` |

The public R&D archive has 187 Markdown documents; its checksum manifest
SHA-256 is `dfa8a289c54bba859969a6224104ad02de54a4736874d7928daaf7ff4fccb99b`. The full Python suite passed **897 tests with five
explicit skips**. The C/Python differential suite passed **28/28** under
Clang ASan/UBSan; Cppcheck, Clang static analysis and an ARM64 kernel-object
compile with `-Werror` passed. The changed C/H files pass the pinned Linux
v6.12 clang-format policy (SHA-256
`32679a26a81ca0346045382f17c1e3af78922cc7f09ae0a65914a5958f55da44`).
Ruff critical checks, Pylint errors-only, Bandit high-severity checks, Mypy
over the two changed parser modules, Python 3.9 grammar parsing and
`git diff --check` passed. The public release checker is run on the committed
tree; its result is recorded in the release commit or following addendum.

## 2026-12-10 extended-roadmap offline parity and evidence addendum (previous)

This software-only update keeps the [13-phase roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md),
[two-window workflow](docs/STAGED_UNLOCK_WORKFLOW.md), README, USAGE and public
R&D runbook synchronized. Phase-1 hardening snapshots mutable binary inputs,
preserves unknown GA100DMP tag identity, rejects conflicting masked
conditions and distinguishes `ga100-ff-tools` declared-state replay from
exact native hex spelling. The hardware-inert XRAYCIB1 C parser now replays
bounded FF/FPF/IFF MAIN-image transitions; independent review found and the
tests fixed Unicode whitespace and inactive-IFF-null-marker parity gaps.
The Python cold-intent/binary layer now wraps storage-plane errors into its
public error types. C still does not verify the rich transaction-result
digest or all v3 semantics and is not linked into the OTP module.

The new [retained-reply/ADC checker](docs/GLITCH_RAW_BINDING.md) verifies
caller-supplied public-format adapter reply bytes and normalized ADC samples
offline. It cannot authenticate the physical source, a scope export, a real
pulse, or source-low/electrical qualification. The existing volatile SW-IFF
A/B checker likewise proves only retained-byte semantics. The staged live
reversible and irreversible routes remain **NO-GO**; no GPU or adapter was
accessed in this update.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 406 | 404 | 1 | `7387af925f135426158fd0a73e48639313981d85020da8c01f28af9c65659f4b` |

The public R&D archive has 183 Markdown documents; its checksum manifest
SHA-256 is `bc199f20febce7f971f57c28c7838e1cf176f3376e5cfe6e1e427bf5a39855c8`.
The full Python suite passed **881 tests with five explicit skips**. The
standalone C/Python differential suite passed **24/24** with Clang ASan/UBSan;
`cppcheck`, Clang static analysis and a Debian ARM64 kernel-object compile
passed without frame-size warnings. Ruff critical checks, Pylint errors-only,
Bandit high-severity checks, Python 3.9 grammar parsing and `git diff --check`
passed for the changed code. The local late Git refresh found 45/45 unique
refs unchanged; the local Wiki recheck returned HTTP 403, so no fresh Wiki
claim is made beyond the previously recorded hosted watches. Signatures,
offline semantic replay and manifest hashes confer no hardware authority.

## 2026-12-10 hosted Wiki discovery baseline addendum (previous)

The [hosted manual bootstrap run](https://github.com/anoane/170HX-RAY/actions/runs/48590242050)
on exact public commit `41f334721e06c580c546c57ff3278f9e66f3116d`
returned 31 exact namespace-0 title/page-ID pairs at
`2026-12-10T16:14:42Z`. All 31 were already in the 138-page inventory; the
other 107 inventory pages were absent from this narrower API query. The
reviewed pair set is pinned and a weekly/manual normal comparison is
configured. The [first hosted normal run](https://github.com/anoane/170HX-RAY/actions/runs/48591808542)
on exact commit `3433a881a99f51ad880a0e4599c5d4cd964e57bc`
returned `NO_CHANGE` on all 31 pinned API hits, with zero new, missing or
unindexed candidates and no transport error. The scheduled trigger remains
unobserved.
This supplements, and does not replace, the 138-page revision watch or
establish source completeness. No planner, kernel policy or hardware
capability changes in this addendum.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 397 | 395 | 1 | `c789ce3e5ba376a838dcd8d7fd04687c2d6987e647e70de3bd35531f8bec2b6d` |

The public R&D archive remains at 179 Markdown documents; its checksum
manifest SHA-256 is `d9c38b053c3f8078054103f9e128f74a7939a99e051ca419467aa92f0e9e2db9`.
The full Python suite passed **852 tests with five explicit skips**; the
sanitizer-tested C host suites from the preceding addendum remain valid for
the unchanged parser and journal. The 31-hit baseline passed offline
inventory/baseline validation and ten discovery unit tests. The normal
hosted comparison passed as described above. No GPU was
accessed; all unqualified live glitch, volatile-write and OTP operations
remain **NO-GO**.

## 2026-12-10 parser, parity and journal foundation addendum (previous)

This software-only update adds a fail-closed CMP Wiki API-search discovery
adjunct with a manual baseline-candidate workflow. No clean remote-discovery
claim is made until a hosted result is reviewed and pinned. It corrects
`ga100-ff-tools` native mode, row, occupancy and no-op parity claims while
explicitly refusing sparse uncaptured zero rows at the physical-import gate.
It adds a hardware-inert `XRAYCIB1` C parser with tested fixed-core PCI,
image, digest and capture-size cross-bindings, and extends the host journal
model for anchor-pair partial commits. The C parser does not replay complete
typed operations and is not linked to the OTP module. No source change
qualifies a live glitch, volatile SW-IFF write or OTP operation.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 396 | 394 | 1 | `57be45d6d1eb8158bb76f05dca7b5b4f9da2b3faf6fc23439ce3b24cabc361ac` |

The public R&D archive has 179 Markdown documents; its checksum manifest
SHA-256 is `ccd3d3ade1e9c7868249fbd443532ed804ab931fe5d18fc66de968b128ee5561`.
The full Python suite passed **851 tests with five explicit skips**. Both
hardware-inert C host suites passed under Clang ASan/UBSan; the parser's 15
Python/C differential tests include fully rehashed fixed-core mismatch and
1 GiB capture-bound cases. Ruff critical checks, Pylint errors-only and
Bandit checks for the new discovery tool passed. The local Wiki API returned
HTTP 403 on a repeat query, so no remote-discovery inference is made here.
The Mac host lacks Linux headers; a standalone parser object compiled against
disposable Debian 13 ARM64 headers, without linking an OTP module. No GPU was
accessed. All physically unqualified operations remain **NO-GO**.

## 2026-12-10 hosted Wiki-watch evidence addendum (previous)

This documentation-only addendum records the first
[public manual CMP Wiki revision-watch run](https://github.com/anoane/170HX-RAY/actions/runs/48581950511)
on exact commit `d3f22c69a19a50ad0b91dfa7b113f9f9db7418fd`.
It reported `NO_CHANGE` on all 138 pinned page revisions, with zero changed
pages or transport errors. The daily scheduled trigger and an actual
drift/error notification remain unobserved. This does not discover new pages
or import a Wiki claim. No source pin, planner coordinate, kernel policy or
hardware capability changed in this addendum.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 385 | 383 | 1 | `59e09fb674a6d2edc6d34cf5b250e9c268c986d8d75c6c9fa494b52f9385d645` |

The public R&D archive remains at 176 Markdown documents; its checksum
manifest SHA-256 is `ae9186c9b5e822f29c68621f537d8b44a906e887006e893f667550565c9228b6`. The preceding 816-test
offline suite and host journal fault tests remain the code-validation evidence
for the unchanged implementation. This addendum rechecks the manifests,
documentation and clean public release gate. It accesses no GPU.

## 2026-12-10 Phase-0/1/2/3 software-foundation seal (previous)

This update adds a read-only 138-page CMP Wiki revision watch; fixes a
producer-native ffcalc IFF-bit baseline mismatch; introduces the bounded
`XRAYCIB1` offline binary cold-intent and detached two-role Ed25519 verifier;
and adds a hardware-inert kernel journal record/replay fault model. The
extended roadmap, README, USAGE, R&D runbook and mirrored design documents
state the remaining acceptance gates. Independent reviews found and prompted
two parser hardenings: rejection of embedded NUL identifiers and duplicate
Wiki API JSON keys. No live kernel trust consumer, persistent journal backend,
glitch pulse, SW-IFF transport or OTP qualification is claimed.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 385 | 383 | 1 | `0c56e6877ac75aa2712cd1d4276741327e91c4ba20b909a5a1ce8e5b886efeae` |

The public R&D archive has 176 Markdown documents; its checksum manifest
SHA-256 is `1da2c31c86e0f1e7d07e048ad786c70cee6bb70d9444f7036410c5e7482d1bfa`.
The full offline suite passed **816 tests with five explicit skips**. The
hardware-inert OTP journal host test passed under Clang and ASan/UBSan; the
older host OTP spec test passed. New/changed Python modules passed targeted
Ruff, Pylint errors-only, Bandit and Python 3.9 grammar checks. The ffcalc
native replay differential is locally verified against pinned source but
skips when the external checkout is absent. The Mac lacks Linux kernel
headers, so the new kernel object and KUnit object were not compiled here.

A local live Wiki query returned 138 current pinned page revisions; an
immediate later repeat received HTTP 403 even for one page and returned
`REMOTE_ERROR`. The new hosted workflow and scheduled trigger are unobserved.
No GPU was accessed. All unqualified live glitch, volatile-write and OTP
operations remain **NO-GO**. A software checksum or passing signature is not
physical evidence or execution permission.

## 2026-12-10 hosted broad-watch evidence addendum (previous)

This documentation-only addendum records the first
[public manual broad-watch run](https://github.com/anoane/170HX-RAY/actions/runs/48575326589)
on exact commit `58c0e5d05ba55019f864a11b883397301ea3b9c6`.
The hosted job reported `NO_CHANGE` on all 45 checkable refs, with zero
transport errors. The weekly scheduled trigger and an actual drift/error
notification remain unobserved. No source pin, planner coordinate, kernel
policy or hardware capability changed in this addendum.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 370 | 368 | 1 | `42201ac4fda19e5640b6ba2b9b8a985740e5824818a873c6cc852c01d636c5c9` |

The public R&D archive remains at 172 Markdown documents; its checksum
manifest SHA-256 is `c971686cff7b5a656f782c36c52454f10cd3c498cb18f5402ca78210d95481b5`.
The prior 796-test offline source suite and host-only OTP test remain the
code-validation evidence for the unchanged implementation. This addendum
rechecks the public release tests, checksum manifests, documentation mirrors,
sanitization and clean public-tree gate; it accesses no GPU.

## 2026-12-10 source-watch and offline-semantics tranche seal (previous)

This source update adds a 57-checkout read-only source watch (45 unique
checkable refs, one historical local-only source), records the successful
manual nine-tip GitHub Actions run and the local broad no-change check, and
withholds B4 physical plan parity for ffcalc Chain-1 RECONFIG blocks 24–28
until producer-specific card readouts are independently checked. It adds a
review-only fixed binary cold-intent core and an offline SW-IFF A/B verifier
for normalized complete images, typed SS0/SS1 hypotheses and causal command
transcripts. The binary core has no production signature or kernel authority;
the SW-IFF result cannot authenticate a card or prove a physical effect.
Live glitch, volatile write, OTP and physical validation remain NO-GO.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 370 | 368 | 1 | `6603b0f6d4654892d2385bddf16d52c93c2bfa3aa7518fe8e3264807e55ff924` |

The public R&D archive has 172 Markdown documents; its checksum manifest
SHA-256 is `ee0f869ea28be5e99615a1c202a41de4a4e2840ece2bd7e231e4550d2977aeae`.
The full offline suite passed **796 tests with five explicit skips**. The
host-only OTP state machine test, Ruff critical and new-file format checks,
Pylint error checks, Bandit high-severity checks, the generated unlock-plan
contract, documentation mirrors and R&D sanitization passed. An independent
source review approved offline release only. No GPU was accessed. The first
hosted broad watch, real held-state specimen and electrical qualification
remain unverified.

## 2026-12-10 extended-roadmap offline tranche seal (previous)

This source update adds a read-only daily nine-tip upstream drift sentinel and
dated no-change observations, direct-column ffcalc/console physical replay
fixtures, a bounded negative search for original GA100DMP/GA100PLN/key files,
and a public-key capture fix that hashes the same bytes OpenSSL verifies.
It also adds an offline v3 signed cold-intent and later held-attestation
contract with two detached approval roles, a bounded offline CLI, and a
review-only volatile SW-IFF A/B evidence envelope requiring command and
transition artifacts. The B4 guarantee is now precisely physical replay;
feature-target semantics remain a separate gate. None of these changes
qualifies a live glitch, SW-IFF write, OTP operation or physical claim.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 356 | 354 | 1 | `842534923c28e20b6c85830f1d5f372b29086e29493866774cb6bde681d19671` |

The public R&D archive has 169 Markdown documents; its checksum manifest
SHA-256 is `88f4a3cdf753c3ee3e632281b66366b17146f85e37c09fa94386bc1840970a6b`.
The full offline suite passed **764 tests with five explicit skips**. Focused
Ruff critical/new-file E/F/I/format checks, Pylint error checks, Bandit
high-severity checks, the generated unlock-plan contract, documentation
mirrors and R&D sanitization passed. No GPU was accessed. The first scheduled
GitHub watch run and original correction-author binary/key pair remain
unverified external gates.

## 2026-12-10 producer-policy Phase-1 audit seal (previous)

This revision withdraws the invalid synthetic five-way FF parity claim,
compares four producers on representative HBM/SM/PCIe/NVLink FF blocks, and
checks a retained real Danylo plan against an independent pinned policy and
the retained native validator. It adds GA100 binary mutation tests, refuses
case-variant duplicate BDFs, and excludes Danylo row 487 from its FF replay
even when an IFF operand resembles a conventional record. The Danylo native
differential needs retained source/specimen files outside the public checkout
and skips in a standalone clone. These are offline format claims; physical
feature effects and all irreversible operations remain unqualified.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 344 | 342 | 1 | `c7eb99a1c58b00df1ce75cccad8ec61a7b3fda03c0a9b0bc046d645b07982411` |

The public R&D archive has 167 Markdown documents; its checksum manifest
SHA-256 is `303ef902f4ebf8151c7e946c2c2a8b3602b4b62293fa5059efab87a3e57392bc`.
The full offline suite passed **731 tests with five explicit skips**. Focused
Ruff critical and new-file E/F/I/format checks, Pylint error checks, Bandit
high-severity checks, the generated unlock-plan contract and R&D sanitization
checks passed. No GPU was accessed.

## 2026-12-10 current-format Phase-1 hardening seal (previous)

Current ffcalc FF-plus-column plans now replay both physical planes, enforce
the three producer-typed redundant column groups, and retain `incomplete` as
a B4 blocker. The public-FF dump reader no longer infers a zero from an
uncaptured `blank_rows` label. The native DMP parser requires unique BDFs but
allows equal MAIN-state IDV2 digests on distinct cards; IDV2-only selection
of such a pair remains ambiguous and fails. Current console typed plans and
the new read-only HBM telemetry format were separately checked. None of these
format checks grants GPU or irreversible-operation authority.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 339 | 337 | 1 | `42f670bddb6d6e165df0a5b34bbabea85713f8793771931db7fa72a98a901ba5` |

The public R&D archive remains at 167 Markdown documents; its checksum
manifest SHA-256 is `6febfd16d15da0ecdd001b3bd08f19353cb9c1759e081464468c7f1321204b92`.
The full offline Python suite passed **707 tests with five explicit skips**.
The optional ffcalc differential ran against its exact external `30f46ff`
checkout; the producer's own suite passed 312 tests with one skip. Targeted
Ruff critical checks, Ruff full checks and formatting on the three new test
files, Pylint error checks, Bandit high-severity checks, the generated
unlock-plan contract and checksum/link checks passed. No GPU was accessed.

## 2026-12-10 extended roadmap documentation seal (previous)

The ordered ten-phase roadmap now has explicit recurring-upstream and
two-window reversible/permanent completion gates. An independent review found
that native v1/v2 signed plans bind a held-capture digest before signing, so
the proposed preapproved second-window sequence still requires a signed
cold-intent/runtime-attestation split. The roadmap, staged workflow, public
R&D mirror, runbook, README and usage index state this as unfinished work;
no executor or hardware authority changed.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 336 | 334 | 1 | `d9781966817c015c3a7830758c2507f3a33e2fdb0a9f87a4580ef21cfee186ed` |

The public R&D archive has 167 Markdown documents; its 167-entry checksum
manifest SHA-256 is `6579ed8444c812df695daaee43061df07848314b4bd1fcfb14d714787bff7a0e`.
Both checksum manifests passed, the six current project-document mirrors had
no missing local links, 18 public-release tests passed, and `git diff --check`
passed. This was a documentation-only audit; no GPU or live controller was
accessed.

## 2026-12-10 upstream and wiki reconciliation source update (previous)

The December 10 refresh adds a strict read-only parser for the console's
timing-build replies, fixes non-`0x55` glitch CRC classification to stop as
partial, and adds review-only HBM/crossbar, ECC/remapper and A100 board/BAR1
qualifications. It also records ffcalc's eight proposed per-GPC RECONFIG bytes
in a zero-operation review profile, separating source-reported coordinates
from stride extrapolations. A same-date stage-completeness audit now records
the required full-dump → first Goldilocks → reversible SW-IFF/functional A/B →
restore/cold recapture → preapproved plan → second Goldilocks → conditional
permanent-operation sequence, and explicitly lists the missing live and
physical gates. It changes no live pulse or OTP executor policy. The
[dated reconciliation](docs/UPSTREAM_RECONCILIATION_2026-12-10.md) and public
R&D index cover all 138 distinct pages returned by the 169-result CMP Wiki
search. The local raw wiki capture is kept outside this public source tree.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 334 | 332 | 1 | `3cc1f11f9544e0516b2c9c8ab006e0dad873a49ca6c30bd0c0c72f1178deec2a` |

The public R&D archive has 166 Markdown documents. Its 166-entry checksum
manifest SHA-256 is `29a161924bca50e34f739387fc14726403fabed37b6e6ef38f74dbbb68ea077a`.
The current offline Python suite passed **686 tests with five explicit skips**.
The touched code passed targeted Ruff critical rules (excluding two pre-existing
test-import E402 warnings), Ruff formatting for the new adapter parser/tests,
Pylint error checks, Bandit high-severity checks, the generated unlock-plan
contract check, AST parsing and `git diff --check`. No GPU was accessed.
The subsequent documentation-only stage audit passed 18 targeted public-release
tests, both regenerated checksum manifests, local-link checks, the plan-contract
check and `git diff --check`; it also accessed no GPU.

## 2026-12-06 CiMP reconciliation source update (historical)

This dated addendum superseded the version, inventory, and seal counts in the
December 4 candidate record below; that record remains a dated historical
validation. The frontend remains 4.5.0. The candidate planner is 0.6.2 and
the complete-release bundler is 0.6.1 with implementation-dependency schema
v2. The new source includes the pinned CiMP audit, 26 candidate profiles per
specimen (14 zero-operation reviews), a hardware-inert rate/RECONFIG reviewer,
and byte-pinned read compatibility for the retained v1/v0.6.0 24-profile
bundle. The current bundle has 104 proposed row-image exports across four
cards and 28 sealed-v3 manifests. None is physical execution authority.

| Indexed regular files | Root manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 325 | 323 | 1 | `ae80bed4bdcd6bc53492089a240273d151b600d8fb90dc4ddf8862577f943896` |

The public R&D archive has 159 Markdown documents. Its 159-entry manifest
SHA-256 is `b12569bd99bbea4dc88cf2fdf59be5da3fc2912fae08af46f51ff98cc73ab213`.
The 2026-12-06 offline Python suite passed 682 tests with five explicit
fixture/platform skips; the retained v1 bundle passed 824-file semantic
verification. Targeted Ruff E/F checks on touched legacy files and E/F/I on
new files, Pylint error checks, Python compilation, the generated plan-contract
check, R&D checksum checks, and `git diff --check` passed. No GPU was accessed
for this source audit. Electrical fuse-write qualification and the author's
untracked eight-card conversion claims remain outside this source seal.

A same-day documentation update rechecked CMP Wiki revision 2685 (last edited
2026-11-27). It records card-specific rail, first-shot, CRC and sentinel
observations and corrects the older blanket rejection of a measured PMBus
restore overlap at reset release. The campaign implementation remains
hardware-inert and keeps its first-partial stop rule. No source count changed.

Candidate date: 2026-12-04 (Europe/Rome)

This ledger identifies a clean public-source candidate. The preceding release adds the
public rebuild gate, DSOV qualification, transcript-only SW-IFF sandbox,
physical-evidence intake, offline plan/report admission, expanded tests, the
hardware-inert sealed-capsule boundary and the synchronized public-safe
Markdown R&D archive. It contains no generated card report, raw/private
evidence, cache, bytecode, build product or macOS metadata.

This update also binds the 80-GiB A100 conversion route to the reviewed
external `92.00.A0.00.03` full-SPI filename, size and SHA-256, preserves a
capacity stop for 64/96-GiB projections, and carries that identity through the
candidate planner, report route/index exports and signed epoch v2 artifacts.
The proprietary ROM itself is deliberately not redistributed.

This candidate also incorporates four-card capture fixes: the FF data latch
may validly retain `0xffffffff`; a semantic full report names all selected
cards explicitly; and ffcalc's zero-padded decimal row labels import without
accepting duplicate logical rows. The controller and thermal helpers select
the installed kernel's runtime-PM API signature from its headers. The capture
artifacts remain outside the public source tree.

This file and root `SHA256SUMS` are excluded from that manifest to avoid
self-reference. Every other regular indexed parent-repository file is covered.
The pinned ArchBench gitlink is the only non-regular indexed object.

## Version set

| Component | Version / contract |
|---|---|
| XRAY frontend | 4.5.0 |
| Full-report orchestrator | 0.8.1 |
| Diagnostics orchestrator | 2.0.0 |
| Temperature probe | 1.7.0 |
| Controller helper | 4.2.0 / native LP64 UAPI ABI 6 |
| Thermal helper | 1.5.1 / native LP64 UAPI ABI 5 |
| Candidate planner | 0.6.1 |
| VFI manifest compiler | 0.6.0 / sealed manifest v3 |
| Full-release bundler | 0.6.0 / bundle schema v2 |
| Experimental userspace append backend | 1.1.0 / sealed manifest v3 only |
| Hardware-inert OTP oracle | 0.2.0 |
| Kernel sealed-capsule contract | UAPI ABI 1; admission only |
| Public-source rebuild gate | check schema v1 |
| Glitch/DSOV qualification | campaign, telemetry and qualification schemas v1 |
| SW-IFF sandbox | 0.1.0 / request, transcript and replay schemas v1 |
| Physical-evidence intake | manifest/report/catalog schemas v1 |
| Operational artifact admission | admission schema v1; list-only API |
| Signed epoch route tracker | 0.2.0 / target, state, request, receipt and inspection schemas v2 |
| ArchBench submodule | 0.2.0 at `4bf8a70e3885030881c4d6bafaa11d0af416698a` |

## Package seal

| Indexed regular files | Manifest entries | Gitlinks | `SHA256SUMS` SHA-256 |
|---:|---:|---:|---|
| 318 | 316 | 1 | `7ed7596ce10d97e3b0456bbb51feb3848d4c9ed6066411016c7cda7e74912c9d` |

All 316 entries pass `shasum -a 256 -c SHA256SUMS`. The indexed tree has 319
paths: 302 mode-`100644` files, 16 mode-`100755` files and one mode-`160000`
gitlink. No indexed symlink is present.

The public R&D archive contains 157 Markdown documents plus its own checksum
file. Its 157-entry manifest passes and has SHA-256
`14297d823c1c79f57d811487dae7005adc7f0c0dc1b8c4d94bd48063d672937c`.
The archive contains the consolidated runbook, 32 current project/design
documents, four core notes and 118 research/evidence documents. A broad text
scan finds zero occurrence of the prohibited private-source name or its short
form, private source file/class tokens, absolute user paths or common secret
patterns. Raw dumps, binaries, reports and source mirrors are excluded;
historical links to them are explicitly archival provenance citations.

## Runtime and contract validation

The current isolated candidate has the following results. A fresh recursive
clone of the final candidate commit is the controlling release-gate result;
the private fixture-enriched workspace is not substituted for it:

| Context and runtime | Result |
|---|---:|
| Isolated macOS arm64 checkout, complete CPython 3.15.2 suite | 590 pass, 73 explicit fixture/platform skips |
| Isolated macOS arm64 checkout, focused CPython 3.15.2 suite | 108 pass, 2 explicit fixture skips |
| Linux arm64 container, focused CPython 3.9 suite | 108 pass, 2 explicit fixture skips |

Skip counts depend on platform, installed helpers and fixture placement. They
are observations of these exact runs, not a universal count for every clone.

The isolated public-source checkout has no sibling research tree, raw card fixtures,
third-party producer checkouts or retained irreversible manifests; those
absences remain explicit skips rather than passes. Public decoder and route
tests use self-contained synthetic FF/IFF/RIR/topology images. Older complete
Python 3.9/3.14 and Linux-container results remain in the dated validation
documents; they are not relabeled as current patch results.

The preceding source release also recorded these checks. They have not all
been repeated for this capture-compatibility candidate:

- the generated `UNLOCK_PLAN.md` contract check;
- the 28-check frontend self-test;
- the hash-only public-plan provenance boundary;
- Ruff critical parse/name rules, Pylint errors-only and Bandit high-severity
  gates;
- Mypy `--check-untyped-defs` over all 20 first-party `xray_*.py` modules;
- `pip-audit` for pinned `cryptography==50.0.2`; and
- `git diff --check` and the Python/kernel register-set audit.

ArchBench's independently pinned host suite also passes all 134 tests.

Semgrep OSS ran 153 rules over 64 first-party targets. Its 12 findings are a
triaged generic-rule error that labels owner-only mode `0700` as less safe than
`0644`. It also emitted three partial-parsing warnings for Linux-kernel syntax
in the controller, thermal and sealed-contract modules, plus two rule timeouts
in the large frontend. This is a qualified result, not a zero-finding claim.

## Kernel boundary

Both modified modules rebuilt with GCC against Debian arm64
`6.12.118+deb13-arm64` headers. The guarded runtime-PM call also exists in the
previously built HiveOS capture snapshot; an exact-current HiveOS rebuild is
pending because that host is offline. The preceding release passed GCC and
Clang/LLVM `W=1 KCFLAGS=-Werror` builds for the controller, thermal,
sealed-contract and KUnit objects, plus host ABI/model probes and Linux v6.12
clang-format policy. Those broader checks have not been repeated for this patch.

`LOAD_CAPSULE` admits two distinct immutable sealed shmem/memfd objects only
after exact-size, seal, private-copy, caller SHA-256, capsule-structure,
section, policy, time and nonce validation. Success stops at `CAPSULE_LOADED`
with every verdict bit clear. Signature bytes remain opaque. The kernel does
not establish signature validity, trust, review, authorization, exact-current
eligibility or physical safety. Preflight, recovery, attestation and execution
remain `EOPNOTSUPP`; no PCI/BAR/MMIO/programming surface was added. The module
was loaded in a GPU-free Debian `6.12.118+deb13-arm64` QEMU guest and its real
misc-device path passed sealed-memfd admission, malformed ABI/reserved-field
refusal, wrong-digest refusal, rebind refusal and every unsupported transition
check. That closes only live parser/ioctl integration; exact hashes and the
remaining boundary are in `docs/KERNEL_LIVE_IOCTL_VALIDATION_2026-12-02.md`.

## ArchBench dependency

ArchBench remains a separately published AGPL submodule at:

- URL: `https://github.com/anoane/archbench.git`
- commit: `4bf8a70e3885030881c4d6bafaa11d0af416698a`
- tree: `69f471fdf58f14c52620d773dcb67ebc82d9e051`
- tracked files: 104
- tracked-content manifest SHA-256:
  `9e87fe521e2561b80f202bcd852058be84da4c0ce31a0e25353a4b5152d68aeb`

Its bytes are outside the parent manifest and are verified separately by URL,
commit, tree, mode and per-file content hash.

## Upstream and evidence boundary

The 2026-12-02 reconciliation pins the exact current ffcalc, Pico VFI, console,
JRex286 gist and `cmpunlocker_fused` revisions. Signed-plan compatibility,
typed feature stages, multi-epoch routes, glitch campaign compilation and
storage-plane models remain evidence-gated. A valid signature or software test
never implies a correct, authorized or physically safe plan.

This isolated candidate validation did not access a GPU. Separate private
four-card captures on HiveOS loaded the read helpers and opened GPU BARs; those
captures exposed the compatibility defects above. Neither this candidate
validation nor those captures glitched a GPU, flashed a VBIOS, asserted a
programming source or issued an OTP command. The package seal proves byte
identity and tested software behavior only. Git records the final commit
identity after this non-self-referential ledger is frozen.
