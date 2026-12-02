# Goal: accurate, layered read-only acquisition

## Controlling 2026-11-28 read-surface addendum

The current source adds 16 raw, pure-read, non-planning observations from
ffcalc `e28e03a` and cmpunlocker `8b6c556`: `0x009a020c`, `0x0098bc98`,
`0x009a3c7c`, `0x00100ce0`, `0x00118234`, `0x00111240`, `0x0010a7c0`,
`0x0010a7c4`, `0x0010be00`, `0x0010be40`, `0x0010be80`, `0x0010bec0`,
`0x0010bf80`, `0x0010bfc0`, `0x0098bc90` and `0x001211fc`. They cover HBM
capacity/liveness correlates, PLL state/privilege, GFW/GSP progress, stop
request/ack, PMU idle state and PRI fence state. The Python registry and kernel
allowlist agree on these addresses; adjacent SET/CLEAR, transition and write
ports remain excluded. High address confidence is not a claim that the raw
value is a fuse semantic or usable-memory proof.

The registry now contains 1,109 catalogued addresses and 1,084 all-safe reads.
Controller/RIR read failures, DEBUG/RWL latch failures and two-pass mismatches
poison the current helper session. Reloading the module clears an in-memory
poison flag and therefore is not evidence of electrical recovery. MAIN/RIR
passes are helper-serialized rather than hardware-atomic, and the current
certificate says so explicitly. See the full names and per-register confidence
split in
[`../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md`, Section 55](../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md#55-2026-11-28-final-440-hardening-and-release-closure).

## Superseded 2026-11-26 source addendum

The accepted 4.2.0 captures below remain immutable evidence. Current source
adds an explicit report-mode split: `full-report` performs inventory,
read/dump/plan only and rejects workload options before host access;
`full-report-bench` (alias `full-report+bench`) adds diagnostics, ArchBench,
transient power control and sampled power envelopes. Both keep skipped,
unsupported, failed and not-requested work visible.

The current register model also distinguishes the three-bit global NVLink
option/defect plane, 16-bit global control/status plane and 12-bit per-link
option/control/status plane. NVENC-named registers remain inventory evidence,
not a populated-engine or fuse-coordinate claim. The exact correction is in
[`xray-followup-planner-nvlink-nvenc-report-2026-11-26.md`](./xray-followup-planner-nvlink-nvenc-report-2026-11-26.md).

Snapshot: 2026-11-23 (Europe/Rome)  
Tool baseline: 170HX-XRAY 4.0.0 / helper ABI 6; immutable live source RAY 3.6.1  
Current live result: the sealed v3.6.1 source bundle contains passive, three-pass
all-safe BAR, and certified MAIN/RIR observations for all four cards, with all
covered transports and plan models. See
[`170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/`](./170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/).
The current XRAY aggregate is
[`170hx-xray-complete-read-plan-bundle-v4.0.0-2026-11-23/`](./170hx-xray-complete-read-plan-bundle-v4.0.0-2026-11-23/): 552 verified
entries and relocated self-contained verification, with glitch-read explicitly
unavailable and never fabricated.
The separate final active-diagnostics replay is
[`170hx-xray-ai-ws-diagnostics-v4.0.0-final-2026-11-23/`](./170hx-xray-ai-ws-diagnostics-v4.0.0-final-2026-11-23/),
whose strict `full.json` hashes to
`3a6ec00360178ea545fd3e8dee03dfa4b7e41fa9514b147ff73fa5a2dceb2b87`.
It validates the exact stock-state workload surface without extending the
read-only fuse/controller evidence or simulating an unavailable state.

## Meaning of “read-only”

There is no single read-only Boolean. RAY keeps six levels because a semantic
read of the fuse array necessarily mutates controller address/command state.

| Level | Public intent | Operational action | GPU-workload impact model |
|---:|---|---|---|
| 1 | metadata only | sysfs/PCI and optional query-only driver calls | lowest; proprietary query internals remain opaque |
| 2 | allowlisted BAR read | direct `readl()` at a fixed register allowlist | no device-MMIO write from RAY; active/D0 and ownership still matter |
| 3 | semantic controller read | writes `FUSEADDR`, `CMD_READ`, and temporary RIR RWL, then restores exactly | maintenance-only; driver unbound; not zero-write operationally |
| 4 | offline plan | compare explicit evidence models and external-plan declarations | no live access; zero operations |
| 5 | volatile state change | override/SW-IFF/runtime policy | named policy level; no generic volatile executor |
| 6 | OTP programming | irreversible physical change | narrow experimental userspace v2 append backend exists; no live/electrical owner-card qualification |

`nvidia-smi` is query-only at its public API boundary but RM/GSP/runtime-PM
side effects cannot be proven absent. `--no-driver-queries` is the narrowest
metadata posture.

## What the four retained captures prove

Directory:
[`170hx-ray-ai-ws-physical-2026-11-17/`](./170hx-ray-ai-ws-physical-2026-11-17/)

Each artifact contains two coherent 512-word MAIN controller passes and two
coherent eight-word RIR passes, full domain:BDF identity, ABI/structure/kind/count
checks, entry/exit controller snapshots, exact address/RWL restoration, driver-
unbound state and no OTP command. The unsigned JSON envelope is structurally
verified; evidentiary authenticity still depends on matching the independently
recorded artifact SHA-256.

| BDF | artifact SHA-256 | MAIN word hash | `F` | `B` | gap |
|---|---|---|---:|---:|---:|
| `0000:01:00.0` | `0aad1e3c9e13e35344181e846f46e0d9e6c1763790ad5e103af8a306b5807049` | `742e0929…` | 296 | 488 | 192 |
| `0000:41:00.0` | `295814dae93b741ecd26d34b56978dc81455f8b3ff60ee3a139eedd6b538bc87` | `e09528d4…` | 297 | 488 | 191 |
| `0000:82:00.0` | `1a57fec039d4a10c094cb589e7c764c91561214e34bbc4e0dc75d3c95df6f393` | `d8543333…` | 298 | 488 | 190 |
| `0000:c1:00.0` | `b30b7c316d1d53ae39a2de2bca38839eea6e3de8bc56af6ae1cd99a8dfbd85ac` | `feb8d4bc…` | 297 | 488 | 191 |

All four RIR vectors hash to
`2553d2cfe6153fd123ac41a331e1b693423e82b437cccf9c0fb90170c5172928`
and contain seven `0xffffffff` words plus `0xffff0923`.

## Correct row-view model

The historical artifact object is named `physical_rows`, but newer raw evidence
requires narrower language:

- rows `0..221`: conventional/controller physical path;
- rows `222..F-1`: occupied ordinary/exceptional FF history under the empirical
  `S=222` model;
- rows `F..B-1`: observed zero gap, not automatically authorized capacity;
- rows `B..IFF_RECORD.LAST`: active, state-qualified controller-IFF view;
- rows after active last through candidate `E`: spent/padding tail in the observed
  locked plane.

Danylo's raw card changes every row 488–507 bidirectionally between
`DSOV=0,EN_SW=1` and `DSOV=1,EN_SW=0`, while `IFF_RECORD` remains 488–507.
That makes a whole-512 immutable-OTP claim false. RAY 3.6.1 therefore emits
separate region hashes, calls the complete object a certified locked controller
MAIN view, and marks active IFF as non-comparable across unlike planes.

## Acquisition contract

### Identity

Bind every artifact to:

- full PCI domain:BDF, vendor/device/subsystem/revision;
- UUID/InfoROM serial where available;
- immutable die-ID/conventional rows and VBIOS/PROM digest;
- physical slot/host and acquisition session ID;
- helper/Python source hashes, helper ABI, kernel and architecture.

A BDF alone is not a card identity.

### Controller MAIN

Before the first command require:

- selected device present, memory decode enabled, D0, runtime active;
- supported Level-3 path: NVIDIA/nouveau unbound and exclusive helper ownership;
- controller command NONE and state IDLE;
- `RWL=0`, `EN_SW_OVERRIDE=0`, `IFF_SW_FUSING=0`;
- stable, well-ordered `IFF_RECORD` recorded rather than assumed zero;
- entry CRC, DSOV/EFP/DFP/bypass/SBFE and privilege state captured.

Perform two complete `0..511` passes in one bounded transaction per pass. On any
timeout, uncertain completion, context drift or restore failure: poison the helper
state, stop, and do not retry automatically. Exact `FUSEADDR` and command-state
restoration must be verified.

### RIR

Acquire two complete eight-word passes separately, with the debug route/RWL entry
and exact restore attested. A copied pre-burn RIR reference is not post-burn RIR
readback. Duplicate enabled addresses have unknown precedence and block effective
replay. Targets inside the empirical FF/IFF interval are anomalous under the
reconstructed GA100 model and must not be silently applied.

### Register planes

Keep these layers distinct:

1. option/physical-defect sources;
2. control/software-override state;
3. effective runtime status;
4. PBUS IFR execution/status/error;
5. conventional alias pieces and their primary/redundant/RIR state;
6. FF replay result;
7. state-qualified IFF controller view;
8. firmware/driver telemetry.

The corrected per-GPC TPC physical-source addresses in current public tools are
`0x8205c8`, `0x820508`, `0x82050c`, `0x820514`, `0x820564`, `0x8205ac`,
`0x820b84`, and `0x820b80`. `0x820760` is a floorsweep/policy mask and
`0x820c38` an effective/runtime status; neither may substitute for the defect
ceiling. This correction entered `portz3r0` at commit
`ceb4ea9b5c9614e4e128a057f20e65f97d665de9` and is retained at current HEAD
`d89f072df481ce2c1215269b11af9296e89b24fe`.

## Coverage matrix

| Data class | RAY 3.6.1 | Evidence quality | Remaining work |
|---|---|---|---|
| PCI/sysfs identity | implemented | direct | bind physical slot/serial on every host |
| query-only NVML/`nvidia-smi` | optional | opaque driver internals | never call zero-impact |
| generated BAR register set | 1,066 pure-read offsets across six profiles | allowlisted Level 2; exact kernel/Python audit | add only with named access effects and tests |
| stateful I1500 DATA ports | all 25 catalogued and excluded | read-to-advance semantics | use only in a separate stateful diagnostic design |
| MAIN 512 rows | implemented | certified locked-controller two-pass on four cards | compare active IFF only like-for-like |
| RIR 8 words | implemented | certified two-pass on four cards | repeat after any permanent event |
| ordinary FF replay | implemented | strong empirical | exceptional/null/invalidation corpus incomplete |
| IFF decode | implemented with strict opcodes/ranges | strong reconstruction; GA100 descriptor absent | hardware-correlate every accepted target |
| conventional alias-piece decode | implemented when header supplied | direct alias locations | assembly/consumer semantics can remain unknown |
| effective post-RIR conventional view | implemented when unique | conditional | duplicate precedence unresolved |
| PBUS IFR status/error | captured | direct register semantics | cold boot correlation |
| VBIOS/ROM identity | metadata/corpus support | strong hashes | canonical payload validator adapter |
| HBM/GPC live probes | external tools only | runtime observation | integrate as optional, separately licensed observer |
| arbitrary MMIO dump | deliberately absent | unsafe/no semantics | do not add generic read/write ioctl |
| SW-IFF/volatile override execution | absent | policy only | gated future experiment, not observation |
| OTP execution | narrow experimental sealed v2 userspace backend | host compile/verify, preflight/refusal, journal/fault and receipt-path tests; no hardware pulse | electrical qualification, held-DSOV0 live trial, cold persistence/recovery and functional proof |

## Public-reader defects RAY must continue to reject

- `portz3r0` ordinary “full” dump/planner still fixes `222..487`; only its guarded
  reader captures 512 rows and it still lacks integrated RIR. Current HEAD:
  `d89f072…`; see `new-tools-repo-audit-2026-11-23.md`.
- Ethan's planner reads one pass over `222..487`, lacks integrated RIR and defaults
  absent defect keys to zero. Unknown-as-zero is a fatal planner bug.
- Zagitta captures all 512 addresses but only one controller pass and after software
  unlock, without a sealed SW-IFF/plane context or RIR.
- Current kprinssu tools fix FF end at 487, omit structured IFF/RIR binding, and their
  documentation claims refusal conditions that code only warns about.
- Danylo's newer package has strong journaling and two-pass reads but its cold verifier
  rejects its own legitimate cross-plane rows 488–507 transition; later RIR equality
  is copied reference equality, not a fresh read.

## Certification labels

Use only these claims:

- **coherent pass:** the two vectors match;
- **structurally attested native capture:** helper envelope, counts, identity,
  controller state and restores recompute correctly;
- **locked controller MAIN view:** software override/fusing excluded at entry/exit;
- **physical conventional/FF region:** certified only within the qualified view;
- **active IFF controller view:** state-qualified, not immutable across unlike planes;
- **authenticated artifact:** only when the file hash is independently recorded or
  signed; an unsigned JSON self-description does not authenticate itself.

Anything weaker must say caller-declared, single-pass, sparse, redirected or unknown.

## 2026-11-23 expanded Level-2 result

RAY 3.3.0 completed the historical three-pass `all-safe` campaign over all four
bound CMP cards while
their existing allocations remained present. The helper issued 13,080 allowlisted
`readl()` calls and zero direct MMIO writes, controller commands or OTP commands.
All five NVIDIA devices and the allocations remained visible; no new Xid appeared.
The exact artifact, hashes and availability/volatility classifications are in
[`170hx-ray-ai-ws-live-2026-11-23/README.md`](./170hx-ray-ai-ws-live-2026-11-23/README.md).
This proves coverage of the safe registry on this boot, not full semantic
understanding of each register and not a fresh MAIN/RIR image.

RAY 3.6.1 subsequently completed the exact-current unbound `full-dump` campaign:
passive metadata, three Level-2 `all-safe` passes, and certified Level-3 MAIN/RIR
transactions for all four cards.  The bundle contains 12 specimens, 248 artifacts
and 249 manifest entries; Level 3 performed 4,160 controller read commands and
8,336 operational helper writes, with zero program/OTP commands.  Its first 3.6.0
attempt failed closed because six optional graphics-runtime offsets returned stable
`BADF` availability values; 3.6.1 classified those optional values as unavailable
without weakening required/controller poison checks.  See
[`170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/`](./170hx-ray-ai-ws-full-dump-v3.6.1-2026-11-23/).

The live survey directly adds the global/per-link/PTOP NVLink distinction,
SYS_PIPE/SMC/MIG state, media option/control/defect/status/security gates, PCIe
identity/boot/speed planes, ECC feature words and 25 HBM latch sets (24 unicast
plus one broadcast). NVENC's `option=0, defect=0, status=3` is an especially important counterexample
to any planner that equates zero obvious input masks with an enabled engine.

## Next read-only improvements

1. Add a canonical VBIOS payload-validator adapter that checks bounded image lengths,
   full vendor/device identity, checksum and receiver constraints. The VIX loader is
   an in-memory transport, not a flash/fuse path; its canonical parser is stricter than
   the bundled A100 editor's `chains()` approximation.
2. Add optional explicit-BDF HBM/GPC telemetry modules with before/after journaling;
   never hard-code GPU0 as the `a100_oc` utility does.
3. Add a reset-domain event ledger and compare snapshots by plane.
4. Add raw post-event RIR acquisition as a mandatory permanent-change verifier.
5. Preserve unknown registers/records as opaque values; never infer zero.
6. Keep generic MMIO write and OTP primitives outside the observation helper ABI.

## 2026-11-28 controlling update

XRAY 4.4.0/controller helper 4.2.0 supersedes the current counts and version
labels above. The registry now contains 1,109 catalogued addresses and 1,084
kernel-safe reads with an exact Python/kernel set match. Sixteen newly imported
addresses are raw `READ32` observations only: they add no adjacent write ports,
transition values or fuse-plan authority. Controller failure, latch failure,
restore uncertainty and two-pass disagreement poison the helper session.

The final `portz3r0` head is `e9e9a33`, not the older `d89f072` snapshot named
above. Its useful readouts and campaign ideas were reconciled, while fixed
boundaries, timeout-as-absence and reserve/cleanup bypasses remain rejected.
Current irreversible artifacts are sealed v3, not v2. The final source-only
runtime matrix passes 1,109/1,084 registry parity in all three editions on
Python 3.9, 3.14 and 3.15.

No new live Level-3, glitch-state or converted-card read was performed for the
4.4.0 release. The retained exact-current `20c2` acquisition remains historical
evidence. A catalogue entry proves an address and access class only to its
stated confidence; it does not prove full semantic meaning.

