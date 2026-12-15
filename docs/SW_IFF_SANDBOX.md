<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Offline SW-IFF sandbox

> **This tool does not apply SW-IFF to a GPU.** It does not open a device,
> bind or unbind a driver, map a BAR, issue an ioctl, write a register, control
> a glitcher, or burn a fuse. Its `apply-model` phase compiles the exact bytes
> that a separately qualified volatile mechanism would be expected to expose.
> A successful transcript is artifact-consistency evidence only.

## December 2026 experimental boundary

A [December 6 one-card report](https://cmp.wiki/wiki/Fuses_and_floorsweep_maps)
describes volatile SW-IFF overrides of both HBM `DISABLE` and `DEFECTIVE`
fields on a `20c2` card whose fifth stack was defect-marked. After FLR, the
owner reported 80 GiB and a large error-free memory test with zero OTP burns.
The underlying raw MAIN/RIR capture and independent reproduction are not
available here. This is a reason to model a separate **volatile diagnostic**
branch, not to clear a hard-defect target in a permanent fuse plan.

In a [December 6 sequencing report](https://cmp.wiki/wiki/Unlock_without_bricking),
setting `EN_PROGRAM=1` through `CMD_SENSE_CTRL` reportedly prevented later
SW-IFF writes from landing until a cold reboot. This was one member's
observation, not a proven GA100-wide rule. A future live SW-IFF experiment
must be isolated from OTP arming, record the exact program/sense state, and
verify readback before interpreting an apparent no-effect result. The current
XRAY sandbox remains entirely offline and never sets `EN_PROGRAM`.

A December 15 user-supplied prose follow-up reports that, on one `20c2` die,
overriding only the four HBM `DISABLE` words did not change `STATUS_OPT_FBP`
after GPU-only FLR, while an eight-word `DISABLE` plus `DEFECTIVE` SW-IFF
overlay did. The report claims `GFW_BOOT=0x3ff`, 20 active LTCs and an 80-GiB
driver/memory test. A later cold-boot report, said to concern the same die,
claims five permanent
`DISABLE` FF records yielded `STATUS_OPT_FBP=0x840` even though
`OPT_FBP_DEFECTIVE` remained `0x852`. These are **one-die observations**, not a
general rule that defect-marked HBM is healthy or that cold sensing ignores
defect bits. The supplied prose has selected register values but no complete
same-die MAIN/RIR pre/post/cold images, raw SW-IFF transaction log, driver
log, memory-test output or independent reproduction in this archive.

A second December 15 prose report describes a candidate with clean driverless
`GFW_BOOT=0x3ff` that later produced GSP/Xid 140 and uncorrectable HBM errors
on driver load, and another candidate that hard-rebooted the host. Its pair
labels and numeric FBP masks are swapped: `{7,8}` is `0x180`, while `{9,10}`
is `0x600`. The failed candidate therefore cannot be assigned to one named
physical pair from that text alone. Driverless boot progress, LTC count and
local-memory range are preliminary observations, not memory-health proof.

An eight-word HBM trial would need a separate, explicitly experimental
**offline** grammar binding the complete stock IFF stream, live interval,
per-card baseline and candidate masks, the exact record order, post-FLR
register readbacks, workload evidence and post-cold restoration. The current
SS0/SS1 target allowlist is shared with physical IFF planners; adding HBM
targets to it would also enlarge permanent planning. This sandbox does not
make that change, provide a live SW-IFF transport, or authorize a defect-bit
override or OTP burn. An analogous SM-defect trial needs separate GPC/TPC/PES
closure and per-SM functional evidence.

`xray_sw_iff_sandbox.py` extends the typed in-memory `SWIFFSandbox` with a
canonical, replayable transaction artifact. The command-line entry point is
`tools/170hx_sw_iff_sandbox.py`.

## What is bound

Every request contains and the transcript re-hashes:

- the complete 512-word physical MAIN image;
- the complete eight-word physical RIR image;
- the complete restored MAIN and RIR images;
- the exact saved, modeled-applied, readback and restored SW-IFF interval;
- a card-identity digest, board-identity digest and capture digest;
- hashes for the sandbox tool, storage-plane model and capture helper;
- the typed target IDs, allowlisted values, interval bounds and distinct
  observation IDs.

The saved physical interval must be byte-for-byte identical to the matching
slice of the complete physical MAIN image. The restore phase is successful
only when the saved interval and both complete physical images replay exactly.
A digest without its complete image is not accepted as restoration proof.
The resulting field is named `artifact_restoration_verified`; the separate
`physical_restoration_proven` and `physical_permanent_state_proven` fields
remain false even after an exact replay.

The request and transcript use strict, duplicate-free, canonical ASCII JSON.
Words are lowercase `0x00000000` text. SHA-256 values are lowercase, nonzero
64-character hex strings. The transcript has a domain-separated event hash
chain and a digest over the complete transcript body. Replay recompiles the
entire artifact and requires byte-for-byte canonical equality.

## Typed lifecycle

```text
request validation
  -> save exact physical baseline
  -> apply-model typed volatile image
  -> verify independent applied-state readback
  -> verify independent restore recapture
  -> restored
```

Only named `write-dword` intents accepted by
`xray_storage_planes.IFF_TARGET_POLICIES` can enter the applied image. There is
no address argument, generic row operation, generic register writer, or escape
hatch. An unknown target is a reviewable refusal; a raw-operation kind is a
malformed request.

Save, applied readback and restored recapture must use three distinct
observation IDs. A readback mismatch stops before restoration can be claimed.
A restored interval mismatch, complete MAIN mismatch or complete RIR mismatch
ends in `restore-uncertain` with `required-unproven` restoration.

## Deterministic fault injection

`--fault-at` stops the model at one named boundary. It never injects a physical
fault. Its purpose is to make every ambiguous lifecycle point produce a stable,
replayable disposition:

| Boundary | Final state | Restoration state |
|---|---|---|
| `before-save` | `refused-before-save` | `not-required` |
| `after-save` | `saved-only` | `not-required` |
| `after-apply-model` | `restore-uncertain` | `required-unproven` |
| `after-readback` | `restore-required` | `required-unproven` |
| `before-restore-recapture` | `restore-required` | `required-unproven` |
| `during-restore` | `restore-uncertain` | `required-unproven` |
| `after-restore-before-recapture` | `restore-uncertain` | `required-unproven` |
| `after-restore-verified` | `restored` | `verified-restored` |

The post-apply states are deliberately conservative. An offline model cannot
know whether a hypothetical volatile write occurred, survived reset, affected
firmware, or was removed. It therefore never invents cleanup success.

## Request shape

The top-level schema is
`170hx-xray-sw-iff-sandbox-request-v1` with exactly these members:

```text
schema
session_id
bounds { fuseless_start, fuseless_end, source }
card { card_identity_sha256, board_identity_sha256, capture_sha256 }
toolchain {
  sandbox_tool_sha256,
  storage_model_sha256,
  capture_helper_sha256
}
physical_main_words[512]
physical_rir_words[8]
saved { visible_words, snapshot }
intents[] { kind, target_id, value, intent_id }
readback { visible_words, snapshot }
restore {
  visible_words,
  snapshot,
  physical_main_words[512],
  physical_rir_words[8]
}
```

Each snapshot contains `en_sw_override`, `iff_start`, `iff_last`,
`iff_sw_fusing`, `row_view`, `visible_rows_sha256` and `observation_id`.

## Commands

Compile a no-fault transcript:

```bash
python3 tools/170hx_sw_iff_sandbox.py compile \
  --request swiff-request.json \
  --output swiff-transcript.json
```

Compile a deterministic ambiguous-boundary case:

```bash
python3 tools/170hx_sw_iff_sandbox.py compile \
  --request swiff-request.json \
  --fault-at during-restore \
  --output swiff-during-restore.json
```

Replay every image, binding, state transition and event hash:

```bash
python3 tools/170hx_sw_iff_sandbox.py replay \
  --transcript swiff-transcript.json \
  --output swiff-replay.json
```

Input files must already be canonical JSON and are bounded to 64 MiB, opened
without following the final symlink and rejected if they are not regular files.
Outputs are created atomically with mode `0600` and never replace an existing
path.

## Physical limits and non-claims

The sandbox does **not** establish any of the following:

- that GA100 actually accepts the proposed SW-IFF staging sequence;
- the correct live register sequence, timing, reset ordering or driver state;
- whether the software view precedes, replaces or composes with physical FF,
  IFF, RIR, firmware or VBIOS behavior;
- whether an applied volatile state survives reset or is cleared reliably;
- that an observed compute, PCIe, media, ECC, MIG or NVLink effect is caused by
  the proposed image;
- physical restoration, cold-boot recovery, stability, safety or authority;
- permission to perform a live write or any irreversible operation.

Real physical qualification would require an independently reviewed transport,
exact-card ownership, before/after capture, external recovery, fault injection,
and repeated cold reproduction. None of those surfaces exists in this tool.

## Tests

`tests/test_sw_iff_sandbox.py` covers deterministic compilation, exact replay,
complete-image bindings, all fault boundaries, readback mismatch, restore-image
mismatch, physical-slice mismatch, raw-operation rejection, transcript
tampering, CLI round trips and absence of a device/generic-writer surface.
It also checks bounded special-file input and no-overwrite output behavior.
