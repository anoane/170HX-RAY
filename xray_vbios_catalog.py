# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Public byte identities for externally supplied VBIOS artifacts.

This catalog identifies bytes; it grants no redistribution right, compatibility
claim, flash authorization, or execution authority.
"""


A100_80GB_PCIE_FILENAME = "A100_80GB_PCIe_92.00.A0.00.03_full_spi.rom"
A100_80GB_PCIE_SOURCE_FILENAME = (
    "A100_80GB_PCIe_P1001_SKU230_92.00.A0.00.03_full_spi.rom"
)
A100_80GB_PCIE_SHA256 = (
    "4f0e65452a5ebf5ad8c3c5f27c683ccdc52fa8bfd1330883959bbf81d6a0602c"
)
A100_80GB_PCIE_SIZE_BYTES = 1048576
A100_80GB_PCIE_VERSION = "92.00.A0.00.03"
A100_PCIE_DEVICE_ID = "10de:20b5"
A100_PCIE_SUBSYSTEM_ID = "10de:1533"
A100_80GB_PCIE_BOARD_SKU = "P1001/SKU230"


def a100_80gb_pcie_identity():
    """Return a fresh JSON-safe identity object for the reviewed 80-GiB ROM."""
    return {
        "canonical_filename": A100_80GB_PCIE_FILENAME,
        "known_source_filename": A100_80GB_PCIE_SOURCE_FILENAME,
        "sha256": A100_80GB_PCIE_SHA256,
        "size_bytes": A100_80GB_PCIE_SIZE_BYTES,
        "vbios_version": A100_80GB_PCIE_VERSION,
        "target_device_id": A100_PCIE_DEVICE_ID,
        "target_subsystem_id": A100_PCIE_SUBSYSTEM_ID,
        "board_sku": A100_80GB_PCIE_BOARD_SKU,
        "target_hbm_gib": 80,
        "redistributed_by_xray": False,
        "hash_proves_bytes_not_compatibility_or_authorization": True,
    }


def capacity_binding(target_hbm_gib):
    """Describe whether the reviewed artifact can be selected for a projection."""
    if (isinstance(target_hbm_gib, bool) or
            not isinstance(target_hbm_gib, int) or
            target_hbm_gib not in (64, 80, 96)):
        raise ValueError("target_hbm_gib must be one of 64, 80 or 96")
    selected = target_hbm_gib == 80
    return {
        "calculated_target_hbm_gib": target_hbm_gib,
        "reviewed_80gb_reference": a100_80gb_pcie_identity(),
        "reviewed_reference_selected": selected,
        "known_public_reference_class": "A100 PCIe 80-GB",
        "route_status": (
            "byte-identity-bound-compatibility-still-unproven" if selected else
            "stopped-capacity-mismatch-requires-independently-matched-signed-image"
        ),
        "rule": (
            "never substitute the reviewed 80-GiB image for a calculated 64- "
            "or 96-GiB topology"
        ),
        "compatibility_proven_here": False,
        "match_proven_here": False,
        "execution_authorized": False,
    }
