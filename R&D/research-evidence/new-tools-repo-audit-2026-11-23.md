# Current GA100/CMP 170HX tools: adversarial, date-weighted audit

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


**Audit date:** 2026-11-23 (Europe/Rome)  
**Scope:** eight locally cloned repositories at the exact commits below.  
**Safety posture:** static review only. No firmware was flashed, no kernel module was loaded, no GPU was reset, no MMIO was performed, and no fuse controller was armed or written during this audit.

## Executive result

The useful pieces are now much clearer, but they still do **not** form one safe, complete fuse-burn stack:

1. The old GA100 TPC-ceiling bug—using a runtime/floorsweep mask as the physical defect ceiling—is fixed in the current `portz3r0` tree and is not present in the current `darkmaniac7`, `EthanZhangCN`, or `Zagitta` mappings. This correction is high confidence.
2. None of these repositories demonstrates a method that makes `DSOV=0` survive a cold power cycle without programming OTP fuses. Same-powered hold, `EN_SW_OVERRIDE` surviving one reset on one card, and pre-driver software overrides that are replayed after suspend are three different phenomena; none proves persistent DSOV.
3. The strongest current glitch work treats the search as at least three-dimensional (`v_dip`, `t_dip`/delay, pulse width), per-card, temperature- and fixture-sensitive. `portz3r0` supplies a real adaptive search framework; `darkmaniac7` supplies the stronger bench heuristics and release-timing lessons. Neither makes a “Goldilocks” classification equivalent to cold persistence or a safe burn.
4. No current audited tool provides all of: a provenance-controlled 512-row physical image, two identical passes, dynamic FF/IFF boundary discovery, a separately verified RIR image, controller-entry/exit state, immutable hashes, a plan bound to the exact card/image, safe partial-burn recovery, and cold readback. Any irreversible operation therefore still needs a stricter 170HX-RAY gate than these public tools.
5. The newest `portz3r0` console has an especially important remaining defect: its ordinary “full” FF path and planner still hard-code rows `222..487`. Its guarded reader can capture 512 rows, but the ordinary dump/planning service can omit rows `488..511`, does not capture RIR, and can propose an append past a real earlier IFF boundary.
6. `EthanZhangCN` contains a critical planner fail-open: absent defect keys default to zero, which can be interpreted as “unlock everything.” Its commit history also records multiple recent flow-breaking and burn-path corrections. It is useful evidence, not an acceptable irreversible executor.
7. `dev-boz` is useful post-unlock validation, but two SM-coverage paths overstate “every SM”: one raw test exits success with incomplete coverage, and another never compares observed SMs with the device count.
8. The claimed A100 conversion sequence remains a manually assembled theory plus repository claims. The audited code does not furnish a cryptographically bound, independently reproduced end-to-end artifact set proving device-ID fuse change, compatible A100 VBIOS, firmware acceptance, software SM enablement, and cold validation as one reproducible sequence.

**Bottom line for 170HX-RAY:** adopt corrected physical-defect addresses, full 512-address controller coverage, the adaptive/telemetry ideas, and the post-unlock tests; reject fixed row 487, fail-open defect defaults, one-pass dumps, ambiguous bit-5 terminology, unbound JSON plans, and any claim that a warm-reset survivor is cold-persistent DSOV.

## Exact source snapshots and temporal weighting

| Repository | Audited HEAD | Author/commit date | Temporal note |
|---|---|---:|---|
| `darkmaniac7-cmp170hx-8gb-vfi-tools` | `6d6f37dd8a099a73e042ab6e201ee7661845973b` | 2026-11-22 03:22 -06:00 | Very recent bench-oriented evidence; historical documents explicitly mark some older procedures superseded. |
| `dev-boz-cmp170hx-testsuite` | `c86cf87352e6f820cadb35338525e492da58863a` | 2026-11-21 20:47 +10:00 | Recent validation suite, not fuse-map evidence. |
| `EthanZhangCN-cmp170hx-final-crack` | `feb61e250b357cae5acd424a6685b2f27c1e806a` | 2026-11-21 13:27 +08:00 | Recent, but rapid self-correction history lowers trust in untested irreversible paths. |
| `matstatman-hbmmon` | `59735878cd99f80be185f3449856bdb09bb56f63` | author 2026-11-18 17:45 +01:00; commit 17:56 | Useful live telemetry; not a physical fuse decoder. |
| `Zagitta-gpu-unlock-3.0.0-beta` | `50c30a31f92f37d590bc0047c841cb42c22654c4` | 2026-11-19 00:46 +01:00 | Broad software-unlock implementation; no OTP planner/burner. |
| `clee-pico-ga100vfi-kb2040` | `1fe92d290150ef545ee2a93762759ff7091a0a42` | 2026-11-13 19:41 -07:00 | Board-port verification, not a demonstrated GA100 hit on KB2040. |
| `JosiahWhite-rp2040-glitch-tool` | `09f26ef2021dcc65792ff0bc074b07f55e3f378e` | 2026-11-12 17:54 -06:00 | Generic deterministic sequencer; no GA100 policy or analog validation. |
| `portz3r0-pico-ga100vfi-console` | `d89f072df481ce2c1215269b11af9296e89b24fe` | 2026-11-23 | Newest audited implementation. Five commits after `f21dfdf` change UI/documentation rather than the core classifier/planner: the TPC fix remains, the fixed ordinary FF range and mutating classifier findings remain. |

Recency is used as a conflict-resolution prior, not as proof. The hierarchy used here is:

1. current executable code and raw per-shot/per-card artifacts;
2. timestamped primary bench observations with a named reset domain;
3. current documentation that distinguishes measured data from inference;
4. simulations and code comments;
5. broad README success claims without raw artifacts.

A newer claim does not override an older oscilloscope or cold-cycle observation unless it measures the same signal under the same reset and power conditions.

## Reset-domain and DSOV-persistence findings

### What is and is not established

| State transition | Evidence in this audit | Correct interpretation | Certainty |
|---|---|---|---:|
| Same-powered, same boot session | `portz3r0` can intentionally keep the glitch-created state with `no_revert`; it rechecks the burn window after `SENSE_CTRL` (`docs/CONSOLE.md:193-198`, `host/ga100vfi/console/service.py:550-564`). `darkmaniac7` also has hold/park procedures (`docs/SWEET_SPOT.md:221-230`). | A volatile window can be held long enough for additional read/write preparation. This is not persistence across reset or power loss. | 95% |
| `PEX_RST` | `darkmaniac7/docs/MEASUREMENTS.md:43-57` reports that **`EN_SW_OVERRIDE`**, on one card, survived a particular `PEX_RST` A/B test. The diagnostic is explicitly `private recovered source (location withheld)`; `README.md:159-173` calls it an EN_SW test. | Evidence about one software-enable latch in one timing context. It is not evidence that DSOV itself persisted. | 80% for the narrow EN_SW observation; 0% as proof of DSOV persistence |
| Controller poison around reset | `darkmaniac7/docs/MEASUREMENTS.md:77-82` says a poisoned controller state sometimes survived `PEX_RST` and cleared on cold power. Newer runner notes/additions use an approximately 100 ms reset after GFW in contexts where that helps clear state (`README.md:25-31`). | Reset behavior depends on signal, timing, and controller phase. “PEX reset clears/keeps fuse state” is too broad to be valid. | 85% |
| FLR, driver reload, suspend/resume | `Zagitta/README.md:222-229,281-291` describes signed pre-driver writes and reapplication after suspend. | Persistence can be produced operationally by replaying software overrides. That is not a persistent DSOV fuse state. | 98% |
| Cold power cycle after glitch only | `darkmaniac7/README.md:41-53,98-105` explicitly separates glitch/read from the later burn and describes the glitch state as cold-volatile. `portz3r0/docs/CONSOLE.md:193-198` likewise treats power cycling as the way to leave/replay the session. | No audited evidence of cold-persistent `DSOV=0` without OTP programming. | 99% within audited scope |
| Cold power cycle after successful OTP burn | `darkmaniac7/README.md:284-304` reports separate burn outcomes with cold readback, but the burn tool is outside that repository's glitch-only scope. | OTP changes are the only cold-persistent mechanism evidenced here, subject to independent dump/readback verification. | 90% for reported cards; not a universal procedure |

### Direct contradiction resolved

`EthanZhangCN/README.md:105-106` says the DSOV state is lost on power-off **or PEX reset**. The first part agrees with the stronger evidence. The second part is overgeneralized: current observations show different latches and poison states behaving differently under differently timed PEX resets. Conversely, the `darkmaniac7` EN_SW survivor must not be promoted into a claim that DSOV survives PEX reset. The correct model is a per-register/per-latch reset-domain ledger, with cold power as the only accepted test of persistence.

### 170HX-RAY consequence

Record and display at least these separate events: PEX assertion, PEX release, FLR, secondary-bus reset, driver bind/unbind, GFW start/end, fuse-controller reset, `SENSE_CTRL`, runtime-power transition, and cold rail removal. Every before/after register claim must name its reset domain. Never emit “persistent” unless a cold-off interval and card-identity match are in the evidence bundle.

## TPC/GPC map: current bug status

### Corrected current mapping

The current `portz3r0` implementation reads per-GPC physical defect/option masks from:

`0x8205C8`, `0x820508`, `0x82050C`, `0x820514`, `0x820564`, `0x8205AC`, `0x820B84`, and `0x820B80` (`host/ga100vfi/fusedump.py:95-112,132-204,349-357`). It treats `0x820760` as a floorsweep/runtime mask and `0x820C38` as an effective/runtime status rather than as the defect ceiling. The fix entered in commit `ceb4ea9b5c9614e4e128a057f20e65f97d665de9` on 2026-11-22 with the explicit subject “fix TPC ceiling source.” At current HEAD `d89f072...`, the address correction remains present; the intervening commits are UI/documentation changes.

Independent current-tree agreement:

- `darkmaniac7/tools/vfi_snap.py:50,182-187` keeps the eight defect addresses separate from floorsweep `0x820760` and effective status `0x820C38`.
- `EthanZhangCN/utils/ga100_ff.py:75-110` uses the corrected per-GPC address set.
- `Zagitta/kernel/gpu_unlock/recipes.c:540-570` uses the corrected physical sources and declares a 9-bit GA100 fuse address space.
- `matstatman-hbmmon/hbmmap.py:53` reads effective TPC status for display; that is appropriate for live visualization but cannot establish a physical defect ceiling.

**Certainty:** 99% that the old source-address bug is fixed in these current trees; approximately 90% that the public register identity interpretation is complete, because the repositories do not provide an independently named authoritative register database in the audited changes.

### Remaining terminology error

`portz3r0/host/ga100vfi/fusedump.py:104-109,135-140` calls the direct option/defect registers “FF-region words.” They are direct register observations, not physical FF row coordinates. Mixing those namespaces is dangerous because a register address and an OTP record that eventually affects it are not interchangeable evidence.

### 170HX-RAY consequence

Maintain three topology layers and never silently substitute among them:

1. **physical defect/option source** (the eight corrected per-GPC registers);
2. **floorsweep/policy mask** (`0x820760` and related state);
3. **effective runtime status** (`0x820C38` and live unit observations).

The planner may propose a target only from layer 1 plus a decoded, provenance-verified FF image. Validation should compare all three layers before and after, explaining disagreements rather than collapsing them into one “TPC mask.”

## FF/IFF/RIR and burn-planning audit

### Cross-repository comparison

| Tool/tree | Main rows read | Dynamic FF/IFF boundary | RIR | Provenance / repeatability | Irreversible planner status |
|---|---:|---|---|---|---|
| `portz3r0` ordinary `fusedump`/console | Default `0..487`; planning service hard-codes FF `222..487` (`fusedump.py:1-29,373-405,449-463`; `console/service.py:139-140`) | No reliable physical boundary derivation; layout scans a fixed range and treats every nonzero row as occupied (`service.py:683-759`) | No | One-pass ordinary reader; writes EN_SW/CMD_READ and restores (`fusedump.py:234-276`) | **Not safe:** can omit `488..511` and append past an earlier type-1 boundary. |
| `portz3r0` guarded reader | Full 512, two matching passes (`guarded.py:128-187,204-286`) | Captures state relevant to IFF/SWIFF but does not make planner boundary universally correct | No | Strongest reader here: preflight plus restore and broad before/after snapshot; intentionally labels driver-bound capture `UNVERIFIED` (`guarded.py:1-15,247-286`) | Useful evidence acquisition, not a complete burn basis. It does not compare every captured snapshot field. |
| `EthanZhangCN/utils/ga100_ff.py` | `222..487` (`:57-71,187-193`) | Fixed 487 | No in active planner | One pass, no immutable full-image hash or entry/exit seal (`:128-132,187-193`) | **Fail-open bug:** missing defect keys default to zero (`:196-239`, especially `:210-218`). Plan execution is weakly bound (`:320-346`). |
| `Zagitta` | All 512 addresses (`kernel/gpu_unlock/fuses.c:190-228`) | Logs IFF start/last; capture happens after software unlock | No | Single controller pass and state restoration (`fuses.c:95-142`); no SWIFF/IFF provenance seal, second pass, or image hash | Diagnostic capture only; not a fuse-burn planner. |
| `darkmaniac7` | Focus is glitch classification/snapshot, not a complete OTP image | Not a burn planner | No complete integrated RIR capture | Good per-shot state/identity observations | Explicitly glitch/read only (`README.md:41-53,98-105`). |
| `matstatman-hbmmon` | Runtime topology/telemetry, not FF image | No | No | Live grouping plus temporary probe writes | Not a fuse planner. |

### The row-487 and bit-5 contradictions

`portz3r0/host/ga100vfi/console/service.py:762-782` describes bit 5 as an “IFF (invalidation) flag.” That is misleading. The evidence used by the parsers supports bit 5 as the FF-versus-IFF record-type discriminator; an invalidated/all-one record is a separate condition. The console's `_ff_pool()` stops at the first bit-5 record (`service.py:908-923`), yet its placement range has already been constrained separately to `222..487`. Therefore:

- address `511` is the 9-bit controller maximum, not proof that it is the last FF row;
- row `487` is not established as a universal last FF row;
- “first live type-1 record” is a useful observed boundary candidate, not proof that every earlier nonzero row is an appendable FF record;
- a physical image with an earlier type-1 record can make a fixed-range append proposal destructive.

**Certainty:** 99% that the current code has the fixed-range inconsistency; 95% that bit-5 terminology is wrong; the exact per-die boundary remains card-specific and must be reported as observed/inferred, never hard-coded.

### Ethan planner and executor defects

At current HEAD:

- `utils/ga100_ff.py:196-239` obtains defect inputs with defaults; at `:210-218`, a missing key becomes zero. In an unlock planner, that can convert “unknown” into “no defect,” proposing enablement of all units. Unknown must be fatal.
- It marks every nonzero row used, finds an append row as max-plus-one, and assumes row 487 as the cap. This is not a physical type-aware allocator.
- `utils/ga100_ff.py:243-271` prepares a narrow register set (`SENSE_CTRL`, EN_SW, SBFE, WDATA) without the richer source/controller/debug/PLM gating visible in newer work.
- `utils/ga100_ff.py:274-293` checks blank/readback/status around a burn but does not seal a complete before/after 512-row + RIR image or journal all state transitions.
- `utils/ga100_ff.py:320-346` accepts arbitrary JSON and BDF override without binding the plan to a card identity, baseline-image hash, controller state, or a high-friction confirmation phrase.
- `utils/ga100_ff.py:349-361` prints disable registers/rows but does not consume and prove the intended plan, despite broader README verification language.

The repository history reinforces caution: commit `18f930608ee2aebc3322f30bbedea8b105778ba9` (2026-11-18) says four bugs were fixed, three of which made the flow always fail; `71939c8783adad5078dfb1f6c6f512c025aaa999` (2026-11-20) records four more burn-path corrections. Recency is welcome, but a fast correction rate is not independent validation.

### Portz3r0 burn-window strengths and gaps

The console is materially stronger than the minimal public burners:

- it checks DSOV, CRC, loader state, FUSECTRL/OPT PLMs, DEBUG, SWIFF/IFF_CTRL, and controller-idle state before the burn window (`console/service.py:441-463`);
- it applies `SENSE_CTRL` and then rechecks the window (`:544-576`);
- it checks the target row later (`:611-631`);
- it requires driver-unbound operation, exact old value, 0-to-1 delta, fsync-backed journal, GPIO bracket, no automatic retry, and readback (`:579-680`);
- it checks burned rows in a multi-record-aware way (`:533-541`).

Remaining gaps:

- no universal dynamic FF/IFF placement boundary;
- no complete RIR capture;
- no mandatory two-pass 512-row pre/post seal in the burn transaction;
- no row-0 integrity gate in the simple classifier/arm approximation;
- ordinary classify writes `EN_SW_OVERRIDE=1` and leaves it (`host/ga100vfi/classify.py:1-13,49-60,80-92`), so it is not passive;
- no proof of safe partial-burn recovery for every prefix/interrupted state.

This makes the implementation a valuable reference, not a universal burner.

### 170HX-RAY consequences

The minimum baseline for any future write plan should be:

1. exact PCI identity plus immutable die-ID rows (including rows 8–15 where applicable), board/slot identity, cold-boot ID, tool version, and monotonic capture ID;
2. controller entry snapshot, explicitly named writes used to enter read mode, and controller exit/restore snapshot;
3. two byte-identical full `0..511` physical passes, with row 0 and the intended target called out separately;
4. a separate two-pass RIR capture with its addressing/provenance named, or `RIR_UNKNOWN` as a hard planning block;
5. SHA-256 hashes of raw images and decoded JSON; decoder version and exact field-map revision;
6. a dynamic type-aware boundary report, including anomalous gaps, all-one invalidations, first type-1 candidate, last appendable candidate, and reasons—not a fixed `E=487`;
7. physical-defect, floorsweep, and effective-runtime layers kept separate;
8. unknown/missing keys as fatal errors; never default missing defect data to zero;
9. plan bound to card identity + raw hashes + exact old row + exact 0-to-1 bit delta + expected decoded consequences;
10. re-read immediately before execution, aborting on any baseline drift;
11. append-only/prefix-safe journaling with explicit interrupted-state analysis, no blind retry;
12. two-pass full post-image and cold-cycle verification before declaring success.

## Glitch tuning and telemetry

### Best current evidence

`portz3r0/host/ga100vfi/adaptive.py:1-22,42-73,131-307` implements a real hierarchical adaptive search across `v_dip`, delay, and pulse width using CRC-guided Thompson/particle-style logic. `docs/ADAPTIVE.md:20-64` explains the dimensions and policy. Its strongest documented live result is still narrow: `docs/ADAPTIVE.md:66-74` reports a 2026-11-20 run that hit on seed attempt 9 and did not need to widen. The high-delay/three-dimensional behavior in `:140-179` is explicitly simulation, not fleet evidence.

`darkmaniac7` supplies the more useful adversarial bench lessons:

- never score the first shot; distinguish the commanded dip from the measured trough and account for undershoot (`README.md:143-153`);
- cold-cycle after a burned-link/lost-card event; cards are not interchangeable (`README.md:143-153`);
- observed classes include stock `DSOV=1/CRC=0x55`, partial `0x77/0x75/0x57`, stall, over-glitch `DSOV=0` with non-`0x55` CRC, and a candidate `DSOV=0/CRC=0x55` that still failed a required check (`README.md:284-304`);
- a poisoned controller can fake `DSOV=0`, CRC zero, and mask zero, so a nonzero flip mask and intact identity/integrity gates matter (`README.md:284-304`);
- delay, pulse width, and depth are continuous coupled knobs; PMBus writes can cross reset release and pulse width has a hardware floor (`README.md:315-352`);
- timing shifts can be represented as a `t_dip` displacement, with observed legality holes around a roughly 47 microsecond region (`docs/METHOD.md:79-102`);
- CRC is a search compass, not success proof; a same-frame target requires DSOV/CRC/PLM plus intact row 0 and blank target (`docs/METHOD.md:104-131`);
- search order and an immutable per-shot ledger are part of the method (`docs/METHOD.md:151-170`).

The push-3 work is especially relevant: `darkmaniac7/docs/PUSH3.md:1-45` uses a hardware alarm so reset release can occur while a PMBus write is still in progress. It reports simulation plus 13 bench shots and a hit on one card. This attacks a real scheduler artifact; it does not prove the same offsets transfer across boards.

### Firmware/sequencer comparison

| Project | Scheduler property | What it establishes | Limitation |
|---|---|---|---|
| `portz3r0` | Adaptive host search plus project-specific firmware | Genuine 3D search feature (99% certainty) | General effectiveness only ~60% from current public live evidence; no fleet-wide result. |
| `darkmaniac7` patches | Hardware-alarm reset release and strong per-shot classification | Reset release can be decoupled from a blocking PMBus action | Bench-specific; needs scope/telemetry transfer to each card/fixture. |
| `clee` KB2040 port | RP2040 sequential blocking PMBus scheduler (`firmware/pwmvid.c:381-508`) | Compiles/runs on KB2040 and exposes depth/delay/width/gap knobs | Reset release is another loop action (`:475-487`); an in-progress PMBus write can shift it. No adaptive optimizer or actual-release trace. |
| `JosiahWhite` | Core-1 + PIO/DMA scheduled sequencer (`sequence.h:8-50`; `timing.pio:117-149`; `executor.c:25-69`) | Strong deterministic digital event scheduling and missed-deadline reporting | Event time is not first SCL edge or voltage arrival at the GPU (`docs/timing.md:1-32`); no passive capture, GA100 classifier, or analog calibration. |

The `clee` board-port commit `9e3942b26d6336d60a87fb808188ae1d8f3f4093` explicitly said it built but was “not yet hardware-verified on RP2040.” Current commit `1fe92d...` verifies a post-UF2 banner and clock/sample report, not a successful GA100 glitch. `README.md:91-108` still marks only the RP2350B setup tested, and `README.md:188-233` describes one-card/100-shot upstream telemetry rather than a KB2040 GA100 result. Claiming the KB2040 port itself is glitch-validated would therefore be wrong.

The generic JosiahWhite tool is candid: `README.md:5-20` says there is no passive capture and that clock/cycle behavior is not measured; `docs/safety.md:1-15` warns that I2C above 1 MHz is experimental and restoration failure can leave the VRM low; `docs/development.md:32-56,99-109` says model/native tests are not electrical or timing certification. It is a useful transport/scheduler substrate, not GA100 evidence.

### Telemetry gaps

`portz3r0` logs serial, shot, command/echo, five-check result, VRM data, and planner context (`host/ga100vfi/telemetry.py:1-18`; `host/ga100vfi/cli.py:150-232`; `docs/ADAPTIVE.md:85-112`). But `telemetry.py:58-65` flushes without an `fsync`/hash chain, and the standard record lacks a mandatory temperature, physical row-0/target snapshot, and independently measured reset-release/voltage timing. NVVDD trace support is debug-build dependent.

### 170HX-RAY consequence

Use a four-layer record for every shot:

1. **commanded:** depth/VID, delay, pulse width, reset lead/hold, PMBus order, dither seed;
2. **digital actual:** firmware timestamps, first/last bus event, reset assertion/release, missed deadlines, scheduler build/clock;
3. **analog actual:** measured NVVDD trough, undershoot, duration, probe/fixture identity, temperature;
4. **GPU outcome:** immutable identity, DSOV, CRC, PLMs, controller/debug status, row 0, target row, nonzero flip mask, link state, poison markers.

Persist the ledger with `fsync`, per-record hash chaining, and a cold-cycle boundary marker. The optimizer may use CRC/partial patterns as direction signals, but only the full same-frame gate may label a candidate. The first post-cold shot should be quarantined from scoring.

## A100 device-ID/VBIOS sequence

### Evidence present

`EthanZhangCN/README.md:365-435` proposes the A100 conversion flow and the `device_id << 1` record encoding, with example records `0x416A0942` and `0x416A0982`. The repository introduction (`README.md:3-5`) claims an end-to-end run on 2026-11-15 and an A100 conversion on 2026-11-16. However:

- the active field planner does not derive this as a fully typed, hash-bound operation; the user manually edits a plan;
- the repository does not bundle a complete independently checkable chain tying cold pre-image, exact burn delta, cold post-image, VBIOS hash, flash transcript, firmware/driver state, and validation results to one immutable card identity;
- the “MAGIC” path is explicitly experimental and lacks a real A100 check (`README.md:455-466`);
- its examples for FBP/FBPA include card-specific values (`README.md:297-309`) that must not become universal constants;
- `README.md:271-273` itself acknowledges hard-coded defect assumptions and restore/blank-row mismatches in related checks.

`Zagitta/kernel/gpu_unlock/recipes.c:580-615,678-690` distinguishes CMP identities (`0x20c2`, `0x2082`) and A100 (`0x20b5`), but it applies software recipes; it does not convert device ID or flash an A100 VBIOS. Its GA100 memory recipe gives an 8 GB card a 64 GiB software geometry and a 10 GB card 40 GiB (`recipes.c:353-363`), not an 80 GB permanent conversion.

### Evidence-weighted sequence, not an execution recipe

The only defensible planning decomposition is:

1. obtain a cold, provenance-complete physical/RIR baseline and physical defect ceiling;
2. independently establish a reproducible volatile glitch window without burning;
3. derive each proposed OTP record from the exact card, never from sample constants;
4. simulate/decode the complete append result and all currently known blocking/lock bits;
5. program the smallest independently justified change, then obtain immediate and cold physical readback;
6. confirm the intended PCI identity before attempting any VBIOS transition;
7. verify the candidate A100 VBIOS signature, board compatibility, memory geometry assumptions, recovery path, and exact hash before flashing;
8. boot in a recovery-capable setup, then apply any required software SM policy separately;
9. validate topology, every SM, HBM capacity and errors, PCIe, ECC, Xids, thermals, and repeated cold boots.

This is a dependency graph, not proof that those steps are safe or sufficient. The device-ID record semantics are **60% confidence** from the audited current sources; an end-to-end universally reproducible A100 conversion is **below 50% confidence** absent raw independent artifact bundles.

### 170HX-RAY consequence

Model the A100 effort as distinct plans with separate confirmations: `IDENTITY_OTP`, `VBIOS_FLASH`, `SOFTWARE_SM_POLICY`, and `VALIDATION`. Do not let “convert to A100” collapse them into one action. A later phase may consume only a cold-verified artifact from the previous phase. A VBIOS choice must be by exact digest and board/memory compatibility profile, never only by device ID.

## Runtime topology and post-unlock validation

### `matstatman-hbmmon`

`README.md:5-25` describes live stack mapping, device ID, capacity, state, and temperatures. The default startup sweep writes four registers per FBPA and aborts on sentinels/Xid (`README.md:33-47`); only `--read-only` promises zero writes (`README.md:52-61`). This distinction must be preserved in RAY's safety levels.

Important limitations and bugs:

- `hbmmon.py:187-224` groups live stacks by `DEVICE_ID`, but for dead FBPs it sorts/chunks into pairs and explicitly says the original pairing cannot be recovered at runtime (`:194-197,209-220`). Dead-pair placement is therefore not fuse-plan truth.
- `hbmmon.py:227-254` uses an assumed contiguous read-only pairing and marks it unknown. That honesty should be preserved, not converted to certainty by downstream code.
- `hbmmap.py:19-23,39-46` contains a hard-coded mock stack map; it is test data, not physical evidence.
- `hbmmap.py:106-133` disables temperature auto-poll and changes a mux, but restores them only on the normal path. There is no `try/finally`, so an exception can leave state changed despite broad “self-restoring” wording in `README.md:90-109`.
- `gpc_probe.py:104-187` has the same exception-safety issue around WDR instruction/mode restoration. `gpcprobe.c:69-100` usefully limits allowed register access, but a Python/ioctl exception before the normal restore can still strand modified state.

Use its live display and temperature ideas, not its dead-stack inference as OTP evidence. **Certainty:** 100% for the exception-path code defect; 0% that dead sorted pairing proves physical adjacency.

### `dev-boz-cmp170hx-testsuite`

The suite provides useful active validation categories (`README.md:3-30`): identity/Xid, nearly-all-free-VRAM patterns, deterministic tensor work, per-SM bit-exact checks, weight readback, and HBM mapping. It has temperature guards and a sensible order (`README.md:28-30,65-80`). `src/tc-stress.cu:1-14,115-146` uses deterministic math and records observed SM IDs/errors.

Two concrete correctness defects remain:

1. `src/tc-stress.cu:146` prints `PASS (but not every SM was exercised)` and returns success when fewer SMs are seen than `multiProcessorCount`, contradicting the README pass rule (`README.md:16-23`). The normal wrapper avoids the false pass by requiring an exact `RESULT: PASS` (`scripts/cmptest:104-118`), and the quick wrapper labels it inconclusive (`quick/cmp-quick:381-395`), but invoking the binary directly gives a false-success exit code.
2. `src/sm-verify.cu:70-114` obtains the device SM count at `:92-93` but never compares it with the set of observed SMs. At `:113` it can say work passed “on every SM” based only on mismatch counters. `scripts/cmptest:121-134` trusts that result. An under-scheduled kernel can therefore pass without proving all SMs were tested.

`src/vram-memtest.cu:1-12,53-88` reserves 1 GiB and tests remaining memory in whole-GiB chunks, so “all free VRAM” is an approximation. `src/hbm-map.cu:1-15` correctly warns that physical handles are stable only within one run; `README.md:103-115` cautions against overinterpreting the mapping.

### 170HX-RAY consequence

Post-unlock validation must fail closed unless `observed_SM_IDs == expected_effective_SM_IDs`, with a coverage bitmap persisted. A subprocess exit code is not enough; RAY should parse and verify the exact coverage set. Memory tests should report tested bytes, reserved bytes, allocation granularity, temperatures, ECC/Xid counters, and repeated cold-boot results.

## `Zagitta` software unlock: what it proves and does not prove

`README.md:157-174` describes ECC enablement through InfoROM/VBIOS-related overrides rather than a VBIOS flash. `kernel/gpu_unlock/recipes.c:269-324` performs GA100 PLM/SM-reconfiguration override work, `:330-350` applies an ECC recipe, and `:423-447` performs a software PCIe relink. These are valuable runtime techniques.

Its fuse diagnostic has real improvements: 512-address coverage (`fuses.c:190-228`), source/status reads (`:28-69`), topology reads (`:149-173`), and restoration (`:95-142`). But it is a single pass after software unlock, has no RIR, no two-pass hash seal, and no irreversible planner. Broad “stable” language in `README.md:43-49` is not a substitute for per-card raw artifacts.

Correct conclusion: it can reapply software capabilities across boot/resume workflows; it does not make DSOV cold-persistent, does not provide 80 GB OTP conversion, and does not establish a safe A100 burn sequence.

## Contradictions, bugs, and corrected conclusions

| Public claim or implementation | Conflict / bug | Correct conclusion | Confidence |
|---|---|---|---:|
| Port TPC ceiling formerly came from runtime `0x820760` | Fixed at `ceb4ea9...`; current `fusedump.py:95-112,132-204` uses eight defect sources | Current HEAD is corrected; old reports against the former source are stale. | 99% |
| Port comments call option/defect regs “FF-region words” | `fusedump.py:104-109,135-140` conflates register view with physical rows | Keep direct register and OTP-row namespaces distinct. | 99% code fact |
| FF is universally rows `222..487` | Port and Ethan planners hard-code it while GA100 address space is 512 and type-1 records can begin elsewhere | `222` may be an observed/configured start; `487` is not a universal physical end. Derive and report per-card boundaries. | 99% for hard-code bug; 90% for dynamic-boundary model |
| Bit 5 is an “invalidation flag” | Port service uses it as a stop/type discriminator; all-one invalidation is separate | Call bit 5 a record-type discriminator unless stronger primary evidence proves otherwise. | 95% |
| A read-only-looking classifier is passive | Port/clee `classify.py` writes EN_SW and leaves it; hbmmon default mode performs temporary writes | Distinguish zero-write passive, semantic-read-with-operational-writes, and write-capable modes. | 100% |
| A Goldilocks DSOV/CRC result is sufficient | Darkmaniac found false/poisoned classes and a DSOV0/CRC55 candidate that still failed a check | Require same-frame identity, row 0, target row, PLMs, controller/debug state, and nonzero flip evidence. | 95% |
| EN_SW surviving PEX_RST means DSOV is persistent | Signal mismatch and one-card scope | It proves only that one EN_SW latch survived one specified PEX_RST experiment. | 100% logical distinction |
| Ethan missing defect data can be safely zero | `ga100_ff.py:210-218` defaults missing keys to zero | Unknown topology must abort planning. | 100% |
| Ethan verification proves the submitted plan | `ga100_ff.py:349-361` does not consume/bind the plan | Verification must compare exact intended old/new state and full image hashes. | 100% |
| hbmmon probes are always self-restoring | Python restore lacks `try/finally` in `hbmmap.py:106-133` and `gpc_probe.py:104-187` | Normal-path restoration exists; exception-path restoration is unproven/buggy. | 100% |
| Dead HBM sorted pairs reflect hardware wiring | `hbmmon.py:194-220` explicitly says pairing is unrecoverable at runtime | Display as unknown; do not feed it to a fuse planner. | 100% |
| KB2040 port is GA100 glitch-validated | Current commit validates board startup/reporting, while README test table points to RP2350B | Port works enough to boot; actual GA100 glitch behavior on KB2040 remains unconfirmed. | 99% |
| Generic scheduler timestamps equal GPU voltage timing | Josiah docs distinguish event release from bus/analog arrival | Scope/calibrate each firmware, clock, VRM, lead, and wiring fixture. | 99% |
| `tc-stress` success exit means every SM ran | Raw binary can return success with incomplete coverage | Parse coverage; fix exit status or wrapper contract. | 100% |
| `sm-verify` proves every SM | It never checks observed IDs/count against device count | Add exact coverage equality. | 100% |
| Zagitta suspend persistence is persistent DSOV | It explicitly reapplies overrides | Operational replay, not OTP or cold-persistent DSOV. | 98% |
| README A100 success claim is a universal reproducible sequence | No immutable complete artifact chain in audited tree; plan includes manual edits/examples | Treat as a valuable claim/hypothesis requiring independent cold artifact reproduction. | 90% |

## Recommended adoption into 170HX-RAY

### Adopt or adapt

- Correct eight-source TPC defect map from current port/darkmaniac/Ethan/Zagitta agreement.
- Full 9-bit (`0..511`) physical read range from guarded/Zagitta logic.
- Two-pass equality and entry/exit snapshot discipline from `portz3r0/guarded.py`.
- Adaptive three-dimensional search and structured result classes from `portz3r0/adaptive.py`.
- First-shot quarantine, CRC-compass rules, nonzero-flip requirement, per-card ledgers, and hardware-alarm reset release from `darkmaniac7`.
- Core-1/PIO/DMA deadline accounting concepts from JosiahWhite, after analog calibration.
- Runtime temperatures and stack display from hbmmon, after exception-safe restoration.
- Active memory/SM/weight tests from dev-boz, after strict SM-coverage fixes.
- Software ECC/relink/reapply distinctions from Zagitta, explicitly labeled volatile/replayed.

### Reject or quarantine

- any universal `FF_END=487` or assumption that `E=511` means the final appendable FF row;
- treating all nonzero rows as homogeneous occupancy;
- calling bit 5 “invalidation” without distinguishing record type and all-one invalidation;
- one-pass fuse images or images without raw hashes/card identity/controller state;
- plans that default missing topology to zero;
- plans editable independently of the captured image or BDF overrides that bypass identity binding;
- “read-only” labels for modes that write EN_SW, FUSEADDR/FUSECTRL, muxes, or runtime-power state;
- A100/VBIOS automation until each phase has a cold-verified artifact boundary;
- validation that trusts a PASS string/exit code without exact SM and byte coverage.

### Suggested RAY safety levels

1. **L0 passive:** config space/sysfs/driver-exposed telemetry only; absolutely no MMIO writes.
2. **L1 controlled semantic read:** temporary FUSEADDR/FUSECTRL/mux/EN_SW operations, mandatory allowlist, before/after state, exception-safe restore, no GPU workload, no reset.
3. **L2 diagnostic active:** WDR/GPC probes, runtime overrides, controlled reset-domain tests; explicit driver/workload exclusion and recovery plan.
4. **L3 glitch session:** Pico/VRM/reset control with immutable shot ledger, temperature/analog evidence, cold-cycle controls; no OTP command path.
5. **L4 irreversible:** separately built/installed executor, exact-plan/card/image binding, high-friction confirmation, no automatic retry, full journal, and cold verification. It should be impossible to reach L4 by merely adding a CLI flag to an L0–L3 process.

## Certainty ledger

Percentages express confidence in the stated conclusion, not safety probability.

| Conclusion | Certainty | Reason |
|---|---:|---|
| Current relevant trees use the corrected TPC defect sources | 99% | Direct current-code agreement across four independent trees; explicit fix commit in port. |
| Port ordinary dump/planner can omit `488..511` | 99% | Direct constants/ranges in current code. |
| Fixed row 487 is not justified as a universal FF end | 99% | Contradiction between 512-address controller, guarded reader, and fixed planner; no per-die proof supplied. |
| Bit 5 is a type discriminator rather than an invalidation bit | 95% | Consistent parser behavior and record families; no authoritative named register spec in these repos. |
| No audited repo demonstrates cold-persistent DSOV0 without OTP | 99% | Strong negative result within the exact scope; all “persistence” evidence is hold/replay/other latch. |
| EN_SW survived one PEX reset on one card | 80% | Primary bench write-up but single-card/single-setup and not independently reproduced here. |
| Port adaptive search is genuinely 3D | 99% | Direct algorithm and parameter code. |
| Port 3D policy generalizes across cards/benches | 60% | Limited current live evidence; broader behavior largely simulation. |
| Darkmaniac timing/poison heuristics are useful on the measured fixtures | 85% | Detailed bench observations and code; still fixture/card dependent. |
| No audited tool produces a complete certified 512+RIR artifact bundle | 99% | Direct feature inventory at current heads. |
| Ethan missing-key planner behavior is dangerous | 100% | Direct fail-open code path. |
| Port burn transaction has materially stronger guards than minimal tools | 95% | Direct current code; overall safety remains limited by boundary/RIR/provenance gaps. |
| hbmmon restore can fail on Python exceptions | 100% | Direct absence of `try/finally` around state mutation. |
| Dead-stack sorted pairing is not physical proof | 100% | Source comments explicitly disclaim recovery. |
| KB2040 port has a demonstrated GA100 hit | 1% | No such current-tree artifact; only board startup/telemetry is shown. |
| Josiah sequencer offers deterministic digital scheduling | 95% | Direct PIO/core architecture and native tests. |
| Josiah event timestamps equal analog GPU timing | 5% | Its own documentation disclaims this without calibration. |
| Raw dev-boz SM tests can overstate coverage | 100% | Direct return/result logic. |
| Zagitta persistence is software replay rather than persistent DSOV | 98% | Direct README and recipe architecture. |
| Ethan device-ID record theory is correct for every target card | 60% | Coherent encoding/examples and claimed result, but no independent full artifact chain in scope. |
| A fully reproducible safe A100 conversion exists in these eight repos | 35% | Pieces and claims exist; the required bound cold evidence chain does not. |

## Unconfirmed items that must remain labeled unconfirmed

- A method to persist `DSOV=0` through cold power without OTP programming.
- A universal GA100 FF start/end pair (`S=222`, `E=487`, or `E=511`) applicable to every CMP 170HX die.
- Complete RIR interpretation and correction semantics for every row/card using these current tools.
- That every nonzero gap/row before the first observed type-1 record is occupied and non-appendable.
- A universal card-independent glitch tuple or threshold.
- That a reported DSOV0/CRC55 result alone is safe for burning.
- Actual GA100 glitch success using the current KB2040 port.
- Exception-safe restoration in current hbmmon probe paths.
- Physical pairing of dead HBM units inferred from sorted runtime IDs.
- A complete, independently reproducible A100 device-ID + VBIOS + software-SM sequence with cold artifact hashes.
- Safe 80 GB geometry on every 8 GB CMP card; physical HBM defects and controller configuration remain card-specific.
- Universal ECC/NVLink/MIG/NVDEC/NVJPG enablement from the audited code; runtime recipes and permanent fuse/VBIOS requirements must be separated.

## Final assessment

The newest code improves the evidence base but also makes the integration requirement sharper. The right 170HX-RAY architecture is not “merge all public tools.” It is a provenance engine with strict safety levels, separate physical/floorsweep/effective views, reset-domain-aware telemetry, and a planner that refuses to act on missing or ambiguous data. The current public work supplies good components for that architecture. It does not yet supply a generally safe irreversible implementation or a proved cold-persistent DSOV shortcut.

