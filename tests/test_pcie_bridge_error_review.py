# SPDX-FileCopyrightText: 2027 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic PCIe config snapshots; no hardware access or config writes."""

from __future__ import annotations

import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import xray_pcie_bridge_error_review as review


def bridge_config(*, command: int = 0x0500, devctl: int = 0x0005,
                  aer_mask: int = 0, with_aer: bool = True) -> bytes:
    data = bytearray(4096)
    data[0:2] = (0x8086).to_bytes(2, "little")
    data[2:4] = (0x1234).to_bytes(2, "little")
    data[4:6] = command.to_bytes(2, "little")
    data[6:8] = (0x0010).to_bytes(2, "little")
    data[0x0a:0x0c] = bytes.fromhex("0406")
    data[0x0e] = 1
    data[0x34] = 0x40
    data[0x40] = 0x10
    data[0x48:0x4a] = devctl.to_bytes(2, "little")
    if with_aer:
        data[0x100:0x104] = (0x0001 | (1 << 16)).to_bytes(4, "little")
        data[0x108:0x10c] = aer_mask.to_bytes(4, "little")
    return bytes(data)


class BridgeErrorReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.sysfs = self.root / "sys/bus/pci/devices"
        self.sysfs.mkdir(parents=True)
        self.root_bdf = "0000:00:1d.0"
        self.downstream_bdf = "0000:05:00.0"
        self.gpu_bdf = "0000:06:00.0"
        self.root_path = self.root / "devices/pci0000:00" / self.root_bdf
        self.downstream_path = self.root_path / self.downstream_bdf
        self.gpu_path = self.downstream_path / self.gpu_bdf
        self.gpu_path.mkdir(parents=True)
        self.first = bridge_config()
        self.second = bridge_config(command=0x0102, aer_mask=0x200)
        (self.root_path / "config").write_bytes(self.first)
        (self.downstream_path / "config").write_bytes(self.second)
        endpoint = bytearray(256)
        endpoint[0:4] = bytes.fromhex("de10c220")
        (self.gpu_path / "config").write_bytes(endpoint)
        for bdf, physical in ((self.root_bdf, self.root_path),
                              (self.downstream_bdf, self.downstream_path),
                              (self.gpu_bdf, self.gpu_path)):
            (self.sysfs / bdf).symlink_to(physical, target_is_directory=True)

    def snapshot(self) -> dict[str, Any]:
        return review.capture_snapshot(self.gpu_bdf, sysfs_root=self.sysfs)

    def test_exact_ancestor_order_and_read_only_capture(self) -> None:
        snapshot = self.snapshot()
        self.assertEqual([entry["bdf"] for entry in snapshot["bridges"]],
                         [self.root_bdf, self.downstream_bdf])
        self.assertEqual(snapshot["bridges"][0]["config_sha256"],
                         hashlib.sha256(self.first).hexdigest())
        self.assertEqual((self.root_path / "config").read_bytes(), self.first)
        self.assertEqual((self.downstream_path / "config").read_bytes(), self.second)

    def test_correct_masks_and_masked_rollback(self) -> None:
        result = review.review_snapshot(self.snapshot())
        self.assertFalse(result["execution_authorized"])
        first = result["bridges"][0]
        changes = {item["name"]: item for item in first["changes"]}
        command = changes["PCI_COMMAND_SERR"]
        self.assertEqual(command["old"], 0x0500)
        self.assertEqual(command["clear_mask"], 0x0100)
        self.assertEqual(command["proposed"], 0x0400)
        self.assertEqual(command["rollback_masked_value"], 0x0100)
        self.assertEqual(command["rollback_mask"], 0x0100)
        self.assertEqual(changes["PCI_EXP_DEVCTL_FERE"]["proposed"], 0x0001)
        self.assertEqual(changes["AER_UNCOR_ERROR_MASK"]["set_mask"], 0x4020)
        self.assertEqual(changes["AER_UNCOR_ERROR_MASK"]["proposed"], 0x4020)
        self.assertEqual(result["bridges"][1]["changes"][0]["proposed"], 0x0002)

    def test_absent_aer_is_unavailable_not_zero_filled(self) -> None:
        data = bridge_config(with_aer=False)[:256]
        (self.root_path / "config").write_bytes(data)
        result = review.review_snapshot(self.snapshot())
        first = result["bridges"][0]
        self.assertEqual(first["config_size"], 256)
        self.assertIn("AER capability absent or beyond captured config",
                      first["unavailable"])
        self.assertNotIn("AER_UNCOR_ERROR_MASK",
                         {item["name"] for item in first["changes"]})

    def test_tampered_config_hash_or_chain_refused(self) -> None:
        snapshot = self.snapshot()
        tampered = copy.deepcopy(snapshot)
        tampered["bridges"][0]["config_hex"] = "00" * 4096
        with self.assertRaisesRegex(review.BridgeReviewError, "SHA-256 differs"):
            review.review_snapshot(tampered)
        tampered = copy.deepcopy(snapshot)
        tampered["bridges"].reverse()
        with self.assertRaisesRegex(review.BridgeReviewError, "ancestor chain"):
            review.review_snapshot(tampered)

    def test_non_bridge_and_cyclic_capability_refused(self) -> None:
        data = bytearray(self.first)
        data[0x0e] = 0
        (self.root_path / "config").write_bytes(data)
        with self.assertRaisesRegex(review.BridgeReviewError, "not an answering"):
            review.review_snapshot(self.snapshot())
        data[0x0e] = 1
        data[0x40] = 0x05
        data[0x41] = 0x40
        (self.root_path / "config").write_bytes(data)
        with self.assertRaisesRegex(review.BridgeReviewError, "cyclic"):
            review.review_snapshot(self.snapshot())

    def test_no_ancestor_refused(self) -> None:
        standalone = self.root / "standalone" / self.gpu_bdf
        standalone.mkdir(parents=True)
        (self.sysfs / self.gpu_bdf).unlink()
        (self.sysfs / self.gpu_bdf).symlink_to(standalone, target_is_directory=True)
        with self.assertRaisesRegex(review.BridgeReviewError, "no trustworthy"):
            self.snapshot()

    def test_down_link_refused_before_endpoint_config_read(self) -> None:
        bridge = bytearray(self.first)
        bridge[0x4c:0x50] = (1 << 20).to_bytes(4, "little")
        bridge[0x52:0x54] = (0).to_bytes(2, "little")
        (self.root_path / "config").write_bytes(bridge)
        original = review._read_config
        with mock.patch.object(review, "_read_config", wraps=original) as reads:
            with self.assertRaisesRegex(review.BridgeReviewError,
                                        "upstream PCIe link reports down"):
                self.snapshot()
        self.assertEqual(reads.call_count, 1)
        self.assertEqual(reads.call_args.args[0], self.sysfs / self.root_bdf / "config")

    def test_active_link_report_is_snapshot_only(self) -> None:
        bridge = bytearray(self.first)
        bridge[0x4c:0x50] = (1 << 20).to_bytes(4, "little")
        bridge[0x52:0x54] = (1 << 13).to_bytes(2, "little")
        (self.root_path / "config").write_bytes(bridge)
        reviewed = review.review_snapshot(self.snapshot())
        self.assertEqual(reviewed["bridges"][0]["captured_dll_link_state"], "active")
        self.assertEqual(reviewed["bridges"][1]["captured_dll_link_state"],
                         "not-reported")
        self.assertFalse(reviewed["execution_authorized"])


if __name__ == "__main__":
    unittest.main()
