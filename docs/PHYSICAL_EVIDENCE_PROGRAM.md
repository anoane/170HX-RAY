<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Physical evidence qualification program

This is the acceptance protocol for claims software cannot establish. It is a
data-collection specification, not a statement that any item has passed.

## Common evidence envelope

Every experiment must retain immutable raw artifacts and a canonical manifest
binding:

- operator, independent witness, laboratory, UTC interval and campaign ID;
- exact card serial/GPU UUID/board revision, PCI path and all immutable
  identities available before and after the experiment;
- complete double-pass 512-word MAIN, eight-word RIR and relevant register
  captures before, immediately after and after a genuine cold power removal;
- host boot ID, kernel/driver/tool/helper/firmware/VBIOS/SPI hashes;
- adapter, probe, oscilloscope, current probe, VRM and board-profile identity,
  calibration date and raw waveform files;
- signed native intent, detached approvals, kernel journal/attestation and all
  fault-injection events;
- exact power sequence, dwell times and evidence that auxiliary rails were
  removed rather than merely reset;
- SHA-256 manifest closure, no unmanifested files, and an independent copy.

Screenshots, copied terminal text, filenames such as `success`, and a signature
over an intended plan do not replace native pre/post/cold bytes.

## Required campaigns

### Held `2080` glitch specimens

Capture at least two independent complete reads while the Goldilocks state is
held, plus ordinary/partial/link-loss controls. Prove DSOV, CRC, device ID,
controller idle state and complete MAIN/RIR stability in the same device epoch.
Record the full waveform and classify the glitch separately from OTP
eligibility.

### Converted `20b5` specimens

For every card, bind pre-burn, immediate-post and post-cold images to the same
die. Retain exact identity/VBIOS bytes, durable per-command journal and full
80-GiB address/data/ECC validation. Two cards claimed without their native
artifacts remain unverified claims.

For `converted-20b5` intake, the declared `capture_utc` values of the three
named state images must follow pre-burn → immediate-post → post-cold in strict
order. The independent-review artifact has no specified position in that
sequence: it might record plan review before the later captures. This check
only rejects a contradiction within the manifest. It does not parse the
images, attest a physical cold cycle or establish same-die provenance; those
require independent examination of the raw captures and supporting records.

### Electrical programming qualification

Measure source voltage/current, command timing, reset and all relevant rails at
the package/VRM points for each board and adapter revision. Establish min/typ/max
envelopes and independent source-low detection. A software timeout or a zero
payload is not electrical qualification.

### Power loss and controller uncertainty

Inject controlled loss at every durable-journal boundary and every command
phase. Prove no automatic retry follows an ambiguous pulse, poison survives
reboot/unbind/hotplug, and recovery never performs cleanup writes while state is
unknown. Preserve each failing raw specimen; do not average it away.

### Plane-specific cold recovery

Qualify FF append, conventional/FPF columns, IFF and SW-IFF independently.
RIR remains non-executable until its polarity, precedence, exhaustion and cold
recovery are isolated. Each plane needs blank/no-op/partial/complete controls
and repeated cold boots. The intake schema's permanent
`plane-cold-recovery` class covers `FF`, `FPF`, or `IFF`; volatile SW-IFF
save/apply/readback/restore evidence uses the separate SW-IFF sandbox contract
and the `swiff-volatile-ab` evidence envelope. It must not be relabeled as
permanent cold persistence. The envelope requires normal/held double-pass
MAIN/RIR, held registers and waveform, a claimed pre-held SW-IFF hypothesis
(`swiff-intent`) and a later saved image,
apply-command evidence, applied and post-transition readback, baseline/applied
workloads, restore-command evidence, a full save/apply/restore command
transcript (register/ioctl operands, timestamps, responses, owner and device
epoch), restored readback, a declared cold-power event and
post-cold recapture, and an independent review. It checks a partial order of
declared capture timestamps. It rejects
any declared permanent burn or controller uncertainty as a review-ready
reversible trial. The intake does not parse the claimed SW-IFF intent, validate
its target IDs against a write allowlist, compare underlying image contents,
parse the command transcript, observe actual time order or prove physical
restoration by itself. The current SW-IFF sandbox request binds held capture
and later readback/restore observations, so it is constructed retrospectively
for replay and cannot serve as this pre-held hypothesis. A claimed FLR or
driver rebind additionally requires a
`swiff-transition-log` artifact; a `none` transition may omit it.
For waveform, controller, apply/restore command, transition and cold-power
artifacts, `capture_utc` must denote
the measured acquisition/event time, rather than a later file-export time.
The checker can compare only those declarations; trusted clocks and raw trace
timestamps still need independent review.

### Feature A/B isolation

For every uncertain field, compare same-revision cards or repeatable states
that differ only at the intended coordinate. Run the applicable HBM, SM,
PCIe, NVLink, MIG, media, ECC, rate-selector, virtualization or OC workload.
Co-occurrence in a compound burn establishes survivability of the compound set,
not causality of one bit.

### NVLink routing

Map each logical option/control/defect/status bit to a physical link using
training and bidirectional traffic, while recording board bridge/power routing.
Global enable and per-link masks are distinct. A register name or trained count
without traffic does not establish the mapping.

### Independent reproduction

A second team must reproduce from the published manifest, policy, firmware and
waveform profile without receiving private signing keys or mutable state from
the first host. Report negative and partial results with the same artifact
quality as successes.

## Promotion rule

Evidence progresses only

```text
observed -> representable -> plannable -> execution-eligible -> physically validated
```

No stage is inferred from a later-looking filename or a valid signature. A
feature becomes physically validated only when its isolated functional tests,
cold persistence and independent reproduction pass. Until those artifacts
exist, XRAY must report the missing stage and continue to refuse irreversible
execution.

## Offline intake gate

`xray_physical_evidence.py` and
`tools/170hx_physical_evidence.py` turn this protocol into a strict,
content-addressed intake format. The implementation is deliberately narrower
than a laboratory controller: it has no GPU, PCI, MMIO, ioctl, power, glitch,
SW-IFF or fuse transport. It reads regular files below one evidence directory
and emits a report.

The manifest types are:

| Campaign type | What its required roles cover |
|---|---|
| `held-2080` | Two complete held-state MAIN/RIR/register passes, ordinary/partial/link-loss controls, waveform and controller log |
| `converted-20b5` | Same-die pre, immediate-post and post-cold state, exact identity/VBIOS, durable journal, cold-power attestation and full-range HBM result |
| `electrical-programming` | Raw voltage/current/reset/rail waveforms, calibration, probe placement, timing envelope and independent source-low evidence |
| `power-loss` | Complete boundary catalog, fault index, raw events, journals, poison persistence and cold recovery |
| `plane-cold-recovery` | Separately selected `FF`, `FPF` or `IFF` plane with blank/no-op/partial/complete controls and repeated cold boots |
| `feature-ab` | Isolated coordinate difference, explicit workloads, A/B results and post-cold result |
| `swiff-volatile-ab` | One claimed reversible hypothesis with normal/held/applied/restored/cold artifacts, declared timestamp order, apply/restore commands and full command transcript, conditional transition log, workloads, zero declared OTP burns and independent review |
| `nvlink-routing` | Global/per-link map, board and bridge/power routing, training, bidirectional traffic and counters |
| `independent-reproduction` | Published inputs, independently generated run/raw results, negative/partial results and independent review |

Every package binds three distinct identities and teams: operator, witness and
reviewer. It also binds the exact BDF, PCI identity, GPU UUID, serial, die and
board identity digests, board revision, boot/tool/helper/kernel/driver/
firmware/VBIOS/SPI/profile digests, and a UTC experiment interval. Every
artifact has one canonical relative path, one role, exact SHA-256 and size,
producer identity, media type and capture time inside that interval.
These are declarations bound into the package, not authenticated civil or
organizational identities. The verification report therefore keeps
`actor_identities_authenticated=false` even when the three identifiers and
teams are structurally distinct.

Verification is fail-closed:

- only ASCII, integer-only, duplicate-free canonical JSON is admitted;
- all-zero placeholder digests are rejected;
- absolute paths, `..`, symlinks and non-regular files are rejected;
- missing, unmanifested, mutated or concurrently changing files fail closure;
- declared sizes are checked before content is read, and blocking special
  files cannot stall an expected artifact read;
- every campaign type has a fixed minimum role set;
- every campaign includes a reviewer-produced `independent-review` artifact in
  addition to the campaign-specific raw roles;
- execution mode must be `evidence-only`, validator hardware access must be
  false, and execution authority must be false.

An experiment with a negative or partial result is still worth retaining. Its
package can have valid byte closure while the typed claim conditions remain
`INCOMPLETE`. This prevents a failure from being discarded or relabeled as a
success.

### Commands

Show the exact campaign catalog:

```bash
python3 tools/170hx_physical_evidence.py schema
```

Catalog output uses `170hx-xray-physical-evidence-catalog-v1` and names the
separate manifest schema. It is not itself a manifest.

Emit a non-executable role checklist for one campaign:

```bash
python3 tools/170hx_physical_evidence.py template \
  --campaign-type held-2080 \
  --output held-2080-template.json
```

Inspect declarations without reading evidence files:

```bash
python3 tools/170hx_physical_evidence.py inspect manifest.json \
  --output inspection.json
```

Verify canonical manifest bytes, full directory closure and every artifact:

```bash
python3 tools/170hx_physical_evidence.py verify manifest.json \
  --evidence-root evidence-files \
  --output verification.json
```

The `verify` command returns success only for `REVIEW_READY`. This means the
retained bytes close and every typed condition is *declared* satisfied. It does
not mean the declarations are true. Its highest automatic evidence stage is
`observed`; `plannable`, `execution_eligible`, `physically_validated` and
`execution_authorized` remain false. Promotion needs human review of the raw
measurements and a genuinely independent reproduction, outside this parser.

Manifest file inputs are bounded regular files opened without following the
leaf symlink and are checked for mutation during the read; standard input is
bounded to the same limit. Named outputs are mode `0600`, published atomically,
and never replace an existing path. Use a new output name for every retained
inspection or verification.
