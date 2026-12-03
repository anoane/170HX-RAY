<!-- SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com> -->
<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->
# Provenance boundary

## Workspace-only evidence

The README and credits name research artifacts that exist in the maintainers'
larger evidence workspace. Those artifacts include raw GPU captures, firmware
analysis, Discord exports, supplied archives, historical release bundles and a
large source lock. They are evidence identifiers, not files shipped in this
repository.

They are deliberately not redistributed here because the complete corpus is
large, contains material with heterogeneous licenses and provenance, and would
turn a source release into an implicit republication of third-party data. Raw
demonstration reports are also omitted because they contain host/card identity,
raw fuse rows and command evidence. Users can generate a new self-contained,
hash-manifested specimen report with `full-report` or `full-report-bench`.

The repository does publish a separately sanitized Markdown-only R&D archive
under [`R&D/`](https://github.com/anoane/170HX-RAY/tree/main/R%26D). Its source manifest identifies copied and
sanitized documents, and its checksum manifest proves byte identity only. It
does not publish the omitted raw captures, firmware, source corpora or reports.
Public upstream sources remain linked directly from the README and credits.

The same boundary applies to NVIDIA/HPE firmware. The reviewed A100 PCIe
80-GiB full-SPI image is named and hash-bound as
`A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom` (1,048,576 bytes; SHA-256
`4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c`),
but its proprietary bytes are not republished. The repository carries only a
sidecar digest and verification instructions. Operators must obtain the image
through an authorized channel; a matching digest grants no redistribution or
flash authority.

The known extracted filename is
`A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03_full_spi.rom`; the shorter name is
XRAY's canonical local alias. Its reviewed provenance is HPE package
`NVIDIA-A100_80GB_PCIe_NonCEC-92.00.A0.00.05-1-0.x86_64.rpm`, SHA-256
`f26f0015b6ea2f2ce551714cd4d75b51e577cb616069d4966c89042a9dd03eaa`,
for P1001/SKU230 device `10de:20b5`, subsystem `10de:1533`.

Named workspace artifacts must not be treated as independently downloadable
proof merely because they appear in documentation. A claim depending on one of
them remains bounded by its stated date, digest, specimen and certainty. Ask a
maintainer for the corresponding sealed artifact when reproducing that claim.
