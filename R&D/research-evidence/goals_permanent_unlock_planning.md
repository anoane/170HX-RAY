# Goal: accurate planning for permanent CMP 170HX changes

## Controlling 2026-11-28 upstream and safety addendum

This addendum supersedes the 2026-11-26 current-state summary while preserving
all older artifact chronology below. The fetched upstream freeze is ffcalc
`e28e03a`, pico console `e9e9a33`, darkmaniac `f422f80`, cmpunlocker
`8b6c556` and esp32-ga100vfi `37d14e9`. None supplies a new independently
qualified executable fuse field.

The current planner exposes **24 profiles: 12 operational/offline candidates
and 12 zero-operation review-only profiles**. The additional review quarantines
cover a reported per-specimen TPC RECONFIG record, an FF speed-select proposal,
and conventional row-remapper, VGX, OpenGL and TTU/poison coordinates. They
emit no operation and are absent from the compiler and runtime allowlists. The
seven execution-admitted classes therefore do not expand merely because a
newer public repository names another field.

The current execution artifact is sealed v3. V2 is explicitly refused, the
compiler and runtime agree on rows `222..487`, and arming must reproduce the
entire held 512-row image exactly; changing a prefix, IFF interval, suffix or
tail cannot be rebound. The MAIN/RIR capture is helper-serialized, never
hardware-atomic, and a current certificate must explicitly carry
`hardware_atomic_snapshot=false`. The public two-step inert-then-arm idea is
available only as a non-executable transaction trace. The userspace
`resource0` ownership/bind race remains unresolved, so these controls harden
offline review but do not electrically qualify live OTP.

The experimental cmpunlocker `91a7b060` two-ended Gen3 → E1/equalization →
Gen4 ladder is a runtime validation strategy, not fuse mapping. Planning still
requires specimen-bound topology, dependency and prefix proofs, followed by
independent cold validation. See the controlling reconciliation in
[`../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md`, Section 55](../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md#55-2026-11-28-final-440-hardening-and-release-closure).

## Superseded 2026-11-26 source addendum

The body below preserves the immutable 2026-11-23 artifact chronology. The
current post-4.2 source has 18 candidate profiles: 12 physical/comparison
profiles and six zero-operation review-only profiles. Only seven independently
allowlisted FF profile classes are accepted by both the v2 compiler and
runtime. The former global-NVLink execution class has been removed: its three
bits describe global IOCTRL groups, while a separate 12-bit per-link plane and
the CMP board path remain unqualified. SS0, SS1/IMLA4, conventional DP, ECC,
NVENC and per-link NVLink are first-class review outputs, not silently omitted
and not executable.

Candidate output is available as canonical JSON, one-document JSONL, a marked
text wrapper and canonical-JSON bytes; the `.bin` transport is not an OTP-native
bitstream. `170HX-XRAY/UNLOCK_PLAN.md` is checked against planner, compiler and
runtime registries so profile/stage/format/goal drift fails tests. The exact
current correction and certainties are recorded in
[`xray-followup-planner-nvlink-nvenc-report-2026-11-26.md`](./xray-followup-planner-nvlink-nvenc-report-2026-11-26.md).

Snapshot: 2026-11-23 (Europe/Rome)  
Status: exact-current candidates and 28 experimental v2 manifests exist; every
manifest remains `execution_authorized=false` and no real OTP result is claimed  
Primary rule: a target value is not a programming plan

The controlling live input is the immutable v3.6.1 four-card native observation
bundle; the current offline/software release is XRAY 4.0.0. Its controlling
planning inputs are the exact-current 11-profile XRAY candidate and
[`170hx-xray-otp-v2-manifests-exact-current-v4.0.0-2026-11-23/`](./170hx-xray-otp-v2-manifests-exact-current-v4.0.0-2026-11-23/).
The matrix was emitted by compiler 0.4.0, and the controlling 552-entry aggregate
is [`170hx-xray-complete-read-plan-bundle-v4.0.0-2026-11-23/`](./170hx-xray-complete-read-plan-bundle-v4.0.0-2026-11-23/). The
compiler/backend path is implemented and host-tested; electrical source and
pulse qualification, a fresh DSOV0 held-state specimen, real programming, cold
persistence, recovery and functional validation are not.

The final stock-state functional baseline is
[`170hx-xray-ai-ws-diagnostics-v4.0.0-final-2026-11-23/`](./170hx-xray-ai-ws-diagnostics-v4.0.0-final-2026-11-23/),
`full.json` SHA-256
`3a6ec00360178ea545fd3e8dee03dfa4b7e41fa9514b147ff73fa5a2dceb2b87`.
It completes four-card bandwidth, bidirectional P2P, topology-selected GDS and
media checks, but is a before-change baseline rather than evidence that any
proposed permanent target is stable.

## Current geometry model

Use five separate symbols:

- `S`: empirical shared FF/IFF scan origin. `S=222` is **95%** as a GA100
  empirical hypothesis across five raw cards; **0%** as an official descriptor fact.
- `F`: first free/append candidate after classifying the complete observed FF
  history. It is per card and changes after every append/invalidation.
- `B`: first active type-1/IFF command candidate for the qualified row view.
  `B=488` is **99% on the five locked cards**, not a universal constant.
- `L`: live `IFF_RECORD.LAST`; `L=507` on those cards. It excludes the observed
  spent all-one tail.
- `E`: candidate merged-macro/physical address maximum. `E=511` is **85% empirical**
  and **0% as an authoritative GA100 descriptor fact**.

Observed locked cards:

| specimen | occupied FF | `F` | `B` | zero gap | active IFF | tail |
|---|---|---:|---:|---:|---|---|
| `ai-ws 01` | 222–295 | 296 | 488 | 192 | 488–507 | 508–511 all ones |
| `ai-ws 41` | 222–296 | 297 | 488 | 191 | 488–507 | 508–511 all ones |
| `ai-ws 82` | 222–297 | 298 | 488 | 190 | 488–507 | 508–511 all ones |
| `ai-ws c1` | 222–296 | 297 | 488 | 191 | 488–507 | 508–511 all ones |
| Danylo before | 222–293 | 294 | 488 | 194 | locked comparison 488–507 | 508–511 all ones |
| Danylo after | 222–309 | 310 | 488 | 178 | locked comparison 488–507 | 508–511 all ones |

Do not stop after eight zero rows. Do not use fixed row 487 as a universal FF
end. The conservative Danylo writer stops at 486; evidence that row 487 is
universally allocatable is **0%**.

## Record model

For ordinary FF records, the observed grammar is:

```text
data[31:16] | block[15:6] | type[5]=0 | chain[4:0]
```

Later reachable records for the same `(chain, block)` win. Every planned update
must preserve untouched neighbor bits in the 16-bit block payload. Chain zero,
chain `0x1f`, all-one invalidation, bit-5 type transitions and unknown forms are
not interchangeable and must remain explicit.

For IFF, the opcode is the low five bits. `INVALID=0x1f`; with mandatory type bit
5 set, the low six bits are `0x3f`. Public references using `0x1f` and `0x3f`
can therefore refer to the same encoding. This reconciles one apparent conflict;
it does not validate every public parser.

## Evidence object required before planning

A planner input must contain all of:

1. exact specimen identity and an independently recorded artifact hash;
2. two coherent, complete `0..511` locked-controller MAIN passes;
3. two coherent, freshly acquired eight-word RIR passes;
4. entry/exit DSOV, EFP, DFP, bypass, SBFE, `EN_SW_OVERRIDE`, software fusing,
   `IFF_RECORD`, DEBUG/RWL, controller, CRC and privilege state;
5. explicit row-view/plane label;
6. ordinary and exceptional FF classification from `S` through `B-1`;
7. strict IFF decode from `B` through `E`, including spent tail;
8. conventional primary/redundant/RIR decode for every touched alias;
9. physical-defect, policy/floorsweep and effective-runtime layers kept separate;
10. VBIOS/PROM hash and current firmware/driver policy.

Unknown or absent data is fatal. It never defaults to zero. This specifically
rejects the current Ethan planner's missing-defect-key behavior.

## Candidate construction

For each desired logical field:

1. name the exact consumer and every alias of the containing 16-bit FF block;
2. state coordinate confidence, source and whether the map was functionally isolated;
3. derive the target from this card's known-defective/populated/routed topology;
4. prove that every `0→1` OTP delta implements the desired last-wins value;
5. reject every `1→0` request and every supposed “restore” that depends on erasure;
6. append on a clone only; rescan `F`, `B`, `L`, `E`, live IFF commands and tail;
7. replay FF, conventional/RIR and IFF consumers after every proposed prefix;
8. enumerate intended, incidental and unknown alias changes;
9. prove reserve/collision policy on the final physical image, not a stale count;
10. bind the candidate to identity, input hashes, decoder/map revision and review.

A later record can logically restore an option value but cannot erase OTP history,
recover capacity or repair a malformed/terminating record. Call it logical option
restoration, never physical rollback.

## Prefix safety and power loss

The final image is insufficient. For `n` proposed records, validate all `n+1`
states: baseline and every prefix after records `1..k`. At each prefix require:

- strict FF/IFF structural validity;
- known-defect floors preserved;
- no neighbor/alias change outside an explicit allowlist;
- boot-critical identity and memory topology not internally inconsistent;
- a documented cold-reset outcome/recovery class;
- sufficient remaining shared capacity after spent rows;
- journal state that can distinguish not-started, uncertain, verified and stopped.

Never automatically retry an uncertain pulse. Immediate same-plane readback cannot
prove cold latching; cold verification cannot compare unlike active-IFF planes as if
they were immutable OTP.

## Feature strategies

### 80 GiB HBM

Likely FF fields, with current coordinate confidence:

| field | chain/bit | confidence | qualification |
|---|---|---:|---|
| `FBIO_DISABLE` | C1 bit 83, width 24 | 95% | Danylo persistent block/shadow corroboration |
| `FBPA_DISABLE` | C1 bit 107, width 24 | 95% | same |
| `FBP_DISABLE` | C1 bit 307, width 12 | 98% | strongest raw correlation/replacement evidence |
| `ROP_L2_DISABLE` | C1 bit 319, width 24 | 95% | required topology closure |

Strategy: target each disable mask no lower than the corresponding known-defective
mask and close FBP/FBPA/FBIO/ROP-L2, HBM population, NoC/routing and VBIOS training
together. Danylo proves latched targets, not 80-GiB functional access. Required
validation includes 80-GiB enumeration, address-strided full-memory writes/readback,
ECC-disabled and ECC-enabled passes where applicable, HBM error telemetry and cold
repetition. “Eight usable FBPs × 10 GiB” remains a model until tested.

### More SMs

| field | coordinate | confidence | qualification |
|---|---|---:|---|
| `GPC_DISABLE` | C1 bit 131, width 8 | 97% | option width and persistent result agree |
| `TPC_GPC0..7_DISABLE` | C1 bits `187+8*g`, width 8 each | 93% | corrected physical defect sources required |
| `PES_DISABLE` | C1 bit 251, width 24 | 91% | topology-dependent |
| `ROP_L2_DISABLE` | C1 bit 319, width 24 | 95% | coupling must remain valid |

Strategy: never target zero by default. Target known-defective masks, preserve TPC
RECONFIG as a separate volatile policy layer, and validate GPC/TPC/PES/ROP-L2 routing.
The older “four fewer SMs” observation is per-card RECONFIG arithmetic, not an
architecture law. Post-change testing must compare reported SM count with a kernel
that actually schedules work across every SM; current `dev-boz` has two paths that
can return success without proving complete SM coverage.

### PCIe Gen4 x16

Known candidates:

- `PCIE_MAGIC_BITS_D` block 47, logical bit 3/direct bit 25: 97% coordinate
  confidence for the Gen4 speed-disable bit;
- boot Gen23/Gen3 disables in block 49 bits 6/7: 96%;
- `DISABLE_GEN3_SPEED` block 39 bit 9: 99% for the tested stock `0x0782`
  baseline; an isolated cold-boot sequence falsified bit 1 alone, then restored
  bit 1 and cleared bit 9 (`0x0782 → 0x0582`) with the option reading zero;
- lane-disable option/defect/status plus board/root-port/equalization policy.

There are conflicting whole-word outcomes. One bit-25-preserving route reached
Gen4 with `MAGIC_D=0x14680000`. The newer Danylo 2026-11-21 package reports an
exact `0x00200000` route exercised on eight 8-GB cards: six trained x16, two x8;
reported one-direction bandwidth was about 25.62/26.38 and 12.82/13.21 GB/s,
with full-buffer plus 60-second simultaneous transfers and no new AER/Xid. Raw
logs and long/cold soak evidence were not supplied, so this is strong named-bench
evidence, not a universal semantic map. Its historical exact profile clears bits
19/22/25/26/28 and both old Gen3 candidates, including aliases its planner does
not fully explain; the block-39 `0x0580` target is now superseded and must not be
copied. RAY therefore models two dated profiles: (A) isolated known bit25,
boot gates and runtime PHY/retrain while preserving extra bits; (B) Danylo's exact
whole-word profile only on a matching baseline. Neither word is a universal target.
Both endpoints' LnkSta, width, pinned bidirectional bandwidth, AER/Xid and soak
must be validated; `nvidia-smi` can cache an older generation.

### NVLink

Global `NVLINK_DISABLE` is C1 bit 368 width 3 at 94% coordinate confidence. It is
not the 12-link/PTOP topology or per-link disable map, whose physical coordinate
remains 0%. The four 2026-11-23 cards directly show global option/status `7/7`,
per-link option/status `0/0`, and PTOP link count `12`, proving these are distinct
planes. A plan also needs per-link defect/control/status, MINION bootstrap/firmware,
bridge/power/routing, the board's missing U11 3.3-V clock and terminations/resistors,
ROM/VBIOS policy and peer training. Clearing three global bits is at most one
prerequisite. Require peer enumeration, MINION/training logs, bidirectional NVLink
traffic and error counters; PCIe P2P is not NVLink proof.

### ECC

Conventional aliases `ECC_EN` and `ECC_EN_CONTROL` at primary/redundant rows 6/7
bits 28/29 are 99% as alias coordinates; feature sufficiency is unproved. The old
claim that no matching FF half “proved no FF backing” is invalid: no backing was
identified in the mapped/differential subset, while the physical FF/IFF coordinate
remains unconfirmed. Plan primary,
redundant, RIR, feature-override/readout, InfoROM/VBIOS and per-memory-domain policy
together. Success requires correctable/uncorrectable injection and OS telemetry, not
an `nvidia-smi` enabled flag alone.

### MIG

`SW_SMC_DISABLE` conventional rows 14/15 bit 11 is 99% as an alias coordinate, not
as a recipe. All four 2026-11-23 cards already read `SW_SMC_DISABLE=0` while
SYS_PIPE option/status is `0xfe`; one die additionally has
`SYS_PIPE_DEFECTIVE=0x80`. This directly disproves SW_SMC-zero sufficiency and a
universal target-zero policy. MIG also depends on SYS_PIPE/GPC-to-engine topology,
DevInit scratch policy, GSP/driver engine databases/profiles, free partitionable
memory, VBIOS, isolation and reset behavior. A later create/destroy screenshot is
60–70% behavioral evidence but only 5–10% mechanism evidence. Defer permanent
changes until software policy is reproduced and the exact conventional/RIR state is
understood.

### NVDEC, NVJPG, NVENC and OFA

The option/status fields exist, but their physical FF coordinates are 0% in the
validated catalog. The strongest raw 2026-11-21 artifact on a converted
20b5/80-GiB/126-SM/Gen4-x16 card reports NVDEC count zero/all codecs unsupported
and NVJPG hardware `ARCH_MISMATCH`; later screenshot/prose claims are only 15–25%
behavioral evidence and below 10% mechanism evidence. The four-card live survey
also shows NVENC option/defect `0/0` but status `3`, direct proof that obvious input
planes are insufficient. Inventory option, defect, control, high-security/power
gates, PTOP discovery, ucode/security revisions and firmware exposure; do not invent
coordinates from repeating patterns or another architecture, and emit no burn.

### A100 identity and VBIOS

`DEVIDA` C2 bit 593 width 16 is 98%; `DEVIDB` C2 bit 609 width 16 is 96%. Identity
burn, signed ROM compatibility and recovery form one migration, but SS0/SS1 software
floorsweep is separate. See
[`goals_a100_conversion_sm_unlock.md`](./goals_a100_conversion_sm_unlock.md).

### OC/frequencies

The `a100-oc` ROM editor reproducibly modifies one supplied A100 20b5 image, but its
validator is weaker than the canonical VIX loader, it accepts invalid power ordering,
and fixed offsets are gated only by device ID. The live `ga100_oc` utility is runtime
RM clock control hard-coded to GPU0; it is neither OTP nor flash persistence and can
return zero after rejected writes. Keep ROM transformation, runtime offsets and fuse
planning as separate classes. No bin/Vmin/clock fuse burn is justified.

## Execution gate—implemented experimentally, not electrically qualified

XRAY 4.0.0 has a deliberately narrow userspace v2 VFI-append executor. Manifest
compiler 0.4.0 emitted the controlling matrix, and packager 0.3.0's relocatable complete
bundle binds all 44 candidate profiles to its 28 admitted manifests.
The executor
accepts sealed manifests for seven independently admitted profiles, recomputes their
baseline/candidate semantics, enforces exact identity and image binding, journals
each state transition, and keeps `execution_authorized=false` until the explicit
live authorization path. The 28 owner-card/profile manifests were compiled and
verified offline.  This is implementation and host-test evidence, not evidence
that one electrical pulse is safe or that any fuse has been programmed.

The production observation helper remains read-only by construction: ABI 5 has
no WDATA, program-command, GPIO, or timing ioctl.  The experimental executor uses
a separate, tightly bound userspace access path; a generic kernel MMIO-write
interface was not added.

A real execution requires, in order:

1. independently reviewed, signed/hash-bound plan;
2. exact baseline re-capture immediately before action;
3. a fresh held `DSOV=0`/qualified VFI specimen, exclusive card ownership, and
   independently measured electrical program-source voltage/current/timing;
4. complete gate matrix and safe controller state;
5. durable intent journal before each physical action;
6. exact old-row/read-route check;
7. one intended monotonic operation with no automatic retry;
8. immediate readback and controller cleanup;
9. full two-pass MAIN plus fresh two-pass RIR capture;
10. controlled cold cycle, like-plane comparison and functional validation.

The legacy v1/readiness interface still refuses execution.  The v2 path is
reachable only through a sealed, exact-current manifest and its explicit gates;
it has been exercised through compile, verification, preflight, refusal, journal,
fault-injection, and receipt logic on host tests.  It has **not** crossed the
hardware programming boundary.  Therefore no profile is authorized for an owner
card and no generated manifest is an authoritative burn instruction.

## Current hard blockers

- official GA100 descriptor/bounds absent;
- row 487 universal allocation status absent;
- complete exceptional FF semantics and duplicate RIR precedence absent;
- card-specific field/alias/dependency closure incomplete;
- qualified program-source electrical/timing evidence incomplete;
- prefix-safe recovery not proven;
- no independent electrical/live/cold qualification of the experimental executor;
- no held `DSOV=0` owner-card capture bound to a candidate session;
- no raw functional proof for the proposed owner-card targets.

## 2026-11-28 controlling update

The execution section above describes an older v2 boundary. Current XRAY 4.4.0
uses candidate planner 0.6.0, compiler 0.6.0, release bundler 0.6.0 and backend
1.1.0. Only sealed manifest v3 is current. The planner contains 24 profiles per
card: 12 operational/offline and 12 zero-operation review-only; exactly seven
classes are admitted by compiler and runtime.

The current model refuses every changed `(chain, block)` missing from effective
replay, enforces complete 512-row armed-image equality, rejects unknown policy
keys and monolithic A100 sessions, and admits only density-scaled
64/80/96-GiB target classes. The logical NVJPG/OFA pair remains inseparable but
is physically two sequential appends with an unavoidable asymmetric prefix; it
is never described as hardware atomic. RECONFIG, speed-select, conventional
ECC/DP/remapper/VGX/OpenGL/TTU, SS0/SS1, NVENC and per-link NVLink claims remain
zero-operation review evidence.

The final four-card replay produced 96 candidates, 576 per-profile plan/image
files and 28/28 independently verified sealed-v3 manifests. All are explicitly
unauthorized. New blockers added by the hardened contract are kernel ownership
of the irreversible transaction and electrical qualification of the complete
pulse/source sequence; module reload cannot prove cold controller recovery.

