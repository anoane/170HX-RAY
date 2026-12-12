# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Opt-in, non-mutating health checks of CUDA-visible GA100 SMs.

The two independently maintained scripts are supplied by the caller. Their
observations apply only to SMs the current driver exposes. A successful result
does not validate disabled SMs, fuse choices, or a full card configuration.
"""

import ast
import csv
import datetime
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SUITES = (
    "fp32",
    "fp64",
    "mma-f16",
    "mma-bf16",
    "mma-tf32",
    "mma-s8",
    "mma-f64",
    "smem",
)
UPSTREAM_GA100_LIVE_VALIDATED = frozenset(("fp32", "mma-f16"))
SMCHECK_PIN = "874a224bbb4da4ff4c1d06632dd42049bdfb221e91f86161d692e6b00a63fca4"
SMSTRESS_PIN = "a1050e4790d32d278dc54b79fdd55b5d94d6b18e5e2f739617288e047e9f46d1"
SUPPORTED_IDS = frozenset(("20c2", "20b5", "2080"))
BDF_RE = re.compile(
    r"^(?:0{4})?([0-9a-fA-F]{4}):([0-9a-fA-F]{2}):([0-9a-fA-F]{2})\.([0-7])$"
)
UUID_RE = re.compile(r"^GPU-[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
SM_HEADER_RE = re.compile(r"\bSMs=(\d+)\b")
PROBE_RE = re.compile(r"\bpresent SM ids \((\d+)\): (\[[^\r\n]*\])\s*$", re.MULTILINE)
SMCHECK_HEADER_RE = re.compile(r"\bsuite=([a-z0-9-]+) SMs=(\d+)\b")
SMCHECK_PRESENT_RE = re.compile(
    r"\bpresent SM ids \((\d+)\): first (\[[^]]*\]) last (\[[^]]*\])"
)
SMCHECK_PASS_RE = re.compile(
    r"\bRESULT PASS suite=([a-z0-9-]+): (\d+) SMs, (\d+) launches x(\d+) steps \+ (\d+) anchor launches, (\d+) wrong words\b"
)
SMCHECK_GATE_RE = re.compile(r"\bGATE (PASS|FAIL): CPU anchors on all SMs\b")
SMCHECK_COVERAGE_RE = re.compile(
    r"\bblocks checked per SM: min (\d+) max (\d+); never reached: (\[[^\r\n]*\])"
)
SMCHECK_FAIL_RE = re.compile(
    r"\bRESULT FAIL suite=([a-z0-9-]+); bad blocks per SM: (\{[^\r\n]*\}); no-majority launches (\d+)\b"
)
STRESS_PROGRESS_RE = re.compile(r"\blaunch (\d+) ok, covered (\d+)/(\d+) target SMs\b")
STRESS_SET_RE = re.compile(r"\bSTRESS set=all n=(\d+) ids=(\[[^]]*\]) for \d+s\b")
STRESS_END_RE = re.compile(r"\bEND set=all launches=(\d+)\b")


class HealthError(Exception):
    """The selected observation cannot be trusted or completed."""


def normalize_bdf(value):
    match = BDF_RE.fullmatch(value.strip())
    if not match:
        raise HealthError(f"invalid full PCI BDF: {value!r}")
    return "{}:{}:{}.{}".format(*(x.lower() for x in match.groups()))


def parse_nvidia_smi_csv(value, sysfs_root):
    cards = {}
    for row in csv.reader(value.splitlines()):
        if not row:
            continue
        if len(row) != 5:
            raise HealthError("nvidia-smi identity query returned an incomplete row")
        bdf, uuid, name, limit, draw = (x.strip() for x in row)
        bdf = normalize_bdf(bdf)
        if not UUID_RE.fullmatch(uuid):
            raise HealthError(f"nvidia-smi returned an invalid full GPU UUID for {bdf}")
        device_dir = Path(sysfs_root) / bdf
        try:
            vendor = (device_dir / "vendor").read_text().strip().lower()
            device = (device_dir / "device").read_text().strip().lower()
        except OSError as exc:
            raise HealthError(
                f"cannot corroborate PCI identity for {bdf}: {exc}"
            ) from exc
        if vendor != "0x10de" or not re.fullmatch(r"0x[0-9a-f]{4}", device):
            raise HealthError(f"PCI vendor/device identity is malformed for {bdf}")
        if bdf in cards:
            raise HealthError(f"nvidia-smi returned duplicate PCI BDF {bdf}")
        cards[bdf] = {
            "bdf": bdf,
            "uuid": uuid,
            "name": name,
            "vendor": vendor,
            "device": device,
            "power_limit_w_endpoint": parse_watts(limit),
            "power_draw_w_endpoint": parse_watts(draw),
        }
    if len({card["uuid"] for card in cards.values()}) != len(cards):
        raise HealthError("nvidia-smi returned duplicate GPU UUIDs")
    return cards


def parse_watts(value):
    try:
        x = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(x) or x < 0 or x > 10000:
        return None
    return x


def inventory(smi, sysfs_root, timeout):
    command = [
        smi,
        "--query-gpu=pci.bus_id,uuid,name,power.limit,power.draw",
        "--format=csv,noheader,nounits",
    ]
    try:
        proc = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HealthError(f"nvidia-smi identity query failed: {exc}") from exc
    if proc.returncode:
        raise HealthError(
            f"nvidia-smi identity query exited {proc.returncode}: {proc.stderr.strip()}"
        )
    return parse_nvidia_smi_csv(proc.stdout, sysfs_root)


def script_identity(path, expected, private_dir, copy_name):
    script = Path(path).resolve(strict=True)
    if not script.is_file():
        raise HealthError(f"diagnostic script is not a regular file: {script}")
    raw = script.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if not re.fullmatch(r"[0-9a-f]{64}", expected or ""):
        raise HealthError("script SHA-256 must be 64 lowercase hexadecimal digits")
    if actual != expected:
        raise HealthError(f"script SHA-256 mismatch for {script}")
    # TemporaryDirectory creates a private owner-only directory. Exclusive file
    # creation and a read-only mode prevent another local user from replacing the
    # bytes after verification. Both scripts are self-contained Python files.
    copied = Path(private_dir) / copy_name
    with copied.open("xb") as handle:
        handle.write(raw)
    copied.chmod(0o400)
    copy_hash = hashlib.sha256(copied.read_bytes()).hexdigest()
    if copy_hash != actual:
        raise HealthError(
            "private diagnostic copy differs from its verified source bytes"
        )
    return {
        "path": str(script),
        "sha256": actual,
        "size": len(raw),
        "executed_path": str(copied),
        "executed_copy_sha256": copy_hash,
    }


def _literal_integer_list(raw):
    try:
        values = ast.literal_eval(raw)
    except (SyntaxError, ValueError, TypeError, RecursionError):
        raise HealthError("SM ID list is malformed")
    if (
        not isinstance(values, list)
        or not values
        or any(type(x) is not int or x < 0 or x > 255 for x in values)
        or values != sorted(set(values))
    ):
        raise HealthError("SM ID list is empty, duplicate, unsorted, or out of range")
    return values


def parse_probe(output, rc):
    header = SM_HEADER_RE.search(output)
    present = PROBE_RE.findall(output)
    if rc or not header or len(present) != 1 or "CUDA-ERROR" in output:
        return {"status": "error", "reason": "probe error or incomplete output"}
    expected = int(header.group(1))
    try:
        ids = _literal_integer_list(present[0][1])
    except HealthError as exc:
        return {"status": "incomplete", "reason": str(exc)}
    if (
        expected < 1
        or expected > 256
        or len(ids) != int(present[0][0])
        or len(ids) != expected
    ):
        return {
            "status": "incomplete",
            "reason": "observed SM IDs disagree with CUDA SM count",
            "cuda_sm_count": expected,
            "observed_ids": ids,
        }
    return {"status": "observed", "cuda_sm_count": expected, "observed_ids": ids}


def parse_smcheck(output, rc, suite, expected_ids):
    expected_count = len(expected_ids)
    if "CUDA-ERROR" in output or rc == 2:
        return {"status": "error", "reason": "CUDA error"}
    header = SMCHECK_HEADER_RE.search(output)
    if not header or header.group(1) != suite or int(header.group(2)) != expected_count:
        return {
            "status": "incomplete",
            "reason": "suite or CUDA SM count disagrees with probe",
        }
    fails = SMCHECK_FAIL_RE.findall(output)
    passes = SMCHECK_PASS_RE.findall(output)
    if len(fails) == 1 and not passes and rc == 1:
        fail_suite, raw_bad, raw_majority = fails[0]
        if fail_suite != suite:
            return {"status": "incomplete", "reason": "failure suite mismatch"}
        try:
            bad = ast.literal_eval(raw_bad)
        except (SyntaxError, ValueError, TypeError, RecursionError):
            return {"status": "incomplete", "reason": "malformed failure detail"}
        if not isinstance(bad, dict) or any(
            type(k) is not int or type(v) is not int or k < 0 or k > 255 or v < 1
            for k, v in bad.items()
        ):
            return {"status": "incomplete", "reason": "malformed per-SM failures"}
        no_majority = int(raw_majority)
        if any(smid not in expected_ids for smid in bad):
            return {
                "status": "incomplete",
                "reason": "failure references an SM outside the probed roster",
                "bad_blocks_per_sm": bad,
                "no_majority_launches": no_majority,
            }
        if no_majority:
            status = "incomplete"
        elif bad and suite not in UPSTREAM_GA100_LIVE_VALIDATED:
            status = "unvalidated-suite-disagreement"
        else:
            status = "arithmetic-failure-candidate" if bad else "incomplete"
        return {
            "status": status,
            "bad_blocks_per_sm": bad,
            "no_majority_launches": no_majority,
            "reason": "script reported a result disagreement; tool behavior may need independent confirmation",
        }
    if rc or len(passes) != 1 or fails:
        return {
            "status": "incomplete",
            "reason": "missing or contradictory final result",
        }
    psuite, count, launches, steps, anchors, wrong = passes[0]
    present = SMCHECK_PRESENT_RE.findall(output)
    gates = SMCHECK_GATE_RE.findall(output)
    coverage = SMCHECK_COVERAGE_RE.findall(output)
    if len(present) != 1:
        return {
            "status": "incomplete",
            "reason": "suite SM roster edges were not recorded once",
        }
    if len(gates) != 1 or gates[0] != "PASS" or len(coverage) != 1:
        return {
            "status": "incomplete",
            "reason": "CPU anchor gate or per-SM coverage was not recorded once as passing",
        }
    try:
        first_ids = _literal_integer_list(present[0][1])
        last_ids = _literal_integer_list(present[0][2])
        never_reached = ast.literal_eval(coverage[0][2])
    except HealthError as exc:
        return {"status": "incomplete", "reason": str(exc)}
    except (SyntaxError, ValueError, TypeError, RecursionError):
        return {"status": "incomplete", "reason": "malformed per-SM coverage"}
    if (
        psuite != suite
        or int(count) != expected_count
        or len(present) != 1
        or int(present[0][0]) != expected_count
        or first_ids != expected_ids[:4]
        or last_ids != expected_ids[-4:]
        or int(launches) < 1
        or int(steps) < 1
        or int(anchors) < 1
        or int(wrong) != 0
        or int(coverage[0][0]) < 1
        or int(coverage[0][0]) > int(coverage[0][1])
        or never_reached != []
        or "WARNING coverage:" in output
        or "MISMATCH" in output
    ):
        return {
            "status": "incomplete",
            "reason": "suite did not demonstrate complete positive coverage",
        }
    return {
        "status": "pass-observed",
        "cuda_sm_count": expected_count,
        "launches": int(launches),
        "steps_per_launch": int(steps),
        "anchor_launches": int(anchors),
        "wrong_words": 0,
        "checked_blocks_per_sm_min": int(coverage[0][0]),
        "checked_blocks_per_sm_max": int(coverage[0][1]),
        "coverage_limit": "script reports only count and first/last four IDs; middle IDs cannot be compared with the probe roster",
    }


def parse_stress(output, rc, expected_ids):
    if "CUDA-ERROR" in output or rc == 2:
        return {"status": "error", "reason": "CUDA error"}
    probe = parse_probe(output, 0)
    if probe.get("status") != "observed" or probe["observed_ids"] != expected_ids:
        return {"status": "incomplete", "reason": "stress run SM roster changed"}
    selected = STRESS_SET_RE.findall(output)
    if len(selected) != 1:
        return {
            "status": "incomplete",
            "reason": "stress target set was not recorded once",
        }
    try:
        selected_ids = _literal_integer_list(selected[0][1])
    except HealthError as exc:
        return {"status": "incomplete", "reason": str(exc)}
    if int(selected[0][0]) != len(expected_ids) or selected_ids != expected_ids:
        return {
            "status": "incomplete",
            "reason": "stress target IDs disagree with probe",
        }
    ends = STRESS_END_RE.findall(output)
    progress = STRESS_PROGRESS_RE.findall(output)
    if rc or len(ends) != 1 or int(ends[0]) < 1 or not progress:
        return {
            "status": "incomplete",
            "reason": "stress run had no complete positive launch",
        }
    if any(int(launch) < 1 or int(launch) > int(ends[0]) for launch, _, _ in progress):
        return {
            "status": "incomplete",
            "reason": "stress launch numbering is inconsistent",
        }
    if "WARNING launch" in output or any(
        int(got) != len(expected_ids) or int(total) != len(expected_ids)
        for _, got, total in progress
    ):
        return {
            "status": "incomplete",
            "reason": "one or more SMs lacked observed scheduling coverage",
            "launches": int(ends[0]),
        }
    return {
        "status": "completed-observed",
        "launches": int(ends[0]),
        "coverage_limit": "script checks scheduling and completion, not arithmetic correctness",
    }


def _run_script(kind, script, command_args, uuid, timeout):
    environment = os.environ.copy()
    environment["CUDA_VISIBLE_DEVICES"] = uuid
    environment["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    command = [sys.executable, "-I", "-B", script["executed_path"]] + command_args
    try:
        proc = subprocess.run(
            command,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            env=environment,
            check=False,
        )
        return {
            "kind": kind,
            "argv": command,
            "exit_code": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "kind": kind,
            "argv": command,
            "exit_code": None,
            "stdout": (exc.stdout or b"").decode("utf-8", "replace")
            if isinstance(exc.stdout, bytes)
            else exc.stdout,
            "stderr": (exc.stderr or b"").decode("utf-8", "replace")
            if isinstance(exc.stderr, bytes)
            else exc.stderr,
            "timed_out": True,
        }


def _ensure_identity(initial, current):
    return (
        current is not None
        and current["uuid"] == initial["uuid"]
        and current["device"] == initial["device"]
        and current["vendor"] == initial["vendor"]
    )


def _read_card_identity(args, bdf):
    try:
        return inventory(args.nvidia_smi, args.sysfs_root, args.query_timeout).get(
            bdf
        ), None
    except (HealthError, OSError, UnicodeError) as exc:
        return None, str(exc)


def run(args):
    if (
        not math.isfinite(args.seconds)
        or not math.isfinite(args.stress_seconds)
        or args.seconds <= 0
        or args.seconds > 3600
        or args.stress_seconds < 0
        or args.stress_seconds > 3600
    ):
        raise HealthError(
            "suite and stress durations must be between 0 and 3600 seconds, with positive suite duration"
        )
    if (
        not math.isfinite(args.query_timeout)
        or args.query_timeout <= 0
        or args.query_timeout > 300
    ):
        raise HealthError("query timeout must be in (0, 300] seconds")
    suites = tuple(args.suite or SUITES)
    if len(set(suites)) != len(suites) or any(x not in SUITES for x in suites):
        raise HealthError("SM check suites must be unique known suite names")
    if args.output != "-" and Path(args.output).exists():
        raise HealthError(f"refusing to overwrite an existing report: {args.output}")
    with tempfile.TemporaryDirectory(prefix="xray-sm-health-") as private_dir:
        checks = {
            "smcheck": script_identity(
                args.smcheck, args.smcheck_sha256, private_dir, "smcheck.py"
            ),
            "smstress": script_identity(
                args.smstress, args.smstress_sha256, private_dir, "smstress.py"
            ),
        }
        return _run_with_scripts(args, suites, checks)


def _run_with_scripts(args, suites, checks):
    original_cards = inventory(args.nvidia_smi, args.sysfs_root, args.query_timeout)
    if args.all_targets:
        selected = sorted(
            bdf
            for bdf, card in original_cards.items()
            if card["device"][2:] in SUPPORTED_IDS
        )
    else:
        selected = [normalize_bdf(x) for x in args.bdf]
    if not selected or len(set(selected)) != len(selected):
        raise HealthError("select one or more distinct present GA100 BDFs")
    for bdf in selected:
        if (
            bdf not in original_cards
            or original_cards[bdf]["device"][2:] not in SUPPORTED_IDS
        ):
            raise HealthError(f"selected BDF is absent or not a supported GA100: {bdf}")
    report = {
        "schema": "170hx-xray-sm-health-v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),  # noqa: UP017
        "scope": "CUDA-visible GA100 SMs on selected, driver-bound cards",
        "scripts": checks,
        "script_provenance": (
            "reviewed-pinned-versions"
            if checks["smcheck"]["sha256"] == SMCHECK_PIN
            and checks["smstress"]["sha256"] == SMSTRESS_PIN
            else "user-supplied-unreviewed"
        ),
        "suites": list(suites),
        "suite_seconds": args.seconds,
        "stress_seconds": args.stress_seconds,
        "suite_provenance": {
            name: {
                "upstream_ga100_live_validation": name in UPSTREAM_GA100_LIVE_VALIDATED
            }
            for name in suites
        },
        "cards": [],
        "caveat": "A pass does not test hidden or disabled SMs and does not prove a fuse or unlock plan safe.",
        "inventory_status": "completed",
    }
    for bdf in selected:
        initial = original_cards[bdf]
        card = {"identity": initial, "observations": [], "status": "incomplete"}
        report["cards"].append(card)
        work = [("probe", checks["smstress"], ["probe"], min(args.seconds + 90, 300))]
        for kind, script, call_args, wait in work:
            before, before_error = _read_card_identity(args, bdf)
            if not _ensure_identity(initial, before):
                reason = (
                    f"identity query failed before run: {before_error}"
                    if before_error
                    else "PCI or UUID identity changed before run"
                )
                card["observations"].append(
                    {"kind": kind, "status": "error", "reason": reason}
                )
                if before_error:
                    report["inventory_status"] = "partial-query-failure"
                break
            result = _run_script(kind, script, call_args, initial["uuid"], wait)
            after, after_error = _read_card_identity(args, bdf)
            result["power_before_endpoint"] = {
                "limit_w": before["power_limit_w_endpoint"],
                "draw_w": before["power_draw_w_endpoint"],
            }
            result["power_after_endpoint"] = (
                None
                if after is None
                else {
                    "limit_w": after["power_limit_w_endpoint"],
                    "draw_w": after["power_draw_w_endpoint"],
                }
            )
            if not _ensure_identity(initial, after):
                reason = (
                    f"identity query failed after run: {after_error}"
                    if after_error
                    else "PCI or UUID identity changed after run"
                )
                result["parsed"] = {"status": "error", "reason": reason}
                if after_error:
                    report["inventory_status"] = "partial-query-failure"
            elif result["timed_out"]:
                result["parsed"] = {
                    "status": "timeout",
                    "reason": "probe exceeded deadline",
                }
            else:
                result["parsed"] = parse_probe(
                    result["stdout"] + "\n" + result["stderr"], result["exit_code"]
                )
            card["observations"].append(result)
            if result["parsed"]["status"] != "observed":
                break
            sm_ids = result["parsed"]["observed_ids"]
            remaining = [
                (
                    "smcheck:" + suite,
                    checks["smcheck"],
                    ["run", suite, str(args.seconds)],
                    args.seconds + 120,
                )
                for suite in suites
            ]
            if args.stress_seconds:
                remaining.append(
                    (
                        "smstress:all",
                        checks["smstress"],
                        ["run", "all", str(args.stress_seconds)],
                        args.stress_seconds + 120,
                    )
                )
            for item_kind, item_script, item_args, item_timeout in remaining:
                before, before_error = _read_card_identity(args, bdf)
                if not _ensure_identity(initial, before):
                    reason = (
                        f"identity query failed before run: {before_error}"
                        if before_error
                        else "PCI or UUID identity changed before run"
                    )
                    card["observations"].append(
                        {
                            "kind": item_kind,
                            "parsed": {"status": "error", "reason": reason},
                        }
                    )
                    if before_error:
                        report["inventory_status"] = "partial-query-failure"
                    break
                item = _run_script(
                    item_kind, item_script, item_args, initial["uuid"], item_timeout
                )
                after, after_error = _read_card_identity(args, bdf)
                item["power_before_endpoint"] = {
                    "limit_w": before["power_limit_w_endpoint"],
                    "draw_w": before["power_draw_w_endpoint"],
                }
                item["power_after_endpoint"] = (
                    None
                    if after is None
                    else {
                        "limit_w": after["power_limit_w_endpoint"],
                        "draw_w": after["power_draw_w_endpoint"],
                    }
                )
                if not _ensure_identity(initial, after):
                    reason = (
                        f"identity query failed after run: {after_error}"
                        if after_error
                        else "PCI or UUID identity changed after run"
                    )
                    item["parsed"] = {"status": "error", "reason": reason}
                    if after_error:
                        report["inventory_status"] = "partial-query-failure"
                elif item["timed_out"]:
                    item["parsed"] = {
                        "status": "timeout",
                        "reason": "diagnostic exceeded deadline",
                    }
                elif item_kind.startswith("smcheck:"):
                    suite_name = item_kind.split(":", 1)[1]
                    item["upstream_ga100_live_validation"] = (
                        suite_name in UPSTREAM_GA100_LIVE_VALIDATED
                    )
                    item["parsed"] = parse_smcheck(
                        item["stdout"] + "\n" + item["stderr"],
                        item["exit_code"],
                        suite_name,
                        sm_ids,
                    )
                else:
                    item["parsed"] = parse_stress(
                        item["stdout"] + "\n" + item["stderr"],
                        item["exit_code"],
                        sm_ids,
                    )
                card["observations"].append(item)
                if item["parsed"]["status"] in ("error", "timeout"):
                    break
        statuses = [
            x.get("parsed", {}).get("status", x.get("status", "incomplete"))
            for x in card["observations"]
        ]
        if any(x == "arithmetic-failure-candidate" for x in statuses):
            card["status"] = "arithmetic-failure-candidate"
        elif any(x in ("error", "timeout") for x in statuses):
            card["status"] = "error"
        elif len(statuses) != 1 + len(suites) + bool(args.stress_seconds) or any(
            x in ("incomplete", "unvalidated-suite-disagreement") for x in statuses
        ):
            card["status"] = "incomplete"
        elif all(
            x in ("observed", "pass-observed", "completed-observed") for x in statuses
        ):
            card["status"] = (
                "pass-observed"
                if report["script_provenance"] == "reviewed-pinned-versions"
                else "incomplete-unreviewed-source"
            )
    serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output == "-":
        sys.stdout.write(serialized)
    else:
        dest = Path(args.output)
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            with dest.open("x", encoding="utf-8") as handle:
                handle.write(serialized)
        except FileExistsError as exc:
            raise HealthError(
                f"refusing to overwrite an existing report: {dest}"
            ) from exc
    return (
        0 if all(card["status"] == "pass-observed" for card in report["cards"]) else 1
    )
