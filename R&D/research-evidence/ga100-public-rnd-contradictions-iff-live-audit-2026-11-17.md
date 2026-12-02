# GA100 public-R&D contradiction ledger, IFF reconstruction, and four-card observation audit

> **Public provenance note:** Private recovered-source file, path, and class citations were replaced with generic evidence labels. Technical conclusions, limitations, and confidence language were retained.


Audit date: 2026-11-17 (Europe/Rome)  
Scope: all retained public tools/repositories, the recovered `private recovered source (location withheld)` source, the retained 512-row images, query-only telemetry, a later zero-write allowlisted BAR survey of the four `ai-ws` CMP 170HX cards, and the evidence-preserved first maintenance transition  
Safety: the completed helper survey loaded a bounded observation module and made 1,208 `readl()` calls with zero device-MMIO writes/controller/OTP commands. A later sysfs unbind was attempted on one idle/display-inactive card; NVIDIA's removal routine stalled before the RAY MAIN/RIR ioctl ran. No `FUSEADDR`, `CMD_READ`, RWL, `FUSEWDATA`, `CMD_WRITE`, reset, flash, or OTP action occurred. The host is on a documented recovery hold pending owner-approved reboot.

> **Post-audit update:** the owner subsequently authorized the reboot. RAY 3.1.1/helper ABI 5 then
> acquired certified coherent two-pass physical MAIN and RIR images from all four cards, with zero
> OTP commands, and restored the host services. The immutable hashes and verification are in
> [`170hx-ray-ai-ws-physical-survey-2026-11-17.md`](170hx-ray-ai-ws-physical-survey-2026-11-17.md).
> Statements below about the recovery hold or missing owner rows describe this report's earlier
> evidence cutoff; the public-tool contradiction conclusions remain unchanged.

## 1. Executive disposition

No audited public tool is both a complete GA100 planner and a safe direct OTP executor. Useful pieces exist, but every public planner or burner violates at least one of these invariants:

- exact specimen identity and immutable capture provenance;
- separation of physical FPF, FF, IFF, RIR, option, control, status, and defect planes;
- complete 512-row replay and first-IFF reachability;
- preservation of all per-die defects and dependent topology;
- global 0-to-1-only preflight before the first irreversible write;
- safe behavior for every partially programmed prefix;
- complete programming/security/electrical eligibility;
- post-reset, cold-boot, and end-to-end feature validation.

The recovered NVIDIA implementation is much stronger evidence for the record machine than the public calculators, but it is not safety-qualified burner code. It contains its own boundary, reserve-routing, mutation-before-validation, empty-IFF, and verification defects. The missing `ga100_f.json` descriptor remains a hard blocker for treating a named field plan as authoritative.

The live `ai-ws` passes established a useful baseline but not a fuse image. All four cards currently expose 64 GiB, 74 SMs, PCIe Gen2 x16, ECC enabled, MIG disabled, no NVLink, and no media instances in the advertised MIG profile. A strict no-controller-write 512-row physical dump is impossible through the known GA100 controller: selecting and reading each physical row requires MMIO writes to `FUSEADDR` and `FUSECTRL.CMD_READ`; RIR reads additionally require `DEBUGCTRL.RWL` writes. The integrated helper did successfully collect the fixed register allowlist. It found identical clean controller sentinels and `IFF_RECORD=0x01fb01e8` (`488..507`) with override/software-fusing inactive on all four cards. The first unbound semantic-read trial never reached the helper because NVIDIA unbind stalled on an internal use count.

Current decision: **metadata and Level-2 BAR baselines complete; physical FF/RIR acquisition still absent; `ai-ws` requires clean reboot/revalidation before further live GPU work; every permanent plan remains NO-GO.**

## 2. Terminology and certainty

This report separates five failure types:

| Label | Meaning |
|---|---|
| `BUG` | Direct implementation defect; the code does something different from its own contract or fails to enforce a required invariant |
| `MODEL` | Wrong encoding, address, width, coordinate system, or state-plane interpretation |
| `UNSUPPORTED` | Code may execute as written, but the claimed feature conclusion does not follow |
| `SUPERSEDED` | A historical conclusion is contradicted or narrowed by later primary evidence |
| `INCOMPLETE` | Missing evidence or deliberately conservative refusal; not necessarily an unsafe approval |

Certainty percentages apply only to the narrow statement in the same row. A 100% register address is not a 100% unlock recipe. Evidence priority is:

1. same-specimen raw capture and session evidence;
2. direct GA100 header or GA100 implementation source;
3. reproducible GA100 before/after experiment;
4. multi-card empirical comparison;
5. one-card/community report;
6. cross-architecture analogy;
7. naming, pattern, or LLM inference.

## 3. Direct GA100 facts that every tool must obey

| Narrow fact | Correct version | Certainty | Primary evidence |
|---|---|---:|---|
| FF word | chain `[4:0]`, type bit `5`, block `[15:6]`, data `[31:16]` | 100% | `private recovered source (location withheld)`; GA100 `private recovered source (location withheld)` |
| FF null/invalidation | chain 0 is null; chain 31 is invalidated; physical all-ones is skipped before boundary detection | 99% | `private recovered source (location withheld)` |
| FF precedence | replay ascending physical rows; later reachable record for the same `(chain,block)` wins | 99% | `private recovered source (location withheld)` |
| IFF boundary | first non-all-one row with type bit 5 set begins IFF; every later word is parsed in the IFF stream | 99% | `private recovered source (location withheld)` |
| Allocation | FF grows upward; IFF grows backward from the same descriptor-defined interval end | 100% | `private recovered source (location withheld)`; `private recovered source (location withheld)` |
| RIR geometry | 8 physical rows, 16 16-bit entries on GA100 | 99% | `private recovered source (location withheld)`; captured GA100 images |
| GA100 RIR encoding | bits `[15:2]` linear absolute bit address, bit 1 data, bit 0 enable | 99% | GA100 poison-RIR construction in `private recovered source (location withheld)` |
| PLMs | `0x8200f4` WDATA, `0x8200f8` FUSECTRL, `0x8200fc` option PLM | 100% | GA100 `private recovered source (location withheld)` |
| State planes | option, CP/control, effective status, defect, FPF, FF, IFF, and RIR are distinct | 100% | direct header/source organization |
| Raw physical read | writes `FUSEADDR`, writes `FUSECTRL.CMD_READ`, polls, reads `FUSERDATA` | 100% | `private recovered source (location withheld)` |
| RIR read | also clears controller state and toggles `DEBUGCTRL.RWL` | 100% | `private recovered source (location withheld)` |
| CRC status | `CRC_STATUS.H0/H1` are three-bit parse/ECC states; `0x55` means both halves present/no errors | 100% | `private recovered source (location withheld)` |
| GA100 IFF CRC | base GA100 `private recovered source (location withheld)` is unsupported; do not import Hopper CRC | 95% no-CRC conclusion | `private recovered source (location withheld)`; Hopper-only implementation |

Programming needs more than `ENABLE_FUSE_PROGRAM_STATUS=1`. It requires a clean idle controller/command, DFP/BYPASS/DSOV state, all relevant PLMs and secure gates, a proven programming-source/electrical path, exclusive ownership, complete before/after images, global illegal-clear rejection, prefix-safe ordering, and post-program verification.

## 4. Reconstructed FF/IFF theory

### 4.1 One shared interval, not two fixed pools

Define:

```text
S = descriptor FuseRecordStart
E = descriptor FuselessEnd / 32 for GA100's merged macro
B = first r in [S,E] such that rows[r] != 0xffffffff and bit5(rows[r]) == 1
    or E+1 if no such row exists
```

Then `[S,B)` replays as FF, `[B,E]` parses as IFF, and the zero rows between the upward FF frontier and backward IFF suffix are shared capacity. Asking whether a blank row is permanently “an FF row” or “an IFF row” is the wrong model; allocation direction and the first live type-1 word decide its use.

GA100 selects `private recovered source` plus base `private recovered source (location withheld)`, enables merged fuse macros, and initializes both encoders with the same bounds. Anchors:

- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- `private recovered source (location withheld)`
- `private recovered source (location withheld)`

`ga100_f.json` is absent. `S=222` and `E=511` are strong empirical candidates, not recovered descriptor facts.

### 4.2 Exact FF decode and update rules

```python
chain = word & 0x1f
is_iff = bool(word & 0x20)
block = (word >> 6) & 0x3ff
data = (word >> 16) & 0xffff
```

Before `B`, skip all-ones and chain 0/31 records and assign `state[(chain,block)] = data` in ascending row order. Internal zero holes before later FF records are not append points in the normal allocator.

For an existing block:

```python
can_modify_in_place = (old_data & ~new_data) == 0
```

If true, the last existing record can in principle be extended by burning new data bits. Otherwise a complete later block record is required. For every physical word:

```python
illegal_clear = old_word & ~new_word
burn_mask = new_word & ~old_word
require illegal_clear == 0
require new_word == old_word | burn_mask
```

This check must cover the complete candidate image before the first program pulse. NVIDIA's recovered fuser instead computes `target & ~cached` row by row and verifies the full target afterward, so a malformed target containing illegal clears can burn other bits before final verification fails.

FF invalidation and IFF invalidation differ:

- FF invalidation keeps type 0 and changes chain to 31; the other bits need not all be one.
- Canonical IFF invalidation is `0xffffffff`, opcode 31, one word.
- Before `B`, all-ones is skipped before type-bit testing. After `B`, it is an invalidated IFF command.

### 4.3 IFF grammar and formulas

| Opcode | Form | Words | GA100 disposition |
|---:|---|---:|---|
| `0x00` | NULL | 1 | skipped |
| `0x1b` | POLL_DW | 3 | generic decoder recognizes it; GA100 encoder rejects it |
| `0x1c` | MODIFY_DW | 3 | command, AND, OR |
| `0x1d` | WRITE_DW | 2 | command, data |
| `0x1e` | SET_FIELD | 1 | compact masked field write |
| `0x1f` | INVALID | 1 | skipped |
| other | unknown | unknown | stop; do not guess a length or resynchronize |

Continuation words are data, not independent commands. WRITE/MODIFY address:

```python
address = ((command >> 6) & ((1 << 22) - 1)) << 2
```

Bits 31:28 are not consumed by the recovered decoder and should be flagged as
noncanonical/unknown when nonzero. The recovered evidence does not establish a silicon-reserved-bit
rule, so calling them conclusively malformed would overstate the source.

SET_FIELD:

```python
fieldspec = (word >> 6) & 0x7f
bitindex = (word >> 13) & 0x1f
space = (word >> 18) & 0xf
offset = (word >> 22) << 2
width = floor(log2(fieldspec))
payload = fieldspec & ((1 << width) - 1)
and_mask = ~(((1 << width) - 1) << bitindex) & 0xffffffff
or_mask = payload << bitindex
```

Require `fieldspec != 0`, `space <= 13`, and `bitindex + width <= 32`. `fieldspec=1` is the
header-defined zero-bit/no-op form and must not be invented as a programming operation. Direct GA100
space IDs, recovered page bases and advertised target ranges are now resolved as follows:

| ID | Space | Base | Valid target range |
|---:|---|---:|---:|
| 0 | PMC | `0x000000` | `0x000000..0x000fff` |
| 1 | PBUS | `0x001000` | `0x001000..0x001fff` |
| 2 | PEXTDEV | `0x101000` | `0x101000..0x101fff` |
| 3 | PCFG | `0x088000` | `0x088000..0x088fff` |
| 4 | PCFG1 | `0x08a000` | `0x08a000..0x08afff` |
| 5 | PPRIV_SYS | `0x122000` | `0x122000..0x1227ff` |
| 6–9 | XP3G0–3 | `0x08b000..0x08e000` | matching 4-KiB page |
| 10 | PTRIM7 | `0x137000` | `0x137000..0x137fff` |
| 11 | PVTRIM | `0x00e000` | `0x00e800..0x00ffff` |
| 12 | PTRIM8 | `0x138000` | `0x138000..0x138fff` |
| 13 | PGC6 | `0x118000` | `0x118000..0x118fff` |

IDs are 100% certain from GA100 `private recovered source (location withheld)`; bases are 97–99% from direct GA100 block
ranges plus the recovered inherited `base|offset` mapping. PVTRIM and PPRIV_SYS prove why legal page
membership is insufficient: validate both the advertised range and a reviewed register/field
allowlist. The GV100 display label for ID 5 is a source typo; its address and direct GA100 name both
resolve to PPRIV_SYS.

### 4.4 IFF_RECORD is live interval/control metadata and a software-RAM selector, not OTP

`NV_FUSE_IFF_RECORD` at `0x820050` stores 9-bit START and LAST indices. The Level-2 four-card survey read `0x01fb01e8` (`START=488,LAST=507`) on every card while `EN_SW_OVERRIDE=0` and `IFF_SW_FUSING=0`. That exactly matches the active commands in the retained image at 488–507; its rows 508–511 are invalidations. The raw values/arithmetic are 100% certain. Confidence is 95% that the live register can report the latched active physical-IFF execution interval, because the owner cards' physical row images are still absent.

Recovered `private recovered source (location withheld)` also enables software override, derives a tail window from the true descriptor bounds, overwrites START/LAST, loads dedicated IFF RAM through `FUSEADDR`/`FUSEWDATA` plus `IFF_SW_FUSING`, and reads it back. GA10x physical reading explicitly sets `START > LAST` to disable IFF-RAM redirection and restores the fields afterward. Hardware-fusing setup clears override and START/LAST.

Corrected consequences:

- START/LAST do not move, erase, or repair the physical type-bit boundary (99%).
- Nonzero `IFF_RECORD` alone is not evidence of software redirection (100% from the four captures).
- The register can corroborate, but cannot solely establish, the active physical-IFF interval (95%).
- A controller dump can return software-IFF RAM when override/redirection is active (99%).
- Base GA100 reading lacks GA10x's explicit redirection-disable wrapper (100% source fact).
- A trustworthy dump must retain entry/exit `EN_SW_OVERRIDE`, `IFF_RECORD`, `IFF_SW_FUSING`, exact
  row-view provenance and interval stability; current RAY requires both software controls inactive.
- Changing START/LAST is itself a BAR write and cannot reclaim physical capacity (100%).

Additional recovered bug: directly calling the accessor with an empty software-IFF vector produces
`start = E + 1`; at `E=511` that is 512, outside the 9-bit field. Normal recovered `private recovered source` flow
skips an empty vector, so this is an accessor-edge defect, not a claim that every normal empty request
triggers it.

### 4.5 Exact retained-image calculation

For the retained 512-row image, under the explicit empirical hypothesis `S=222,E=511`:

```text
FF occupied prefix       222..292  = 71 words
blank shared interval    293..487  = 195 words
first live IFF B         488
active IFF               488..507  = 20 words / 9 commands
invalidated IFF          508..511  = 4 words
total shared interval    222..511  = 290 words
```

Decoded IFF:

| Rows | Command |
|---|---|
| 488-489 | WRITE `0x000d568 = 0x0000ef8f` |
| 490-492 | MODIFY `0x008c2c0`, AND `0xff7fdffb`, OR `0x00802004` |
| 493-494 | WRITE `0x0088ff4 = 0xffffff8f` |
| 495-496 | WRITE `0x00122434 = 0x009a4000` |
| 497-498 | WRITE `0x001226b4 = 0x0003c000` |
| 499-500 | WRITE `0x001224b4 = 0xfc001fff` |
| 501-502 | WRITE `0x00122634 = 0x00000008` |
| 503-505 | MODIFY `0x0000020c`, AND `0xdffffff3`, OR `0x2000000c` |
| 506-507 | WRITE `0x0008d170 = 0xa0802007` |
| 508-511 | four invalidated commands |

Re-encoding the same sequence cannot reuse 508-511 because all ones cannot become active commands without 1-to-0 transitions. The allocator skips those four and lands the live stream back at 488-507.

For this unchanged image, the recovered collision snapshot can be written:

```text
needed = FF_span + IFF_span + reserve
available = E - S + 1
```

For this image, `FF_span=71`, `IFF_span=24` including invalidated tail, and the recovered generic policy reserve defaults to 5:

```text
needed = 71 + 24 + 5 = 100
available = 290
policy slack = 190
```

Without the policy reserve, 195 zero words exist between current FF and IFF. Row 487 is currently
blank shared capacity, not a fixed IFF row. The second retained card has FF through 295, 192 current
blank rows, and 187 after the same five-row policy reserve.

This equation is **not** a general update algorithm. The recovered allocator validates capacity before
invalidating surplus old IFF rows. Shortening or removing the stream converts those rows to
`0xffffffff`; they remain spent and advance the FF-side frontier on the next scan. Correct planning
must materialize every proposed 0→1/invalidation on a clone, recompute:

```text
B_final = first live non-all-one type-1 row, else E+1
F_final = one past the last nonzero row before B_final, else S
require B_final - F_final >= reserve
```

Clearing/shrinking IFF does not automatically return capacity. An empty requested stream can
invalidate the old suffix and leave zero reclaimed gap even though the recovered precheck passed.

The five-row reserve is software policy for MATHS/IST, not a GA100 format requirement. Worse, `private recovered source (location withheld)` updates only the FF encoder while the IFF encoder performs the collision check, so the setter is miswired; FF-only requests also skip the IFF collision check entirely.

### 4.6 Recovered implementation defects

| Defect | Correct behavior | Certainty |
|---|---|---:|
| IFF encoder indexes `currentRow-i` before proving a multiword record remains above `S` | preflight the whole span before access | 100% |
| unsigned `currentRow >= S` exhaustion logic can underflow | checked signed/range arithmetic | 100% |
| candidate vector is mutated before capacity validation | mutate a clone; commit only after all checks | 100% |
| capacity is checked before surplus old-IFF invalidation | materialize the final clone, rescan `B_final/F_final`, then validate reserve | 100% |
| unknown opcode returns an error code through a `UINT32` row-count API | explicit tagged decode result; stop on unknown | 100% |
| truncation can warn and return a partial decoded prefix as success | make every truncated/unknown/malformed command fatal | 100% |
| decoder state can retain stale `m_HasIff`; record destination/order/tag handling is stateful/incomplete | reset/own all decode state and preserve ordering/semantic tags | 100% |
| rework path clears IFF rather than transforming it | preserve and validate complete source/destination streams | 100% |
| spare-row setter is routed to the wrong private recovered source | one explicit planner policy consumed by shared-capacity validation | 100% |
| reserve is bypassed for FF-only requests | shared capacity must always be checked | 100% |
| physical fuser lacks global illegal-clear preflight | validate all 512 old/new words before row 0 | 100% |
| base GA100 raw read can be SW-IFF redirected | record redirection state or use an authorized physical-view procedure | 99% |
| generic `VerifySwIffFusing()` is a no-op | independent replay/readback and post-reset verification | 100% |
| no recovered base-GA100 FF/IFF safety tests | treat source as evidence, not certification | 100% |

The complete source-defect ledger, including ignored JSON sequence, lost ATE/dont-care semantics,
destination-vector reuse and success-flag initialization, is in runbook section 28.12.

### 4.7 PBUS IFR post-reset evidence

GA100 exposes pure register observations at `0x1720..0x172c`: ROMADDR; BAR0ADDR, IFF_DONE, IDLE,
LASTEXEC and READINRMW; general ROM/IFR errors; IFF-specific timeout/field/space/length/opcode/PRI
errors; and ROMLEN. Recovered RM relies on `LASTEXEC`, not merely IFF_DONE, when classifying successful
execution. These registers were added to RAY's passive allowlist. A strong post-reset check combines
LASTEXEC, idle/done state, zero relevant errors, expected last addresses, exact row provenance and
direct target-register/functional verification. Clear errors alone are not proof of intended effects.

## 5. `ai-ws` four-card observations

### 5.1 Initial metadata/query-only scope

Allowed operations were sysfs/proc reads, PCI capability reads, `nvidia-smi`/NVML queries, and failed O_RDONLY BAR availability probes. The following were deliberately not done:

- no workload or CUDA context;
- no module load, including `gpcprobe`;
- no driver unbind/bind, reset, FLR, retrain, or power-policy write;
- no PCI config or BAR write;
- no `FUSEADDR`, `FUSECTRL`, `DEBUGCTRL`, `IFF_RECORD`, CP, option, or status write;
- no `/dev/mem` use;
- no physical FF or RIR controller read.

Query-only NVML/`nvidia-smi` is normal low-risk telemetry on these already-active cards and launches no
GPU workload or setter. It is not proof of zero internal activity: RM/GSP locks, wake behavior and
MMIO are opaque. This differs from explicit `FUSEADDR/CMD_READ` and RWL controller mutations, for
which no lock shared with proprietary RM has been demonstrated.

### 5.2 Host and access result

| Observation | Result | Interpretation |
|---|---|---|
| Host/kernel | `ai-ws`, Debian kernel `6.12.116+deb13-amd64` | capture environment |
| Python | 3.13.5 | remote compatibility target for the new tool |
| NVIDIA driver/firmware | 615.71.09 | all four CMP cards |
| `/dev/gpcprobe` | absent | no pre-existing passive BAR-read backend |
| NVIDIA driver | bound on all four | no maintenance-state BAR mapping attempted |
| sysfs `resource0` | 16 MiB, root-only; O_RDONLY reads return `EIO` on every card | metadata-only fallback |
| `/dev/mem` | present, but `CONFIG_STRICT_DEVMEM=y`, `CONFIG_IO_STRICT_DEVMEM=y` | not used; also outside zero-interference scope |
| physical FF | unavailable | needs address/command writes |
| RIR | unavailable | needs RWL/controller writes |

### 5.3 Per-card identity and current capability

| BDF | NVML index | UUID | Device/subsystem/rev | Current memory | NVML cores | Derived SM | VBIOS |
|---|---:|---|---|---:|---:|---:|---|
| `0000:01:00.0` | 0 | `GPU-e5c0668e-51da-3eb0-8fb9-77041e7dbc54` | `20c2:1585 a1` | 65,536 MiB | 4,736 | 74 | `92.00.6D.00.0A` |
| `0000:41:00.0` | 1 | `GPU-c94e781c-4c48-2f9f-5fb8-a5b7cb0ed788` | `20c2:1585 a1` | 65,536 MiB | 4,736 | 74 | `92.00.6D.00.0A` |
| `0000:82:00.0` | 3 | `GPU-4d9ed7a5-e70f-a745-442c-6852eb063cd9` | `20c2:1585 a1` | 65,536 MiB | 4,736 | 74 | `92.00.6D.00.0A` |
| `0000:c1:00.0` | 4 | `GPU-b5e43db6-e080-be45-f5b1-898bfffadf0c` | `20c2:1585 a1` | 65,536 MiB | 4,736 | 74 | `92.00.6D.00.0A` |

Index 2 is a Blackwell GPU, proving why a tool must never equate a requested BDF with CUDA/NVML index 0 or with enumeration order. NVML documents `nvmlDeviceGetNumGpuCores()` as a passive device core-count query. The driver reports compute capability 8.0; the retained CUDA mapping gives 64 cores/SM for 8.0, so `4736/64=74`. This is 99% confidence in current exposed SM count, not a defect mask.

### 5.4 Feature state

| Feature | All four cards | Correct conclusion |
|---|---|---|
| PCIe | `LnkCap`, `LnkSta`, and `LnkCtl2` are 5 GT/s x16; `LnkCap2` advertises only 2.5-5 GT/s | current and advertised state is Gen2 x16; capacitor width work does not unlock generation |
| sysfs max speed | unexpectedly says 2.5 GT/s while PCI capability says 5 GT/s | preserve both observations and flag mismatch; PCI config/current status establish actual 5 GT/s |
| ECC | current and pending Enabled; volatile/aggregate corrected and uncorrected totals all zero | ECC is already exposed and the queried counters contain no recorded events; this does not prove injection/correction coverage or new 80-GiB paths |
| MIG mode | current and pending Disabled | no state change attempted |
| MIG profiles | one `1g.64gb` profile, 63 GiB usable, 70 allocatable SM, 5 CE, no P2P/media | MIG plumbing is partly exposed but restricted; 70 is profile allocation, not total 74 SM |
| NVLink | driver says unsupported; topology shows PCIe paths only | no link is exposed/trained |
| media | advertised profile has DEC=0, ENC=0, JPEG=0, OFA=0 | no user-visible media instances in current configuration |
| clocks/power | current graphics 1455–1485 MHz across the snapshot, memory 1728 MHz; reported maxima 1695/1728 MHz; active power limit 150 W | current VBIOS/driver policy only; no offset, range, voltage, headroom or stability test |

The empty compute-process query is only an instant observation. The owner stated that the system was busy, so no decision relies on apparent idleness.

### 5.5 Later integrated-helper BAR survey

After the owner explicitly authorized module installation and direct GPU observation, the integrated
GPL helper was built for the running kernel and loaded with bound-controller transactions disabled.
Its two-pass fixed allowlist produced 302 reads/card, 1,208 total reads, zero helper/MMIO writes, zero
controller commands and zero OTP commands. The immutable artifact is
`170hx-ray-ai-ws-helper-bar-read-2026-11-17.json`, SHA-256
`54aa57ca135049f02fe5df9a52e314b1ef1844fe2a5bcaf7dec33204ad039a0e`.

All four cards returned the same critical sentinels:

| Register | Value | Narrow conclusion |
|---|---:|---|
| `FUSECTRL` | `0xe0040000` | command NONE, state IDLE; retain unrelated high bits |
| `DEBUGCTRL` | `0x00000000` | RWL/test controls observed clear |
| `IFF_RECORD` | `0x01fb01e8` | START 488, LAST 507 |
| `EN_SW_OVERRIDE` / `IFF_SW_FUSING` | `0` / `0` | software override/loading inactive |
| `CRC_STATUS` | `0x55` | both known halves present/no error; not semantic validation |
| EFP / DFP / bypass | `1` / `0` / `0` | necessary gate observations, not write eligibility |

The artifact was made with RAY 3.0.0, whose `passive` label included allowlisted direct reads. Under
RAY 3.1.1's five-level nomenclature it is Level 2 `bar-read`.

### 5.6 Semantic-read maintenance attempt

The selected `c1` card had no compute process or active display, but Xorg and persistence state had
not been removed before the sysfs unbind began. NVIDIA removed the device from its public list, then
blocked forever in `nv_pci_remove_helper()` on a nonzero internal usage count. Stopping GDM/Xorg and
unloading ancillary modules afterward did not clear it. The shell never reached the RAY MAIN/RIR
ioctl; no fuse-controller state changed. The exact chronology is in
`170hx-ray-ai-ws-maintenance-attempt-2026-11-17.md`.

`ai-ws` now requires an owner-authorized clean reboot and NVIDIA/display/CUDA validation. This is a
driver-lifecycle recovery hold, not evidence that the physical rows are unreadable and not permission
to use the bound-controller override.

## 6. Public contradiction ledger

### 6.1 `170hx_tips`: incomplete CP table and unsafe masks

| Type | Public behavior | Correct version | Certainty |
|---|---|---|---:|
| `BUG`, critical | `Gen3_unlock_en.md:71-73` claims a complete CP table, but `:169-186` omits FBP/FBPA/FBIO/ROP-L2 while parameters exist at `:116-120`; the seed/request loops never see them | include CP/OPT/masks `820234/820364/fff`, `820454/820368/ffffff`, `820460/82036c/ffffff`, `8202e4/8202c4/ffffff`, or refuse global override | 100% |
| `MODEL/BUG` | NVLink entry uses mask `0xffff` | `OPT_NVLINK_DISABLE_CP` is 3 bits; mask `0x7` | 100% |
| `BUG` | ECC override registers use `0x7fffffff` | defined masks are `0x00999999`, `0x003fffff`, and `0x0000000f`; reject undefined bits | 99% |
| `MODEL` | reads option after enabling override and labels it `fused` | capture physical/option before override; afterward label it effective option state | 95% |
| `UNSUPPORTED` | code includes `20c2`, while guide validation is explicitly one `2082` | one-card 10-GB volatile procedure is not 8-GB validation | 100% |

Enabling `EN_SW_OVERRIDE` after seeding the published table can select stale omitted topology shadows. This is the highest-risk new public-code contradiction found in this pass.

### 6.2 `cmp170hx-ffcalc`

| Type | Bug or wrong conclusion | Correct version | Certainty |
|---|---|---|---:|
| `MODEL`, critical | `ga100-fuses.json:24-28` uses logical FF bits as MMIO bits: Gen3 1/9, MAGIC_D 3, boot 6/7 | MMIO fields are `820250[0]`, `820520[25]`, `82057c[0]`, `820580[0]` | 100% |
| unsafe policy | burns both unresolved Gen3 candidates | exclude every unresolved field from an executable plan | 100% |
| `MODEL` | hard-codes rows 222-486 as complete FF | capture 512 rows twice; use descriptor/image-driven `B` and shared bounds | 100% fixed claim is false |
| `MODEL` | decoder rejects all type-1 and lacks null/chain31/all-ones/IFF | replay FF correctly and decode the suffix as variable-length IFF | 100% |
| `BUG` | missing PCIe evidence defaults to zero | missing stays unknown and blocks planning | 100% |
| `BUG` | defect-subset violation is only a warning | hard planning failure | 100% |
| `UNSUPPORTED` | capacity = live FBP count | require FBP/FBPA/FBIO/ROP-L2, half-site/HBM-site, L2-NoC, geometry, and no-fold testing | 99% |
| `UNSUPPORTED` | SM = GPC/TPC count | include PES, defect closure, effective status, and stability | 99% |
| `UNSUPPORTED` | `nvlink_ok` or `pcie_gen4_ok` follows from zero option bits | report only a sampled gate; require firmware/PHY/root-port/training/end-to-end proof | 99% |
| `BUG`, critical | simulator mutates logical state in plan order but never replays the merged physical rows | replay final physical image ascending and validate every irreversible prefix | 100% |
| `BUG` | missing old blocks default zero | authoritative old record/default required for every touched block | 100% |
| `BUG` | truncated defect/SBFE digest is identity; newest/interleaved dmesg values can be ingested | bind full BDF, UUID/ECID, VBIOS, physical label, session, full image hash, and structured cursor | 100% |
| `MODEL` | stores effective status under the option key | keep option, CP, status, defect, FPF, FF, and RIR typed separately | 100% |
| terminology | calls writable mapping/controller-command capture strictly read-only | call it non-programming; it is operationally mutating | 100% |
| `UNSUPPORTED` | a no-op burn is called zero-risk | it irreversibly consumes OTP and exercises the programming path | 100% |

### 6.3 Local `ffplan.py3`

This local planner is safer than public burners because it requires two 512-row passes, hashes inputs, checks CRC status and defect containment, reserves rows, and keeps programming eligibility false. It still needs these corrections:

- hard-coded start 222 and rejection of known all-ones/chain31 semantics are conservative but incomplete;
- absent blocks default to zero, and an already-zero target can be called complete without authoritative block evidence;
- identity lacks UUID/serial/VBIOS/physical label/session;
- `logical-plan-complete` should be `logical-transform-complete-but-non-operational`;
- RIR, IFF, override/redirection, security/electrical eligibility, partial recovery, topology closure, and prefix safety are absent;
- sorting records by `(chain,block)` does not prove every programmed prefix is boot-safe.

Certainty for each code observation: 100%.

### 6.4 Local `ffdump`

- Overwrites fused values with status under one key; this is especially wrong for 3-bit NVLink group option versus 16-bit status/control. `MODEL 100%`.
- Uses the weak truncated defect/SBFE pseudo-identity. `BUG 100%`.
- Samples options once around two row passes, so option stability is not proven. `INCOMPLETE 100%`.
- `read_only:true` means no PROGRAM; it can write runtime-PM policy and PCI memory decoding. `TERMINOLOGY 100%`.
- Requires driver unbind, making it unsuitable for the current busy-card scope. `100%`.
- Positive: full BDF/device checks, two full row passes, no PROGRAM, and address restoration make it a better maintenance collector than most public scripts.

### 6.5 `170hx-rir-tool` and related scripts

| Type | Bug/conclusion | Correct version | Certainty |
|---|---|---|---:|
| `BUG`, critical | `ga100_rir.c` does not enforce vendor/device/identity/ownership; arch mismatch only warns | exact allowlisted BDF/ID plus manifest and exclusive maintenance state | 100% |
| `BUG` | writes `FUSECTRL=0` before proving command-none + idle | non-mutating full preflight before any controller write | 100% |
| `BUG` | clears RWL and restores `dc & ~RWL`, not exact entry debug state | save/restore exact state or abort on unexpected entry | 100% |
| `BUG` | iterates 16 RIR slots but reports denominator 8 | used/16, free `16-used` | 100% |
| `BUG` | global override enable does not seed all CP shadows | seed/verify every affected plane first | 100% |
| `BUG` | Gen4/general paths mutate before final confirmation | all review/identity checks before first mutation | 100% |
| `BUG` | silently truncates input and can return success on mismatch | reject out-of-range; mismatch is hard failure | 100% |
| `UNSUPPORTED` | bare RIR retry/rewrite called harmless | never auto-retry OTP; diagnose exact partial state | 100% |
| `BUG` | encode-only mode opens hardware before dispatch | encode-only must have no hardware open | 100% |
| `UNSUPPORTED` | status reports call narrow gates HBM/PCIe/NVLink/ECC readiness | label narrow observations and require full dependencies | 99% |
| `MODEL` | `rir_verify_remote.py` uses obsolete scrambled decode and `512+r` | GA100 linear entries at RIR rows 0-7 | 99% |
| terminology | verify script says read-only while writing RWL/FUSEADDR | non-programming, operationally mutating | 100% |

### 6.6 JRex gist

- Treats `EN_SW_OVERRIDE=0` as a fuse-level host-route closure; it is runtime control and DSOV is separate. Later VFI evidence supersedes the universal conclusion. `100%`.
- Calls `OPT_SECURE_NVLINKS_PHYSICAL_DAMAGE_WR_SECURE` a physical-damage flag; it is write-security policy. `MODEL 100%`.
- Targets first matching GPU for MMIO, queries all GPUs elsewhere, and runs CUDA on device 0; the tested card can differ. `BUG 100%`.
- CUDA bonus violates passive/busy-card scope. `100%`.
- Collapses 3-bit group, 12-bit per-link, and 16-bit control/status NVLink fields. `MODEL 100%`.

### 6.7 `ga100-fuse-re`

The dedicated adversarial report contains the full proof. Principal corrections:

- six-bit chain model is wrong; bit 5 is IFF type (`100%`);
- rows 222-331 are a scan window, not the pool (`100%`);
- three equal expanded masks are distinct FBIO/FBPA/ROP-L2 fields (`100%`);
- `0x0923 -> 0x8fa7` is specimen-specific and has reachability counterexamples (`99%`);
- row18 bit8 is `GLOBAL_POISON_DIS` primary alias (`99%`);
- `0x820580` is boot-Gen3 disable; main Gen3-speed gate is `0x820250` (`100%`);
- dumper is non-programming, not operationally read-only (`100%`);
- `0x420004c1` changes only FBP; it is not an 80-GiB transaction (`100%`);
- hard-coded local paths and cited missing sweep artifacts break reproducibility (`100%`);
- “nine burns” and completion claims overstate the underlying report (`99%`);
- anonymous AI files are not independent corroboration (`100%`);
- “Hynix only uses chains 1/2” is not SKU-wide (`99%`);
- existence of an analog programming window does not make a card plan safe (`100%`).

### 6.8 CMPGlitch FF tool family

#### `ff_dump.py`

- warns and proceeds when documentation says bad idle/CRC is refused;
- ignores command state, forces controller idle, and does not restore address;
- lacks null/chain31/all-ones/first-IFF decode;
- fixes rows 222-487 and uses one pass;
- calls every zero row available, including internal holes;
- lacks vendor/device/identity/exclusivity checks.

All are `BUG/MODEL 100%`. “Read-only” means non-programming only.

#### `ff_burn.py`

- prerequisite gate omits DFP, BYPASS, option status, secure/raw aliases, and electrical source (`INCOMPLETE 99%`);
- prerequisite check itself writes controller/address state (`100%`);
- arbitrary row/word input lacks specimen schema, old/new validation, and hashes (`BUG 100%`);
- silently masks words and uses unresolved fixed bounds (`100%`);
- does not revalidate immediately before PROGRAM after an unbounded prompt (`BUG 100%`);
- clears unexpected RWL and continues instead of freezing evidence (`BUG 100%`);
- verifies only row equality, not replay, dependencies, cold state, or feature behavior (`INCOMPLETE 100%`);
- calls programmed no-op harmless although it consumes OTP (`UNSUPPORTED 100%`).

#### `ff_derive.py`, `ff_derive_pes.py`, PCIe/NVLink derivation

- missing defects and old blocks default to zero; missing blanks can yield `row=None` while logical verification still passes;
- target omits PES/ROP-L2 despite a documented failure from incomplete topology;
- newest filename substitutes for identity;
- raw zero holes substitute for append frontier/first-IFF reachability;
- `--noop` is called zero-risk;
- PES follow-up hard-codes one card and assumes a prior burn without recapture;
- PCIe clears both unresolved Gen3 candidates, fixes row 305, and conflates width capacitor work with generation;
- NVLink calls three group bits three links, defaults defect to zero, masks invalid input, fixes row 308, and omits board/ROM/training.

All direct code defects are `100%`; claimed feature sufficiency is `99-100% unsupported`.

#### `ff_magic_derive.py` and restore

- Only `MAGIC_D[25]` has direct Gen4 meaning; names for surrounding reserved bits come from one-card differences (`UNSUPPORTED 99%`).
- Narrative bit numbers conflict with its own constant (`MODEL 100%`).
- Scanner ignores read failures/first-IFF, chooses the first zero, and permits whole-block clear/restore (`BUG 100%`).
- “Restore pre-burn state” is physically impossible; only later logical supersession may be possible if capacity/access remain (`MODEL 100%`).

#### `open_wdata_plm.py`, `sw_override.py`, `final_check.py`

- WDATA script warns on bad DSOV/override state and writes anyway (`BUG 100%`).
- SW override claims one toggle touches nothing else and seeds no CP planes (`BUG 100%`).
- Final check hard-codes one topology, calls effective options permanent, mixes BDF with GPU index 0, accepts Gen>=3 and width>=4 for a Gen4 x16 goal, uses a generic SM threshold, can pass after BAR failure, and uses system-wide Xids (`BUG/MODEL 100%`).
- It lacks cold-retention, no-fold memory, thermal, AER, and trained-NVLink validation (`INCOMPLETE 100%`).

#### Auxiliary PCIe tools

- bandwidth test always uses device 0 and actively loads it; bandwidth alone does not prove link state (`100%`);
- Gen4 probe writes whole A100 CYA/VSEC constants and ignores verification/training failures (`UNSAFE/BUG 99-100%`);
- fuse test turns one multi-bit difference into four fields and uses a false success/failure dichotomy (`UNSUPPORTED 99-100%`);
- PHY enable accepts unbounded rate values that can spill a two-bit field, can clear unknown CYA bits, ignores write failures, and verifies speed without retained width (`BUG/UNSAFE 100%`);
- read-only PHY probe's causal narrative is anonymous external inference (`70%`, not ground truth).

#### `cmp_burn.md`

The document is useful one-card history, not a universal recipe. Its first incomplete pass caused GSP failure; it assumes universal row bounds, clears both Gen3 candidates, uses only the 3-bit NVLink group field, and assigns Gen4 meaning to reserved one-card differences. “Permanent but reversible” must become “OTP is irreversible; a later logical supersession may sometimes be possible.” It did not verify every prerequisite, and its 128-SM result was later distinguished from a stable/native target. ECC and NVLink were explicitly untested. Certainty: `99-100%` for these corrections.

### 6.9 Pico VFI and current `ga100vfi`

| Type | Public behavior | Correct version | Certainty |
|---|---|---|---:|
| `MODEL`, critical | classifier calls `0x8200fc==ffffffff` “both PLMs open” | it is option PLM only; read `8200f4` WDATA and `8200f8` controller separately | 100% |
| `UNSUPPORTED` | classifier pass implies burn eligibility | it is a glitch phenotype; many controller/security/electrical gates are absent | 100% |
| `BUG` | classifier enables global override and leaves it set without CP seeding | observation must not mutate; any override experiment seeds all planes in maintenance state | 100% |
| `BUG` | baseline support exists but callers invoke `classify(bar)` without one | shipped paths do no baseline comparison | 100% |
| `BUG` | FPF considered readable if merely not all-ones | reject BADF/PRI sentinels and require repeated stability | 100% |
| `MODEL` | one spare field is programming-state proof | it is one indicator only | 100% |
| `UNSUPPORTED` | lost link = over/deep glitch | ambiguous censored outcome: reset, power, timing, PCIe, or damage | 90% |
| `BUG` | BAR helper lacks exact identity/ownership lease | bind to manifest and exclusive state | 100% |
| `MODEL` | DSOV=0 alone makes shadows writable | PLMs and override/control planes remain separate | 100% |
| `SUPERSEDED` | always re-sense after success | branch on measured EFP/gate state | 100% |
| `INCOMPLETE` | “last record wins” without IFF boundary/capacity | require reachable physical replay and shared-capacity checks | 100% |
| `BUG` | Pico 2 W treated as RP2350B | official Pico 2 and Pico 2 W use RP2350A | 100% |
| `UNSUPPORTED` | one-card timing/14% success is portable | specimen/setup/temperature-specific starting evidence | 100% non-universality |

Current Kate `ga100vfi` is appropriately cautious: no burner, evidence-bound captures, and eligibility remains `Unproven`. Its direct-indicator set omits required EFP and BYPASS checks despite capturing EFP; this is an evidence gap, not unsafe approval, because it never promotes eligibility. Correct label: incomplete indicators, `100%`.

### 6.10 `gpcprobe`

The kernel module's ioctl path performs only `readl`, but its metadata has at least five direct errors:

- PCIe lane-disable option is 2 bits, not 16;
- `0x820580` is boot Gen3 disable, not main Gen3-speed disable;
- control per-link field is 12 bits, not 3;
- control PCIe lane field is 2 bits, not 16;
- spare FS is 32 bits, not 16.

Certainty `99-100%`. Its fixed 16-MiB concurrent BAR mapping is not an ownership model, and inferred 96-GiB density is software-configuration inference, not HBM-die identification (`90% unsupported`). Upstream `gpcprobe` was not loaded. The later module was RAY's corrected, allowlisted GPL derivative with a distinct ABI and device node; that direct-read pass is reported in section 5.5.

The bundled `fuse_window_read.py` is zero-BAR-write, but its blind `0x820000-0x821000` sweep is not proven side-effect-free, includes `FUSEWDATA`, opens the device unnecessarily O_RDWR, and uses unaligned sentinel `0x1536`, which the module rejects. A correct collector uses O_RDONLY, an explicit passive-read allowlist, full BDF correlation, and stable passes.

### 6.11 Consensus wiki, messages, and historical conclusions

Consensus wiki corrections:

- it is a July LLM-assisted synthesis based mainly on two 10-GB cards, not an 8-GB physical-fuse study;
- “programming closed,” “>70 SM closed,” “Gen3/4 impossible,” “NVLink impossible,” and “device ID closed” are superseded;
- `0x820078/7c` are status, not programming command ports;
- no observed defects is not permission to enable all;
- `DEVIDB=DEVIDA+0x40` is not universal;
- five-versus-six HBM stack claims remain unresolved;
- failed 10-GB software 80-GB work does not disprove the 8-GB physical route;
- ECC field existence does not prove ECC routing;
- NVLink group/per-link/control/status fields differ;
- header presence does not prove a populated board or working firmware path.

Register corrections are `99-100%`; board extrapolations remain below 50% when untested.

`ff_message1.txt` is a useful double-sampled option collector, not a 512-row dump or burn plan (`INCOMPLETE 100%`). `ff_message2.txt` contains two override-active BDFs, reports 2/8 RIR slots instead of 2/16, overcalls narrow NVLink/Gen4 gates, and treats mask arithmetic as memory proof (`99-100%`).

For `ff_message3.txt`, the retained evidence gives:

- “corroborates exactly”: 0%;
- alleged row-303 IFF canary: 10%;
- rows 306-487 blank claim: 0% for the retained image, whose blank interval starts around 293;
- rows 252/289 chain31 claim: 0%, both are chain 2;
- GPC1 defect claim: unconfirmed;
- `IFF_RECORD.START=488` as a live report/correlation of the active interval: 95% after the four-card
  `488..507` observation; as sole physical-boundary proof: 0%;
- reopening or repairing physical FF by writing START/LAST: 0%;
- writing STATUS_OPT: 2%, headers mark it read-only.

Its valid cautions are OTP irreversibility, the type-bit boundary, later reachable supersession, and capacity reservation.

## 7. Correct replacement tool architecture

[`170HX-RAY.py`](../170HX-RAY/170HX-RAY.py) is the canonical single CLI; the fully no-write
[`ga100_readonly_audit.py`](../ga100_readonly_audit.py) is retained unchanged as its frozen v1.0.3
predecessor. “Single tool” means one distribution and schema with separated capabilities:

- `passive`: metadata and optional query-only telemetry, no direct BAR access;
- `bar-read`: fixed-allowlist `readl`, zero device-MMIO writes (ABI 5 may take a non-waking software PM reference);
- requested-default `semantic-read`: controller-based physical capture only in an exclusive unbound
  maintenance state; otherwise automatic, recorded downgrade;
- `volatile-write`: named policy level and offline dry-run only (legacy alias `read-write`); and
- `otp-write`: readiness/refusal only (access alias `full-write`).

Query-only NVML/`nvidia-smi` is allowed during active inference because it invokes supported query
interfaces, launches no GPU workload and calls no setter. RM/GSP locks, wakeups and MMIO remain
opaque, so this is not claimed zero-internal-write. Direct `FUSEADDR/CMD_READ` and especially RWL are
different: they mutate global controller state without a demonstrated lock shared with proprietary
RM, and are refused while bound/busy.

Existing `gpcprobe` has only INFO/READ32, omits PCI domain and controller locking, uses the wrong
64-bit BAR type test, assumes a fixed 16-MiB map, and was absent on `ai-ws`. RAY never loads it
automatically. The integrated ABI-5 `170hx_ray.ko` independently reimplements the GPL ioctl/BAR
shape with full-domain identity/generation, verified BAR resources, allowlisted READ32, atomic
two-pass MAIN_FF and RIR operations, exclusive ownership, bounded state restoration and no generic
WRITE32/OTP surface.

RAY retains the predecessor's full-domain identity, metadata fallback, curated register reads,
multi-pass sentinels, typed planes, exact FF/IFF parsing, header/alias inventory and exclusive-create
outputs. It adds RIR decoding with duplicate-address ambiguity, the complete IFF space/range/final-
frontier model, per-field evidence, goal dependency plans, canonical plan integrity and a dry-run
`apply`. Offline analysis emits all 30 logical catalog entries without filling missing FF records
with zero, all 547 direct-header conventional alias groups as unassembled literal pieces, and a
conditional cloned post-RIR conventional-fuse sense view. It also has a confirmation-only
`full-write` readiness path that always returns `EOPNOTSUPP` and invokes no backend. Recovered
`private recovered source (location withheld)` excludes
fuseless fuses from RIR, so FF/IFF is not re-decoded through that clone; an in-interval RIR target is
flagged anomalous. Duplicate RIR addresses refuse replay. Matching BDF/UUID is
only specimen-binding evidence: without repeated passes and atomic-helper attestation, the derived
view is uncertified and has no planning authority. Caller-declared physical provenance is likewise
not collector certification. All generated physical-operation lists are empty and
`executable:false`; nonempty operations and `--execute` are rejected. The canonical hash is self-
consistency only, not a signature or review authorization.

## 8. Goal-by-goal implication of current evidence

| Goal | Live state | Likely logical planes to inspect after an authorized maintenance capture | Current strategy/status |
|---|---|---|---|
| 80 GB HBM | 64 GiB on all four; ECC on; no physical masks | FBP/FBPA/FBIO/ROP-L2 option, CP, status, defect; half-site/HBM-site, L2-NoC, geometry | blocked on raw per-card defects and topology closure; no public payload |
| More SMs | NVML 4,736 cores = 74 SM each; profile allocates 70 | GPC, all TPC, PES, SYS_PIPE, option/CP/status/defect | image predictions remain hypotheses until masks are captured; never copy another card |
| Gen4 x16 | current/capability Gen2 x16 | Gen3-speed, MAGIC_D[25], boot Gen2/3, lane group, firmware/PHY/root-port/equalization | capacitor mode solved width only; fuse-only conclusion unsupported |
| NVLink | unsupported/no trained links | 3-bit IOCTRL-group disable/defect, 12-bit per-link, 16-bit control/status, ROM/board/power | separate board/firmware project; no fuse-only plan |
| ECC | already Enabled current/pending, counters zero | ECC option plus feature overrides and new memory-path health | do not burn merely to “enable ECC”; validate current correction and retest after memory changes |
| MIG | mode disabled; one restricted 1g.64gb profile visible | SW_SMC, SYS_PIPE, GPC/TPC/PES, identity/VBIOS/policy | partial capability exists; goal is full profile/policy enablement, not one-bit MIG |
| NVDEC/NVJPG/OFA | current profile exposes zero | media disable/CP/defect/status, HS gates, firmware/engine presence | register existence only; no validated physical map or functional plan |
| A100 ID/VBIOS | 20c2, common CMP VBIOS | DEVIDA/B, override-disable, SKU conversion candidates, signed ROM/board/HBM policy | separate high-risk identity project; simulator ROMs are not flash candidates |
| OC/frequencies | current max clocks reported by driver; no fuse evidence | speed selectors, Vmin/bin/NAFLL/power calibration | keep calibration/power fuses out; reversible clock research only |

## 9. Certainty and hard unknowns

| Claim | Certainty |
|---|---:|
| FF 5/1/10/16 grammar | 100% |
| FF upward / IFF backward shared interval | 100% |
| first non-all-one type-1 word begins IFF | 99% |
| START/LAST can select SW-IFF RAM and cannot repair physical OTP | 99% |
| With override/fusing inactive, live `IFF_RECORD=488..507` can report/corroborate the active physical-IFF interval | 95% (raw four-card value 100%) |
| retained image first live IFF is 488 | 100% |
| retained image active IFF decode in section 4.5 | 100% |
| five spare rows are software policy, not format | 100% |
| GA100 needs a synthesized IFF CRC | 5% |
| official descriptor start is 222 | 85% |
| official descriptor end is 511 | 95% |
| strict no-controller-write live 512-row capture is possible through known controller APIs | 0% |
| all four live cards currently expose 64 GiB / 74 SM / Gen2 x16 / ECC | 99% |
| live card-specific defect masks are known | 0% |
| any current public output is safe burner input | 0% |
| a named register/address alone proves an unlock | 0% |

Hard unknowns that must remain explicit:

1. authoritative GA100 descriptor bounds and full name-to-FF mapping;
2. physical/raw row and RIR images for each of the four exact cards;
3. exact per-capture proof that a future row dump is physical rather than SW-IFF redirected;
4. exact defective versus policy-disabled topology for every card;
5. safe dependency closure and prefix ordering for each target;
6. CMP-board programming-source circuit, polarity, and executor sequence;
7. complete NVLink board/ROM path;
8. signed, board-compatible A100 identity/VBIOS path;
9. media-engine physical population and firmware;
10. end-to-end stability of every newly enabled memory/compute unit.

## 10. Final decision

The corrected next step is not to burn a test word. It is to preserve both four-card baselines and the
failed-transition evidence, obtain owner approval for a clean `ai-ws` reboot, and validate the entire
NVIDIA/display/CUDA stack. Only then should a new maintenance window be prepared with persistence,
display and every GPU client stopped **before** unbind. Two complete physical-row/RIR captures per
card require the integrated atomic-helper attestation plus redirection/controller/CRC/debug
provenance and must be analyzed offline before any target is calculated.

Until then:

- do not run public burners;
- do not run another live GPU command on the current half-unloaded `ai-ws` state;
- do not use `allow_bound_controller=1` to bypass the failed maintenance transition;
- do not call a controller-command dump read-only;
- do not default missing fields to zero;
- do not use another card's row, mask, or timing values;
- do not treat ECC, MIG, NVLink, Gen4, capacity, or SM arithmetic as physical proof;
- do not synthesize a GA100 IFF CRC;
- do not program any word whose full-image, shared-capacity, defect, dependency, prefix, and recovery checks are incomplete.

The only justified status is **research-ready; metadata and allowlisted BAR evidence preserved;
semantic-read not yet acquired; host recovery and a clean unbound maintenance window required;
permanent execution blocked**.
