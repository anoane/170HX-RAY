<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Offline volatile SW-IFF A/B byte-semantic verifier

**Status: synthetic fixtures only.** `xray_sw_iff_ab_semantics.py` and
`tools/170hx_sw_iff_ab_semantics.py` read a retained
`swiff-volatile-ab` physical-evidence package. They do not open a GPU, bind a
driver, command a glitcher, issue an ioctl, write a BAR or program a fuse.
`OFFLINE_SEMANTIC_MATCH` means that the submitted normalized bytes agree under
the typed model; it does not authenticate their physical origin, prove an
effect or restoration, or authorize a later operation.

## The temporal split

The role `swiff-intent` is a **pre-held typed hypothesis**: one named feature,
one target set and exact `write-dword` values. It is timestamped before the
waveform/held capture. It cannot contain a held capture digest or future
readback. After the trial, this verifier constructs an in-memory
`170hx-xray-sw-iff-sandbox-request-v1` from retained held, saved, applied and
restored observations and recompiles its deterministic transcript. This
retrospective sandbox request is reported by digest only; it is not misdated
as pre-glitch approval.

## Required normalized role bytes

The enclosing evidence manifest must be canonical, byte-closed and
`REVIEW_READY` under `xray_physical_evidence.py`. Every normalized role is a
canonical ASCII JSON object, at most 4 MiB, whose SHA-256 and size match that
manifest. All retained files remain in the package, including workloads,
waveform, controller log, cold-power record and independent review. This
verifier parses only the roles below; its acceptance is therefore narrower
than a complete physical-evidence review.

| Role(s) | Schema | Required content |
|---|---|---|
| Normal, held and post-cold MAIN/RIR pass 1 and pass 2 | `170hx-xray-swiff-ab-capture-v1` | Campaign/card/board identity digests, full declared PCI tuple and board revision, power and device epoch IDs, canonical event time, all 512 physical MAIN words and eight physical RIR words |
| Saved, applied, post-transition and restored readback | `170hx-xray-swiff-ab-observation-v1` | Same identity/epoch/time fields, live SW-IFF bounds, visible words and snapshot, plus complete declared physical MAIN/RIR images |
| `swiff-intent` | `170hx-xray-swiff-ab-hypothesis-v1` | Pre-held hypothesis/feature/target IDs, transition and ordered named `write-dword` intents |
| `swiff-command-transcript` | `170hx-xray-swiff-ab-command-transcript-v1` | Ordered save/apply/(optional transition)/restore events |
| `swiff-apply-command`, `swiff-restore-command`, and transition log when claimed | `170hx-xray-swiff-ab-command-event-v1` | An exact copy of the corresponding event in the full transcript |

Each capture and observation object uses these exact common keys:
`schema`, `campaign_id`, `bdf`, `pci_vendor`, `subsystem_vendor`,
`subsystem_device`, `board_revision`, `card_identity_sha256`,
`board_identity_sha256`, `power_epoch_id`, `device_epoch_id`, `device_id`,
`observed_at_utc`. Its time must equal the manifest's `capture_utc` for that
role. Captures add `physical_main_words[512]` and
`physical_rir_words[8]`. Observations add `bounds {fuseless_start,
fuseless_end,source}`, `visible_words`, the sandbox `snapshot`, and the same
complete physical images. Words use lowercase `0x00000000` text. The
observations' snapshot shape is the one in [the sandbox contract](SW_IFF_SANDBOX.md).

Every command event has exact keys `schema`, `campaign_id`, `sequence`,
`kind`, `event_utc`, `owner_generation`, `device_epoch_id`, `status`,
`transport_calls`, `intents` and `observation_sha256`. Each raw call records
`transport`, `direction`, `endpoint`, `request_hex`, `response_hex`,
`event_utc` and `status`. Event and raw-call times are monotonic, the final
call time equals its event completion, and the event precedes its referenced
observation. Every declared call in the save phase must be a read;
apply/restore need a declared write, and FLR/rebind needs a declared control
call. A save transcript containing a write or control call is contradictory
and fails even when all later image bytes match. These bytes are **untrusted
claims**; the verifier cannot infer complete or safe MMIO/ioctl semantics
from an endpoint label and hex payload.
The first raw call in each phase must follow its prerequisite observation:
held registers for save, saved image for apply, applied readback for
transition, and post-transition readback plus applied workload for restore.

A transition event carries `owner_generation` and `device_epoch_id` for the
**old** owner and device that sent the FLR/rebind control call. It additionally
requires `post_owner_generation`, `post_device_epoch_id` and
`reacquired_at_utc` for a declared later reacquisition. The post owner must
advance, the post device epoch must differ, and reacquisition must follow the
control completion and precede the post-transition readback and restore raw
call.
The restore event uses those new identifiers. This is a declared causal
ordering check, not proof that the kernel actually retained or reacquired
exclusive ownership.

## Checks and boundaries

- Double-pass complete physical MAIN/RIR images agree within normal, held
  and post-cold captures, and all three image pairs are exactly equal.
- The normal endpoint is declared `0x20c2`, held is `0x2080`, and post-cold
  is `0x20c2`. The normal and held captures share one declared power epoch;
  post-cold names a different one. All three device epochs are distinct.
- Every saved/applied/post-transition/restored observation declares the same
  physical image as the held capture. Saved/applied are in the held device
  epoch. A claimed FLR/rebind moves to a distinct post-transition device
  epoch and owner generation; `none` keeps the held identifiers.
- The pre-held target list matches the evidence manifest. The model accepts
  only the existing named SW-IFF target policy. As of this revision, that is
  the two SS0/SS1 speed-selector words; an HBM/SM/MIG/ECC/NVLink target is
  refused until a separate reviewed typed policy and tests exist.
- The derived sandbox request must compile to `artifact_restoration_verified`.
  Its saved physical slice, typed applied words, independent readback and
  restored interval/complete images must agree. Post-transition visible
  words and state must match applied readback with a distinct observation ID.
- The derived request records the SHA-256 of the local checked-out sandbox
  and storage-model source files. These are source-file identities for the
  offline replay, not an attestation of the Python code actually executed on
  a remote capture host.
- The full command transcript must agree byte-for-byte with separate apply,
  restore and conditional transition artifacts. It binds exact pre-held
  intents and observation hashes and checks owner generation, device epochs,
  phase order, declared timestamps, `status=ok` claims and raw-call shape.

None of these checks measures the rail, validates DSOV or CRC, observes a real
power cut, verifies that `row_view=physical` really bypasses the software
overlay, parses a waveform, interprets register side effects, verifies
transport-call completeness, runs a workload, or proves the submitted card
identity. The report always sets
`independent_source_provenance_verified`,
`command_transport_semantics_verified`, `functional_effect_verified`,
`physical_restoration_proven`, `execution_eligible`,
`physically_validated`, `execution_authorized` and
`hardware_access_performed` to `false`.

## Command and tests

```sh
python3 tools/170hx_sw_iff_ab_semantics.py \
  --manifest volatile-ab-manifest.json \
  --evidence-root volatile-ab-files \
  --output volatile-ab-semantic-report.json
```

The CLI exits 0 for `OFFLINE_SEMANTIC_MATCH`, 1 for a retained mismatch and 2
for a command/file error. It refuses to overwrite an existing report. The
manifest and normalized role files are opened as bounded regular files, and
their content hashes are rechecked during parsing.

`tests/test_sw_iff_ab_semantics.py` uses synthetic images and command events.
It covers a complete offline match, altered normal/held/cold rows, applied and
post-transition drift, restored image drift, command mismatch, changed
pre-held target, absent transition, reused power/device epoch, misplaced raw
call time, a write or control hidden after a save read, missing control call,
CLI output and the absence of hardware
imports. No real `2080` or cold-restored specimen has passed this verifier.
