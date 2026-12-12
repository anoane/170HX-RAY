# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline fault tests for the CUDA-allocatable HBM integrity runner."""

from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[1] / "diagnostics" / "hbm_integrity.py"
SPEC = importlib.util.spec_from_file_location("xray_hbm_integrity_test", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
HBM = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(HBM)


class FakeCudaDriver:
    def __init__(
        self,
        *,
        free_pages=8,
        total_pages=8,
        alias=False,
        interior_alias=False,
        identity_drift=False,
        free_fails=False,
        allocation_limit=None,
    ):
        self.free_bytes = free_pages * HBM.PAGE_BYTES
        self.total_bytes = total_pages * HBM.PAGE_BYTES
        self.alias = alias
        self.interior_alias = interior_alias
        self.identity_drift = identity_drift
        self.free_fails = free_fails
        self.allocation_limit = allocation_limit
        self.selected = None
        self.next_pointer = 0x1000
        self.storage = {}
        self.calls = []

    def select(self, bdf):
        self.calls.append(("select", bdf))
        self.selected = bdf
        return self.total_bytes

    def mem_info(self):
        self.calls.append(("mem_info",))
        return self.free_bytes, self.total_bytes

    def alloc(self, size):
        self.calls.append(("alloc", size))
        if (
            self.allocation_limit is not None
            and len(self.storage) >= self.allocation_limit
        ):
            raise HBM.HBMError("simulated out of memory")
        pointer = self.next_pointer
        self.next_pointer += 0x1000
        if self.alias and self.storage:
            self.storage[pointer] = next(iter(self.storage.values()))
        else:
            self.storage[pointer] = bytearray(size)
        return pointer

    def upload(self, pointer, data):
        self.calls.append(("upload", pointer))
        self.storage[pointer][:] = data
        if self.interior_alias and pointer != next(iter(self.storage)):
            first = next(iter(self.storage.values()))
            first[8:-8] = self.storage[pointer][8:-8]

    def download(self, pointer, size):
        self.calls.append(("download", pointer))
        return bytearray(self.storage[pointer][:size])

    def identity(self):
        self.calls.append(("identity",))
        return "0000:03:00.0" if self.identity_drift else self.selected

    def free(self, pointer):
        self.calls.append(("free", pointer))
        if self.free_fails:
            raise HBM.HBMError("simulated cleanup failure")
        del self.storage[pointer]


def run(
    driver,
    *,
    patterns=HBM.PATTERNS,
    retention_seconds=1.0,
    requested_pages=2,
    reserve_pages=1,
    power_sampler=None,
):
    return HBM.run_integrity(
        driver,
        "0000:02:00.0",
        requested_pages * HBM.PAGE_BYTES,
        HBM.PAGE_BYTES,
        reserve_pages * HBM.PAGE_BYTES,
        patterns=patterns,
        retention_seconds=retention_seconds,
        sleeper=lambda _duration: None,
        power_sampler=power_sampler,
        identity_reader=lambda bdf: {
            "bdf": bdf,
            "vendor_id": "0x10de",
            "device_id": "0x20c2",
        },
    )


def fake_pci_identity(bdf):
    return {"bdf": bdf, "vendor_id": "0x10de", "device_id": "0x20c2"}


def fake_owner_snapshot(bdf, pids=()):
    return {
        "bdf": bdf,
        "uuid": "GPU-test",
        "other_compute_pids": list(pids),
        "other_compute_process_count": len(pids),
        "preflight_power_limit_watts": 150.0,
    }


class HBMIntegrityTests(unittest.TestCase):
    def test_ctypes_upload_accepts_mutable_and_immutable_pattern_bytes(self):
        driver = HBM.CudaDriver.__new__(HBM.CudaDriver)
        observed = []

        def capture(name, pointer, buffer, size):
            def callback(actual_pointer, actual_buffer, actual_size):
                observed.append(
                    (
                        name,
                        actual_pointer,
                        HBM.ctypes.string_at(actual_buffer, actual_size),
                    )
                )
                return 0

            transfer = HBM.ctypes.CFUNCTYPE(
                HBM.ctypes.c_int,
                HBM.ctypes.c_uint64,
                HBM.ctypes.c_void_p,
                HBM.ctypes.c_size_t,
            )(callback)
            self.assertEqual(transfer(pointer, buffer, size), 0)

        with mock.patch.object(driver, "_call", side_effect=capture):
            driver.upload(0x1234, bytearray(b"\x00\x7f\xff"))
            driver.upload(0x1234, b"\x00\x7f\xff")
        self.assertEqual(
            observed,
            [("cuMemcpyHtoD_v2", 0x1234, b"\x00\x7f\xff")] * 2,
        )

    def test_complete_suite_checks_all_allocations_before_any_read(self):
        driver = FakeCudaDriver()
        result = run(driver)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(
            result["tested_unique_cuda_bytes_lower_bound"], 2 * HBM.PAGE_BYTES
        )
        self.assertEqual(len(result["patterns_completed"]), len(HBM.PATTERNS))
        self.assertFalse(result["physical_hbm_map_proven"])
        self.assertFalse(result["ecc_correction_proven"])
        self.assertFalse(result["execution_authorized"])
        self.assertFalse(driver.storage)
        first_download = next(
            i for i, call in enumerate(driver.calls) if call[0] == "download"
        )
        self.assertEqual(
            sum(call[0] == "upload" for call in driver.calls[:first_download]), 2
        )

    def test_cross_allocation_alias_fails_on_first_pattern(self):
        driver = FakeCudaDriver(alias=True)
        result = run(driver)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["tested_unique_cuda_bytes_lower_bound"], 0)
        self.assertEqual(result["patterns_completed"][0]["pattern"], "address")
        self.assertTrue(result["mismatches"])
        self.assertFalse(driver.storage)

    def test_interior_only_alias_fails_with_address_keyed_content(self):
        result = run(FakeCudaDriver(interior_alias=True))
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["mismatches"][0]["pattern"], "address")
        self.assertGreaterEqual(result["mismatches"][0]["global_byte_offset"], 8)
        self.assertLess(result["mismatches"][0]["global_byte_offset"], 4088)

    def test_insufficient_free_memory_refuses_before_allocation(self):
        driver = FakeCudaDriver(free_pages=2)
        result = run(driver)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["allocated_bytes"], 0)
        self.assertFalse(any(call[0] == "alloc" for call in driver.calls))

    def test_partial_patterns_or_retention_never_claim_complete_pass(self):
        for kwargs in ({"patterns": ("address",)}, {"retention_seconds": 0.0}):
            with self.subTest(kwargs=kwargs):
                result = run(FakeCudaDriver(), **kwargs)
                self.assertEqual(result["status"], "INCOMPLETE")
                self.assertEqual(
                    result["pattern_verified_cuda_bytes"], 2 * HBM.PAGE_BYTES
                )
                self.assertEqual(result["tested_unique_cuda_bytes_lower_bound"], 0)

    def test_complete_reordered_suite_still_passes(self):
        result = run(FakeCudaDriver(), patterns=tuple(reversed(HBM.PATTERNS)))
        self.assertEqual(result["status"], "PASS")

    def test_identity_change_invalidates_result(self):
        result = run(FakeCudaDriver(identity_drift=True))
        self.assertEqual(result["status"], "ERROR")
        self.assertEqual(result["tested_unique_cuda_bytes_lower_bound"], 0)

    def test_cleanup_error_invalidates_otherwise_good_result(self):
        driver = FakeCudaDriver(free_fails=True)
        result = run(driver)
        self.assertEqual(result["status"], "ERROR")
        self.assertIn("cleanup failed", result["reason"])

    def test_partial_allocation_is_incomplete_and_freed(self):
        driver = FakeCudaDriver(allocation_limit=1)
        result = run(driver)
        self.assertEqual(result["status"], "INCOMPLETE")
        self.assertEqual(result["allocated_bytes"], HBM.PAGE_BYTES)
        self.assertFalse(driver.storage)

    def test_invalid_inputs_are_rejected_before_select(self):
        invalid: tuple[dict[str, object], ...] = (
            {"bdf": "02:00.0"},
            {"requested_bytes": HBM.PAGE_BYTES + 1},
            {"chunk_bytes": 0},
            {"reserve_bytes": -1},
            {"patterns": ("address", "address")},
            {"patterns": ({}, "address")},
            {"retention_seconds": -1},
        )
        defaults = {
            "bdf": "0000:02:00.0",
            "requested_bytes": 2 * HBM.PAGE_BYTES,
            "chunk_bytes": HBM.PAGE_BYTES,
            "reserve_bytes": HBM.PAGE_BYTES,
            "patterns": HBM.PATTERNS,
            "retention_seconds": 1.0,
            "sleeper": lambda _duration: None,
            "identity_reader": lambda bdf: {
                "bdf": bdf,
                "vendor_id": "0x10de",
                "device_id": "0x20c2",
            },
        }
        for mutation in invalid:
            with self.subTest(mutation=mutation):
                driver = FakeCudaDriver()
                with self.assertRaises(HBM.HBMError):
                    HBM.run_integrity(driver, **dict(defaults, **mutation))
                self.assertEqual(driver.calls, [])

    def test_unsupported_pci_identity_refuses_before_cuda_select(self):
        driver = FakeCudaDriver()
        with self.assertRaises(HBM.HBMError):
            HBM.run_integrity(
                driver,
                "0000:02:00.0",
                HBM.PAGE_BYTES,
                HBM.PAGE_BYTES,
                HBM.PAGE_BYTES,
                identity_reader=lambda bdf: {
                    "bdf": bdf,
                    "vendor_id": "0x10de",
                    "device_id": "0x1234",
                },
            )
        self.assertEqual(driver.calls, [])

    def test_pci_identity_drift_invalidates_result(self):
        observations = 0

        def identity(bdf):
            nonlocal observations
            observations += 1
            return {
                "bdf": bdf,
                "vendor_id": "0x10de",
                "device_id": "0x20c2" if observations == 1 else "0x20b5",
            }

        driver = FakeCudaDriver()
        result = HBM.run_integrity(
            driver,
            "0000:02:00.0",
            2 * HBM.PAGE_BYTES,
            HBM.PAGE_BYTES,
            HBM.PAGE_BYTES,
            sleeper=lambda _duration: None,
            identity_reader=identity,
        )
        self.assertEqual(result["status"], "ERROR")
        self.assertIn("PCI identity changed", result["reason"])
        self.assertFalse(driver.storage)

    def test_host_memory_failure_is_reported_and_allocations_freed(self):
        driver = FakeCudaDriver()

        def fail_host_memory(_pointer, _size):
            raise MemoryError("simulated host allocation failure")

        with mock.patch.object(driver, "download", new=fail_host_memory):
            result = run(driver)
        self.assertEqual(result["status"], "ERROR")
        self.assertIn("host memory allocation failed", result["reason"])
        self.assertFalse(driver.storage)

    def test_page_markers_vary_between_global_pages_even_for_constant_pattern(self):
        first = HBM.make_chunk("fixed-zero", 0, HBM.PAGE_BYTES)
        second = HBM.make_chunk("fixed-zero", 1, HBM.PAGE_BYTES)
        self.assertNotEqual(first, second)
        self.assertEqual(first[8:-8], second[8:-8])

    def test_power_envelope_reports_minimum_maximum_and_average(self):
        sample_number = 0

        def sample(bdf):
            nonlocal sample_number
            sample_number += 1
            return {
                "bdf": bdf,
                "uuid": "GPU-test",
                "power_draw_watts": 100.0 + sample_number,
                "power_limit_watts": 150.0,
            }

        result = run(FakeCudaDriver(), power_sampler=sample)
        self.assertEqual(result["status"], "PASS")
        envelope = result["power_observation"]
        self.assertEqual(envelope["status"], "sampled")
        self.assertEqual(envelope["sample_count"], 15)
        self.assertEqual(envelope["draw_watts"]["min"], 101.0)
        self.assertEqual(envelope["draw_watts"]["max"], 115.0)
        self.assertEqual(envelope["draw_watts"]["average"], 108.0)
        self.assertEqual(
            envelope["limit_watts"],
            {
                "min": 150.0,
                "max": 150.0,
                "average": 150.0,
            },
        )

    def test_power_query_matches_exact_pci_device(self):
        completed = SimpleNamespace(
            returncode=0,
            stdout=(
                "00000000:02:00.0, GPU-correct, 125.5, 150.0\n"
                "00000000:03:00.0, GPU-other, 140.0, 175.0\n"
            ),
        )
        with mock.patch.object(HBM.subprocess, "run", return_value=completed):
            sample = HBM.nvidia_smi_power_sample("0000:02:00.0")
        self.assertEqual(sample["uuid"], "GPU-correct")
        self.assertEqual(sample["power_draw_watts"], 125.5)
        self.assertEqual(sample["power_limit_watts"], 150.0)

    def test_implausible_power_sample_cannot_make_nonfinite_report(self):
        result = run(
            FakeCudaDriver(),
            power_sampler=lambda bdf: {
                "bdf": bdf,
                "uuid": "GPU-test",
                "power_draw_watts": 1e308,
                "power_limit_watts": 150.0,
            },
        )
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["power_observation"]["status"], "unavailable")
        HBM.json.dumps(result, allow_nan=False)

    def test_existing_output_refuses_before_cuda_device_access(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "existing.json"
            destination.write_text("keep", encoding="ascii")
            with (
                mock.patch.object(
                    HBM,
                    "CudaDriver",
                    side_effect=AssertionError("CUDA must not be accessed"),
                ),
                redirect_stderr(io.StringIO()),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        str(HBM.PAGE_BYTES),
                        "--output",
                        str(destination),
                    ]
                )
            self.assertEqual(status, 2)
            self.assertEqual(destination.read_text(encoding="ascii"), "keep")

    def test_completed_output_is_published_as_new_json_file(self):
        class NoDevice:
            def close(self):
                pass

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "result.json"
            with (
                mock.patch.object(HBM, "CudaDriver", return_value=NoDevice()),
                mock.patch.object(
                    HBM, "read_ga100_pci_identity", side_effect=fake_pci_identity
                ),
                mock.patch.object(
                    HBM, "nvidia_smi_compute_owners", side_effect=fake_owner_snapshot
                ),
                mock.patch.object(
                    HBM,
                    "run_integrity",
                    return_value={"schema": HBM.SCHEMA, "status": "PASS"},
                ),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        str(HBM.PAGE_BYTES),
                        "--output",
                        str(destination),
                    ]
                )
            self.assertEqual(status, 0)
            self.assertEqual(HBM.json.loads(destination.read_text())["status"], "PASS")
            self.assertEqual(list(Path(directory).glob(".hbm-integrity-*")), [])

    def test_raced_output_name_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "raced.json"
            temporary = HBM._reserve_report(destination)
            destination.write_text("keep", encoding="ascii")
            try:
                with self.assertRaises(FileExistsError):
                    HBM._write_report(destination, temporary, b"{}\n")
                self.assertEqual(destination.read_text(encoding="ascii"), "keep")
            finally:
                temporary.unlink(missing_ok=True)

    def test_owner_probe_matches_uuid_and_excludes_current_pid(self):
        current = HBM.os.getpid()
        other = current + 100000
        completed = SimpleNamespace(
            returncode=0,
            stdout=(
                "GPU-test, %d\n" % current
                + "GPU-other, 777\n"
                + "GPU-test, %d\n" % other
                + "GPU-test, %d\n" % other
            ),
        )
        with (
            mock.patch.object(
                HBM,
                "nvidia_smi_power_sample",
                return_value={
                    "bdf": "0000:02:00.0",
                    "uuid": "GPU-test",
                    "power_limit_watts": 150.0,
                },
            ),
            mock.patch.object(HBM.subprocess, "run", return_value=completed),
        ):
            owners = HBM.nvidia_smi_compute_owners("0000:02:00.0")
        self.assertEqual(owners["other_compute_pids"], [other])
        self.assertEqual(owners["other_compute_process_count"], 1)

    def test_owner_probe_rejects_malformed_process_row(self):
        completed = SimpleNamespace(returncode=0, stdout="GPU-test, bad-pid\n")
        with (
            mock.patch.object(
                HBM,
                "nvidia_smi_power_sample",
                return_value={
                    "bdf": "0000:02:00.0",
                    "uuid": "GPU-test",
                    "power_limit_watts": 150.0,
                },
            ),
            mock.patch.object(HBM.subprocess, "run", return_value=completed),
        ):
            with self.assertRaises(HBM.HBMError):
                HBM.nvidia_smi_compute_owners("0000:02:00.0")

    def test_owner_probe_rejects_unavailable_or_mismatched_gpu_uuid(self):
        for uuid, bdf in (
            ("N/A", "0000:02:00.0"),
            ("", "0000:02:00.0"),
            ("GPU-test", "0000:03:00.0"),
        ):
            with self.subTest(uuid=uuid, bdf=bdf):
                with (
                    mock.patch.object(
                        HBM,
                        "nvidia_smi_power_sample",
                        return_value={
                            "bdf": bdf,
                            "uuid": uuid,
                            "power_limit_watts": 150.0,
                        },
                    ),
                    mock.patch.object(
                        HBM.subprocess,
                        "run",
                        side_effect=AssertionError("owner query must not run"),
                    ),
                ):
                    with self.assertRaises(HBM.HBMError):
                        HBM.nvidia_smi_compute_owners("0000:02:00.0")

    def test_busy_preflight_and_default_workload_refuse_before_cuda(self):
        for preflight in (True, False):
            with (
                self.subTest(preflight=preflight),
                tempfile.TemporaryDirectory() as directory,
            ):
                destination = Path(directory) / "blocked.json"
                command = [
                    "--bdf",
                    "0000:02:00.0",
                    "--bytes",
                    str(HBM.PAGE_BYTES),
                    "--output",
                    str(destination),
                ]
                if preflight:
                    command.append("--preflight-only")
                with (
                    mock.patch.object(
                        HBM, "read_ga100_pci_identity", side_effect=fake_pci_identity
                    ),
                    mock.patch.object(
                        HBM,
                        "nvidia_smi_compute_owners",
                        side_effect=lambda bdf: fake_owner_snapshot(bdf, (4321,)),
                    ),
                    mock.patch.object(
                        HBM,
                        "CudaDriver",
                        side_effect=AssertionError("CUDA must not be accessed"),
                    ),
                ):
                    status = HBM.main(command)
                self.assertEqual(status, 2)
                report = HBM.json.loads(destination.read_text())
                self.assertEqual(report["status"], "BLOCKED")
                self.assertFalse(report["gpu_workload_started"])
                self.assertEqual(report["owner_guard"]["other_compute_pids"], [4321])

    def test_clear_preflight_returns_non_workload_state(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "clear.json"
            with (
                mock.patch.object(
                    HBM, "read_ga100_pci_identity", side_effect=fake_pci_identity
                ),
                mock.patch.object(
                    HBM, "nvidia_smi_compute_owners", side_effect=fake_owner_snapshot
                ),
                mock.patch.object(
                    HBM,
                    "CudaDriver",
                    side_effect=AssertionError("CUDA must not be accessed"),
                ),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        str(HBM.PAGE_BYTES),
                        "--preflight-only",
                        "--output",
                        str(destination),
                    ]
                )
            self.assertEqual(status, 0)
            report = HBM.json.loads(destination.read_text())
            self.assertEqual(report["status"], "PREFLIGHT_CLEAR")
            self.assertFalse(report["gpu_workload_started"])

    def test_invalid_preflight_request_refuses_before_identity_or_owner_query(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "invalid.json"
            with (
                mock.patch.object(
                    HBM,
                    "read_ga100_pci_identity",
                    side_effect=AssertionError("identity must not be queried"),
                ),
                mock.patch.object(
                    HBM,
                    "nvidia_smi_compute_owners",
                    side_effect=AssertionError("owner must not be queried"),
                ),
                redirect_stderr(io.StringIO()),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        "-4096",
                        "--preflight-only",
                        "--output",
                        str(destination),
                    ]
                )
            self.assertEqual(status, 2)
            self.assertEqual(HBM.json.loads(destination.read_text())["status"], "ERROR")

    def test_shared_override_is_explicit_in_workload_report(self):
        class NoDevice:
            def close(self):
                pass

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "shared.json"
            with (
                mock.patch.object(
                    HBM, "read_ga100_pci_identity", side_effect=fake_pci_identity
                ),
                mock.patch.object(
                    HBM,
                    "nvidia_smi_compute_owners",
                    side_effect=lambda bdf: fake_owner_snapshot(bdf, (4321,)),
                ),
                mock.patch.object(HBM, "CudaDriver", return_value=NoDevice()),
                mock.patch.object(
                    HBM,
                    "run_integrity",
                    return_value={"schema": HBM.SCHEMA, "status": "PASS"},
                ),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        str(HBM.PAGE_BYTES),
                        "--allow-shared",
                        "--output",
                        str(destination),
                    ]
                )
            self.assertEqual(status, 0)
            report = HBM.json.loads(destination.read_text())
            self.assertTrue(report["shared_run_acknowledged"])
            self.assertEqual(report["owner_guard"]["other_compute_pids"], [4321])

    def test_postflight_new_owner_downgrades_unshared_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "raced-owner.json"
            snapshots = [
                fake_owner_snapshot("0000:02:00.0"),
                fake_owner_snapshot("0000:02:00.0", (4321,)),
            ]
            with (
                mock.patch.object(
                    HBM, "read_ga100_pci_identity", side_effect=fake_pci_identity
                ),
                mock.patch.object(
                    HBM, "nvidia_smi_compute_owners", side_effect=snapshots
                ) as owner_query,
                mock.patch.object(HBM, "CudaDriver", return_value=mock.Mock()),
                mock.patch.object(
                    HBM,
                    "run_integrity",
                    return_value={"schema": HBM.SCHEMA, "status": "PASS"},
                ),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        str(HBM.PAGE_BYTES),
                        "--output",
                        str(destination),
                    ]
                )
            report = HBM.json.loads(destination.read_text())
            self.assertEqual(status, 2)
            self.assertEqual(owner_query.call_count, 2)
            self.assertEqual(report["status"], "INCOMPLETE")
            self.assertEqual(
                report["owner_guard_postflight"]["other_compute_pids"], [4321]
            )
            self.assertFalse(report["shared_run_acknowledged"])

    def test_postflight_query_failure_downgrades_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "missing-postflight.json"
            with (
                mock.patch.object(
                    HBM, "read_ga100_pci_identity", side_effect=fake_pci_identity
                ),
                mock.patch.object(
                    HBM,
                    "nvidia_smi_compute_owners",
                    side_effect=[
                        fake_owner_snapshot("0000:02:00.0"),
                        HBM.HBMError("postflight telemetry missing"),
                    ],
                ),
                mock.patch.object(HBM, "CudaDriver", return_value=mock.Mock()),
                mock.patch.object(
                    HBM,
                    "run_integrity",
                    return_value={"schema": HBM.SCHEMA, "status": "PASS"},
                ),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        str(HBM.PAGE_BYTES),
                        "--output",
                        str(destination),
                    ]
                )
            report = HBM.json.loads(destination.read_text())
            self.assertEqual(status, 2)
            self.assertEqual(report["status"], "INCOMPLETE")
            self.assertEqual(
                report["owner_guard_postflight_error"], "postflight telemetry missing"
            )

    def test_postflight_uuid_change_downgrades_pass(self):
        after = fake_owner_snapshot("0000:02:00.0")
        after["uuid"] = "GPU-replaced"
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "changed-uuid.json"
            with (
                mock.patch.object(
                    HBM, "read_ga100_pci_identity", side_effect=fake_pci_identity
                ),
                mock.patch.object(
                    HBM,
                    "nvidia_smi_compute_owners",
                    side_effect=[fake_owner_snapshot("0000:02:00.0"), after],
                ),
                mock.patch.object(HBM, "CudaDriver", return_value=mock.Mock()),
                mock.patch.object(
                    HBM,
                    "run_integrity",
                    return_value={"schema": HBM.SCHEMA, "status": "PASS"},
                ),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        str(HBM.PAGE_BYTES),
                        "--output",
                        str(destination),
                    ]
                )
            report = HBM.json.loads(destination.read_text())
            self.assertEqual(status, 2)
            self.assertEqual(report["status"], "INCOMPLETE")
            self.assertIn("UUID changed", report["reason"])

    def test_explicit_shared_flag_records_late_owner_without_downgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "acknowledged-late-owner.json"
            with (
                mock.patch.object(
                    HBM, "read_ga100_pci_identity", side_effect=fake_pci_identity
                ),
                mock.patch.object(
                    HBM,
                    "nvidia_smi_compute_owners",
                    side_effect=[
                        fake_owner_snapshot("0000:02:00.0"),
                        fake_owner_snapshot("0000:02:00.0", (4321,)),
                    ],
                ),
                mock.patch.object(HBM, "CudaDriver", return_value=mock.Mock()),
                mock.patch.object(
                    HBM,
                    "run_integrity",
                    return_value={"schema": HBM.SCHEMA, "status": "PASS"},
                ),
            ):
                status = HBM.main(
                    [
                        "--bdf",
                        "0000:02:00.0",
                        "--bytes",
                        str(HBM.PAGE_BYTES),
                        "--allow-shared",
                        "--output",
                        str(destination),
                    ]
                )
            report = HBM.json.loads(destination.read_text())
            self.assertEqual(status, 0)
            self.assertEqual(report["status"], "PASS")
            self.assertTrue(report["shared_run_acknowledged"])
            self.assertEqual(
                report["owner_guard_postflight"]["other_compute_pids"], [4321]
            )


if __name__ == "__main__":
    unittest.main()
