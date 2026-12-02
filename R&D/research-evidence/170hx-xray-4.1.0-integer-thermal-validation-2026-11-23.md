# XRAY 4.1.0 integer-storage and thermal validation

Date: 2026-11-23 (Europe/Rome)  
Release: XRAY 4.1.0, primary helper 4.0.0/ABI 6, dedicated thermal helper
1.0.0/native-LP64 ABI 1  
Live host: `ai-ws`, Linux `6.12.116+deb13-amd64`, NVIDIA driver `615.71.09`  
Targets: four driver-bound CMP 170HX devices, PCI ID `10de:20c2`

## Disposition

XRAY 4.1.0 is validated for the new operations claimed here:

- fourteen CUDA typed **storage-traffic** classes, including packed INT4 and
  UINT4 and native integer storage widths through INT64/UINT64;
- a pure fixed-register GA100 thermal capture with zero MMIO writes;
- an explicitly authorized semantic GPC snapshot with one trigger, all 24
  GPC/BJT selectors and mandatory selector restoration;
- strict direct-NVML temperature, thermal-settings and threshold collection;
  and
- integration into the diagnostics orchestrator with exact source-identity,
  restoration and partial-failure validation.

This is not an INT4/INT8 arithmetic or Tensor Core TOPS benchmark. It is not a
fresh HBM IEEE1500 transaction, external board-sensor discovery, a universal
CMP population rule, a held-glitch `2080`, a converted `20b5`, an OTP safety
qualification or post-unlock stability evidence.

The earlier
[`integer-temperature`](170hx-xray-ai-ws-integer-temperature-v4.1.0-2026-11-23/)
capture remains immutable. Its integer result is controlling for the typed
storage measurements, while its thermal component is explicitly a
**pre-final public-probe capture**. Final thermal-helper and NVML authority is
the separate
[`thermal-helper-final`](170hx-xray-ai-ws-thermal-helper-final-v4.1.0-2026-11-23/)
record. No preliminary artifact has been silently relabelled.

The preliminary README's phrase “canonical sites A/C/D/F” is superseded as
label language only. The retained membership result is unchanged: firmware
ordinals 0, 2, 3 and 5 were live. XRAY's A/C/D/F and public `hbmmap`'s A/B/C/D
are different presentation labels for those same memberships.

## Runtime and contract validation

| Surface | CPython 3.9-slim | CPython 3.14-slim | CPython 3.15.2 |
|---|---:|---:|---:|
| research package | 210/210 pass | 210/210 pass | 210/210 pass |
| sanitized package | 211/211 pass | 211/211 pass | 211/211 pass |
| research frontend self-test | pass | pass | pass |
| sanitized frontend self-test | pass | pass | pass |

The focused diagnostics/temperature suites pass 54/54 in both editions. The
thermal-helper source/UAPI contract suite adds 9/9 passes in both editions.
The hardware-inert C ABI test passes. A forced Linux Kbuild reproduced the
loaded module's SHA-256 exactly.

The normal and sanitized shared diagnostics, helper, UAPI and tests are
byte-identical. The sanitized tree contains no case-insensitive occurrence of
the protected source-tree name. These checks establish release behavior and
identity, not undocumented hardware semantics.

## Integer and floating storage traffic

The live command used a 512-MiB buffer and 50 measured copy iterations per
type. The destination was poisoned after warm-up and verified with a complete
host scan after each type. All 56 card/type results passed.

| Storage class | Logical form | Physical unit measured |
|---|---|---|
| FP16, BF16 | floating | native 16-bit scalar |
| FP32, FP64 | floating | native 32/64-bit scalar |
| INT4, UINT4 | integer | two logical nibbles packed into each byte |
| INT8, UINT8 | integer | native byte |
| INT16, UINT16 | integer | native 16-bit scalar |
| INT32, UINT32 | integer | native 32-bit scalar |
| INT64, UINT64 | integer | native 64-bit scalar |

Representative signed results, in decimal GB/s and counting one read plus one
write, are:

| BDF | INT4 | INT8 | INT16 | INT32 | INT64 |
|---|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 485.708205 | 485.915278 | 849.338250 | 1243.567343 | 1499.550930 |
| `0000:41:00.0` | 486.226218 | 486.257767 | 849.475846 | 1243.036617 | 1499.851210 |
| `0000:82:00.0` | 483.259297 | 483.116797 | 845.625820 | 1240.918345 | 1500.065746 |
| `0000:c1:00.0` | 475.941844 | 476.023944 | 835.185969 | 1234.141523 | 1498.865004 |

Each card reported 74 SMs and 68,070,735,872 usable bytes during this run.
INT4 and INT8 have almost equal physical-byte rates because this kernel copies
storage; it does not issue integer multiply/accumulate operations. The values
therefore have 100% certainty as the retained measured storage-traffic result
and 0% applicability as a claim of native INT4/INT8 arithmetic throughput.

The integer evidence is bound by:

| Item | SHA-256 |
|---|---|
| integer capture README | `057322fa922712c00c18ff7c25bcecb18787125ba120dae9104565b5b4f7ee00` |
| `integer-bandwidth-all.json` | `ef518ad5d0c3b7e39f8cbc8a3fc142c54965791262c854c0c74bd6389d26f9ce` |
| CUDA source | `e7a303e37fe2148225fa5e9171cfdbe9db84e49704a40981141b183ac0cff9ec` |
| live CUDA binary | `71eab6f089bd7db2f3afdafbf021510608261a085d0109f7b62a152fd4e3a842` |

## Thermal sensor census

### GPC/BJT endpoints

GA100 exposes 8 GPC selector indices times 3 BJT indices, or 24 addressable
endpoints. Each owner card has exactly 15 valid endpoints: all three BJTs on
five non-floorswept GPCs.

| BDF | `STATUS_OPT_GPC` | observed enabled GPCs | valid endpoints |
|---|---:|---|---:|
| `0000:01:00.0` | `0x23` | 2, 3, 4, 6, 7 | 15 |
| `0000:41:00.0` | `0x49` | 1, 2, 4, 5, 7 | 15 |
| `0000:82:00.0` | `0x15` | 1, 3, 5, 6, 7 | 15 |
| `0000:c1:00.0` | `0x85` | 1, 3, 4, 5, 6 | 15 |

`OPT_TS_DIS_MASK=0` on all four cards. The TS and GPC-disable masks predict all
60 valid and all 36 invalid selector outcomes exactly. This is 100% agreement
for these four captures, not a claim about every CMP 170HX. Eight aggregate
temperature words per card are provider/configuration, offset, maximum and
average channels; they are not eight additional physical diodes.

### HBM sites and latch aliases

The GA100 architecture defines six HBM thermal-site ordinals. Firmware ordinals
0, 2, 3 and 5 are live in this 64-GiB topology; ordinals 1 and 4 are absent.
XRAY's sequential A--F presentation calls the live set `A`, `C`, `D`, `F`,
whereas public `hbmmap`'s historical presentation calls the same memberships
`A`, `B`, `C`, `D`. Firmware defines ordinals and candidate-FBPA membership,
not letters; neither letter scheme is physical authority.
Twenty-four FBPA apertures were examined and 16 live views had the required
temperature context. Four FBPA aliases map to each live physical site, so the
counts mean:

- six architectural site ordinals/memberships;
- four live physical sites on these specimens;
- 24 addressable FBPA views; and
- 16 live/context-qualified latch views.

The collector accepted a latch only with live `INSTR=0x0f`, `MODE=0x08` and
SHWIR opcode `0x0f`. It did not initiate a new IEEE1500 transaction. The seven
context/DATA fields are sequential and non-atomic, so this proves the observed
latch contents and context but not their age, freshness or firmware owner.

### Direct NVML surface

The retained direct ctypes collector uses exact structure layouts and preserves
every return code, timestamp and value type. It implements memory-temperature
field 82, threshold fields 193--196, subdegree field 308,
`nvmlDeviceGetTemperatureV`, `nvmlDeviceGetThermalSettings`, margin temperature
and legacy threshold queries. The relevant API and structure contracts are in
NVIDIA's official [device-query API](https://docs.nvidia.com/deploy/nvml-api/latest/api/group__nvmlDeviceQueries.html)
and [device-structure reference](https://docs.nvidia.com/deploy/nvml-api/620/api/group__nvmlDeviceStructs.html).

On the four cards:

- field 82 returned 47/48/48/47 °C in the pure pass and 47/48/48/45 °C in the
  later semantic pass;
- `TemperatureV(GPU)` returned 31/33/31/31 °C;
- `TemperatureV(GPU_MAX)` was unsupported;
- `ThermalSettings(ALL)` exposed one GPU-internal/GPU-target slot per card;
- legacy shutdown/slowdown/memory-max/GPU-max thresholds were 98/95/95/85 °C;
- acoustic/GPS thresholds and margin temperature were unsupported; and
- field 308 returned per-field invalid argument.

Field 82 is a combined memory-temperature channel, not a per-HBM-site sensor
inventory. Unsupported and failed fields remain null with exact error codes;
they are never converted to zero. Query-only API semantics also do not prove
that proprietary RM/GSP internals perform no operational writes.

## Exact transaction and identity proof

The final fixed helper maps exactly the attested 10-MiB BAR window for device
IDs `20c2`, `20b5` or `2080` and exposes no caller-selected MMIO primitive.
Its only semantic write sites are the snapshot trigger at `0x0002085c` and
selector at `0x00020840`.

| Capture | Reads/card | Writes/card | Result |
|---|---:|---:|---|
| pure | 206 | 0 | pass on all four cards |
| semantic | 345 | 26 | pass on all four cards |

The 26 semantic writes are exactly one trigger, 24 selector programs and one
mandatory selector restore. Every journal records trigger self-clear,
completion, equal entry/exit selector, no selector race, unchanged autopoll
words, unchanged HBM sentinels, and population-mask agreement. The helper
never writes `TS_AUTO_CONTROL`.

Both orchestrator reports finished `completed`, with verified target BDFs,
temperature status `pass` and empty validation-error arrays. Xid logs before
and after are empty. The helper was unloaded cleanly; no GPU reset, driver
unbind, VBIOS operation, fuse-controller transaction or OTP command occurred.

| Final thermal item | SHA-256 |
|---|---|
| evidence README | `7ee4db65460d4df8469cf5c86dfda7f7e29038c6faa1263c8aa0acfe0cbbe1b5` |
| evidence `SHA256SUMS` | `95cc643cbf13ffe4499aa35c6e3c31f908fbeb39a5bdb910fd765e74950430b7` |
| `pure-all.json` | `21553d399e3b324c2476b21c2ffaac71d06bb59afacc57e8305ccd9055814690` |
| `semantic-all.json` | `d171f3778256c6e2790c333da428d90e63b1f8828a3036b0e1fa32dd5b497e51` |
| `diagnostics-pure.json` | `a02c7fae38eae5ccb1df8e953a1bcb790bfc675eeb1c345b518ae86f665ade30` |
| `diagnostics-semantic.json` | `0920c5c004082b1fcc2586b73f38813f98a649f51dd184b5d3553972bf105364` |
| build/runtime transcript | `d5b61176e34a0e129b64e0030368a69b31b67c5dd1a416e4230bf6d8fcd88ab4` |
| thermal helper source | `83c45041f40a6c3733716cd4a2e99751657d16e93b7b7e2294d27054a36b35a8` |
| thermal UAPI | `b01168f5ae0f87c4fb6905ac26ba0bafb0a4ebb7b63315d6578ee723abe7ba48` |
| loaded/rebuilt module | `eb1ce6045b22069acde74aac6e01854f1352b10c12b4f7d0387f51ec6224710e` |

## Adversarial corrections included in 4.1.0

The validation covered the following failure modes rather than only a
successful happy path:

1. Every GA100 definition places `TS_AUTO_CONTROL.AUTO_POLLING` at bit 15.
   Public `matstatman/hbmmon` commit
   `59735878cd99f80be185f3449856bdb09bb56f63` uses bit 17. On observed word
   `0x005a8834`, it produces `0x00588834`, leaves autopoll enabled and changes
   the interval from `0x5a` to `0x58`. XRAY does not write this register.
2. The NVML collector asserts exact ctypes sizes/offsets and does not allow an
   outer field-query failure to turn zero-initialized items into successes.
3. Validators independently recheck version, workload gate, utilization,
   query-enabled/disabled consistency, field order/types, result counts,
   finite/plausible values and exact source hashes.
4. Runtime sibling modules are read once, hashed, then compiled from the same
   byte buffer; a validated hash cannot refer to different executed bytes.
5. After ABI/flag/card-identity acceptance and per-card mutex acquisition,
   operational refusals and partial transaction failures retain their journal
   when userspace copyout succeeds. Earlier copy-in, allocation, validation or
   interrupted-lock errors return only `errno`. An incomplete pure capture is
   never decoded from zero-filled buffers as sensor values.
6. The helper requires full PCI-domain identity, generation and BAR
   attestation, `CAP_SYS_RAWIO`, exclusive open, transaction locking and a
   non-waking runtime-power reference. Bound semantic capture is off by
   default and requires both an explicit module setting and caller flag.
7. Restoration is mandatory and uninterruptible with readback. Operational
   write counts are reconstructed only from the helper's two fixed write sites
   and exact counter; they are not misrepresented as a generic per-write log.

The static register/firmware/Discord synthesis is
[`ga100-cmp170hx-temperature-telemetry-evidence-2026-11-23.md`](ga100-cmp170hx-temperature-telemetry-evidence-2026-11-23.md)
(SHA-256 `17c392566ec5435feb8fb722b3adef577018cbc53f770a194c57ac05aa0dd574`),
with machine-readable register inventory
[`ga100-cmp170hx-temperature-registers-2026-11-23.tsv`](ga100-cmp170hx-temperature-registers-2026-11-23.tsv)
(SHA-256 `4e803b8991a5fe0751a5954ec41b6b4fbe068415e06631f01aa9494ccd59aa78`).
Static definitions establish the interface; the separate final record above
establishes the exact live population and transaction behavior observed here.

## Remaining boundaries

- No current artifact establishes HBM latch freshness or its exact update
  cadence.
- No external board-level temperature device was confirmed.
- The four `20c2` specimens do not establish sensor population on every 170HX,
  converted `20b5` or glitch-state `2080`.
- Storage-copy GB/s must not be presented as arithmetic or Tensor Core TOPS.
- No result in this report changes an OTP plan, authorizes a burn or proves a
  permanent unlock safe.

