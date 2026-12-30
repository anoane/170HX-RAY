# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Shared host exclusion is the same for every XRAY live write route."""

import inspect
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import otp_vfi_append as otp
import xray_live_otp_import as typed_otp
from xray_bar_maintenance import resize_bar1
from xray_core_power import apply_core_power
from xray_inforom_apply import (
    LIVE_HOST_LOCK,
    InfoRomApplyError,
    _host_lock,
    flash_candidate,
)
from xray_vbios_apply import flash_a100_vbios


class LiveHostLockTests(unittest.TestCase):
    def test_maintenance_routes_share_one_host_lock(self):
        for operation in (flash_candidate, flash_a100_vbios,
                          resize_bar1, apply_core_power):
            with self.subTest(operation=operation.__name__):
                self.assertEqual(inspect.signature(operation).parameters[
                    "lock_path"].default, LIVE_HOST_LOCK)

    def test_two_independent_descriptors_cannot_own_same_lock(self):
        with tempfile.TemporaryDirectory() as temporary:
            lock_path = Path(temporary) / "live.lock"
            with (_host_lock(lock_path),
                  self.assertRaisesRegex(InfoRomApplyError, "owns the host"),
                  _host_lock(lock_path)):
                self.fail("second XRAY live transaction got the lock")

    def test_typed_read_preflight_cannot_overlap_glitch(self):
        rows = [0] * 512
        intent = {
            "schema": typed_otp.SCHEMA,
            "source_main_sha256": otp._packed_sha256(rows),
            "untrusted_rows": [], "bdf": "0000:c1:00.0", "iff_start": 488,
        }
        with tempfile.TemporaryDirectory() as temporary:
            lock_path = Path(temporary) / "live.lock"
            with (mock.patch.object(typed_otp, "HOST_LIVE_LOCK", lock_path),
                  mock.patch.object(otp, "_validate_state_directory"),
                  _host_lock(lock_path),
                  self.assertRaisesRegex(InfoRomApplyError, "owns the host")):
                typed_otp.live_preflight(intent, rows, {})


if __name__ == "__main__":
    unittest.main()
