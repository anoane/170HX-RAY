# Four-card integer-bandwidth and thermal census (pre-final helper pass)

Capture date: 2026-11-23  
Host: `ai-ws`, Linux `6.12.116+deb13-amd64`, NVIDIA driver `615.71.09`  
Targets: `0000:01:00.0`, `0000:41:00.0`, `0000:82:00.0`,
`0000:c1:00.0`, all stock-identity `10de:20c2`

## Disposition

The integer extension is a successful four-card measurement. The temperature
files are a successful **pre-final** live census through the then-current public
`/dev/gpcprobe` interface. They establish the register values and the corrected
one-trigger/8-by-3 procedure on these cards, but they are not the final validation
of XRAY's new full-domain, fixed-operation thermal helper. That final helper run
must remain a separate artifact; this directory is not silently rewritten when it
arrives.

No fuse-controller command, OTP operation, reset, VBIOS operation or driver
unbind occurred. The pure temperature pass issued no device-MMIO writes. Each
successful semantic pass issued exactly one write to the global snapshot trigger,
24 selector writes and one selector-restore write. It never wrote `TS_AUTO`.
Every retained post-run Xid file is empty.

## Typed device-memory traffic

The CUDA helper copied 512 MiB for 50 timed iterations per type and counts one
global-memory read plus one global-memory write. The destination was poisoned
after warm-up and the entire buffer was copied back and checked after each type.
All results passed. Every card reported 74 SMs and 68,070,735,872 CUDA-visible
bytes.

### Floating storage types (decimal GB/s)

| BDF | FP16 | BF16 | FP32 | FP64 |
|---|---:|---:|---:|---:|
| `0000:01:00.0` | 717.897871 | 838.180153 | 1242.889298 | 1493.825715 |
| `0000:41:00.0` | 717.711159 | 837.989306 | 1242.830358 | 1493.868210 |
| `0000:82:00.0` | 718.596523 | 834.322091 | 1241.329663 | 1494.081038 |
| `0000:c1:00.0` | 764.859115 | 824.702274 | 1234.373922 | 1493.059952 |

### Integer storage types (decimal GB/s)

| BDF | INT4 | UINT4 | INT8 | UINT8 | INT16 | UINT16 | INT32 | UINT32 | INT64 | UINT64 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 485.708205 | 484.594844 | 485.915278 | 484.823381 | 849.338250 | 837.373641 | 1243.567343 | 1229.683846 | 1499.550930 | 1493.783064 |
| `0000:41:00.0` | 486.226218 | 484.984838 | 486.257767 | 485.016227 | 849.475846 | 837.962463 | 1243.036617 | 1229.280209 | 1499.851210 | 1493.740574 |
| `0000:82:00.0` | 483.259297 | 482.015271 | 483.116797 | 482.068434 | 845.625820 | 834.136260 | 1240.918345 | 1228.099605 | 1500.065746 | 1495.231549 |
| `0000:c1:00.0` | 475.941844 | 474.967377 | 476.023944 | 474.791022 | 835.185969 | 824.468827 | 1234.141523 | 1221.290936 | 1498.865004 | 1493.187472 |

These are typed load/store **storage-traffic** results, not integer arithmetic,
Tensor Core TOPS or native INT4 instruction throughput. CUDA C++ has no scalar
four-bit type: INT4/UINT4 are two logical nibbles packed into each one-byte
wrapper. Signedness changes the logical interpretation only because the kernel
does no arithmetic. The similar INT4 and INT8 rates are therefore expected.
Likewise, width-dependent code generation makes the rates different kernels,
not different physical HBM modes. GA100 has no native FP8 arithmetic, so byte
traffic is not mislabeled as FP8.

## Thermal endpoint inventory

GA100 exposes an address space of 8 GPC indices × 3 BJT indices = 24 possible
die-diode endpoints. One global snapshot was taken and all 24 selectors were
walked on each card:

| BDF | valid endpoints | GPCs with all three valid BJTs | prior `STATUS_OPT_GPC` disable mask | predicted active GPCs |
|---|---:|---|---:|---|
| `0000:01:00.0` | 15 | 2, 3, 4, 6, 7 | `0x23` | 2, 3, 4, 6, 7 |
| `0000:41:00.0` | 15 | 1, 2, 4, 5, 7 | `0x49` | 1, 2, 4, 5, 7 |
| `0000:82:00.0` | 15 | 1, 3, 5, 6, 7 | `0x15` | 1, 3, 5, 6, 7 |
| `0000:c1:00.0` | 15 | 1, 3, 4, 5, 6 | `0x85` | 1, 3, 4, 5, 6 |

The independent earlier all-safe capture records `OPT_TS_DIS_MASK=0` on all
four cards and the masks above in both `STATUS_OPT_GPC` and `OPT_GPC_DISABLE`.
Thus every non-floorswept GPC is predicted to retain all three BJTs, and the
snapshot matches all 60 expected valid endpoints with no extra valid endpoint.
This is 100%-confidence agreement for these four captures; it is not a
SKU-wide population rule.

Every semantic record reports pass, selector restoration, unchanged autopoll
words and unchanged HBM sentinels. The valid GPC/BJT temperatures were about
30–34 °C during this short pass. Eight aggregate registers were also in a valid
state per card, but they must not be counted as eight additional physical
sensors: constant, maximum, average and offset channels are configuration or
derived readouts.

## HBM sites versus latch views

The 24 unicast FBPA apertures produced 16 live, context-confirmed DATA-latch
views per card. They group into four live canonical GA100 HBM sites, `A`, `C`,
`D` and `F`; canonical sites `B` and `E` are absent in the current 64-GiB
topology. Each live site has four FBPA views, so 16 valid latch views means four
physical site maxima, **not 16 physical temperature sensors**. Across the full
architecture there are six canonical HBM sites, not 24.

A latch was decoded only where the FBPA was live and the observed context was
`INSTR=0x0f`, `MODE=0x08`, and shadow-instruction opcode `0x0f`. The collector
did not initiate a fresh IEEE1500 temperature transaction. The seven context
and DATA registers are sequential observations and firmware can refresh them
between reads; occasional one-degree disagreement among aliases is therefore
not evidence of four sensors per site. This pass establishes a context-qualified
current-latch observation, not latch age or transaction ownership.

## Exact public-tool contradiction

All eight direct GA100 GPC definitions place `TS_AUTO_CONTROL.AUTO_POLLING` at
bit 15. Public `matstatman/hbmmon` commit `5973587` uses `1 << 17`. For the
observed armed word `0x005a8834`, its operation produces `0x00588834`: bit 15
remains set while the polling interval changes from `0x005a` to `0x0058`. The
mathematical bit-15 clear would be `0x005a0834`, but XRAY's corrected procedure
does not need to write `TS_AUTO` at all: it triggers once, enumerates all 8×3
snapshot selectors and restores the selector.

The preliminary public module also omits PCI domain, exposes a generic caller-
selected read surface, maps a non-GA100 NVIDIA display device in this host, and
does not provide the dedicated helper's transaction lock/identity contract.
Those limitations are why these valid raw results remain labeled pre-final.

## Preliminary direct-NVML census

A later same-host manual query exercised the exact query APIs that
`nvidia-smi` hides. This query has not yet been retained as a standalone JSON
artifact, so the following is provisional until the integrated final pass:

| Surface | Exact-current result |
|---|---|
| field 82, memory temperature | `01/41/82/c1 = 47/48/48/47 °C` |
| `TemperatureV(GPU)` | success on all four (32/33/31/31 °C at that instant) |
| `TemperatureV(GPU_MAX)` | `NVML_ERROR_NOT_SUPPORTED` on all four |
| `ThermalSettings(ALL)` | one GPU-internal/GPU-target slot per card |
| thresholds | shutdown 98, slowdown 95, memory-max 95, GPU-max 85 °C |
| acoustic/GPS thresholds | `NVML_ERROR_NOT_SUPPORTED` |
| margin temperature | `NVML_ERROR_NOT_SUPPORTED` |
| field 308, subdegree GPU temperature | per-field `NVML_ERROR_INVALID_ARGUMENT` |

The field-82 combined memory value is not a per-site inventory. Unsupported or
invalid results are evidence and remain null with their exact return code; they
must never be converted to zero. Driver/GSP side effects behind query-only NVML
APIs are opaque.

## Artifact identity and boundaries

| Artifact | SHA-256 |
|---|---|
| `integer-bandwidth-all.json` | `ef518ad5d0c3b7e39f8cbc8a3fc142c54965791262c854c0c74bd6389d26f9ce` |
| `bar-read-all.json` | `3f6f9153bab348cf1cdf50a18522de70a48938894981d16c0a997385a31c1882` |
| `semantic-read-01.json` | `382c49eec0a9f480e4d1f99d800cdf0a405912010bd06b13459682fbedcd7f01` |
| `semantic-read-all.json` | `0540586c75de7f25d5e86fa8eef7b50dfceba319669b8687d2b0a5e647a2d95b` |
| `remote-environment-and-module-log.txt` | `e922058a316a651009638d10c461c1d19af5c447fea64e1e971d60bea3e7f60c` |
| each post-run Xid file | empty-file SHA-256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

The integer source hash was
`e7a303e37fe2148225fa5e9171cfdbe9db84e49704a40981141b183ac0cff9ec`;
the compiled helper hash was
`71eab6f089bd7db2f3afdafbf021510608261a085d0109f7b62a152fd4e3a842`.
The preliminary temperature source copied to the host hashed
`3675c073334120adc992390b27fc66ead5e9676ddf244501abf3dc0a690f8c3f`;
it predates later fail-closed decoder/validator hardening and is not the final
release identity.

This campaign proves exact-current observation and typed storage traffic. It
does not prove arithmetic throughput, post-unlock stability, a converted
`20b5`, a held-glitch `2080`, latch freshness, external board-sensor presence,
or any fuse-write safety property.
