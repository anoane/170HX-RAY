<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# 170HX-XRAY

## ⚠️ DANGER — HIGHLY EXPERIMENTAL; IRREVERSIBLE USE CAN PERMANENTLY BRICK YOUR GPU

> [!CAUTION]
> **170HX-XRAY is experimental research software. Any irreversible operation is
> extremely dangerous and is very likely to permanently brick or physically
> damage a CMP 170HX or A100.** This especially includes voltage glitching
> followed by OTP/fuse programming, but also includes fuse-controller writes,
> unverified MMIO writes, VBIOS flashing, identity conversion, and power or
> timing changes. A failed operation may leave the GPU unable to enumerate,
> boot, accept another flash, or be recovered by software or external
> programming equipment. There is no known universally safe fuse recipe: cards
> have different existing fuses, defects, RIR state, board behavior, and
> electrical margins. Successful software tests, dry runs, plans, checksums, or
> results from another card do **not** establish electrical safety for yours.
> Treat every write-capable or irreversible mode as destructive laboratory
> work, assume total and unrecoverable loss of the card is possible, and remain
> in read-only modes unless you knowingly accept that risk. The project and its
> contributors provide no warranty, recovery guarantee, or assurance that an
> unlock plan is safe for any specimen.

> Some historical evidence names below refer to a larger private research
> workspace. They resolve to the [provenance boundary](docs/PROVENANCE.md)
> instead of pretending that unredistributed third-party material ships here.

<p align="center">
  <img src="assets/logo-readme.png" alt="170HX-XRAY logo" width="520">
</p>

**[Usage](./USAGE.md) · [Per-card backups](./docs/GPU_BACKUPS.md) · [R&D archive](./R&D/README.md) · [unlock-plan contract](./UNLOCK_PLAN.md) · [public-tool comparison](./docs/TOOL_COMPARISON.md) · [plan models](./docs/PLAN_MODELS.md) · [credits](./docs/CREDITS.md) · [contributing and release gates](./PR.md)**

**[Staged unlock workflow and completion gates](./docs/STAGED_UNLOCK_WORKFLOW.md) · [Extended roadmap and remaining work](./docs/ROADMAP_COMPLETION_2026-12-10.md)**

As of December 12, all 13 ordered phase acceptance gates remain open. The
latest [BAR1/ECC field-note audit](./R&D/research-evidence/user-bar1-ecc-field-notes-2026-12-10.md)
and pinned native [global NVLink](./R&D/research-evidence/phase1-native-three-way-global-nvlink-2026-12-10.md),
[media/MIG](./R&D/research-evidence/phase1-native-media-mig-intersections-2026-12-10.md)
and [identity-route](./R&D/research-evidence/phase1-native-identity-route-divergence-2026-12-10.md)
comparisons add diagnostic and synthetic format evidence, not live write
authority. The [December 12 source refresh](./R&D/research-evidence/upstream-refresh-2026-12-12.md)
places CiMP's audited `main` at `ea2878d`; its reported
ECC/remapper regression is retained as a one-die warning, not a proven
population-wide fuse rule.
The newer [ECC/remapper caution](./R&D/research-evidence/ecc-row-remap-warning-2026-12-13.md)
keeps remapper OTP at NO-GO when native ECC correction is unavailable or
unproven; software-enabled ECC status is not a correction test.
Pinned synthetic [speed/DP](./R&D/research-evidence/phase1-native-speed-dp-intersection-2026-12-10.md)
and [ECC/remapper](./R&D/research-evidence/phase1-native-ecc-policy-divergence-2026-12-10.md)
comparisons now have a separate [zero-skip native-source gate](./tools/170hx_native_provenance.py).
The console's proposed [per-link NVLink mapping](./R&D/research-evidence/phase1-nvlink-perlink-source-candidate-2026-12-10.md)
remains review-only; original [GA100DMP/GA100PLN source bytes](./R&D/research-evidence/phase1-ga100dmp-original-source-gap-2026-12-10.md)
remain unavailable in the bounded corpus.
The [complete Wiki attachment audit](./R&D/research-evidence/phase1-wiki-attachment-ff-table-2026-12-12.md)
also found no original signed artifacts. It added a read-only importer for a
historical `FF-TABLE` text export; the separate
[CiMP format review](./R&D/research-evidence/phase1-cimp-fuseplan-format-2026-12-12.md)
adds strict physical replay for its native JSON. These are compatibility
checks, not execution or feature-effect evidence. The
[typed RCHK regression](./R&D/research-evidence/phase1-rchk-console-adjacency-2026-12-12.md)
now recognizes six more Console-described column relations in synthetic
signed-plan inspection, with their provenance labeled.
The [shadow-only FF-dump correction](./R&D/research-evidence/phase1-shadow-only-provenance-boundary-2026-12-10.md)
also prevents a rowless shadow capture from receiving physical-row
compatibility credit.
The [numeric chain-alias correction](./R&D/research-evidence/phase1-logical-chain-alias-2026-12-10.md)
prevents contradictory decimal/hex decoded keys from earning `B3`.
The per-link source candidate is exposed in read-only catalog output while
the physical coordinate stays unvalidated and its planner profile emits
zero operations.
A [Python/C UTC and validity-precision correction](./R&D/research-evidence/phase2-cib1-utc-epoch-parity-2026-12-10.md)
also closes bounded offline v3/CIB1 admission mismatches; production trust and
kernel authorization remain open.
The [source-format](./R&D/research-evidence/phase1-inferred-option-claim-boundary-2026-12-10.md)
and [SM parent-closure](./R&D/research-evidence/phase6-sm-pes-parent-closure-2026-12-10.md)
checks now refuse contradictory decoded claims and incomplete or
inconsistent report-side SM ceilings. Host-only keyset continuity and fake
device-generation checks add refusal tests; they do not enable fuse writes.
The December 12 [roadmap update](./docs/ROADMAP_COMPLETION_2026-12-10.md)
also records bounded fixes for CIB1 map keys, retained-keyset continuity,
fake owner handoff, glitch transcript time order, IFF `SET_FIELD` replay and
defect-sensitive feature-stage labels. All are offline checks; physical
eligibility and the kernel-owned executor remain open.

A later [primary-dump audit](./R&D/research-evidence/native-a100-primary-dumps-2026-12-12.md)
adds one native A100 SXM4 40-GB MAIN/shadow image and a separate native
PCIe 80-GB shadow image. The former differs from two retained CMP images
at chain-2 block 81, while their IFF suffixes match exactly; the field's
purpose is still unknown. A [bounded HULK comparison](./R&D/research-evidence/ga100-hulk-identity-comparison-2026-12-12.md)
shows `DEVIDB` enters an identity check without proving that it must be
burned for conversion. XRAY can now cross-check an imported public dump's
named IFF interval against its row scan, but that one-pass observation
never certifies a physical image or authorizes a plan. The current
[questions](./R&D/DISCORD_FUSE_OPEN_QUESTIONS_2026-12-11.md) and
[answers](./R&D/DISCORD_FUSE_ANSWERS_2026-12-12.md) distinguish those claims.

Clone with the pinned ArchBench dependency:

```sh
git clone --recurse-submodules https://github.com/anoane/170HX-RAY.git
cd 170HX-RAY
```

For an existing clone:

```sh
git -C /path/to/170HX-RAY submodule update --init --recursive
```

Both repositories are public. A recursive clone requires no GitHub credential;
the parent repository still verifies the ArchBench URL, commit, tree, modes and
tracked bytes against its checked-in lock.

A release or independently reviewed build must start from a fresh public clone,
not a copied private worktree. Restore and admit the exact source with:

```sh
python3 tools/170hx_public_release.py restore-and-check
python3 tools/170hx_public_release.py check
```

The second command is a no-network, no-write gate over the parent Git identity,
root/R&D manifests, public provenance boundary, and the locked ArchBench
origin, commit, tree, mode, and 104-file content manifest. See
[Public-tree rebuild](docs/PUBLIC_RELEASE_REBUILD.md).

A read-only [upstream tip watch](./tools/check_upstream_tips.py) compares nine
dated source pins with their public Git refs. A scheduled workflow reports
changes or transport failures for review; it never updates pins, imports fuse
coordinates, or changes execution policy. Its first
[manual GitHub run](https://github.com/anoane/170HX-RAY/actions/runs/48570107574)
passed with nine unchanged tips. The scheduled trigger and an actual drift/error
notification remain to be observed.
A separate [broad source watch](./tools/check_all_upstream_tips.py) covers
all 57 dated checkout rows through 45 unique checkable Git refs and one
explicitly local-only historical source. Its local 2026-12-10 check found no
changed or failed refs. Its first
[manual hosted run](https://github.com/anoane/170HX-RAY/actions/runs/48575326589)
also found 45 unchanged refs and no transport errors; the scheduled trigger
and actual drift/error notification remain to be observed.

The [20 December refresh](R&D/research-evidence/upstream-refresh-2026-12-20.md)
queried all 45 tracked refs and advanced six reviewed pins; the nine-ref watch
advanced only CiMP. The new broad manifest retains the December 10 checkout
hashes separately from current remote tips. CiMP's combined burn and
ECC/remapper policy remain source observations, not physical qualification.

The [29 December source refresh](R&D/research-evidence/upstream-refresh-2026-12-29.md)
rechecked 45 tracked Git refs and nine priority refs. CiMP advanced one commit;
its 8 GB fuse map, burner and Pico firmware did not change. Version 4.6.5 adds
complete-image 10 GB primary/redundant column review and explicit ambiguous
transaction guidance. These remain offline diagnostics and fail-closed handling,
not new physical fuse qualification.

The [2 January Console 2.1.2 reconciliation](docs/UPSTREAM_RECONCILIATION_2027-01-02.md)
reviews three later commits. Console adds a grouped burn receipt and a
512-line row explanation file, a version/build banner, startup-image updates
for driver blacklisting, P-state, a direct memory-clock lowering path and
expanded crash evidence. Its Hunt bridge workaround now suppresses more
error classes on shared host bridges while still using the wrong PCI Command
SERR bit. XRAY keeps bridge changes review-only, checks upstream link state
before endpoint access where that state is available, and adds an offline
`console-rowinfo` classifier that keeps physical words separate from burn
history. Its offline web console shows its own version and source SHA-256;
its host support collector records bounded crash hashes without raw text.
Row prose and ECC/flash UI success remain source interpretations rather than
physical feature proof. No new fuse coordinates or proven OTP sequence appeared.

The [1 January Console 2.1.1 reconciliation](docs/UPSTREAM_RECONCILIATION_2027-01-01.md)
reviews the new controller-access mask handling, P2P/startup-row display,
24-partition HBM PLL scan, PCIe Hunt bridge workaround, driver 615 gate,
InfoROM ECC reset proposal, live temperature/SM telemetry, and BAR store
change. XRAY 4.10.0 adds a separately enabled typed volatile access probe,
offline P2P/startup/SM and maintenance-temperature interpretation, strict
driver-version checks, 24-partition PLL review, never-write guards, an aligned
BAR store, and typed offline bridge and InfoROM reset reviews. The bridge
workaround's SERR mask is wrong in the upstream source; XRAY does not run
host-wide bridge masking. InfoROM ECC reset remains review-only. See the
[source ledger](R&D/research-evidence/upstream-refresh-2027-01-01-console.md),
[controller-access boundary](docs/CTRL_ACCESS_2_1_1.md),
[loaded-driver core-offset gate](docs/CORE_POWER_DRIVER_GATE.md), and
[usage examples](USAGE.md#console-211-controller-access-and-review-tools).

The [30 December pico-console 2.0 reconciliation](docs/UPSTREAM_RECONCILIATION_2026-12-30.md)
audits `portz3r0/pico-ga100vfi-console` at `160ae9a` in full. XRAY adds
typed SS0/SS1 artifact replay, strict saved-dump trust handling, runtime HBM
CFG1 review, field-specific column diagnostics, offline InfoROM candidate
checks and glitch-receipt review. The console's queue and standalone planner
disagree on usable FF rows, and its saved dump can lose the locked IFF-tail
trust label. These cases remain blocked from exact-current execution.
BAR resizing, live overclock controls, InfoROM flashing and its direct OTP
writer are separate unqualified operations. The source's reported one-card
unlock has no native public evidence bundle in this revision.

The [31 December Console 2.1 reconciliation](docs/UPSTREAM_RECONCILIATION_2026-12-31.md)
reviews the exact `18d3692` release diff. The new source adds sustained HBM/FP64
stress, multi-boot system logs, broader private support data and selectable
300/325/350 W driver ROM override records. It changes no fuse, glitch, OTP,
InfoROM or planner source. XRAY 4.9.0 adds independently implemented optional
stress and bounded host diagnostics, private support collection, exact-image
ROM override review, an experimental host stager for converted A100 cards,
post-load range checks, and a two-stage NVML clock/offset sequence. Host
staging writes firmware/configuration files and rebuilds the current initramfs;
it does not reload the driver or raise the card's power limit. The staging
tests do **not** prove which image NVIDIA loads or that 300–350 W is safe for
the board. See the [usage examples](USAGE.md#console-21-diagnostics-and-rom-override-review)
and [host-stage limits](docs/OC_OVERRIDE_INSTALL.md).

**Version 4.8.0 live integration:** XRAY now has separately gated commands for
source-pinned Pico experiments, typed OTP review and experimental execution,
InfoROM/VBIOS maintenance, BAR1 resizing, and NVML power/core controls. The
[source and capability matrix](docs/LIVE_UPSTREAM_INTEGRATION_2026-12-30.md),
[Pico guide](docs/LIVE_PICO_GLITCH.md), and
[OTP import](docs/LIVE_OTP_IMPORT.md),
[typed cold verification](docs/LIVE_TYPED_OTP_COLD.md),
[maintenance guide](docs/LIVE_MAINTENANCE_2026-12-30.md), and
[PLL/PCIe source plans](docs/CLOCK_PCIE_SOURCE_PLANS.md) state which operations
are implemented and which need physical qualification. Live CLI write paths
share a host exclusion lock; external tools remain outside it. Console GPIO19
direct/FF/SS IFF and CiMP column-only OTP paths have synthetic tests and
distinct journal/approval gates. CiMP mixed FF plans and identity FF remain
blocked; PLL and Gen4 register writes are review-only. No live pulse, fuse,
SPI, BAR, or clock change was performed for this release. A glitch
classification is never permission to burn.

Version 4.7.0 adds console 2.0 typed SS0/SS1 and grouped master-plan review,
per-field native-column diagnostics, retained row-trust checks, source-pinned
glitch receipt review, a runtime CFG1 capacity witness, and offline InfoROM
candidate checks. Its [console compatibility commands](USAGE.md) require
complete source images and explicit trust; all new reviews remain hardware
inert and grant no fuse, flash, or voltage action authority.

Version 4.6.6 added an [offline Pico timing review](USAGE.md#hardware-inert-glitch-campaign-review)
for a reported six-die single-pulse proposal. It shows the requested PMBus
command times and VID code while leaving physical rail timing and success
unknown. The [evidence note](R&D/research-evidence/single-pulse-six-die-report-2026-12-29.md)
reconciles older one-pulse claims with later three-pulse results; no live
glitch default or execution path was added.

The [26 December deep refresh](R&D/research-evidence/upstream-refresh-2026-12-26.md)
checked all 45 refs again: four advanced, including 11 CiMP commits. Version
4.6.4 adds pinned numerical hunter replay, native 10 GB intake/plan compatibility
and route review, version-bounded EEN/IMG InfoROM inspection, and BAR1/P2P
observation review. CiMP's 8 GB fuse map/burn core and MP2888B firmware are
unchanged. New tooling is not new physical qualification. The review documents
stalled-hold classification, an out-of-bound fast3d proposal, BAR1 rollback and
P2P capability/data mismatches. [Commands and examples](USAGE.md#26-december-offline-ports).

170HX-XRAY is an evidence-oriented GA100/CMP 170HX observer, physical-row
collector, FF/IFF/RIR decoder, and fail-closed planning tool. It is intended to
answer *what this exact card contains* before anyone proposes an irreversible
change. It is not a turnkey unlock recipe. Version 4.8.0 retains the
hash-sealed blank FF append backend and adds a separately gated, experimental
CiMP direct-column path. A separate console source-typed SS0/SS1 IFF path is
also executable behind signed-intent, approval, and TTY gates. None of these
paths has a physically qualified programming waveform or a cold-validated
result in this release.

**End-to-end unlock status:** full capture and offline planning are implemented.
The new live Pico adapter and maintenance paths are software-tested only.
XRAY still lacks a live SW-IFF save/apply/restore transport, a complete
functional workload suite, and a physically qualified permanent writer.
The intended two-window order and exact missing evidence are in the
[staged workflow](docs/STAGED_UNLOCK_WORKFLOW.md).

The current tool is version 4.11.0. Its Python entry point is
[`170HX-XRAY.py`](./170HX-XRAY.py), and its integrated Linux observation helper is
version 4.4.0 with native LP64 ABI 6 in [`kernel/`](./kernel/). Helper 4.2.0
adds sixteen raw pure-read runtime observations, expands only the fixed READ32
allowlist, and poisons the controller path after every uncertain latch/read or
double-pass disagreement; it does not add an OTP surface. Helper 4.4.0 also
checks reporting-capable ancestor links root-first before endpoint PCI/BAR
access, while its controller access probe remains disabled by default. Retained
captures that attest helper 4.0.0 remain historical 4.0.0 artifacts. The dedicated
fixed-operation thermal helper is version 1.5.1 with native LP64 ABI 5. XRAY accepts the
immutable RAY 3.6.1/3.7.0 capture and full-dump envelopes only through explicit
read-only compatibility normalization; every newly emitted schema, key, profile
and helper identity uses XRAY. The broader evidence and operational conclusions live
in the [public-safe research runbook](./R&D/CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md).

ArchBench 0.2.0 is a separately versioned, commit-pinned Git submodule under
[`third_party/archbench_cuda13_5_v0_2_0`](./third_party/archbench_cuda13_5_v0_2_0/)
from [anoane/archbench](https://github.com/anoane/archbench), under
`AGPL-3.0-or-later`. On the Linux/CUDA host, build the SM80 worker once with
`./bench selftest` and `./bench build --arch 80`; XRAY then discovers the
initialized submodule and `build/bin/archbench_sm80` automatically. Full-report
0.8 verifies all 104 reviewed paths, executable-mode classifications and
SHA-256 values against `docs/ARCHBENCH_SUBMODULE_LOCK.json` and
`docs/ARCHBENCH_TRACKED_SHA256SUMS`, then binds the origin URL, commit and Git
tree. Untracked build output is not treated as reviewed source. The
`--archbench-root` and `--archbench-binary` options remain available for a
separately reviewed build.

The maintainers retain a complete four-card validated demonstration report,
but it is deliberately not distributed in this source repository: it contains
host/card inventory, raw fuse images, candidate artifacts and command logs.
The [historical release-validation ledger](./docs/RELEASE_VALIDATION_2026-11-26.md)
records its bounded result without republishing the capture. Generate a new
specimen-local report with `full-report` or `full-report-bench`; generated
`reports/` content is ignored by Git. The current public-source admission is in the
[2026-12-02 release-validation ledger](./docs/RELEASE_VALIDATION_2026-12-02.md),
with the current source and wiki refresh in
[UPSTREAM_RECONCILIATION_2026-12-10.md](./docs/UPSTREAM_RECONCILIATION_2026-12-10.md).

The public package includes a first-party public-plan audit and a hash-only
source-lineage descriptor under `evidence/public/`. It does not redistribute or
relicense the referenced raw third-party plans. Candidate output marks those
bindings `hash_attestation_only: true` and `hash_verified: false` when the raw
bytes are absent.

Historical links below intentionally retain their original `170hx-ray-*`
filenames. Those names identify immutable pre-XRAY evidence and are not current
tool or schema names.

> **`ai-ws` recovery completed (2026-11-17):** after the owner-authorized clean
> reboot, the legacy RAY ABI-5 helper acquired certified two-pass locked-controller MAIN
> and RIR images from all four CMP cards. The conventional/FF portion uses the
> physical controller path; newer cross-plane evidence proves that active IFF
> rows are state-qualified rather than immutable OTP across unlike DSOV/override
> states. NVIDIA, GDM, persistence, power limits and the inference service were
> restored without an Xid or helper fault. See the
> [physical-survey report](docs/PROVENANCE.md#workspace-only-evidence);
> the earlier [maintenance-attempt report](docs/PROVENANCE.md#workspace-only-evidence)
> remains the incident chronology.

> **Exact-current follow-up completed (2026-11-23):** exact legacy RAY 3.6.1
> source and its ABI-5 observation helper acquired passive, all-safe BAR-read, and complete
> helper-certified Level-3 MAIN/RIR observations for all four installed `20c2`
> cards under an exclusive, unbound maintenance window. The sealed full-dump
> contains 12 specimens and 248 exported artifacts; its semantic pass issued
> 4,160 controller reads and 8,336 operational MMIO writes, restored checked
> entry state, and issued zero OTP/programming commands. Independent normal and
> sanitized verifiers agree. This moves exact-current `20c2` observation and
> covered format conversions to GO; it does not validate a live `20b5`/`2080`
> specimen, electrical programming, or a real OTP pulse. See the
> [3.6.1 evidence bundle](docs/PROVENANCE.md#workspace-only-evidence)
> and [3.6.1 validation report](docs/PROVENANCE.md#workspace-only-evidence).

## Current safety boundary

The observation helper deliberately has no generic MMIO-write ioctl, no
`FUSEWDATA` access, no `FUSECTRL.CMD_WRITE`, no software-IFF loader, no fuse
timing setter, no GPIO/program-source control, and no re-sense or reset action.
Its only writes are narrowly defined controller state changes required to read
MAIN FF or RIR rows, followed by checked restoration.

The built-in Python planner produces zero physical operations. `apply` validates
only a hash-bound, non-executable plan skeleton. `apply --execute` is always
refused.
Legacy `170hx-xray-otp-sealed-manifest-v1` input to `full-write` remains an
`EOPNOTSUPP` readiness/refusal path. A distinct
`170hx-xray-otp-sealed-manifest-v3` can enter the experimental VFI blank-FF
append backend. That path requires exact-current same-capture Level-3 evidence,
independent last-record-wins and defect replay, a separately reviewed receipt,
an exact `20c2` BDF/PCI tuple, canonical root-owned journal registry, a live
DSOV=0/CRC=0x55 gate, `EN_SW_OVERRIDE=0` at entry, two exact 512-row passes,
interactive authorization, a fresh native DSOV=0 held-state capture, an
armed-plane recapture, a one-shot **first real sealed target row** for
non-identity profiles (the CLI compatibility name is `--test-row-only`; it is
never a sacrificial/no-op canary), or the sealed two-row identity commit group,
per-command durable journal, and
independent native cold MAIN/RIR verification. The live backend is version
1.1.2 and still uses userspace `resource0` mmap: the exact tuple, resource
inode, private process lock, `driver_override` sentinel and immediate
pre-command re-attestation reduce but cannot atomically close the kernel
bind/remove race. It remains experimental and unqualified until a separately
reviewed kernel transaction ABI owns the irreversible boundary. No
volatile-write executor exists.

Each sealed append profile uses the card's measured FF frontier and IFF
boundary, then requires contiguous blank operation rows, append-only recovery
rows, and sixteen further blank rows below quarantined row 487. A plan that
cannot meet this budget is refused. Later cold-boot stages need a fresh dump
and a new budget; one profile does not reserve space for the whole route.

A separate workspace companion, `tools/170hx_candidate_plan.py`, now emits
non-empty, specimen-bound **candidate** images for research comparison. It keeps
public-faithful, public-corrected, specimen-derived, XRAY-best, comparison and
append-only recovery models distinct; reconstructs complete 512-row images;
checks every operation prefix; preserves RIR and active IFF; and remains
`executable=false`. Its independent adversarial oracle proves offline structure
and replay, not electrical safety, bootability, silicon stability or permission
to burn. See [`docs/PLAN_MODELS.md`](./docs/PLAN_MODELS.md).

The transaction contract, review gates, journal states, and host-only fault
simulations are specified in
[`docs/OTP_EXECUTOR_SAFETY_SPEC.md`](./docs/OTP_EXECUTOR_SAFETY_SPEC.md). The
new [hardware-inert kernel journal model](./docs/KERNEL_JOURNAL_FOUNDATION.md)
adds record/replay fault tests; it is not wired to the live module or a durable
storage backend. It now refuses replay from dirty or failed contexts and
distinguishes a read-only `PENDING_COLD` classification from poison; neither
case permits a same-session command. The [XRAYCIB1 binary cold-intent candidate](./docs/BINARY_COLD_INTENT_V1.md)
adds bounded offline typed encoding and distinct two-person detached-signature
verification. A [C parser unlinked from OTP](./docs/CIB1_C_PARSER_FOUNDATION.md)
checks structural bytes, canonical source hashing and a bounded subset of
typed FF/FPF/IFF MAIN-image replay, including the five typed storage-result
digests. Its selected outer-v3 checks matched Python on 4,735 fully rehashed
mutations across all five typed kinds, 90 boundary/grammar cases and a separate
700-case microsecond chronology sweep. The 1,134-case timestamp grammar
sweep now agrees on all 486 accepted and 648 rejected cases on real Python
3.9 and 3.15 runtimes. A host-only C composition now checks the same parsed
CIB1 bytes, a strict root/keyset subset and exact detached two-role Ed25519
approvals. Its ten focused C/Python tests and five-kind ASan/UBSan pass;
caller-supplied trust inputs and callbacks grant no kernel authority. Full
Python-v3 semantic parity, trusted kernel consumption and execution
authority remain absent. The
five-kind parser audit additionally closed 75 false C accepts for altered
MAIN/RIR encoding or word counts and matched Python on 100 coupled cases.
A separate host-only C parser derives root/keyset facts from a strict
canonical subset under a caller-supplied pin, clock and epoch floor. The
host-only composition connects it to the CIB1 and approval models, but none
of these is connected to the OTP module.
GA100DMP parsing now cross-checks its six sysfs PCI identity fields with the
retained type-0 config image before binding that dump to a plan. The check
detects contradictory copies inside a fully rehashed file; it does not
authenticate the dump producer or authorize a plan.
The fake PCI-owner model now requires raw COMMAND.MSE in its comparison mask;
this remains an offline model check, not a real PCI ownership proof. The
workspace CLI `tools/170hx_otp_executor_spec.py` preserves the older inert v1
oracle. The v3 compiler/reviewer/cold verifier is
`tools/170hx_vfi_append_manifest.py`; the only live v3 transport is the
allowlisted `otp_vfi_append.py` backend shipped beside XRAY.

The remaining refusals are intentional. The available evidence does not yet
establish an authoritative GA100 fuse descriptor, electrical instrumentation
of every board, post-conversion `20b5`/glitch-state `2080` capture, or
feature/stability closure. A passing parser, receipt, or confirmation prompt
cannot replace those facts.

Do not infer safety from any of the following alone:

- the write gate appearing open after a voltage glitch;
- two matching row reads;
- clean macro CRC status;
- an FF record that resembles another card;
- a plan hash;
- a successful software override;
- a public tool accepting a proposed row;
- the claim that an OTP block is currently protected.

OTP programming is monotonic and can permanently brick or misconfigure the
card. No OTP operation is required to use XRAY's implemented features.

## Six-level risk model plus an isolated glitch-read branch

The CLI exposes the original six ordinal levels plus a zero-write observation
branch named `glitch-read`. Calling that branch Level 2G preserves the meaning
of retained “Level-3” MAIN/RIR evidence. Two older spellings remain aliases:
`read-write` means `volatile-write`, and `full-write` means `otp-write` when
used as an `--access` value. An alias does not add a capability.

| Level | Name | Operational behavior | Present support |
|---:|---|---|---|
| 1 | Passive metadata | Reads sysfs/PCI metadata and, unless disabled, invokes query-only NVML/`nvidia-smi` APIs. XRAY calls no setter, but proprietary-driver internal effects are opaque. | Implemented with `--access passive --backend metadata`; add `--no-driver-queries` for the narrowest path. |
| 2 | Allowlisted BAR read | Performs direct `readl()` only at the helper's fixed GA100 allowlist. It issues no device-MMIO write; the hardened helper may take and release a non-waking runtime-PM software reference after proving the device is already active/D0. | Implemented with `--access bar-read --backend xray-helper` (or the legacy `gpcprobe` backend). |
| 2G | Glitch-state pure read | Repeats the allowlisted Level-2 reads, requires driver queries off, and qualifies a transient `2080`/`DSOV=0` phenotype plus inactive EN_SW/IFF/RWL and idle controller context. It issues no device-MMIO write and cannot read MAIN/RIR. | Experimental with `--access glitch-read --no-driver-queries`; `2080` or `DSOV=0` alone fails. It claims neither OTP eligibility nor persistence. |
| 3 | Semantic read | Writes `FUSEADDR`, issues `CMD_READ`, and temporarily sets RIR `DEBUGCTRL.RWL`; captures two passes and restores checked entry state. These are semantically reads but operationally include MMIO writes. | Implemented through the integrated helper. The supported/default posture is an exclusively owned, NVIDIA-driver-unbound card. |
| 4 | Offline plan | Reads an existing artifact, compares explicitly selected evidence models, and emits a hash-bound report with zero operations. | Implemented by `plan --access plan`; it performs no live device access and never imports an external plan as authority. |
| 5 | Volatile write | Would alter software override, software-IFF RAM/window state, or other live configuration without burning OTP. | Named policy level only. Capture downgrades to observation; `apply` is offline dry-run. No volatile executor exists. |
| 6 | OTP/full write | Irreversibly changes storage. | Experimental v3 supports only controller-internal append to verified blank main-array FF rows in a held VFI window. Retired v2, legacy v1, occupied rows, FPF, IFF, RIR, keys, arbitrary MMIO, GPIO, timing setters, and automatic retry/resume remain refused. The observation kernel module still has no programming ABI. |

The current CLI selectors mean:

- `--access passive`: Level 1; no direct BAR MMIO;
- `--access bar-read`: request Level 2 allowlisted BAR reads;
- `--access glitch-read --no-driver-queries`: request isolated Level 2G
  transient-state qualification with zero XRAY device writes;
- `--access semantic-read`: request Level 3, with fail-closed fallback when the
  ownership/helper preconditions are not met;
- `plan --access plan`: Level 4 offline comparison/planning with no live access;
- `--access volatile-write`: name Level 5, but capture downgrades to the highest
  safe observation level and `apply` remains offline-only;
- `--access otp-write`: name Level 6; capture still downgrades; `full-write` keeps v1
  readiness/refusal and accepts only the separately compiled v3 blank-FF
  manifest for experimental execution.

`read-write` and `full-write` remain accepted as the legacy access aliases
described above.

`semantic-read` is the default selector, but it does not silently override a
busy or bound-device safety gate. `--owner-busy` forces controller operations to
downgrade to passive. `--allow-bound-controller` is a separate high-risk
request and works only if the module was explicitly loaded with
`allow_bound_controller=1`; that configuration is not recommended and must not
be used to probe a card carrying an active workload.

Backend selection is a hard boundary: `metadata` never opens a BAR helper,
`gpcprobe` and `sysfs` can reach only Level 2, and only `xray-helper` or `auto`
can request semantic Level 3. A controller request is limited to one exact target unless
`--all-targets` explicitly acknowledges a sequential multi-card attempt; that
sequence stops at the first uncertified transaction.

With no explicit `--device`, ordinary discovery remains `20c2`. An exact
`--bdf` or `--all-targets` widens discovery only to the hard allowlist
`20c2`/`20b5`/`2080`; arbitrary NVIDIA IDs are refused. `--all-targets` selects
all present allowlisted identities, whereas repeated `--bdf` selects only those
exact full-domain functions.

### Does `nvidia-smi` write state too?

XRAY's `nvidia-smi` and NVML calls are query-only at the public API boundary.
They can still cause the proprietary driver, RM/GSP firmware, runtime-power
management, or telemetry machinery to touch transient state internally. XRAY
cannot prove those internals are zero-write or zero-impact. Each artifact labels
them as opaque driver queries. Use `--no-driver-queries` when that distinction
matters.

Direct physical-row collection is less ambiguous: it necessarily writes
controller address/command state even though the requested information is a
read. XRAY journals and reports those writes rather than calling the operation
"read-only" without qualification.

## Requirements

- 64-bit Linux and 64-bit userspace for live PCI/BAR capture and XRAY helper ABI 6
  (no untested ILP32 compat ioctl is advertised);
- kernel headers matching the running kernel;
- a compiler and Kbuild/`make` for the helper;
- `CAP_SYS_RAWIO` (normally root) for `/dev/170hx_xray`;
- Python 3.9 or newer for the Python tool;
- an explicitly identified NVIDIA GA100 read target: `10de:20c2` CMP 170HX,
  `10de:2080` glitch identity, or post-conversion A100 PCIe `10de:20b5`.
  Live discovery deliberately remains scoped to `20c2` by default; use an
  explicit `--device 0x20b5` after conversion. The `20b5` path is statically
  covered but still requires specimen-level live validation. The helper permits
  allowlisted `READ32` on `20b5`, but defaults to rejecting its MAIN/RIR
  controller transactions with `EOPNOTSUPP`; enabling those additionally
  requires the explicit load-time gate `allow_a100_controller=1`.

The observation, dump, decoding, planning, reporting, compatibility and local
UX paths use the Python standard library and target the Python 3.9 grammar/API
baseline. Authenticated native-plan verification additionally requires the
pinned optional dependency in `requirements-crypto.txt`; install it with
`python3 -m pip install -r requirements-crypto.txt`. Independent signed
GA100PLN verification invokes an external `openssl` executable with Ed25519
`pkeyutl -verify -rawin` support. Neither dependency is silently replaced by a
weaker verifier. The release gate runs the complete normal and sanitized suites
under CPython 3.9, 3.14 and 3.15 with the optional crypto dependency installed;
exact counts and hashes belong in the regenerated release ledger because they
change when tests are added. Live kernel behavior remains Linux- and
kernel-version-specific.

Before live use, run:

```sh
python3 ./170HX-XRAY.py self-test --output xray-self-test.json
```

Run the separate registry/ABI/access regression suite as well:

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
python3 -B tools/170hx_native_provenance.py
```

This suite locks the Python/kernel allowlist, supported read identities, ABI and
ioctl constants, the absence of programming ioctls, controller-write targets,
provenance census, fail-closed header-conflict behavior, and no-backend fallback
for every access-level name. It is offline and does not touch a GPU.
The separate native-source command reports exactly which selected pinned
producer tests ran. It exits `0` only with zero skipped, failed or substituted
tests; a fresh public clone without the exact upstream checkouts is expected
to exit `2` even when its portable fixture replay passes. Its result has
`execution_authorized=false` by design.
The last public-release results remain in the historical
[2026-11-28 release-validation ledger](./docs/RELEASE_VALIDATION_2026-11-28.md).
The local post-roadmap source result is in the
[2026-12-02 release-validation ledger](./docs/RELEASE_VALIDATION_2026-12-02.md),
and its remaining hardware gaps are in the controlling reconciliation.
The [legacy registry/access hardening report](docs/PROVENANCE.md#workspace-only-evidence)
remains historical acquisition provenance.

Output paths are opened exclusively with mode `0600`; XRAY refuses to overwrite
an existing artifact. Choose a new filename for every acquisition.

### Self-contained package layout

Each packaged edition includes the same reviewed companion CLIs used by the
repository-root examples. This abbreviated tree shows the major groups; the
`tools/` directory is authoritative and also contains the format, native-plan,
capsule, glitch, evidence, epoch-validation and offline-console frontends:

```text
repository-root/
  170HX-XRAY.py
  otp_vfi_append.py
  kernel/
  diagnostics/
  tools/
    170hx_candidate_plan.py
    170hx_console_compat.py
    170hx_epoch_route.py
    170hx_feature_evidence.py
    170hx_glitch_campaign.py
    170hx_native_plan.py
    170hx_native_plan_v2.py
    170hx_sealed_capsule.py
    170hx_sealed_capsule_v2.py
    170hx_validate_epoch.py
    170hx_xray_console.py
    170hx_vfi_append_manifest.py
    170hx_otp_executor_spec.py
    170hx_full_release_bundle.py
    update_unlock_plan_contract.py
```

Commands written as `python3 tools/TOOL.py` assume the repository root and use
its byte-identical companion copy. Either run from inside the clone with that
spelling or, from its parent, use
`python3 <clone-directory>/tools/TOOL.py`. The bundled planner and complete-
release packager resolve the adjacent package frontend first, so they cannot
silently select a sibling edition.

## Build and load the observation helper

From the repository root:

```sh
make -C kernel
sudo insmod kernel/170hx_xray.ko \
  allow_bound_controller=0 allow_bound_read32=1 allow_a100_controller=0
sudo python3 ./170HX-XRAY.py helper-info \
  --controller-helper /dev/170hx_xray \
  --output xray-helper-info.json
```

The device node is mode `0600`, and the module checks `CAP_SYS_RAWIO` again at
open and ioctl time. It allows one open file at a time. The default shown above:

- permits fixed-allowlist `readl()` while NVIDIA owns a card;
- refuses MAIN/RIR controller transactions while any driver owns that card;
- refuses `20b5` MAIN/RIR controller transactions until the separate,
  explicit `allow_a100_controller=1` validation gate is chosen;
- does not change PCI command, runtime-power, driver binding, software
  override, or programming state.

When runtime PM is enabled, Level 2 takes and releases only a non-waking
software reference after proving the device is already active and in PCI D0.
It refuses inactive, non-D0, missing, offline, memory-disabled, or
resource-moved devices; it never requests a runtime resume.

For an even stricter maintenance-only helper, load with
`allow_bound_read32=0`. Do not set `allow_bound_controller=1` merely to avoid an
unbind or to keep a workload running.

Unload after all XRAY processes have exited and every temporarily unbound card
has been returned to its intended driver:

```sh
sudo rmmod 170hx_xray
```

### What the integrated helper adds

The GPL-2.0 helper descends from the small ioctl/BAR-discovery shape of
`matstatman/gpcprobe`, but it does not import that project's Python frontend. It
adds:

- the correct PCI 64-bit memory-BAR type check and real resource-length checks;
- full PCI domain:BDF plus vendor/device/subsystem/revision identity;
- host-visible PCI config dword-0 attestation against both cached and
  map-frozen vendor/device at mapping, inventory and every ioctl MMIO
  transaction boundary;
- generation-bound requests so stale indices cannot silently select a card;
- exact GA100/CMP device and read-offset allowlists;
- `CAP_SYS_RAWIO`, exclusive open, per-card serialization, and nonblocking PCI
  device-lock serialization against bind/unbind/remove;
- PCI-present, D0, active-runtime-PM, memory-decode and exact BAR
  start/length/flags/config revalidation before every MMIO transaction;
- an unbound controller transaction-time BAR0 region claim;
- an unbound-by-default controller policy;
- a separate default-off post-conversion `20b5` controller gate while retaining
  its bounded Level-2 allowlisted read support;
- bounded controller polling with no retry after an uncertain failure;
- a separate bounded cleanup-idle poll that issues no restoration write until
  an interrupted/timed-out controller is proven idle;
- two complete helper-serialized 512-row MAIN passes and two complete
  helper-serialized eight-word RIR passes in one ioctl transaction;
- entry/exit controller, IFF, CRC, security-status, and privilege snapshots;
- exact `FUSEADDR` and RIR-RWL restoration checks;
- a preserved first poison-causing journal; and
- a poisoned-card state after a timeout/restoration/context failure, which
  prevents further controller-DUMP transactions until an operator investigates
  and reloads the module. Forensic INFO/LAST and allowlisted READ32 observations
  remain available; READ32 does not issue a fuse-controller command.

Every DUMP response is initialized in-kernel; a caller cannot preseed counters,
snapshots, words, restore flags, or the retained journal. XRAY ABI 6 is native
64-bit only and locks structure sizes, critical offsets, and the XRAY-specific
`'X'` ioctl encodings at compile time. Current XRAY userspace cannot open the
retired RAY ABI-5 live protocol. Read-only artifact compatibility is separate
from live UAPI compatibility.

It still cannot coordinate with NVIDIA's proprietary private locks. That is why
the supported Level-3 procedure requires driver unbinding, even though the
helper has its own mutex.

Current XRAY also observes the complete per-GPC TPC layer set exposed by the
current GA100 evidence: physical defect, disable option, RECONFIG option,
control, RECONFIG override, disable-extend and effective status, plus their
privilege masks. `tpc_layer_analysis` reports every raw layer and evaluates
`status=disable|(reconfig&~override)` only when control and disable-extend are
both zero. Its SM arithmetic is observational; absence of a defect bit is never
treated as proof that a unit is healthy or safe to enable.

The topology analysis also keeps HBM architecture, defect, programmed-disable
and effective-status capacity separate. For the Hynix 8-GB CMP geometry it
admits an exact 64/80/96-GiB class only when each 12-bit FBP mask expands to the
same paired 24-bit FBPA, FBIO and ROP/L2 masks. Other internally consistent
counts, including 18/22 subpartitions (72/88 GiB at 4 GiB per subpartition),
remain diagnostic and are refused as planner targets. Missing or mismatched
planes produce `unknown`, not an optimistic target. On the four retained cards the
result is 64 GiB current/disable and 80 GiB defect-preserving; their SM layers
are 74 current/disable and 112/124/124/126 defect ceilings. The architectural
96 GiB and 128 SM values are maxima, not specimen health guarantees.

The planner accepts the clearer alias `specimen-hbm-to-defect-ceiling`; its
output retains historical model ID `specimen-80gb-hbm` so existing sealed
artifacts remain stable. The model ID never forces an 80-GiB target.

## Capture workflows

All commands below assume the repository root as the current directory.

### 1. Metadata-only capture

This is the narrowest implemented live path. It does not open a raw BAR helper
and does not invoke NVML or `nvidia-smi`:

```sh
python3 ./170HX-XRAY.py capture \
  --access passive \
  --backend metadata \
  --no-driver-queries \
  --output xray-metadata.json
```

Omit `--no-driver-queries` only if query-only driver telemetry is acceptable.
The resulting artifact records which path was used.

### 2. Allowlisted BAR-read capture

With the integrated helper loaded, this collects the curated register set but
does not issue a fuse-controller command:

```sh
sudo python3 ./170HX-XRAY.py capture \
  --access bar-read \
  --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --no-driver-queries \
  --output xray-passive-bar.json
```

This issues zero device-MMIO writes, but it is still direct MMIO observation of
live hardware. The XRAY 4.2.0 ABI-6 helper takes a non-waking runtime-PM
reference in kernel software so the mapping cannot become suspended during a
read; it never wakes an inactive device. Current source additionally uses
`READ_ONCE()` for the informational runtime-status sample. Inspect the
artifact's `access`, `safety`, backend,
power state, and coherence fields instead of relying on the filename.

`--register-profile` selects a cumulative, generated pure-read inventory:

| Profile | Unique addresses | Boundary |
|---|---:|---|
| `core` | 211 | Stable controller/topology/feature observations used by ordinary captures. |
| `fuse-reference` | 254 | Adds every safe address from the retained GA100 fuse-reference table plus raw MMU-range and GFW-boot observations. |
| `shadow-full` | 878 | Adds the complete safe GA100 shadow manifest; opt in because some availability responses are architecture/private-state dependent. |
| `hbm-static` | 340 | Adds HBM configuration plus raw runtime HBM power, PLL, GSP, stop-latch and PMU diagnostics; the profile name is retained for CLI compatibility. |
| `hbm-i1500-latches` | 460 | Adds safe I1500 address/control/status/WDR latch observations. |
| `all-safe` | 1,084 | Union of every known pure-read address in the registry. |

The 25 stateful I1500 `DATA` ports are catalogued but excluded from all six
profiles and from the kernel allowlist because reading them advances internal
state. The manifest contains 771 names at 770 primary addresses, while aliases
remain resolvable and conflicting definitions are rejected. Use
`registry-audit` to prove exact Python/kernel allowlist equality before a live
deployment. The audit now also emits a confidence/field/source census. Supplying
`--header PATH` mechanically compares safe addresses and matching field ranges
to a compatible direct register header, but never expands the allowlist or
promotes an address to planning authority.

The 2026-11-23 bound-driver `all-safe` survey used 13,080 allowlisted `readl()`
calls over four CMP cards and three passes with zero direct MMIO writes, zero
controller commands and zero OTP commands. It did not replace the earlier
certified MAIN/RIR controller captures. See the retained
[legacy live-survey report](docs/PROVENANCE.md#workspace-only-evidence).

### 3. Helper-serialized MAIN and RIR capture, one card at a time

Level 3 changes controller state and is a maintenance operation. Unbinding a
card interrupts all NVIDIA-driver use of that card. NVIDIA's remove path can
also wait forever if Xorg, persistence, UVM/GDS, or another client retains an
internal reference. First stop or migrate every workload, disable persistence
while the device is still fully present, stop the display manager, verify that
no `/dev/nvidia*` descriptor remains, and confirm the exact full BDF. Do not
start an unbind and then try to remove those owners after NVIDIA has already
removed the device from its public list.

The 2026-11-17 `ai-ws` attempt demonstrated this failure mode. Its recovery
trap could not run because the sysfs write itself never returned. For the next
maintenance window, use a separately reviewed host procedure that records and
restores display-manager and persistence state, and that aborts before unbind
unless all client checks are clean. A minimal preflight includes:

```sh
nvidia-smi --query-compute-apps=gpu_bus_id,pid,process_name --format=csv,noheader
nvidia-smi pmon -c 1
sudo fuser -v /dev/nvidia* /dev/nvidia-caps/* 2>&1 || true
systemctl status display-manager.service --no-pager
```

The absence of a compute process is not enough when Xorg or persistence still
owns the device. Disable persistence for the verified target and stop the
display manager *before* repeating the descriptor checks. If any reference or
driver warning remains, do not unbind.

Example for `0000:c1:00.0` (replace it with the verified target):

```sh
xray_target_bdf=0000:c1:00.0
lspci -Dnns "$xray_target_bdf"
readlink "/sys/bus/pci/devices/$xray_target_bdf/driver"

# Record the entry states while NVML can still identify the card.
xray_pm_entry=$(nvidia-smi -i "$xray_target_bdf" \
  --query-gpu=persistence_mode --format=csv,noheader | tr -d '[:space:]')
xray_display_entry=$(systemctl is-active display-manager.service || true)
xray_helper_loaded=0
sudo nvidia-smi -i "$xray_target_bdf" -pm 0
sudo systemctl stop display-manager.service

# Install recovery before the final client check and detach. Restore only the
# states that were active on entry. This cannot cure a driver removal routine
# that never returns, which is why the zero-client preflight remains mandatory.
xray_recover() {
  if [ "$xray_helper_loaded" -eq 1 ]; then
    if ! sudo rmmod 170hx_xray; then
      echo 'STOP: helper still owns its PCI/BAR reference; manual recovery required' >&2
      return 1
    fi
    xray_helper_loaded=0
  fi
  if [ ! -L "/sys/bus/pci/devices/$xray_target_bdf/driver" ]; then
    printf '%s\n' "$xray_target_bdf" | \
      sudo tee /sys/bus/pci/drivers/nvidia/bind >/dev/null || true
  fi
  if [ "$xray_pm_entry" = Enabled ]; then
    sudo nvidia-smi -i "$xray_target_bdf" -pm 1 >/dev/null || true
  fi
  if [ "$xray_display_entry" = active ]; then
    sudo systemctl start display-manager.service || true
  fi
}
trap xray_recover EXIT HUP INT TERM

# This must find no owner. Any owner aborts before unbind.
if sudo fuser -s /dev/nvidia* /dev/nvidia-caps/* 2>/dev/null; then
  sudo fuser -v /dev/nvidia* /dev/nvidia-caps/* 2>&1 || true
  echo 'STOP: an NVIDIA device still has an owner' >&2
  exit 1
fi

# Do not carry a helper PCI reference/BAR mapping across NVIDIA's detach.
if grep -q '^170hx_xray ' /proc/modules; then
  sudo rmmod 170hx_xray || exit 1
fi

printf '%s\n' "$xray_target_bdf" | \
  sudo tee /sys/bus/pci/drivers/nvidia/unbind

# Load the observation helper only after a clean, completed detach.
sudo insmod kernel/170hx_xray.ko \
  allow_bound_controller=0 allow_bound_read32=0
xray_helper_loaded=1

sudo python3 ./170HX-XRAY.py capture \
  --access semantic-read \
  --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf "$xray_target_bdf" \
  --passes 2 \
  --no-driver-queries \
  --output "xray-${xray_target_bdf}-physical.json"

sudo rmmod 170hx_xray
xray_helper_loaded=0
printf '%s\n' "$xray_target_bdf" | \
  sudo tee /sys/bus/pci/drivers/nvidia/bind
nvidia-smi -q -i "$xray_target_bdf"
xray_recover
trap - EXIT HUP INT TERM
```

Do not unbind all cards at once. Rebind and validate one specimen before moving
to the next. Do not use this workflow on a card still serving inference merely
because the user-space process appears idle.

The helper refuses the transaction unless, among other checks:

- PCI memory decoding remains enabled;
- the PCI function is present, online, in D0, runtime-active (when runtime PM
  is enabled), and its BAR resources/config still match the mapped aperture;
- the target identity and module generation match;
- the controller enters idle with no command pending;
- `DEBUGCTRL` is in its expected normal value;
- software-IFF loading is inactive;
- software override and software-IFF loading are inactive at entry and exit,
  and `IFF_RECORD` remains stable across the transaction;
- both macro CRC halves report present/no error; and
- the driver is unbound (under the recommended module configuration).

For MAIN it reads rows 0–511 twice. For RIR it sets only RWL, reads words 0–7
twice, then restores and verifies the entry RWL and address state. The JSON
contains both passes, hashes, snapshots, operational-write/CMD_READ/completed-
data counts, coherence, restore flags, and the helper journal.

If a transaction reports `EUCLEAN`, a restore flag is false, context changed, or
the card is marked poisoned, do not reload and retry automatically. Preserve
the artifact and kernel log, rebind/recover the card through the known-good
maintenance procedure, and investigate the last journal first. No failed read
justifies an OTP action.

### Bound-controller override

There is an intentionally difficult escape hatch for experiments:

1. load the module with `allow_bound_controller=1`;
2. request `--allow-bound-controller` in Python.

This only bypasses the helper's ownership gate; it does not create mutual
exclusion with RM/GSP or prove that a running workload is unaffected. It should
not be used for the four-card survey or on an inference-active card.

## Offline decode, schema, and planning

Generate the field/register schema:

```sh
python3 ./170HX-XRAY.py schema --output xray-schema.json
```

When a caller explicitly supplies an independently obtained compatible GA100
register specification, XRAY can parse literal register and primary/redundant
alias pieces. A header name/address is not treated as a programming coordinate
or unlock recipe, and no private descriptor is bundled or auto-discovered.

Externally acquired rows can be decoded with explicit boundaries and
provenance:

```sh
python3 ./170HX-XRAY.py analyze-rows input.json \
  --card 0000:c1:00.0 \
  --fuseless-start START \
  --fuseless-end END \
  --sparse-policy reject \
  --row-view locked_controller \
  --provenance 'describe collector, identity, date, and bounds evidence' \
  --output xray-analysis.json
```

`START` and `END` are placeholders, not recommended values. The official GA100
descriptor is absent. A caller's row-view label does not by itself become trusted
collector attestation. The old `physical` spelling remains accepted for historical
artifacts, but XRAY reinterprets it as a locked controller MAIN view: the active IFF
interval is not claimed immutable across unlike planes. XRAY does not default missing FF records or
missing physical words to zero, does not invent an IFF payload CRC, and does not
re-decode FF/IFF through RIR. Under the recovered software model, RIR affects
the conventional-fuse plane; an RIR target inside the FF/IFF interval is
reported as anomalous.

Build a per-card, goal-specific evidence report:

```sh
python3 ./170HX-XRAY.py plan xray-capture.json \
  --card 0000:c1:00.0 \
  --goal 80gb_hbm \
  --goal more_sms \
  --goal pcie_gen4_x16 \
  --planning-model compare \
  --reference-plan public-plan.json \
  --output xray-plan.json

python3 ./170HX-XRAY.py apply xray-plan.json \
  --access volatile-write \
  --output xray-apply-dry-run.json
```

Supported assessment names include `persistent_dsov0`, `80gb_hbm`, `more_sms`, `pcie_gen4_x16`,
`nvlink`, `ecc`, `mig`, `nvdec_nvjpg`, `a100_identity_vbios`,
`oc_frequencies`, and `fuse_write_eligibility`. These are evidence checklists,
not automatic payload generators.

### Current feature-map corrections

The release keeps direct-register identity, physical-coordinate evidence and
feature sufficiency separate. This prevents a readable register name or a
single functional report from becoming an automatic burn recipe.

| Feature | Current interpretation | Planning consequence |
|---|---|---|
| SS0 | `FEATURE_OVERRIDE_SM_SPEED_SELECT` at `0x0082381c`; broad IMLA0-3, FMLA, FFMA and DP override, 95% identity confidence | XRAY reports the external-recipe IFF pair `0x082381fd`, `0x88888888` (target value `0x88888888`, reported rows 484/485) at roughly 95% confidence for the words and demonstrated conditioned placement. It is non-executable and universal placement remains 0%. |
| SS1 | `FEATURE_OVERRIDE_SM_SPEED_SELECT_1` at `0x00823820`; IMLA4 override, 95% identity confidence | XRAY reports the external-recipe IFF pair `0x0823823d`, `0x00000008` (target value `0x8`, reported rows 486/487) under the same 95%-conditioned/0%-universal, non-executable boundary. The older “SS1 equals FP64” conclusion is rejected. |
| FP64 | `OPT_SM_SPEED_SELECT_DP` at `0x00820224`, row 6/7 bit 26, 99% coordinate confidence | Adjacent bit 27 is named `OPT_SM_SPEED_SELECT_DP_CONTROL`, but its undo behavior is only 65%-confidence because retained static specimens never vary it and no isolated cold functional result is sealed. |
| ECC | Enable/control at row 6/7 bits 28/29, 99% coordinate confidence | Inventory-only: domain gates, row remapper, firmware/InfoROM policy and a corrected-error test remain open. A reported one-die post-burn booter failure is a contraindication, not an isolated fuse-causality result. |
| MIG | SYS_PIPE Chain-1 bits 372..379, 94% coordinate confidence from one reported functional campaign | Experimental candidate only; preserve the distinct per-card SYS_PIPE defect mask and prove profile isolation. |
| NVLink | The option, CP and defect planes are 3-bit global IOCTRL-group masks; `OPT_PERLINK_DISABLE` and its control/status are separate 12-bit planes; `CTRL_OPT_NVLINK` and `STATUS_OPT_NVLINK` are 16-bit planes | Three pinned generators agree on a synthetic Chain-1 global append. It is not a per-link plan or proof of board power, bridge routing, firmware policy, link training or peer traffic. |
| NVDEC | Chain-1 bits 139..143, 90% coordinate confidence | Experimental defect-gated candidate; power, firmware and API validation remain mandatory. |
| NVJPG/OFA | The unordered set of Chain-1 bits `{146,371}` maps to the unordered NVJPG/OFA pair, 88% set confidence and 0% individual-bit attribution | The two bits may be planned only as one inseparable pair when both direct defect bits are clear. |
| NVENC | NVIDIA documents production A100 as having no NVENC. XRAY inventories the 2-bit option/control/defect/status planes and the 5-bit PTOP instance-count register without treating their names as engine-population proof | Explicitly `not-yet-supported`; the PTOP count is read-only inventory and XRAY invents no operation. |

The current public ffcalc media proof is not accepted as a defect gate. When a
stock disable mask is all ones, `STATUS == DISABLE` is true for every possible
defect mask. XRAY reads the distinct NVDEC/NVJPG/OFA/SYS_PIPE defect words and
preserves every defect bit. One retained card is the concrete counterexample:
SYS_PIPE disable `0xfe`, defect `0x80`, and status `0xfe` still compare equal.

The supplied `Double_Precision__SS1.txt` correctly identifies the information
limit around bit 27: bit 26 varies with the FP64 selector, while bit 27 is zero
in every supplied static sample. The supplied `allspark.md` and its hosted
copy are one secondary source, not two independent votes; their per-card row
values, write sequence and broad feature claims are not programming authority.
The SS0/SS1 pairs above are exposed only as catalog/public-model IFF candidates:
they create no `physical_operations`, cannot enter the FF-only v3 append
backend, and do not promote conventional DP/ECC rows 6/7 into executable work.

The four planning models are deliberately separate:

- `evidence-only` reports direct observations and missing evidence without
  proposing a target;
- `public-model` inventories dated public-tool claims and their known limits;
- `cross-checked-theory` emits XRAY's non-authoritative, source-qualified theory
  while retaining every contradiction and blocker;
- `compare` places the last two side by side without resolving an unknown by
  majority vote.

Each JSON `--reference-plan` is recorded only by path, SHA-256, declared schema
and top-level declarations. A binary GA100PLN v2 reference is additionally
frame-verified and independently replayed through IDV2/BASE/RCHK/COND/STEP/POST,
and can be signature-verified with an exact
`--reference-plan-public-key PLAN=PEM` binding. Signature validity remains a
separate provenance verdict: operations are never imported as authority and
physical operations remain empty under every model.

### Strict dump compatibility

Inspect the supported grammars and loss boundaries with:

```sh
python3 ./170HX-XRAY.py dump-formats --output xray-formats.json
```

`analyze-rows` and `convert-dump` accept strict XRAY, indexed text, Danylo JSONL,
xPatrik/kprinssu, `ga100-fuse-re`, current/legacy Danylo backup structures, and
hash-framed GA100DMP v1/v2. Only GA100DMP binary input is detected by magic;
raw little-endian input is never guessed. Outputs include portable XRAY JSON,
indexed text, raw u32le, Danylo JSONL, `ga100-fuse-re`, ffcalc, xPatrik and an
explicitly nonconformant Danylo-shaped projection.

Inspect a public binary dump or signed plan without device access:

```sh
python3 ./170HX-XRAY.py inspect-ga100-artifact capture.ga100dmp \
  --artifact-type ga100dmp --output capture-inspection.json

python3 ./170HX-XRAY.py inspect-ga100-artifact plan.bin \
  --artifact-type ga100pln \
  --public-key ga100_plan.pub.pem --require-valid-signature \
  --output plan-inspection.json
```

GA100PLN verification covers every frame hash, exact section set, IDV2/BASE,
ordered strict-addition STEP replay, POST, masked COND consistency and typed
RCHK adjacency. A valid Ed25519 signature authenticates bytes to the supplied
key only. It never marks the plan correct, reviewed, authorized, current-card
eligible or executable.

Bind one complete collector image to one signed plan by both IDV2 and all 512
BASE words:

```sh
python3 ./170HX-XRAY.py bind-ga100-plan capture.ga100dmp plan.bin \
  --public-key ga100_plan.pub.pem --require-valid-signature \
  --output dmp-plan-binding.json
```

The binding also compares each plan `COND` mask with any retained DMP `REGB`
and `REGA` register snapshots. It reports `MATCH`, `MISMATCH` or
`NOT_CAPTURED` per condition; missing addresses stay unknown. These are
historical snapshots and do not establish live execution preconditions. The
plan's row-range plane labels remain producer conventions rather than a
verified GA100 physical descriptor.

Validated binary artifacts can be preserved byte-for-byte with
`reemit-ga100-artifact`; the command has no semantic editor because changing a
signed-plan byte invalidates its signature.

Public JSON compatibility is classified explicitly as B0 (byte-identical), B1
(producer-container), B2 (physical-state), B3 (decoded-state), B4 (complete
plan/post-state), or P (projection). Inspect exact current variants with:

```sh
python3 ./170HX-XRAY.py inspect-public-format ffcalc.json \
  --kind dump --variant ffcalc-snapshot-vcurrent \
  --output ffcalc-inspection.json
```

The same read-only command also accepts CiMP's native snapshot and fuse-plan
JSON as separate variants (`cimp-vfi-snap-json-ea2878d` and
`cimp-fuseplan-json-ea2878d`), plus the historical `ff_calc.py` table as
`--kind table --variant historical-ff-table-text-v1`. The bundled CiMP
fixtures are synthetic. The table is a byte-preserved projection of claims;
its printed commands are never executed. See the tested commands in
[USAGE.md](USAGE.md) and the [format contract](docs/FORMAT_COMPATIBILITY.md).

Plan variants require their exact baseline. B4 is reported only when a complete
512-row expected post image is also supplied; ffcalc additionally requires an
empty producer `incomplete` marker and replays its opt-in factory-column writes
into that post image. Valid record encoding alone is never feature-policy proof. See
[FORMAT_COMPATIBILITY.md](docs/FORMAT_COMPATIBILITY.md).
The current `ga100-ff-tools` codec checks supplied SM/HBM/NVLink field
declarations against decoded baseline/post images and reports a separate loss
when equivalent values use spellings that its pinned producer cannot emit.
The pinned ffcalc codec separately checks all 36 known declared targets and
each named record field against changed bits. It distinguishes a pending
target from a producer-rejected contradiction, and refuses native-simulator
collateral-field or FBP-geometry errors. Its field-overlap check does not prove
that the plan lists every field a native generator would name; this remains
explicitly unverified. These results remain separate from physical `B4`
replay and runtime feature proof.
A pinned native ffcalc FF-plus-column bundle and the pinned console's native
planner now independently emit the same complete synthetic post image. Four
ffcalc PCIe targets remain pending, and no real RIR collision or feature effect
was tested. This verifies a narrow producer-format intersection only.
A separate native PCIe comparison matches three synthetic FF rows for the
console's `pcie` selection and ffcalc's bit-9/Gen4/boot subset. ffcalc's
adjacent bit 1 remains pending; including it produces a different post image,
which XRAY refuses to treat as the same plan. No Gen4 link outcome was tested.
A native HBM comparison matches four synthetic FF records and all 512 post
words from current ffcalc and console generators. The older CMPGlitch
generator omits ROP/L2 despite reporting its narrower plan verified. No
physical 80/96-GiB capacity or memory-health result follows from this fixture.
A native SM comparison matches a single TPC FF change on the same synthetic
image. ffcalc's 128-SM printout lacks RECONFIG/current-SM observation and
per-SM health proof. The optional source-native tests skip in a fresh public
clone until the exact upstream checkouts are supplied; the older CMPGlitch
comparison also requires the owner's original ZIP.
GA100DMP inspection preserves exact unknown four-byte tag identities in its
JSON projection, preventing whitespace-distinct tags from overwriting one
another. Neither check authenticates defects or a hardware effect.

Danylo plans additionally require a complete backup satisfying the pinned
2026-11-21 native field, defect, identity and FF-replay policy. An arbitrary
Danylo-shaped row list with no valid change ledger is refused. The retained
real plan's FF-only post must not be confused with a later cold image whose
IFF suffix changed independently.
The native differential fixture lives in the retained research sources outside
the public checkout and skips when those files are absent. XRAY's pinned
policy is deliberately stricter than the native validator for repeated FF
blocks and declared resource predictions.

The current pico-console needs a separate typed codec because its direct
columns, conventional FF append, IFF append and in-place IFF patch have
different baselines and safety conditions. Inspect those artifacts with the
hardware-inert standalone frontend:

```sh
python3 tools/170hx_console_compat.py snapshot Snapshot.json \
  --output snapshot-inspection.json
python3 tools/170hx_console_compat.py plan Plan.json \
  --snapshot Snapshot.json --rir rir.json \
  --expected-post complete-post.json --output plan-inspection.json
python3 tools/170hx_console_compat.py journal planner-journal.jsonl \
  --output journal-inspection.json
```

It validates dynamic IFF geometry, complete primary/redundant column pairs,
typed adjacent RCHK relations, RIR collisions, exact P2P header/data patches,
complete suffix preservation and executor ordering. `--reemit` creates only a
byte-identical B0 copy. There is no execute command, and an untyped arbitrary
web-queue column remains lossy/review-only.

Strict indexed text accepts only a complete row syntax on each non-comment line;
unknown headings and trailing tokens are errors. Automatic text detection may
ignore only explicit `[INFO]`, `[WARN]`, `[WARNING]`, `[ERROR]`, or `[DEBUG]`
log lines. Numeric row aliases such as `"1"` and `"0x1"`, multiple competing
JSON row containers, and inconsistent redundant portable-XRAY row views are
rejected instead of being resolved by parser order.

Conversions preserve unknown rows as unknown and refuse full-image output from
sparse input. Formats shaped for an actionable public burner (`ffcalc-json`,
`xpatrik-json`, and `dstoro-projection-json`) are refused unless the caller adds
`--allow-unsafe-projection`; that flag acknowledges serialization loss only and
never grants planning or write authority. A XRAY projection cannot masquerade as
an authentic Danylo backup. Every metadata-bearing projection includes a loss
report, and controller/identity claims are retained only when the source really
contained them.

Danylo backup recognition remains distinct from authority: MAIN and RIR content
digests must verify before a claimed backup is imported, while the map hash is
still reported as an unrecomputed claim unless its exact source maps accompany
the artifact. ffcalc logical `option_words`, including unknown future keys, are
carried through portable XRAY and restored by ffcalc export; their represented and
omitted key sets are explicit in the conversion loss report.

For a native Danylo backup directory, use the directory-level verifier rather
than treating `backup.json` alone as the bundle:

```sh
python3 ./170HX-XRAY.py inspect-dstoro-bundle backup-dir \
  --output backup-inspection.json
```

It verifies manifest closure, every manifested file, complete backup MAIN/RIR
hashes and both complete MAIN JSONL passes. `reemit-dstoro-bundle` copies a
validated bundle byte-identically and refuses an existing destination; neither
command runs the producer's semantic planner or creates write authority.

### Authenticated native plans

`tools/170hx_native_plan.py` implements the strict, canonical, non-executing
blank-row-FF native-plan v1 contract. It binds complete MAIN/RIR images and IDV2, ordered typed
operations, exact card/PCI/helper/tool hashes, board/VRM/adapter/waveform
profiles, expiry and expected post-state. Detached Ed25519 approvals require a
distinct author and independent reviewer. Revocation, key validity and keyset
epoch rollback are checked.

For a caller that independently retained the last accepted keyset, native v1
`trust-status` and `verify` now accept `--retained-keyset-epoch`,
`--retained-keyset-sha256` and `--retained-trust-domain` together. They reject a
different keyset at the same epoch, a skipped epoch, a wrong immediate backlink
or a domain change. An epoch floor alone cannot detect same-epoch replacement.
The retained facts and clock still come from the caller; XRAY does not attest
their provenance or authenticate a root transition. The diagnostic status
reports `root_transition_verified=false`, and no result grants kernel or OTP
authority. See the [continuity regression](./R&D/research-evidence/phase2-keyset-continuity-2026-12-12.md).

The exact trust-root bytes must also match an independently distributed
`--trusted-root-sha256`; a root delivered beside an untrusted plan is not a
trust anchor. Private keys never belong on the GPU/glitch host. The five
verdicts—signature, semantics, independent approval, authorization and live
execution eligibility—remain separate. This release always fails the last one
and always emits `execution_authorized=false`.

See [Authenticated native plans](docs/AUTHENTICATED_NATIVE_PLANS.md) for the
offline/HSM workflow. The kernel-side counterpart is a hardware-inert sealed
ABI and policy contract described in
[Kernel-owned sealed executor contract](docs/KERNEL_SEALED_EXECUTOR.md); it maps
no BAR. Its optional `LOAD_CAPSULE` ioctl can copy two fully sealed memfds,
verify exact sizes and caller hashes, run the strict outer capsule parser, and
bind immutable bytes only as far as `CAPSULE_LOADED`. It does not verify the
opaque signature bundle or set any verdict bit. Preflight, execution, recovery
and attestation remain `EOPNOTSUPP`; malformed, unreadable, or ABI-invalid
loads fail with their typed validation error.

`tools/170hx_native_plan_v2.py` adds a separately domain-separated tagged
contract for exactly one FF, FPF, IFF-prefix, IFF-retarget, empty-IFF-init,
SW-IFF, review-only RIR, or VBIOS-migration transaction per epoch. It replays
the corresponding `xray_storage_planes.py` result against complete MAIN/RIR
images and enforces pair/RCHK/suffix/epoch/monotonicity boundaries without
changing v1. V2 approvals can authorize immutable intent offline, but its
execution and physical-validation verdicts always fail. The separate
`tools/170hx_sealed_capsule_v2.py` bridge now compiles and replays the typed v2
intent into the same 13-section outer envelope while keeping every group
unauthorized; RIR capsule compilation is refused. The kernel understands only
the outer hashes and does not consume v2 semantics, approvals, trust or typed
replay. See [Authenticated typed native plans — v2](docs/AUTHENTICATED_NATIVE_PLANS_V2.md)
and [Typed v2 sealed-capsule bridge](docs/SEALED_CAPSULE_BRIDGE_V2.md).

### Glitch campaign model

`tools/170hx_glitch_campaign.py` is a hardware-inert campaign compiler and
telemetry verifier for typed Pico 2, Pico, ESP32 and PMBus profiles. It models
fixed, adaptive three-dimensional and reset-overlap searches, binds exact
board/VRM/adapter/firmware/profile digests, and stops on Goldilocks, partial,
timeout, link-loss or controller uncertainty. Recomputed hash chains are still
replayed through the campaign grammar and cannot bypass stop semantics.

Its strict adapter layer compiles canonical, non-transmitted frames and replays
typed ADC/reset/link/controller transcripts for Pico 2, Pico/RP2040, ESP32 and
PMBus profiles. It additionally fails closed on disconnect, profile or firmware
mismatch, uncertain sequence, incomplete telemetry, malformed data, and
out-of-order data. A deterministic loopback adapter covers the complete offline
path. Parsers for retained public Pico 2, RP2040 Wire Protocol 3, and ESP32
0.5.11 output are observation-only; they never emit the corresponding command.

The tool has no serial, USB, GPIO, I2C, PMBus, MMIO or device transport. A
Goldilocks phenotype sets `successful_glitch=true` while
`eligible_to_burn=false`. Adapter/profile inspection, inert compilation,
loopback, replay, and retained-output parsing are documented in
[Glitch bench](docs/GLITCH_BENCH.md).
The [reported 71-card Goldilocks settings](R&D/research-evidence/goldilocks-71-card-field-report-2026-12-13.md)
are retained as an unverified aggregate, with no change to default campaigns
or hardware execution authority.
The separate [raw reply/ADC binding check](docs/GLITCH_RAW_BINDING.md)
reparses supplied public-format reply bytes and checks a normalized ADC CSV
against the response's exact hash, sample grid and statistics. It remains an
offline byte check and cannot establish the trace's physical origin.

The separate DSOV ladder binds a candidate held state to repeated phenotype
samples, distinct double-pass capture artifacts, complete MAIN/RIR/register
claims, and an offline SW-IFF handoff. Simulation and retained-observation
stages remain distinct; SW-IFF execution and burn eligibility are always false.
See [DSOV qualification](docs/DSOV_QUALIFICATION.md).

### Typed storage-plane contracts

`xray_storage_planes.py` keeps FF append, conventional/FPF columns, permanent
IFF, volatile SW-IFF and RIR in separate grammars. It has no device transport
or generic row/MMIO writer. Every result denies authority, execution
eligibility and physical validation.

The FF allocator derives a contiguous blank frontier and enforces named hard
reserves. FPF actions accept only allowlisted field roles, bind both physical
copies and include explicitly modeled adjacent columns in RCHK without calling
an incompletely proven control bit an “undo.” Permanent IFF prefixing preserves
the exact suffix and evaluates only the live execution interval; a stale
physical/live epoch blocks further planning. Whole-stream initialization is
allowed only when the physical IFF stream is empty, so it cannot invalidate a
factory command or consume an existing FF row. SW-IFF save/readback/restore
bind exact observed words and three distinct observations. RIR remains
representable review material with no allocator or execution surface.

`xray_sw_iff_sandbox.py` adds a deterministic offline artifact around that
volatile transcript. It binds complete 512-word MAIN and eight-word RIR
baseline/restore images, card/board/capture and toolchain hashes, hash-chained
steps, exact replay, and fail-closed restore uncertainty at every modeled fault
boundary. Its CLI has only `compile` and `replay`; neither command accesses a
GPU or applies a volatile state.

The [offline SW-IFF A/B semantic verifier](docs/SW_IFF_AB_SEMANTICS.md)
checks a retained normal/held/restored/cold package at byte and typed-model
level. It separates a pre-held hypothesis from the retrospective sandbox
request and checks declared command order, exact images and modeled restore.
It neither authenticates the GPU source nor proves a functional effect or
physical restoration.

An experimental [offline v3 cold-intent and held-attestation contract](docs/COLD_INTENT_RUNTIME_ATTESTATION_V3.md)
separates what can be approved after a cold restore from observations that
exist only after a later glitch. Its signatures and binder verify submitted
bytes under caller-supplied trust inputs; neither can authorize hardware
execution, and no kernel path consumes v3.

See [Typed storage planes](docs/TYPED_STORAGE_PLANES.md) for the base API and
[Offline SW-IFF sandbox](docs/SW_IFF_SANDBOX.md) for the complete request,
replay, fault and physical-limit contract.

Claims that require real specimens, measured waveforms, power-cut injection,
cold persistence or independent reproduction follow the explicit
[physical evidence qualification program](docs/PHYSICAL_EVIDENCE_PROGRAM.md).
Missing physical evidence remains a reported blocker; software does not turn
it into a synthetic pass.

`tools/170hx_physical_evidence.py` makes that boundary machine-checkable for
held-`2080`, converted-`20b5`, electrical, power-loss, FF/FPF/IFF cold-recovery,
feature A/B, reversible SW-IFF A/B, NVLink-routing, and independent-reproduction
packages. It checks
canonical manifests, exact file closure, identities, roles, hashes, sizes, and
typed declarations. Even a `REVIEW_READY` package stops at structural
`observed`; it never becomes physical truth or execution authority
automatically. The ordered continuation—public freeze, upstream reconciliation,
DSOV-only glitch, read-only held-state capture, SW-IFF, isolated A/B promotion,
and only then permanent programming if still needed—is in
[Pre-glitch research sequence](docs/PRE_GLITCH_RESEARCH_SEQUENCE.md).
The [staged workflow audit](docs/STAGED_UNLOCK_WORKFLOW.md) distinguishes the
implemented capture/offline models from missing live glitch, SW-IFF, full
functional and physically qualified OTP stages. A reversible SW-IFF trial
requires restoration and cold recapture; any later OTP attempt needs a new
Goldilocks window and exact-current plan rebase.

Every unlock feature is also classified independently through
`observed → representable → plannable → execution-eligible → physically
validated` by `xray_feature_stages.py`. The catalog includes HBM, SM topology,
PCIe, A100 identity, global and per-link NVLink, MIG, media engines, SS0/SS1,
DP, ECC, RECONFIG, speed selectors, remapper, VGX, OpenGL, TTU, SR-IOV and OC.
Unknown coordinates remain review-only; contradictions block progression; and
newer evidence must explicitly supersede older evidence by content ID. See
[Feature evidence stages](docs/FEATURE_EVIDENCE_STAGES.md).

`xray_feature_frontend.py` connects that engine directly to all three offline
frontends. Candidate plans carry a recomputable 22-feature matrix per profile,
card, and route; ordinary plan/full-dump artifacts carry a matrix per specimen;
and full-report independently recomputes the candidate matrices before
rendering them. A profile name creates no evidence, direct-register inventory
stops at review-only representation, and the integrated outputs still set
execution and physical-validation authority to false.
Candidate routes now refuse duplicate profile or route IDs and stale component
metadata; an absent referenced profile is named and makes the route fail even
when other included profiles satisfy its feature floors.
The full report also refuses malformed route/profile members in older
candidate documents that lack the feature-stage contract. A present malformed
contract cannot silently downgrade the report to legacy handling.

`tools/170hx_epoch_route.py` provides an offline, signed multi-epoch tracker
for the two distinct retain-`20c2` and convert-`20b5` routes. It will advance
only from an executor receipt and a separately signed, fresh, kernel-owned
exclusive complete capture bound to the exact prior state. It enforces cold
rebase boundaries, monotonic MAIN state, unchanged RIR, board-bound VBIOS
migration and external SPI recovery evidence. A capture now enters a
validation-pending state: the next request is refused until a canonical,
content-closed, all-pass post-epoch validation bundle binds the exact capture,
receipt, state and previous validation. Every next-plan request remains
planning-only and non-executable. See
[Signed multi-epoch routes](docs/MULTI_EPOCH_ROUTES.md).
A separately signed `refresh-baseline` capture can renew a stale planning
baseline only when MAIN/RIR, device, VBIOS, boot and power IDs are unchanged;
it does not advance the route or authorize a hardware command.

For a calculated **80 GiB** A100-conversion route, every candidate-path and
full-report route export binds the external VBIOS step to
`A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom`, exactly 1,048,576 bytes, SHA-256
`4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`.
The signed epoch tracker carries the filename, size and digest through the
target, request and receipt. A 64- or 96-GiB projection stops at this gate until
an independently matched signed image is supplied; the 80-GiB image must not be
substituted. The proprietary ROM is not redistributed. See
[A100 VBIOS identity](firmware/README.md) for the hash sidecar and local
verification command. A matching hash proves byte identity only—not board
compatibility, flash authorization or safety.

After each epoch, `tools/170hx_validate_epoch.py` verifies a canonical,
content-addressed evidence bundle spanning HBM, per-SM operation classes,
endpoint/root PCIe and P2P, GDS/NVMe, NVLink, MIG, NVDEC/NVJPG/OFA, ECC,
power/clock/thermal envelopes, stability and repeated cold boots. It checks the
requested power limit plus sampled limit/draw minimum, maximum and average for
every test. Validation manifest/report v2 recomputes those values from a
canonical JSONL trace; legacy opaque v1 traces remain readable but cannot
complete a route. The verifier opens no GPU and never manufactures a pass; even a
closed all-pass bundle remains distinct from physical laboratory validation.
See [Post-epoch functional validation](docs/FUNCTIONAL_VALIDATION.md).

### Offline operational console and headless API

`tools/170hx_xray_console.py` provides a private, loopback-only Phase-9
integration that is offline by default: a web console and JSON API, typed preflight/recovery guidance,
no-overwrite campaign history, a read-only VBIOS-backup inventory, closed
support bundles, and immutable structural/hash admission records for
pre-generated candidate plans and full-report directories. The state root is
`0700`, the bearer token is `0600`, API writes require CSRF, and archive/path
handling is fail-closed.

With `serve --enable-hbm-preflight`, the authenticated console can query one
exact GA100 PCI identity, power limit and compute-owner snapshot through
`sysfs` and `nvidia-smi`. A clear result does not check CUDA free memory,
reserve headroom or workload readiness. The opt-in endpoint creates no CUDA
context and runs no memory test. Admission never certifies plan semantics or
physical truth and has no promotion endpoint. The service has no shell
runner, plan/report generator, driver/rail control, adapter transport, VBIOS
flash path, MMIO writer, or OTP executor. Every result keeps
`execution_authorized=false`; an offline workflow shown as complete does not
mean the corresponding hardware action happened or is safe. See
[Offline operational UX and API](docs/OPERATIONAL_UX.md).

From the release directory, run the standalone parser/registry regression suite with:

```sh
python3 -m unittest discover -s tests -v
```

The plan's canonical SHA-256 detects accidental/tampering changes within the
artifact. It is unkeyed, so it is not a signature, independent review, or
authorization. The invariant is that unknown evidence remains unknown: it is
never silently replaced with zero or copied from another GPU.

Inspect the deliberately blocked legacy-v1 OTP-readiness state with:

```sh
python3 ./170HX-XRAY.py full-write xray-plan.json \
  --access otp-write \
  --output xray-full-write-readiness.json
```

For a legacy v1 manifest, that command exits successfully after emitting `ready: false`, the complete
blocker list, the required lifecycle, and zero-write counters. Adding
`--execute` requires an interactive TTY and exact typed acknowledgements of the
plan-file hash, ordered target list, and operation count. Regardless of those
answers, XRAY invokes no backend, writes no register, emits `EOPNOTSUPP`, and
exits with status 3. The confirmation-only UX is testable scaffolding, not a
way to authorize or perform OTP work. The distinct v3 workflow is documented
below and never reinterprets a v1 file.

## Experimental v3 blank-FF append lifecycle

This is the complete command surface for the implemented Level-6 backend. It
does not make a card, manifest, or glitch state safe. Run one profile on one
exact BDF at a time. Filenames below are examples; XRAY refuses to overwrite
artifacts, journals, or bundles.

The seven profile classes that currently survive the independent v3 compiler are
`specimen-80gb-hbm` (historical ID; dynamically targets the specimen's 64/80/96-GiB defect ceiling), `specimen-more-sm`, `xray-common-permanent-topology`,
`specimen-pcie-gen4-isolated`, `specimen-a100-20b5-identity`, the explicitly
lower-confidence `specimen-sys-pipe-to-defect-experimental`, and the defect-gated
`specimen-media-mig-to-defect-experimental`. The media profile orders SYS_PIPE
before NVDEC and treats bits 146/371 as one inseparable logical NVJPG/OFA
intent. The two physical row appends remain sequential, with an unavoidable
asymmetric intermediate prefix; this is not hardware atomicity. It does not
invent an NVENC coordinate. Composite/public
profiles containing unexplained `WHOLE_WORD_EMPIRICAL` changes are deliberately
rejected by v3 even though the candidate planner still emits them for
comparison. Passing v3 proves internal consistency, not an official GA100
descriptor or feature sufficiency.

The retained XRAY 4.0.0 freeze contains four cards × eleven historical research
profiles in
[`170hx-xray-specimen-plans-exact-current-level3-native-v4.0.0-2026-11-23.json`](docs/PROVENANCE.md#workspace-only-evidence)
and four cards × seven then-admitted policies in the
[`28-manifest matrix`](docs/PROVENANCE.md#workspace-only-evidence).
Those 28 historical manifests are offline-verified and explicitly unauthorized. They were
regenerated from the immutable RAY ABI-5 capture through input-only
normalization; the retained source bytes and digests were not rewritten. Current
code emits 26 candidate profiles: twelve candidate-plan profiles and fourteen
zero-operation review-only profiles. It admits seven compiler/runtime profile
classes, so a fresh complete four-card matrix has 28 manifests and must be
generated and verified from exact-current evidence rather than relabeling the
historical 4.2 32-manifest result. `specimen-nvlink-global` remains available
for offline candidate review only: Chain-1 bits 368--370 are global IOCTRL
group disables, not the twelve-link physical map, so the compiler and backend
reject it. See [`UNLOCK_PLAN.md`](UNLOCK_PLAN.md) for the code-locked admission
and evidence contract.

Each candidate card also has `cards[*].rate_reconfig_review`: it decodes eight
packed rate-select FF slots and per-GPC RECONFIG bytes, compares available live
readouts, preserves missing values as unknown, and labels inferred GPC
coordinates. It does not assign an unproven rate slot to an operation or emit
row words, targets, or execution authority for either feature. The DP selector
is reported separately.

`xray-common-permanent-topology` is the preferred common foundation for either
dual-path end state: it seals FBIO/FBPA/shared ROP-L2, then TPC0..7/PES, then
activates FBP, then activates GPC, and stops for cold validation before any PCIe,
NVLink, identity or VBIOS change. The separate memory and compute profiles remain
available for isolated research and regression comparisons.

### 1. Generate an exact-current candidate

Use the same native Level-3 artifact for MAIN, RIR, identity, and ordinary
register context. A cross-date Level-2 candidate is refused:

```sh
python3 tools/170hx_candidate_plan.py \
  --root . \
  --physical-capture /absolute/path/to/exact-level3-capture.json \
  --physical-card 0000:01:00.0 \
  --same-capture-context \
  --xray ./170HX-XRAY.py \
  --output candidate-exact-current.json
```

For a multi-card artifact, repeat `--physical-capture` and
`--physical-card` in matching order. To reduce review surface, add one or more
`--profile PROFILE_ID` selectors. The candidate remains non-executable.

### 2. Compile one v3 manifest

The two binary inputs must be the exact 512-word MAIN and eight-word RIR images
bound by the candidate. The compiler reopens and hashes the named capture,
replays every logical block and field target, validates the corrected PCIe
bit-9 transition, checks 16 untouched reserve rows, and seals only one BDF and
one profile:

```sh
python3 tools/170hx_vfi_append_manifest.py compile \
  --candidate candidate-exact-current.json \
  --bdf 0000:01:00.0 \
  --profile specimen-80gb-hbm \
  --cold-main /absolute/path/to/main-pass-001.raw-u32le.bin \
  --cold-rir /absolute/path/to/rir-pass-001.raw-u32le.bin \
  --output 0000-01-00-0__specimen-80gb-hbm.json

python3 tools/170hx_vfi_append_manifest.py verify \
  --manifest 0000-01-00-0__specimen-80gb-hbm.json

python3 ./170HX-XRAY.py full-write \
  0000-01-00-0__specimen-80gb-hbm.json \
  --bdf 0000:01:00.0 \
  --profile specimen-80gb-hbm \
  --output v3-offline-validation.json
```

The last command must say `OFFLINE_V3_VALIDATED` and perform no hardware access.
It is useful as an independent dispatch/loader check.

### 3. Create and verify the review receipt

`review` requires a real TTY and exact typed values. It creates a new receipt;
it is an experimental owner review, not a production signature:

```sh
python3 tools/170hx_vfi_append_manifest.py review \
  --manifest 0000-01-00-0__specimen-80gb-hbm.json \
  --output 0000-01-00-0__specimen-80gb-hbm.review.json

python3 tools/170hx_vfi_append_manifest.py verify-receipt \
  --manifest 0000-01-00-0__specimen-80gb-hbm.json \
  --receipt 0000-01-00-0__specimen-80gb-hbm.review.json
```

Any manifest change invalidates the receipt. A self-hash is tamper evidence,
not hostile-local-root security; a privileged operator can replace software.

### 4. Run a live no-OTP preflight

The exact card must be driver-unbound and held at DSOV=0. Preflight takes two
complete 512-row controller passes and checks every gate, but never sets
`EN_SW_OVERRIDE`, never issues `SENSE`, and never issues `CMD_PROGRAM`:

```sh
sudo python3 ./170HX-XRAY.py full-write \
  0000-01-00-0__specimen-80gb-hbm.json \
  --live-preflight \
  --bdf 0000:01:00.0 \
  --profile specimen-80gb-hbm \
  --output v3-live-preflight.json
```

A normal locked card (`DSOV=1`) must refuse. A favorable glitch phenotype is
still only a gate; it does not authorize a pulse. Production execution accepts
only the real `/sys/bus/pci/devices`, real host boot ID, and canonical
root-owned `/var/lib/170hx-xray/otp` registry. CLI options cannot redirect the
lock, unresolved-journal scan, or boot evidence. Execution additionally requires
the exact unbound function's `driver_override` to contain the ownership sentinel
`170hx-xray-otp-lock`; that sentinel and the BAR resource identity are re-attested
before every irreversible command. This is not kernel-owned exclusion: the
typed risk phrase, transaction trace and compiled manifest explicitly retain
the unresolved userspace ownership race.

### 4a. Choose and review the transaction strategy

Execution never infers a setup/sense order. `--write-strategy` is mandatory with
`--execute`, enters the typed confirmation, authorization binding and durable
journal, and may be one of:

- `public-direct-compat`: a controlled comparison with the public tools. After
  all passive gates, it requires `RESENSE_DISABLE[0]=0`, issues exactly one
  unconditional `CMD_SENSE=3` while EN remains zero, requires controller idle,
  sense-done, EFP1, DFP0 and the one-shot `RESENSE_DISABLE=1` transition, then
  sets/read-verifies EN1 and clears/read-verifies SBFE and secure WDATA before
  binding the armed plane.
- `evidence-led-guarded`: the recommended experimental specification. It
  sets/read-verifies EN1 first, then issues one sense only when the sealed initial
  EFP is zero; initial EFP1 skips sense. A performed sense requires
  `RESENSE_DISABLE[0]=0`, controller idle, sense-done, EFP1, DFP0 and the
  one-shot `RESENSE_DISABLE=1` transition before the same SBFE/WDATA and
  armed-plane checks.

Neither strategy writes the fuse timing registers or `RESENSE_DISABLE`. The
backend snapshots `FUSECTRL`, the timing/config words and resense state and binds
the exact transaction trace. Strategy selection changes setup and verification
cadence only; it cannot change the sealed rows, words, fields, one-shot rule, or
cold-verification requirement. The public-compatible order is not a safety
recommendation.

Offline output also includes
`inert-then-arm-experimental-trace-only`, a non-executable review model of the
new public two-step idea. It expands each FF row into a chain-zero inert word,
an exact complete-image verification, and a separate chain-only activation
word. It is absent from `WRITE_STRATEGIES` and the CLI execution choices
because it doubles irreversible pulses and lacks independent electrical,
per-substep journal/authorization, interruption and cold-recovery qualification.

### 5. Execute the first real target row (non-identity profiles only)

The CLI retains the compatibility name `--test-row-only`, but this is **not** a
test/canary/no-op fuse. It is the first real operation from the reviewed sealed
target plan, and it permanently changes that intended logical field. The
narrowest supported irreversible shape is one such sealed target row followed
by a full power removal, cold capture, and a newly generated plan. The journal
path must be new, reside directly in the canonical registry, and begin with the
normalized BDF:

```sh
sudo install -d -m 0700 /var/lib/170hx-xray/otp

sudo python3 ./170HX-XRAY.py full-write \
  0000-01-00-0__specimen-80gb-hbm.json \
  --execute \
  --test-row-only \
  --write-strategy evidence-led-guarded \
  --bdf 0000:01:00.0 \
  --profile specimen-80gb-hbm \
  --receipt 0000-01-00-0__specimen-80gb-hbm.review.json \
  --held-state-capture /absolute/path/to/fresh-held-dsov0-capture.json \
  --journal /var/lib/170hx-xray/otp/0000-01-00-0-session-001.jsonl \
  --output v3-test-row-result.json
```

The held-state capture must be a fresh (at most 300 seconds old), native,
helper-certified, two-pass Level-3 artifact from this exact `20c2` function and
DSOV=0 window. Rows 0..487 must still equal the cold image, the live RIR must
equal the sealed baseline, and rows 488..511 initially bind the held,
state-qualified IFF suffix. After EN/SENSE setup, two complete MAIN passes must
equal that held 512-word image exactly; any prefix, IFF header/payload or tail
change stops before the first OTP command and quarantines the setup state. The
backend requires exact TTY confirmations. It rechecks the complete
gate set after every setup mutation. If initial `EFP_STATUS=0` it issues exactly
one `CMD_SENSE`; if initial `EFP_STATUS=1` it must skip `SENSE`. It then captures
and binds two complete armed-plane MAIN passes before the first program command,
commits a durable attempt token before `CMD_PROGRAM=2`, never retries, reads
back the row, and takes two complete expected-image passes after every row. Any
poison or uncertain/setup state is quarantined and requires complete power
removal; no cleanup MMIO is attempted after poison.

Without `--test-row-only`, a multi-row manifest stops after the first verified
row for another exact controlling-TTY phrase, journals that authorization, then
continues in sealed order. To reproduce the separately labelled public sequence
for comparison, replace the strategy value with `public-direct-compat`; do not
omit it. Prefer the one-row/cold/replan loop until the exact board and held-window
procedure have independent electrical qualification.

The `specimen-a100-20b5-identity` profile is the intentional exception: it
forbids `--test-row-only` and the optional first-row pause, and seals a minimum
two-operation DEVIDA/DEVIDB commit group. This reduces, but cannot eliminate,
the risk of an inconsistent identity after a crash between the two OTP rows.

### 6. Cold verification

After physically removing complete slot and auxiliary power, recapture two
complete MAIN passes and two complete RIR passes. Create a power attestation
that binds the exact manifest and terminal journal event. The required shape is:

```json
{
  "schema": "170hx-xray-power-cycle-attestation-v1",
  "operator_confirmed": true,
  "operator": "NAME",
  "method": "complete-slot-and-aux-power-removal",
  "slot_power_removed": true,
  "aux_power_removed": true,
  "complete_power_loss_measured": true,
  "host_remained_powered": false,
  "powered_off_utc": "YYYY-MM-DDTHH:MM:SSZ",
  "powered_on_utc": "YYYY-MM-DDTHH:MM:SSZ",
  "manifest_content_sha256": "MANIFEST_CONTENT_SHA256",
  "journal_last_event_sha256": "TERMINAL_EVENT_SHA256",
  "bdf": "0000:01:00.0",
  "post_cold_identity": {
    "domain_bdf": "0000:01:00.0",
    "vendor": "0x10de",
    "device": "0x20c2"
  }
}
```

If the host remained powered while independently measured slot/AUX power was
removed, set `host_remained_powered` true; otherwise the host boot ID must
change. The attestation is an owner statement, not a measurement instrument or
signature.

```sh
python3 tools/170hx_vfi_append_manifest.py cold-verify \
  --manifest 0000-01-00-0__specimen-80gb-hbm.json \
  --journal /var/lib/170hx-xray/otp/0000-01-00-0-session-001.jsonl \
  --post-cold-capture /absolute/path/to/native-post-cold-level3.json \
  --power-attestation power-cycle-001.json \
  --output /var/lib/170hx-xray/otp/0000-01-00-0-session-001.jsonl.cold.json
```

The cold receipt closes the registry blocker only when both MAIN images equal
the exact attempted prefix, both RIR images equal the baseline, the expected
post-cold PCI identity matches, and power/boot bindings pass. Its status
`COLD_PERSISTENCE_VERIFIED` does **not** claim planner no-op or feature
stability; the receipt explicitly leaves both false. Regenerate the candidate
from the cold capture, require the old operation to become a no-op, then run the
profile-specific functional/stress plan before considering another row.

### Refusal and recovery rules

- Never reuse a journal name, row attempt, receipt, or manifest after any byte
  changes.
- `REFUSED` is valid only before volatile setup begins. Any failure after
  `SETUP_INTENT` is `QUARANTINED`, even if no OTP pulse was observed.
- A `PENDING_COLD_VERIFY`, `TEST_ROW_PENDING_COLD_VERIFY`, or `QUARANTINED`
  journal blocks another session for that BDF. Only a valid canonical cold
  receipt closes a verified pending session; quarantine still requires a new
  evidence/review decision.
- `0x058009c2` is permanently rejected. The evidence-backed Gen3 transition is
  block 39 `0x0782 -> 0x0582`, clearing bit 9 and preserving bit 1.
- FUSERDATA is data: `0xffffffff` or a `BADx`-shaped word may be legitimate in
  a sealed row. Controller/address/gate poison is terminal, while row data is
  classified against the exact expected image.
- The v3 backend starts only from an exact live `20c2`; an identity profile may
  expect `20b5` after cold boot. Live `20b5` and `2080` controller capture
  remain separate specimen-validation gates.

## Full-dump bundles

`full-dump` is the reproducible collection and packaging front end. It can
orchestrate ordinary observation levels up to an explicit ceiling, import retained
captures without touching hardware, export every compatible transport, run all
four non-executable planning models, and seal the result with a machine-readable
index plus a sorted SHA-256 manifest.

It does **not** infer permission from its name. The default live ceiling is
`passive`. Level 2 requires `--max-access bar-read`; semantic Level 3 requires
`--max-access semantic-read`. The transient Level-2G branch is intentionally not
inserted into that prefix: use `--max-access glitch-read` or
`--level glitch-read`, which captures that level alone. Mixing it with another
`--level` is refused so a prior controller write cannot contaminate a claimed
zero-write window. `apply` and `full-write` are invoked only in
their non-executing offline validation/readiness modes.

Optional `--backup-areas` adds a **per-card private backup inventory** to a
live full-dump. Passive capture can save the raw PCI configuration and a
readable PCI VPD. A semantic-read maintenance request can additionally export
each selected card's own flat InfoROM (`.ifr`) and NVFlash VBIOS (`.rom`), plus
a double-read MP2888B live register profile through a caller-associated Pico. These
accessory reads are not part of a default passive request. NVFlash needs the
card unbound and NVIDIA modules unloaded; Pico reads need a caller-associated serial
port and issue PMBus command-pointer writes. An NVFlash ROM export does not
prove that the entire physical SPI chip was copied. The backup index records
unavailable and unsupported areas instead of claiming universal coverage.
See [Per-card GPU backups](./docs/GPU_BACKUPS.md) and [usage examples](./USAGE.md).

The output directory must not exist. XRAY creates it as mode `0700`, creates
every contained directory as `0700`, and creates every file as `0600`. There is
no overwrite or in-place replacement option. Use a new timestamped directory,
verify it, and only then retire an older bundle through a separate deliberate
workflow.

### What a complete bundle contains

The layout uses stable ordinal names so paths do not depend on untrusted card
labels:

```text
xray-bundle/
├── index.json
├── SHA256SUMS
├── bindings/
│   └── index.json                         # only when bindings were requested
├── inputs/
│   └── rir/original.bin                   # only with --rir-input
└── levels/
    └── LEVEL/                              # passive/bar-read/semantic-read/
        │                                   # glitch-read or imported-NNN
        ├── observation/
        │   ├── capture.json                # live level, or imported-source.bin
        │   ├── capture.jsonl               # live: one complete card per line
        │   ├── capture.txt
        │   └── capture-registers-card-address-value-u32le.bin
        └── specimens/specimen-NNN/
        ├── exports/
        │   ├── main/pass-NNN/
        │   │   ├── xray.json
        │   │   ├── xray.jsonl
        │   │   ├── indexed.txt
        │   │   ├── raw-u32le.bin
        │   │   ├── ffcalc.json
        │   │   ├── xpatrik.json
        │   │   ├── ga100-fuse-re.json
        │   │   ├── dstoro-projection.json
        │   │   └── dstoro.jsonl
        │   ├── registers/
        │   │   ├── registers.json
        │   │   ├── registers.jsonl
        │   │   ├── registers.txt
        │   │   └── registers-address-value-u32le.bin
        │   └── rir/
        │       ├── all-passes.json
        │       └── pass-NNN/
        │           ├── raw-u32le.bin
        │           ├── indexed.txt
        │           ├── rows.json
        │           └── rows.jsonl
        └── planning/
            └── MODEL/
                ├── plan.json
                ├── plan.jsonl
                ├── plan.txt
                ├── plan-canonical-json.bin
                ├── apply-dry-run.json
                └── otp-readiness.json
```

`MODEL` is each of `evidence-only`, `public-model`,
`cross-checked-theory`, and `compare`. Every generated plan remains
`executable=false` with zero physical operations. Candidate planners can be
bound by hash, but `full-dump` never imports or executes their code.

To package the complete already-generated planning surface without weakening
that acquisition boundary, use the separate hardware-inert
`tools/170hx_full_release_bundle.py`. It verifies an existing full-dump, a
current four-card × 26-profile candidate, and the complete four-card ×
seven-profile sealed-v3 matrix. It then exports all 104 proposed 512-row images as
JSON, JSONL, indexed text and raw u32le, copies all 28 manifests, preserves all
read transports, embeds the exact frontend/planner/rate-reviewer/compiler/validator/backend
dependencies needed for semantic verification, and emits one strict index plus
`SHA256SUMS`. Packager 0.6.1 verifies from those bundled dependencies after the
directory is relocated; it never executes the planner or OTP backend.

Every input manifest filename is part of the binding and must be exactly
`<BDF-slug>__<canonical-profile>.json`, for example
`0000-01-00-0__specimen-80gb-hbm.json`. The packager refuses an alias,
single-hyphen separator, wrong BDF/profile pair, duplicate, or extra manifest
before creating output:

The manifest-set root is itself a sealed input. Put the 28 JSON files under a
`manifests/` child and create the exact sorted checksum inventory shown here;
the packager refuses a missing line, extra line, duplicate, malformed path or
digest mismatch:

```text
verified-28-manifest-set/
├── SHA256SUMS
└── manifests/
    ├── 0000-01-00-0__specimen-80gb-hbm.json
    └── ... exactly 27 more canonical files
```

```sh
(cd /absolute/path/to/verified-28-manifest-set && \
  find manifests -maxdepth 1 -type f -name '*.json' -print0 | \
  LC_ALL=C sort -z | xargs -0 shasum -a 256 > SHA256SUMS)
```

```sh
python3 tools/170hx_full_release_bundle.py build \
  --full-dump-bundle /absolute/path/to/verified-full-dump/bundle \
  --candidate /absolute/path/to/exact-current-candidate.json \
  --manifest-set /absolute/path/to/verified-28-manifest-set \
  --output /absolute/path/to/new-complete-read-plan-bundle

python3 tools/170hx_full_release_bundle.py verify \
  --bundle /absolute/path/to/new-complete-read-plan-bundle
```

Read-level coverage is explicit. A stock ordinary bundle can be complete for
passive/BAR/semantic observations while recording `glitch-read` as unavailable,
`fabricated=false`; a missing `2080`/`DSOV=0` specimen is never synthesized.
The historical XRAY 4.0.0 package has 552 verified entries, 44 candidate plans,
28 manifests, and five additional semantic-verifier dependencies; see the
[`complete-bundle report`](docs/PROVENANCE.md#workspace-only-evidence).

`index.json` records the source observation and selector for every specimen,
identity claims, every output status/path, all omitted or unavailable products,
planner bindings, per-file hashes/sizes, and a completion summary.
`SHA256SUMS` covers every regular file except itself, including `index.json`.
The manifest establishes self-consistency, not authenticity: it is unkeyed and
is not a signature or independent acquisition attestation.

### Output formats and gates

For every available MAIN pass, XRAY attempts the following:

| Output | Completeness requirement | Extra gate |
|---|---|---|
| portable XRAY JSON | sparse allowed | none |
| native XRAY JSONL | sparse allowed | none |
| indexed text | sparse allowed | none |
| raw u32le | exactly 512 known rows | none |
| ffcalc JSON | every row in the explicit FF interval | `--include-unsafe-projections` and explicit bounds |
| xPatrik JSON | every row in the explicit FF interval | `--include-unsafe-projections` and explicit bounds |
| `ga100-fuse-re` JSON | exactly 512 known rows | none |
| Danylo-shaped XRAY projection | complete MAIN plus exact RIR | `--include-unsafe-projections` |
| Danylo JSONL | exactly 512 known rows | none |

The three gated formats resemble inputs consumed by public planning/burning
tools. Without the explicit opt-in, their index entries say
`not_requested_policy_gate` and no files are created. The opt-in permits only
serialization. It does not validate field semantics or authorize a write.

RIR is exported only from an exact eight-word source. Native XRAY captures carry
both the repeated passes and a redundant first-pass `rows` vector; import
cross-checks those views and rejects a mismatch. Missing or malformed RIR is
recorded rather than replaced with zeros.

Every live card also carries an `unknown_register_census`. It gives every
catalogued address one of four explicit dispositions: acquired with field
decode, acquired raw with unknown field semantics, safe but not requested or
not acquired stably, or deliberately not read because it is stateful/unsafe.
XRAY never converts “unknown” into permission for an arbitrary BAR sweep. The
25 known I1500 DATA ports remain unread, and uncatalogued offsets are reported
as outside the catalog rather than probed speculatively.

### Exit status and partial evidence

- Exit `0`: every explicitly requested applicable acquisition/export/planning
  product completed. Policy-gated formats that were not requested may be listed
  as unavailable without making the bundle partial.
- Exit `2`: a requested level or product was unavailable. A valid partial
  bundle still has `index.json`, `SHA256SUMS`, exact failure records, and no
  fabricated rows.
- Fatal interruption/finalization error: XRAY attempts to create `failure.json`.
  A directory without a valid index and manifest is incomplete and must not be
  used as evidence.

A semantic-read request that downgrades to BAR or passive remains a failed
semantic-read request even if the lower-level capture is useful. A controller
transaction is complete only when both coherent MAIN and coherent RIR evidence
exist for the card. Owner-busy refusal, helper absence, card absence, sparse
MAIN, missing RIR, parser rejection, and planning incompatibility all remain
explicit.

### Offline examples (no device access)

Package one retained XRAY capture with the default export safety policy:

```sh
python3 ./170HX-XRAY.py full-dump xray-bundle-001 \
  --no-live-capture \
  --source retained-level3.json \
  --row-view locked_controller \
  --provenance 'retained helper capture; identity and date in source'
```

Package four one-card captures. They remain separate observations and receive
deterministic specimen ordinals:

```sh
python3 ./170HX-XRAY.py full-dump xray-bundle-four-cards \
  --no-live-capture \
  --source card-01.json \
  --source card-41.json \
  --source card-82.json \
  --source card-c1.json \
  --row-view locked_controller
```

Emit every supported MAIN format, including the three explicitly gated public
projections. `START`/`END` must come from separately documented evidence; they
are not recommended values and are not inferred by XRAY:

```sh
python3 ./170HX-XRAY.py full-dump xray-bundle-all-formats \
  --no-live-capture \
  --source retained-level3.json \
  --include-unsafe-projections \
  --fuseless-start START \
  --fuseless-end END \
  --row-view locked_controller \
  --bounds-provenance 'exact source/date/reason for these bounds'
```

Package a standalone 512-word MAIN binary and a separate eight-word RIR binary:

```sh
python3 ./170HX-XRAY.py full-dump xray-bundle-raw \
  --no-live-capture \
  --source main-u32le.bin \
  --input-format raw-u32le \
  --rir-input rir-u32le.bin \
  --rir-input-format raw-u32le \
  --row-view unknown \
  --provenance 'raw collector and hash documented separately'
```

Bind, but do not execute, an external candidate planner and comparison plans:

```sh
python3 ./170HX-XRAY.py full-dump xray-bundle-bound \
  --no-live-capture \
  --source retained-level3.json \
  --candidate-planner tools/170hx_candidate_plan.py \
  --reference-plan public-plan-a.json \
  --reference-plan public-plan-b.json
```

When working in the research workspace, the explicit discovery flag can bind
the adjacent candidate planner if present:

```sh
python3 ./170HX-XRAY.py full-dump xray-bundle-bound \
  --no-live-capture \
  --source retained-level3.json \
  --bind-workspace-candidate
```

Restrict every plan model to selected goals:

```sh
python3 ./170HX-XRAY.py full-dump xray-bundle-sm-pcie \
  --no-live-capture \
  --source retained-level3.json \
  --goal more_sms \
  --goal pcie_gen4_x16
```

### Live examples and access ceilings

Metadata only, with driver queries disabled for the narrowest implemented live
path:

```sh
sudo python3 ./170HX-XRAY.py full-dump xray-live-passive \
  --max-access passive \
  --backend metadata \
  --no-driver-queries
```

Capture Level 1 and Level 2 separately, using the actual misc-device name:

```sh
sudo python3 ./170HX-XRAY.py full-dump xray-live-bar \
  --max-access bar-read \
  --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf 0000:01:00.0 \
  --register-profile all-safe \
  --no-driver-queries
```

On an exclusively owned, driver-unbound maintenance card, capture ordinary
Levels 1, 2, and 3 as three independent observations:

```sh
sudo python3 ./170HX-XRAY.py full-dump xray-live-semantic \
  --max-access semantic-read \
  --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf 0000:01:00.0 \
  --register-profile all-safe \
  --passes 3 \
  --no-driver-queries \
  --row-view locked_controller \
  --provenance 'exclusive unbound maintenance capture; session log retained'
```

During a separately obtained `2080` transient window, capture only the
zero-device-write Level-2G phenotype. The command returns exit `2` unless every
selected card proves the complete repeated-read qualification; it never reads
MAIN/RIR and never claims the fuse-program gate is usable:

```sh
sudo python3 ./170HX-XRAY.py full-dump xray-live-glitch-window \
  --level glitch-read \
  --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf 0000:01:00.0 \
  --register-profile all-safe \
  --no-driver-queries
```

For multiple explicitly selected, exclusively owned cards, acknowledge the
sequential semantic Level-3 attempt. The sequence stops after the first uncertified
transaction:

```sh
sudo python3 ./170HX-XRAY.py full-dump xray-live-four \
  --max-access semantic-read \
  --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf 0000:01:00.0 \
  --bdf 0000:41:00.0 \
  --bdf 0000:82:00.0 \
  --bdf 0000:c1:00.0 \
  --all-targets \
  --register-profile all-safe \
  --no-driver-queries
```

To request the complete ordinary covered product set—three live observation levels,
every compatible MAIN/RIR transport, every goal, all four offline plan models,
and a hash binding to the candidate planner—use a new output directory and the
explicit projection gate. The `222..511` interval below is the empirical bound
for the retained four-card population, not an official GA100 descriptor:

```sh
xray_source_sha=$(sha256sum ./170HX-XRAY.py | awk '{print $1}')

sudo python3 ./170HX-XRAY.py full-dump xray-live-four-complete \
  --max-access semantic-read \
  --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf 0000:01:00.0 --bdf 0000:41:00.0 \
  --bdf 0000:82:00.0 --bdf 0000:c1:00.0 \
  --all-targets --passes 3 --register-profile all-safe \
  --no-driver-queries --invoked-source-sha256 "$xray_source_sha" \
  --fuseless-start 222 --fuseless-end 511 \
  --bounds-provenance 'empirical four-card 20c2 bound; not official GA100' \
  --sku 8gb --row-view locked_controller \
  --include-unsafe-projections \
  --candidate-planner tools/170hx_candidate_plan.py \
  --provenance 'exclusive unbound maintenance capture; session log retained'
```

The projection gate changes serialization only; it does not grant planning or
write authority. A successful four-card run has three observations and twelve
specimens. Treat any different count, `PARTIAL` completion, or nonzero OTP
counter as a stop condition requiring investigation.

If workloads are active, declare that fact. A semantic request then records an
owner-busy downgrade/refusal; it does not transact with the fuse controller:

```sh
sudo python3 ./170HX-XRAY.py full-dump xray-live-busy \
  --max-access semantic-read \
  --owner-busy \
  --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf 0000:01:00.0
```

Do not add `--allow-bound-controller` merely to turn a partial bundle green.
That option requires a separately configured helper and accepts an unresolved
RM/GSP mutual-exclusion risk; the resulting evidence must retain that fact.

### Verification and consumption examples

Verify hashes, the exact file set, index linkage, file modes, directory modes,
and absence of symlinks:

```sh
python3 ./170HX-XRAY.py verify-full-dump xray-bundle-001 \
  --output xray-bundle-001-verification.json
```

For a verification report inside the bundle, generate it **before** sealing by
an external controlled workflow or keep it outside as above. Adding any file to
an already sealed directory intentionally causes an exact-file-set failure.

Check the manifest with a standard utility as an additional transport check:

```sh
(cd xray-bundle-001 && sha256sum --check SHA256SUMS)
```

Inspect completion and unavailable products without treating them as zeros:

```sh
python3 - <<'PY'
import json
from pathlib import Path
d = json.loads(Path('xray-bundle-001/index.json').read_text())
print(d['completion'])
for item in d['unavailable']:
    print(item['category'], item['reason'])
PY
```

Re-import one binary MAIN export and one RIR export through the strict parser:

```sh
python3 ./170HX-XRAY.py convert-dump \
  xray-bundle-001/levels/imported-001/specimens/specimen-001/exports/main/pass-001/raw-u32le.bin \
  --input-format raw-u32le \
  --output-format xray-json \
  --output reimported-main.json

python3 ./170HX-XRAY.py analyze-rows \
  xray-bundle-001/levels/imported-001/specimens/specimen-001/exports/main/pass-001/raw-u32le.bin \
  --input-format raw-u32le \
  --rir-input xray-bundle-001/levels/imported-001/specimens/specimen-001/exports/rir/pass-001/raw-u32le.bin \
  --rir-input-format raw-u32le \
  --fuseless-start START \
  --fuseless-end END \
  --sparse-policy reject \
  --row-view locked_controller \
  --output reimported-analysis.json
```

Never repair a failed manifest by recomputing hashes in place. Preserve the
failed bundle, determine whether the cause is transfer damage, tampering, or an
unexpected added file, and create a new bundle from the retained source.

## Fast full report and full report plus benchmarks

The `full-report` frontend is the fast inventory/read/dump/plan path. It
creates a new private directory containing
`170HX-XRAY_REPORT_<UTC-timestamp>.md`, `report-index.json`, raw command
evidence, component artifacts, and `SHA256SUMS`. It discovers every present
`20c2`/`20b5`/`2080` function unless exact repeated `--bdf` selectors are
supplied. Every level and component is recorded as `completed`, `skipped`,
`failed`, `not-yet-supported`, or `not-requested`. `not-requested` is a
first-class status; `skipped` is reserved for work that was requested but could
not run because a prerequisite or safety gate blocked it. Absence is never
treated as success.

Fast mode executes no workload benchmark and refuses benchmark-only options
before host access. Its diagnostics, ArchBench, and benchmark-power components
remain explicit `not-requested` records. The separate `full-report-bench`
frontend (alias `full-report+bench`) produces the same report plus diagnostics,
ArchBench, transient 150-W-by-default power control, and sampled power
envelopes.

A complete maintenance-window campaign looks like this after replacing paths
and reviewing every access acknowledgement:

```sh
python3 170HX-XRAY.py full-report-bench /absolute/new/report-directory -- \
  --sudo-read-inventory \
  --read-level passive --read-level bar-read --read-level semantic-read \
  --physical-capture /absolute/path/to/exact-current-level3.json \
  --power-limit-watts 150 \
  --power-sample-interval-ms 100 \
  --bandwidth-bytes 512M --bandwidth-iterations 200 \
  --p2p-min-bytes 4K --p2p-max-bytes 1G --p2p-iterations 20 \
  --media-suite /absolute/path/to/nvmedia-suite.tar.gz \
  --media-suite-sha256 <exact-sha256> \
  --gds-scratch /absolute/path/to/approved/nvme-scratch \
  --gds-size 4K --gds-size 64K --gds-size 1M \
  --gds-size 16M --gds-size 256M --gds-size 1G \
  --gds-io-size 16M
```

`--sudo-read-inventory` permits only the orchestrator's fixed non-interactive
read-only DMI query; it does not enable a GPU setter or arbitrary elevated
command. Omit it when that host policy has not been reviewed, and the report
will preserve the unavailable/failed DMI evidence instead of fabricating it.

The report retains full `nvidia-smi`, `-q`, XML, topology, NVLink and MIG
output; CPU, DIMM, motherboard, BIOS, kernel, driver/module, CUDA/library, PCIe
and NVMe evidence; every covered dump format; specimen-specific 64/80/96-GiB
and up-to-128-SM defect ceilings; both CMP-retained and A100-identity/VBIOS route
models; the 26-profile candidate and seven-profile manifest matrix; and
explicit feature boundaries for ECC, MIG, NVENC, NVDEC, NVJPEG and OFA.

Every executed benchmark scope must prove the exact requested and enforced limit
(the release campaign uses 150 W), original and restored limits, observed draw
minimum/maximum/arithmetic mean, valid and failed sample counts, requested
interval, observed span, exact BDF/UUID, query command and executable hash.
Capability queries are not mislabeled as benchmarks. The integrated typed
storage test covers FP16/BF16/FP32/FP64, packed INT4/UINT4, and signed/unsigned
8/16/32/64-bit storage traffic. P2P covers direct and host-staged paths; GDS,
and media workloads remain capability-gated, while MIG and ECC remain
query-only inventory in the report engine. ArchBench option A expands 192 base
requests plus 43 software-counterpart cases into 235 selected cases across 20
families: packed, tensor, GEMM, quantized GEMM, arbitrary-width integer,
memory, collective, workload, transfer, sparse, FFT, conversion, integer,
scalar, bit, SFU, BLAS, quantization, atomic and launch. A completed run reports
selected, recorded, missing, validated, unsupported and measurement-only cases
separately. It is a broad initial correctness/capability gate, not exhaustive
CUDA operation/dtype/shape coverage, sustained-peak proof, a full-memory sweep,
long-duration stability evidence, sanitizer coverage or profiler evidence.

The report engine itself performs no OTP pulse, VBIOS flash, GPU reset, MIG
reconfiguration, or ECC injection. Glitch-state capture is a distinct
`--include-glitch-read` branch and must not be requested without a real held
state. See [USAGE.md](./USAGE.md) for safe, busy-owner, offline and experimental
examples.

## Opt-in HBM integrity check

`hbm-integrity` holds an exact requested CUDA allocation span on one card,
writes all chunks before reading any back, varies the entire address-keyed
data span, and uses a different marker in every 4-KiB page to locate aliases.
It requires a supported GA100 PCI identity. The full suite checks
address, inverse, walking-one, walking-zero, fixed and deterministic-random
patterns. It records the actual requested/allocated/verified bytes and, when
available, sampled minimum, maximum and average power draw **and power limit**
from query-only `nvidia-smi`. It never sets a power cap or accesses fuse/BAR
registers.

Before a memory workload, the runner queries compute-process owners for the
selected GPU UUID. It refuses a busy card by default. `--preflight-only`
performs the PCI, power and owner checks without creating a CUDA context or
allocating GPU memory:

```sh
python3 170HX-XRAY.py hbm-integrity \
  --bdf 0000:03:00.0 --bytes 1073741824 --preflight-only \
  --output /absolute/new/hbm-preflight.json
```

```sh
python3 170HX-XRAY.py hbm-integrity \
  --bdf 0000:03:00.0 --bytes 1073741824 \
  --reserve-mib 1024 --output /absolute/new/hbm-integrity.json
```

Run only during an idle maintenance window; this is a memory workload run
explicitly outside `full-report` and `full-report-bench`. A live 64-MiB run
passed all seven patterns; no full 64/80/96-GiB run has been completed. The
normal workload queries compute owners again after CUDA context release and
downgrades an unshared `PASS` if another owner appears or that query fails.
Two clear snapshots cannot exclude a transient owner. `--allow-shared`
explicitly overrides the compute-owner refusal and records that choice, but
it does not reserve the GPU or detect graphics owners. A `PASS` establishes a
lower bound for the CUDA-allocatable span and pattern suite actually tested.
It does not prove the complete physical HBM map, inaccessible addresses, ECC
correction, or safety of a future unlock. See
[USAGE.md](./USAGE.md#hbm-integrity-check).

## Per-SM health checks

`sm-health` runs the two externally supplied
[tehroot arithmetic](https://gist.github.com/tehroot/f6adc6c23f196fefc4e963c77cb02a2c)
and [scheduling stress](https://gist.github.com/tehroot/c638ac43da5528c32326e84b0d60f4fd)
scripts on each selected, driver-visible GA100 card. The entry point checks
their pinned SHA-256 values, binds each subprocess to one full GPU UUID,
compares its PCI identity before and after each run, and saves raw output with
parsed status and power-limit endpoint readings. The eight default arithmetic
suites cover FP32, FP64, F16/BF16/TF32/S8/F64 MMA and shared memory. Optional
stress checks scheduling progress over the observed SM ID set, including
sparse ID layouts. Full syntax and exact source revisions are in
[USAGE.md](./USAGE.md#per-sm-health-checks).
At the pinned checker revision, its author had live GA100 validation for FP32
and F16 MMA only. The other six suites remain useful experiments and their
first hardware result can also expose a checker error.

```sh
python3 170HX-XRAY.py sm-health \
  --smcheck /absolute/reviewed/smcheck.py \
  --smstress /absolute/reviewed/smstress.py \
  --bdf 0000:03:00.0 --seconds 10 --stress-seconds 30 \
  --output /absolute/new/sm-health.json
```

The scripts have no declared license, so their source is not bundled. A
`pass-observed` result covers only the CUDA-visible SMs and workloads actually
run. The original arithmetic script reports an aggregate count and first/last
IDs rather than a complete per-suite roster. XRAY records that limitation.
It also requires the checker's passing CPU-anchor gate and positive checked
blocks on every reported SM; an empty `never reached` list is required even
when the final line claims PASS.
It does not infer that hidden, defect-marked or disabled SMs are healthy.
Power readings are before/after endpoints, not sampled minimum, maximum or
average values. The health check does not alter software SM masks.

## Temperature, CUDA, P2P, GDS, media, MIG, and ECC diagnostics

`diagnostics/run_diagnostics.py` is an independently executable, non-persistent
diagnostic orchestrator. Its temperature mode accesses BAR0 only through the
fixed-capture `170hx_xray_therm` helper described below, with the domain-less
`gpcprobe` ABI retained as a legacy fallback; no mode accesses fuse interfaces,
binds or unbinds drivers, resets a card, flashes firmware, invokes privilege
escalation, or reboots. It
maps CUDA-runtime and NVML/`nvidia-smi` identities by full PCI BDF because their
numeric ordinals can differ on a mixed-GPU host.

The modes are `inventory`, `temperature`, `bandwidth`, `p2p`, `gds`, `media`,
and `full`. Every
report is one fail-closed JSON document containing command arguments, executable
hashes, timestamps, stdout/stderr hashes, selection rationale, and cleanup state.
An output path must be new; the runner refuses to overwrite it.
Diagnostics orchestrator 2.0.0 retains the top-level
`170hx-xray-diagnostics-v1` contract while emitting bidirectional P2P component
schema `170hx-xray-p2p-v2` and typed bandwidth component schema
`170hx-xray-cuda-bandwidth-v3`; temperature uses
`170hx-xray-ga100-temperature-census-v8`/collector 1.7.0, and query-only feature
inventory uses `170hx-xray-ga100-feature-census-v1`.
Every mode also emits a strict query-only feature census bound independently by
PCI BDF and UUID. It preserves complete `nvidia-smi -q` text/XML, ECC
current/pending mode and corrected/uncorrected volatile/aggregate counters, MIG
current/pending mode plus GPU/compute-instance profile listings, NVLink status,
and encoder/decoder session counters. These are inventory observations, not
proof that MIG isolation or a new media operation works. NVJPEG requires the
external media suite. The OFA probe only hashes the resolved host library and
queries `NvOFGetMaxSupportedApiVersion`; it creates no CUDA context or OFA
session, is not bound to a selected GPU, and is not functional OFA evidence.
It rejects duplicate JSON keys and non-finite input constants and emits strict
JSON. The CUDA helper rejects non-positive or non-finite timing denominators.
The current validation record pins the exact test totals and hashes; older
thermal-v4/v5 totals are historical and do not validate the v8 safety
contract.
Owner-selected CUDA binaries, compilers, GDS tools, ffmpeg builds, and media
scripts remain unsandboxed trusted-code inputs; their recorded hashes identify
the bytes but do not establish that those programs are safe.

Inventory every present CMP 170HX/A100:

```sh
python3 diagnostics/run_diagnostics.py inventory \
  --output inventory.json
```

Inventory one exact device, or repeat `--bdf` for an explicit set:

```sh
python3 diagnostics/run_diagnostics.py inventory \
  --bdf 0000:01:00.0 \
  --output inventory-01.json
```

Run the default temperature census on every selected GA100. This is fixed MMIO
read access: it does not change a selector, trigger a sample, write `TS_AUTO`,
or read any FBPA IEEE1500 `DATA` port. `DATA` is read-to-advance, so the 24
unicast ports are omitted by default rather than mislabeled passive. The report
retains a null `data` value plus a zero `hbm_data_read_mask`, and records each
FBPA's non-DATA context (`CFG1`, `TEST_MACRO`, `INSTR`, `MODE`, `SHWIR`,
`SHWDR`, and `STATUS`), fixed GA100 FBP-pair groups, hwmon, and a non-canonical
`nvidia-smi` fallback. Without an explicitly acknowledged DATA observation,
per-site HBM Celsius remains null even when the surrounding transaction context
looks temperature-shaped.
Readout endpoints are not asserted to be distinct physical sensors, and N/A is
retained as null rather than zero:

The `hbm_stack_groups[].stack` letters are XRAY's sequential labels for
firmware site ordinals 0 through 5 (`A` through `F`); they are not names stored
by firmware or a board-silkscreen convention. The memberships, not the
letters, are authoritative. Public `hbmmap` presents those same ordinals in
the letter order `A,E,B,C,F,D`, so compare tools by the reported FBP/FBPA member
set rather than by a bare letter.

Keep channel counts separate from physical-sensor claims. The maximum supported
hardware-backed logical census is 32 endpoints: 24 addressable GPC/BJT
endpoints (8 GPCs × 3 BJTs), one central SYS TSENSE, one distinct GPU_SCI
MINI_TSENSE, and six firmware HBM site maxima. This is not a claim of 32
physical diodes: an HBM site maximum may aggregate die sensors. The eight
aggregate/provider words, 24 FBPA apertures, indexed and snapshot readouts,
SCI/THERM byte aliases, statistics accumulators, direct analog words, and NVML
channels are alternate views, latches, or derived values and are not added to
32. On the tested four-card 64-GiB state, 15 GPC/BJT endpoints were valid per
card. Historical thermal-v4 DATA reads suggested four live HBM sites and 16
responding FBPA views per card, but that acquisition is now explicitly labeled
stateful and is not evidence from the passive v5 profile. NVML field 82 remains
a combined memory channel, not a six-site inventory.

```sh
make -C kernel -f Makefile.therm abi-test
make -C kernel -f Makefile.therm
sudo insmod kernel/170hx_xray_therm.ko
```

The default `auto` backend prefers `/dev/170hx_xray_therm` and falls back to
`/dev/gpcprobe` only when the dedicated device is absent. The dedicated ABI has
no caller-selected address primitive: one ioctl returns a fixed register image,
full-domain PCI identity, completion/status journal, context-before/after data,
`OPT_TS_DIS_MASK`, and `STATUS_OPT_GPC`. Pure capture opens the device
`O_RDONLY`; semantic snapshot or acknowledged HBM DATA capture requires
`O_RDWR`, and the kernel independently rejects those flags unless the file has
`FMODE_WRITE`. All seven fixed selector-dependent payload reads are
unconditionally omitted to close the owner-race window; the omission policy is
sealed as `selector_dependent_skipped_mask=0xf`, not inferred from `READINCR`.
The fixed read-count contracts are 255 for pure capture, 385 plus 1..1000
trigger-poll reads for semantic snapshot, and 409 plus the same poll range when
all 24 HBM DATA reads are explicitly acknowledged. `hbm_data_read_mask`
independently proves which, if any, read-to-advance
FBPA DATA ports were actually consumed; a zero DATA word with its mask bit clear
means “not observed,” never temperature zero.
Before the first semantic write, the helper also requires multiple independent
fixed BAR sentinels to pass a liveness check; a dead or incoherent aperture is
rejected before the trigger or selector can change.

Every report binds `temperature_probe.py`, `xray_therm.py`, and
`nvml_temperature.py` by SHA-256. Dynamically loaded siblings are compiled from
the same byte buffer that is hashed. Once the capture ioctl has accepted its
ABI, flags and card identity and acquired the per-card mutex, operational
refusals and transaction failures return a completion/counter/restore journal,
subject to successful userspace copyout. Earlier copy-in, ABI/flag/identity,
allocation or interrupted-lock failures return only `errno`. An incomplete pure
capture is never decoded from the helper's zero-filled output buffer, and
partial write offsets are explicitly reconstructed from the fixed kernel write
alphabet and exact counter rather than mislabeled as a per-write hardware log.

```sh
python3 diagnostics/run_diagnostics.py temperature \
  --temperature-access bar-read \
  --output temperatures-passive.json
```

Select an exact card, a non-default helper device, or disable fallback driver
queries while retaining raw MMIO/hwmon observations:

```sh
python3 diagnostics/run_diagnostics.py temperature \
  --bdf 0000:01:00.0 \
  --temperature-probe-backend gpcprobe \
  --temperature-probe-device /dev/gpcprobe \
  --temperature-no-driver-queries \
  --output temperatures-01.json
```

`semantic-read` is operationally write-bearing. Per selected card the dedicated
helper issues
exactly one global snapshot trigger, walks the 8 GPC × 3 BJT selector matrix,
and mandatorily restores and verifies the entry selector in-kernel. Its fixed
write alphabet contains only `0x2085c` and `0x20840`; it never writes `TS_AUTO`.
Successful output additionally requires status/pure/snapshot completion,
trigger self-clear, no selector race, unchanged autopoll/sentinels, exactly 26
writes, and agreement between all valid 8x3 endpoints and the two population
masks. The run is
refused without the selector-write acknowledgement, or when a finite driver
utilization sample is absent/above the threshold unless the owner explicitly
accepts the active/unknown-workload risk:

```sh
python3 diagnostics/run_diagnostics.py temperature \
  --bdf 0000:01:00.0 \
  --temperature-access semantic-read \
  --temperature-acknowledge-selector-write \
  --temperature-max-utilization 5 \
  --output temperatures-snapshot-01.json
```

Ordinary semantic mode still omits the 24 HBM `DATA` ports. To consume those
read-to-advance latches, add the separate acknowledgement below. This does not
start a fresh IEEE1500 temperature transaction; it reads the existing DATA
state, records the exact 24-bit observation mask, and is deliberately not a
passive operation:

```sh
python3 diagnostics/run_diagnostics.py temperature \
  --bdf 0000:01:00.0 \
  --temperature-access semantic-read \
  --temperature-acknowledge-selector-write \
  --temperature-acknowledge-hbm-data-read-to-advance \
  --temperature-max-utilization 5 \
  --output temperatures-snapshot-with-stateful-hbm-data-01.json
```

Driver-bound semantic capture has a second, independent gate. It requires both
an intentionally loaded helper and an invocation acknowledgement:

```sh
sudo rmmod 170hx_xray_therm
sudo insmod kernel/170hx_xray_therm.ko allow_bound_snapshot=1
python3 diagnostics/run_diagnostics.py temperature \
  --bdf 0000:01:00.0 \
  --temperature-access semantic-read \
  --temperature-acknowledge-selector-write \
  --temperature-acknowledge-bound-snapshot \
  --output temperatures-bound-snapshot-01.json
```

The orchestrator never loads modules or elevates privilege. Enabling the module
parameter is therefore an explicit owner action outside the diagnostic run.

Only after independent workload verification, bypass that gate explicitly:

```sh
python3 diagnostics/run_diagnostics.py temperature \
  --bdf 0000:01:00.0 \
  --temperature-access semantic-read \
  --temperature-acknowledge-selector-write \
  --temperature-no-driver-queries \
  --temperature-allow-active-workload \
  --output temperatures-snapshot-override-01.json
```

The output contract lists direct NVML fields 82 and 308, TemperatureV GPU and
GPU_MAX, ThermalSettings channels, and margin/threshold calls using direct
ctypes NVML calls. Every return code is retained; failed or unsupported calls
remain null, and an outer field-query failure can never turn zero-initialized
items into false successes. Current `nvidia-smi` results are labeled fallback,
not canonical; each fallback value retains raw text, status, type, timestamp,
and whole-command latency. SFP9.5 `shadow`, invalid, and reserved states are null.
Autopoll is decoded from bit 15. The public `hbmmon` snapshot recipe clears bit
17, which changes the interval field and does not disable autopoll on GA100;
XRAY never copies that operation.

The optional board VRM temperature is a separate PMBus class, not part of the
32-endpoint BAR0 census. Newer VFI code uses MP2888B address `0x25` and
`READ_TEMPERATURE_1` command `0x8d`, but the board-specific conversion remains
unresolved (`0.125` versus `0.1` °C/LSB candidates). XRAY therefore records no
fabricated VRM Celsius value and does not silently fold Pico/I2C data into GPU
thermal output.

Run the verified global-memory copy kernel for every selected GA100 device. The
kernel records FP16, BF16, FP32, FP64, packed INT4/UINT4, and native
INT8/UINT8/INT16/UINT16/INT32/UINT32/INT64/UINT64 storage traffic, plus NVML
power/clock/temperature, SM count, VRAM, bus width and BDF. INT4/UINT4 use two
logical nibbles per byte and explicitly report logical width, physical storage
width, packing ratio, signedness, and logical element count. Signed and unsigned
results measure typed loads/stores only; they are not integer ALU, Tensor Core,
quantized-inference, or conversion throughput. Rates always count physical
storage bytes. Each type owns a separately labeled NVML bracketing window with
sample/failure counts and power, clock, GPU-temperature and utilization
averages/maxima; root telemetry is explicitly an aggregate of those disjoint
windows, not one continuous sampling interval. Every result is accepted only
after a complete out-of-band buffer
scan, exact request/schema checks, and finite positive timing. GA100 has no
native FP8 arithmetic, so byte traffic is not mislabeled FP8:

```sh
python3 diagnostics/run_diagnostics.py bandwidth \
  --bandwidth-bytes 512M \
  --bandwidth-iterations 200 \
  --output bandwidth.json
```

Run both directional direct CUDA peer copies and both directional pinned-host
D2H-then-H2D staging for every power of two in the requested interval. Peer
capability is reported in CUDA's access direction; a source-to-destination copy
running on the destination stream therefore requires destination-to-source
access. The orchestrator selects the two CUDA-mapped cards with the best
negotiated PCI generation/width and records its deterministic tie break. Every
path is poisoned before use and then fully scanned outside the timed region.
Host-staged GB/s counts payload once although it traverses PCIe twice:

```sh
python3 diagnostics/run_diagnostics.py p2p \
  --p2p-min-bytes 4K \
  --p2p-max-bytes 1G \
  --p2p-iterations 20 \
  --output p2p.json
```

GDS/cuFile requires at least one explicitly allowed existing scratch directory.
Only a freshly created child is used; symlinked roots are rejected and the exact
owned child is verified and removed in `finally`. Repeat `--gds-scratch` to offer
multiple NVMe mounts and repeat `--gds-size` for a custom power-of-two matrix:

```sh
python3 diagnostics/run_diagnostics.py gds \
  --gds-scratch /mnt/nvme_4tb \
  --gds-size 4K --gds-size 64K --gds-size 1M \
  --gds-size 16M --gds-size 256M --gds-size 1G \
  --gds-size 4G --gds-size 16G \
  --gds-io-size 16M \
  --output gds.json
```

GPU and NVMe are selected jointly. Negotiated and advertised PCIe generation and
width remain the primary ranks; tied pairs prefer a shared PCI root, then a shared
NUMA node, then the shortest resolved-sysfs ancestry before the BDF/path tie-break.
The report records every candidate, score, selected pair, and rationale.

`GPUD` output establishes a cuFile GPU-buffer path, not necessarily pure PCI
peer DMA. Inspect the embedded `gdscheck` facts: compatibility mode, IOMMU, ACS,
and `use_pci_p2pdma` can materially qualify the result. A pass requires successful
write/read exit status, positive finite throughput, `XferType: GPUD`, and an exact
`Verifying data` marker followed by a valid GPUD verification-read record from the
`-V` write. Missing, malformed, non-finite, or negative metrics fail closed. A
zero average latency from a one-operation case is retained as
`unmeasurable_zero` (`latency_valid: false`) without invalidating an otherwise
verified transfer. No temporary child is created until identity and capability
gates succeed; afterward the exact owned child is removed from `finally` on
success, validation failure, timeout, exception, or interruption.

The media mode takes an owner-supplied suite/archive only when its exact SHA-256
is supplied. It isolates each card by UUID, records authoritative NVDEC/NVJPEG
API results verbatim, and uses ffmpeg NVENC only when a compatible encoder is
actually present:

```sh
media_sha=$(sha256sum /absolute/path/to/nvmedia-suite.tar.gz | awk '{print $1}')

python3 diagnostics/run_diagnostics.py media \
  --media-suite /absolute/path/to/nvmedia-suite.tar.gz \
  --media-suite-sha256 "$media_sha" \
  --output media.json
```

Plan a complete campaign, including the default passive temperature census,
without launching diagnostic subprocesses:

```sh
python3 diagnostics/run_diagnostics.py full \
  --dry-run \
  --gds-scratch /mnt/nvme_4tb \
  --media-suite /absolute/path/to/nvmedia-suite.tar.gz \
  --media-suite-sha256 "$media_sha" \
  --output full-dry-run.json
```

Run the complete campaign after reviewing that dry-run:

```sh
python3 diagnostics/run_diagnostics.py full \
  --gds-scratch /mnt/nvme_4tb \
  --media-suite /absolute/path/to/nvmedia-suite.tar.gz \
  --media-suite-sha256 "$media_sha" \
  --bandwidth-iterations 200 \
  --p2p-min-bytes 4K --p2p-max-bytes 1G \
  --output full.json
```

`--include-2080-observation` inventories PCI ID `2080` as observation-only. If
selected, temperature mode can record it under the same exact-BDF contract; it
is never selected automatically for bandwidth, P2P, GDS, or media workloads, and
does not assert that the card is glitched, that DSOV is zero, or that OTP is
available. CUDA benchmark buffers are capped at 4 GiB and iteration counts at
10,000; GDS test files are capped at 1 TiB. The live 2026-11-23 four-card evidence
and exact limitations are in the
[`final XRAY 4.0.0 diagnostics report`](docs/PROVENANCE.md#workspace-only-evidence).
The current integer-width/per-dtype telemetry capture is in the
[`XRAY 4.2.0 bandwidth-v3 evidence`](docs/PROVENANCE.md#workspace-only-evidence),
the ordinal-first temperature-v4 capture is retained as historical stateful-read
evidence in
[`XRAY 4.2.0 thermal-v4 evidence`](docs/PROVENANCE.md#workspace-only-evidence),
and the controlling cross-check is the
[`XRAY 4.2.0 validation report`](docs/PROVENANCE.md#workspace-only-evidence).

## Artifact contract

Current artifacts use these identifiers:

| Artifact | Identifier | Meaning |
|---|---|---|
| capture/schema/analysis | `170hx-xray-v1` | Observations, provenance, counters, and decoded evidence. |
| plan | `170hx-xray-plan-v1` | Hash-bound, non-executable per-specimen goal assessment; zero operations. |
| apply result | `170hx-xray-apply-dry-run-v1` | Integrity/structure validation only; zero writes. |
| legacy full-write readiness | `170hx-xray-full-write-readiness-v1` | Explicit blocker/lifecycle report; optional confirmation-only UX; unconditional `EOPNOTSUPP` for v1. |
| v3 sealed manifest | `170hx-xray-otp-sealed-manifest-v3` | One exact `20c2` BDF/profile, exact-current capture, full images, independent semantic replay, blank-row allowlist, exact backend version, and armed-image equality policy. |
| v3 review receipt | `170hx-xray-vfi-append-review-receipt-v1` | Exact typed owner review bound to the final manifest; not a production signature. |
| v3 live journal | `170hx-xray-vfi-append-journal-v1` | Create-only, fsync-per-event, hash-chained setup/attempt/verification/terminal record. |
| power-cycle attestation | `170hx-xray-power-cycle-attestation-v1` | Operator-supplied, hash-bound physical power/identity statement. |
| cold receipt | `170hx-xray-vfi-append-cold-receipt-v2` | Exact two-pass native cold MAIN/RIR persistence closure; planner no-op and feature validation remain separate. |
| full-dump index | `170hx-xray-full-dump-v1` | Deterministic bundle inventory, per-product status, and file hashes; no execution authority. |
| full-dump verification | `170hx-xray-full-dump-verification-v1` | Exact-file-set/hash/mode validation; self-consistency, not authenticity. |
| kernel helper | XRAY ABI 6 | Fixed-width full-domain identity, XRAY-specific ioctl namespace, allowlisted READ32, complete helper-serialized MAIN/RIR double-pass dumps, controller-IFF-aware software-redirection gate, hardened command accounting, and last journal. |
| thermal helper | thermal ABI 5 | Module 1.5.1; full-domain identity; pure `O_RDONLY` and semantic/HBM `O_RDWR` plus kernel `FMODE_WRITE`; seven unconditional selector-dependent omissions (`0xf`); 255 / 385+polls / 409+polls read contracts; optional one-trigger/24-selector/restored semantic snapshot; explicit HBM DATA mask; population masks; and no generic MMIO primitive. |

For every capture, retain together:

- the JSON artifact and SHA-256;
- exact script and kernel-module hashes;
- helper ABI/module parameters and kernel version;
- full BDF, PCI/subsystem identity, physical card label, and session time;
- NVIDIA driver/VBIOS versions where driver queries were intentionally used;
- the unbind/rebind result and relevant kernel log; and
- explicit FF/IFF boundary provenance if a decode was attempted.

Do not edit a raw capture to make tools agree. Put interpretations in a new
derived artifact or evidence report and preserve the source hash.

## Known limits

- The public authoritative GA100 fuse descriptor (`ga100_f.json` or equivalent)
  is unavailable.
- Register names and widths do not prove FF chain/block/bit coordinates.
- Coherent controller rows do not prove a proposed topology is valid; active IFF
  rows must be compared only in like-for-like planes.
- Clean CRC status is not semantic validation.
- NVIDIA driver/GSP internal side effects are opaque.
- The helper's mutex does not coordinate with proprietary RM/GSP locks.
- Hardware population, defective units, HBM routing, NVLink/U11/ROM support,
  power delivery, and board variant must be established per specimen.
- Software-IFF RAM, permanent IFF records, conventional fuses, and RIR are
  distinct mechanisms.
- Existing 1 bits, later FF precedence, IFF effects, RIR corrections, control
  fuses, and every interruption prefix all matter to a safe plan.
- No retained capture or candidate plan by itself authorizes voltage glitching
  or fuse burning; v3 requires a new manifest-specific review receipt and live
  runtime confirmations.

## Release provenance

The immutable RAY 3.4.0/3.7.0 capture and predecessor-release hashes remain in
the legacy evidence tree. [`RELEASE_HASHES.md`](./RELEASE_HASHES.md) is the
current XRAY 4.11.0 public identity ledger. Recoverable pre-migration archives
and their checksums are under
[`release-backups/pre-xray-3.7.0-2026-11-23`](docs/PROVENANCE.md#workspace-only-evidence).
The legacy manifest separately identifies
the historical 3.1.1 helper builds: the first `ai-ws` build was deliberately never
loaded after the failed unbind incident; a fresh post-reboot rebuild from the same
reviewed 3.1.1 source was loaded only around each unbound card's controller read,
then unloaded. The immutable captures retain that historical source/module boundary.
A hash establishes byte identity, not hardware safety or authorization.

The old 4.2 validation notes that described unavailable Python security tools,
a Clang Kbuild flag blocker, and 780 outstanding Linux-format differences are
historical and superseded. The current exact commands, bounded static-analysis
findings, final GCC/LLVM/KUnit builds and pinned Linux-format result are in
[`STATIC_AND_KERNEL_VALIDATION_2026-12-02.md`](docs/STATIC_AND_KERNEL_VALIDATION_2026-12-02.md).
The broader 2026-11-28 Sparse/clang-tidy/object-equivalence record remains a
historical checkpoint for the files it names.

## License

Original first-party userspace source and documentation are copyright 2026
Fabiano Anemone (`fabiano.anemone@gmail.com`) and licensed under the
[GNU Affero General Public License, version 3 or later](./LICENSE). See
[`NOTICE`](./NOTICE) for the exact boundary. Derived observation helpers retain
their file-level GPL-2.0-only identifiers and Linux syscall-note exceptions.
The first-party optional sealed-contract module, policy, model and UAPI sources
are dual-licensed `GPL-2.0-only OR AGPL-3.0-or-later`, with the optional modules
declaring `MODULE_LICENSE("GPL v2")`. The ArchBench 0.2.0 submodule is the
reviewed AGPL-3.0-or-later repository content;
third-party evidence retains its own provenance and is not relicensed by XRAY.

## Credits and provenance

The single significance-ordered, source-qualified contributor list is
[`docs/CREDITS.md`](./docs/CREDITS.md). It includes the core exploit, firmware,
cryptography, VFI, glitching, fuse-capture, software-unlock and test contributors;
all materially used repository authors; and the authors/uploaders of important
Discord evidence. In particular, it records xPatrik as the verified uploader of
the original `CMPGlitch.zip`, RazK/`port00` as the verified uploader—but not
proven author—of `ff_message3.txt`, and Samuel Hayden as author of the four
warnings quoted by that text. Unverified requested attributions remain visibly
qualified rather than silently promoted.

XRAY is a synthesis and independent reimplementation of ideas tested against
the following pinned research inputs. Attribution does not mean that every
upstream claim is accepted. The local
[`SOURCE_INDEX.md`](docs/PROVENANCE.md#workspace-only-evidence) and the runbook record
the trust boundaries and contradictions. The controlling current public-source
audit is [`docs/UPSTREAM_RECONCILIATION_2026-12-10.md`](docs/UPSTREAM_RECONCILIATION_2026-12-10.md).
The [12 December source refresh](R&D/research-evidence/upstream-refresh-2026-12-12.md)
records four advanced references, including CiMP `ea2878d`, and the two
reviewed SM diagnostic gists. Existing source-native fixtures keep their
earlier exact revision pins.
The December 10 [CMP Wiki search index](R&D/research-evidence/cmp-wiki-voltage-search-index-2026-12-10.md)
lists all 138 distinct pages and their exact revision IDs and content hashes.
A [read-only revision watch](R&D/research-evidence/cmp-wiki-revision-watch-2026-12-10.md)
checks those pinned pages for changes; its first local check found 138/138
current, and its [first hosted manual run](https://github.com/anoane/170HX-RAY/actions/runs/48581950511)
also found 138/138 current, without importing technical claims or authorizing
hardware actions.
An [API-search discovery adjunct](R&D/research-evidence/cmp-wiki-api-discovery-2026-12-10.md)
pins 31 exact API-search title/page-ID pairs from a
[hosted bootstrap run](https://github.com/anoane/170HX-RAY/actions/runs/48590242050)
and checks them weekly for missing prior hits or new candidates. That API
query omitted 107 pages in the larger inventory, so it cannot establish that
every relevant Wiki page has been found.
The newer [full-inventory scraper and source catalog](docs/CMP_WIKI_SCRAPER.md)
captured all 418 article pages, 38 File pages and uploads, and five Cargo
tables at exact revisions on 12 December. The [capture audit](R&D/research-evidence/cmp-wiki-full-snapshot-2026-12-12.md)
shows that the earlier 138 pages were unchanged and that repeated wiki
citations collapse to fewer underlying references. Raw page and attachment
bytes are kept in a local research archive; no wiki claim automatically
changes XRAY's map, planner or execution gate. A new
[456-page metadata watch](tools/check_cmp_wiki_full_inventory.py) compares
the full page/revision/upload inventory without publishing wiki content; its
first local live comparison reported no drift. The daily/manual workflow is
present but has not yet been run on GitHub.

| Source | Pin used here | Contribution / boundary |
|---|---|---|
| [matstatman/gpcprobe](https://github.com/matstatman/gpcprobe) | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` | GPL-2.0 kernel BAR/ioctl lineage. XRAY fixes identity, BAR, ownership, bounds, and transaction deficiencies. Its Python frontend was not copied and has no clear repository-level license. |
| [Kate Land, “Using voltage glitching to unlock the A100”](https://blog.kate.land/posts/using-voltage-glitching-to-unlock-the-a100/) | accessed 2026-11-17 | Primary account and conceptual VFI provenance; not a complete permanent-fuse procedure. |
| [kate-land/ga100vfi](https://github.com/kate-land/ga100vfi) | current `39b7bfe5a148731d90a052b13cad6d69188c59bf`; historical tree preserved locally at `b71e3990cc652a07cdbb5c6d1192e3e8116692d2` | Current upstream withdraws the obsolete PCB/firmware and redirects to community implementations. Technical analysis of Kate's original hardware, firmware and captures uses the separately pinned historical tree; it contains no complete FF writer. |
| [dalzyu/pico-ga100vfi](https://github.com/dalzyu/pico-ga100vfi) | `f342d996c02b63a09430febb7a725c271ef13591` (2026-12-01) | Current 3-D adaptive Pico search/telemetry implementation. The latest delta is documentation/funding only; its classifier still writes EN_SW, and a favorable result is not fuse-write authorization. |
| [portz3r0/pico-ga100vfi-console](https://github.com/portz3r0/pico-ga100vfi-console) | `6afdf81594f35ce2d0d6761694eb0aa8ee5c449b` (2027-01-02 +11:00); [2.1.2 audit](docs/UPSTREAM_RECONCILIATION_2027-01-02.md), [2.1.1 audit](docs/UPSTREAM_RECONCILIATION_2027-01-01.md), [2.1 audit](docs/UPSTREAM_RECONCILIATION_2026-12-31.md) | Console 2.1.2 adds row descriptions/receipts, version/build display, crash evidence, blacklist startup-image handling and wider Hunt bridge suppression. XRAY retains independent source-bound observations and guards; it does not run broad shared-bridge masking. The source still uses the wrong SERR bit and supplies no new fuse coordinate or physical OTP qualification. |
| [darkmaniac7/cmp170hx-8gb-vfi-tools](https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools) | `00ae163296bfd2f23e58e493fc73ee523fb99a0b` (2026-12-26, −06:00); [latest audit](R&D/research-evidence/upstream-refresh-2026-12-29.md) | Latest commit adds interrupted-burn guidance and 10 GB completion checks; 8 GB map, burner and firmware unchanged. XRAY ports conservative recovery guidance and complete-image pair review without importing missing-row-as-parity behavior. |
| [repeaterdroid/cmp170hx-mig-nvdec-nvjpg-ofa-unlock](https://github.com/repeaterdroid/cmp170hx-mig-nvdec-nvjpg-ofa-unlock) | `e3826fee39583f1e8f03ef97c1914f3631f1c005` (2026-11-22) | One-card SYS_PIPE/NVDEC/NVJPG/OFA burn-and-function report. It raises coordinate confidence but does not separate the two NVJPG/OFA bits or supply an independently sealed campaign bundle. |
| [repeaterdroid/cmp170hx-hbm-vhbm-timings-remapper](https://github.com/repeaterdroid/cmp170hx-hbm-vhbm-timings-remapper) | `b6c2b169a58e6f784fd44aeb2b467e1da6e6a70c` (2026-12-14); [audit](docs/HBM_POWER_RRL_RESEARCH_2026-12-15.md) | Candidate HBM VRM, timing and InfoROM RRL observation points. Its control paths have voltage-result, readback, ownership and raw IFR comparison gaps; XRAY imports no voltage, clock, timing or SPI writer. |
| [sayhellotojungle/cmp170hx-ffcalc](https://github.com/sayhellotojungle/cmp170hx-ffcalc) | `30f46ff663fe6d631a70b42d0399926aab06b943` (2026-12-07) | Adds experimental FP64/ECC/remapper columns, RECONFIG bytes and unknown-block inventory. Column burns are author-labeled untested; the allocator remains fixed to 222–487 despite live IFF evidence. |
| [scrameta/cmpunlocker_fused](https://github.com/scrameta/cmpunlocker_fused) | `d3dad998c85fe7e253ab15c176bd51a3a86916f4` (2026-12-05) | Volatile software continuation plus new core/HBM/max sensors and HBM governor controls. It adds no permanent fuse coordinate or validated ECC correction. |
| [sayhellotojungle/cmpunlocker](https://github.com/sayhellotojungle/cmpunlocker) | `65762126633a679d14e98244feda363fc95afe8f` (2026-12-11) | Adds HBM governor refusal/slow-transition counters to its previously reviewed converted-`20b5` driver path; no new fuse or glitch plan. |
| [sayhellotojungle/a100-unlock-lite](https://github.com/sayhellotojungle/a100-unlock-lite) | `8ba9301b4943b3a30178e84bb289bbd93ef23941` (2026-12-11) | Adds native `20c2/2082` volatile 40/64/80-GiB geometry and post-driver Gen4 controls. Explicit 80 GiB can proceed after a warning on eight partitions, so it is not a memory-health proof; FP64, P2P and ECC remain functionally unverified. |
| [scrameta/cmp170hx-burn-tool](https://github.com/scrameta/cmp170hx-burn-tool) | `28e49d3cbae878ab4b15075a6d914bf600408dd0` (2026-11-28) | Offline model with live-IFF-boundary tightening. Its mandatory sacrificial FF row conflicts with XRAY policy; its README and a wiki-linked Dec 2 usage claim are unresolved. |
| [honzapatCZ/ga100-fuse-db](https://github.com/honzapatCZ/ga100-fuse-db) | `8e604e8f1961e61865d1f0ccbd4e4e072988c612` (2026-11-30) | Provenance-tagged field catalog and review-only UI, based on older ffcalc/CiMP pins; contested ECC/control polarity remains explicitly unknown. |
| [Sacha-FALL/CMP-Pogo](https://github.com/Sacha-FALL/CMP-Pogo) | `130f8ce248258e998649dd8c8a1c7d714f94bf4d` (2026-12-16) | README adds assembly, contact and optional NVVDD-sense guidance; no waveform or success-rate data. Its CC BY-NC-ND assets are not copied into XRAY. |
| [sayhellotojungle/esp32-ga100vfi](https://github.com/sayhellotojungle/esp32-ga100vfi) | `b318485cba9e33905cc966814621c565f88f3f53` (2026-12-05) | Adds PCIe link-rate inspection and a Gen1 retrain-time hypothesis, explicitly unmeasured; HTTP selection and `env.sh` generation changed. |
| [lixiangwuxian/170hx-rir-tool](https://github.com/lixiangwuxian/170hx-rir-tool) | historical `03a612af5f6ebfdd8df50fe9e88cacce7c512a54`; fetched `6e58e40c4c0fd6ef298c6fb709e3b868bc82e400` (2026-11-29) | The remote rewrote history; C source was unchanged while docs changed. Its 10 GB RIR path cannot be transplanted automatically to an 8 GB card. |
| [JRex286 GA100 fuse gist](https://gist.github.com/JRex286/0480d2b2b35ad594e57b6543952be307) | `0db3baa71954009c4e2269544b6b74a67f1fa08e` (2026-05-31) | Comparative empirical register table; not an authoritative physical descriptor. |
| Supplied `Double_Precision__SS1.txt` | SHA-256 `f1dce77f6a911deeca779f820409ccdbb05e5c2ce6349027e880ff50dc0d9327` (received 2026-11-26) | Correctly bounds the static evidence: bit 26 tracks DP in the supplied specimens, while invariant bit 27 cannot establish its own control/undo behavior. |
| Supplied `allspark.md` / hosted `docs/ALLSPARK.md` | SHA-256 `8fded81fc28a994441c5a776bcad70009e30b57da0dd849f4a7d97ad037cf671` for the supplied body (received 2026-11-26) | Petri Krohn community synthesis dated 2026-11-18 through 2026-11-20. The supplied and hosted bodies are one secondary source, not two independent confirmations or write authority. |
| [ahnguyen17/ga100-fuse-re](https://github.com/ahnguyen17/ga100-fuse-re) | `74dfb1666e35d87c9460c99c8d209330700a5aee` | Two-card raw data and hypotheses, used only through an adversarial audit. |
| [Consensus-Protocol/cmp170hx wiki](https://github.com/Consensus-Protocol/cmp170hx/wiki) | wiki commit `2b7e527ab047704d09d8e43be89e42a662a515fe` | Hardware/unlock history and field reports; July/pre-VFI secondary synthesis, not November fuse authority. |
| [CMP Wiki unlock index](https://cmp.wiki/wiki/Unlocks) and [CMPGlitch archive](https://cmp.wiki/wiki/CMPGlitch_fuse_research_archive) | mirrored 2026-11-21 | Mutable community index and one-card archive. The owner-supplied xPatrik ZIP and sanitized publication copy are retained separately and are not programming authority. |
| [kprinssu/ga100-ff-tools](https://github.com/kprinssu/ga100-ff-tools) | `594e83ddd336469aea303d466d0c1d2a1edb2d05` (2026-11-20) | Useful capture/journal/confirmation concepts, independently reviewed. Its current planner still fixes FF end at 487, omits structured IFF/RIR binding, and its burner retains program-source, timing, reset and recovery gaps. No code was copied because the repository has no license. |
| Supplied `@dstoro` archives | dated 2026-11-17 and 2026-11-21; embedded checksums verified | Strongest retained raw persistent 16-record append and cross-plane IFF evidence; no functional 80-GiB/SM/link proof, and later RIR is a copied reference. |
| [Zagitta/gpu-unlock](https://github.com/Zagitta/gpu-unlock) 3.0.0-beta | `9c121fc27ff3f1df7f624fba2abf4d2bb7048e49` (2026-12-02) | Makes HBM idle configurable per card and reduces ROM override size for larger fleets; still a software continuation, not an OTP planner. |
| [matstatman/hbmmon](https://github.com/matstatman/hbmmon) | `59735878cd99f80be185f3449856bdb09bb56f63` | Runtime HBM/TPC telemetry ideas; default probes write temporary state and exception-path restoration is incomplete. |
| [tehroot SM checker](https://gist.github.com/tehroot/f6adc6c23f196fefc4e963c77cb02a2c) and [stress checker](https://gist.github.com/tehroot/c638ac43da5528c32326e84b0d60f4fd) | `815d9e8ad5de28d8a3297a812d1fb4dc55b7b64d` and `de65553fbcc83de2bb44ee4f613bfe74bf9cefdc` | Optional external arithmetic and scheduling diagnostics. Their source is not bundled because neither gist declares a license. XRAY binds supplied copies by SHA-256 and reports their separate evidence limits. |
| [dev-boz/cmp170hx-testsuite](https://github.com/dev-boz/cmp170hx-testsuite) | `c86cf87352e6f820cadb35338525e492da58863a` | Useful post-change tests; current raw SM paths can overstate complete coverage. |
| Supplied VIX loader and A100 OC bundle | audited 2026-11-23 | VIX is an in-memory VBIOS transport, not persistence. The OC bundle is experimental ROM editing/runtime RM control, not fuse-map evidence. |

Non-public GA100 implementation references were also used as high-value
internal evidence for controller sequences, FF/IFF grammar, RIR behavior,
topology closure, program-source lifecycle, timing, security, resense, and
reset logic. They are not upstream dependencies or material licensed for
redistribution. Such references show what one implementation attempts; they do
not certify a CMP 170HX board's electrical prerequisites or make the recovered
logic free of defects.

The Discord-exported `CMPGlitch.zip` (uploaded by xPatrik) and
`ff_message3.txt` (uploaded by RazK/`port00`, wrapper authorship unknown), plus
the owner-supplied ROMs, binaries and deleted/recovered repository objects,
remain evidence inputs with their original provenance. XRAY does not treat their
presence as independent corroboration.

The derived observation kernel sources retain GPL-2.0-only attribution for
their `gpcprobe` lineage. Separately authored sealed-contract sources use their
dual-license SPDX expressions. This README is attribution and technical
documentation, not a substitute for a repository-level license for unrelated
Python or research materials.

## Start here

For operational decisions, read these together:

- [CMP170HX 8 GB VFI/fuse research runbook](./R&D/CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md)
- [public-R&D contradictions, IFF theory, and live-audit report](./R&D/research-evidence/ga100-public-rnd-contradictions-iff-live-audit-2026-11-17.md)
- [2026-11-23 current-tools adversarial audit](./R&D/research-evidence/new-tools-repo-audit-2026-11-23.md)
- [Danylo raw before/after and controller-plane audit](./R&D/research-evidence/dstoro-dump-audit-2026-11-23.md)
- [priority Discord timestamp audit](./R&D/research-evidence/discord-priority-audit-2026-11-23.md)
- [persistent-DSOV goal](./R&D/research-evidence/goals_persistent_dsov0.md)
- [DSOV/pre-SW-IFF qualification contract](./docs/DSOV_QUALIFICATION.md)
- [offline SW-IFF save/apply/readback/restore sandbox](./docs/SW_IFF_SANDBOX.md)
- [offline HBM SW-IFF pair review and limits](./docs/SW_IFF_HBM_REVIEW.md)
- [first-shot glitch-log audit](./docs/FIRST_SHOT_AUDIT.md)
- [HBM voltage, timing and InfoROM RRL source review](./docs/HBM_POWER_RRL_RESEARCH_2026-12-15.md)
- [pico-console 2.0 source and glitch reconciliation](./docs/UPSTREAM_RECONCILIATION_2026-12-30.md)
- [per-card backup and offline InfoROM comparison](./docs/GPU_BACKUPS.md)
- [pre-glitch research sequence](./docs/PRE_GLITCH_RESEARCH_SEQUENCE.md)
- [physical-evidence intake program](./docs/PHYSICAL_EVIDENCE_PROGRAM.md)
- [public-tree rebuild and release gate](./docs/PUBLIC_RELEASE_REBUILD.md)
- [GPU-free loaded-kernel ioctl validation](./docs/KERNEL_LIVE_IOCTL_VALIDATION_2026-12-02.md)
- [legacy 3.4.0 exact-current four-card Level-1/2 validation](./R&D/research-evidence/170hx-ray-3.4.0-validation-2026-11-23.md)
- [legacy 3.4.0 exact-current four-card Level-3 validation](./R&D/research-evidence/170hx-ray-ai-ws-level3-3.4.0-2026-11-23/README.md)
- [legacy final release/full-dump/planner/OTP-spec audit](./R&D/research-evidence/170hx-ray-final-release-audit-2026-11-23.md)
- [legacy candidate-plan independent adversarial validation](./R&D/research-evidence/170hx-ray-candidate-planner-adversarial-validation-2026-11-23.md)
- [firmware/DSOV boot-chain reverse engineering](./R&D/research-evidence/ga100-firmware-dsov-boot-chain-re-2026-11-23.md)
- [complete observation goal](./R&D/research-evidence/goals_read_everything.md)
- [permanent planning goal](./R&D/research-evidence/goals_permanent_unlock_planning.md)
- [A100/SM staged goal](./R&D/research-evidence/goals_a100_conversion_sm_unlock.md)
- [glitch-tuning/LLM goal](./R&D/research-evidence/goals_glitch_tuning.md)
- [complete GA100 file audit](./R&D/research-evidence/ga100-complete-file-audit.md)
- [GA100 binary and ROM audit](./R&D/research-evidence/ga100-binary-rom-audit.md)
- [GA100 fuse-re adversarial audit](./R&D/research-evidence/ga100-fuse-re-audit-2026-11-17.md)
- [public R&D inventory and provenance policy](./R&D/README.md)
- [current byte-identity and validation ledger](./RELEASE_HASHES.md)

If those documents and a XRAY artifact disagree, stop. Preserve the raw evidence,
identify the exact source/version/card/session, and resolve the contradiction
before planning any change.
