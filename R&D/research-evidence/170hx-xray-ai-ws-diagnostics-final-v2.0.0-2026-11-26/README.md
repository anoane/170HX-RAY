# Final `ai-ws` diagnostics evidence — 2026-11-26

This directory preserves the standalone 170HX-XRAY 2.0.0 diagnostic capture made immediately before the authoritative full-report run. The JSON is the evidence; this note is a compact index and does not replace its command journal, raw samples, or per-component results.

## Artifact seal

| Item | Value |
|---|---|
| Artifact | `diagnostics.json` |
| SHA-256 | `3a4447cda8110510daa70b2d6d0d9121e0762d6a0f2cc8348625d0d59f2ad0e8` |
| Size | 5,017,826 bytes |
| Tool | `170HX-XRAY diagnostics` 2.0.0 |
| Script SHA-256 | `84e196c14264af35d47e9a5fb884e197832d2a0e9711d603bae9abcc88468382` |
| Capture interval | `2026-11-26T11:06:58.414392+00:00`–`2026-11-26T11:09:22.919081+00:00` |
| Result | `completed`; no component failures; temporary work removed |

The evidence directory was captured with mode `0700`; `diagnostics.json` has mode `0600`.

## Tested scope

The exact requested devices were `0000:01:00.0`, `0000:41:00.0`, `0000:82:00.0`, and `0000:c1:00.0`. At capture time all four were NVIDIA `20c2` devices, exposed 65,536 MiB and 74 SMs through the observed software stack, and negotiated PCIe Gen2 x16.

| Component | Evidence result |
|---|---|
| Feature inventory | `completed` |
| Temperature probe | `pass`; semantic-read `xray-therm` path on the four requested BDFs |
| Typed storage bandwidth | Four of four `pass` |
| P2P | `pass`; topology policy selected `0000:01:00.0` and `0000:41:00.0` |
| GDS | `pass`; selected `0000:41:00.0` with `nvme2` at `0000:43:00.0`, negotiated Gen5 x4, on the same PCI root and NUMA node |
| Media | `completed` on all four cards; retain the JSON's per-engine supported, unsupported, and negative outcomes |

Typed storage-bandwidth results measure load/store traffic; they are not arithmetic or tensor-throughput measurements. A component's completion is not evidence that every tested engine or feature is available.

## Benchmark power evidence

Each benchmark scope requested a 150 W limit and used the recorded query-enforce-verify-sample-verify-restore-verify policy. All 10 scopes had zero failed samples, observed a 150 W limit after enforcement, and report successful restoration. Averages are arithmetic means of successful periodic `nvidia-smi` samples; a sampled instantaneous draw above 150 W does not by itself establish a limit-control failure.

| Family | BDF | Minimum W | Maximum W | Average W | Samples |
|---|---|---:|---:|---:|---:|
| Bandwidth | `0000:01:00.0` | 34.53 | 171.91 | 101.406 | 79 |
| Bandwidth | `0000:41:00.0` | 38.87 | 182.99 | 109.701 | 77 |
| Bandwidth | `0000:82:00.0` | 34.90 | 167.87 | 102.645 | 78 |
| Bandwidth | `0000:c1:00.0` | 34.79 | 171.58 | 102.910 | 77 |
| P2P | `0000:01:00.0` | 59.48 | 65.03 | 61.185 | 367 |
| P2P | `0000:41:00.0` | 69.29 | 74.98 | 71.047 | 367 |
| GDS | `0000:41:00.0` | 70.35 | 75.86 | 71.445 | 357 |
| Media | `0000:01:00.0` | 60.35 | 65.12 | 62.847 | 18 |
| Media | `0000:41:00.0` | 71.13 | 76.44 | 73.667 | 18 |
| Media | `0000:82:00.0` | 35.40 | 65.21 | 51.624 | 19 |
| Media | `0000:c1:00.0` | 35.19 | 60.88 | 51.249 | 19 |

## Safety and interpretation boundary

This was not a zero-write capture: the acknowledged temperature path uses selector operations, and benchmark scopes enforced and restored the power limit. It did **not** execute voltage glitching, OTP/fuse writes, VBIOS flashing, device reset, MIG reconfiguration, ECC error injection, or any other destructive/permanent transition.

The capture validates this exact four-card `20c2` state and software/hardware environment only. It is not a converted `20b5` or glitched-state specimen, does not qualify fuse-write sequencing or cold-boot recovery, and must not be treated as authorization or proof for a permanent unlock plan.
