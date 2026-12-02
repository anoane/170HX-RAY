# XRAY 4.2.0 bandwidth-v3 and temperature-census-v4 validation

Date: 2026-11-24 (Europe/Rome)  
Release: XRAY 4.2.0; diagnostics orchestrator 1.5.0; temperature collector
1.3.0; dedicated thermal helper 1.0.0/native-LP64 ABI 1  
Live host: `ai-ws`, Debian 13, Linux `6.12.116+deb13-amd64`, NVIDIA driver
`615.71.09`, CUDA compiler `13.5.37`  
Live targets: four driver-bound CMP 170HX devices, PCI ID `10de:20c2`

## Disposition

The two new live contracts are validated on the four retained specimens:

- **GO:** `170hx-xray-cuda-bandwidth-v3` typed storage traffic with an
  independent NVML telemetry window for each of fourteen dtypes and a
  separately identified aggregate of those disjoint windows.
- **GO:** `170hx-xray-ga100-temperature-census-v4` pure and semantic capture
  through the dedicated fixed-capture helper, including the ordinal-first HBM
  taxonomy, all seven FBPA context/data offsets and population-mask evidence.
- **GO for implementation and local regression:** diagnostics validation now
  recomputes the bandwidth and temperature invariants instead of trusting
  self-described fields. On CPython 3.15.2, the complete research and sanitized
  suites pass 215/215 and 216/216; the focused diagnostics/temperature/helper
  set passes 68/68 in each edition. The expanded cross-Python seal remains an
  explicit placeholder below.
- **CONDITIONAL:** the legacy `gpcprobe` population path now has fail-closed
  source and adversarial unit proof. It does not have a new live 4.2 capture;
  the live capture in this report used `xray-therm`.

This report does **not** establish INT4/INT8 arithmetic or Tensor Core TOPS,
HBM-latch freshness, a universal physical sensor count, live `20b5`/`2080`
behavior, OTP safety, permanent unlock correctness or post-unlock stability.

The 4.1 report remains the historical baseline. This report supersedes it only
for the bandwidth-v3 telemetry ownership, temperature-census-v4 schema,
ordinal-first HBM naming and the tightened 1.5.0 diagnostics validator.

## Release-suite seal

The strict-validator audit corrections are complete and their local CPython
3.15.2 suites were rerun independently while drafting this report. Stable live
artifacts and the validator source are sealed below; cross-runtime and package
release facts must be filled only after their final runs/builds.

| Seal item | Final value |
|---|---|
| research package, local CPython 3.15.2 | 215/215 pass |
| sanitized package, local CPython 3.15.2 | 216/216 pass |
| focused diagnostics/temperature/helper suites | 68/68 pass in each edition |
| expanded suites on CPython 3.9 and 3.14 | `FINAL_4_2_CROSS_PYTHON_TEST_COUNTS_PENDING` |
| frontend self-tests, both editions and all supported interpreters | `FINAL_4_2_SELF_TEST_COUNTS_PENDING` |
| final, byte-identical `diagnostics/run_diagnostics.py` SHA-256 | `51c1ef43d2aa93aa3cdb3d86bb14f661cefad2ffe102ee1b093fa8b75cf47a0e` |
| final, byte-identical diagnostics-orchestrator test SHA-256 | `8a261a34cbf29e7bd855be9a29912576c0463945de7c46edc5f3c2582e4dbc44` |
| final bandwidth evidence manifest SHA-256 | `FINAL_BANDWIDTH_MANIFEST_SHA256_PENDING` |
| final release archive/package SHA-256 values | `FINAL_4_2_PACKAGE_HASHES_PENDING` |

The earlier 4.1 totals (210/210 research and 211/211 sanitized) are not reused
as 4.2 totals. The placeholders are release gates, not implied passes.

## Bandwidth-v3 live evidence

The controlling folder is
[`170hx-xray-ai-ws-per-dtype-telemetry-v4.2.0-2026-11-24/`](170hx-xray-ai-ws-per-dtype-telemetry-v4.2.0-2026-11-24/).
The exact four-card run used 512 MiB and 50 measured copies per dtype, with the
four CMP cards running concurrently. The unrelated RTX PRO 6000 at
`0000:81:00.0` was inventoried but not benchmarked.

### Measurement contract

The ordered storage classes are FP16, BF16, FP32, FP64, packed INT4/UINT4 and
native INT8/UINT8, INT16/UINT16, INT32/UINT32 and INT64/UINT64. Packed four-bit
types contain two logical nibbles per physical byte. Every rate counts one
physical-storage read plus one write and is reported in decimal GB/s. It is a
typed load/store copy measurement with no claim about arithmetic throughput.

Every result owns telemetry with:

- scope `per-dtype-bracketing-window`;
- span semantics
  `last-relative-sample-offset-within-bracketing-window`;
- temperature source `nvml-temperature-gpu` (the NVML GPU-temperature source);
- exact total, valid and failed query counts; and
- average and maximum power, SM clock, memory clock, temperature, GPU
  utilization and memory utilization.

The root telemetry scope is
`aggregate-of-per-dtype-bracketing-windows`. Its sampling-span semantics are
`synthetic-sum-of-disjoint-window-sample-spans`: this is neither wall-clock
campaign duration nor one continuous sampling interval. Root counts are sums;
root averages are valid-sample-count-weighted averages; root maxima are the
maxima across the fourteen windows.

All 56 card/type results passed the poisoned-destination full-buffer host scan.
The retained root sample counts are 99, 99, 101 and 103 for BDFs `01`, `41`,
`82` and `c1`, respectively, with 4--12 samples in each dtype window. The
observed live telemetry envelope was:

| BDF | samples | samples/type | lowest dtype-average power | observed power maximum | temperature | SM clock |
|---|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 99 | 4--11 | 61.325 W | 64.533 W | 36--38 °C | 1485 MHz |
| `0000:41:00.0` | 99 | 4--11 | 71.425 W | 77.607 W | 39--41 °C | 1500 MHz |
| `0000:82:00.0` | 101 | 4--12 | 61.410 W | 164.103 W | 35--38 °C | 1470 MHz |
| `0000:c1:00.0` | 103 | 4--12 | 56.878 W | 154.439 W | 34--37 °C | 1440 MHz |

These are asynchronous NVML observations bracketing each CUDA event window.
They are not oscilloscope-grade electrical measurements. The four simultaneous
jobs also make the result a concurrent-workload record, not an isolated-card
power comparison.

The strict bandwidth validator checks the exact fourteen-type set, storage
width and packing, logical element count, bytes, iterations, traffic/rate
scope, timing-to-rate calculation, full-buffer verification and both telemetry
scopes. It independently recomputes aggregate counts, spans, weighted averages
and maxima. Missing, duplicated, mislabeled or internally inconsistent fields
fail validation.

### Representative measured rates

Signed/floating results in decimal GB/s are retained here for convenient
cross-checking; the JSON files also retain the unsigned counterparts.

| BDF | FP16 | BF16 | FP32 | FP64 | INT4 | INT8 | INT16 | INT32 | INT64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 853.611186 | 838.150003 | 1242.800945 | 1494.294085 | 486.181135 | 486.203676 | 848.966903 | 1243.714823 | 1500.065746 |
| `0000:41:00.0` | 857.730892 | 842.026804 | 1245.753888 | 1494.507035 | 489.385045 | 489.293713 | 854.111822 | 1245.901998 | 1500.022898 |
| `0000:82:00.0` | 849.186916 | 834.335346 | 1241.270871 | 1494.251408 | 483.179128 | 483.406331 | 845.598536 | 1241.506072 | 1500.151610 |
| `0000:c1:00.0` | 838.444906 | 824.455883 | 1234.054410 | 1493.145015 | 475.976387 | 475.985048 | 836.358387 | 1234.286776 | 1498.865004 |

### Identity, cleanup and limitation

| Bandwidth item | SHA-256 |
|---|---|
| normal and sanitized CUDA source | `9e319d95fe4e3674f34d05af2a3a0272c7d4ba6819f3d0b3b90f221f66fcae5b` |
| live remote binary | `d176033dabce2124bd37ee4eb9b47e223db2235198c0134a554cbd310f1912f5` |
| `bandwidth-01.json` | `a8c5da64210954e2f061df99370eb787d17f59634d7af2b4364b65aa53c5939a` |
| `bandwidth-41.json` | `b56dc53d07350880bbfc3873fb513097d1ea040c64bfbbca60f186d8436da249` |
| `bandwidth-82.json` | `d3018ddb0beac7614d83109e26e44719853e6e5babb58fb761092e1fcc3d79e1` |
| `bandwidth-c1.json` | `21a8eb8855173e4a7c3238c9aaccf920a358fa2443fb7c3a9a5bacd8c1e7f154` |

Normal and sanitized CUDA sources are byte-identical. The benchmark stderr
files are empty. All four cards returned to zero CUDA memory use and zero
utilization after the sampling tail settled. The privileged capture-window
kernel query returned successfully and retained zero NVIDIA Xids.

Successful-run resource ownership and sampler-thread joining were reviewed.
Some CUDA error exits rely on process teardown for resources already allocated;
this evidence therefore does not claim complete in-process cleanup on every
failing CUDA API branch. The compiler also warns that
`nvmlDeviceGetTemperature` is deprecated, but that is the exact source used
and named by this schema.

Draft-time integrity note: the folder's existing `SHA256SUMS` predates the
current retained bytes. A direct verification failed seven entries (README,
four JSON files, `environment.txt` and `state-after.txt`). It is non-controlling
until regenerated and checked; the final manifest hash is the explicit release
placeholder above. The four recomputed JSON hashes and source/binary identities
in this section are the controlling draft identities.

## Temperature-census-v4 live evidence

The controlling folder is
[`170hx-xray-ai-ws-thermal-v4-contract-v4.2.0-2026-11-24/`](170hx-xray-ai-ws-thermal-v4-contract-v4.2.0-2026-11-24/).
Both retained documents report schema
`170hx-xray-ga100-temperature-census-v4`, collector version `1.3.0` and overall
status `pass`.

### Exact transactions

| Capture | Reads/card | Writes/card | Live result |
|---|---:|---:|---|
| pure `bar-read` | 206 | 0 | pass on all four cards |
| semantic `semantic-read` | 345 | 26 | pass on all four cards |

The semantic write cardinality is exactly one global trigger, 24 selector
programs and one mandatory selector restore. Each card reports snapshot
completion, trigger self-clear, selector restoration, no selector race,
unchanged autopoll words, unchanged HBM sentinels, 15 valid GPC/BJT endpoints
and exact agreement between the mask-derived and observed endpoint sets. The
pure document deliberately leaves `observed_matches_population_masks` null:
it proves the mask-derived expected set but does not manufacture an observation
without walking the 24 endpoints.

All cards were idle with zero CUDA memory use before and after. The helper was
unloaded, its device node was absent after cleanup, and the privileged
capture-window query retained no Xid. No reset, driver unbind, VBIOS action,
fuse-controller command or OTP operation occurred.

### Ordinal-first HBM machine taxonomy

The machine identity of a GA100 HBM site is its firmware ordinal plus the
candidate FBP/FBPA membership. XRAY and public `hbmmap` letters are presentation
aliases only. The v4 contract fixes the following mapping:

| firmware ordinal | XRAY label | public `hbmmap` label | FBP pair | FBPA members |
|---:|---|---|---|---|
| 0 | A | A | 0, 2 | 0, 1, 4, 5 |
| 1 | B | E | 1, 4 | 2, 3, 8, 9 |
| 2 | C | B | 3, 5 | 6, 7, 10, 11 |
| 3 | D | C | 7, 9 | 14, 15, 18, 19 |
| 4 | E | F | 6, 11 | 12, 13, 22, 23 |
| 5 | F | D | 8, 10 | 16, 17, 20, 21 |

The emitted tuple shorthand is therefore `0:A/A`, `1:B/E`, `2:C/B`,
`3:D/C`, `4:E/F`, `5:F/D` for `ordinal:XRAY/public`. Validators require exact
ordinal order, both labels, membership and the marker
`presentation-only-membership-authoritative`; a plausible-looking letter swap
is not accepted.

Each of the 24 FBPA apertures records all seven fields at
`0x00900000 + fbpa * 0x4000`:

| Field | relative offset | validation role |
|---|---:|---|
| CFG1 | `0x0204` | aperture liveness; `BADF` means unavailable |
| INSTR | `0x3cb4` | live instruction must equal `0x0f` for temperature context |
| MODE | `0x3cb8` | live mode must equal `0x08` for temperature context |
| WDR/DATA | `0x3cbc` | context-qualified latch word |
| SHWIR | `0x3cc0` | shadow opcode must equal `0x0f` |
| SHWDR | `0x3cc4` | retained shadow-data context |
| STATUS | `0x3cc8` | retained transaction status context |

Liveness is recomputed from CFG1 rather than inferred from WDR. Temperature is
accepted only when the aperture is live, DATA is neither `BADF` nor invalid,
and INSTR, MODE and the SHWIR opcode all identify the temperature transaction.
Offsets and decoded mirrors are independently checked. This is still a
context-qualified observation of the current IEEE1500 DATA latch: the collector
does not initiate a new HBM transaction, the seven reads are not atomic, and no
current artifact proves latch age, update cadence or a distinct physical diode
for every alias.

### Legacy `gpcprobe` population proof

The legacy backend is retained as an explicit fallback, not as the preferred
live backend. Its domain-less ABI remains weaker than the dedicated helper's
full PCI-domain identity.

In pure mode it now reads `OPT_TS_DIS_MASK` at `0x00821004` and
`STATUS_OPT_GPC` at `0x00820c1c`, emits their exact source offsets and computes
the expected endpoint population only. It correctly leaves the observed set
and match result null.

In semantic mode it reads both masks before and after the selector walk,
requires the mask pair to remain stable, visits the exact 8-by-3 selector
matrix, restores the entry selector in `finally`, and requires valid SFP9.5
endpoints to equal the mask-derived set. A `BADF` mask, mismatch, incomplete
walk, restore failure or mask change fails closed; endpoint records are marked
population-proven only after those checks pass. The orchestrator applies the
same population recomputation to both backends and adds the entry/exit-stability
requirement for legacy `gpcprobe`.

Adversarial tests cover a valid match, a mask/endpoint mismatch, BADF masks and
selector restoration after injected faults. They are included in the 68/68
focused pass in each edition. There is no new live legacy-backend transaction
in the 4.2 evidence folder, so this is implementation/unit proof, not a claim
that `/dev/gpcprobe` was exercised in the retained campaign.

### Temperature artifact identity

| Temperature item | SHA-256 |
|---|---|
| normal/sanitized collector and retained `temperature_probe.py` | `3fddaf52267033ad8e636c997337c10f5c8a1e3899538db93619de4bfaa02741` |
| normal/sanitized userspace binding and retained `xray_therm.py` | `b37c779d2793a1d8393c9f4344eb8c54509807a6cd4e00e08622f623d6296c7b` |
| retained direct-NVML collector | `8ff9f99cf4d290c8fdf0466ce748f072bbf4681536d165dfc1c925a67fe7152d` |
| loaded helper module, recorded by the live environment | `eb1ce6045b22069acde74aac6e01854f1352b10c12b4f7d0387f51ec6224710e` |
| `thermal-v4-pure.json` | `c5ce5f7197a17f6c404e7164bd57c58e388b7eabba56283e42d83eaa98049e22` |
| `thermal-v4-semantic.json` | `466df45c9b3af84f1ce34ca7b83fd7f4909c95e5a53646901f690fa5a07dfec2` |

The normal and sanitized collector/binding sources are byte-identical. The
module hash is an identity recorded by the live environment; the `.ko` itself
is not stored in this v4 folder and this report does not present that recorded
hash as a new local rebuild proof.

## Strict-validator audit corrections

Diagnostics 1.5.0 changes the trust boundary: collector output is input to be
recomputed, not authority merely because it says `pass`. The final validator is
byte-identical across editions at SHA-256
`51c1ef43d2aa93aa3cdb3d86bb14f661cefad2ffe102ee1b093fa8b75cf47a0e`;
the local complete and focused suites pass as tabulated above. Inspection and
adversarial tests confirm these checks:

1. **Register-bound SFP9.5 semantics.** Aggregate slots 0--3 are fixed to the
   three-state encoding; slots 4--7, current/snapshot aggregates and endpoint
   temperatures are fixed to valid-bit encoding. Names, offsets and readout
   kinds are bound to their slots. Raw state, source bit, signed fixed-point
   temperature and invalid/shadow/null behavior are recomputed.
2. **HBM context and liveness.** CFG1 controls liveness. Exact FBPA order and
   all seven absolute offsets are rebuilt from base/stride; INSTR, MODE, SHWIR,
   WDR flags and temperature mirrors must agree. Stack ordinal, both display
   labels and FBP-to-FBPA expansion are fixed by the machine taxonomy above.
3. **Backend-independent population.** Expected GPC/BJT endpoints are
   recomputed from the two live masks. Pure mode may not fabricate observed
   endpoints. Semantic mode must provide the exact ordered 24-entry matrix and
   observed validity must equal the expected set. BADF mask reads fail closed;
   legacy mode must additionally prove stable entry/exit masks.
4. **Direct NVML.** Handle, outer and per-item return codes, call latencies,
   exact field IDs/order/types, structure versions/sizes, function availability,
   sensor metadata, thresholds and null-on-failure rules are validated. An
   outer query failure cannot be disguised by zero-initialized item payloads.
5. **Fallback and hwmon.** The `nvidia-smi` fallback binds raw tokens, parsed
   values, return status, units/types, timezone timestamp and whole-command
   latency to the summary. Hwmon device/channel shapes, uniqueness and
   millicelsius conversion are checked. Disabled or unavailable query modes
   may not carry fabricated per-card payloads.
6. **Semantic transaction journal.** Workload gate, acknowledgements, write
   cardinality, fixed allowlist, trigger clear, exact endpoint order, selector
   restoration, race state and unchanged sentinels are all required; a top-level
   `pass` cannot override an inconsistent journal.
7. **Bandwidth-v3 telemetry.** Per-dtype scope, sensor label, span semantics,
   sample accounting, bounds, averages/maxima and the root aggregate are
   recomputed alongside the storage-copy invariants.

These checks establish parser/validator behavior for the modeled contracts.
They do not turn inferred register semantics into official NVIDIA
documentation, prove the physical placement of a sensor, or extend evidence
beyond the cards and states actually captured.

## Source identity and evidence boundaries

- The shared bandwidth source, temperature collector, userspace thermal
  binding and current diagnostics validator were byte-identical between the
  normal and sanitized editions at final validator inspection. The validator's
  controlling SHA-256 is recorded above.
- Executed thermal sibling modules are identified from the byte buffers that
  were loaded and compiled; the retained v4 copies match the package collector
  and binding hashes listed above.
- Evidence JSON hashes identify the exact retained measurements. Human README
  prose is descriptive and cannot override contradictory JSON.
- The bandwidth manifest is expressly unsealed at draft time; no clean-manifest
  claim is made until the pending manifest value is replaced after a successful
  verification.
- Direct NVML and `nvidia-smi` are query interfaces at this layer. Their
  user-visible semantics do not prove that proprietary RM/GSP internals perform
  no operational writes.
- The dedicated semantic capture performs 26 intentional snapshot/selector
  MMIO writes per card. It is read-semantic, not zero-write operationally. Pure
  capture is the zero-MMIO-write alternative.
- The four live specimens establish exact-current `20c2` behavior only. No
  converted A100 identity, held glitch state, different floorsweep population
  or external board sensor was available for this campaign.

## Final boundary

XRAY 4.2.0 now has direct live evidence for per-dtype storage telemetry and the
temperature-census-v4 dedicated-helper contract, plus a fail-closed legacy
population implementation and substantially stronger output validation. The
remaining placeholders are deliberately narrow release-sealing facts: final
cross-runtime/self-test totals, the repaired bandwidth manifest and final
package hashes. They must be resolved before this document is described as the
final immutable 4.2 release seal.
