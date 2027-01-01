<!-- SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Console 2.1.1 observation reconciliation

Source reviewed: [`portz3r0/pico-ga100vfi-console` at `f0b199b`](https://github.com/portz3r0/pico-ga100vfi-console/tree/f0b199bdb0c44999f9668da016d5604b67c6fa0f), January 1, 2027. This review concerns source behavior, not independent electrical validation.

XRAY's `xray_console_observation.py` produces a descriptive JSON view from an existing XRAY capture or Console dump. It does not open a device, perform MMIO, clear `EN_SW`, or authorize a write.

```sh
python3 xray_console_observation.py --input capture.json --output console-observation.json
python3 xray_console_observation.py --input full-report.json --output all-card-observations.json
```

The view reports the count of captured MAIN rows and rows 488–511, the dynamic IFF start, and an exact observed P2P/TRAP13 header and operand pair. XRAY's serialized capture already gathers 512 rows in two passes and excludes software IFF redirection before assigning a physical-view certification. A Console split dump with `rows` and `tail_rows` can be decoded, but it does not gain that XRAY certification. Incoherent serialized passes produce `undetermined`. A `burned-pattern-observed` label does not prove P2P routing, traffic, or NVLink operation.

The effective SM count view uses eight `STATUS_OPT_TPC_GPC*` words and `STATUS_OPT_GPC` to avoid counting the TPCs of disabled GPCs. This is a **TPC/GPC estimate** until it agrees with XRAY's full GPC/PES/TPC closure in `ga100_topology_analysis`. It does not establish health of individual SMs. Console's standalone `read_sm_count` sums the eight TPC masks without the parent GPC mask, so it can overcount disabled GPCs.

Console reads per-stack temperature from each FBPA `I1500_DATA` latch. XRAY's register catalog classifies that address as `read_to_advance` and excludes it from passive capture. The offline review accepts separately acquired samples only when their JSON explicitly says `"access_level": "stateful-maintenance"`, binds `"domain_bdf"` to the capture, and carries a `registers` map of `FBPAxx_I1500_DATA` values. A multi-card sample file must use a `cards` list with one uniquely keyed sample per BDF; duplicate keys are ignored. BDF matching alone does not prove that the sample came from the same die or boot after a card replacement. Even then the high byte is a **temperature candidate**: the latch can be stale and no sensor calibration is established. The review never performs the read itself.

Other 2.1.1 changes requiring separate implementation review:

| Change | Console source | XRAY disposition |
|---|---|---|
| Fuse controller access mask opening before capture and burn | `ga100_ff.py:1386–1423`; `service.py` burn and campaign paths | XRAY adds a separately enabled, unbound-only typed mask/address-latch ioctl. It is not part of passive capture or OTP authorization. |
| Never-write row and IFF-target policy | `service.py:288–305` | Enforced in XRAY plan/queue import and typed OTP dispatch; no generic row writer. |
| Startup/P2P suffix display | `service.py:1371–1421` | Offline view here; XRAY already captures and decodes all 512 MAIN rows. Console temporarily clears `EN_SW` during its tail read, so this path must not be represented as passive. |
| NVIDIA driver 615+ for core offset and higher power overrides | `overclock.py:45,383–387,498–518` | Installer now rejects older or unknown on-disk and loaded driver versions. |
| ECC lifetime counter reset with two InfoROM flashes | `service.py:10713–10806` | XRAY offers an offline two-stage IFR review; live flashing remains blocked. |
| Suppress ancestor bridge PCIe error reporting during glitch | `bar0.py:123–175` | XRAY offers an exact-ancestor snapshot and offline corrected-bit review; no host bridge write. |

No new native fuse coordinates were found in the seven 2.1.1 commits after Console `18d3692`; P2P suffix display and the related access/host controls are the notable changes.
