# Goal: evidence-driven, per-card voltage-glitch tuning

## 2026-12-13 reported 71-card aggregate

The owner supplied an unattributed community summary of 71 reportedly
unlocked cards with Goldilocks settings for 69. The
[dated audit](goldilocks-71-card-field-report-2026-12-13.md) preserves every
disclosed group, the suggested exact tuples and width orders, and the
internally consistent SM/yield arithmetic. Failed attempts, 24 other settings,
per-card waveforms, and source identity are absent. The disclosed groups
establish at least 45/69 with `p=1,d=0`, not a proven exact 45/69 total; no
success probability or transferable optimum follows. Keep this as an opt-in
search prior and retain the same-card waveform and stop criteria below. XRAY
does not implement a live sweep or a lossless import for these short tuples.

## 2026-12-10 source and wiki refresh

The [dated source review](../../docs/UPSTREAM_RECONCILIATION_2026-12-10.md)
and [complete 138-page wiki index](cmp-wiki-voltage-search-index-2026-12-10.md)
supersede the old *current pin* statements below. New CiMP `ac5d30e` cycles
a narrow slow-edge timing neighborhood, prunes reset-overlap stalls and caps
hot-partial retries; its tests are deterministic simulator tests, not measured
reboot savings. Console `5575e2d` adds VRM receipt checks and software timing,
but its hardware-alarm push2/push3 is still only a port plan, its boot ledger
is not per-card durable authority, and its tolerance of repeated poison is
not XRAY policy. ESP32's Gen1 retrain-time suggestion is explicitly
unmeasured. Dalzyu's implementation has not changed since December 1.

The wiki's newest underlying reports emphasize fixture and waveform
measurement: a December 8 bad-ground diagnosis, a December 6 width reduction
that avoided PMBus collisions on one card, a slow single-pulse ramp on another,
and partial CRC `0x57`/`0x75` as a bounded search clue. A responding I2C device
does not prove a good common ground. Candidate strategies should be compared
only on the same card/fixture/VRM/firmware, with per-shot measured NVVDD trough,
reset edge, actual applied width, boot/first-shot state, link/controller and
full CRC/DSOV/PLM status. XRAY now stops on any readable non-`0x55` CRC even
when DSOV remains one; it does not automatically keep probing a partial state.

Priorities for the next physical campaign are: verify ground and fixture
continuity; measure requested versus applied waveform; run a bounded fixed
baseline; compare center-out/adaptive, trough-hunter and single-pulse
heuristics on immutable per-card traces; then conduct a randomized,
budget-bound same-card A/B trial. Report attempts, wall time, reset/link loss,
partial states and held Goldilocks separately. No current source establishes
a universally faster mV, delay or width tuple.

## 2026-12-06 live wiki recheck

The [lab-results page at revision 2685](https://cmp.wiki/w/index.php?title=Voltage-glitch_unlock:_lab_results_and_fuse_findings&oldid=2685)
was last edited on 2026-11-27. It is newer than the local 2026-11-21 wiki
mirror but older than the December CiMP/ffcalc work. Its seven-card fleet
status and “proven” tags are dated lab reports, not independently retained
same-die MAIN/RIR, journal or workload proof.

The page adds four campaign observations worth preserving as **card-specific**:
card C's winning commanded voltage differed from its measured NVVDD trough by
about 60 mV; the first shot after boot had a different VRM ownership state;
card H's later CRC `0x57`/`0x75` partials mapped block reads while DSOV stayed
1; and card G's option-shadow sentinel at `0x820410` read zero before SENSE in
a reported genuine DSOV=0, CRC=`0x55` hold. A zero sentinel alone is therefore
not a sufficient poison classifier. Check the same-frame DSOV, CRC, PLM,
FUSECTRL, controller, link and capture state before interpreting it.

Card E's reported push3 hit used a restore write in flight across PEX_RST
release. This supersedes the blanket exclusion of all such overlaps in the
older timing pipeline below. It does **not** make an overlap waveform portable
or safe: any future hardware adapter needs an exact board/VRM/firmware profile,
measured release and rail rise, qualified NVVDD sense lead, first-shot state,
and a separate owner-reviewed reset-overlap experiment. XRAY still stops and
preserves the first partial frame; the lab's later-shot continuation is not
imported into its automatic campaign policy.

## Controlling 2026-11-28 upstream addendum

The current fetched public pins relevant to this goal are pico console
`e9e9a33`, darkmaniac `f422f80` and esp32-ga100vfi `37d14e9`. Newer dates raise
review priority, not truth. The console adds campaign ergonomics and a two-step
programming concept, but it can still turn read failures into apparently free
rows, bypass reserve/plane gates in some paths, re-enter after abort and perform
cleanup after a timeout. Those behaviors are rejected rather than copied.
Esp32's monotonic-bit check is a conservative policy, not proof of physical FF
last-record semantics, and its real-row canary remains unacceptable.

No delta establishes a transferable Goldilocks tuple or changes the rule that
a candidate is per-card, per-boot and per-waveform. A successful classifier must
still preserve the same frame for exact 512-row, gate and RIR evidence. The
inert-then-arm model is trace-only and cannot reach live execution. No new
public fuse coordinate is promoted to execution, and there is still no held
owner-card `2080` specimen in the retained evidence. See
[`../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md`, Section 55](../CMP170HX_8GB_VFI_FUSE_RESEARCH_RUNBOOK.md#55-2026-11-28-final-440-hardening-and-release-closure).

## Superseded 2026-11-26 source addendum

No later planner or report change promotes a classifier hit into write
authority. The current `full-report` path is deliberately workload-free, while
`full-report-bench` is a separate diagnostic campaign; neither generates a
glitch pulse. A held `2080`/DSOV0 specimen remains a distinct requested capture,
and every permanent target remains bound to that specimen and session. The
NVLink/NVENC/planner correction is recorded in
[`xray-followup-planner-nvlink-nvenc-report-2026-11-26.md`](./xray-followup-planner-nvlink-nvenc-report-2026-11-26.md).

Snapshot: 2026-11-23 (Europe/Rome)  
Current best public bases: `dalzyu/pico-ga100vfi` 2026-11-20,
`darkmaniac7/cmp170hx-8gb-vfi-tools` 2026-11-22, and
`portz3r0/pico-ga100vfi-console` 2026-11-23

XRAY 4.0.0 can consume the successful window only after the glitch controller
has produced it. The retained exact-current live baseline was acquired by
RAY 3.6.1; it is not a glitched specimen. A live execute precondition requires
a fresh (at most 300 s) native same-function DSOV0 Level-3 capture with two
MAIN and two RIR passes.
The current complete package records glitch-read as unavailable with
`fabricated=false`; migration and authorization do not convert the stock
`20c2` evidence into a held `2080` specimen.
An LLM may rank the next bounded `(VID, delay, width)` proposal from immutable
telemetry, but it must not classify success by writing EN_SW, widen limits,
select an OTP profile, or authorize a pulse.

## What the search is actually optimizing

The target is a same-frame conjunction, not a voltage:

- DSOV sampled as zero;
- both CRC halves clean (`0x55` on observed GA100s);
- all required privilege masks open;
- controller readable/idle rather than BADF/BAD0 poison;
- row-0/FPF and stable option sentinels intact;
- intended blank target and exact card identity still valid;
- reset-release and PMBus actions occurred at the recorded times;
- no classifier write contaminated the state before it was preserved.

Any one of these alone can be a fake. `DSOV=0,CRC=0` is normally an over/poison
class, not Goldilocks. PCIe loss is not automatically “too deep”; it can be a timing
island, controller-off latch or reset-release error.

## Date-weighted findings

1. Current `dalzyu/pico-ga100vfi` commit
   `8be8296afe2a8a62a9d6ab76f641567f96b0323f` implements a three-dimensional
   adaptive search over PMBus voltage code, delay and pulse width. It uses coarse
   timing clusters, local refinement and a per-arm particle model
   ([`ADAPTIVE.md:20`](../research-sources/pico-ga100vfi/docs/ADAPTIVE.md#L20)).
   Its only documented live 3-D run hit at the seed timing on attempt 9; the large-
   delay success tables are simulations, not fleet proof. Confidence: **95% that
   the implementation exists; 50% that its priors transfer to another card**.
2. The 2026-11-22 difficult-card corpus reports material per-card differences,
   thousands of attempts on some cards, useful one-VID dither on one case, timing
   windows out to roughly 300–465 µs, and commanded-versus-measured NVVDD offsets.
   These are bench reports, not universal constants. Confidence: **75–90% for the
   named observations; below 50% for transplanting any tuple**.
3. PMBus integer-mV flags are not independent analog values: the relevant controller
   code step is 6.25 mV. Group and model by the actual echoed/encoded value.
4. A PMBus write measured about 47 µs in one timing firmware while another scheduler
   assumed 36 µs. A blocking write that crosses reset release can shift PEX release by
   tens of microseconds and manufacture a false “edge.” Hardware-alarm/SRAM release
   work reduced this on that bench; it still requires local measurement
   ([`MEASUREMENTS.md:7`](../research-sources/darkmaniac7-cmp170hx-8gb-vfi-tools/docs/MEASUREMENTS.md#L7)).
5. Width requests below one PMBus transaction collapse to the same effective width.
   Do not train an LLM/model on requested values when firmware echo shows the same
   applied waveform.
6. The stock current `dalzyu` classifier writes `EN_SW_OVERRIDE=1` on every shot
   ([`classify.py:80`](../research-sources/pico-ga100vfi/host/ga100vfi/classify.py#L80)).
   This is useful as one writability test but contaminates a persistence search. The
   newer difficult-card runner makes it opt-in. Passive classification should be the
   default.

## Dimensions to model

At minimum:

| dimension | why it matters | representation |
|---|---|---|
| PMBus dip code / measured trough | threshold and rail response | actual code plus measurement/uncertainty |
| reset-relative dip start | fuse-sense overlap | measured/echoed microseconds, not CLI intent alone |
| pulse width | duration and PMBus transaction floor | applied width |
| pulse count and gap | repeated disturbance/recovery | exact timeline |
| restore voltage/slew | controller-off and link recovery | actual code, mode and status |
| reset-release time | changes the experiment itself | hardware timestamp and jitter |
| temperature/time since boot | leakage and drift | per-shot sensor and elapsed time |
| VRM state/config | locked controller may ACK/discard | write-protect/config/readback |
| fixture/probe state | a measurement lead changed crash threshold on one card | categorical fixture ID |
| prior shots/reset history | poison and EN_SW can persist in-session | monotonic boot/shot counter |

Never mix cards or physical fixtures in one response model without a card/fixture
random effect. Never use another card's winning point as a presumed-safe starting
point; it is at most a prior for a bounded, shallow-first search.

## Outcome taxonomy

Use raw values plus a derived label:

| label | minimum condition | treatment |
|---|---|---|
| `under` | DSOV=1, CRC=0x55, controller/sentinels healthy | voltage/timing missed; valid negative |
| `warm` | CRC near an observed successful code such as 0x75/0x57 | heuristic neighbor only; no architectural meaning |
| `crc_fault` | other readable non-clean CRC | valid disturbed sample if controller/sentinels healthy |
| `partial` | DSOV=0 but conjunction incomplete | stop/preserve by default |
| `goldilocks_candidate` | full passive conjunction | stop/preserve; then independent gate matrix |
| `over_zero` | DSOV=0 with CRC/masks zero | poison/over, not success |
| `poison` | BADF/BAD0, stuck busy or hidden sentinel failure | end boot; no automatic scoring/retry |
| `lost` | BAR/PCI inaccessible | unknown mechanism until VRM/reset/link evidence explains it |
| `controller_off` | VRM OFF/CML or implausibly low VOUT | power-cycle recovery only on observed bench |
| `mistimed` | reset release outside declared tolerance or write crossed release | exclude from model |
| `no_dip` | VRM ACKed but did not apply command | exclude; repair setup |

CRC “genealogy” is a learned local classifier, not a decoded distance metric. Give it
less weight than a full same-frame conjunction and allow it to be card/firmware-
specific.

## Recommended search pipeline

1. **Preflight each boot.** Verify identity, fresh-boot state, VRM unlock/config,
   commanded-versus-readback behavior, controller/CRC/sentinels, temperature window,
   exact firmware/source/plan hashes and reset-release instrumentation.
2. **Start shallow.** Establish a healthy under region and the first disturbed edge
   without crossing known controller-off/poison conditions. Treat voltage as PMBus
   codes, not arbitrary millivolts.
3. **Calibrate timing.** Reject *unprofiled* PMBus writes spanning PEX release.
   An explicit reset-overlap experiment must bind the exact firmware/board,
   measure effective release, write duration and actual NVVDD rise, and retain
   its own stop policy. A commanded voltage is not the measured trough.
4. **Explore 3-D.** Use space-filling delay/width arms plus local CRC-guided refinement;
   keep a nonzero probability of broad exploration to escape decoy/lost islands.
5. **Temperature/fixture control.** Gate the shot to a recorded temperature band and
   do not silently attach/remove an NVVDD lead mid-model.
6. **Stop on the first partial/candidate.** Save telemetry before any SENSE, write-back,
   reset, park or new shot. The next action is evidence preservation, not optimization.
7. **Independently verify.** Read the expanded RAY gate matrix in the same powered
   state. A public five-check result is necessary but not sufficient for programming.
8. **Record negative controls.** Known harmless/no-dip and clean-under shots expose
   serial, timing and classifier bugs.

## LLM/agent workflow

An LLM should propose the next *bounded batch*, never directly fire an unconstrained
shot or classify success from prose. Its input should be normalized immutable JSONL,
and its output a reviewed plan with:

- exact allowed parameter bounds and cardinality;
- reason for each candidate point;
- expected information gain/which hypothesis it distinguishes;
- stop conditions and maximum attempts per boot;
- required recovery state;
- hash of the telemetry prefix used.

The deterministic runner validates bounds, plan hash, identity, temperature, timing,
VRM state and stop rules. It must refuse unknown exits or malformed telemetry. The
LLM never gets authority to sense, arm, burn, retry poison, power-cycle a preserved
candidate or run an `on_hold` hook.

### Suggested model features

- quantized PMBus code and distance from per-arm under/disturbed edges;
- delay/width cluster and applied pulse timeline;
- temperature and elapsed time;
- previous outcome within the same boot;
- reset-release error and first-shot flag;
- VRM readback, controller status and fixture ID;
- categorical CRC, DSOV, PLM and sentinel states rather than one scalar score.

Use hierarchical/card-specific posteriors. Down-weight the first shot of a boot where
bench evidence shows different release timing. Keep all lost/poison/controller-off
samples but do not order them on a single “depth” axis without mechanism evidence.

## Telemetry contract

Each line should contain:

- host/card/slot/firmware/source hashes and monotonic boot/shot IDs;
- full requested command and firmware-echoed/applied values;
- PMBus configuration/readbacks, status word and measured NVVDD if qualified;
- reset assertion/release timestamps and scheduler jitter;
- temperature, fixture/probe state and elapsed time;
- PCI reachability and raw controller/DSOV/CRC/PLM/sentinel values;
- `EN_SW_OVERRIDE` before/after and whether any classifier write ran;
- raw serial response including NACK/split-response state;
- outcome label plus every predicate used to derive it;
- recovery/park/power action and end-of-run marker.

Telemetry contains card serials and possibly local paths. Keep the canonical local
copy private; create an explicitly redacted export rather than uploading by default.

## Stop and recovery rules

- Goldilocks/partial/DSOV0 stall: hold and preserve; no more shots.
- BADF/BAD0/hidden sentinel change/stuck controller: end the boot.
- controller OFF/CML or implausibly low VOUT: end and use the established cold-power
  recovery; do not keep commanding it.
- no-dip/mistimed/split-NACK: do not score; fix the experiment.
- lost link: keep PMBus control only according to a pretested recovery path; never
  assume the card is merely over-glitched.
- GFW not ready: do not pulse reset merely to accelerate a loop.

## What success does not authorize

A tuned candidate does not establish EFP, DFP, secure WDATA policy, SBFE, program
source, pulse timing, payload correctness, FF/IFF capacity, RIR state, prefix safety
or recovery. It is an input to the separate persistent-DSOV and permanent-planning
goals, not permission to burn.

## 2026-11-28 controlling update

The final freshness pass revalidated pico-ga100vfi `8be8296`, the console
`e9e9a33`, ESP32 `37d14e9` and all other retained branches; none moved after
the detailed audit. No new universal timing tuple or success predicate was
found. The console's richer campaign controls and inert-then-arm proposal do
not repair timeout-as-absence, reserve bypass, abort/re-entry and cleanup
uncertainty; XRAY therefore retains only a trace-only transaction model.

XRAY 4.4.0 adds no glitch actuator. Its Level-2G branch remains pure read and
requires the full phenotype, not `2080` or `DSOV=0` alone. No live shot was
performed for release admission, so all electrical timing recommendations
above remain experiment design rather than measured owner-card parameters.

