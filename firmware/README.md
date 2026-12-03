<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# A100 VBIOS identity

The 80-GiB `convert-a100-20b5` route is bound to this exact target image
identity:

| Property | Required value |
|---|---|
| Canonical local filename | `A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom` |
| Known extracted/source filename | `A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03_full_spi.rom` |
| SHA-256 | `4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c` |
| Size | 1,048,576 bytes |
| VBIOS version | `92.00.A0.00.03` |
| Target identity | NVIDIA A100 PCIe `10de:20b5`, subsystem `10de:1533` |
| Board/SKU provenance | HPE P1001 / SKU230 |

The ROM bytes are NVIDIA proprietary firmware and are intentionally not
redistributed by this repository. Obtain firmware through an authorized source
and place it in this directory under the canonical filename. The adjacent
`.sha256` file lets you verify the local bytes:

```sh
cd firmware
shasum -a 256 -c A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom.sha256
```

A matching digest proves only that the bytes match the researched image. It
does not prove board compatibility, authorize flashing, or make an irreversible
route safe. Do not substitute this 80-GiB image for a 64- or 96-GiB projected
configuration without an independently matched, signed image. A board-bound
SPI backup, independently tested external recovery, two-person authorization,
signed migration receipt, cold capture and complete post-epoch validation
remain mandatory.

The reviewed extraction provenance is HPE package
`NVIDIA-A100_80GB_PCIe_NonCEC-92.00.A0.00.05-1-0.x86_64.rpm`, SHA-256
`f26f0015b6ea2f2ce551714cd4d75b51e577cb616069d4966c89042a9dd03eaa`.
HPE distributes that package from its
[A100 80GB PCIe Non-CEC VBIOS support page](https://support.hpe.com/connect/s/softwaredetails?collectionId=MTX-0bcb7b7b9cf044c9&language=en_GB).
Package identity does not alter the redistribution boundary above.
