<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

# Console 2.1 A100 ROM override record review

This is an **offline record review**. It reads a supplied ROM and emits six
candidate driver override records for 300, 325 or 350 W. It does not install
driver options, rebuild an initramfs, change a clock, load a driver, access a
GPU, or flash a ROM. The JSON always reports `installation_authorized: false`.

Source: [portz3r0/pico-ga100vfi-console, commit
`f0b199bdb0c44999f9668da016d5604b67c6fa0f`,
`host/ga100vfi/overclock.py`](https://github.com/portz3r0/pico-ga100vfi-console/blob/f0b199bdb0c44999f9668da016d5604b67c6fa0f/host/ga100vfi/overclock.py).
The upstream repository's MIT license credits DaLZy and other contributors;
its six record payloads are credited here. XRAY's parser, byte binding,
checksum checks, option-length and filename checks, evidence labels and tests
were written independently under XRAY's AGPL license.
The newer Console requires NVIDIA driver **615 or newer** for these override
features. An offline record replay cannot establish the installed or loaded
driver version; it is not an install authorization. XRAY's separate host stage
checks a digest-bound `modinfo` query of the exact on-disk NVIDIA module and
the post-load check requires a matching observed driver version. Neither
observation proves the bytes of the module actually loaded.

## Exact input and record grammar

The reviewed external image is the 1,048,576-byte A100 PCIe full-SPI ROM
`A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom` (also found as
`A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03_full_spi.rom`). Its SHA-256 must
be `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`.
The tool rejects other sizes or hashes. A matching hash proves which input
bytes were examined; it does not prove that the override targets match the
driver's virtual VBIOS image or that the records are safe for a board.

Each binary record is encoded as five VBIOS version bytes
`92 00 a0 00 03`, a little-endian 32-bit virtual offset, one payload-length
byte, then exactly that many payload bytes. The six records retain upstream
order:

| Index | Virtual offset | Length | Purpose | 300 W checksum or power bytes | 325 W | 350 W |
|---:|---:|---:|---|---|---|---|
| 0 | `0x040c2d` | 12 | Low/default/high power values in mW | `100000/300000/300000` | `100000/300000/325000` | `100000/300000/350000` |
| 1 | `0x0423ff` | 1 | Checksum after record 0 | `f4` | `ea` | `df` |
| 2 | `0x041d67` | 4 | Existing core-offset-range record | unchanged | unchanged | unchanged |
| 3 | `0x0423ff` | 1 | Checksum after record 2 | `f5` | `eb` | `e0` |
| 4 | `0x03eb2b` | 65 | Existing idle-state record | unchanged | unchanged | unchanged |
| 5 | `0x0423ff` | 1 | Checksum after record 4 | `86` | `7c` | `71` |

For 325 W, the high power value is `88f50400` (little-endian 325000) and its
byte-sum delta from 300 W is +10 modulo 256. Each of the three checksum bytes
decreases by 10. For 350 W, the high value is `30570500` (350000), the delta
is +21, and each checksum decreases by 21. XRAY checks conservation for each
record separately and also replays the records on both embedded ROM images.

## Embedded VBIOS images and full-window checksum replay

The upstream 300 W payload `a0860100e0930400e0930400` is an **after-image**,
not an expected preimage. The pinned full-SPI ROM contains two byte-identical
candidate VBIOS windows of `0x42400` bytes, starting at raw offsets `0x5e00`
and `0x65e00`. Both begin with `55aa`, and both have an additive byte-sum of
zero modulo 256. Each virtual record offset maps inside either window by
adding the window base. For example, power offset `0x40c2d` maps to raw
`0x46a2d` and `0xa6a2d`; checksum offset `0x423ff` maps to `0x481ff` and
`0xa81ff`.

At both mapped power locations the stock bytes are
`f0490200e0930400e0930400` (150000/300000/300000 mW). The stock checksum
byte is `e0` at both mapped checksum locations. XRAY now verifies those stock
bytes, the two complete image windows, each record's boundary, and the sum of
the **whole `0x42400`-byte window** after applying all six records in order.
The full-window additive checksum returns to zero after records 1, 3 and 5
for each power choice:

| Highest limit | Stock | After record 0 | After 1 | After 2 | After 3 | After 4 | After 5 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 300 W | 0 | 236 | 0 | 255 | 0 | 111 | 0 |
| 325 W | 0 | 246 | 0 | 255 | 0 | 111 | 0 |
| 350 W | 0 | 1 | 0 | 255 | 0 | 111 | 0 |

These are full-window **offline byte-replay results** for the exact pinned ROM.
They substantially strengthen the coordinate and checksum interpretation.
They still do not prove which VBIOS image NVIDIA actually loaded or whether
its driver accepts these records on a given card. XRAY has a separate,
experimental host-stage flow with pinned ROM and fresh per-card NVFlash
backups, an exact current-kernel initramfs rebuild, archive byte closure and
post-load option/range observation. That flow does not establish a safe power
envelope or authorize use of the selected maximum. A full qualification would require a
before/after dump of the actual driver-side VBIOS image, independent parsing
of its power table and checksum, exact PCI/board identity, live NVML power
range/readback, and a measured thermal/power envelope on the intended board.
The upstream guide says 325 W had a short stress test on one card, while 350 W
was driver-accepted but not tested under load. Those results do not qualify
other cards or boards.

## Driver option compatibility review

With one or more exact PCI BDFs, the tool also builds the source-compatible
`NVreg_RegistryBinaryFilePerDevice` option text. It uses six ordered
`romOverride00` through `romOverride05` entries for each card, with filenames
such as `ga100-console/A03250.bin` for a 325 W record 0. The whole ASCII
option is measured and rejected above the source's 1,024-byte limit. Four
full-length BDFs use 1,004 bytes; five use 1,255 and are refused. Detection
checks **all six** filenames for one card and refuses mixed, incomplete or
unknown sets. A legacy filename without the watt value stays unknown; XRAY
does not infer 300 W from it.

The generated `option_text` is an offline compatibility artifact. The `.bin`
files below deliberately use review names (`override-00.bin` etc.) and are not
installed under the source firmware filenames. An option-length pass does not
prove the driver accepted records or changed a card's power range.

## Generate review artifacts

From the XRAY project directory:

```bash
python3 xray_oc_override_review.py \
  --rom /absolute/path/A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom \
  --watts 325 \
  --bdf 0000:03:00.0 \
  --out-dir /absolute/path/new-private-review-dir
```

The destination must be a **new directory**. It receives `review.json` and
`override-00.bin` through `override-05.bin`, with SHA-256 for each wire record.
Omit `--out-dir` to print the JSON without writing files. Preserve the JSON
next to the binaries; the `.bin` files alone do not identify their source ROM.
Omit `--bdf` if no exact card is selected; the report then marks option-length
and driver-option detection as unassessed. Repeat `--bdf` to review the combined
option for several cards.
Do not pass these review files to host staging on the strength of this offline
check. The installer independently derives and validates its own records, and
requires exact card and host evidence before any host files are changed.

## Coverage against console 2.1 and later updates

The December 31 release also adds OpenCL memory/compute stress, system-log
search and expanded support bundles. Those are separate live features and are
not implemented by this record reviewer. In the visible console implementation:

- Stress telemetry stores peaks, but not sampled minimum and average power.
- Missing core or HBM temperature samples do not block a stress run, and an
  ECC counter reported as unavailable does not prevent a `no errors` verdict.
- The memory stress allocates as much free memory as possible; a pass is not
  proof of complete physical HBM coverage or every address in an unlocked
  80-GiB card.
- The support bundle masks known secret patterns in some text, while raw
  byte-valued state files may be included without that mask. A support bundle
  needs private handling and an explicit redaction audit before sharing.
- Source `check_core` anticipates a higher max core clock after an offset;
  XRAY now stages the current supported clock, applies the offset, rereads
  the maximum and then applies a higher requested clock when the driver
  confirms the new limit. This volatile path has synthetic tests; it does
  not establish board-level stability at a higher clock or power limit.

These are independent integration items. None changes fuse coordinates or
the irreversible unlock plan in this console commit.
