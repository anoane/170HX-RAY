# Adversarial audit: `gpcprobe` and `ga100-ff-tools`

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-17 (Europe/Rome)  
Method: static source review, Git provenance checks, comparison against recovered direct GA100 source/header evidence, and synthetic unit-test execution only  
Hardware safety: this audit did not open a GPU, map a BAR, issue a fuse-controller command, load a module, unbind a driver, glitch a voltage rail, flash a ROM, or program OTP

## 1. Executive disposition

Both repositories contain useful engineering ideas. Neither repository is safe authority for a CMP 170HX fuse plan or permanent write.

- `matstatman/gpcprobe` contributes a small GPL-2.0 read-only kernel-module shape, but its current ABI loses PCI domain identity, its 64-bit BAR test is wrong, it assumes rather than validates a 16-MiB BAR, it permits arbitrary reads without an in-kernel privilege check or serialization, and several frontend register widths/names and hardware conclusions conflict with direct GA100 evidence.
- `kprinssu/ga100-ff-tools` is substantially more defensive than older public burners: it binds plans to captures, repeats physical reads, regenerates plans, journals, restricts MMIO writes, and requires exact typed confirmations. Its live burner is nevertheless a **STOP** item. It requires software override enabled while the recovered Ampere hardware-fusing setup disables it; it does not prove that its purported physical rows were not redirected through software IFF; it omits several security/electrical/reset requirements; and its planner lacks GA100 topology closure, IFF effects, RIR evidence, and every-prefix safety.

The corrected 170HX-RAY policy is therefore:

1. independently reimplement useful observation, provenance, replay, journaling, and confirmation concepts;
2. preserve GPL-2.0 attribution for the kernel-module lineage;
3. do not copy unlicensed Python from either repository;
4. keep observation and OTP execution in separate trust domains; and
5. keep live OTP execution unavailable until the unresolved physical-view, programming-source, timing, security, topology, reset, and recovery requirements are proven on the intended card.

## 2. Evidence classes and certainty

Each percentage applies only to the narrow statement next to it. It is not an unlock-success probability.

| Class | Meaning |
|---|---|
| `DIRECT` | The cited source, header, Git object, or repeatable test directly establishes the statement. |
| `INFERENCE` | The conclusion follows from multiple direct facts but is not itself explicitly stated by silicon documentation. |
| `UNRESOLVED` | Available evidence does not distinguish the alternatives; no operational conclusion is authorized. |

Evidence priority used here is: same-architecture implementation/header evidence; reproducible source behavior; repository documentation; cross-architecture analogy; naming or pattern inference. Recovered proprietary files are treated as strong implementation evidence, not as safety certification or permission to redistribute them.

## 3. Repository identity and licensing

| Repository | Audited revision | Repository state | License conclusion | Certainty |
|---|---|---|---|---:|
| [`matstatman/gpcprobe`](https://github.com/matstatman/gpcprobe) | `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b` | `origin/master` matched; worktree clean; `git fsck --full` clean | `gpcprobe.c` is expressly GPL-2.0 (`gpcprobe.c:1,21`); no repository-level license or explicit license was found for `gpc_probe.py`/`blackbox.py` | 100% `DIRECT` |
| [`kprinssu/ga100-ff-tools`](https://github.com/kprinssu/ga100-ff-tools) | `5bd8c5d0ac04d5af634eba2b23cf396bf086a8c6` | `origin/main` matched; five reachable commits; no tags or unreachable objects; `git fsck --full` clean | no `LICENSE`, `COPYING`, or per-file license declaration was found | 100% `DIRECT` |

All five `ga100-ff-tools` commits were unsigned according to Git's `%G?` result `N`; their author timestamps span 2026-11-16 20:19:16 through 20:44:00 -07:00. This is provenance metadata, not evidence that the technical content is wrong. Certainty: 100% `DIRECT`.

## 4. `gpcprobe` audit

### 4.1 Exact upstream surface

The module exposes two ioctls:

- `GP_IOC_INFO` (`0x4701` on the audited Linux ABI), returning a 68-byte structure with a count and sixteen `u32` values encoded only as `(bus << 8) | devfn` (`gpcprobe.c:24-35,57-63`);
- `GP_IOC_READ32` (`0xc00c4702` on the audited Linux ABI), accepting a 12-byte `{idx, off, val}` structure and issuing `readl()` at any aligned offset inside the assumed mapping (`gpcprobe.c:25-29,64-76`).

It scans up to sixteen NVIDIA display-class functions, decodes BAR0 itself, maps a fixed 16 MiB, and has no BAR-write ioctl (`gpcprobe.c:98-145`). Certainty: 100% `DIRECT`.

Commit `1427a0bd2b16945c8b72c0c13346cca1015be9b3` fixed a real wraparound in `r.off + 4`, added alignment rejection, and changed the bound to `r.off > size - 4`. Since bundled snapshot commit `048c8f2`, upstream changed only README/Python files—974 inserted net lines—and not `gpcprobe.c`. Certainty: 100% `DIRECT` from Git history.

### 4.2 Kernel defects and unsupported safety claims

| Finding | Evidence and corrected interpretation | Type | Certainty |
|---|---|---|---:|
| Incorrect 64-bit BAR detection | Upstream defines `BAR_MEM_TYPE_64` as `0x02` and tests `lo & 0x02` (`gpcprobe.c:37-39,124-132`). Linux's PCI definition uses `PCI_BASE_ADDRESS_MEM_TYPE_64` under `PCI_BASE_ADDRESS_MEM_TYPE_MASK`; the integrated corrected helper uses that symbolic equality at `170HX-RAY/kernel/170hx_ray.c:651-661`. `0x02` denotes the below-1-MiB memory type, not a 64-bit BAR. A BAR above 4 GiB can therefore be truncated. | `BUG` | 100% `DIRECT`; 98% consequence |
| BAR length is assumed | The module assigns `len = 0x1000000` without checking `pci_resource_len()` (`gpcprobe.c:133-141`). “16 MiB” may be true for observed GA100 BAR0, but the code does not prove it for the selected function. | `BUG` | 100% `DIRECT` |
| Invalid BAR states are insufficiently rejected | Apart from the I/O-space bit, it does not reject zero address, reserved memory type, insufficient resource length, disabled memory decoding, or a reset/transient value before `ioremap()` (`gpcprobe.c:116-139`). | `BUG`/`INCOMPLETE` | 100% `DIRECT` for missing checks; 90% risk inference |
| PCI domain is discarded | The ABI returns only bus and devfn; the Python frontend reconstructs every address as domain `0000` (`gpcprobe.c:30-33,60-62`; `gpc_probe.py:437-441`). | `MODEL` | 100% `DIRECT` |
| No in-kernel raw-I/O privilege check | `gp_open()` returns success unconditionally (`gpcprobe.c:81-84`). Security depends entirely on the resulting device-node owner/mode. | `BUG`/`INCOMPLETE` | 100% `DIRECT` |
| No ownership or runtime-power protocol | The module maps BAR0 while the proprietary driver remains bound but does not establish PCI memory-decode stability, runtime-PM state, or a lock shared with RM/GSP (`gpcprobe.c:98-145`). | `INCOMPLETE` | 100% `DIRECT` for absence; 95% concurrency-risk inference |
| No serialization or stable transaction identity | There is no exclusive-open rule, per-card mutex, mapping generation, session nonce, or request-bound PCI identity. Card indices are discovery order and can change after reload (`gpcprobe.c:47-50,60-73,81-90,98-145`; README `:340-345`). | `BUG` for controller use; `INCOMPLETE` for isolated reads | 100% `DIRECT` |
| Arbitrary BAR read surface | Any aligned dword in the fixed mapping is accepted (`gpcprobe.c:64-76`). “No `writel`” proves absence of explicit writes; it does not prove that every device-register read is side-effect-free or stable while another owner is active. | `UNSUPPORTED` safety conclusion | 100% surface; 85% generic side-effect risk |
| Registration error is discarded | Any `misc_register()` failure reaches `err` and returns `-ENODEV`, losing the actual errno (`gpcprobe.c:151-159`). | `BUG` | 100% `DIRECT` |
| Workload-safety claim is stronger than implementation | README says nothing touches GPU state and running CUDA work is unaffected (`README.md:340-349`). The implementation proves only that it calls `readl`, not that BAR discovery/mapping and arbitrary concurrent register reads cannot affect every GPU state or workload. | `UNSUPPORTED` | 100% wording/code mismatch; workload impact remains `UNRESOLVED` |

The important correction is not “all `readl()` is dangerous.” The correction is: the module is operationally read-only, but its safety envelope is not universal or synchronized with the owning driver. Static, allowlisted reads on a stable mapped GA100 BAR are lower risk than controller transactions; they are not logically equivalent to certified no-effect telemetry.

### 4.3 Frontend field errors and overclaims

Direct GA100 header used for comparison:

`private recovered source (location withheld)`

| Upstream frontend/README claim | Direct GA100 evidence | Corrected version | Certainty |
|---|---|---|---:|
| `OPT_PCIE_LANE_DISABLE` has width 16 (`gpc_probe.py:129`; README `:27`) | `private recovered source (location withheld)` defines data bits `1:0` | width 2; do not interpret it as one bit for each of 16 physical lanes | 100% `DIRECT` |
| `CTRL_OPT_PCIE_LANE` has width 16 (`gpc_probe.py:146`) | `private recovered source (location withheld)` defines data bits `1:0` and size 2 | width 2 | 100% `DIRECT` |
| `CTRL_OPT_PERLINK` has width 3 (`gpc_probe.py:145`) | `private recovered source (location withheld)` defines data bits `11:0` | width 12 | 100% `DIRECT` |
| `OPT_SPARE_FS` has width 16 (`gpc_probe.py:134`) | `private recovered source (location withheld)` defines data bits `31:0` | width 32 | 100% `DIRECT` |
| `OPT_DISABLE_GEN3_SPEED = 0x820580` (`gpc_probe.py:131`; README `:29`) | `private recovered source (location withheld)` puts the main option at `0x820250`; `:2314` names `0x820580` `OPT_PCIE_BOOT_GEN3_DISABLE` | keep the main speed-disable option and the boot gate separate | 100% `DIRECT` |
| `OPT_GEN23 = 0x82057c` (`README.md:28`) | `private recovered source (location withheld)` names it `OPT_PCIE_BOOT_GEN23_DISABLE` | use the direct name and avoid collapsing it with the main Gen3 field | 100% `DIRECT` |
| labels `FUSE_ECC_EN`, `FUSE_FB_CONFIG`, `FUSE_HALF_FBPA_EN` (`gpc_probe.py:135-137`) | direct names are `NV_FUSE_OPT_ECC_EN`, `NV_FUSE_OPT_FB_CONFIG`, and `NV_FUSE_OPT_HALF_FBPA_ENABLE` (`private recovered source (location withheld)`) | label them as option registers, not a separate generic `FUSE_*` plane | 100% `DIRECT` naming correction |
| GA100 “full die” is 112 SM (`README.md:295`) | recovered GA100 topology declares 8 GPC and 64 TPC (`private recovered source (location withheld)`); the frontend itself uses 8 TPC/GPC and 2 SM/TPC (`gpc_probe.py:217,377-412`) | architectural maximum in this model is 64 TPC / 128 SM; 112 is an A100 product configuration, not full silicon | 100% `DIRECT` self-contradiction |

Additional conclusion defects:

| Conclusion | Why it does not follow | Corrected use | Certainty |
|---|---|---|---:|
| Status-shadow equality validates register assignments (`README.md:87-93`) | Two reset-identical, correlated, or incorrectly paired registers can compare equal. Equality is a consistency observation, not address identity proof. | Require direct register-map evidence or a discriminating controlled state change. | 100% logical flaw; 95% practical significance |
| Exposed memory divided by active FBPA proves per-die density and 96-GiB physical ceiling (`README.md:97-122`) | The frontend derives per-FBPA capacity from current exposed capacity, then uses that derived value to infer die capacity. That is configuration arithmetic, not an independent density measurement. | Report it as a current-window/configuration estimate; require HBM part identity, qualified MRs, or another independent physical measurement for installed density. | 100% circular derivation; installed density `UNRESOLVED` by this method |
| `gpc_probe.py` can be imported as a library | It calls `main()` unconditionally at `gpc_probe.py:510`. | Reimplement the ABI/parser or guard the entrypoint; do not import it in RAY. | 100% `DIRECT` |

### 4.4 What was worth retaining

The following are useful, when narrowed to what the code actually proves:

- a minimal ioctl-based route for allowlisted BAR reads when ordinary sysfs access is unavailable;
- explicit separation between kernel mapping and userspace decoding;
- BDF visibility in output, even though upstream loses the domain;
- a historical bounds/alignment hardening fix; and
- a GPL-2.0 kernel lineage that can legally be modified with attribution.

170HX-RAY independently reimplemented the helper and records the lineage at `170HX-RAY/kernel/170hx_ray.c:1-12,35-38`. It adds full domain/BDF plus vendor/device/subsystem/revision and a generation token (`:143-181`), `CAP_SYS_RAWIO` and exclusive open (`:610-622`), a kernel allowlist (`:98-141`), verified resource length/correct symbolic 64-bit BAR decoding (`:643-690`), and an atomic FF/RIR observation ABI with retained journal (`170hx_ray_uapi.h:8-124`). Its observation module deliberately omits generic `writel`, `FUSEWDATA`, `CMD_WRITE`, software override, re-sense, and OTP operations (`170hx_ray.c:11-12`).

That mitigation list is 100% certain as a source-code property. It does not by itself certify any live card or make bound-driver controller transactions safe.

## 5. `ga100-ff-tools` audit

### 5.1 What the package actually does

The package contains:

- `capture.py3`: repeated option snapshots and an optional two-pass, 512-row controller capture;
- `ffplan.py3`: an FF field planner and offline replay simulator;
- `ffburn.py3`: an offline review mode, live preflight, and opt-in live `CMD_WRITE` path;
- `validate_reference.py3`: source/fixture agreement checks against another reference toolkit; and
- synthetic tests.

The repository expressly says no real hardware was accessed for the release (`README.md:90`) and that burner I/O was validated with injected I/O rather than a real GPU (`BURNER.md:13-22`). This is responsible disclosure, but it means the code has no same-card empirical validation of physical-row provenance, plan correctness, programming conditions, cold boot, or working features. Certainty: 100% `DIRECT`.

### 5.2 Critical contradictions and missing invariants

| Finding | Direct evidence | Corrected interpretation | Certainty |
|---|---|---|---:|
| Hardware-burn setup is contradictory around software override | Burner requires `EN_SW_OVERRIDE == 1` (`ffburn.py3:187-199`). Recovered Ampere `SetupHwFusing()` disables override and writes IFF START/LAST to zero (`private recovered source (location withheld)`). | These are opposite preconditions. Available evidence does not prove that the public VFI-opened WDATA window survives disabling override, nor that leaving override enabled yields a physical read path. No hybrid sequence is authorized. | 100% contradiction; 98% operational blocker |
| “Physical” capture provenance is unproved | Capture records `EN_SW_OVERRIDE` but not `IFF_RECORD` or `IFF_SW_FUSING` (`capture.py3:76-89`), then sets `physical_rows_captured = True` after controller reads (`:198-239`). Recovered `SetSwIffFuses()` enables override, defines a row window, loads software-IFF RAM, and verifies it through ordinary `CMD_READ` (`private recovered source (location withheld)`). | Two identical 512-row passes prove repeatability, not that the view was physical. Capture all redirection state and certify a non-redirected read path before calling rows physical. | 100% code gap; 98% provenance conclusion |
| Programming-gate matrix is incomplete | Burner checks idle, DEBUG, CRC, DSOV, EFP, SBFE, override, WDATA security, WDATA PLM and controller PLM (`ffburn.py3:184-199`). It does not sample `DISABLE_FUSE_PROGRAM_STATUS`, `BYPASS_FUSES_STATUS`, `IFF_RECORD`, `IFF_SW_FUSING`, or option/timing/debug/clock/GPIO privilege and source state. | EFP alone is not eligibility. Every independent disable/bypass/security/PLM/timing/clock/program-source gate must be proven and rechecked after setup changes. | 100% missing checks; complete eligibility remains `UNRESOLVED` |
| No GA100 topology closure | Planner sets FBP/FBIO/FBPA/ROP-L2 and GPC/TPC/PES targets independently from defect masks (`ffplan.py3:447-483`). Recovered models propagate GPC↔TPC↔PES (`private recovered source (location withheld)`) and GA100 HBM/FBP/FBIO/ROP-L2, L2-NoC, and uGPU dependencies (`private recovered source (location withheld)`). | “Defective is a subset of disabled” is necessary but not sufficient. Run complete GA100 closure and reject every inconsistent intermediate/final topology. | 100% implementation mismatch; 99% significance |
| Unresolved Gen3 pair is enabled by default | Planner documents a special block-39 pair, leaves predicted speed disable unknown (`ffplan.py3:484-503`), yet defaults include `pcie-gen3-pair` (`:626-636`); the test requires a chain-2/block-39 record under defaults (`tests/test_tools.py:311-318`). | An unresolved experimental mapping must be opt-in and must never enter an executable default plan. | 100% `DIRECT` |
| Explicitly unverified edits remain executable | Plans carry `per_card_volatile_validation_required`, `hardware_mapping_verified_on_this_card: false`, and `programming_eligibility_established: false` (`ffplan.py3:521-526,562-572`). Burner regeneration does not reject those flags before its live path (`ffburn.py3:52-65,258-305`). | An executable manifest must reject every unverified mapping/eligibility flag, not merely display it. | 100% `DIRECT` |
| Existing physical IFF program is ignored by planning | Decoder stops at the first type-bit word and returns the boundary (`ffplan.py3:354-374`); planner never parses or simulates the suffix. | A final FF replay can still be changed by IFF at boot. Parse the complete variable-length IFF stream, preserve it, and model allowed effects; unknown opcodes must block planning. | 100% code omission; 99% relevance |
| No every-prefix safety proof | Planner sorts changed blocks and assigns sequential append rows (`ffplan.py3:527-538`). Burner programs records sequentially and permanently stops on uncertainty (`ffburn.py3:258-324`). Only the final state is replayed. | Because power loss/failure can leave any programmed prefix, every prefix must be topology-safe or have a demonstrated recovery path before row 1 is burned. | 100% omission; 95% risk inference |
| Recovered programming lifecycle is only fractionally implemented | Burner performs address, WDATA, `CMD_WRITE`, polling, per-row readback, and final two-pass read (`ffburn.py3:280-305`). Its own docstring says it does no voltage, reset, GPIO, override, SENSE, ROM, or PHY setup (`:1-9`). Recovered Ampere flow additionally clears override/IFF, owns program-source GPIO, verifies a complete target, re-senses, and reset-validates. | Good local guards do not substitute for program-source control, qualified timing/clock, complete security setup, source-low verification, re-sense/reset, and cold validation. | 100% `DIRECT` for omissions |
| Planner and burner disagree on allowed append rows | Planner uses dynamic `start + i` and requires only remaining capacity before the observed boundary (`ffplan.py3:527-538`). Burner rejects any record outside rows 222–487 (`ffburn.py3:52-65,280-284`). | One authoritative descriptor and one range policy must be shared. A planner must never emit a syntactically valid plan its paired executor rejects. | 100% `DIRECT` |
| Card identity is too weak | Built-in capture records BDF, vendor/device, boot ID, current data and hashes (`capture.py3:262-304`). It does not collect subsystem/revision, VBIOS hash, ECID, serial, physical label, or a hardware UUID. | Bind evidence and plans to full PCI identity plus stable card/firmware/physical identifiers; matching arrays are not independent authentication. | 100% missing fields; 90% misassociation risk |
| RIR and conventional-fuse context are absent | No RIR dumper/decoder exists in the package. Recovered `private recovered source (location withheld)` also explicitly ignores RIR requests for fuseless fields (`private recovered source (location withheld)`). | RIR is needed to qualify conventional fuse state, but it is not a repair mechanism for FF/IFF. Keep the stores separate. | 100% `DIRECT` |
| NVLink model is only a three-bit group plane | Planner maps only chain 1, width 3 (`ffplan.py3:22-43`). Recovered GA100 topology has 12 NVLinks (`private recovered source (location withheld)`). | The three-bit plane cannot establish per-link enablement, board routing, firmware/ROM support, training, or working NVLink. | 100% width/topology facts; 99% insufficiency |
| Device-ID conversion is underqualified | Planner targets `0x20c2 → 0x20b5` (`ffplan.py3:457-483`), and documentation notes a matching ROM dependency, but burner does not require a reviewed VBIOS hash/compatibility artifact before execution. | Identity/VBIOS changes belong last and require an exact signed/compatible ROM, independent recovery, and board/HBM qualification. | 100% code behavior; 95% compatibility risk |

### 5.3 Important correction: absent FF blocks

The planner reads an absent `(chain, block)` as zero through `blocks.get(..., 0)` (`ffplan.py3:377-389`). Calling that rule always wrong would itself be wrong.

Recovered `private recovered source` clears its chain map and zero-extends absent JTAG blocks (`private recovered source (location withheld)`). Therefore:

- after a complete, correctly bounded, demonstrably physical FF image has been decoded with the right descriptor, absent record → zero is supported by the recovered decoder model (99% `DIRECT` implementation evidence);
- this repository does not establish those physical-view and descriptor prerequisites (100% `DIRECT` gap); and
- its ability to return `logical-plan-complete` is an evidence/provenance overclaim, not proof that zero-default arithmetic is universally false (99% `INFERENCE`).

No conclusion about the user's cards follows until their complete physical view and bounds are established.

### 5.4 Useful ideas worth independent reimplementation

The audit does not dismiss the whole package. These are real improvements over older public tools:

| Useful pattern | Evidence | Certainty |
|---|---|---:|
| Full BDF input, unbound-device check, PCI memory-decode check and BAR-resource validation | `capture.py3:275-299`; `ffburn.py3:110-155` | 100% |
| Restricted capture writes: only row address and `CMD_READ` | `capture.py3:136-173` | 100% |
| Two complete 512-row passes, bounded timeouts, state checks and address restoration | `capture.py3:193-239` | 100% |
| Planner preserves unrelated block bits, merges edits, hashes inputs and replays plans | `ffplan.py3:377-428,527-575,578-623` | 99% within its limited model |
| Defect-subset hard failure | `ffplan.py3:465-477` | 100% |
| Burner regenerates plan/evidence and checks a complete baseline before commitment | `ffburn.py3:52-65,258-278` | 100% |
| New exclusive 0600 durable journal with fsync | `ffburn.py3:79-107` | 100% |
| Three exact interactive confirmations and no piped-input bypass | `ffburn.py3:233-255` | 100% |
| Fresh target-row and guard checks after journal/staging, no automatic retry, complete final read | `ffburn.py3:280-324` | 100% |
| Agent policy explicitly forbids autonomous burning/confirmation automation | `AGENTS.md:1-12` | 100% |

These concepts should be reimplemented from first principles because the repository has no license. They improve transaction hygiene; they do not close the architecture/electrical gaps above.

### 5.5 Validator and compatibility limits

`validate_reference.py3` is a useful agreement checker, not independent silicon validation. It loads declarations from the planner and capture (`validate_reference.py3:78-115`), implements the same simplified first-type-bit boundary/zero-default model (`:50-75`), and then compares plans/fixtures against another software toolkit (`:144-225`). It explicitly reports `hardware_validated: false` and says source agreement is not independent silicon proof (`:220-225`). Certainty: 100% `DIRECT`.

Local reproducible test result on 2026-11-17:

| Interpreter | Result | Interpretation |
|---|---|---|
| Python 3.14.8 | 74 tests, all pass | synthetic behavior is internally covered on this interpreter |
| Python 3.15.2 | discovery ran 32 tests and failed four test-module imports | `SourceFileLoader.load_module()` was removed; direct failures are in `tests/test_audit.py`, `test_conversion.py`, and `test_gen3.py`; `test_burner.py` fails transitively while importing `test_conversion.py` |

The CI matrix covers only Python 3.8 and 3.12 (`.github/workflows/tests.yml:10-23`). Certainty: 100% `DIRECT`. A passing synthetic suite would still not validate a real GPU or burn lifecycle.

## 6. Consolidated RAY design consequences

| Public finding | Accepted RAY consequence | Current status/certainty |
|---|---|---|
| Small read-only helper is useful, but upstream identity/mapping is weak | Versioned ABI; full domain:BDF and PCI identity; generation binding; CAP_SYS_RAWIO; exclusive open; per-card mutex; validated BAR resource; exact read allowlist | Implemented in source, 100% |
| Arbitrary `READ32` and controller actions have different risk | Separate passive/static-BAR observation from atomic semantic-read controller transactions; default refuse controller use while another driver owns the card | Implemented in helper policy, 100% |
| Repeatable controller data may still be SW-IFF redirected | Capture override, IFF window and IFF_SW_FUSING in entry/exit snapshots; only certify physical provenance when redirection is excluded | Implemented evidence fields; final card-specific certification remains `UNRESOLVED` |
| RIR needs temporary debug-state writes | Use a fixed atomic RIR transaction, restore the exact entry state, retain a journal, and poison the helper on restoration failure | Implemented observation design; live per-card result is separate evidence |
| Public planners omit IFF/topology/prefix closure | Keep named unlock plans blocked until full FF/IFF/RIR replay and GA100 closure exist; never infer safe targets from defect-subset arithmetic alone | Required policy, 100% |
| Public burner has good journaling/prompts but incomplete lifecycle | Reimplement offline sealing/readiness/confirmation patterns, but provide no `FUSEWDATA`, `CMD_WRITE`, generic BAR write, GPIO, timing, voltage, re-sense, or OTP surface in the observation module | Observation-module absence is 100%; future writer remains unavailable |
| Missing electrical/reset evidence cannot be fixed by an “experimental” flag | Any `full-write` user experience may validate and display a plan, but must fail closed before an irreversible operation until a separate reviewed executor and attestations exist | Required safety disposition, 100% |

## 7. Unresolved facts that this audit does not promote to assumptions

The following remain explicitly unconfirmed:

- whether a VFI-opened WDATA window remains usable after the recovered Ampere setup disables software override;
- whether any sequence can simultaneously prove WDATA access and a non-redirected physical row view;
- the authoritative `ga100_f.json` FF/IFF bounds for the intended CMP specimens;
- the exact board-level programming-source circuit, polarity, voltage, timing, and failure-safe behavior;
- a safe clock/timing/reset/resense sequence outside NVIDIA's qualified environment;
- per-card installed HBM density and health of every disabled HBM/FBP/FBPA/FBIO/ROP-L2 path;
- working status of disabled SM, NVLink, PCIe Gen4, ECC, MIG, NVDEC/NVJPG or identity/VBIOS combinations; and
- a power-loss-safe ordering for any proposed permanent change.

No matching register, clean CRC, repeated physical image, successful logical replay, or opened fuse window resolves these facts by itself.

## 8. Source map

Primary local sources used for this report:

- `research-sources/matstatman-gpcprobe/` at `c68e7fc05df6fba27e2ee8c5caad82bc70adf03b`
- `research-sources/kprinssu-ga100-ff-tools/` at `5bd8c5d0ac04d5af634eba2b23cf396bf086a8c6`
- GA100 fuse header: `private recovered source (location withheld)`
- recovered Ampere accessor: `private recovered source (location withheld)`
- recovered FF decoder: `private recovered source (location withheld)`
- recovered split-macro/RIR routing: `private recovered source (location withheld)`
- recovered topology models: `private recovered source (location withheld)` and `private recovered source (location withheld)`
- integrated helper: `170HX-RAY/kernel/170hx_ray.c` and `170HX-RAY/kernel/170hx_ray_uapi.h`

The repository URLs are provided for attribution and retrieval. The controlling evidence for each technical conclusion is the pinned local revision and cited direct GA100 material, not an unpinned README claim.
