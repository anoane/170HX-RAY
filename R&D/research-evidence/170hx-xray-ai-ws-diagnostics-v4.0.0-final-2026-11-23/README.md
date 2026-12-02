# XRAY 4.0.0 final live diagnostics (`ai-ws`)

Date: 2026-11-23 20:58:14–20:59:03 UTC  
Result: **completed**, with no component failures and verified temporary cleanup.

This is the final non-persistent runtime replay of the hardened XRAY diagnostics
1.1.0 surface against the four stock-identity `20c2` CMP 170HX cards. It did
not access BAR0 or fuse interfaces, program OTP, reset a GPU, flash a VBIOS,
change driver binding, reboot, or assert a transient-glitch/converted state.

## Exact artifacts

| Object | SHA-256 |
|---|---|
| [`full.json`](full.json) | `3a6ec00360178ea545fd3e8dee03dfa4b7e41fa9514b147ff73fa5a2dceb2b87` |
| [`run_diagnostics.py`](run_diagnostics.py) | `6efa6d2950736d465b1b7a1e13288b8e33b19f7ec78d15291dfa0900ec611d87` |
| [`ga100_diag.cu`](ga100_diag.cu) | `91bb7fd9b415f92e07dfacccb9f5da60e98f88ef6115cfd7d12e0243637b6fd6` |
| runtime CUDA helper ELF (recorded in `full.json`; temporary file removed) | `dce579f6971e603d263c600ef13d09c4e689a1bceb3b0ca079a961704dee7e3b` |

The report is strict JSON and records every command, executable hash,
return code, stdout/stderr digest, selection input, validation decision and
cleanup result. The external compiler, CUDA/GDS programs, media scripts and
ffmpeg remain unsandboxed trusted-code inputs; their hashes establish byte
identity, not intrinsic safety.

## Four-card bandwidth and telemetry

Each card exposed 74 SMs and 68,070,735,872 CUDA-visible bytes. The test used a
32-MiB buffer and five iterations per dtype. Its immutable source buffer,
post-warmup poisoned destination and full destination scan prevent a no-op or
partial-copy false positive. All 16 dtype/card results passed.

| BDF | FP16 | BF16 | FP32 | FP64 | power W | SM MHz | temperature C |
|---|---:|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 706.207 | 703.176 | 1103.300 | 1365.333 | 42.446 | 1140 | 32 |
| `0000:41:00.0` | 706.207 | 703.176 | 1103.300 | 1359.668 | 48.038 | 1140 | 34 |
| `0000:82:00.0` | 707.732 | 706.207 | 1103.300 | 1359.668 | 40.979 | 1140 | 31 |
| `0000:c1:00.0` | 785.803 | 783.923 | 1187.246 | 1388.475 | 43.783 | 1320 | 31 |

Rates are decimal GB/s for one global-memory read plus one write. These are a
short functional replay, not a sustained thermal/stability qualification.

## Bidirectional P2P

All four CMP endpoints tied at negotiated Gen2 x16, so the deterministic pair
selector chose `0000:01:00.0` and `0000:41:00.0`. Direct peer and pinned-host
staged copies were measured in both directions for every power of two from 4
KiB through 64 MiB. Every direct and staged result passed independent
full-buffer verification.

| Direction | bytes | direct ms / GB/s | host-staged ms / payload GB/s |
|---|---:|---:|---:|
| `01` → `41` | 4 KiB | 0.004563 / 0.898 | 0.015512 / 0.264 |
| `01` → `41` | 1 MiB | 0.160883 / 6.518 | 0.325676 / 3.220 |
| `01` → `41` | 64 MiB | 10.056685 / 6.673 | 19.881743 / 3.375 |
| `41` → `01` | 4 KiB | 0.010445 / 0.392 | 0.015808 / 0.259 |
| `41` → `01` | 1 MiB | 0.166502 / 6.298 | 0.324950 / 3.227 |
| `41` → `01` | 64 MiB | 10.025165 / 6.694 | 19.884257 / 3.375 |

The peer-capability check is directional and evaluated as destination access
to source for the destination stream. Forward/reverse allocations and byte
patterns are independent.

## GDS/cuFile

The joint selector first ranked GPU and NVMe negotiated/advertised PCIe links,
then used PCI-root/NUMA/sysfs distance as the tie break. It selected CMP
`0000:41:00.0` and Gen5 x4 NVMe `0000:42:00.0`: both share `pci0000:40`, NUMA
node 0, and a four-edge resolved-sysfs ancestry distance. This corrects the
arbitrary lowest-BDF tie break that would have selected GPU `01`.

| bytes | write GiB/s | write latency us | read GiB/s | read latency us |
|---:|---:|---:|---:|---:|
| 4 KiB | 0.000369 | unmeasurable | 0.000353 | unmeasurable |
| 1 MiB | 0.092129 | unmeasurable | 0.090097 | unmeasurable |
| 16 MiB | 1.234690 | unmeasurable | 1.171816 | unmeasurable |
| 256 MiB | 4.452201 | 2720.063 | 4.157658 | 2607.500 |

Every transfer had positive finite throughput and an exact `GPUD` record. The
write-side `-V` output contained the exact verification marker followed by a
valid GPUD READ record. A zero latency from a one-operation gdsio run is
recorded as `unmeasurable_zero`, not promoted to a measured zero and not
misclassified as transfer failure. `gdscheck` still reports compatibility
mode, `use_pci_p2pdma=false`, IOMMU enabled/pass-through and ACS warnings, so
this proves a verified cuFile GPUD path, not necessarily pure PCI peer DMA.

## Media

The SHA-pinned attachment-derived suite completed on all four cards. Each card
reported zero supported NVDEC codecs, a real decode attempt produced no frames,
and the NVJPEG hardware backend returned `ARCH_MISMATCH`; its CUDA-hybrid
control succeeded. This reproduces `NVDEC_ABSENT` and `NVJPG_ABSENT` for the
current 20c2/64-GiB/74-SM state. The installed ffmpeg lacked `h264_nvenc`, so
this particular replay records NVENC as skipped; the earlier independent
driver-session probe remains the applicable negative NVENC evidence.

## Boundary

The result validates diagnostics mechanics and the exact current four-card
state only. It does not establish 80/96-GiB safety, additional-SM stability,
Gen4, NVLink, ECC/MIG/media enablement, a live `2080` glitch state, a converted
`20b5` state, OTP electrical safety, cold persistence, or VBIOS migration.
