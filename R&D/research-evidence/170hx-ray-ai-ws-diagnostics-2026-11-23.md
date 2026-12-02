# 170HX-RAY live diagnostic evidence, ai-ws, 2026-11-23

## Scope and verdict

This report records the live, non-OTP diagnostic campaign against the four CMP
170HX devices in `ai-ws`.  It is a report about the cards' **current** software
unlock state.  It does not establish post-fuse, A100-VBIOS, transient-glitch, or
NVLink behavior.

The raw evidence is retained under
`research-evidence/170hx-ray-ai-ws-diagnostics-2026-11-23/`, together with
`SHA256SUMS` and `LOCAL-SHA256SUMS.txt`.  The tested orchestrator was
`170HX-RAY/diagnostics/run_diagnostics.py` SHA-256
`bd533fec129af01881cb232d8421d4cfe7b57ee3049f3eacb2a6bdc2398c8120`; the CUDA
helper was SHA-256
`7027bd2e275357f1076f955945a33540c4d91e03cc9385f514ff137b8e28d518`.

All four target devices were mapped by full PCI BDF, not by assuming CUDA and
`nvidia-smi` ordinals agree.  They all reported:

- `NVIDIA CMP 170HX`, compute capability 8.0;
- 74 SMs;
- 65,536 MiB through `nvidia-smi` and 68,070,735,872 CUDA-visible bytes;
- 4096-bit memory bus and 1728 MHz memory clock; and
- negotiated PCIe Gen2 x16.

The observed state is therefore consistent with the existing 64-GiB software
unlock, but it is not evidence that 80 or 96 GiB, additional SMs, or Gen4 can be
made electrically safe.

## Per-card device-memory bandwidth and telemetry

The CUDA kernel measures one global-memory read plus one global-memory write and
verifies the result.  Values are decimal GB/s.  Different element widths lead
to different generated memory instructions and occupancy; the four rows are not
four different physical HBM bandwidths.

| PCI BDF | FP16 | BF16 | FP32 | FP64 | Power avg/max W | SM clock avg/max MHz | Max temp C |
|---|---:|---:|---:|---:|---:|---:|---:|
| `0000:01:00.0` | 757.617 | 840.030 | 1252.076 | 1512.082 | 144.428 / 180.496 | 1399.765 / 1485 | 37 |
| `0000:41:00.0` | 746.012 | 844.716 | 1254.848 | 1512.475 | 144.943 / 194.417 | 1368.706 / 1500 | 40 |
| `0000:82:00.0` | 789.858 | 836.836 | 1250.225 | 1512.627 | 148.848 / 184.580 | 1398.750 / 1470 | 36 |
| `0000:c1:00.0` | 785.421 | 826.829 | 1243.088 | 1511.145 | 141.658 / 175.661 | 1376.250 / 1440 | 37 |

Every row has `verified: true`; NVML telemetry was available.  GA100 does not
have native FP8 arithmetic, so byte traffic is deliberately not presented as an
FP8 result.

## P2P selection and results

All four CMP cards tied at Gen2 x16, and `nvidia-smi topo -m` classified every
CMP-to-CMP path as `NODE`.  The runner therefore selected the two lowest BDFs,
`0000:01:00.0` and `0000:41:00.0`, as a deterministic tie break.  Their CUDA
runtime ordinals were 1 and 2.  CUDA peer access was available in both
directions.

The matrix covers every power of two from 4 KiB through 1 GiB.  Representative
endpoints are:

| Bytes | Direct latency ms | Direct GB/s | Host-staged latency ms | Host-staged payload GB/s |
|---:|---:|---:|---:|---:|
| 4,096 | 0.010240 | 0.400000 | 0.017326 | 0.236408 |
| 1,048,576 | 0.167680 | 6.253435 | 0.326105 | 3.215460 |
| 67,108,864 | 10.024294 | 6.694622 | 19.881264 | 3.375483 |
| 1,073,741,824 | 160.217651 | 6.701770 | 317.747438 | 3.379230 |

The host-staged path is pinned-memory D2H followed by H2D.  Its reported GB/s
counts the payload once even though the payload traverses PCIe twice.  The
direct plateau is therefore approximately twice its one-payload host-staged
number, as expected for the two paths at the same Gen2 x16 link rate.

## cuFile/GDS selection and results

`0000:41:00.0` was selected from the four Gen2 x16 CMP ties because it is
topologically adjacent to the fastest evidenced candidate NVMe,
`0000:42:00.0`, a Samsung 9100-class Gen5 x4 device mounted at
`/mnt/nvme_4tb`.  The exact generated test directory was removed after the
evidence was copied; it contained only campaign data and is not recoverable.

The verified `GPUD` matrix used 4 KiB, 64 KiB, 1 MiB, 16 MiB, 256 MiB, 1 GiB,
4 GiB, and 16 GiB data sets.  I/O size equals the data set up to 16 MiB and is
capped at 16 MiB above that point.

| Data set | Write GiB/s | Read GiB/s | Measured read op latency us where valid |
|---:|---:|---:|---:|
| 4 KiB | 0.000386 | 0.000359 | not valid (single-op tool printed zero) |
| 64 KiB | 0.006153 | 0.005678 | not valid (single-op tool printed zero) |
| 1 MiB | 0.096081 | 0.090130 | not valid (single-op tool printed zero) |
| 16 MiB | 1.238016 | 1.168923 | not valid (single-op tool printed zero) |
| 256 MiB | 4.523495 | 4.539347 | 2591.000 |
| 1 GiB | 4.624064 | 4.959801 | 2935.297 |
| 4 GiB | 4.951194 | 5.045396 | 3042.977 |
| 16 GiB | 5.087544 | 5.031078 | 3092.163 |

The verification pass for 16 GiB read at 5.392 GiB/s.  For small, one-operation
runs the tool's `Avg_Latency: 0` is not a valid latency measurement; the retained
wall-clock timestamps are the applicable evidence.

This was cuFile 1.20 with `nvidia_fs` 2.31 and a supported open NVIDIA driver,
but `gdscheck` reported `properties.use_compat_mode: true`,
`properties.use_pci_p2pdma: false`, IOMMU enabled/pass-through, and ACS warnings.
Consequently the matrix proves a verified cuFile GPUD path and its achieved
throughput; it does **not** prove that every byte used pure PCI peer-to-peer DMA
without a compatibility/bounce path.

## NVENC, NVDEC, and NVJPEG

Two independent mechanisms were retained:

1. The attachment-derived CUDA media mini-suite queried NVDEC codec caps and
   attempted hardware NVJPEG creation on every card.  Every card returned
   `NVDEC_ABSENT` (zero supported codecs) and `NVJPG_ABSENT`
   (`ARCH_MISMATCH`).  Its GPU-hybrid JPEG control path succeeded, which shows
   the test asset and non-hardware path were functional.
2. The GPL-2.0-only `kprinssu/ga100-ff-tools` benchmark was compiled and executed
   in place as an independent NVIDIA driver-API/session-open probe; it was not
   copied into 170HX-RAY.  Every retained CSV reports `nvenc_engines=0` and
   `nvdec_engines=0` while also reporting 74 SM, 64 GiB, and Gen2 x16.

Thus the current-state verdict is NVENC absent, NVDEC absent, and hardware
NVJPEG absent on all four cards.  This does not isolate whether a permanent
fuse, identity/VBIOS policy, firmware policy, or a combination is the limiting
layer, and it does not predict post-conversion behavior.

## Reproducibility and limits

- The orchestrator unit suite passed 10/10 tests.  It executed under Python
  3.15 and the remote Python 3.13 interpreter, and its grammar parses under
  Python 3.9.
- The final inventory command, compiler invocation, executable hashes, standard
  output, standard error, durations, and BDF/ordinal comparisons are in
  `orchestrator-final-inventory.json`.
- CUDA ordinals and NVML/`nvidia-smi` indices are separate namespaces; all
  selection and evidence joins use normalized full BDFs.
- No OTP programming, VBIOS flash, transient glitch, reboot, display-manager
  restoration, or automatic recovery was performed.
- The cards remain current-state CMP specimens.  No 20b5 A100 or live 2080
  glitch specimen was available, so those states remain explicitly deferred.

