# 170HX-RAY usage-reference merge draft

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


> **Superseded merge draft.** Its resolved material is incorporated in the RAY
> 3.6.1 normal and sanitized READMEs.  Keep this file only as review history; do
> not use its pending-interface examples as the current CLI contract.  The live
> parser help, current README, and
> [`170hx-ray-3.6.1-validation-2026-11-23.md`](./170hx-ray-3.6.1-validation-2026-11-23.md)
> control.

Date audited: 2026-11-23  
Scope: normal and sanitized editions  
Source of truth for option spelling: the live `argparse` parsers in `170HX-RAY.py`, `tools/170hx_candidate_plan.py`, and `tools/170hx_vfi_append_manifest.py` at the time this draft was generated.

This is a merge draft, not a release claim. Re-run every `--help` command and the stale-text audit at the end after the OTP backend freeze. Options in the “pending interfaces” section must not be copied into a release README until their implementation and tests land.

## Fast orientation

Run commands from the workspace root. The normal and sanitized launchers use the same public CLI:

```sh
python3 170HX-RAY/170HX-RAY.py --help
python3 170HX-RAY-SANITIZED/170HX-RAY.py --help
```

For an ordinary evidence collection, the recommended progression is:

1. run offline self-tests and registry checks;
2. take a Level-1 passive capture;
3. take a Level-2 allowlisted BAR capture only if direct MMIO observation is acceptable;
4. schedule an exclusive maintenance window before Level 3;
5. package all retained data with `full-dump`;
6. verify the bundle before copying or interpreting it;
7. plan offline; and
8. treat every OTP command as a separate experimental lifecycle, never as the continuation of a read session.

No filename, option name, hash, prompt, or successful parser result proves that an OTP operation is electrically safe.

## Access levels

| Level | CLI name | What RAY requests | Device mutation boundary |
|---:|---|---|---|
| 1 | `passive` | sysfs/PCI metadata and optional query-only driver APIs | RAY issues no BAR MMIO; proprietary-driver side effects remain opaque |
| 2 | `bar-read` | fixed-allowlist `readl()` observations | no device-MMIO write from RAY; helper/runtime-PM software bookkeeping may occur |
| 3 | `semantic-read` | MAIN/RIR controller transactions | operational MMIO writes occur to perform semantic reads |
| 4 | `plan` | offline decode and planning | no live device access |
| 5 | `volatile-write` | policy name and legacy dry-run surface | no general volatile executor in the observation helper |
| 6 | `otp-write` | sealed experimental VFI append lifecycle | irreversible; requires the distinct v2 manifest, review receipt, live gates, journal, and operator confirmations |

Compatibility aliases are `read-write` for `volatile-write` and `full-write` for `otp-write`. An alias grants no extra capability.

## Preflight and offline validation

Run the built-in test and inventory commands before live work:

```sh
python3 170HX-RAY/170HX-RAY.py self-test \
  --output ray-self-test.json

python3 170HX-RAY/170HX-RAY.py helper-info \
  --controller-helper /dev/170hx_ray \
  --gpcprobe /dev/gpcprobe \
  --output ray-helper-info.json

python3 170HX-RAY/170HX-RAY.py registry-audit \
  --kernel-source 170HX-RAY/kernel/170hx_ray.c \
  --output ray-registry-audit.json

python3 170HX-RAY/170HX-RAY.py schema \
  --output ray-schema.json

python3 170HX-RAY/170HX-RAY.py dump-formats \
  --output ray-dump-formats.json

python3 -m unittest discover -s 170HX-RAY/tests -v
python3 -m unittest discover -s 170HX-RAY-SANITIZED/tests -v
```

An optional compatible direct register header may be compared without expanding the live allowlist:

```sh
python3 170HX-RAY/170HX-RAY.py registry-audit \
  --kernel-source 170HX-RAY/kernel/170hx_ray.c \
  --header /absolute/path/to/private register/source definition (location withheld) \
  --output ray-registry-with-header.json

python3 170HX-RAY/170HX-RAY.py schema \
  --header /absolute/path/to/private register/source definition (location withheld) \
  --output ray-schema-with-header.json
```

## Capture command reference

The command is `capture`; `live` remains an alias. Important selectors are repeatable `--bdf` and `--device`, `--backend`, `--passes`, `--register-profile`, query controls, and explicit FF/IFF-bound provenance.

### Level 1: narrowest passive capture

This form avoids direct BAR access and disables NVML/`nvidia-smi` queries:

```sh
python3 170HX-RAY/170HX-RAY.py capture \
  --access passive \
  --backend metadata \
  --no-driver-queries \
  --output ray-passive.json
```

To permit query-only driver telemetry, omit `--no-driver-queries`. To bind a particular target:

```sh
python3 170HX-RAY/170HX-RAY.py capture \
  --access passive \
  --backend metadata \
  --bdf 0000:01:00.0 \
  --device 0x20c2 \
  --output ray-passive-01.json
```

### Level 2: fixed-allowlist BAR observation

```sh
sudo python3 170HX-RAY/170HX-RAY.py capture \
  --access bar-read \
  --backend ray-helper \
  --controller-helper /dev/170hx_ray \
  --bdf 0000:01:00.0 \
  --passes 3 \
  --register-profile all-safe \
  --no-driver-queries \
  --output ray-bar-01.json
```

Profiles are cumulative policy selections: `core`, `fuse-reference`, `shadow-full`, `hbm-static`, `hbm-i1500-latches`, and `all-safe`. Stateful data-advance ports are not ordinary profile members.

The legacy helper backend remains selectable for its supported read surface:

```sh
sudo python3 170HX-RAY/170HX-RAY.py capture \
  --access bar-read \
  --backend gpcprobe \
  --gpcprobe /dev/gpcprobe \
  --bdf 0000:01:00.0 \
  --no-driver-queries \
  --output ray-gpcprobe-01.json
```

### Level 3: atomic MAIN/RIR transaction

Only use this on one exclusively owned, driver-unbound card in a maintenance window. The helper must already be built and loaded under the reviewed module parameters.

```sh
ray_target_bdf=0000:01:00.0

sudo python3 170HX-RAY/170HX-RAY.py capture \
  --access semantic-read \
  --backend ray-helper \
  --controller-helper /dev/170hx_ray \
  --bdf "$ray_target_bdf" \
  --passes 3 \
  --register-profile all-safe \
  --no-driver-queries \
  --fuseless-start START \
  --fuseless-end END \
  --bounds-provenance 'exact evidence for START and END' \
  --output "ray-level3-${ray_target_bdf}.json"
```

`START` and `END` are mandatory placeholders in this example, not recommended values. Omit the two bound options if no defensible descriptor is available; capture remains useful without an immediate FF/IFF decode.

For multiple explicit targets, `--all-targets` acknowledges a sequential attempt; it does not make parallel or busy-card access safe:

```sh
sudo python3 170HX-RAY/170HX-RAY.py capture \
  --access semantic-read \
  --backend ray-helper \
  --controller-helper /dev/170hx_ray \
  --bdf 0000:01:00.0 \
  --bdf 0000:41:00.0 \
  --bdf 0000:82:00.0 \
  --bdf 0000:c1:00.0 \
  --all-targets \
  --passes 3 \
  --no-driver-queries \
  --output ray-level3-four.json
```

If any workload is active, declare it. Controller work then downgrades or refuses:

```sh
python3 170HX-RAY/170HX-RAY.py capture \
  --access semantic-read \
  --owner-busy \
  --backend ray-helper \
  --controller-helper /dev/170hx_ray \
  --bdf 0000:01:00.0 \
  --output ray-owner-busy.json
```

`--allow-bound-controller` is a separately gated high-risk path. It requires a helper loaded with the corresponding module gate and still does not provide mutual exclusion with RM/GSP. Do not use it merely to turn a refusal into a pass.

## Full-dump mode

`full-dump` creates a new private directory, captures or imports evidence, exports every applicable format, runs all four non-executable planning models, and seals the file set with `index.json` and `SHA256SUMS`. The output directory must not exist.

### Offline full dump from one capture

```sh
python3 170HX-RAY/170HX-RAY.py full-dump ray-bundle-001 \
  --no-live-capture \
  --source retained-level3.json \
  --row-view locked_controller \
  --provenance 'collector, card identity, date, and source hash'
```

### Offline full dump from four captures

```sh
python3 170HX-RAY/170HX-RAY.py full-dump ray-bundle-four \
  --no-live-capture \
  --source card-01.json \
  --source card-41.json \
  --source card-82.json \
  --source card-c1.json \
  --row-view locked_controller
```

### Full dump from raw MAIN and RIR binaries

```sh
python3 170HX-RAY/170HX-RAY.py full-dump ray-bundle-raw \
  --no-live-capture \
  --source main-u32le.bin \
  --input-format raw-u32le \
  --rir-input rir-u32le.bin \
  --rir-input-format raw-u32le \
  --row-view unknown \
  --provenance 'raw collector and SHA-256 retained separately'
```

### Every supported output, including gated projections

The safe/default bundle attempts portable RAY JSON, indexed text, raw u32le when complete, `ga100-fuse-re` JSON, and Danylo JSONL when compatible. Actionable/burner-shaped projections require an explicit serialization-only acknowledgement and defensible bounds:

```sh
python3 170HX-RAY/170HX-RAY.py full-dump ray-bundle-all-formats \
  --no-live-capture \
  --source retained-level3.json \
  --include-unsafe-projections \
  --fuseless-start START \
  --fuseless-end END \
  --bounds-provenance 'exact source/date/reason for these bounds' \
  --row-view locked_controller
```

Expected compatible products include:

- portable `ray.json`;
- `indexed.txt`;
- `raw-u32le.bin`;
- `ffcalc.json` when explicitly permitted and sufficiently complete;
- `xpatrik.json` when explicitly permitted and sufficiently complete;
- `ga100-fuse-re.json` for complete MAIN;
- `dstoro-projection.json` when explicitly permitted and MAIN/RIR are complete;
- `dstoro.jsonl` for complete MAIN;
- RIR all-pass JSON, per-pass JSON, JSONL, indexed text, and raw u32le;
- all four planning models, their dry-run validation, and readiness output; and
- exact hashes, sizes, omission reasons, source selectors, identity, and access provenance.

### Bind comparison inputs without executing them

```sh
python3 170HX-RAY/170HX-RAY.py full-dump ray-bundle-bound \
  --no-live-capture \
  --source retained-level3.json \
  --candidate-planner tools/170hx_candidate_plan.py \
  --reference-plan public-plan-a.json \
  --reference-plan public-plan-b.json
```

The research workspace convenience flag binds the adjacent candidate planner by hash:

```sh
python3 170HX-RAY/170HX-RAY.py full-dump ray-bundle-workspace \
  --no-live-capture \
  --source retained-level3.json \
  --bind-workspace-candidate
```

### Restrict bundle planning goals

```sh
python3 170HX-RAY/170HX-RAY.py full-dump ray-bundle-sm-pcie \
  --no-live-capture \
  --source retained-level3.json \
  --goal more_sms \
  --goal pcie_gen4_x16
```

Supported goal names are `persistent_dsov0`, `80gb_hbm`, `more_sms`, `pcie_gen4_x16`, `nvlink`, `ecc`, `mig`, `nvdec_nvjpg`, `a100_identity_vbios`, `oc_frequencies`, and `fuse_write_eligibility`.

### Live full dump by observation ceiling

Level 1 only:

```sh
sudo python3 170HX-RAY/170HX-RAY.py full-dump ray-live-passive \
  --max-access passive \
  --backend metadata \
  --no-driver-queries
```

Levels 1 and 2:

```sh
sudo python3 170HX-RAY/170HX-RAY.py full-dump ray-live-bar \
  --max-access bar-read \
  --backend ray-helper \
  --controller-helper /dev/170hx_ray \
  --bdf 0000:01:00.0 \
  --register-profile all-safe \
  --passes 3 \
  --no-driver-queries
```

Levels 1, 2, and 3 on an exclusive, unbound target:

```sh
sudo python3 170HX-RAY/170HX-RAY.py full-dump ray-live-semantic \
  --max-access semantic-read \
  --backend ray-helper \
  --controller-helper /dev/170hx_ray \
  --bdf 0000:01:00.0 \
  --register-profile all-safe \
  --passes 3 \
  --no-driver-queries \
  --row-view locked_controller \
  --provenance 'exclusive unbound maintenance capture; session log retained'
```

Four sequential exclusive targets:

```sh
sudo python3 170HX-RAY/170HX-RAY.py full-dump ray-live-four \
  --max-access semantic-read \
  --backend ray-helper \
  --controller-helper /dev/170hx_ray \
  --bdf 0000:01:00.0 \
  --bdf 0000:41:00.0 \
  --bdf 0000:82:00.0 \
  --bdf 0000:c1:00.0 \
  --all-targets \
  --register-profile all-safe \
  --passes 3 \
  --no-driver-queries
```

### Verify a full-dump bundle

```sh
python3 170HX-RAY/170HX-RAY.py verify-full-dump ray-bundle-001 \
  --output ray-bundle-001-verification.json

(cd ray-bundle-001 && sha256sum --check SHA256SUMS)
```

Keep verification output outside the sealed directory. Adding any file changes the exact file set and correctly causes verification to fail.

## Strict import, decode, and conversion

Accepted input grammar names are `auto`, `json`, `jsonl`, `indexed-text`, and explicitly selected `raw-u32le`.

Decode a complete MAIN and optional RIR image:

```sh
python3 170HX-RAY/170HX-RAY.py analyze-rows main.json \
  --input-format json \
  --card 0000:01:00.0 \
  --fuseless-start START \
  --fuseless-end END \
  --sparse-policy reject \
  --row-view locked_controller \
  --provenance 'collector/date/hash and boundary evidence' \
  --rir-input rir-u32le.bin \
  --rir-input-format raw-u32le \
  --output ray-analysis.json
```

Sparse inputs require an explicit policy: `reject`, `zero-fill`, or `preserve`. `zero-fill` is a lossy analysis choice and must not be treated as evidence that missing physical rows were zero.

Export portable RAY JSON:

```sh
python3 170HX-RAY/170HX-RAY.py convert-dump main-u32le.bin \
  --input-format raw-u32le \
  --output-format ray-json \
  --row-view unknown \
  --provenance 'source hash retained separately' \
  --output main-ray.json
```

Export indexed text or raw binary:

```sh
python3 170HX-RAY/170HX-RAY.py convert-dump main-ray.json \
  --output-format indexed-text \
  --output main-indexed.txt

python3 170HX-RAY/170HX-RAY.py convert-dump main-ray.json \
  --output-format raw-u32le \
  --output main-u32le-roundtrip.bin
```

Export non-burner-shaped compatibility formats:

```sh
python3 170HX-RAY/170HX-RAY.py convert-dump main-ray.json \
  --output-format ga100-fuse-re-json \
  --output main-ga100-fuse-re.json

python3 170HX-RAY/170HX-RAY.py convert-dump main-ray.json \
  --output-format dstoro-jsonl \
  --output main-dstoro.jsonl
```

The public-burner-shaped targets `ffcalc-json`, `xpatrik-json`, and `dstoro-projection-json` require `--allow-unsafe-projection`. The flag only permits serialization:

```sh
python3 170HX-RAY/170HX-RAY.py convert-dump main-ray.json \
  --output-format ffcalc-json \
  --fuseless-start START \
  --fuseless-end END \
  --allow-unsafe-projection \
  --output main-ffcalc.json
```

For a Danylo-shaped projection, bind the exact RIR source and card identity:

```sh
python3 170HX-RAY/170HX-RAY.py convert-dump main-ray.json \
  --output-format dstoro-projection-json \
  --rir-input rir-u32le.bin \
  --rir-input-format raw-u32le \
  --bdf 0000:01:00.0 \
  --sku 8gb \
  --allow-unsafe-projection \
  --output main-dstoro-projection.json
```

## Offline planning

RAY's integrated planner emits a non-executable evidence report:

```sh
python3 170HX-RAY/170HX-RAY.py plan ray-capture.json \
  --access plan \
  --card 0000:01:00.0 \
  --goal 80gb_hbm \
  --goal more_sms \
  --goal pcie_gen4_x16 \
  --planning-model compare \
  --reference-plan public-plan.json \
  --output ray-plan.json
```

Planning models are `evidence-only`, `public-model`, `cross-checked-theory`, and `compare`. Validate its artifact contract without device access:

```sh
python3 170HX-RAY/170HX-RAY.py apply ray-plan.json \
  --access volatile-write \
  --output ray-plan-validation.json
```

`apply --execute` remains a refusal path. It does not invoke the experimental v2 OTP backend.

### Generate specimen-bound candidate images

The companion candidate planner is separate from RAY's zero-operation planner. Exact-current generation should use a native Level-3 capture and its same-capture register context:

```sh
python3 tools/170hx_candidate_plan.py \
  --physical-capture retained-level3.json \
  --physical-card 0000:01:00.0 \
  --same-capture-context \
  --ray 170HX-RAY/170HX-RAY.py \
  --profile specimen-pcie-gen4-isolated \
  --output candidate-01.json
```

Repeat `--physical-capture` and paired `--physical-card` for multiple cards. Repeat `--profile` to select profiles; omitting it requests every profile. A candidate remains `executable=false` and is not an authorization to program.

## Experimental VFI append lifecycle

This section documents the parser-visible workflow; it is not a GO declaration. Before release, the manifest compiler, backend, cold verifier, normal/sanitized parity, and adversarial tests must all be frozen together. A stale or cross-date candidate must be refused.

### Compile one v2 manifest

Use exact raw captures for the selected card: 2,048-byte MAIN and 32-byte RIR images.

```sh
python3 tools/170hx_vfi_append_manifest.py compile \
  --candidate candidate-01.json \
  --bdf 0000:01:00.0 \
  --profile specimen-pcie-gen4-isolated \
  --cold-main card-01-main-u32le.bin \
  --cold-rir card-01-rir-u32le.bin \
  --output card-01-pcie-v2.json
```

Compilation is offline. It must independently reject non-current provenance, mismatched images, stale tool bindings, occupied rows, bad prefix order, insufficient reserve, stale `0x058009c2`, and any target whose semantic proof cannot be recomputed.

### Verify the manifest

```sh
python3 tools/170hx_vfi_append_manifest.py verify \
  --manifest card-01-pcie-v2.json

python3 170HX-RAY/170HX-RAY.py full-write card-01-pcie-v2.json \
  --access otp-write \
  --backend ga100-vfi-ff-append-v1 \
  --bdf 0000:01:00.0 \
  --profile specimen-pcie-gen4-isolated \
  --output card-01-v2-offline-validation.json
```

Neither command accesses hardware when `--execute` and `--live-preflight` are absent.

### Create and verify a review receipt

Receipt creation requires an interactive TTY and exact answers shown by the tool:

```sh
python3 tools/170hx_vfi_append_manifest.py review \
  --manifest card-01-pcie-v2.json \
  --output card-01-pcie-review.json

python3 tools/170hx_vfi_append_manifest.py verify-receipt \
  --manifest card-01-pcie-v2.json \
  --receipt card-01-pcie-review.json
```

A receipt is an operator review ledger, not a cryptographic signature or proof of electrical qualification.

### Live preflight with zero OTP commands

The exact target must be unbound and in a held glitch state that satisfies every gate. Use the canonical registry and real host boot identity selected by the release; do not redirect either to bypass an unresolved session.

```sh
sudo python3 170HX-RAY/170HX-RAY.py full-write card-01-pcie-v2.json \
  --access otp-write \
  --backend ga100-vfi-ff-append-v1 \
  --bdf 0000:01:00.0 \
  --profile specimen-pcie-gen4-isolated \
  --live-preflight \
  --output card-01-v2-live-preflight.json
```

Preflight must produce zero OTP program commands. Preserve its full output and any refusal; do not retry after poison, uncertain controller state, or a setup-changing failure.

### Test-row and full-session syntax

The following forms are intentionally shown as lifecycle syntax, not as instructions to execute on an unreviewed card. They require an interactive controlling TTY, the exact manifest and receipt, a new create-only journal in the canonical registry, exact confirmations, and a still-held glitch state.

First-row experiment:

```text
sudo python3 170HX-RAY/170HX-RAY.py full-write card-01-pcie-v2.json \
  --access otp-write \
  --backend ga100-vfi-ff-append-v1 \
  --bdf 0000:01:00.0 \
  --profile specimen-pcie-gen4-isolated \
  --receipt card-01-pcie-review.json \
  --journal /var/lib/170hx-ray/otp/0000-01-00-0-pcie-test.jsonl \
  --test-row-only \
  --execute \
  --output card-01-pcie-test-result.json
```

Full sealed sequence:

```text
sudo python3 170HX-RAY/170HX-RAY.py full-write card-01-pcie-v2.json \
  --access otp-write \
  --backend ga100-vfi-ff-append-v1 \
  --bdf 0000:01:00.0 \
  --profile specimen-pcie-gen4-isolated \
  --receipt card-01-pcie-review.json \
  --journal /var/lib/170hx-ray/otp/0000-01-00-0-pcie-full.jsonl \
  --execute \
  --output card-01-pcie-full-result.json
```

Do not run the second form until the first-row lifecycle has been cold-verified and independently replanned, unless the frozen backend's reviewed protocol explicitly proves and authorizes same-session continuation.

### Cold verification

At the audited snapshot, `tools/170hx_vfi_append_manifest.py` exposes only `compile`, `verify`, `review`, and `verify-receipt`. There is no parser-visible `cold-verify` command yet. Therefore no README may claim that the lifecycle is closed or that `PENDING_COLD_VERIFY` is automatically resolved.

The pending cold verifier must, at minimum, bind:

- the exact manifest and completed journal chain;
- a real post-session boot/power-cycle fact that cannot be overridden from the production CLI;
- two identical post-cold MAIN images;
- two identical post-cold RIR images;
- exact expected MAIN/RIR equality and live PCI identity;
- an independent no-op replan or exact operation-set-empty proof; and
- a separate cold-verification receipt that resolves, rather than edits, the original append-only journal.

Add usage here only after `cold-verify --help` exists and its adversarial tests pass.

## Exit status and failure handling

The shared top-level convention is normally `0` for completed command output and `2` for input, policy, or availability refusal. Some legacy readiness paths may use `3` for a deliberate unsupported execution request. Always retain stdout/stderr, the JSON result, journal, kernel log, and exact executable hashes; do not infer cause from the integer alone.

For full-dump:

- exit `0` means every explicitly requested applicable product completed;
- exit `2` may still leave a valid partial bundle whose index records every unavailable product; and
- a directory without a valid `index.json` and `SHA256SUMS` is incomplete.

After poison, uncertain command issue, interrupted setup, failed readback, journal inconsistency, or controller-state ambiguity, stop. Do not perform cleanup MMIO, retry, resume, or create a fresh state directory to hide the unresolved session. Preserve evidence and use the reviewed cold-recovery path.

## Artifact identifiers to document after the freeze

The release README should list every schema actually accepted or emitted. At the audited snapshot these include:

| Purpose | Identifier |
|---|---|
| ordinary capture/schema/analysis | `170hx-ray-v1` |
| integrated non-executable plan | `170hx-ray-plan-v1` |
| dry-run validation | `170hx-ray-apply-dry-run-v1` |
| legacy readiness | `170hx-ray-full-write-readiness-v1` |
| full-dump index | `170hx-ray-full-dump-v1` |
| full-dump verification | `170hx-ray-full-dump-verification-v1` |
| experimental append manifest | `170hx-ray-otp-sealed-manifest-v2` |
| experimental review receipt | `170hx-ray-vfi-append-review-receipt-v1` |
| append-only live journal | `170hx-ray-vfi-append-journal-v1` |

Add the frozen cold-verification receipt schema when it exists.

## Current README contradictions and stale statements

The normal and sanitized READMEs were byte-different but structurally near-identical at audit time. The following statements must be reconciled before release:

1. The “Current safety boundary” says there is no OTP backend and that `full-write --execute` always ends at `EOPNOTSUPP`. The current parser and `command_full_write` also expose a distinct v2 VFI append backend. Both claims cannot remain without a clear legacy-v1 versus experimental-v2 distinction.
2. The Level-6 row says readiness/refusal only. It must distinguish the observation kernel helper, legacy v1 manifest path, and separately gated user-space v2 append backend.
3. The offline-planning section says adding `--execute` always invokes no backend and exits `3`. That remains true only for the legacy plan-v1 path, not automatically for the v2 manifest path.
4. The full-dump section says `full-write` is invoked only in non-executing readiness mode. This is currently true of full-dump orchestration and should be phrased as a property of `full-dump`, not a global property of `full-write`.
5. The artifact-contract table omits the v2 manifest, review receipt, live journal, and future cold receipt.
6. `TOOL_VERSION` still reports `3.4.0` while parser-visible behavior has materially changed. Freeze and test first, then update version and release hashes together.
7. `--state-dir`, `--sysfs-root`, and `--boot-id-path` are currently parser-visible on `full-write`. Production execution must not allow arbitrary registry or boot-identity overrides to bypass locks, unresolved journals, or cold-power evidence. If retained for tests, keep them inaccessible from the production execute CLI.
8. No `cold-verify` subcommand exists at this snapshot. Any text claiming cold closure, completed persistence, or journal resolution is premature.
9. The v2 backend is normal-edition code, but the sanitized backend was not yet demonstrated as a standalone byte-parity implementation at the start of this audit. Release instructions must not rely on a sibling-tree loader.
10. The README's old PCIe narrative or examples must never preserve the superseded `0x0782 -> 0x0580` / `0x058009c2` transition. The corrected isolated transition is `0x0782 -> 0x0582`, clearing chain-2 block-39 bit 9 while preserving bit 1, with record `0x058209c2`.
11. Live `20b5` and `2080` observation support must remain specimen-qualified. Parser acceptance and static coverage are not live validation.
12. “Every supported format” means every compatible format plus explicit omission records. It does not mean fabricating raw binary or projection output from sparse/missing evidence.

## Final merge checklist

Before copying this draft into either README:

```sh
python3 170HX-RAY/170HX-RAY.py --help
python3 170HX-RAY/170HX-RAY.py full-dump --help
python3 170HX-RAY/170HX-RAY.py full-write --help
python3 tools/170hx_candidate_plan.py --help
python3 tools/170hx_vfi_append_manifest.py --help
python3 -m unittest discover -s 170HX-RAY/tests -v
python3 -m unittest discover -s 170HX-RAY-SANITIZED/tests -v
```

Then verify:

- every example uses a parser-visible option;
- every live example states its ownership and driver-binding assumptions;
- every placeholder is visibly a placeholder;
- all default paths match the frozen implementation;
- normal and sanitized public instructions are behaviorally identical;
- no sanitized file refers to private source-tree names or paths;
- source/module/tool hashes and version strings match the frozen bytes;
- no legacy `0x058009c2` plan or manifest is presented as executable;
- no cross-date candidate can compile into execution eligibility;
- no arbitrary registry or boot-ID override reaches production execution;
- every pending journal blocks another attempt until a validated cold receipt resolves it; and
- GO/conditional/NO-GO wording reflects test evidence rather than operator authorization.
