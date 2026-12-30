# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic PCI configuration and sysfs tests; never touch a real BAR."""

import hashlib
import json
import struct
import tempfile
import unittest
from pathlib import Path

from xray_bar_maintenance import (
    BarResizeError,
    _all_nvidia_unbound,
    _resource_placed,
    resize_bar1,
    review_rebar,
)


def config_image(current=9, supported=(9, 10)):
    raw = bytearray(4096)
    struct.pack_into("<I", raw, 0x100, 0x15)
    mask = sum(1 << value for value in supported)
    struct.pack_into("<I", raw, 0x104, mask << 4)
    struct.pack_into("<I", raw, 0x108, 1 | (1 << 5) | current << 8)
    raw[4:6] = (0x0007).to_bytes(2, "little")
    return bytes(raw)


def fake_sysfs(base):
    bdf = "0000:01:00.0"
    root = base / "pci" / "devices"
    device = root / bdf
    device.mkdir(parents=True)
    for field, value in (("vendor", 0x10DE), ("device", 0x20C2),
                         ("subsystem_vendor", 0x10DE), ("subsystem_device", 0x1585)):
        (device / field).write_text(f"0x{value:04x}\n")
    cfg = config_image()
    (device / "config").write_bytes(cfg)
    (device / "resource").write_text(
        "80000000 80ffffff 0\n100000000 11fffffff 0\n0 0 0\n0 0 0\n"
    )
    (device / "remove").write_text("")
    (root.parent / "drivers_autoprobe").write_text("1")
    (root.parent / "rescan").write_text("")
    (base / "modules").write_text("")
    (base / "sys_module").mkdir()
    return root, device, cfg


class BarMaintenanceTests(unittest.TestCase):
    def test_incomplete_pci_vendor_inventory_refuses(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, _device, _cfg = fake_sysfs(Path(temporary))
            other = root / "0000:02:00.0"
            other.mkdir()
            (other / "vendor").write_text("unknown\n")
            with self.assertRaisesRegex(BarResizeError, "inventory is incomplete"):
                _all_nvidia_unbound(root)

    def test_resource_validation_uses_bar0_bar1_and_exact_size(self):
        good = "80000000 80ffffff 0\n100000000 13fffffff 0\n0 0 0\n0 0 0\n"
        self.assertTrue(_resource_placed(good, 10))
        self.assertFalse(_resource_placed(good.replace("80000000", "0"), 10))
        self.assertFalse(_resource_placed(good.replace("13fffffff", "11fffffff"), 10))
        self.assertFalse(_resource_placed("0 0 0\n0 0 0\n0 0 0\n200000000 23fffffff 0\n", 10))

    def test_exact_bar1_capability(self):
        review = review_rebar(config_image())
        self.assertEqual(review["control_offset"], 0x108)
        self.assertEqual(review["current_code_log2_mib"], 9)
        self.assertEqual(review["supported_codes_log2_mib"], [9, 10])
        wrong_count_bits = bytearray(config_image())
        struct.pack_into("<I", wrong_count_bits, 0x108,
                         (struct.unpack_from("<I", wrong_count_bits, 0x108)[0]
                          & ~(7 << 5)) | (1 << 3))
        with self.assertRaisesRegex(BarResizeError, "no entries"):
            review_rebar(bytes(wrong_count_bits))
        reserved = bytearray(config_image())
        struct.pack_into("<I", reserved, 0x108,
                         struct.unpack_from("<I", reserved, 0x108)[0] | 1 << 13)
        self.assertEqual(review_rebar(bytes(reserved))["current_code_log2_mib"], 9)
        corrupt = bytearray(config_image())
        struct.pack_into("<I", corrupt, 0x100, 0x20000001)
        with self.assertRaises(BarResizeError):
            review_rebar(bytes(corrupt))

    def test_exact_card_resize_then_sysfs_rescan(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root, device, cfg = fake_sysfs(base)
            digest = hashlib.sha256(cfg).hexdigest()
            result = resize_bar1(
                bdf=device.name, expected_device=0x20C2, expected_subsystem=0x1585,
                expected_physical_path=str(device.resolve()),
                expected_config_sha256=digest, expected_current_code=9,
                target_code=10, output_dir=base / "out",
                confirm=f"RESIZE-BAR1:{device.name}:10:{digest}",
                sysfs_root=root, proc_modules_path=base / "modules",
                sys_module_root=base / "sys_module", lock_path=base / "lock",
                interactive_confirm=lambda _prompt: True,
                sleeper=lambda seconds: (device / "resource").write_text(
                    "80000000 80ffffff 0\n100000000 13fffffff 0\n0 0 0\n0 0 0\n")
                if seconds == 1.0 else None,
            )
            self.assertIn("resource-placed", result["status"])
            self.assertEqual(review_rebar((device / "config").read_bytes())["current_code_log2_mib"], 10)
            self.assertEqual((root.parent / "drivers_autoprobe").read_text(), "1")
            events = [json.loads(row)["event"] for row in
                      (base / "out" / "journal.jsonl").read_text().splitlines()]
            self.assertLess(events.index("bar-control-write-begun"), events.index("pci-remove-begun"))

    def test_driver_or_interactive_refusal_leaves_config_unchanged(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root, device, cfg = fake_sysfs(base)
            digest = hashlib.sha256(cfg).hexdigest()
            kwargs = {
                "bdf": device.name, "expected_device": 0x20C2,
                "expected_subsystem": 0x1585,
                "expected_physical_path": str(device.resolve()),
                "expected_config_sha256": digest, "expected_current_code": 9,
                "target_code": 10, "output_dir": base / "out",
                "confirm": f"RESIZE-BAR1:{device.name}:10:{digest}",
                "sysfs_root": root, "proc_modules_path": base / "modules",
                "sys_module_root": base / "sys_module", "lock_path": base / "lock",
                "interactive_confirm": lambda _prompt: False,
                "sleeper": lambda _seconds: None,
            }
            with self.assertRaisesRegex(BarResizeError, "interactive"):
                resize_bar1(**kwargs)
            self.assertEqual((device / "config").read_bytes(), cfg)
            self.assertEqual((root.parent / "drivers_autoprobe").read_text(), "1")

    def test_new_bound_nvidia_after_confirmation_refuses_before_mutation(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root, device, cfg = fake_sysfs(base)
            digest = hashlib.sha256(cfg).hexdigest()

            def bind_other_after_prompt(_prompt):
                other = root / "0000:02:00.0"
                other.mkdir()
                (other / "vendor").write_text("0x10de\n")
                driver = base / "drivers" / "nvidia"
                driver.mkdir(parents=True)
                (other / "driver").symlink_to(driver)
                return True

            with self.assertRaisesRegex(BarResizeError, "driver-bound"):
                resize_bar1(
                    bdf=device.name, expected_device=0x20C2,
                    expected_subsystem=0x1585,
                    expected_physical_path=str(device.resolve()),
                    expected_config_sha256=digest, expected_current_code=9,
                    target_code=10, output_dir=base / "out",
                    confirm=f"RESIZE-BAR1:{device.name}:10:{digest}",
                    sysfs_root=root, proc_modules_path=base / "modules",
                    sys_module_root=base / "sys_module", lock_path=base / "lock",
                    interactive_confirm=bind_other_after_prompt,
                    sleeper=lambda _seconds: None,
                )
            self.assertEqual((device / "config").read_bytes(), cfg)
            self.assertEqual((root.parent / "drivers_autoprobe").read_text(), "1")


if __name__ == "__main__":
    unittest.main()
