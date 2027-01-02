<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# 170HX-XRAY usage guide

This guide covers the complete command surface without turning examples into
hardware authorization. Commands marked **offline** do not access a GPU.
Commands marked **observation** can access PCI BAR/controller state. Commands
marked **benchmark** execute workloads and transiently control the selected
cards' power limits. Commands marked **experimental** are templates only and
must not be run merely because they parse.

All output paths must be new. XRAY refuses to overwrite evidence.

## Console 2.1 diagnostics and ROM override review

The [31 December source audit](docs/UPSTREAM_RECONCILIATION_2026-12-31.md)
separates Console 2.1's new stress, logs, support and power features from its
unchanged fuse/glitch code. The following commands are part of XRAY 4.11.0.
Only `stress-optional` starts a CUDA workload. The log and ROM review commands
are read-only; a separate experimental ROM stage writes host files and rebuilds
the initramfs. The support command writes a private ZIP containing summary
classifications and backup hashes, with no raw log text or ROM bytes.

```sh
# Query a bounded log sample. Messages are omitted unless explicitly requested.
python3 -B 170HX-XRAY.py system-diagnostics -- boots
python3 -B 170HX-XRAY.py system-diagnostics -- logs \
  --boot 0 --source gpu --level 4 --max-events 100

# Read saved-crash file metadata and hashes, without exporting crash text.
python3 -B 170HX-XRAY.py system-diagnostics -- pstore

# Hash backup files without copying their contents.
python3 -B 170HX-XRAY.py system-diagnostics -- backup-inventory \
  --root /secure/card-specific-backups

# Create a new, mode-0600 host support archive with explicit omissions.
python3 -B 170HX-XRAY.py system-diagnostics -- support-collect \
  --output /secure/new-host-support.zip \
  --backup-root /secure/card-specific-backups --boot-count 2

# Offline review only: six uninstalled driver ROM override records for one card.
python3 -B 170HX-XRAY.py live-maintenance -- oc-override-review \
  --rom /secure/A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom \
  --watts 325 --bdf 0000:01:00.0 \
  --out-dir /secure/new-override-review

# Offline exact-manifest review for the separate experimental host stage.
python3 -B 170HX-XRAY.py live-maintenance -- oc-override-stage-review \
  --manifest /secure/card-specific-oc-stage.json

# On a dedicated, idle Linux GPU host only: optional CUDA workload.
# Set and verify the chosen power limit separately before invoking it.
python3 -B 170HX-XRAY.py stress-optional -- \
  --mode both --bdf 0000:01:00.0 \
  --uuid GPU-00000000-0000-0000-0000-000000000000 \
  --minutes 5 --max-gib 64 --power-limit-watts 150 \
  --acknowledge-exclusive --output /secure/new-stress-report.json
```

`--minutes` applies to each selected mode; `both` runs memory then FP64.
The stress command requires a matching observed power limit, idle owner
preflight, core/HBM temperature samples, and valid in-window sensor and ECC
evidence. It does not change the power limit itself. A passing result covers
only allocated bytes and the tested operation class. See the
[stress adapter](docs/CONSOLE_2_1_STRESS_ADAPTER.md),
[system diagnostics](docs/SYSTEM_DIAGNOSTICS_2026-12-31.md), and
[ROM override review](docs/OC_OVERRIDE_REVIEW.md) for gates and limits.

The host stage is restricted to converted `20b5` A100 cards with the exact
pinned ROM, matching current-kernel module/initramfs inputs, fresh double
NVFlash exports and a new private recovery directory. The following is a
**template for an idle, controlled Linux host**, not a tested live operation:

```sh
sudo python3 -B 170HX-XRAY.py live-maintenance -- oc-override-stage \
  --manifest /secure/card-specific-oc-stage.json \
  --rom /secure/A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom \
  --nvflash /secure/pinned/nvflash \
  --driver-module /lib/modules/RUNNING_KERNEL/path/to/nvidia.ko \
  --modinfo /usr/sbin/modinfo \
  --initramfs-tool /usr/sbin/update-initramfs \
  --initramfs-extractor /usr/bin/unmkinitramfs \
  --initrd /boot/initrd.img-RUNNING_KERNEL \
  --output-dir /secure/new-oc-stage-recovery \
  --confirm 'OC-OVERRIDE:REVIEWED_MANIFEST_SHA256:325'

# Read-only post-load check after a separate operator-managed driver load.
python3 -B 170HX-XRAY.py live-maintenance -- oc-override-verify \
  --manifest /secure/card-specific-oc-stage.json \
  --stage-result /secure/new-oc-stage-recovery/result.json \
  --stage-result-sha256 EXACT_STAGE_RESULT_SHA256 \
  --nvidia-smi /usr/bin/nvidia-smi \
  --nvidia-smi-sha256 EXACT_NVIDIA_SMI_SHA256 \
  --output-dir /secure/new-oc-postload-check
```

Replace every uppercase placeholder with a measured exact value. The review
command prints the confirmation token. The stage does not reload the driver or
raise power. Post-load checks observe a driver option and NVML range; they do
not establish loaded VBIOS bytes, bootloader-selected initrd, or board power
safety. See the [host-stage guide](docs/OC_OVERRIDE_INSTALL.md).

The authenticated loopback console can expose a system-log summary only when
started with `--enable-system-log`. Its UI omits messages by default; the
default API remains offline. Host support collection is a separate explicit
CLI command, so the existing offline support ZIP never silently acquires
system logs or backup files.

## Version 4.8.0 source-pinned live adapters

The frontend groups the experimental adapters under `live-glitch`,
`live-otp-import`, `typed-otp-cold`, and `live-maintenance`. Put `--` before
the adapter's own arguments. All four expose their own `--help`; review commands can run
offline, while live commands require an exact-card manifest, a new private
output directory, and explicit operation-specific confirmation. See the
[live source matrix](docs/LIVE_UPSTREAM_INTEGRATION_2026-12-30.md),
[Pico guide](docs/LIVE_PICO_GLITCH.md), and
[maintenance guide](docs/LIVE_MAINTENANCE_2026-12-30.md),
[OTP import](docs/LIVE_OTP_IMPORT.md),
[typed cold verification](docs/LIVE_TYPED_OTP_COLD.md), and
[PLL/PCIe source plans](docs/CLOCK_PCIE_SOURCE_PLANS.md).
The optional live Python dependencies are pinned in
[`requirements-live.txt`](requirements-live.txt); install them in the target
environment with `python3 -m pip install -r requirements-live.txt`.

```sh
# Parser and offline source review; these do not touch a GPU.
python3 -B 170HX-XRAY.py live-glitch -- --help
python3 -B 170HX-XRAY.py live-otp-import -- --help
python3 -B 170HX-XRAY.py typed-otp-cold -- --help
python3 -B 170HX-XRAY.py live-maintenance -- --help
python3 -B 170HX-XRAY.py live-glitch -- inspect /secure/card-specific-live-manifest.json
python3 -B 170HX-XRAY.py live-maintenance -- bar-review --config /secure/card-config.bin
python3 -B 170HX-XRAY.py live-maintenance -- memory-pll-review \
  --input /secure/card-memory-pll-observation.json
python3 -B 170HX-XRAY.py live-maintenance -- pcie-e1-review \
  --input /secure/card-e1-observation.json
python3 -B 170HX-XRAY.py live-maintenance -- pcie-retrain-review \
  --input /secure/card-retrain-observation.json
python3 -B 170HX-XRAY.py live-maintenance -- inforom-prepare \
  --source /secure/card-original.ifr --candidate /secure/card-candidate.ifr \
  --report /secure/card-candidate-review.json
```

`live-otp-import review` consumes a source plan plus a **complete** 2048-byte
MAIN image and an explicit 512-byte row-trust vector. Its source operation
order and storage plane must match before any live preflight. `live-glitch`
requires a source-specific debug firmware witness and a measured rail state;
its controller ACK alone is not a GPU-state result. The guarded InfoROM and
VBIOS flash routes always make fresh, card-specific backups and require a
byte-for-byte readback. The BAR and clock routes are separate from fuse
programming. Software tests in this release use simulated devices; no live
electrical qualification is claimed.

Console GPIO19 direct/FF/SS IFF and CiMP FPF column-only execution are
source-specific experimental routes with distinct signed intent, TTY,
one-shot journal and held-capture gates. CiMP mixed FF, live identity FF,
unknown FF blocks and row remapper remain refused. After a successful typed
session, `typed-otp-cold verify-cold` requires the original held capture,
fresh post-cold native MAIN/RIR pair and measured power attestation; it
creates a row-persistence receipt without certifying feature health. XRAY
live write CLIs cooperate on `/run/lock/170hx-xray-live.lock`; non-XRAY
tools do not. See the linked OTP and cold guides for exact command forms.

The command names and option spellings in this guide were checked against the
local release CLI. That is parser/documentation validation only. A live example
is not claimed to have passed on the current checkout unless a cited report
contains its exact command, source hash and result.

## 26 December offline ports

These commands issue no GPU/PMBus/OTP operation. Input files are retained
captures or synthetic fixtures; the tests cover command parsing and offline
behavior. They do not establish that a live hardware experiment has passed.

```sh
# Source profiles, undecoded VRM words, exact strategy provenance and limits.
python3 -B tools/170hx_glitch_campaign.py cimp-catalog --output cimp-catalog.json

# Replay retained observations with exact board/VRM/firmware digest bindings.
python3 -B tools/170hx_glitch_campaign.py cimp-trough-replay replay.json --output replay-review.json

# Complete 10 GB native intake: both keep-CMP and A100-40GB target reviews.
python3 -B 170HX-XRAY.py inspect-public-format intake.json --kind dump --variant cimp-10g-intake-json-5ae5a44 --output intake-review.json

# Import FF, column or combined native 10 GB plan, retaining original bytes.
python3 -B 170HX-XRAY.py inspect-public-format plan.json --kind plan --variant cimp-10g-plan-json-5ae5a44 --baseline intake.json --baseline-variant cimp-10g-intake-json-5ae5a44 --reemit plan-original.json --output plan-review.json

# Add an independently supplied complete POST to check physical replay (B4).
python3 -B 170HX-XRAY.py inspect-public-format plan.json --kind plan --variant cimp-10g-plan-json-5ae5a44 --baseline intake.json --baseline-variant cimp-10g-intake-json-5ae5a44 --expected-post cold-post.json --expected-post-variant cimp-10g-intake-json-5ae5a44 --output plan-post-review.json

# Defect-preserving route targets, plus explicit manual exclusions.
python3 -B 170HX-XRAY.py cimp-10g-review --input intake.json --route keep-cmp --output keep-cmp-review.json
python3 -B 170HX-XRAY.py cimp-10g-review --input intake.json --route a100-40g --exclude-tpc 3:2 --output a100-review.json

# Version-bounded object offsets and EEN parity, preserving unknown objects.
python3 -B 170HX-XRAY.py inforom-inspect --input original.ifr --output inforom-review.json

# Example physical row values ONLY: replace them with this card's raw MAIN.
python3 -B 170HX-XRAY.py inforom-inspect --input original.ifr --row6 0x10000000 --row7 0x10000000 --target-device 0x20b5 --output inforom-route-review.json

# Supplied PCIe register/aperture/data-check observations, with missing=unknown.
python3 -B 170HX-XRAY.py pcie-p2p-review --input pcie-observation.json --output pcie-review.json
```

Replay schema `170hx-xray-cimp-strategy-replay-v1` requires `mode`
(`trough`, `turbo`, `fast3d`, `slow`, `overlap`), integer `min_v_mv`,
`max_v_mv`, `seed`, booleans `allow_overlap`/`has_trace`, a `bindings` object
with `board_profile_sha256`, `vrm_profile_sha256`, `firmware_sha256`, and
`observations` (at most 512). Each observation has `outcome`, `crc`, `gfw`,
`is_first`, `sent0`, `latched`, and `trace_summary`. The exact shape is
exercised in `tests/test_cimp_trough.py`. Proposals are offline source values;
no electrical safety envelope is inferred. A terminal observation ends replay.
The known native fast3d 420-us delay exceeds the 400-us source bound and is refused.

PCIe observation schema `170hx-xray-pcie-p2p-observation-v1` permits an optional full
`bdf` and unsigned integer `pci_device_id`; omitted identity stays unverified. Optional `registers` keys are
`cya_resize_bar1`, `bar1_config`, `rebar_cap_bar1`, `rebar_ctrl_bar1` (u32).
Optional fields include `bar1_bytes`, `vram_bytes`, `wpr_end_bytes`,
`static_bar1`, `caps_forced`, `can_access_peer`, `pci_power_state`,
`active_mapped_windows`, and `peer_test`. The latter records `kind`
(`capability-only` or `data-copy`), `bytes_checked`, `iterations`,
`all_bytes_verified`, and `match`. Omitted data stays unknown; a supplied
MATCH claim is not an independently witnessed transfer.

The 10 GB review outputs conservative topology bounds and feature targets;
it does not allocate executable rows. Native plan imports replay the supplied
physical operations independently, retain unknown members, and distinguish
compatibility from source-policy checks and execution eligibility. Live
`2082`/`20f1` capture, RIR burning, InfoROM flashing and live hunter control
are not enabled by these commands. Full reports automatically inspect saved
native IFR bytes when this run actually captured them; otherwise the component
is explicitly skipped.

As of 29 December, `cimp-10g-review` also reports
`column_pair_consistency.per_target` for ECC, FP64 and row remapper.
It requires a complete 512-word raw MAIN image. A missing or short image is
refused, and an asymmetric pair adds a review blocker; neither result proves
the feature's hardware behavior.

## Conventions

Run from the repository root:

```sh
export XRAY=./170HX-XRAY.py
export XRAY_BDF=0000:01:00.0
export XRAY_OUT=/absolute/path/to/new-evidence-root
```

Replace the BDF and paths with values established on the target host. Do not
use a shell variable as an OTP target until its literal expanded value has been
reviewed. The variables above are convenience for read/offline examples only.
Row analysis additionally requires specimen-qualified FF/IFF bounds. Set these
only from the capture's retained boundary evidence; there is no universal
default:

```sh
export XRAY_FF_START=<reviewed-start-row>
export XRAY_FF_END=<reviewed-end-row>
```

The access levels are:

| Level | Name | Device behavior |
|---:|---|---|
| 1 | `passive` | sysfs/PCI and optional query-only driver APIs; no XRAY BAR access |
| 2 | `bar-read` | allowlisted direct BAR reads; no device-MMIO write by XRAY |
| 2G | `glitch-read` | Level-2 transient-state qualification; zero XRAY device writes |
| 3 | `semantic-read` | controller address/read/RIR-RWL transactions with checked restoration |
| 4 | `plan` | offline only; zero device access |
| 5 | `volatile-write` | named policy level; no volatile executor is implemented |
| 6 | `otp-write` | narrow experimental v3 blank-FF append backend only |

`nvidia-smi`/NVML calls are query-only at their public boundary, but proprietary
driver/firmware internal effects are opaque. Use `--no-driver-queries` when the
narrowest observation boundary matters.

## Help, schema, and offline release checks

The XRAY help, schema, self-test and release checks below are offline. The
source-tip and Wiki revision probes explicitly use the network and only read
public revision metadata:

```sh
python3 "$XRAY" --help
python3 "$XRAY" dump-formats --output "$XRAY_OUT/formats.json"
python3 "$XRAY" schema --output "$XRAY_OUT/schema.json"
python3 "$XRAY" self-test --output "$XRAY_OUT/self-test.json"
python3 -m unittest discover -s tests -p 'test_*.py' -v

# Portable synthetic native-output replay runs in a fresh public clone.
python3 -B -m unittest -v tests.test_native_nvlink_fixture_replay \
  tests.test_native_media_mig_intersections \
  tests.test_native_identity_routes

# Add the exact pinned upstream checkouts and Python 3.10+ before claiming
# a non-skipped producer-native provenance rerun; inspect the test result
# for skips rather than treating fixture replay as source authentication.
python3 -B -m unittest -v tests.test_native_three_way_nvlink \
  tests.test_native_media_mig_intersections \
  tests.test_native_identity_routes \
  tests.test_native_speed_dp_intersection \
  tests.test_native_ecc_policy_intersection \
  tests.test_native_perlink_guard

# The fixed registry gate is stronger than a single unittest exit status:
# it fails if any selected exact-pin test is missing, skipped or substituted.
# It is offline, prints structured JSON, and always denies write authority.
python3 -B tools/170hx_native_provenance.py

# Fresh public-clone release admission. The first command restores only the
# exact locked ArchBench gitlink; the second is no-network and no-write.
python3 tools/170hx_public_release.py restore-and-check
python3 tools/170hx_public_release.py check

# Read-only network probe of nine dated public source pins. Exit 0 means no
# change, 1 requires source review, 2 is a remote error, 3 is a bad pin file.
python3 -B tools/check_upstream_tips.py

# Broader read-only weekly/manual probe: 57 checkout rows, 45 unique refs,
# and one explicit historical local-only source. Validate the static pins
# without network first; the live check uses hardened Git subprocesses.
python3 -B tools/check_all_upstream_tips.py --validate-only
python3 -B tools/check_all_upstream_tips.py --timeout 20 --workers 4

# Check the dated 138-page CMP Wiki inventory. A combined-title HTTP 403/414
# is retried as smaller exact-title reads; a denied single page is an error.
# Exit 0 = unchanged, 1 = review changed page(s), 2 = API/identity failure,
# 3 = bad inventory. The validate-only command makes no network request.
python3 -B tools/check_cmp_wiki_revisions.py --validate-only
python3 -B tools/check_cmp_wiki_revisions.py --timeout 20

# Supplemental API-search discovery. The reviewed 31-hit baseline is pinned
# in tools/cmp_wiki_api_search_pins.json. The normal command detects missing
# prior hits and new candidates. Bootstrap emits a candidate only; it does
# not update the baseline or claim the query is complete.
# This API query still cannot prove the original Special:Search result or the
# whole Wiki is complete. --validate-only checks both local inventory and
# pinned API baseline, without network. Exit 1 means search drift needs review.
python3 -B tools/check_cmp_wiki_discovery.py --validate-only
python3 -B tools/check_cmp_wiki_discovery.py --timeout 20
python3 -B tools/check_cmp_wiki_discovery.py --bootstrap --timeout 20

# Full CMP Wiki capture to a private directory outside the public repo.
# This reads the API, exact revisions, all namespace-6 uploads and Cargo data.
# A skipped stage or drift is marked incomplete and exits nonzero.
python3 -B tools/scrape_cmp_wiki.py ../research-sources/cmp-wiki-snapshot-YYYY-MM-DD
python3 -B tools/scrape_cmp_wiki.py ../research-sources/cmp-wiki-snapshot-YYYY-MM-DD --verify-only

# Check all 456 public-safe page/revision/upload pins against the live wiki.
# 0=no change, 1=drift, 2=remote/ambiguous, 3=bad static pins.
python3 -B tools/check_cmp_wiki_full_inventory.py --validate-only
python3 -B tools/check_cmp_wiki_full_inventory.py

# Offline source catalog: keep original report dates distinct from wiki edits
# and collapse repeated Discord/GitHub citations before assessing evidence.
python3 -B tools/catalog_cmp_wiki_sources.py \
  ../research-sources/cmp-wiki-snapshot-YYYY-MM-DD \
  ../research-sources/cmp-wiki-catalog-YYYY-MM-DD

make -C kernel abi-test
make -C kernel -f Makefile.therm abi-test
make -C kernel -f Makefile.otp-spec test
make -C kernel otp-journal-test
make -C kernel cib1-parser-test
```

See [CMP Wiki capture and source-catalog rules](docs/CMP_WIKI_SCRAPER.md) for
the archive layout, retry and completeness semantics, and attribution limits.

`helper-info` is not classified as offline when a controller-helper device is
present: it opens that device and requests its fixed INFO record, although it
does not perform a BAR capture or controller transaction:

```sh
python3 "$XRAY" helper-info \
  --controller-helper /dev/170hx_xray \
  --output "$XRAY_OUT/helper-info.json"
```

Audit Python/kernel read-registry parity:

```sh
python3 "$XRAY" registry-audit \
  --kernel-source kernel/170hx_xray.c \
  --output "$XRAY_OUT/registry-audit.json"
```

## Build the fixed-operation helpers

Building does not load a module or access a GPU:

```sh
make -C kernel
make -C kernel -f Makefile.therm
modinfo kernel/170hx_xray.ko
modinfo kernel/170hx_xray_therm.ko
sha256sum kernel/170hx_xray.ko kernel/170hx_xray_therm.ko
```

Loading a helper is a privileged live-host action. Establish the exact BDF,
driver ownership, workload state, module parameters and matching kernel first.
The normal Level-3 procedure loads the controller helper only after the target
is exclusively owned and cleanly unbound. Do not carry a helper BAR mapping
across proprietary-driver detach.

The thermal helper's pure capture opens `O_RDONLY`. Semantic snapshot or HBM
DATA capture opens `O_RDWR`, and the kernel independently requires
`FMODE_WRITE`. Module 1.5.1/ABI 5 always omits seven selector-dependent reads
(`selector_dependent_skipped_mask=0xf`). Its read contracts are 255 pure reads,
385 plus 1..1000 trigger polls for semantic snapshot, or 409 plus polls with
the separately acknowledged 24 HBM DATA reads.

## Level 1: passive metadata

All present stock CMP functions, with no driver queries:

```sh
python3 "$XRAY" capture \
  --access passive --backend metadata --all-targets \
  --no-driver-queries \
  --output "$XRAY_OUT/passive-no-driver.json"
```

One exact BDF with query-only NVML/`nvidia-smi` enabled:

```sh
python3 "$XRAY" capture \
  --access passive --backend metadata --bdf "$XRAY_BDF" \
  --output "$XRAY_OUT/passive-with-driver-queries.json"
```

When GPUs are busy, declare that fact. A controller request is then refused or
downgraded rather than racing the owner:

```sh
python3 "$XRAY" capture \
  --access semantic-read --owner-busy --bdf "$XRAY_BDF" \
  --output "$XRAY_OUT/busy-owner-refusal.json"
```

## Level 2: allowlisted BAR read

The helper must already be loaded and must attest the same full-domain BDF and
supported PCI tuple:

```sh
python3 "$XRAY" capture \
  --access bar-read --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --register-profile all-safe --bdf "$XRAY_BDF" \
  --no-driver-queries \
  --output "$XRAY_OUT/bar-all-safe.json"
```

The legacy `gpcprobe` backend can perform only Level 2 and lacks the integrated
full-domain/controller transaction contract:

```sh
python3 "$XRAY" capture \
  --access bar-read --backend gpcprobe --gpcprobe /dev/gpcprobe \
  --bdf "$XRAY_BDF" --no-driver-queries \
  --output "$XRAY_OUT/bar-gpcprobe-comparison.json"
```

## Level 2G: held glitch-state observation

This is **experimental observation**, not a glitch recipe. It neither produces
the fault nor authorizes programming. Use it only while an independently
controlled setup is already holding the exact target state:

```sh
python3 "$XRAY" capture \
  --access glitch-read --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf "$XRAY_BDF" --no-driver-queries \
  --output "$XRAY_OUT/glitch-state-observation.json"
```

XRAY requires the complete state predicate; PCI ID `2080` or DSOV=0 alone is
not success. This branch cannot read MAIN/RIR.

The current external `pico-ga100vfi-console` classifier is read-only by default;
its persistent-in-session `EN_SW_OVERRIDE` write now requires explicit opt-in.
Its campaign also defaults to a 10-second inter-shot rest after one reported
VRM-fatigue event. Those are upstream safeguards, not XRAY glitch support or a
universal electrical timing qualification.

## Level 3: semantic MAIN and RIR read

Use only in an exclusive maintenance window with the proprietary driver cleanly
unbound unless the separately compiled high-risk bound-controller gate has been
deliberately enabled. One exact card at a time is the supported posture:

```sh
python3 "$XRAY" capture \
  --access semantic-read --backend xray-helper \
  --controller-helper /dev/170hx_xray \
  --bdf "$XRAY_BDF" --passes 2 \
  --register-profile all-safe --no-driver-queries \
  --output "$XRAY_OUT/level3-main-rir.json"
```

The output must show coherent repeated passes, complete MAIN and RIR images,
checked controller restoration, zero programming commands and zero OTP writes.
Any mismatch is a failed acquisition, not a row to repair by hand.

## Complete dump bundles and formats

The [staged unlock workflow](docs/STAGED_UNLOCK_WORKFLOW.md) explains why a
verified bundle is only the first gate, and why a later SW-IFF experiment and
second Goldilocks window need separate, fresh captures.
The [extended roadmap](docs/ROADMAP_COMPLETION_2026-12-10.md) tracks which
later stages have code, which are offline models, and which require physical
qualification.
The December 10 [BAR1/ECC field-note audit](R&D/research-evidence/user-bar1-ecc-field-notes-2026-12-10.md)
is diagnostic evidence only. Its direct PCI-command, InfoROM and recovery
suggestions are not XRAY read commands or a qualified write procedure.

Capture passive, BAR and semantic levels separately into one create-only bundle:

```sh
python3 "$XRAY" full-dump "$XRAY_OUT/full-dump" \
  --level passive --level bar-read --level semantic-read \
  --max-access semantic-read \
  --backend xray-helper --controller-helper /dev/170hx_xray \
  --all-targets --passes 2 --register-profile all-safe \
  --no-driver-queries --bind-workspace-candidate

python3 "$XRAY" verify-full-dump "$XRAY_OUT/full-dump" \
  --output "$XRAY_OUT/full-dump-verification.json"
```

### Per-card IFR, VBIOS, PCI and VRM backups

The [backup coverage contract](docs/GPU_BACKUPS.md) distinguishes a physical
byte export from a decoded register summary. No auxiliary backup runs by
default. `--backup-areas` requests every supported accessory area;
`--backup-area` can instead select `pci-config`, `pci-vpd`, `nvflash`, or
`vrm` separately. Every card receives an isolated private directory and a
coverage entry with captured, unavailable, or unsupported reasons. Serial
labels are caller claims; a double-read hash of fuse rows 8–15 is an additional
card fingerprint, and a BDF is only the current slot.

Capture passive PCI configuration and a readable VPD while cards are bound:

```sh
python3 "$XRAY" full-dump "$XRAY_OUT/pci-backup" \
  --max-access passive --all-targets \
  --backup-area pci-config --backup-area pci-vpd
python3 "$XRAY" verify-full-dump "$XRAY_OUT/pci-backup"
```

In a driver-unbound maintenance window, request the complete supported
accessory set for **one** identified card, with the Pico wired to that card:

```sh
sudo python3 "$XRAY" full-dump "$XRAY_OUT/card-backup" \
  --max-access semantic-read --bdf "$XRAY_BDF" \
  --backend xray-helper --controller-helper /dev/170hx_xray \
  --passes 2 --register-profile all-safe --no-driver-queries \
  --backup-areas --backup-nvflash /absolute/path/to/nvflash \
  --backup-vrm-port "$XRAY_BDF=/dev/ttyACM0"
python3 "$XRAY" verify-full-dump "$XRAY_OUT/card-backup"
```

Repeat with a **new output directory** for each card or explicitly select
multiple BDFs and associate each with its own Pico port. An omitted or
unreadable area is recorded, never filled with zeros or a donor-card image.
The NVFlash accessory saves both the card's original flat `.ifr` InfoROM and
the VBIOS image chosen by that NVFlash version. It requires the GPU unbound
and all NVIDIA modules unloaded. Its `.rom` is not automatically a full raw
SPI-chip image. If an independent full-SPI read already exists, import it as
separate external evidence with `--backup-spi "$XRAY_BDF=/secure/card-spi.bin"`;
its source remains caller asserted. The Pico capture is a double-read of named
live MP2888B registers; it is not a VRM EEPROM/NVM dump. The Pico port mapping
does not physically authenticate that controller to the GPU die, so record the
wiring and board identity alongside the backup.

The Pico reader needs the optional `pyserial` package in the Python environment
used for XRAY. A driver-bound inventory with `nvidia-smi` and a driverless
NVFlash export are separate maintenance sessions; compare their die hashes and
other identity evidence before treating them as one card history.

Compare two *already exported* InfoROM images offline, including bytes outside
recognized objects, after confirming their card identity from the backup
manifests. The output is a new private JSON report; it never changes either
input image or a GPU:

```sh
python3 "$XRAY" inforom-compare \
  --before "$XRAY_OUT/before/nvflash/original.ifr" \
  --after "$XRAY_OUT/after/nvflash/original.ifr" \
  --output "$XRAY_OUT/inforom-comparison.json"
```

The RRL/EEN/ECC entries are object inventories and byte differences, not
decoded row retirement or proof of ECC behavior. Do not treat nonzero RRL bytes
as dispensable data.

For an **externally generated** InfoROM provisioning candidate, check the
complete flat `.ifr` byte delta before any flash review. This admits only an
unchanged existing object set (except the supported one-bit EEN parity step)
and optional default EEN/ECC objects appended with exact directory entries:

```sh
python3 "$XRAY" inforom-candidate-review \
  --before "$XRAY_OUT/before/nvflash/original.ifr" \
  --after "$XRAY_OUT/review/patched.ifr" \
  --expect-ecc on \
  --output "$XRAY_OUT/review/inforom-candidate-review.json"
```

Use `--expect-ecc off` for a provisioned but disabled EEN object, or
`--expect-ecc preserve` to require its request state to remain unchanged.
This command does not create an IFR, bind it to a card, run NVFlash or
authorize flashing. The console 2.0 InfoROM patcher is GPL-2.0-only and is
kept external to this AGPL project; its output can be checked independently
with this command and `inforom-compare`.

For an external A100 identity candidate, review the complete byte delta against
the card's **current** PCI device and subsystem device IDs. XRAY locates IMG
through the flat IFR directory. The console's flat offsets 136/140 apply only
when IMG begins at byte 112; another valid object order moves those fields.

```sh
python3 "$XRAY" inforom-id-review \
  --before "$XRAY_OUT/before/nvflash/original.ifr" \
  --after "$XRAY_OUT/review/identity-candidate.ifr" \
  --pci-device 0x20b5 --pci-subsystem-device 0x1533 \
  --output "$XRAY_OUT/review/inforom-id-review.json"
```

The command accepts only the two object-relative IMG identity words and never
flashes or authorizes flashing. The target subsystem value above is an
**example**; obtain the exact current value separately for each card.

If the card's serial has been independently recorded, add
`--backup-serial "$XRAY_BDF=ACTUAL_SERIAL"` to the creation command;
XRAY labels this value as caller asserted.

The full-dump planner command at the start of this section always emits every
admissible XRAY-native format. To request all burner-shaped compatibility
projections as well, add the following options to
the create command *before* running it:

```sh
  --include-unsafe-projections \
  --fuseless-start "$XRAY_FF_START" \
  --fuseless-end "$XRAY_FF_END" \
  --bounds-provenance 'reviewed specimen boundary evidence'
```

The acknowledgement expands serialization only. It grants no write authority,
and a projection can still be marked unavailable when its completeness gate is
not met.

`glitch-read` cannot share a bundle acquisition with prior ordinary/controller
levels because those transactions could contaminate the transient state. When
a real state is already held, capture it into a separate bundle:

```sh
python3 "$XRAY" full-dump "$XRAY_OUT/glitch-full-dump" \
  --level glitch-read --max-access glitch-read \
  --backend xray-helper --controller-helper /dev/170hx_xray \
  --bdf "$XRAY_BDF" --no-driver-queries
```

Package existing evidence without live discovery/access:

```sh
python3 "$XRAY" full-dump "$XRAY_OUT/offline-full-dump" \
  --no-live-capture \
  --source /absolute/path/to/capture.json \
  --input-format json \
  --rir-input /absolute/path/to/rir.raw \
  --rir-input-format raw-u32le \
  --row-view locked_controller \
  --provenance 'retained immutable capture'
```

Safe XRAY-native conversions are explicit:

```sh
python3 "$XRAY" convert-dump capture.json \
  --output-format xray-json --output converted.json
python3 "$XRAY" convert-dump capture.json \
  --output-format xray-jsonl --output rows.jsonl
python3 "$XRAY" convert-dump capture.json \
  --output-format indexed-text --output rows.txt
python3 "$XRAY" convert-dump capture.json \
  --output-format raw-u32le --output rows.bin
```

Public burner-shaped projections (`ffcalc-json`, `xpatrik-json`,
`ga100-fuse-re-json`, `dstoro-projection-json`, `dstoro-jsonl`) require
`--allow-unsafe-projection`. That switch authorizes serialization only; it does
not make a projection complete, current, or writable.

Import a complete GA100DMP through the same row pipeline:

```sh
python3 "$XRAY" convert-dump capture.ga100dmp \
  --input-format ga100dmp --card 0000:41:00.0 \
  --output-format xray-json --output capture-portable.json
```

The importer verifies every nested frame hash, META/CARD/DONE counts, the full
register-address census, two equal 512-row MAIN passes and IDV2. It also
requires the six sysfs PCI identity fields to agree with the retained type-0
config image. GA100DMP v1 requires two equal eight-word RIR passes. A
multi-card artifact requires an exact zero-based index, BDF or IDV2 via
`--card`. These checks do not authenticate the dump producer.

Inspect GA100DMP or GA100PLN directly:

```sh
python3 "$XRAY" inspect-ga100-artifact capture.ga100dmp \
  --artifact-type ga100dmp --output capture-inspection.json

python3 "$XRAY" inspect-ga100-artifact plan.bin \
  --artifact-type ga100pln \
  --public-key /offline/review/ga100_plan.pub.pem \
  --require-valid-signature --output plan-inspection.json
```

The plan path verifies framed SHA-256 values, exact IDV2/BASE, ordered strict
OTP additions, POST, masked conditions and typed RCHK adjacency without
inferring unproven control/undo polarity.
Keep public keys in reviewed storage and private signing keys off the GPU/glitch
host. Signature success authenticates bytes to that public key only; the output
always keeps correctness, independent review, authorization and execution
eligibility false.

Bind the plan to the exact complete collector image:

```sh
python3 "$XRAY" bind-ga100-plan capture.ga100dmp plan.bin \
  --dump-card 0000:41:00.0 --plan-card 0 \
  --public-key /offline/review/ga100_plan.pub.pem \
  --require-valid-signature --output dmp-plan-binding.json
```

Inspect `condition_snapshot_comparison` for each masked `COND` against the
captured `REGB` and `REGA` values. `NOT_CAPTURED` means the address was absent,
not zero; `MATCH` describes an earlier dump and is not a live precondition
attestation. `plane_assignment_verified` remains false for producer row labels.

Preserve a validated artifact without changing a byte:

```sh
python3 "$XRAY" reemit-ga100-artifact plan.bin \
  --artifact-type ga100pln \
  --public-key /offline/review/ga100_plan.pub.pem \
  --require-valid-signature \
  --output plan-preserved.bin --report plan-preserved.report.json
```

Changing a binary artifact is deliberately outside this command: a modified
GA100PLN must lose the old signature and undergo a new review.

Inspect exact current public JSON formats through the B0/B1/B2/B3/B4/P
compatibility model:

```sh
python3 "$XRAY" inspect-public-format ffcalc.json \
  --kind dump --variant ffcalc-snapshot-vcurrent \
  --reemit ffcalc-preserved.json --output ffcalc-format-report.json

python3 "$XRAY" inspect-public-format public-plan.json \
  --kind plan --variant ga100-ff-tools-plan-vcurrent \
  --baseline public-dump.json \
  --baseline-variant ga100-ff-tools-dump-vcurrent \
  --output public-plan-format-report.json

python3 "$XRAY" inspect-public-format ffcalc-plan.json \
  --kind plan --variant ffcalc-plan-vcurrent \
  --baseline ffcalc.json --baseline-variant ffcalc-snapshot-vcurrent \
  --expected-post ffcalc-post.json \
  --expected-post-variant ffcalc-snapshot-vcurrent \
  --output ffcalc-plan-format-report.json
```

Inspect the pinned CiMP synthetic fixtures and a historical `FF-TABLE`
export through distinct read-only variants. The first two commands were run
against the bundled fixtures on 12 December 2026; the third form was run
against a retained three-record Discord output, with your own path substituted:

```sh
python3 "$XRAY" inspect-public-format \
  tests/fixtures/cimp_ea2878d/synth-snap.json \
  --kind dump --variant cimp-vfi-snap-json-ea2878d \
  --output cimp-snapshot-inspection.json

python3 "$XRAY" inspect-public-format \
  tests/fixtures/cimp_ea2878d/synth-plan.json \
  --kind plan --variant cimp-fuseplan-json-ea2878d \
  --baseline tests/fixtures/cimp_ea2878d/synth-snap.json \
  --baseline-variant cimp-vfi-snap-json-ea2878d \
  --output cimp-plan-inspection.json

python3 "$XRAY" inspect-public-format /path/to/FF-TABLE-output.txt \
  --kind table --variant historical-ff-table-text-v1 \
  --reemit table-preserved.txt --output table-inspection.json
```

The bundled CiMP snapshot and plan are synthetic source fixtures. The plan
report reaches `B3` without a separately captured, complete post image.
`--expected-post` with a complete compatible dump can check physical `B4`
equality but cannot establish that the image was independently captured or
that the target features work. CiMP identity, target and native policy claims
remain unverified. `FF-TABLE` reports `B0/P`, leaves all 512 physical MAIN
rows unknown and retains printed `reg w` commands only as untrusted text;
baseline and post options are refused for that variant.

Without `--expected-post` plus a complete compatible dump variant, a record
plan stops at B3. This prevents syntactically valid records from being
misreported as complete intended-target equivalence. The current ffcalc
`column` array is independently replayed as typed factory-row deltas and is
listed under `column_writes` in the report. A nonempty `incomplete` marker
blocks B4 even when the listed operations match the supplied post image.
For ffcalc plans, inspect `validation.declared_target_values`,
`validation.pending_declared_targets`,
`validation.declared_record_field_overlap_verified`,
`validation.emitter_field_list_complete_verified` and `projection_losses`.
An unmet target may be pending; a changed target that contradicts its declared
value is refused in line with the pinned producer simulator. A matching
declaration is a decoded-plan check, not a feature-effect test. The complete
emitter-field list remains unverified even when listed fields overlap changed
bits. Collateral non-opt-in changes and newly inconsistent FBP-disable words
are refused as native-simulation errors.
For `ga100-ff-tools`, inspect `validation.native_declared_encoding_verified`
and `projection_losses` separately from B4: equivalent numeric declarations
may replay to the same physical rows without matching the pinned producer's
hex spelling. A matching declaration does not authenticate the separate
defect input or predict a hardware feature effect.

Verify or byte-preserve a complete Danylo backup directory:

```sh
python3 "$XRAY" inspect-dstoro-bundle backup-dir \
  --output dstoro-bundle-report.json
python3 "$XRAY" reemit-dstoro-bundle backup-dir backup-preserved \
  --output dstoro-bundle-copy-report.json
```

The directory verifier checks the manifest, every file digest, `backup.json`
MAIN/RIR hashes and both MAIN JSONL passes. It never fills missing rows with
zero and does not run or impersonate Danylo's semantic planner.

Inspect a Danylo plan against its exact complete backup through the separate
pinned, read-only 2026-11-21 plan-policy validator:

```sh
python3 "$XRAY" inspect-public-format plan.json \
  --kind plan --variant dstoro-plan-v1 \
  --baseline before/backup.json --baseline-variant dstoro-backup-v1 \
  --output dstoro-plan-inspection.json
```

This checks the selected field ledger, row masks, defects, identity and FF
replay. A B4 comparison additionally needs a **separately supplied complete
FF-only planned post image** through `--expected-post`; the retained later
cold image includes IFF changes outside this plan and is not interchangeable
with that image. Successful inspection never authorizes a burn.
The native Danylo differential test needs the retained research-source bundle
outside this public checkout; it skips when that bundle is unavailable.

Verify a GA100PLN reference while generating a non-executable XRAY plan:

```sh
python3 "$XRAY" plan analysis.json --access plan \
  --reference-plan plan.bin \
  --reference-plan-public-key plan.bin=/offline/review/ga100_plan.pub.pem \
  --require-valid-reference-signatures \
  --output comparison-plan.json
```

Inspect current pico-console typed artifacts without flattening their four
storage planes into a generic row record:

```sh
python3 tools/170hx_console_compat.py schema \
  --output "$XRAY_OUT/console-compat-schema.json"
python3 tools/170hx_console_compat.py snapshot Snapshot.json \
  --output "$XRAY_OUT/console-snapshot.json"
python3 tools/170hx_console_compat.py plan Plan.json \
  --snapshot Snapshot.json --rir rir.json \
  --expected-post complete-post.json \
  --output "$XRAY_OUT/console-plan.json"
python3 tools/170hx_console_compat.py queue queue.json \
  --variant api --snapshot Snapshot.json \
  --output "$XRAY_OUT/console-queue.json"
python3 tools/170hx_console_compat.py journal planner-journal.jsonl \
  --output "$XRAY_OUT/console-journal.json"
```

Every command is read-only. Optional `--reemit` is exact B0 byte preservation
to a new file; it refuses overwrite and does not edit, sign, authorize, or
execute an artifact. B4 requires the complete expected post image. Missing RIR
is an explicit collision-check loss, not an assumed all-zero image.

Console 2.0 `ss_override` plans are replayed as one exact four-word IFF
candidate at rows 484–487. A new append requires blank rows and live IFF
start 488; an existing exact tuple needs no duplicate append. The check
refuses partial tuples, foreign words and conflicting target claims.
It does not prove a cold-boot compute result. To inspect the console's saved
single-vector fuse dump separately, use its explicit format:

```sh
python3 "$XRAY" inspect-public-format dump.json \
  --kind dump --variant pico-console-bound-dump-vcurrent \
  --output "$XRAY_OUT/console-bound-dump-review.json"
```

This import preserves all raw rows and any serialized trust metadata. It
**cannot** certify an exact-current planning baseline: console 2.0 can omit
locked IFF-tail trust details and saves only one row vector even when
`read_stable=true`. A native, card-bound complete MAIN/RIR capture is still
needed before a physical candidate plan. The [dated source review](docs/UPSTREAM_RECONCILIATION_2026-12-30.md)
also explains why its queue's row-eligibility flag cannot replace XRAY's
reserve and live-boundary checks.

Review a saved console 2.0 `/api/master_plan` grouping against the exact MAIN
bytes it cites. Supply an **independently established** 512-row trust vector;
XRAY never assumes that `read_stable=true` makes the IFF tail trusted:

```sh
python3 "$XRAY" console-master-plan-review \
  --plan "$XRAY_OUT/console-master-plan.json" \
  --main "$XRAY_OUT/card/main.bin" \
  --trusted-rows "$XRAY_OUT/card/main-row-trust.bin" \
  --output "$XRAY_OUT/console-master-plan-review.json"
```

`--main` accepts a complete 2048-byte little-endian MAIN image or a complete
512-row JSON array/map. `--trusted-rows` accepts 512 bytes, each 0 or 1, or
a 512-boolean JSON array. The review binds the source digest, IFF boundary,
group order and typed record grammar, and explicitly flags synthetic
whole-block zero records and untrusted IFF rows. It is not a burn plan.

## Offline row analysis and planning

Decode a retained dump:

```sh
python3 "$XRAY" analyze-rows capture.json \
  --input-format json \
  --fuseless-start "$XRAY_FF_START" \
  --fuseless-end "$XRAY_FF_END" \
  --sparse-policy reject \
  --row-view locked_controller \
  --provenance 'reviewed retained capture' \
  --output "$XRAY_OUT/analysis.json"
```

A public `ga100-fusedump-v1` JSON with complete MAIN rows may also be
inspected offline. Set bounds from the specimen's reviewed evidence, not
from an assumed fixed pool; this example matches the reported native
`20b0` IFF interval and was tested with its September primary attachment:

```sh
python3 "$XRAY" analyze-rows native-a100-sxm40.json \
  --card 0000:02:00.0 --fuseless-start 222 --fuseless-end 507 \
  --sparse-policy reject --row-view locked_controller \
  --output "$XRAY_OUT/native-a100-sxm40-analysis.json"
```

Inspect `public_native_iff_record_crosscheck` in the output. A `match`
means the named IFF register agrees with the row scan under the supplied
bounds; it is **not** capture certification or fuse-plan authority. The
available native PCIe `20b5` file is shadow-only and is rejected as a MAIN
row input. The [primary-dump audit](R&D/research-evidence/native-a100-primary-dumps-2026-12-12.md)
records hashes, scope and remaining gaps. This command accesses no GPU.

Generate all evidence/public/theory comparison plans with zero device access:

```sh
for model in evidence-only public-model cross-checked-theory compare; do
  python3 "$XRAY" plan "$XRAY_OUT/analysis.json" \
    --access plan --planning-model "$model" \
    --output "$XRAY_OUT/plan-$model.json"
done
```

Validate one built-in plan through the inert Level-5 surface. `apply` has no
write backend, and `apply --execute` is a deliberate refusal:

```sh
python3 "$XRAY" apply "$XRAY_OUT/plan-evidence-only.json" \
  --access volatile-write \
  --output "$XRAY_OUT/volatile-apply-validation.json"
```

Generate a specimen-bound 26-profile candidate from one native Level-3 file.
The offline planner checks same-capture consistency but cannot prove temporal
currentness; this output is historical review material, not an authoritative
current report route:

```sh
python3 tools/170hx_candidate_plan.py \
  --root .. \
  --physical-capture "$XRAY_OUT/level3-main-rir.json" \
  --physical-card "$XRAY_BDF" \
  --same-capture-context --xray ./170HX-XRAY.py \
  --output "$XRAY_OUT/candidate.json"
```

Inspect the finite row budget in a generated candidate. `F` is after the
last occupied FF row, `B` is the IFF start, and row 487 is quarantined.
Operation and recovery counts are per profile; the sixteen-row margin is a
hard minimum for the sealed append path. These sibling profiles are not a
cumulative multi-epoch reservation:

```sh
python3 - "$XRAY_OUT/candidate.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    report = json.load(source)
for card in report["cards"]:
    capacity = card["baseline"]["capacity"]
    first = capacity["ff_frontier_F"]
    boundary = capacity["iff_boundary_B"]
    stable = max(0, min(boundary, 487) - first)
    print(card["bdf"], "F=", first, "B=", boundary,
          "stable blank before reservations=", stable)
    for profile in card["profiles"]:
        recovery = profile["recovery"]
        print("  ", profile["model_id"],
              "operations=", profile["operation_count"],
              "recovery=", recovery["record_count"],
              "remaining=", recovery["remaining_unquarantined_rows"],
              "16-row margin=", recovery["margin_satisfied"])
PY
```

A low-headroom candidate can fail the planner before this JSON is emitted.
That is a refusal, not an instruction to use old holes or reduce the reserve.
Obtain a fresh complete MAIN/RIR capture and replan after each cold epoch.

Each card has a `cards[*].rate_reconfig_review` object alongside its profiles.
It decodes C2/O78–79 into eight unassigned three-bit rate slots (preserving
O79's upper byte), reports DP separately, and reviews the eight per-GPC
RECONFIG bytes across C1/O24–28. GPC3/4/5/7 have specimen-supported
coordinates; GPC0/1/2/6 remain stride-inferred. Missing FF or live values stay
unknown. The object contains no physical row words or write targets and has
`execution_eligible=false`. Inspect it without installing another tool:

```sh
python3 - "$XRAY_OUT/candidate.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    report = json.load(source)
for card in report["cards"]:
    print(card["bdf"], json.dumps(card["rate_reconfig_review"], indent=2))
PY
```

The candidate computes memory from direct FBP defects plus paired
FBPA/FBIO/ROP-L2 closure (64, 80 or 96 GiB at the qualified CMP density) and SM
ceiling from direct GPC/TPC/PES closure (up to 128 SM). Other paired counts such
as 18/22 subpartitions (72/88 GiB at 4 GiB per subpartition) remain diagnostic
and are rejected as targets. A defect ceiling is not health proof. The two
route models remain distinct:

1. `retain-cmp-20c2`: cold-validate common topology, recapture and rebase before
   isolated PCIe work, retain `20c2`, then perform any required external CMP
   software continuation;
2. `convert-a100-20b5`: cold-validate and rebase after common topology and again
   after isolated PCIe, fuse paired `20b5` identity as the final OTP segment,
   migrate only to a matching recoverable signed A100 VBIOS, then perform any
   required external software SM continuation.

For a calculated 80-GiB target, the A100 route binds the external ROM to the
canonical filename `A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom`, size 1,048,576
bytes, and SHA-256
`4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`.
For a 64- or 96-GiB projection it marks that reference as not selectable and
stops until a separately matched signed image is reviewed. The ROM is not
bundled; verify authorized local bytes with the sidecar in `firmware/`.

These are staged route models, not two precompiled whole-card manifests. The
initial exact-current evidence may compile only the common-topology segment.

### Feature goals and plan boundaries

`plan` assesses every goal by default. To make the requested scope reviewable,
name each goal explicitly and repeat `--goal`:

```sh
python3 "$XRAY" plan "$XRAY_OUT/analysis.json" --access plan \
  --planning-model compare \
  --goal 80gb_hbm --goal more_sms --goal pcie_gen4_x16 \
  --goal nvlink --goal ecc --goal mig --goal nvdec_nvjpg \
  --goal a100_identity_vbios --goal oc_frequencies \
  --goal persistent_dsov0 --goal fuse_write_eligibility \
  --output "$XRAY_OUT/all-goals-compare.json"
```

The output does not give every goal the same support level:

| Goal | Current XRAY disposition |
|---|---|
| HBM/SM topology | Specimen-derived candidate profiles preserve direct defects and compute 64/80/96-GiB and up-to-128-SM ceilings. A ceiling is not a health result. |
| PCIe Gen4 and global NVLink | Separate candidate profiles exist. NVLink's option/CP/defect mask is 3-bit, its per-link plane is 12-bit, and its control/status plane is 16-bit; none substitutes for board routing, power, firmware or cold training. |
| MIG/SYS_PIPE | Experimental, defect-gated candidate. Chain-1 bits 372..379 have a strong one-card result; every specimen must preserve `OPT_SYS_PIPE_DEFECTIVE`. |
| NVDEC/NVJPG/OFA | Experimental candidate. NVDEC bits 139..143 are modeled; bits 146 and 371 are only the inseparable unordered NVJPG/OFA pair. |
| NVENC | `not-yet-supported`: production A100 is documented without NVENC. The option/control/defect/status words and PTOP count remain read-only inventory and do not supply a physical programming coordinate or prove a usable engine is populated. |
| ECC | Inventory-only for permanent planning. Row 6/7 bits 28/29 have 99% coordinate confidence, but the complete domain, row-remap, firmware, InfoROM and functional-error path is unproved. |
| SS0/SS1/FP64 | Inventory and comparison only. `0x82381c` is the broad SS0-style IMLA0-3/FMLA/FFMA/DP override; the reported IFF pair is `0x082381fd`/`0x88888888` at recipe-specific rows 484/485. `0x823820` is the SS1-style IMLA4 override, not dedicated FP64; its reported pair is `0x0823823d`/`0x00000008` at recipe-specific rows 486/487. XRAY assigns roughly 95% confidence to the words and demonstrated conditioned placement, but 0% universal placement authority; both remain non-executable. FP64 has `OPT_SM_SPEED_SELECT_DP` at `0x820224`/row 6/7 bit 26; adjacent bit 27 is a 65%-confidence undo/control hypothesis. None is an admitted FF-only manifest operation. |
| Persistent DSOV=0 and OC | Research/inventory only; no cold-persistent DSOV mechanism or portable, reliability-qualified frequency-fuse recipe is known. |

Scalar speed-select names do not prove Tensor throughput. Use the separate
ArchBench scalar, integer, packed, Tensor and GEMM families, and retain
unsupported versus measurement-only results instead of inferring them from an
override register.

## Compile and verify guarded manifests

The compiler admits seven profile IDs. Compilation and verification are offline:

```sh
python3 tools/170hx_vfi_append_manifest.py compile \
  --candidate "$XRAY_OUT/candidate.json" \
  --bdf "$XRAY_BDF" \
  --profile xray-common-permanent-topology \
  --cold-main "$XRAY_OUT/cold-main.bin" \
  --cold-rir "$XRAY_OUT/cold-rir.bin" \
  --output "$XRAY_OUT/manifest.json"

python3 tools/170hx_vfi_append_manifest.py verify \
  --manifest "$XRAY_OUT/manifest.json"
```

The seven admitted profiles are `specimen-80gb-hbm` (dynamic 64/80/96 target),
`specimen-more-sm`, `xray-common-permanent-topology`,
`specimen-pcie-gen4-isolated`, `specimen-a100-20b5-identity`,
`specimen-sys-pipe-to-defect-experimental`, and
`specimen-media-mig-to-defect-experimental`. Four cards produce 28 manifests.
The candidate planner exports 26 profiles in total, including fourteen
zero-operation review-only profiles. Two review the A-only and comparative
native-table A100 device-ID alternatives without generating physical rows.
`specimen-nvlink-global` is candidate-only
and is rejected by both compiler and runtime: Chain-1 bits 368--370 are global
IOCTRL group disables, not the twelve-link physical map. The historical 4.2
validation retained 32 manifests; that count is not the current admission
contract. See [`UNLOCK_PLAN.md`](UNLOCK_PLAN.md).
NVJPG/OFA bits 146/371 are one inseparable logical intent but two sequential
row appends with an unavoidable asymmetric prefix; they are not hardware
atomic. NVENC has no supported physical coordinate. The 28 manifests in a
four-card current-baseline matrix are seven
siblings per card, not seven ordered operations per card. Applying one sibling
invalidates the other six. Route execution begins, if independently reviewed
and authorized elsewhere, with only the common-topology segment and then
requires a cold capture and exact-current rebase before the next segment.

## Build and verify a self-contained release bundle

This is offline. The manifest-set directory must contain exactly four cards ×
seven current manifests. Every filename is a checked binding and must be
`<BDF-slug>__<canonical-profile>.json`, for example
`0000-01-00-0__specimen-80gb-hbm.json`. Aliases, a single-hyphen separator,
wrong BDF/profile pairs, duplicates and extra manifests are refused before the
output directory is created.

The input directory must have this exact sealed shape. Its `SHA256SUMS` uses
two spaces between each lowercase SHA-256 digest and its `manifests/...` path:

```text
$XRAY_OUT/manifests-v3/
├── SHA256SUMS
└── manifests/
    ├── 0000-01-00-0__specimen-80gb-hbm.json
    └── ... exactly 27 more canonical files
```

```sh
(cd "$XRAY_OUT/manifests-v3" && \
  find manifests -maxdepth 1 -type f -name '*.json' -print0 | \
  LC_ALL=C sort -z | xargs -0 shasum -a 256 > SHA256SUMS)
```

```sh
python3 tools/170hx_full_release_bundle.py build \
  --full-dump-bundle "$XRAY_OUT/full-dump" \
  --candidate "$XRAY_OUT/candidate.json" \
  --manifest-set "$XRAY_OUT/manifests-v3" \
  --output "$XRAY_OUT/complete-release-bundle"

python3 tools/170hx_full_release_bundle.py verify \
  --bundle "$XRAY_OUT/complete-release-bundle"

(cd "$XRAY_OUT/complete-release-bundle" && \
  shasum -a 256 -c SHA256SUMS)
```

The bundle preserves all read transports, 96 candidate profiles, four
proposed-image formats per profile, all 28 sealed-v3 manifests, and the exact
frontend/planner/compiler/validator/backend sources needed for independent
semantic verification. Building or verifying it never invokes the planner,
OTP backend or a GPU. `valid=true` proves package consistency, not electrical
safety or authorization.

## Temperature diagnostics

Pure fixed capture:

```sh
python3 diagnostics/run_diagnostics.py temperature \
  --bdf "$XRAY_BDF" --temperature-access bar-read \
  --temperature-no-driver-queries \
  --output "$XRAY_OUT/temperature-pure.json"
```

An ordinary unbound semantic snapshot requires selector-write acknowledgement
and a quiescent target:

```sh
python3 diagnostics/run_diagnostics.py temperature \
  --bdf "$XRAY_BDF" --temperature-access semantic-read \
  --temperature-acknowledge-selector-write \
  --output "$XRAY_OUT/temperature-semantic.json"
```

The optional `--temperature-acknowledge-hbm-data-read-to-advance` adds 24
stateful DATA reads. Do not use it merely to fill null temperatures. A helper
intentionally loaded with its bound-snapshot gate additionally requires
`--temperature-acknowledge-bound-snapshot`; that flag is not a substitute for
exclusive ownership.

## Benchmarks and mandatory power evidence

Every executed benchmark family defaults to a transient 150 W limit. XRAY
queries the original limit, applies and re-reads 150 W, samples draw during the
benchmark, verifies the limit afterward, restores the exact original and
verifies restoration. A passing family includes draw minimum, maximum,
arithmetic mean, sample/failure counts, interval/span, exact BDF/UUID and
executable hash. Missing power evidence fails the component.

Typed storage traffic (not arithmetic or Tensor throughput):

```sh
python3 diagnostics/run_diagnostics.py bandwidth \
  --bdf "$XRAY_BDF" --power-limit-watts 150 \
  --power-sample-interval-ms 100 \
  --bandwidth-bytes 512M --bandwidth-iterations 200 \
  --output "$XRAY_OUT/bandwidth.json"
```

This covers FP16/BF16/FP32/FP64, packed INT4/UINT4 and signed/unsigned
8/16/32/64-bit storage types.

P2P selects the two cards with the highest negotiated PCIe generation/width and
tests direct and host-staged paths across power-of-two sizes:

```sh
python3 diagnostics/run_diagnostics.py p2p \
  --power-limit-watts 150 --power-sample-interval-ms 100 \
  --p2p-min-bytes 4K --p2p-max-bytes 1G --p2p-iterations 20 \
  --output "$XRAY_OUT/p2p.json"
```

GDS requires an explicitly approved writable NVMe scratch. XRAY chooses the
best GPU/NVMe pair, creates only a uniquely owned child, verifies the transfer,
and removes that child:

```sh
python3 diagnostics/run_diagnostics.py gds \
  --gds-scratch /absolute/path/to/nvme-scratch \
  --gds-size 4K --gds-size 64K --gds-size 1M \
  --gds-size 16M --gds-size 256M --gds-size 1G \
  --gds-io-size 16M --power-limit-watts 150 \
  --output "$XRAY_OUT/gds.json"
```

Media requires an exact-hash owner-supplied suite:

```sh
python3 diagnostics/run_diagnostics.py media \
  --media-suite /absolute/path/to/nvmedia-suite.tar.gz \
  --media-suite-sha256 <exact-sha256> \
  --power-limit-watts 150 \
  --output "$XRAY_OUT/media.json"
```

It records NVDEC capability/decode, NVJPEG and ffmpeg NVENC outcomes verbatim.
The query-only feature census separately retains exact-BDF/UUID `nvidia-smi -q`
text/XML, ECC current/pending mode and error counters, MIG current/pending mode
and profile listings, NVLink status, and encoder/decoder session counters. OFA
is limited to a hashed host-library maximum-API-version query: no CUDA context,
OFA session, selected-GPU binding, or functional OFA test. NVJPEG has no
`nvidia-smi` capability proof and requires the external suite. Runtime MIG
reconfiguration and destructive ECC injection are not performed.

Run every available non-persistent diagnostic family in one invocation. Omit a
prerequisite rather than substituting a different device or unverified binary;
the result will record the family as unavailable or skipped:

```sh
python3 diagnostics/run_diagnostics.py full \
  --power-limit-watts 150 --power-sample-interval-ms 100 \
  --bandwidth-bytes 512M --bandwidth-iterations 200 \
  --p2p-min-bytes 4K --p2p-max-bytes 1G --p2p-iterations 20 \
  --gds-scratch /absolute/path/to/nvme-scratch \
  --gds-size 4K --gds-size 64K --gds-size 1M \
  --gds-size 16M --gds-size 256M --gds-size 1G \
  --gds-io-size 16M \
  --media-suite /absolute/path/to/nvmedia-suite.tar.gz \
  --media-suite-sha256 <exact-sha256> \
  --temperature-probe-device /dev/170hx_xray_therm \
  --temperature-probe-backend xray-therm \
  --temperature-access semantic-read \
  --temperature-acknowledge-selector-write \
  --output "$XRAY_OUT/diagnostics-full.json"
```

Every benchmark component, including each typed-storage card, both selected
P2P cards, the selected GDS card and every media-selected card, must retain the
requested/enforced power limit plus observed minimum, maximum and arithmetic
mean draw. Inventory, MIG/ECC queries and OFA's host-library version query are
not benchmarks and must not be assigned fabricated watt statistics.

ArchBench option A expands 192 base requests plus 43 software-counterpart cases
into 235 selected cases across 20 families: packed, tensor, GEMM, quantized
GEMM, arbitrary-width integer, memory, collective, workload, transfer, sparse,
FFT, conversion, integer, scalar, bit, SFU, BLAS, quantization, atomic and
launch. A completed run reports selected, recorded, missing, validated,
unsupported and measurement-only cases separately. It is a broad initial
correctness/capability gate, not exhaustive CUDA operation/dtype/shape
coverage, sustained-peak proof, a full-memory sweep, long-duration stability
evidence, sanitizer coverage or profiler evidence:

Initialize the pinned ArchBench submodule and build its SM80 worker once on the
Linux/CUDA host:

```sh
cd "$XRAY_ROOT/third_party/archbench_cuda13_5_v0_2_0"
./bench selftest
./bench build --arch 80 --nvcc /usr/local/cuda-13.5/bin/nvcc --jobs 4
cd "$XRAY_ROOT"
```

Full-report 0.8 defaults to that pinned submodule source. Before execution it
verifies the exact 104-path mode/SHA-256 manifest against
`docs/ARCHBENCH_SUBMODULE_LOCK.json` and
`docs/ARCHBENCH_TRACKED_SHA256SUMS`, and also binds the initialized checkout's
origin URL, commit and Git tree. Untracked build products are allowed but never
counted as reviewed source. `--archbench-root` selects a different reviewed tree
and derives `build/bin/archbench_sm80` below it; pass `--archbench-binary` only
when that reviewed worker is elsewhere.

```sh
python3 tools/170hx_full_report.py "$XRAY_OUT/report-archbench" \
  --report-mode report+bench \
  --bdf "$XRAY_BDF" --no-live-capture \
  --power-limit-watts 150
```

## HBM integrity check

Run the opt-in CUDA-allocatable address/data and anti-alias test only when the
selected card is idle. The configured reserve is a preflight free-memory
headroom check, not a held allocation. If
`requested bytes + reserve` exceed CUDA-reported free memory, it returns
`BLOCKED` before any allocation. The requested span must be a positive multiple
of 4096 bytes and at most 96 GiB. Each chunk may be at most 128 MiB. It uses a
full PCI BDF, verifies a supported GA100 PCI ID in sysfs, and does not change
fuses, BAR registers or the power limit.

Check PCI identity, power limit and compute owners without creating a CUDA
context or allocating GPU memory:

```sh
python3 "$XRAY" hbm-integrity \
  --bdf "$XRAY_BDF" --bytes 1073741824 \
  --preflight-only --output "$XRAY_OUT/hbm-preflight-1g.json"
```

`PREFLIGHT_CLEAR` exits 0 and means no other compute PID was visible on this
UUID in one `nvidia-smi` query. `BLOCKED` exits 2 when another compute PID is
present. The query cannot exclude a graphics owner or a process starting later.
It is not a GPU memory test. Use a new output name for each run.

The normal workload command below also checks compute owners before loading
the CUDA driver and refuses a busy card by default. `--allow-shared` explicitly
overrides that refusal and records the owner snapshot and acknowledgment in
the result; use it only when the competing workload is understood. It does
not reserve exclusive ownership. A second owner query follows CUDA context
release. A new owner, changed UUID or failed postflight query downgrades an
unshared `PASS` to `INCOMPLETE`; the result includes both snapshots or the
postflight error. Two clear snapshots cannot exclude a transient owner.

```sh
python3 "$XRAY" hbm-integrity \
  --bdf "$XRAY_BDF" --bytes 1073741824 \
  --chunk-mib 64 --reserve-mib 1024 --retention-seconds 1 \
  --output "$XRAY_OUT/hbm-integrity-1g.json"
```

The seven-pattern full suite is the default. Repeat `--pattern` for a smaller
diagnostic, but a subset or less than one second of retention reports
`INCOMPLETE`, never `PASS`. The runner holds every chunk and fills all chunks
before it reads any of them. Address-keyed patterns vary the whole data span,
and unique 4-KiB page markers identify alias locations. It checks the device
BDF and PCI ID after each pattern and frees every
allocation on return. A new output path is required; a private temporary file
starts with an `INCOMPLETE` marker and the final JSON is published atomically
without overwriting an output name created during the test. Exit status 0
means `PASS`; 2 means `BLOCKED`, `FAIL`, `INCOMPLETE` or `ERROR`.

The JSON includes `power_observation.draw_watts` and `limit_watts`, each with
sampled minimum, maximum and average. The sampler uses query-only
`nvidia-smi` and binds its rows to the same BDF and UUID. If the query fails,
the power section says `unavailable` or `partial`; it never invents watt
values. These are sample extrema, not a continuous analog power trace. The
average is the arithmetic mean of checkpoint samples, not a time-weighted
average. The test establishes only a lower bound for CUDA-allocatable bytes
verified by its
patterns. It does not prove a full 64/80/96-GiB physical address map or ECC
correction and should be repeated after every cold epoch if the card changes.
A first live 64-MiB seven-pattern run passed on one CMP 170HX, including clear
preflight and postflight owner snapshots. No full 64/80/96-GiB run is claimed.
It is not included in `full-report` or `full-report-bench`; run it explicitly.

## Per-SM health checks

Use the optional `sm-health` command with the two upstream scripts published
by [tehroot](https://gist.github.com/tehroot). XRAY does not bundle them because
neither gist declares a license. The pinned revisions reviewed on 12 December
2026 are `815d9e8ad5de28d8a3297a812d1fb4dc55b7b64d` for
[`smcheck.py`](https://gist.github.com/tehroot/f6adc6c23f196fefc4e963c77cb02a2c)
and `de65553fbcc83de2bb44ee4f613bfe74bf9cefdc` for
[`smstress.py`](https://gist.github.com/tehroot/c638ac43da5528c32326e84b0d60f4fd).
Review the two sources before running them. The command checks their exact
SHA-256 bytes against the reviewed defaults before accessing a GPU.

```sh
mkdir -p "$XRAY_OUT/sm-tools"
git clone https://gist.github.com/f6adc6c23f196fefc4e963c77cb02a2c.git "$XRAY_OUT/sm-tools/tehroot-smcheck"
git -C "$XRAY_OUT/sm-tools/tehroot-smcheck" checkout --detach 815d9e8ad5de28d8a3297a812d1fb4dc55b7b64d
git clone https://gist.github.com/c638ac43da5528c32326e84b0d60f4fd.git "$XRAY_OUT/sm-tools/tehroot-smstress"
git -C "$XRAY_OUT/sm-tools/tehroot-smstress" checkout --detach de65553fbcc83de2bb44ee4f613bfe74bf9cefdc

python3 "$XRAY" sm-health \
  --smcheck "$XRAY_OUT/sm-tools/tehroot-smcheck/smcheck.py" \
  --smstress "$XRAY_OUT/sm-tools/tehroot-smstress/smstress.py" \
  --bdf "$XRAY_BDF" --seconds 10 --stress-seconds 30 \
  --output "$XRAY_OUT/sm-health-card.json"
```

Use `--all-targets` to run sequentially on every driver-visible `20c2`,
`20b5` or `2080` card. `--bdf` is repeatable for a selected subset. With no
`--suite` flags, the command runs FP32, FP64, F16/BF16/TF32/S8/F64 MMA and
shared-memory suites. Repeat `--suite` for a smaller set, such as
`--suite fp32 --suite mma-f16`. `--seconds` sets the duration for each suite.
The upstream checker says only FP32 and F16 MMA had live GA100 validation at
its pinned revision. The other six suites passed source-side checks and can
still be run, but their first hardware disagreement needs a checker-versus-card
investigation before calling a physical SM defective.
`--stress-seconds 0` skips the optional long scheduling stress while retaining
the short SM roster probe. Give `--stress-seconds` a positive value to run the
stress test. Each subprocess is restricted to the selected full GPU UUID and
its identity is checked before and after the run. `--output` requires a new
path and defaults to JSON on stdout.

The JSON distinguishes `pass-observed`, `arithmetic-failure-candidate`,
`incomplete`, `timeout` and `error`. A successful stress run observes
scheduling and completion, while the arithmetic suites compare computed
results. The original arithmetic script reports count plus first/last IDs, so
the per-suite full roster cannot be independently checked from its output.
The health verdict applies only to the SMs the driver currently exposes.
Sparse numeric SM IDs are valid. A zero exit by either upstream script is
insufficient by itself to establish coverage. The parser requires the
arithmetic checker's CPU-anchor gate and a positive checked-block count for
every reported SM; `never reached` must be empty even if its final line prints
`RESULT PASS`. XRAY records each script hash,
raw output, selected card identity and before/after power limit and draw.
Those power values are endpoint observations and have no sampled envelope.
The command does not apply SM masks or test hidden units. This checkout has
offline parser and CLI tests for the command, with no live GA100 execution.

## Full reports

`full-report` is the fast inventory/read/dump/plan path. It performs no
workload benchmark and refuses benchmark-only options before host access;
`diagnostics-benchmarks`, `archbench-acceptance-235`, and benchmark power
control remain explicit `not-requested` components. Use the separate
`full-report-bench` command (alias `full-report+bench`) for diagnostics,
ArchBench, transient 150-W-by-default power control, and sampled power
envelopes. The two commands run the same read, export, and non-authorizing
planning pipeline; the `-bench` form only adds the benchmark campaign.

### Full-report planning and exporter contract

For every selected card, both report modes request three independently checked
planning views. A higher numbered view is not permission to execute the lower
numbered view and does not turn independent profile results into a sequence:

1. The full-dump goal/checklist layer emits `evidence-only`, `public-model`,
   `cross-checked-theory`, and `compare`. Each model has JSON, JSONL, text, and
   canonical-JSON binary transports, plus an inert apply dry-run and OTP
   readiness record.
2. The exact-current option matrix emits all 26 profiles per card. The whole
   candidate is replay-checked as JSON, JSONL, text, and canonical-JSON binary;
   every profile's proposed complete 512-row MAIN image is also independently
   replay-checked as JSON, JSONL, indexed text, and raw u32le. Each profile is
   an independent answer from the same baseline, not a step to add to another
   profile.
3. The current-baseline sibling-manifest layer compiles and verifies the seven
   admitted v3 profiles per card. All seven start from the same baseline and
   are mutually exclusive alternatives. It does not review, execute, pulse, or
   authorize them.

### Route-aware output and sequencing

Both commands generate both final-state route models automatically; there is no
route-selection CLI flag and generating the route documents does not select a
route for execution. The top-level layout is:

```text
<report>/
|-- read-dump-plan-bundle/                 # compatibility evidence/export view
|-- candidate-plan-exports/                # compatibility candidate view
|   `-- candidate-plan.{json,jsonl,txt,canonical-json.bin}
|-- candidate-proposed-images/<BDF>/<PROFILE>/  # compatibility row view
|   `-- proposed-main.{json,jsonl,indexed.txt,raw-u32le.bin}
|-- shared/
|   |-- index.json
|   |-- evidence/index.json
|   |-- layer-1-checklists/index.json
|   `-- baselines/<BDF>/
|       |-- baseline-binding.json
|       |-- main.u32le.bin
|       `-- rir.u32le.bin
|-- option-matrix/
|   |-- option-matrix.json
|   |-- SHA256SUMS
|   |-- candidate-plan.{json,jsonl,txt,canonical-json.bin}
|   |-- cards/<BDF>/profiles/<PROFILE>/
|   |   |-- profile-binding.json           # all 24 options
|   |   `-- proposed-main.{json,jsonl,indexed.txt,raw-u32le.bin}
|   `-- current-baseline-sibling-manifests/<BDF>/
|       |-- README-NOT-CUMULATIVE.md
|       `-- <PROFILE>.json                 # exactly 7 sibling manifests
|-- routes/
|   |-- route-index.{json,jsonl,txt,canonical-json.bin}
|   |-- retain-cmp-20c2/
|   |   |-- route.{json,jsonl,txt,canonical-json.bin}
|   |   `-- cards/<BDF>/
|   |       |-- route-status.json
|   |       |-- epochs/000-baseline/evidence-binding.json
|   |       `-- segments/{010-common-topology,020-isolated-pcie,
|   |                     030-retain-identity,040-software-continuation}/
|   |-- convert-a100-20b5/
|   |   |-- route.{json,jsonl,txt,canonical-json.bin}
|   |   `-- cards/<BDF>/
|   |       |-- route-status.json
|   |       |-- epochs/000-baseline/evidence-binding.json
|   |       `-- segments/{010-common-topology,020-isolated-pcie,
|   |                     030-identity-20b5-last,040-signed-a100-vbios,
|   |                     050-software-sm-continuation}/
|   `-- comparison/route-comparison.json
`-- overlays/
    |-- index.json
    |-- media-mig-experimental/overlay.json
    |-- sys-pipe-experimental/overlay.json
    `-- nvlink-rejected/overlay.json
```

This derived tree exists only when candidate generation and the complete
verified sibling-manifest matrix succeed. Otherwise
`route-aware-output-layout` is `skipped` or `failed`, and the report does not
manufacture partial routes.

`<BDF>` directory names use the safe full-BDF form, such as `0000-01-00-0`;
the documents retain the canonical `0000:01:00.0` spelling. Every segment
directory contains `segment-status.json`; `010-common-topology` additionally
contains `next-required-capture.json` and a bound reference to the option
matrix's authoritative manifest.

`read-dump-plan-bundle/` contains observed evidence and the layer-1 checklist
products. `shared/` adds immutable MAIN/RIR copies and small evidence/checklist
indexes consumed by both routes. The legacy `candidate-plan-exports/` and
`candidate-proposed-images/` paths remain for compatibility. `option-matrix/`
contains hash-identical physical copies of all four candidate transports, all
24 independent profile bindings and all four proposed-row transports per
profile. HBM-only and SM-only are alternatives/subsets of common topology;
SYS_PIPE-only and media/MIG overlap. Do not concatenate their row changes. The
seven JSON files in each `current-baseline-sibling-manifests/<BDF>/` directory
are also siblings, not an ordered manifest set: after any one is applied, all
other siblings are stale.

`routes/route-index.*` records both generated routes and their shared
option/overlay bindings in JSON, JSONL, human text, and canonical-JSON binary.
Each route has the same four representations plus one
`route-status.json` per card. A card status identifies its baseline epoch, next
segment and expected terminal identity, then references every segment status.
Those records bind the sole current manifest or give the withheld/external
reason, and always record `execution_authorized: false`.

Segment status values are deliberately literal:

| `state` | Meaning |
|---|---|
| `compiled-current-baseline-review-only` | The exact-current common-topology sibling is referenced as the sole next manifest; it remains unauthorized. |
| `historical-review-only-requires-exact-current-recapture` | Historical evidence was explicitly accepted for review, but no segment is current. |
| `withheld-requires-cold-recapture-and-rebase` | A later OTP segment has no route manifest yet; compile only after the preceding cold capture and rebase. |
| `withheld-post-cold-device-20c2-checkpoint` | The CMP route must observe retained `20c2`; this is not an identity OTP operation. |
| `withheld-external-action` | VBIOS or software work is outside full-report and has no fuse manifest. |

These are route-segment states. The report component itself separately uses
`completed`, `failed`, `skipped`, `not-yet-supported`, or `not-requested`.

Only `010-common-topology` is eligible to reference a compiled manifest from
an exact-current initial `000-baseline`; a historical review has no current
segment. Its authoritative manifest is stored once in the option matrix rather
than copied into both routes. Every subsequent hardware segment is withheld
until a new cold capture and exact-current rebase. Version 0.8 packages only
the initial `000-baseline` route state; it does **not** promote a changed-card
capture to epoch 001/002 or compile the next route segment automatically:

```text
implemented now: 000-baseline -> review 010-common-topology only
forecast only:   001-post-topology -> isolated PCIe after future rebase support
forecast only:   002-post-pcie -> A100 identity after future rebase support
```

Never reuse the initial report's sibling manifests after the card changes, and
never construct a later epoch by editing names or copying predicted row images.
Retain the report unchanged. The separate signed tracker in
`tools/170hx_epoch_route.py` now supports observed post-write advancement and
functional-validation gating, but it deliberately does not rewrite or extend
this report tree. The route document's `final_device_id` is a forecast, not an
executable final image; only post-cold observation establishes terminal state.

The `retain-cmp-20c2` route stops OTP planning after separately rebased common
topology and PCIe stages. `030-retain-identity` is an expectation-only record,
not a fuse operation; `040-software-continuation` describes an external EFI or
driver policy and its validation obligations.

The `convert-a100-20b5` route places paired identity at
`030-identity-20b5-last`, after the independently rebased topology and PCIe
epochs. It is terminal: the qualified append backend starts from a live `20c2`,
so the route represents no OTP work after conversion. The signed matching A100
VBIOS migration and any required software SM continuation are external-action
records, never OTP manifests.

The per-card `040-signed-a100-vbios/segment-status.json`, route status,
terminal expectation, route transports and route index all carry the reviewed
80-GiB filename/hash/size plus a capacity-selection verdict. This is deliberate
duplication across independently consumed report surfaces. The four route
transports (`route.json`, JSONL, text and canonical JSON binary) decode to the
same document.

Media/MIG and SYS_PIPE are experimental overlays; they are not silently added
to either route. NVLink remains a rejected/research-only overlay because the
known global mask does not provide a complete physical per-link enable plan.
No route status presents these overlays as completed terminal-route segments.

The ordinary full-dump request asks for every covered observation transport
(JSON, JSONL, text, and binary register records), all nine MAIN row transports
(`xray-json`, `xray-jsonl`, `indexed-text`, `raw-u32le`, `ffcalc-json`,
`xpatrik-json`, `ga100-fuse-re-json`, `dstoro-projection-json`, and
`dstoro-jsonl`), all four exact RIR transports, and all four register transports.
The RIR set is raw u32le, indexed text, JSON, and JSONL; the register set is
JSON, JSONL, text, and address/value u32le. The glitch-read branch requests and
verifies the same applicable exporter set when `--include-glitch-read` is
explicitly selected.

These are fail-closed requests, not promises to manufacture missing evidence.
A layer is `completed` only after its artifacts are independently replayed or
verified. If no eligible complete 512-row MAIN or other prerequisite exists,
the report records that layer as `skipped`; if eligible MAIN evidence exists
but a required product is absent or inconsistent, it records `failed`. A
verified live semantic capture in the same report invocation may supply the
exact-current candidate input. `--no-live-capture` inputs, including a recently
created imported bundle or `--physical-capture`, are always labeled historical
review-only because file age cannot prove no intervening device-state change.
The exporter uses the
empirical `S=222`, `E=511` retained-population boundary only for compatible
serialization. That interval is not an official GA100 physical descriptor,
does not identify OTP physics, and grants no write authority.

Report with every XRAY BAR/controller capture level explicitly skipped. Host,
PCI and query-only driver inventory still run and retain their opaque-effects
qualification:

```sh
python3 "$XRAY" full-report "$XRAY_OUT/report-inventory" -- \
  --no-live-capture
```

Import a previously verified full-dump without a new XRAY BAR/controller
capture. Host/PCI and query-only driver inventory still run; planning from the
import remains skipped unless historical review is explicitly requested:

```sh
python3 "$XRAY" full-report "$XRAY_OUT/report-imported" -- \
  --no-live-capture --read-bundle /absolute/path/to/verified/full-dump
```

To emit historical, non-authoritative route and option artifacts from that
bundle, opt in explicitly:

```sh
python3 "$XRAY" full-report "$XRAY_OUT/report-imported-review" -- \
  --no-live-capture --read-bundle /absolute/path/to/verified/full-dump \
  --allow-historical-candidate
```

Busy-owner report: passive/BAR requests may proceed, semantic reads are listed
as skipped/refused:

```sh
python3 "$XRAY" full-report "$XRAY_OUT/report-busy" -- \
  --owner-busy --read-level passive --read-level bar-read \
  --read-level semantic-read
```

Maintenance-window report with exact-current plans:

```sh
python3 "$XRAY" full-report "$XRAY_OUT/report-maintenance" -- \
  --read-level passive --read-level bar-read --read-level semantic-read
```

Omitting `--physical-capture` is intentional: the verified semantic artifact
created inside this live invocation is the only input eligible for the
exact-current route layer. Supplied files never gain current authority from a
recent timestamp.

The command emits both route models. Inspect the route index, every card status,
the non-cumulative warning, and the available first-segment manifest reference:

```sh
XRAY_REPORT="$XRAY_OUT/report-maintenance"
python3 -m json.tool "$XRAY_REPORT/routes/route-index.json"
find "$XRAY_REPORT/routes" -name route-status.json -print \
  -exec python3 -m json.tool '{}' \;
find "$XRAY_REPORT/routes" -path '*/segments/010-common-topology/*' -type f \
  -print
find "$XRAY_REPORT/option-matrix/current-baseline-sibling-manifests" \
  -name '*.json' -print
python3 -m json.tool "$XRAY_REPORT/option-matrix/option-matrix.json"
```

To inspect all four equivalent route representations without confusing them for
four different plans:

```sh
ls -l "$XRAY_REPORT/routes"/route-index.*
ls -l "$XRAY_REPORT/routes/retain-cmp-20c2"/route.*
ls -l "$XRAY_REPORT/routes/convert-a100-20b5"/route.*
```

After an independently authorized segment, retain the old report unchanged.
Capture the changed card, but do not feed it to the full-report frontend and
assume that a newly generated `000-baseline` tree represents epoch 001. The
report generator does not mutate a route. Use the signed offline tracker in
`tools/170hx_epoch_route.py`: `advance` requires the exact prior state, signed
executor receipt, and a separate fresh signed cold capture; it then blocks in
`validation_pending` until `accept-validation` verifies the exact epoch's
content-closed all-pass evidence bundle. Only then can `next-plan-request`
emit the next exact-current planning request. Do not copy an old manifest,
edit `current_epoch`, or rename a withheld marker.

Repeat `--bdf` for every card in the exact-current multi-card live campaign; the
single verified semantic observation must contain the same complete BDF set.
For an external multi-card file or one external file per card, repeat
`--physical-capture`, select the matching BDFs, and add
`--allow-historical-candidate`; those outputs remain historical review-only.
A report with missing or historical inputs does not silently substitute an
older card image.

Full diagnostics plus ArchBench and 150 W campaign control:

```sh
python3 "$XRAY" full-report-bench "$XRAY_OUT/report-complete" -- \
  --sudo-read-inventory \
  --read-level passive --read-level bar-read --read-level semantic-read \
  --power-limit-watts 150 \
  --power-sample-interval-ms 100 \
  --bandwidth-bytes 512M --bandwidth-iterations 200 \
  --p2p-min-bytes 4K --p2p-max-bytes 1G --p2p-iterations 20 \
  --gds-scratch /absolute/path/to/nvme-scratch \
  --gds-size 4K --gds-size 64K --gds-size 1M \
  --gds-size 16M --gds-size 256M --gds-size 1G \
  --gds-io-size 16M \
  --media-suite /absolute/path/to/nvmedia-suite.tar.gz \
  --media-suite-sha256 <exact-sha256>
```

`--sudo-read-inventory` is limited to the orchestrator's fixed non-interactive
read-only DMI query. It enables no GPU setter or arbitrary elevated command;
omit it when the host sudo policy has not been reviewed.

The output contains `170HX-XRAY_REPORT_<UTC-timestamp>.md`,
`report-index.json`, raw command evidence, component artifacts and
`SHA256SUMS`. It gives every level and component one of five first-class states:
`completed`, `failed`, `skipped`, `not-yet-supported`, or `not-requested`.
`Skipped` means requested work was blocked by a prerequisite or safety gate;
`not-requested` is never folded into that state or presented as success.

## Remote `ai-ws` deployment template

This is a deployment template, not a claim that the current checkout has passed
the remote campaign. Preserve the exact source hash and never overwrite an old
remote evidence directory:

```sh
rsync -a --delete --exclude '__pycache__' ./ ai-ws:/tmp/170hx-xray-release/

ssh ai-ws 'cd /tmp/170hx-xray-release && \
  python3 170HX-XRAY.py self-test --output /tmp/xray-self-test.json && \
  python3 -m unittest discover -s tests -p "test_*.py" -v'
```

Before a live report, run the command once with `--no-live-capture`, inspect all
resolved paths and capabilities, then schedule the maintenance window. The
release evidence must retain the exact successful SSH command, stdout/stderr,
source/module hashes, kernel/driver versions, selected BDFs and skip reasons.

## Authenticated native-plan review

This is an offline authorization workflow, not an execution workflow. The
native tool accepts no private key and exposes no execute command:

```sh
python3 tools/170hx_native_plan.py inspect \
  --plan /absolute/path/to/plan.xray.json \
  --output "$XRAY_OUT/native-plan-inspection.json"

python3 tools/170hx_native_plan.py verify \
  --plan /absolute/path/to/plan.xray.json \
  --approval /absolute/path/to/author.approval.json \
  --approval /absolute/path/to/reviewer.approval.json \
  --trust-root /absolute/path/to/trust-root.json \
  --trusted-root-sha256 <independently-distributed-root-sha256> \
  --trust-keyset /absolute/path/to/trust-keyset.json \
  --minimum-seen-epoch <highest-previously-accepted-epoch> \
  --retained-keyset-epoch <last-accepted-keyset-epoch> \
  --retained-keyset-sha256 <last-accepted-exact-keyset-sha256> \
  --retained-trust-domain <last-accepted-trust-domain> \
  --output "$XRAY_OUT/native-plan-verification.json"
```

The three `--retained-*` values are optional as a group and must come from an
independently retained prior keyset record. Supplying only one or two makes
the check fail. The candidate must be an exact replay at the same epoch or a
one-epoch advance whose `previous_keyset_sha256` names the retained digest;
its trust domain must match. A standalone epoch floor cannot detect a
different keyset at the same epoch. Inspect the same facts without a plan:

```sh
python3 tools/170hx_native_plan.py trust-status \
  --trust-root /absolute/path/to/trust-root.json \
  --trusted-root-sha256 <independently-distributed-root-sha256> \
  --trust-keyset /absolute/path/to/trust-keyset.json \
  --minimum-seen-epoch <highest-previously-accepted-epoch> \
  --retained-keyset-epoch <last-accepted-keyset-epoch> \
  --retained-keyset-sha256 <last-accepted-exact-keyset-sha256> \
  --retained-trust-domain <last-accepted-trust-domain> \
  --output "$XRAY_OUT/trust-status.json"
```

The tool cannot establish that the retained values, root pin or clock are
trusted. `root_transition_verified=false` remains true even when keyset
continuity passes. The check is offline and provides no kernel or OTP
authority. See the [dated regression](R&D/research-evidence/phase2-keyset-continuity-2026-12-12.md).

The root pin must come from a separately reviewed channel; deriving it from the
same untrusted root file defeats the trust boundary. Even when authorization
passes, execution eligibility remains `FAIL`. Full statement/preimage/offline
signer instructions are in `docs/AUTHENTICATED_NATIVE_PLANS.md`.

Compile and inspect the authenticated v1 blank-FF intent as a hardware-inert
13-section review capsule:

```sh
python3 tools/170hx_sealed_capsule.py compile \
  --plan /absolute/path/to/plan.xray.json \
  --approval /absolute/path/to/author.approval.json \
  --approval /absolute/path/to/reviewer.approval.json \
  --trust-root /absolute/path/to/trust-root.json \
  --trust-keyset /absolute/path/to/trust-keyset.json \
  --trusted-root-sha256 <independently-distributed-root-sha256> \
  --minimum-seen-epoch <highest-previously-accepted-epoch> \
  --output "$XRAY_OUT/native-plan-v1.xrayotp" \
  --report "$XRAY_OUT/native-plan-v1.xrayotp.report.json"

python3 tools/170hx_sealed_capsule.py inspect \
  --capsule "$XRAY_OUT/native-plan-v1.xrayotp" \
  --output "$XRAY_OUT/native-plan-v1.xrayotp.inspection.json"
```

This bridge has no device or execution command. V1 inspection establishes
container/structural replay only; it does not import a signature, policy or
physical authority into the kernel. See `docs/SEALED_CAPSULE_BRIDGE.md`.

For a reviewed typed-plane draft, use the separately domain-separated v2
frontend; do not rename a v1 plan or approval:

```sh
python3 tools/170hx_native_plan_v2.py build \
  --input typed-draft.json --output typed-plan.v2.json
python3 tools/170hx_native_plan_v2.py inspect \
  --plan typed-plan.v2.json --output typed-plan.v2.inspection.json
python3 tools/170hx_native_plan_v2.py verify \
  --plan typed-plan.v2.json \
  --approval author.v2.approval.json \
  --approval reviewer.v2.approval.json \
  --trust-root trust-root.json \
  --trusted-root-sha256 <independent-pin> \
  --trust-keyset trust-keyset.json \
  --minimum-seen-epoch <highest-previously-accepted-epoch> \
  --output typed-plan.v2.verification.json
```

V2 keeps FF, FPF, each IFF mode, SW-IFF, RIR and VBIOS in distinct grammars.
RIR remains review-only; VBIOS is not an OTP transaction; SW-IFF requires an
exact save/apply/readback/restore transcript. Compile an authenticated typed
review capsule only with the separate v2 bridge:

```sh
python3 tools/170hx_sealed_capsule_v2.py compile \
  --plan typed-plan.v2.json \
  --approval author.v2.approval.json \
  --approval reviewer.v2.approval.json \
  --trust-root trust-root.json \
  --trust-keyset trust-keyset.json \
  --trusted-root-sha256 <independent-pin> \
  --minimum-seen-epoch <highest-previously-accepted-epoch> \
  --output typed-plan-v2.xrayotp \
  --report typed-plan-v2.xrayotp.report.json

python3 tools/170hx_sealed_capsule_v2.py inspect \
  --capsule typed-plan-v2.xrayotp \
  --approval author.v2.approval.json \
  --approval reviewer.v2.approval.json \
  --trust-root trust-root.json \
  --trust-keyset trust-keyset.json \
  --trusted-root-sha256 <independent-pin> \
  --minimum-seen-epoch <highest-previously-accepted-epoch> \
  --output typed-plan-v2.xrayotp.inspection.json
```

The bridge is hardware-inert, refuses `rir-review-only`, exposes no signing or
execution command and never promotes offline authorization to execution
eligibility. The kernel can validate only the shared outer section/hash layout;
it does not parse or authorize v2 typed semantics. See
`docs/AUTHENTICATED_NATIVE_PLANS_V2.md` and
`docs/SEALED_CAPSULE_BRIDGE_V2.md` for the exact schemas and gates.

## Hardware-inert glitch campaign review

Review a reported Pico tuple's **nominal command schedule** without touching
a controller or GPU:

```sh
python3 -B tools/170hx_glitch_campaign.py pico-timing-review \
  --pulses 1 --t-dip-us 50 --delay-us 117 --pw-us 196 \
  --v-dip-mv 355 --output single-pulse-timing-review.json
```

For the pinned firmware, the dip `VOUT_COMMAND` is scheduled at −67 µs and
the restore command at +129 µs relative to requested `PEX_RST` release.
Requested 355 mV becomes VID57, nominally 356.25 mV. The report remains
incomplete because the copied claim lacks the restore voltage, exact card,
other Pico shot and hand-back fields, firmware/VRM bindings and measured
edges. `pico-timing-review` emits no Pico
command; its `delay_us` is the Pico rail-response lead and must not be copied
into the generic campaign's `delay_ns` axis. For more than one pulse, supply
`--gap-us` to review later command starts. See the [evidence note](R&D/research-evidence/single-pulse-six-die-report-2026-12-29.md).

Compile or simulate a fully bound campaign without opening any hardware
transport:

```sh
python3 tools/170hx_glitch_campaign.py inspect campaign.json \
  --output "$XRAY_OUT/glitch-campaign-inspection.json"

python3 tools/170hx_glitch_campaign.py plan campaign.json \
  --output "$XRAY_OUT/glitch-campaign-points.json"

python3 tools/170hx_glitch_campaign.py simulate campaign.json \
  --samples observations.jsonl \
  --telemetry "$XRAY_OUT/glitch-telemetry.jsonl" \
  --output "$XRAY_OUT/glitch-result.json"

# Hardware-inert DSOV qualification fixtures and retained-artifact evaluation.
python3 tools/170hx_glitch_campaign.py dsov-simulate campaign.json \
  --fault none --output "$XRAY_OUT/dsov-simulation.json"
jq '.artifact' "$XRAY_OUT/dsov-simulation.json" \
  > "$XRAY_OUT/dsov-artifact.json"
python3 tools/170hx_glitch_campaign.py dsov-evaluate \
  campaign.json "$XRAY_OUT/dsov-artifact.json" \
  --output "$XRAY_OUT/dsov-evaluation.json"

python3 tools/170hx_glitch_campaign.py adapter-schema \
  --output "$XRAY_OUT/glitch-adapter-schema.json"
python3 tools/170hx_glitch_campaign.py adapter-inspect \
  campaign.json adapter-profile.json \
  --output "$XRAY_OUT/glitch-adapter-inspection.json"
python3 tools/170hx_glitch_campaign.py adapter-compile \
  campaign.json adapter-profile.json \
  --output "$XRAY_OUT/glitch-adapter-frames.json"
python3 tools/170hx_glitch_campaign.py adapter-loopback \
  campaign.json adapter-profile.json \
  --outcome ordinary --outcome goldilocks \
  --output "$XRAY_OUT/glitch-adapter-loopback.json"
jq '.transcript' "$XRAY_OUT/glitch-adapter-loopback.json" \
  > "$XRAY_OUT/glitch-adapter-transcript.json"
python3 tools/170hx_glitch_campaign.py adapter-replay \
  campaign.json adapter-profile.json \
  "$XRAY_OUT/glitch-adapter-transcript.json" \
  --output "$XRAY_OUT/glitch-adapter-replay.json"
```

The adapter profile must exactly repeat the campaign adapter object and the
five board/VRM/waveform/classifier/reset binding digests, bind one allowlisted
protocol family/version and its native size limits, declare typed ADC/reset
telemetry requirements and a nonce-seed digest, and set execution to
`compile-replay` with `hardware_transport=absent`. See
`docs/GLITCH_BENCH.md` for the compatibility matrix and schema details.

For retained attempt logs that include a card ID, boot ID, one-based shot
number, conditioning/probe role, settings ID, and outcome, run the separate
first-shot audit. It flags missing or uncounted first shots and conditioning
bias. Its success-rate field is deliberately null even when the caller says
all attempts were captured:

```sh
python3 "$XRAY" first-shot-audit --input attempts.jsonl \
  --capture-scope complete-attempts > "$XRAY_OUT/first-shot-audit.json"
```

See [the record schema and limitations](docs/FIRST_SHOT_AUDIT.md). A list of
successful settings alone cannot establish a hit rate.

Already-retained public output can be normalized without opening an adapter:

```sh
python3 tools/170hx_glitch_campaign.py parse-native \
  --format portz3r0 retained-pico-output.txt \
  --output "$XRAY_OUT/retained-pico-observation.json"
python3 tools/170hx_glitch_campaign.py parse-native \
  --format rp2040-wire3 retained-wire3-reply.jsonl \
  --output "$XRAY_OUT/retained-wire3-observation.json"
python3 tools/170hx_glitch_campaign.py parse-native \
  --format esp32-0.5.11 retained-esp32-output.txt \
  --output "$XRAY_OUT/retained-esp32-observation.json"

# Check a retained public-format response against its exact reply bytes and
# normalized ADC derivative. This makes no hardware call and grants no
# physical or write authority. The loopback format has no physical parser.
python3 -B tools/verify_glitch_raw.py \
  --campaign campaign.json \
  --profile adapter-profile.json \
  --response retained-response.json \
  --raw-reply retained-pico-output.txt \
  --adc-csv normalized-adc.csv
```

For `portz3r0`, this read-only command accepts the original two-line reply
and the December 6 timing build. The output names either
`portz3r0-glitch-done-vcurrent` or `portz3r0-timing1-line-v1`. A timing-build
observation needs an adapter profile with
`protocol.family=portz3r0-timing1-observation-v1` and
`protocol.version=lab-psr1-timing1` for bound replay. Its timestamps measure
software calls, not the physical NVVDD or reset edges. Truncated, reordered
or duplicate timing lines are refused.

The December 30 console 2.0 audit adds **library-level offline** review of
native shot ACK and failed timing steps, near-zero debug-rail readings,
`0xfffffefe` near-miss sentinel, per-boot shot ledger and exact-serial winner
history. `xray_glitch_adapters.review_portz3r0_shot`,
`review_portz3r0_boot_ledger` and `review_portz3r0_goldilocks_history`
return diagnostic records; the short single-pulse shape is an unbound
hypothesis, not a live command or default campaign. The console ACK confirms
only a reported controller reply, not the physical NVVDD trough. The
[glitch audit](R&D/research-evidence/console-glitch-v2-audit-2026-12-30.md)
records the source's serial/boot and cooldown gaps.

There is no live pulse or adapter transport command. Every mandatory stop is
replay-checked, malformed or out-of-order input fails closed, and a Goldilocks
classification never changes `eligible_to_burn` or `execution_authorized` from
false. The hash chain is an integrity/replay binding, not a signature or a
global freshness ledger.

Evaluate a reviewed feature-evidence bundle with the same stage engine used by
the planner model:

```sh
python3 tools/170hx_feature_evidence.py catalog \
  --output "$XRAY_OUT/feature-catalog.json"
python3 tools/170hx_feature_evidence.py evaluate evidence-bundle.json \
  --output "$XRAY_OUT/feature-evaluation.json"
```

This classifies evidence only; it does not create a plan or execution authority.

The ordinary `plan` command, every full-dump planning layer, and the candidate
planner also emit the same 22-feature matrix through
`xray_feature_frontend.py`. Full-dump and full-report recompute those matrices
instead of trusting serialized maximum-stage labels. In the generated Markdown
report, inspect **Feature evidence-stage gate** for the plannable,
execution-eligible, physically-validated, and per-route lists. Empty or unknown
evidence stays explicit; a profile name or direct register observation cannot
promote a feature.
For a route, inspect `route_evaluation.passed` and `component_blockers` as well:
an absent referenced profile blocks that route even if other profiles happen
to cover its feature-stage floors.
Historical candidate documents without a feature-stage contract still need
exactly the two named route objects and a unique, nonempty profile-object
inventory; malformed entries cause a report error.
An explicitly present malformed feature-stage contract also causes a report
error; it cannot be treated as an older no-contract document.

Track an authorized external campaign across cold rebase boundaries without
ever overwriting an old state file:

For an 80-GiB conversion, `target.json` must use the v2 target schema and bind
the exact external artifact identity:

```json
{
  "schema": "170hx-xray-epoch-target-v2",
  "domain_bdf": "0000:01:00.0",
  "physical_path": "<stable-physical-path>",
  "board_id": "<board-id>",
  "board_revision": "<board-revision>",
  "serial": "<serial>",
  "initial_device": "0x20c2",
  "expected_final_device": "0x20b5",
  "target_hbm_gib": 80,
  "capacity_projection_sha256": "<reviewed-candidate-projection-sha256>",
  "source_vbios_sha256": "<64-lowercase-hex>",
  "target_vbios_filename": "A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom",
  "target_vbios_sha256": "4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c",
  "target_vbios_size_bytes": 1048576
}
```

The tracker rejects this reviewed 80-GiB identity when `target_hbm_gib` is 64
or 96. A different capacity requires a different basename, digest and size
whose compatibility is established independently. Signature and hash validity
still do not authorize a flash. This v2 binding deliberately invalidates old
v1 route-state, plan-request and receipt artifacts rather than silently
reinterpreting their signed contents. The tracker binds the externally reviewed
capacity-projection digest but does not recompute topology; `target_hbm_gib`
must match that independently verified candidate artifact.

```sh
python3 tools/170hx_epoch_route.py init \
  --route convert-a100-20b5 --campaign-id campaign-001 \
  --target target.json --recovery external-spi-recovery.json \
  --baseline-capture baseline.signed.json \
  --trust-keyset epoch-trust.json \
  --trusted-keyset-sha256 <independent-pin> \
  --output epoch-000.state.json

python3 tools/170hx_epoch_route.py next-plan-request \
  --state epoch-000.state.json --output epoch-000.plan-request.json

python3 tools/170hx_epoch_route.py advance \
  --state epoch-000.state.json \
  --receipt epoch-000.receipt.signed.json \
  --capture epoch-000.post-cold.signed.json \
  --trust-keyset epoch-trust.json \
  --trusted-keyset-sha256 <independent-pin> \
  --output epoch-001.state.json
```

An accepted capture rebases the physical state but leaves
`validation_pending=true`; `next-plan-request` is refused at this point. After
building and verifying the exact epoch evidence package, close that gate:

```sh
python3 tools/170hx_epoch_route.py accept-validation \
  --state epoch-001.state.json \
  --manifest epoch-000.validation.json \
  --evidence-root /absolute/path/to/epoch-000-evidence \
  --report epoch-000.validation-report.json \
  --output epoch-001.validated.state.json
```

Only the validated state can emit a later planning request, and it still never
marks that epoch execution-eligible. Full signing, evidence and recovery
requirements are in `docs/MULTI_EPOCH_ROUTES.md`.

If its exact baseline becomes stale before the next request, get a newly
signed, unchanged live `baseline-refresh` capture bound to the SHA-256 of
`epoch-001.validated.state.json`. Its signed payload must also carry
`refresh_origin_capture_sha256`, the original stage-capture digest from the
current baseline. Then rebase without advancing an epoch:

```sh
python3 tools/170hx_epoch_route.py refresh-baseline \
  --state epoch-001.validated.state.json \
  --capture epoch-001.refresh.signed.json \
  --trust-keyset epoch-trust.json \
  --trusted-keyset-sha256 <independent-pin> \
  --output epoch-001.refreshed.state.json

python3 tools/170hx_epoch_route.py next-plan-request \
  --state epoch-001.refreshed.state.json \
  --output epoch-001.plan-request.json
```

This command checks signatures and unchanged MAIN/RIR, identity, VBIOS,
boot and power-cycle IDs. It neither touches hardware nor makes any stage
execution-eligible. Keep the prior state file as immutable evidence.

Verify the complete post-epoch evidence package before reviewing a later
epoch:

```sh
python3 tools/170hx_validate_epoch.py schema \
  --output "$XRAY_OUT/epoch-validation-schema.json"
python3 tools/170hx_validate_epoch.py canonicalize validation-draft.json \
  --output "$XRAY_OUT/epoch-validation.json"
python3 tools/170hx_validate_epoch.py verify \
  "$XRAY_OUT/epoch-validation.json" \
  --evidence-root /absolute/path/to/closed-evidence-root \
  --output "$XRAY_OUT/epoch-validation-report.json"
```

`PASS` means all required test declarations and bytes close consistently. It
does not set `physically_validated` or authorize the next irreversible epoch.
The current validator emits manifest/report v2 and requires canonical sampled
power JSONL for each collected test; run `schema` for its exact keys and
timing rule. A v1 opaque-trace manifest can still be inspected and rehashed,
but it cannot return a complete functional result.

## Typed storage-plane offline planning

The storage-plane module is a Python API, not a live command. It opens no
device and every returned artifact keeps `authority=false` and
`execution_eligible=false`.

Plan a suffix-preserving, named SS0/SS1 IFF prefix from an exact complete image:

```python
import xray_storage_planes as xsp

descriptor = xsp.IFFDescriptor(
    fuseless_start=S,
    fuseless_end=E,
    active_start=physical_iff_start,
    active_last=final_active_command_row,
    live_start=live_iff_start,
    live_last=live_iff_last,
    image_sha256=xsp.words_sha256(main_words),
    suffix_sha256=xsp.words_sha256(main_words[physical_iff_start:E + 1]),
    source="capture-id-and-provenance",
)
result = xsp.plan_iff_prefix(
    main_words,
    descriptor,
    [
        xsp.IFFWriteDwordIntent(
            "FEAT_OVR_SM_SPD", 0x88888888, "ss0"
        ),
        xsp.IFFWriteDwordIntent(
            "FEAT_OVR_SM_SPD_1", 0x00000008, "ss1"
        ),
    ],
    xsp.IFFReservePolicy(
        ff_future_rows=4, correction_rows=4, recovery_rows=4
    ),
)
```

The planner refuses a pending physical/live IFF epoch, any nonblank prefix
destination, a later command that defeats the requested state, or a reserve
shortage. `plan_iff_replacement` is intentionally narrower: it initializes
only an empty physical IFF stream and cannot replace factory commands or touch
existing FF rows.

Conventional fields use named primary or neutral adjacent roles. “Adjacent”
records the coordinate without asserting an unproven undo polarity:

```python
result = xsp.plan_fpf_actions(
    conventional_words,
    [xsp.FPFAction("OPT_ECC_EN", "assert-primary", "ecc-primary")],
    rir_words,
)
```

The SW-IFF transcript binds the actual rows, not only a claimed digest:

```python
sandbox = xsp.SWIFFSandbox(xsp.SWIFFBounds(S, E, "capture-id"))
sandbox.save(saved_interval_words, saved_snapshot)
compiled = sandbox.apply(typed_intents)
checked = sandbox.readback(independent_readback_words, readback_snapshot)
restored = sandbox.restore(independent_restored_words, restore_snapshot)
```

Save, readback, and restore require three distinct observation IDs. Any
mismatch poisons the transcript. See `docs/TYPED_STORAGE_PLANES.md` for exact
digest scope, field policies and all deliberate refusals.

For a canonical artifact that additionally binds complete MAIN/RIR save and
restore images, exact card/capture/tool hashes, deterministic fault boundaries
and full replay, use the dedicated offline wrapper:

```sh
python3 tools/170hx_sw_iff_sandbox.py compile \
  --request swiff-request.json \
  --output swiff-transcript.json

python3 tools/170hx_sw_iff_sandbox.py compile \
  --request swiff-request.json \
  --fault-at during-restore \
  --output swiff-during-restore.json

python3 tools/170hx_sw_iff_sandbox.py replay \
  --transcript swiff-transcript.json \
  --output swiff-replay.json
```

These commands are software-only. `apply-model` compiles an expectation; it
does not write a register, stage SW-IFF on a card, alter a driver, glitch, or
burn a fuse. See `docs/SW_IFF_SANDBOX.md` for the exact canonical request
shape, all fault dispositions, and physical non-claims.

Review a fixed eight-register HBM pair hypothesis and supplied post-FLR/cold
observations separately from the permanent IFF target policy:

```sh
python3 "$XRAY" sw-iff-hbm-review \
  --request hbm-swiff-review-request.json \
  --output "$XRAY_OUT/hbm-swiff-review.json"
```

The reviewer checks full MAIN/RIR and stock IFF input, paired FBP/companion
masks, a bounded preview, and submitted observation consistency. It cannot
apply SW-IFF or establish that a defective bank is healthy. See
[the HBM review schema](docs/SW_IFF_HBM_REVIEW.md).

Validate the structure and byte closure of future physical evidence without
accessing hardware:

```sh
python3 tools/170hx_physical_evidence.py schema \
  --output "$XRAY_OUT/physical-evidence-schema.json"
python3 tools/170hx_physical_evidence.py template \
  --campaign-type held-2080 \
  --output "$XRAY_OUT/held-2080-template.json"
python3 tools/170hx_physical_evidence.py template \
  --campaign-type swiff-volatile-ab \
  --output "$XRAY_OUT/swiff-volatile-ab-template.json"
python3 tools/170hx_physical_evidence.py inspect manifest.json \
  --output "$XRAY_OUT/physical-evidence-inspection.json"
python3 tools/170hx_physical_evidence.py verify manifest.json \
  --evidence-root evidence-files \
  --output "$XRAY_OUT/physical-evidence-verification.json"
```

`REVIEW_READY` means only that canonical declarations and exact retained bytes
close. The verifier never authenticates the actors, establishes laboratory
truth, promotes a plan, or grants execution/physical-validation authority. See
`docs/PHYSICAL_EVIDENCE_PROGRAM.md` and the ordered
`docs/PRE_GLITCH_RESEARCH_SEQUENCE.md`.
For `swiff-volatile-ab`, retain apply and restore commands, the complete
save/apply/restore command transcript, and a transition log when FLR or driver
rebind is claimed. The verifier checks declared ordering and file hashes; it
does not parse or authenticate those command contents.

For a normalized `swiff-volatile-ab` package, check the retained complete
images, typed SS0/SS1 hypothesis and command events against the offline model:

```sh
python3 tools/170hx_sw_iff_ab_semantics.py \
  --manifest volatile-ab-manifest.json \
  --evidence-root volatile-ab-files \
  --output volatile-ab-semantic-report.json
```

`OFFLINE_SEMANTIC_MATCH` establishes submitted-byte consistency only. The
verifier cannot authenticate source provenance, rail behavior, a workload's
effect or physical restoration. See [the SW-IFF A/B schema](docs/SW_IFF_AB_SEMANTICS.md).

## Offline cold-intent v3 preparation

The v3 CLI prepares and checks a cold-baseline intent before a later held
capture exists. It accepts no private key and opens no GPU or controller:

```sh
python3 tools/170hx_cold_intent_v3.py build \
  --input cold-intent-draft.json --output cold-intent-v3.json
python3 tools/170hx_cold_intent_v3.py inspect \
  --intent cold-intent-v3.json --output cold-intent-inspection.json
python3 tools/170hx_cold_intent_v3.py request-approval \
  --intent cold-intent-v3.json --role author \
  --principal-id AUTHOR_ID --key-id AUTHOR_KEY_ID \
  --signed-at-utc 2026-12-10T12:00:00+00:00 \
  --approval-expires-utc 2026-12-11T12:00:00+00:00 \
  --review-evidence reviewed-notes.txt --output author-statement.json
python3 tools/170hx_cold_intent_v3.py emit-signing-preimage \
  --statement author-statement.json --output author-preimage.bin
```

An independent reviewer creates a second statement using
`--role independent-reviewer`, and both preimages must be signed outside the
GPU/glitch host. See [the v3 contract](docs/COLD_INTENT_RUNTIME_ATTESTATION_V3.md)
for `assemble-approval`, `verify` and `bind-held` examples. A successful
offline check cannot authorize OTP; cold-capture bytes and waveform source
provenance remain unverified by this CLI.

## Offline XRAYCIB1 binary cold-intent review

The bounded binary candidate carries every field of an accepted v3 intent,
including complete image bindings and one typed FF/FPF/IFF transaction. It has
a distinct detached-signature domain. These commands do not access hardware:

```sh
python3 tools/170hx_binary_cold_intent.py encode \
  cold-intent-v3.json cold-intent.xraycib1
python3 tools/170hx_binary_cold_intent.py inspect \
  cold-intent.xraycib1
python3 tools/170hx_binary_cold_intent.py verify \
  cold-intent.xraycib1 \
  --approval author-binary-approval.json \
  --approval reviewer-binary-approval.json \
  --root trust-root.json --keyset trust-keyset.json \
  --trusted-root-sha256 PINNED_ROOT_SHA256 \
  --minimum-seen-epoch TRUST_EPOCH_FLOOR \
  --now-utc 2026-12-10T12:00:00+00:00
```

The author and reviewer must sign the binary-domain statement separately;
earlier v3 JSON signatures cannot be reused. The caller supplies the root
pin, time and epoch floor, so even a successful offline verification is not a
kernel eligibility verdict. See the [binary contract](docs/BINARY_COLD_INTENT_V1.md).
The C parser, unlinked from OTP, can check the five typed FF/FPF/IFF
storage-result digests against bounded MAIN-image replay in host tests. It
also has a standing hardware-inert 4,735-case outer-v3 differential across
all five typed kinds against Python, 90 boundary/grammar cases and a separate
700-case chronology sweep, all with zero acceptance mismatches. Its 1,134-case
timestamp grammar sweep now has 486 accept-both, 648 reject-both and zero
mismatches on real Python 3.9 and 3.15 runtimes:
`python3 -B -m unittest -q tests.test_cib1_outer_adversarial tests.test_cib1_outer_pairwise tests.test_cib1_c_parser tests.test_cib1_chronology_sweep tests.test_cib1_timestamp_parser tests.test_timestamp_cross_version`.
The additional pairwise regression closes 75 false C accepts for MAIN/RIR
encoding or word count and agrees on 100 coupled cases. Its accepted cases
also match fresh native Python encoder output.
That finite corpus does not validate all v3 proof, identity, timestamp or
policy semantics. A separate host-only C model tests exact detached two-role
approval binding with `python3 -B -m unittest -q tests.test_cib1_trust_binding`;
its trust facts are caller supplied, and neither model consumes approvals in
the kernel path. Their result flags must not be read as execution permission.
A separate, host-only root/keyset parser can be regression-tested with
`python3 -B -m unittest -q tests.test_cib1_trust_docs`. Its host-only
composition with the CIB1 parser and detached approvals is tested with
`python3 -B -m unittest -q tests.test_cib1_host_admission`. The composition
accepts a narrow canonical subset under a caller-supplied root pin, clock,
epoch floor and cryptographic callbacks. It is not linked to the OTP module.
A successful host parse is not a trusted kernel decision.
For a separate five-kind ASan/UBSan run with local OpenSSL development
headers, use `python3 -B tests/run_cib1_host_admission_sanitizers.py`.

## Offline operational console and headless API

Initialize a private, hardware-inert state root and inspect its exact
capabilities:

```sh
python3 tools/170hx_xray_console.py init \
  --state-root "$XRAY_OUT/offline-console"
python3 tools/170hx_xray_console.py capabilities
python3 tools/170hx_xray_console.py status \
  --state-root "$XRAY_OUT/offline-console"

python3 tools/170hx_xray_console.py artifact-admit \
  --state-root "$XRAY_OUT/offline-console" \
  --admission-id plan-review-001 --kind candidate-plan \
  --source "$XRAY_OUT/candidate-plan.json"
python3 tools/170hx_xray_console.py artifact-admit \
  --state-root "$XRAY_OUT/offline-console" \
  --admission-id report-review-001 --kind full-report \
  --source "$XRAY_OUT/170HX-XRAY_REPORT_OUTPUT"
python3 tools/170hx_xray_console.py artifact-list \
  --state-root "$XRAY_OUT/offline-console"
```

Start the authenticated IPv4-loopback service only after reading its token and
path model:

```sh
python3 tools/170hx_xray_console.py serve \
  --state-root "$XRAY_OUT/offline-console" \
  --host 127.0.0.1 --port 8765
```

For an explicitly enabled, read-only HBM owner check, start a separate local
session with:

```sh
python3 tools/170hx_xray_console.py serve \
  --state-root "$XRAY_OUT/offline-console" \
  --host 127.0.0.1 --port 8765 --enable-hbm-preflight
```

Open `http://127.0.0.1:8765/`, connect with the state root's private
`api-token`, enter a full PCI BDF and requested byte count, then select
**Check owners**. The authenticated and CSRF-protected
`POST /api/v1/hbm/preflight` endpoint performs only `sysfs` and `nvidia-smi`
PCI, power and owner queries. `PREFLIGHT_CLEAR` means no other compute PID was
visible in that single observation. It does not check CUDA free memory,
reserve headroom or workload eligibility, and it creates no CUDA context.
The normal `serve` command keeps this endpoint disabled.

The API can record immutable-through-the-API history, inventory operator-
supplied `.rom` backups, emit stop-first recovery guidance, expose a read-only
admission index, and create a manifest-closed support ZIP. The local CLI can
admit already-generated candidate plans and content-closed full reports; this
does not validate their semantics, authorize them, or prove physical truth.
It cannot run the planner or full report, bind a
driver, control rails, flash firmware/VBIOS, pulse a glitch adapter, write
MMIO, or execute OTP. Apart from the explicitly enabled query above, all
hardware workflows are `manual-only` or `not-supported`, never silently
completed. Complete CLI/API examples and the
security boundary are in `docs/OPERATIONAL_UX.md`.

## Experimental Level 6 review and preflight

The following does not program OTP. It creates a human review receipt, verifies
it, and runs the manifest-bound live preflight only:

```sh
python3 tools/170hx_vfi_append_manifest.py review \
  --manifest "$XRAY_OUT/manifest.json" \
  --output "$XRAY_OUT/review-receipt.json"

python3 tools/170hx_vfi_append_manifest.py verify-receipt \
  --manifest "$XRAY_OUT/manifest.json" \
  --receipt "$XRAY_OUT/review-receipt.json"

python3 "$XRAY" full-write "$XRAY_OUT/manifest.json" \
  --access otp-write --backend ga100-vfi-ff-append-v1 \
  --bdf "$XRAY_BDF" --profile xray-common-permanent-topology \
  --receipt "$XRAY_OUT/review-receipt.json" \
  --journal "$XRAY_OUT/0000-01-00-0.preflight.journal" \
  --live-preflight --output "$XRAY_OUT/preflight.json"
```

Actual `--execute` is irreversible and intentionally not presented as a tested
release command. It additionally requires an explicit write strategy, fresh
native DSOV=0 held-state capture, controlling TTY acknowledgements, the canonical
sysfs root, electrical qualification, a recovery path and a separately reviewed
cold-validation plan. A parser pass, favorable glitch classifier, prompt or
protected initial state is not authorization.

If an authorized attempt later fails, loses transport or leaves a journal
without a terminal record, treat its physical row state as unknown. Keep the
card powered when electrically safe, preserve the journal, stop controller
access and seek independent review before a controlled cold cycle. The CLI
refuses any automatic retry; `python3 tools/170hx_xray_console.py recovery
--scenario ambiguous-pulse --campaign-id <session>` provides
offline guidance, not a row-state diagnosis or a power-control command.

The v3 runtime accepts only a helper-certified capture whose two MAIN and two
RIR passes were serialized inside one helper ioctl transaction; this is not a
hardware-atomic snapshot and the certificate must explicitly say
`hardware_atomic_snapshot=false`. After the fuse plane is armed, both complete
512-row passes must equal the held-state image exactly, including the prefix,
IFF header/payload and tail. The current live transport uses userspace
`resource0` mmap and therefore cannot atomically exclude a concurrent PCI
bind/remove; its sentinel, inode and immediate re-attestation narrow but do not
close that TOCTOU. The `inert-then-arm-experimental-trace-only` strategy is an
offline two-pulse transaction trace only: it is absent from executable strategy
choices and cannot authorize a live run.

After a separately authorized physical power cycle, cold verification is
offline with respect to programming but consumes new native evidence:

```sh
python3 tools/170hx_vfi_append_manifest.py cold-verify \
  --manifest "$XRAY_OUT/manifest.json" \
  --journal "$XRAY_OUT/0000-01-00-0.execution.journal" \
  --post-cold-capture /absolute/path/to/post-cold-native-level3.json \
  --power-attestation /absolute/path/to/power-cycle-attestation.json \
  --output "$XRAY_OUT/0000-01-00-0.execution.journal.cold.json"
```

## Maintaining the generated unlock-plan contract

`UNLOCK_PLAN.md` contains generated code/catalog sections. After an intentional
planner/catalog change, regenerate those sections, review the complete diff,
then require the check mode to pass before release:

```sh
python3 tools/update_unlock_plan_contract.py
git diff -- UNLOCK_PLAN.md
python3 tools/update_unlock_plan_contract.py --check
```

Regeneration updates documentation only; it does not validate a physical
coordinate, sign a plan, authorize execution or regenerate release hashes.

## Console 2.1.1 controller access and review tools

These commands are independent of normal `capture`, `full-report` and `plan`.
They are not called automatically by those modes. On a Linux maintenance host,
the first controller command reads allowlisted registers only:

```sh
python3 tools/170hx_controller_access.py --bdf 0000:01:00.0
```

After unloading the NVIDIA driver for that exact card, an operator may load
the XRAY helper with `allow_ctrl_access=1` and explicitly request a volatile
mask/address-latch probe. This command has **not** been run on a physical card
in 4.10.0; it requires a terminal and a new secure receipt path:

```sh
python3 tools/170hx_controller_access.py --bdf 0000:01:00.0 \
  --open --expected-mask 0xfffffffe \
  --output /secure/card-01-ctrl-access.json
```

The tool writes `/secure/card-01-ctrl-access.json.journal.jsonl` with intent
before the ioctl. It may make one volatile `CTRL_PLM` store and two
`FUSEADDR` stores, but no fuse-controller command. Check `mask_fully_open`
and `access_probe_succeeded` separately. A partial mask with a verified
address latch is not permission to burn. See
[the controller-access boundary](docs/CTRL_ACCESS_2_1_1.md).

For a complete existing MAIN capture, decode the startup/tail count, P2P
record state and conditional SM topology without a live write:

```sh
python3 xray_console_observation.py --input capture.json \
  --output console-observation.json
```

The optional temperature decoder accepts separately acquired stateful
maintenance latch samples. It never silently reads `FBPA+0x3cbc` during a
passive report. The format and provenance requirements are in
[the observation guide](docs/CONSOLE_2_1_1_READ_OBSERVATION.md).

For a volatile NVML core offset, inspect the exact-card command first:

```sh
python3 -B 170HX-XRAY.py live-maintenance -- core-power-apply --help
```

An explicit `--offset-mhz` now requires a loaded NVIDIA driver with a
well-formed version at least 615 before any NVML setter. This is a
conservative compatibility gate; it does not prove that the requested clock
is stable. Power and clock requests without an offset still use their live
NVML bounds. See the [core-offset gate](docs/CORE_POWER_DRIVER_GATE.md).

For a complete 24-partition HBM PLL observation, use the v2 schema in
[the PLL review guide](docs/CLOCK_PCIE_SOURCE_PLANS.md):

```sh
python3 xray_clock_pcie_review.py memory-pll \
  --input pll-24-partitions.json --output pll-review.json
```

Host bridge changes are a read-only proposal with a corrected SERR bit:

```sh
python3 xray_pcie_bridge_error_review.py capture --bdf 0000:01:00.0 \
  --out card-01-ancestor-config.json
python3 xray_pcie_bridge_error_review.py review \
  --snapshot card-01-ancestor-config.json --out card-01-bridge-review.json
```

To prepare **offline** ECC InfoROM reset images from a native IFR backup:

```sh
python3 xray_inforom_ecc_reset.py review --backup card-01-native.ifr \
  --identity-json card-01-identity.json --output card-01-ecc-review
python3 xray_inforom_ecc_reset.py verify-readback \
  --bundle card-01-ecc-review --stage 1 --readback supplied-stage1.ifr \
  --identity-json card-01-identity.json
```

The InfoROM module cannot flash; its `execute_live()` returns `EOPNOTSUPP`.
These examples are syntax-checked and unit-tested, while the live controller
probe, bridge capture on a target host, and InfoROM effect remain untested on
hardware. See [the InfoROM review](docs/INFOROM_ECC_RESET_REVIEW.md) and
[bridge review](docs/PCIE_BRIDGE_ERROR_MASK_REVIEW.md).

## Console 2.1.2 source changes

The [2 January reconciliation](docs/UPSTREAM_RECONCILIATION_2027-01-02.md)
records Console's new grouped burn receipts, 512-line fuse explanation file,
version/build banner, blacklist startup-image handling, P-state, lower-memory
clock path, and crash evidence. These are source behavior changes. A row
description is not a new fuse coordinate or proof of a working ECC, media,
NVLink or P2P feature. If an older scan lacks rows, a 512-line display can
still contain `not read` placeholders; preserve the raw MAIN/RIR capture.

XRAY's separate offline row explanation command labels each observed row and
the fields its FF payload may touch. Supply the **measured** FF start for that
specimen; `222` below is only an example. The optional baseline must be kept
as separate evidence, and row prose never replaces the physical scan:

```sh
python3 -B 170HX-XRAY.py console-rowinfo -- \
  --input /secure/after-capture.json --card-index 0 --ff-start 222 \
  --baseline /secure/before-capture.json --baseline-card-index 0 \
  --output /secure/new-card-01-rowinfo.json
```

The indexes select one card from each multi-card capture; claimed card
identities must agree. Direct single-card vectors need no index. Partial MAIN
input remains labelled partial. The command keeps NVJPG/OFA
candidate bits as an inseparable pair and records FF supersession by
`(chain, block)` while leaving any contradictory physical baseline visible.
See [row annotation limits](docs/CONSOLE_2_1_2_ROWINFO.md).

XRAY's kernel helper now checks ancestor PCIe link state from root toward the
card before endpoint PCI/BAR access. The bridge capture command above refuses
a **known down** link before reading endpoint config. A bridge without DLL
Link Active reporting remains **unknown**, and neither check guarantees the
link cannot drop afterward. The Console workaround additionally masks broad
error classes on shared ancestor bridges and still uses `0x0400` as SERR#,
although SERR# is `0x0100`. XRAY does not run that host bridge mutation. The
offline bridge review models the earlier narrow proposal only.

The `pstore` command above and `support-collect` record bounded saved-crash
metadata and hashes. The support ZIP does not export raw pstore messages by
default. Its `crash-pstore.json` can show that a source was absent, inaccessible
or truncated; absence of a readable file does not prove no crash happened.
Review the private ZIP before sharing it. Console's raw crash-message bundle,
normal-restart ECC instruction and live InfoROM flash progress do not change
XRAY's separate InfoROM execution gate or qualify ECC correction.

## Interpreting success

- `status: completed` means the named software component completed its defined
  scope; it is not a feature-unlock claim.
- `complete-with-explicit-skips` means every omission is recorded and no
  component failed.
- A candidate or manifest is non-authoritative even when verification passes.
- A physical defect mask is a ceiling, never proof that every unmarked unit is
  healthy.
- An A100 device ID/VBIOS does not by itself unlock SMs, HBM, NVLink, media,
  MIG or ECC.
- Preserve source bytes and hashes. Put new interpretations in derived files;
  never edit a raw capture to make tools agree.
