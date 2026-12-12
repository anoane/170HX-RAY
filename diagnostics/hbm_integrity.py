#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""CUDA-driver HBM allocation and anti-alias test; no fuse or BAR access.

This test holds every requested allocation while writing all of them before
reading any back. A unique marker in each 4-KiB page detects cross-allocation
aliases that a fill/verify-one-buffer-at-a-time test would miss. It establishes
only a lower bound on tested, CUDA-allocatable bytes, not complete physical HBM
coverage, ECC correction, or the safety of a future unlock.
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.util
import datetime
import hashlib
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PAGE_BYTES = 4096
GIB = 1 << 30
MIB = 1 << 20
MAX_REQUESTED_BYTES = 96 * GIB
MAX_CHUNK_BYTES = 128 * MIB
MAX_OBSERVED_WATTS = 10000.0
SCHEMA = "170hx-xray-hbm-allocatable-integrity-v1"
PATTERNS = (
    "address",
    "address-inverse",
    "walking-ones",
    "walking-zeroes",
    "fixed-zero",
    "fixed-ones",
    "random",
)
INVERSE_TABLE = bytes(255 - value for value in range(256))
GA100_DEVICE_IDS = frozenset((0x2080, 0x20B5, 0x20C2))
BDF_RE = re.compile(
    r"^(?:([0-9a-fA-F]{4})|([0-9a-fA-F]{8})):([0-9a-fA-F]{2}):([0-1][0-9a-fA-F])\.([0-7])$"
)


class HBMError(RuntimeError):
    pass


def canonical_bdf(value):
    if not isinstance(value, str):
        raise HBMError("PCI BDF must be text")
    match = BDF_RE.fullmatch(value)
    if match is None:
        raise HBMError("PCI BDF must include domain, bus, device and function")
    domain = int(match.group(1) or match.group(2), 16)
    if domain > 0xFFFF:
        raise HBMError("PCI domain does not fit the canonical four-digit form")
    return "%04x:%02x:%02x.%d" % (
        domain,
        int(match.group(3), 16),
        int(match.group(4), 16),
        int(match.group(5)),
    )


def read_ga100_pci_identity(bdf):
    """Bind the HBM label to an exact GA100-family PCI endpoint in sysfs."""
    selected = canonical_bdf(bdf)
    directory = Path("/sys/bus/pci/devices") / selected
    try:
        vendor = int((directory / "vendor").read_text(encoding="ascii").strip(), 0)
        device = int((directory / "device").read_text(encoding="ascii").strip(), 0)
    except (OSError, UnicodeError, ValueError) as exc:
        raise HBMError("cannot verify GA100 PCI vendor/device in sysfs") from exc
    if vendor != 0x10DE or device not in GA100_DEVICE_IDS:
        raise HBMError("PCI endpoint is not a supported GA100 identity")
    return {
        "bdf": selected,
        "vendor_id": "0x%04x" % vendor,
        "device_id": "0x%04x" % device,
    }


def _positive_multiple(value, unit, label, maximum):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise HBMError("%s must be a positive integer" % label)
    if value > maximum or value % unit:
        raise HBMError(
            "%s must be a multiple of %d and at most %d"
            % (
                label,
                unit,
                maximum,
            )
        )
    return value


def _page_template(pattern):
    if pattern in ("walking-ones", "walking-zeroes"):
        result = bytearray(PAGE_BYTES)
        for lane in range(PAGE_BYTES // 8):
            word = 1 << (lane % 64)
            if pattern == "walking-zeroes":
                word ^= 0xFFFFFFFFFFFFFFFF
            struct.pack_into("<Q", result, lane * 8, word)
        return bytes(result)
    if pattern == "fixed-zero":
        return bytes(PAGE_BYTES)
    if pattern == "fixed-ones":
        return b"\xff" * PAGE_BYTES
    raise HBMError("unknown HBM pattern")


def make_chunk(pattern, global_page, size_bytes):
    _positive_multiple(size_bytes, PAGE_BYTES, "chunk size", MAX_CHUNK_BYTES)
    if (
        isinstance(global_page, bool)
        or not isinstance(global_page, int)
        or global_page < 0
        or global_page > 0xFFFFFFFFFFFFFFFF
    ):
        raise HBMError("global page index is invalid")
    pages = size_bytes // PAGE_BYTES
    if pattern in ("address", "address-inverse", "random"):
        # A C-backed XOF varies every interior byte across the absolute span.
        # Page-end markers still expose the exact global page on mismatch.
        tag = b"address" if pattern != "random" else b"random"
        seed = (
            b"170HX-XRAY HBM span v2/"
            + tag
            + struct.pack("<QQ", global_page, size_bytes)
        )
        payload = hashlib.shake_256(seed).digest(size_bytes)
        if pattern == "address-inverse":
            payload = payload.translate(INVERSE_TABLE)
        result = bytearray(payload)
    else:
        template = _page_template(pattern)
        result = bytearray(template * pages)
    salt = PATTERNS.index(pattern) + 1
    for local in range(pages):
        page = global_page + local
        marker = ((page + 1) * 0x9E3779B97F4A7C15 ^ salt) & 0xFFFFFFFFFFFFFFFF
        offset = local * PAGE_BYTES
        struct.pack_into("<Q", result, offset, marker)
        struct.pack_into(
            "<Q", result, offset + PAGE_BYTES - 8, marker ^ 0xFFFFFFFFFFFFFFFF
        )
    return result


class CudaDriver:
    """Small CUDA Driver API adapter, selected by exact PCI BDF."""

    def __init__(self):
        name = ctypes.util.find_library("cuda") or "libcuda.so.1"
        try:
            self.lib = ctypes.CDLL(name)
        except OSError as exc:
            raise HBMError("CUDA driver library is unavailable") from exc
        self._bind("cuInit", [ctypes.c_uint])
        self._bind("cuDeviceGetCount", [ctypes.POINTER(ctypes.c_int)])
        self._bind("cuDeviceGet", [ctypes.POINTER(ctypes.c_int), ctypes.c_int])
        self._bind("cuDeviceGetPCIBusId", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int])
        self._bind(
            "cuDeviceTotalMem_v2", [ctypes.POINTER(ctypes.c_size_t), ctypes.c_int]
        )
        self._bind(
            "cuDevicePrimaryCtxRetain", [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int]
        )
        self._bind("cuDevicePrimaryCtxRelease", [ctypes.c_int])
        self._bind("cuCtxSetCurrent", [ctypes.c_void_p])
        self._bind(
            "cuMemGetInfo_v2",
            [ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)],
        )
        self._bind("cuMemAlloc_v2", [ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t])
        self._bind("cuMemFree_v2", [ctypes.c_uint64])
        self._bind(
            "cuMemcpyHtoD_v2", [ctypes.c_uint64, ctypes.c_void_p, ctypes.c_size_t]
        )
        self._bind(
            "cuMemcpyDtoH_v2", [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_size_t]
        )
        self.device = None
        self.context = None
        self.bdf = None

    def _bind(self, name, arguments):
        try:
            function = getattr(self.lib, name)
        except AttributeError as exc:
            raise HBMError("CUDA driver API %s is unavailable" % name) from exc
        function.argtypes = arguments
        function.restype = ctypes.c_int

    def _call(self, name, *arguments):
        code = getattr(self.lib, name)(*arguments)
        if code:
            raise HBMError("CUDA driver %s failed with code %d" % (name, code))

    def _device_bdf(self, device):
        value = ctypes.create_string_buffer(64)
        self._call("cuDeviceGetPCIBusId", value, len(value), device)
        return canonical_bdf(value.value.decode("ascii", errors="strict"))

    def select(self, bdf):
        selected = canonical_bdf(bdf)
        self._call("cuInit", 0)
        count = ctypes.c_int()
        self._call("cuDeviceGetCount", ctypes.byref(count))
        matches = []
        for ordinal in range(count.value):
            device = ctypes.c_int()
            self._call("cuDeviceGet", ctypes.byref(device), ordinal)
            if self._device_bdf(device.value) == selected:
                matches.append(device.value)
        if len(matches) != 1:
            raise HBMError("exact PCI BDF selects %d CUDA devices" % len(matches))
        self.device = matches[0]
        self.bdf = selected
        context = ctypes.c_void_p()
        self._call("cuDevicePrimaryCtxRetain", ctypes.byref(context), self.device)
        self.context = context
        self._call("cuCtxSetCurrent", context)
        total = ctypes.c_size_t()
        self._call("cuDeviceTotalMem_v2", ctypes.byref(total), self.device)
        return total.value

    def identity(self):
        return self._device_bdf(self.device)

    def mem_info(self):
        free = ctypes.c_size_t()
        total = ctypes.c_size_t()
        self._call("cuMemGetInfo_v2", ctypes.byref(free), ctypes.byref(total))
        return free.value, total.value

    def alloc(self, size):
        pointer = ctypes.c_uint64()
        self._call("cuMemAlloc_v2", ctypes.byref(pointer), size)
        if not pointer.value:
            raise HBMError("CUDA returned a null allocation pointer")
        return pointer.value

    def upload(self, pointer, data):
        # make_chunk returns a writable bytearray; avoid another full chunk
        # copy in that path. Also accept immutable buffers for direct callers.
        array = ctypes.c_char * len(data)
        try:
            buffer = array.from_buffer(data)
        except TypeError:
            buffer = array.from_buffer_copy(data)
        self._call("cuMemcpyHtoD_v2", pointer, buffer, len(data))

    def download(self, pointer, size):
        data = bytearray(size)
        buffer = (ctypes.c_char * size).from_buffer(data)
        self._call("cuMemcpyDtoH_v2", buffer, pointer, size)
        return data

    def free(self, pointer):
        self._call("cuMemFree_v2", pointer)

    def close(self):
        if self.context is not None:
            self.context = None
            try:
                self._call("cuCtxSetCurrent", ctypes.c_void_p())
            finally:
                self._call("cuDevicePrimaryCtxRelease", self.device)


def _first_mismatch(expected, actual):
    if len(expected) != len(actual):
        return 0
    for start in range(0, len(expected), MIB):
        end = min(start + MIB, len(expected))
        if expected[start:end] != actual[start:end]:
            for index in range(start, end):
                if expected[index] != actual[index]:
                    return index
    return None


def nvidia_smi_power_sample(bdf):
    """Observe an exact PCI device; never change its power limit."""
    command = [
        "nvidia-smi",
        "--query-gpu=pci.bus_id,uuid,power.draw,power.limit",
        "--format=csv,noheader,nounits",
    ]
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env=dict(os.environ, LC_ALL="C"),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HBMError("nvidia-smi power query unavailable: %s" % exc) from exc
    if completed.returncode:
        raise HBMError("nvidia-smi power query exited %d" % completed.returncode)
    matches = []
    for line in completed.stdout.splitlines():
        columns = [column.strip() for column in line.split(",")]
        if len(columns) != 4:
            continue
        try:
            line_bdf = canonical_bdf(columns[0])
        except HBMError:
            continue
        if line_bdf == bdf:
            matches.append(columns)
    if len(matches) != 1:
        raise HBMError("nvidia-smi power query did not identify exactly one PCI device")
    _pci, uuid, draw_text, limit_text = matches[0]
    values = []
    for label, raw in (("draw", draw_text), ("limit", limit_text)):
        try:
            value = float(raw)
        except ValueError as exc:
            raise HBMError("nvidia-smi %s is unavailable" % label) from exc
        if not math.isfinite(value) or not 0 <= value <= MAX_OBSERVED_WATTS:
            raise HBMError("nvidia-smi %s is invalid" % label)
        values.append(value)
    return {
        "bdf": bdf,
        "uuid": uuid,
        "power_draw_watts": values[0],
        "power_limit_watts": values[1],
    }


def nvidia_smi_compute_owners(bdf):
    """Find other compute PIDs on the exact UUID before any CUDA context."""
    sample = nvidia_smi_power_sample(bdf)
    if (
        not isinstance(sample, dict)
        or sample.get("bdf") != bdf
        or not isinstance(sample.get("uuid"), str)
        or sample["uuid"].strip().lower() in ("", "n/a")
    ):
        raise HBMError("nvidia-smi owner query has no exact GPU UUID")
    command = [
        "nvidia-smi",
        "--query-compute-apps=gpu_uuid,pid",
        "--format=csv,noheader,nounits",
    ]
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            env=dict(os.environ, LC_ALL="C"),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HBMError("nvidia-smi compute-owner query unavailable: %s" % exc) from exc
    if completed.returncode:
        raise HBMError(
            "nvidia-smi compute-owner query exited %d" % completed.returncode
        )
    other_pids = set()
    for line in completed.stdout.splitlines():
        if not line.strip():
            continue
        columns = [column.strip() for column in line.split(",")]
        if len(columns) != 2 or not columns[0] or not columns[1].isdigit():
            raise HBMError("nvidia-smi compute-owner row is malformed")
        if columns[0] == sample["uuid"]:
            pid = int(columns[1], 10)
            if pid <= 0:
                raise HBMError("nvidia-smi compute-owner PID is invalid")
            if pid != os.getpid():
                other_pids.add(pid)
    return {
        "bdf": bdf,
        "uuid": sample["uuid"],
        "other_compute_pids": sorted(other_pids),
        "other_compute_process_count": len(other_pids),
        "preflight_power_limit_watts": sample["power_limit_watts"],
        "observed_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="microseconds"
        ),
        "scope": "single-compute-apps-query; graphics and later owners not excluded",
    }


def _power_envelope(samples, errors):
    if not samples:
        return {
            "status": "unavailable" if errors else "not_requested",
            "sample_count": 0,
            "errors": errors,
            "draw_watts": None,
            "limit_watts": None,
        }
    result = {
        "status": "sampled" if not errors else "partial",
        "sample_count": len(samples),
        "errors": errors,
        "uuid": samples[0]["uuid"],
    }
    for source, target in (
        ("power_draw_watts", "draw_watts"),
        ("power_limit_watts", "limit_watts"),
    ):
        values = [sample[source] for sample in samples]
        result[target] = {
            "min": min(values),
            "max": max(values),
            "average": sum(values) / len(values),
        }
    return result


def validate_request(
    bdf, requested_bytes, chunk_bytes, reserve_bytes, patterns, retention_seconds
):
    selected = canonical_bdf(bdf)
    _positive_multiple(
        requested_bytes, PAGE_BYTES, "requested bytes", MAX_REQUESTED_BYTES
    )
    _positive_multiple(chunk_bytes, PAGE_BYTES, "chunk bytes", MAX_CHUNK_BYTES)
    if (
        isinstance(reserve_bytes, bool)
        or not isinstance(reserve_bytes, int)
        or reserve_bytes < 0
    ):
        raise HBMError("reserve bytes must be nonnegative")
    if (
        not isinstance(retention_seconds, (int, float))
        or isinstance(retention_seconds, bool)
        or not 0 <= retention_seconds <= 3600
    ):
        raise HBMError("retention seconds must be in [0, 3600]")
    if (
        not isinstance(patterns, (tuple, list))
        or not patterns
        or any(not isinstance(p, str) or p not in PATTERNS for p in patterns)
        or len(set(patterns)) != len(patterns)
    ):
        raise HBMError("patterns must be a nonempty distinct subset of the fixed suite")
    return selected


def run_integrity(
    driver,
    bdf,
    requested_bytes,
    chunk_bytes,
    reserve_bytes,
    patterns=PATTERNS,
    retention_seconds=1.0,
    sleeper=time.sleep,
    power_sampler=None,
    identity_reader=read_ga100_pci_identity,
):
    """Return a bounded result; driver may be a fake for offline tests."""
    selected = validate_request(
        bdf,
        requested_bytes,
        chunk_bytes,
        reserve_bytes,
        patterns,
        retention_seconds,
    )
    initial_identity = identity_reader(selected)
    if (
        not isinstance(initial_identity, dict)
        or initial_identity.get("bdf") != selected
        or initial_identity.get("vendor_id") != "0x10de"
        or initial_identity.get("device_id")
        not in {
            "0x2080",
            "0x20b5",
            "0x20c2",
        }
    ):
        raise HBMError("GA100 PCI identity reader returned an invalid result")
    power_samples: list[dict[str, object]] = []
    power_errors: list[str] = []

    def observe_power():
        if power_sampler is None:
            return
        try:
            sample = power_sampler(selected)
            if not isinstance(sample, dict) or sample.get("bdf") != selected:
                raise HBMError(
                    "power sample identity does not match the selected device"
                )
            if not isinstance(sample.get("uuid"), str) or not sample["uuid"]:
                raise HBMError("power sample has no UUID")
            for name in ("power_draw_watts", "power_limit_watts"):
                value = sample.get(name)
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise HBMError("power sample has no numeric %s" % name)
                if not math.isfinite(value) or not 0 <= value <= MAX_OBSERVED_WATTS:
                    raise HBMError("power sample has invalid %s" % name)
            if power_samples and sample["uuid"] != power_samples[0]["uuid"]:
                raise HBMError("power sample UUID changed")
            power_samples.append(sample)
        except HBMError as exc:
            if len(power_errors) < 8:
                power_errors.append(str(exc))

    total = driver.select(selected)
    free_before, context_total = driver.mem_info()
    report = {
        "schema": SCHEMA,
        "bdf": selected,
        "pci_identity": initial_identity,
        "driver_total_bytes": total,
        "context_total_bytes": context_total,
        "free_before_bytes": free_before,
        "requested_bytes": requested_bytes,
        "reserve_bytes": reserve_bytes,
        "chunk_bytes": chunk_bytes,
        "allocated_bytes": 0,
        "pattern_verified_cuda_bytes": 0,
        "tested_unique_cuda_bytes_lower_bound": 0,
        "patterns_requested": list(patterns),
        "patterns_completed": [],
        "retention_seconds": retention_seconds,
        "mismatches": [],
        "status": "BLOCKED",
        "reason": "preflight pending",
        "physical_hbm_map_proven": False,
        "ecc_correction_proven": False,
        "execution_authorized": False,
        "power_observation": _power_envelope(power_samples, power_errors),
    }
    observe_power()
    report["power_observation"] = _power_envelope(power_samples, power_errors)
    if free_before < requested_bytes + reserve_bytes:
        report["reason"] = (
            "insufficient CUDA free memory for requested span and reserve"
        )
        return report
    if requested_bytes > total or requested_bytes > context_total:
        report["reason"] = "requested span exceeds CUDA-reported device capacity"
        return report
    allocations: list[tuple[int, int, int]] = []
    try:
        remaining = requested_bytes
        offset = 0
        try:
            while remaining:
                size = min(chunk_bytes, remaining)
                pointer = driver.alloc(size)
                if pointer in {item[0] for item in allocations}:
                    raise HBMError("CUDA returned a duplicate allocation pointer")
                allocations.append((pointer, size, offset))
                report["allocated_bytes"] += size
                remaining -= size
                offset += size
        except HBMError as exc:
            report["status"] = "INCOMPLETE"
            report["reason"] = "allocation failed: %s" % exc
            return report
        for pattern in patterns:
            for pointer, size, offset in allocations:
                expected = make_chunk(pattern, offset // PAGE_BYTES, size)
                driver.upload(pointer, expected)
            observe_power()
            if pattern == patterns[0] and retention_seconds:
                sleeper(retention_seconds)
            mismatched_chunks = 0
            for pointer, size, offset in allocations:
                expected = make_chunk(pattern, offset // PAGE_BYTES, size)
                actual = driver.download(pointer, size)
                mismatch = _first_mismatch(expected, actual)
                if mismatch is not None:
                    mismatched_chunks += 1
                    if len(report["mismatches"]) < 16:
                        report["mismatches"].append(
                            {
                                "pattern": pattern,
                                "global_byte_offset": offset + mismatch,
                                "expected_byte": expected[mismatch],
                                "actual_byte": actual[mismatch]
                                if mismatch < len(actual)
                                else None,
                            }
                        )
            report["patterns_completed"].append(
                {
                    "pattern": pattern,
                    "bytes_verified": requested_bytes,
                    "mismatched_chunks": mismatched_chunks,
                }
            )
            observe_power()
            report["power_observation"] = _power_envelope(power_samples, power_errors)
            if driver.identity() != selected:
                report["status"] = "ERROR"
                report["reason"] = "CUDA device identity changed during the test"
                return report
            if identity_reader(selected) != initial_identity:
                report["status"] = "ERROR"
                report["reason"] = "GA100 PCI identity changed during the test"
                return report
            if mismatched_chunks:
                report["status"] = "FAIL"
                report["reason"] = "readback differed after all allocations were filled"
                return report
        report["pattern_verified_cuda_bytes"] = requested_bytes
        if set(patterns) != set(PATTERNS) or retention_seconds < 1:
            report["status"] = "INCOMPLETE"
            report["reason"] = (
                "selected patterns or retention are less than the full suite"
            )
        else:
            report["tested_unique_cuda_bytes_lower_bound"] = requested_bytes
            report["status"] = "PASS"
            report["reason"] = "requested CUDA-allocatable span passed every pattern"
        return report
    except HBMError as exc:
        report["status"] = "ERROR"
        report["reason"] = str(exc)
        return report
    except MemoryError:
        report["status"] = "ERROR"
        report["reason"] = "host memory allocation failed during HBM test"
        return report
    finally:
        cleanup_errors = []
        for pointer, _size, _offset in reversed(allocations):
            try:
                driver.free(pointer)
            except HBMError as exc:
                cleanup_errors.append(str(exc))
        if cleanup_errors:
            report["status"] = "ERROR"
            report["reason"] = "allocation cleanup failed: %s" % "; ".join(
                cleanup_errors
            )


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--bdf", required=True, help="exact full PCI BDF")
    result.add_argument(
        "--bytes",
        type=int,
        required=True,
        help="CUDA-allocatable span to hold and test, in bytes",
    )
    result.add_argument("--chunk-mib", type=int, default=64)
    result.add_argument("--reserve-mib", type=int, default=1024)
    result.add_argument("--retention-seconds", type=float, default=1.0)
    result.add_argument("--pattern", action="append", choices=PATTERNS)
    result.add_argument(
        "--preflight-only",
        action="store_true",
        help="check PCI identity and other compute PIDs without a CUDA context",
    )
    result.add_argument(
        "--allow-shared",
        action="store_true",
        help="explicitly allow a workload while another compute PID is present",
    )
    result.add_argument(
        "--output", required=True, help="new JSON report path; '-' writes stdout"
    )
    return result


def _reserve_report(path):
    if os.path.lexists(str(path)):
        raise HBMError("output already exists")
    with tempfile.NamedTemporaryFile(
        mode="wb",
        dir=str(path.parent),
        prefix=".hbm-integrity-",
        suffix=".tmp",
        delete=False,
    ) as stream:
        temporary = Path(stream.name)
        stream.write(
            (
                json.dumps(
                    {
                        "schema": SCHEMA,
                        "status": "INCOMPLETE",
                        "reason": "report did not finish",
                    },
                    sort_keys=True,
                )
                + "\n"
            ).encode("ascii")
        )
        stream.flush()
        os.fsync(stream.fileno())
    return temporary


def _write_report(path, temporary, raw):
    with temporary.open("r+b") as stream:
        stream.seek(0)
        stream.truncate()
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    # Hard-link publication is atomic and refuses a destination created during
    # the test. os.replace would overwrite that new path.
    os.link(str(temporary), str(path))
    temporary.unlink()


def _publish_result(output, temporary, report):
    raw = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode(
        "ascii"
    )
    if output is None:
        sys.stdout.buffer.write(raw)
    else:
        _write_report(output, temporary, raw)


def main(argv=None):
    arguments = parser().parse_args(argv)
    driver = None
    output = None if arguments.output == "-" else Path(arguments.output)
    temporary = None
    if output is not None:
        try:
            temporary = _reserve_report(output)
        except (HBMError, OSError) as exc:
            print("error: cannot create new report: %s" % exc, file=sys.stderr)
            return 2
    try:
        patterns = tuple(arguments.pattern or PATTERNS)
        selected = validate_request(
            arguments.bdf,
            arguments.bytes,
            arguments.chunk_mib * MIB,
            arguments.reserve_mib * MIB,
            patterns,
            arguments.retention_seconds,
        )
        pci_identity = read_ga100_pci_identity(selected)
        owners = nvidia_smi_compute_owners(selected)
        busy = bool(owners["other_compute_process_count"])
        if arguments.preflight_only or (busy and not arguments.allow_shared):
            status = "BLOCKED" if busy else "PREFLIGHT_CLEAR"
            report = {
                "schema": SCHEMA,
                "status": status,
                "reason": (
                    "other compute process active on selected GPU"
                    if busy
                    else "no other compute PID seen in one preflight query"
                ),
                "bdf": selected,
                "pci_identity": pci_identity,
                "requested_bytes": arguments.bytes,
                "owner_guard": owners,
                "gpu_workload_started": False,
                "physical_hbm_map_proven": False,
                "ecc_correction_proven": False,
                "execution_authorized": False,
            }
            _publish_result(output, temporary, report)
            temporary = None
            return 0 if status == "PREFLIGHT_CLEAR" else 2
        driver = CudaDriver()
        report = run_integrity(
            driver,
            selected,
            arguments.bytes,
            arguments.chunk_mib * MIB,
            arguments.reserve_mib * MIB,
            patterns=patterns,
            retention_seconds=arguments.retention_seconds,
            power_sampler=nvidia_smi_power_sample,
        )
        report["owner_guard"] = owners
        report["shared_run_acknowledged"] = bool(arguments.allow_shared)
        try:
            driver.close()
        except HBMError as exc:
            report["status"] = "ERROR"
            report["reason"] = "CUDA context release failed: %s" % exc
        driver = None
        try:
            after = nvidia_smi_compute_owners(selected)
            report["owner_guard_postflight"] = after
            if report["status"] == "PASS" and after["uuid"] != owners["uuid"]:
                report["status"] = "INCOMPLETE"
                report["reason"] = "GPU UUID changed between owner queries"
            elif (
                report["status"] == "PASS"
                and after["other_compute_process_count"]
                and not arguments.allow_shared
            ):
                report["status"] = "INCOMPLETE"
                report["reason"] = (
                    "another compute process was present at postflight; "
                    "uncontended execution is unproven"
                )
        except HBMError as exc:
            report["owner_guard_postflight_error"] = str(exc)
            if report["status"] == "PASS":
                report["status"] = "INCOMPLETE"
                report["reason"] = "postflight compute-owner query failed"
        _publish_result(output, temporary, report)
        temporary = None
        return 0 if report["status"] == "PASS" else 2
    except (HBMError, OSError, MemoryError) as exc:
        reason = (
            "host memory allocation failed"
            if isinstance(exc, MemoryError)
            else str(exc)
        )
        if output is not None and temporary is not None:
            try:
                raw = (
                    json.dumps(
                        {
                            "schema": SCHEMA,
                            "status": "ERROR",
                            "bdf": arguments.bdf,
                            "reason": reason,
                        },
                        sort_keys=True,
                    )
                    + "\n"
                ).encode("ascii")
                _write_report(output, temporary, raw)
                temporary = None
            except OSError:
                pass
        print("error: %s" % reason, file=sys.stderr)
        return 2
    finally:
        if driver is not None:
            try:
                driver.close()
            except HBMError as exc:
                print("CUDA context release failed: %s" % exc, file=sys.stderr)
        if temporary is not None:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
