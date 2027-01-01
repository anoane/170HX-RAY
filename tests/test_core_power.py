# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic driver-mediated profile tests; NVML is never loaded here."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from xray_core_power import CorePowerError, apply_core_power


class FakeNvml:
    def __init__(self, *, dynamic_max=False, driver_version="615.1"):
        self.calls = []
        self.current_power = 150000
        self.current_offset = 0
        self.loaded_path = None
        self.dynamic_max = dynamic_max
        self.loaded_driver_version = driver_version

    def card(self, bdf):
        self.calls.append(("card", bdf))

    def uuid(self):
        return "GPU-test-uuid"

    def driver_version(self):
        return self.loaded_driver_version

    def power_limit(self):
        return self.current_power

    def power_range(self):
        return 100000, 250000

    def max_core_clock(self):
        return 1410 + self.current_offset if self.dynamic_max else 1410

    def current_core_clock(self):
        return 600

    def offset(self):
        return self.current_offset, 0, 450

    def set_clock(self, max_mhz):
        self.calls.append(("clock", max_mhz))

    def set_power(self, milliwatts):
        self.calls.append(("power", milliwatts))
        self.current_power = milliwatts

    def set_offset(self, mhz):
        self.calls.append(("offset", mhz))
        self.current_offset = mhz

    def close(self):
        self.calls.append(("close",))


def fixtures(base):
    bdf = "0000:01:00.0"
    device = base / "pci" / bdf
    device.mkdir(parents=True)
    for field, value in (("vendor", 0x10DE), ("device", 0x20C2),
                         ("subsystem_device", 0x1585)):
        (device / field).write_text(f"0x{value:04x}\n")
    driver = base / "nvidia"
    driver.mkdir()
    (device / "driver").symlink_to(driver, target_is_directory=True)
    module = base / "modules" / "nvidia"
    module.mkdir(parents=True)
    library = base / "libnvidia-ml.so.1"
    library.write_bytes(b"mock-nvml")
    return bdf, device, library


class CorePowerTests(unittest.TestCase):
    def invoke(self, base, fake, *, allow=True, uuid="GPU-test-uuid",
               offset=100, clock=1200):
        bdf, device, library = fixtures(base)
        digest = hashlib.sha256(library.read_bytes()).hexdigest()
        def load_pinned(path):
            fake.loaded_path = path
            return fake

        return apply_core_power(
            bdf=bdf, expected_uuid=uuid,
            expected_device=0x20C2, expected_subsystem=0x1585,
            expected_physical_path=str(device.resolve()),
            nvml_path=library, nvml_sha256=digest,
            power_watts=175, core_max_mhz=clock, offset_mhz=offset,
            output_dir=base / "out",
            confirm=f"CORE-POWER:{bdf}:{uuid}:175:{clock}:{offset}:{digest}",
            sysfs_root=base / "pci", sys_module_root=base / "modules",
            lock_path=base / "lock", interactive_confirm=lambda _prompt: allow,
            backend_factory=load_pinned,
        )

    def test_exact_card_profile_and_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            fake = FakeNvml()
            report = self.invoke(base, fake)
            self.assertEqual(report["applied_power_limit_mw"], 175000)
            self.assertEqual(report["loaded_driver_version"], "615.1")
            self.assertEqual(report["core_locked_clock_readback"],
                             "unavailable; driver acknowledgement only")
            loaded_path = fake.loaded_path
            self.assertEqual(loaded_path, base / "out" / "libnvidia-ml.pinned.so.1")
            self.assertIsInstance(loaded_path, Path)
            assert isinstance(loaded_path, Path)
            self.assertEqual(loaded_path.read_bytes(), b"mock-nvml")
            self.assertEqual([x[0] for x in fake.calls if x[0] in
                              ("clock", "power", "offset")],
                             ["clock", "power", "offset"])
            events = [json.loads(row)["event"] for row in
                      (base / "out" / "journal.jsonl").read_text().splitlines()]
            self.assertIn("offset-command-verified", events)

    def test_interactive_decline_does_not_change_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            fake = FakeNvml()
            with self.assertRaisesRegex(CorePowerError, "interactive"):
                self.invoke(base, fake, allow=False)
            self.assertFalse(any(x[0] in ("clock", "power", "offset") for x in fake.calls))

    def test_wrong_uuid_refuses_before_action(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            fake = FakeNvml()
            with self.assertRaisesRegex(CorePowerError, "UUID"):
                self.invoke(base, fake, uuid="GPU-other")
            self.assertFalse(any(x[0] in ("clock", "power", "offset") for x in fake.calls))

    def test_post_offset_clock_uses_staged_max_then_rechecks(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            fake = FakeNvml(dynamic_max=True)
            result = self.invoke(base, fake, clock=1500)
            self.assertEqual(result["core_max_mhz_driver_ack"], 1500)
            self.assertEqual(
                [x for x in fake.calls if x[0] in ("clock", "power", "offset")],
                [("clock", 1410), ("power", 175000),
                 ("offset", 100), ("clock", 1500)],
            )

    def test_post_offset_clock_refuses_if_live_max_did_not_move(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            fake = FakeNvml()
            with self.assertRaisesRegex(CorePowerError, "post-offset maximum"):
                self.invoke(base, fake, clock=1500)
            self.assertNotIn(("clock", 1500), fake.calls)
            events = [json.loads(row)["event"] for row in
                      (base / "out" / "journal.jsonl").read_text().splitlines()]
            self.assertIn("partial-volatile-profile", events)

    def test_core_offset_requires_known_loaded_driver_615_or_newer(self):
        for version in ("614.99", "", "615.beta", "garbage", None):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as temporary:
                fake = FakeNvml(driver_version=version)
                with self.assertRaisesRegex(CorePowerError, "version >= 615"):
                    self.invoke(Path(temporary), fake)
                self.assertFalse(any(call[0] in ("clock", "power", "offset")
                                     for call in fake.calls))
                events = [json.loads(row) for row in
                          (Path(temporary) / "out" / "journal.jsonl").read_text().splitlines()]
                self.assertTrue(any(event["event"] == "loaded-driver-version-checked"
                                    and event["offset_gate_passed"] is False
                                    for event in events))

    def test_core_offset_accepts_615_and_later(self):
        for version in ("615.0", "616.2.3"):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as temporary:
                fake = FakeNvml(driver_version=version)
                result = self.invoke(Path(temporary), fake)
                self.assertEqual(result["loaded_driver_version"], version)

    def test_plain_power_and_clock_can_use_older_driver_if_live_limits_admit(self):
        with tempfile.TemporaryDirectory() as temporary:
            fake = FakeNvml(driver_version="614.99")
            result = self.invoke(Path(temporary), fake, offset=None)
            self.assertEqual(result["loaded_driver_version"], "614.99")
            self.assertFalse(any(call[0] == "offset" for call in fake.calls))


if __name__ == "__main__":
    unittest.main()
