#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Optional, isolated CUDA stress diagnostic inspired by Console 2.1.

This command does not change clocks, power limits, firmware, InfoROM or fuses.
It requires a headless, idle, exact-card NVIDIA driver session.  The caller
sets a power limit beforehand; the command verifies and continuously samples
that limit.  A missing sensor or a lost worker fails closed.

The CUDA worker is separately compiled from xray_stress_optional.cu.  Passing
its tests is evidence for only the allocated bytes and operation class tested.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import math
import os
import queue
import re
import shutil
import signal
import stat
import subprocess  # nosec B404
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

SCHEMA = "170hx-xray-optional-stress-v1"
SOURCE = Path(__file__).with_suffix(".cu")
LIVE_HOST_LOCK = Path("/run/lock/170hx-xray-live.lock")
BDF_RE = re.compile(r"^(?:[0-9a-fA-F]{4}|[0-9a-fA-F]{8}):[0-9a-fA-F]{2}:[0-9a-fA-F]{2}\.[0-7]$")
UUID_RE = re.compile(r"^GPU-[0-9a-fA-F-]{36}$")
MODES = ("memory", "fp64", "both")
MAX_EVENT_LINE_BYTES = 64 << 10
MAX_EVENT_COUNT = 20000
MAX_STDOUT_BYTES = 8 << 20
MAX_STDERR_BYTES = 8 << 10
MAX_STDERR_TOTAL_BYTES = 64 << 10


class StressError(Exception):
    """The diagnostic cannot produce qualified evidence."""


@contextlib.contextmanager
def host_lock(path: Path):
    """Cooperate with XRAY's nonblocking, same-host live transaction lock."""
    if path.is_symlink():
        raise StressError("XRAY host lock must not be a symlink")
    try:
        fd = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except OSError as error:
        raise StressError(f"XRAY host lock could not be opened: {error}") from error
    held = False
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or
                stat.S_IMODE(info.st_mode) & 0o077):
            raise StressError("XRAY host lock ownership or mode is unsafe")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise StressError("another XRAY live transaction owns the host") from error
        held = True
        yield
    finally:
        if held:
            fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_text(argv: list[str], timeout: float = 10.0) -> str:
    # Exact argument vectors are used; the shell is never invoked.
    try:
        process = subprocess.Popen(argv, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, bufsize=0)  # nosec B603
    except (OSError, subprocess.SubprocessError) as error:
        raise StressError(f"command failed: {argv[0]}: {error}") from error
    expired = threading.Event()

    def stop() -> None:
        if process.poll() is None:
            expired.set()
            process.kill()

    timer = threading.Timer(timeout, stop)
    timer.start()
    chunks: list[bytes] = []
    total = 0
    try:
        if process.stdout is None:
            raise StressError("command output pipe is missing")
        while True:
            chunk = process.stdout.read(4096)
            if not chunk:
                break
            total += len(chunk)
            if total > (1 << 20):
                process.kill()
                raise StressError(f"command output exceeds 1 MiB: {argv[0]}")
            chunks.append(chunk)
        code = process.wait(timeout=5)
    finally:
        timer.cancel()
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)
        if process.stdout is not None:
            process.stdout.close()
    output = b"".join(chunks).decode(errors="replace").strip()
    if expired.is_set() or code:
        raise StressError(f"command failed: {argv[0]}: {output[-300:]}")
    return output


def csv_row(text: str, width: int) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) != 1:
        raise StressError(f"expected one NVIDIA query row, received {len(lines)}")
    fields = [part.strip() for part in lines[0].split(",")]
    if len(fields) != width:
        raise StressError(f"expected {width} NVIDIA query fields, received {len(fields)}")
    return fields


def finite_value(raw: str, name: str, *, optional: bool = False) -> float | None:
    if raw in ("", "N/A", "[N/A]"):
        if optional:
            return None
        raise StressError(f"{name} is unavailable")
    try:
        value = float(raw)
    except ValueError as error:
        raise StressError(f"{name} is not numeric: {raw!r}") from error
    if not math.isfinite(value) or value < 0:
        raise StressError(f"{name} is not finite and nonnegative")
    return value


def canonical_bdf(value: str) -> str:
    if not BDF_RE.fullmatch(value):
        raise StressError("PCI BDF is invalid")
    domain, rest = value.lower().split(":", 1)
    number = int(domain, 16)
    return f"{number:04x}:{rest}" if number <= 0xffff else f"{number:08x}:{rest}"


def parse_identity(text: str) -> dict[str, Any]:
    uuid, bdf, name, display, util, limit = csv_row(text, 6)
    if not UUID_RE.fullmatch(uuid) or not BDF_RE.fullmatch(bdf):
        raise StressError("GPU UUID or PCI BDF is invalid")
    return {"uuid": uuid, "bdf": canonical_bdf(bdf), "name": name,
            "display_active": display, "utilization_gpu_percent":
            finite_value(util, "GPU utilization"),
            "power_limit_watts": finite_value(limit, "power limit")}


def parse_sample(text: str) -> dict[str, Any]:
    raw = csv_row(text, 8)
    uuid, bdf = raw[:2]
    if not UUID_RE.fullmatch(uuid) or not BDF_RE.fullmatch(bdf):
        raise StressError("sample card identity is invalid")
    names = ("power_draw_watts", "power_limit_watts", "gpu_temperature_c",
             "memory_temperature_c", "sm_clock_mhz", "memory_clock_mhz")
    sample: dict[str, Any] = {name: finite_value(value, name, optional=name in (
        "memory_temperature_c", "sm_clock_mhz", "memory_clock_mhz"))
              for name, value in zip(names, raw[2:])}
    sample["uuid"], sample["bdf"] = uuid, canonical_bdf(bdf)
    if sample["memory_temperature_c"] is None:
        raise StressError("memory temperature is unavailable; HBM stress is unmonitored")
    return sample


def power_matches(observed: float | None, requested: float) -> bool:
    return observed is not None and abs(observed - requested) <= 0.5


def validate_preflight(identity: dict[str, Any], *, bdf: str, uuid: str,
                       requested_limit: float, compute_apps: str) -> None:
    if identity["bdf"] != canonical_bdf(bdf) or identity["uuid"].lower() != uuid.lower():
        raise StressError("the BDF and UUID do not identify the same exact card")
    if identity["display_active"].lower() != "disabled":
        raise StressError("display is active or cannot be proved inactive")
    if identity["utilization_gpu_percent"] > 1:
        raise StressError("GPU utilization is above the idle threshold")
    if not power_matches(identity["power_limit_watts"], requested_limit):
        raise StressError("the observed power limit differs from the requested limit")
    validate_apps(compute_apps, uuid, allowed_pid=None)


def validate_apps(text: str, uuid: str, allowed_pid: int | None) -> None:
    for line in text.splitlines():
        if not line.strip():
            continue
        fields = [part.strip() for part in line.split(",")]
        if len(fields) != 2 or not UUID_RE.fullmatch(fields[0]) or not fields[1].isdigit():
            raise StressError("compute-process query returned an unrecognized row")
        if fields[0].lower() == uuid.lower() and int(fields[1]) != allowed_pid:
            raise StressError("another compute process is using the selected card")


def parse_ecc(text: str) -> dict[str, int | None]:
    values = csv_row(text, 2)
    out: dict[str, int | None] = {}
    for key, raw in zip(("corrected", "uncorrected"), values):
        if raw in ("", "N/A", "[N/A]"):
            out[key] = None
            continue
        if not raw.isdigit():
            raise StressError(f"ECC {key} counter is invalid")
        out[key] = int(raw)
    return out


def ecc_delta(before: dict[str, int | None], after: dict[str, int | None]) -> dict[str, int | None]:
    result: dict[str, int | None] = {}
    for key in ("corrected", "uncorrected"):
        a, b = before[key], after[key]
        if a is None or b is None:
            result[key] = None
        elif b < a:
            raise StressError(f"ECC {key} counter decreased during the test")
        else:
            result[key] = b - a
    return result


def summarize(samples: list[dict[str, Any]]) -> dict[str, Any]:
    if len(samples) < 2:
        raise StressError("fewer than two in-window sensor samples")
    result: dict[str, Any] = {"sample_count": len(samples), "samples": samples}
    for key in ("power_draw_watts", "power_limit_watts", "gpu_temperature_c",
                "memory_temperature_c", "sm_clock_mhz", "memory_clock_mhz"):
        values = [entry[key] for entry in samples if entry.get(key) is not None]
        result[key] = ({"min": min(values), "max": max(values),
                        "avg": sum(values) / len(values)} if values else None)
    return result


def ensure_worker(args: argparse.Namespace, work: Path) -> tuple[Path, dict[str, str]]:
    if args.worker:
        worker = Path(args.worker).resolve()
        if not worker.is_file() or not os.access(worker, os.X_OK):
            raise StressError("the supplied CUDA worker is not executable")
        actual = sha256_file(worker)
        if actual.lower() != args.worker_sha256.lower():
            raise StressError("the supplied CUDA worker SHA-256 does not match")
        return worker, {"build": "prebuilt", "worker_sha256": actual,
                        "source_sha256": sha256_file(SOURCE)}
    nvcc = next((found for name in (args.nvcc, "nvcc", "/usr/local/cuda/bin/nvcc",
                                    "/usr/local/cuda-13.5/bin/nvcc")
                 if name for found in (shutil.which(name),) if found), None)
    if nvcc is None:
        raise StressError("nvcc is unavailable; provide a reviewed --worker and --worker-sha256")
    worker = work / "xray_stress_optional"
    command = [nvcc, "-O2", "-std=c++14", "-gencode",
               "arch=compute_80,code=sm_80", str(SOURCE), "-o", str(worker)]
    run_text(command, timeout=180)
    if not worker.is_file() or not os.access(worker, os.X_OK):
        raise StressError("nvcc did not produce an executable worker")
    return worker, {"build": "local-nvcc", "worker_sha256": sha256_file(worker),
                    "source_sha256": sha256_file(SOURCE),
                    "nvcc_sha256": sha256_file(Path(nvcc).resolve())}


def identity_query(smi: str, uuid: str) -> list[str]:
    return [smi, "-i", uuid,
            "--query-gpu=uuid,pci.bus_id,name,display_active,utilization.gpu,power.limit",
            "--format=csv,noheader,nounits"]


def sample_query(smi: str, uuid: str) -> list[str]:
    return [smi, "-i", uuid,
            "--query-gpu=uuid,pci.bus_id,power.draw,power.limit,temperature.gpu,temperature.memory,clocks.sm,clocks.mem",
            "--format=csv,noheader,nounits"]


def compute_apps_query(smi: str) -> list[str]:
    return [smi, "--query-compute-apps=gpu_uuid,pid", "--format=csv,noheader"]


def ecc_query(smi: str, uuid: str) -> list[str]:
    return [smi, "-i", uuid,
            "--query-gpu=ecc.errors.corrected.volatile.total,ecc.errors.uncorrected.volatile.total",
            "--format=csv,noheader,nounits"]


def qualify_result(events: list[dict[str, Any]], modes: list[str],
                   required_seconds: int) -> dict[str, Any]:
    """Require the entire worker event grammar, not just a plausible summary."""
    position = 1  # exactly one identity event is checked by execute()
    results: dict[str, Any] = {}
    for mode in modes:
        if position >= len(events) or events[position].get("kind") != "started" or (
                events[position].get("mode") != mode):
            raise StressError("CUDA worker is missing an ordered started event")
        position += 1
        last_pass = 0
        while position < len(events) and events[position].get("kind") == "pass":
            event = events[position]
            number = event.get("pass")
            if event.get("mode") != mode or type(number) is not int or number <= last_pass:
                raise StressError("CUDA worker pass events are not ordered")
            last_pass = number
            position += 1
        if last_pass < 1 or position >= len(events):
            raise StressError("CUDA worker is missing a completed pass")
        event = events[position]
        position += 1
        if event.get("kind") != "summary" or event.get("mode") != mode:
            raise StressError("CUDA worker did not complete each requested mode in order")
        passes, tested, errors, seconds = (
            event.get("passes"), event.get("tested_bytes"), event.get("errors"),
            event.get("seconds"))
        if (type(passes) is not int or passes < last_pass or
                type(tested) is not int or tested <= 0 or
                type(errors) is not int or errors != 0):
            raise StressError("CUDA worker results are invalid or contain errors")
        if (not isinstance(seconds, (float, int)) or isinstance(seconds, bool) or
                not math.isfinite(seconds) or
                seconds < required_seconds - 0.5):
            raise StressError("CUDA worker did not run for the requested duration")
        results[mode] = event
    if position != len(events):
        raise StressError("CUDA worker emitted extra or out-of-order events")
    return results


def execute(args: argparse.Namespace, *, run: Callable[..., str] = run_text,
            clock: Callable[[], float] = time.monotonic) -> dict[str, Any]:
    if not BDF_RE.fullmatch(args.bdf) or not UUID_RE.fullmatch(args.uuid):
        raise StressError("--bdf and --uuid must be exact GA100 identities")
    if not math.isfinite(args.power_limit_watts) or args.power_limit_watts <= 0:
        raise StressError("--power-limit-watts must be finite and positive")
    if args.minutes not in (1, 5, 30, 120):
        raise StressError("--minutes must be 1, 5, 30 or 120")
    max_gib: float | None = args.max_gib
    if max_gib is not None and (not math.isfinite(max_gib) or
                                not 1 <= max_gib <= 96):
        raise StressError("--max-gib must be between 1 and 96")
    for name in ("max_core_c", "max_memory_c"):
        value = getattr(args, name)
        if not math.isfinite(value) or not 1 <= value <= 110:
            raise StressError(f"--{name.replace('_', '-')} must be finite in [1, 110]")
    if args.worker and not args.worker_sha256 or args.worker_sha256 and not args.worker:
        raise StressError("--worker and --worker-sha256 are required together")
    if not args.acknowledge_exclusive:
        raise StressError("--acknowledge-exclusive is required for a live stress test")
    smi = shutil.which(args.nvidia_smi or "nvidia-smi")
    if smi is None:
        raise StressError("nvidia-smi is unavailable")
    identity = parse_identity(run(identity_query(smi, args.uuid)))
    validate_preflight(identity, bdf=args.bdf, uuid=args.uuid,
                       requested_limit=args.power_limit_watts,
                       compute_apps=run(compute_apps_query(smi)))
    # Confirm that an idle reading is stable and that both thermal sensors work
    # before any CUDA work starts. A stale/preexisting process is refused.
    first = parse_sample(run(sample_query(smi, args.uuid)))
    if first["uuid"].lower() != args.uuid.lower() or first["bdf"] != canonical_bdf(args.bdf):
        raise StressError("preflight sensor sample belongs to another card")
    if not power_matches(first["power_limit_watts"], args.power_limit_watts):
        raise StressError("power limit drifted before the CUDA worker started")
    if first["gpu_temperature_c"] >= args.max_core_c or (
            first["memory_temperature_c"] >= args.max_memory_c):
        raise StressError("the card is already at a thermal stop threshold")
    modes = ["memory", "fp64"] if args.mode == "both" else [args.mode]
    with host_lock(LIVE_HOST_LOCK), tempfile.TemporaryDirectory(prefix="170hx-xray-stress-") as temp:
        worker, provenance = ensure_worker(args, Path(temp))
        # Revalidate identity after compilation, which can take minutes.
        identity = parse_identity(run(identity_query(smi, args.uuid)))
        validate_preflight(identity, bdf=args.bdf, uuid=args.uuid,
                           requested_limit=args.power_limit_watts,
                           compute_apps=run(compute_apps_query(smi)))
        launch_sample = parse_sample(run(sample_query(smi, args.uuid)))
        if launch_sample["uuid"].lower() != args.uuid.lower() or (
                launch_sample["bdf"] != canonical_bdf(args.bdf)):
            raise StressError("launch sensor sample belongs to another card")
        if not power_matches(launch_sample["power_limit_watts"], args.power_limit_watts):
            raise StressError("power limit drifted before launch")
        if launch_sample["gpu_temperature_c"] >= args.max_core_c or (
                launch_sample["memory_temperature_c"] >= args.max_memory_c):
            raise StressError("the card reached a thermal stop threshold before launch")
        ecc_before = parse_ecc(run(ecc_query(smi, args.uuid)))
        environment = os.environ.copy()
        environment["CUDA_VISIBLE_DEVICES"] = args.uuid
        command = [str(worker), canonical_bdf(args.bdf), ",".join(modes),
                   str(args.minutes * 60), str(int((args.max_gib or 0) * (1 << 30)))]
        try:
            process = subprocess.Popen(command, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, text=False,
                                       env=environment, bufsize=0)  # nosec B603
        except OSError as launch_exc:
            raise StressError(f"CUDA worker could not start: {launch_exc}") from launch_exc
        lines: queue.Queue[bytes | StressError | None] = queue.Queue(
            maxsize=MAX_EVENT_COUNT + 2)
        stderr: list[bytes] = []
        stderr_size = [0]

        def pump_stdout() -> None:
            if process.stdout is None:
                lines.put(StressError("CUDA worker stdout pipe is missing"))
                lines.put(None)
                return
            total = 0
            count = 0
            while True:
                line = process.stdout.readline(MAX_EVENT_LINE_BYTES + 1)
                if not line:
                    break
                if len(line) > MAX_EVENT_LINE_BYTES:
                    lines.put(StressError("CUDA worker output line exceeds 64 KiB"))
                    break
                total += len(line)
                count += 1
                if total > MAX_STDOUT_BYTES or count > MAX_EVENT_COUNT:
                    lines.put(StressError("CUDA worker output exceeds its evidence cap"))
                    break
                lines.put(line)
            lines.put(None)

        def pump_stderr() -> None:
            if process.stderr is None:
                lines.put(StressError("CUDA worker stderr pipe is missing"))
                return
            total = 0
            while True:
                chunk = process.stderr.read(4096)
                if not chunk:
                    break
                total += len(chunk)
                keep = max(0, MAX_STDERR_BYTES - stderr_size[0])
                if keep:
                    stderr.append(chunk[:keep])
                    stderr_size[0] += min(len(chunk), keep)
                if total > MAX_STDERR_TOTAL_BYTES:
                    lines.put(StressError("CUDA worker stderr exceeds 64 KiB"))
                    break

        threading.Thread(target=pump_stdout, daemon=True).start()
        threading.Thread(target=pump_stderr, daemon=True).start()
        events: list[dict[str, Any]] = []
        samples: list[dict[str, Any]] = []
        stdout_bytes = 0
        started = clock()
        last_output = started
        ended = False
        try:
            while not ended:
                try:
                    raw = lines.get(timeout=0.25)
                    if raw is None:
                        ended = True
                    elif isinstance(raw, StressError):
                        raise raw
                    else:
                        stdout_bytes += len(raw)
                        if stdout_bytes > MAX_STDOUT_BYTES or len(events) >= MAX_EVENT_COUNT:
                            raise StressError("CUDA worker output exceeds its evidence cap")
                        event = json.loads(raw)
                        if not isinstance(event, dict):
                            raise StressError("CUDA worker emitted a non-object event")
                        events.append(event)
                        last_output = clock()
                except queue.Empty:
                    pass
                except ValueError as exc:
                    raise StressError("CUDA worker emitted malformed JSON") from exc
                if clock() - last_output > 60:
                    raise StressError("CUDA worker stopped reporting for 60 seconds")
                sample = parse_sample(run(sample_query(smi, args.uuid)))
                sample["offset_seconds"] = clock() - started
                samples.append(sample)
                if sample["uuid"].lower() != args.uuid.lower() or sample["bdf"] != canonical_bdf(args.bdf):
                    raise StressError("sampled card identity changed during the test")
                validate_apps(run(compute_apps_query(smi)), args.uuid,
                              allowed_pid=process.pid)
                if not power_matches(sample["power_limit_watts"], args.power_limit_watts):
                    raise StressError("power limit changed during the test")
                if sample["gpu_temperature_c"] >= args.max_core_c:
                    raise StressError("GPU core reached the thermal stop threshold")
                if sample["memory_temperature_c"] >= args.max_memory_c:
                    raise StressError("HBM reached the thermal stop threshold")
            if process.wait(timeout=5) != 0:
                raise StressError("CUDA worker failed: " +
                                  b"".join(stderr).decode(errors="replace")[-300:])
            identities = [event for event in events if event.get("kind") == "identity"]
            if (len(identities) != 1 or
                    canonical_bdf(str(identities[0].get("bdf", ""))) != canonical_bdf(args.bdf)):
                raise StressError("CUDA worker identity event is missing or mismatched")
            results = qualify_result(events, modes, args.minutes * 60)
            final_identity = parse_identity(run(identity_query(smi, args.uuid)))
            if final_identity["uuid"].lower() != args.uuid.lower() or (
                    final_identity["bdf"] != canonical_bdf(args.bdf)):
                raise StressError("final card identity changed")
            final_sample = parse_sample(run(sample_query(smi, args.uuid)))
            if final_sample["uuid"].lower() != args.uuid.lower() or (
                    final_sample["bdf"] != canonical_bdf(args.bdf)):
                raise StressError("final sensor sample belongs to another card")
            final_sample["offset_seconds"] = clock() - started
            samples.append(final_sample)
            if not power_matches(final_sample["power_limit_watts"], args.power_limit_watts):
                raise StressError("power limit changed at worker completion")
            if final_sample["gpu_temperature_c"] >= args.max_core_c or (
                    final_sample["memory_temperature_c"] >= args.max_memory_c):
                raise StressError("the card reached a thermal stop threshold at completion")
            ecc_after = parse_ecc(run(ecc_query(smi, args.uuid)))
            delta = ecc_delta(ecc_before, ecc_after)
            if any(value is not None and value > 0 for value in delta.values()):
                raise StressError("corrected or uncorrected ECC counter increased")
            qualified = (all(value is not None for value in delta.values()) and
                         provenance["build"] == "local-nvcc")
            reason = None
            if not all(value is not None for value in delta.values()):
                reason = "ECC counters are unavailable; no passing verdict"
            elif provenance["build"] != "local-nvcc":
                reason = "a supplied worker hash is identity, not trusted provenance"
            return {"schema": SCHEMA, "status": "pass" if qualified else "completed_unqualified",
                    "reason": reason,
                    "identity": identity,
                    "requested_limit_watts": args.power_limit_watts,
                    "modes": modes, "results": results, "events": events,
                    "telemetry": summarize(samples), "provenance": provenance,
                    "exclusive_use_evidence": {
                        "operator_attested": True,
                        "headless_preflight": True,
                        "compute_process_pid_snapshots": True,
                        "limitation": "PID snapshots cannot exclude graphics users or races",
                    },
                    "ecc": {"before": ecc_before, "after": ecc_after, "delta": delta},
                    "limitations": ["allocated bytes only; not all installed HBM",
                                    "FP64 consensus is not a per-SM-ID test",
                                    "common-mode FP64 errors may escape consensus",
                                    "retention across cold boot is not tested"]}
        except (StressError, OSError, subprocess.SubprocessError) as exc:
            raise StressError(str(exc)) from exc
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--mode", choices=MODES, required=True)
    result.add_argument("--bdf", required=True, help="exact full PCI BDF")
    result.add_argument("--uuid", required=True, help="same card's exact NVIDIA UUID")
    result.add_argument("--minutes", type=int, default=5)
    result.add_argument("--max-gib", type=float, help="optional cap; default all allocatable HBM")
    result.add_argument("--power-limit-watts", type=float, required=True,
                        help="observed setting required; this tool does not change it")
    result.add_argument("--max-core-c", type=float, default=85.0)
    result.add_argument("--max-memory-c", type=float, default=95.0)
    result.add_argument("--nvidia-smi")
    result.add_argument("--nvcc")
    result.add_argument("--worker")
    result.add_argument("--worker-sha256")
    result.add_argument("--acknowledge-exclusive", action="store_true")
    result.add_argument("--output", type=Path, required=True)
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        report = execute(args)
    except StressError as error:
        report = {"schema": SCHEMA, "status": "failed", "reason": str(error),
                  "bdf": args.bdf, "uuid": args.uuid}
    except KeyboardInterrupt:
        report = {"schema": SCHEMA, "status": "cancelled",
                  "reason": "operator interrupted the stress diagnostic",
                  "bdf": args.bdf, "uuid": args.uuid}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with args.output.open("x", encoding="utf-8") as handle:
            os.chmod(args.output, 0o600)
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
    except FileExistsError:
        print("refusing to overwrite an existing report", file=sys.stderr)
        return 2
    print(f"{report['status']}: {args.output}")
    return 0 if report["status"] == "pass" else (
        130 if report["status"] == "cancelled" else 2)


if __name__ == "__main__":
    sys.exit(main())
