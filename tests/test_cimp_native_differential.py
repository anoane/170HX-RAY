# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Optional offline differential against one pinned CiMP native exporter.

All specimens are synthetic.  Physical-row parity and native ffcheck acceptance
do not establish field effects, electrical safety, or write authorization.
"""

from __future__ import annotations

import json
import hashlib
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from typing import Any

from tests.native_producer_marker import native_producer_test
from tests.test_native_ffcalc_console_bundle import _pinned_tree
from xray_cimp_format import parse_cimp_fuseplan, parse_cimp_snapshot
from xray_format_ir import FormatIRError

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / "research-sources/darkmaniac7-cmp170hx-8gb-vfi-tools-current"
PIN = "ea2878da973e41f5e5006a3214693eb108fc13f9"
GROUPS = (
    "compute",
    "memory",
    "pcie",
    "nvdec",
    "nvjpg_ofa",
    "sys_pipe",
    "speed_select",
    "reconfig",
    "nvlink",
    "a100_devid",
    "col_fp64",
    "col_ecc",
    "col_row_remap",
    "col_opengl",
)


def _native_post_green(source: Path) -> dict:
    """Use CiMP's own FakeCard fixture builder, with consistent row metadata."""
    script = (
        "import json,sys; sys.path[:0]=[sys.argv[1],sys.argv[2]]; "
        "from test_red_a100 import _make_post_green_ext_synth_snap; "
        "s=_make_post_green_ext_synth_snap(); "
        "s['rows_nonzero']=sum(int(x,0)!=0 for x in s['rows']); "
        "print(json.dumps(s))"
    )
    run = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            script,
            str(source / "tests"),
            str(source / "tools/burn"),
        ],
        cwd=source,
        check=False,
        capture_output=True,
        text=True,
    )
    if run.returncode:
        raise AssertionError(run.stderr or run.stdout)
    return json.loads(run.stdout)


def _native_export(
    source: Path,
    snap_path: Path,
    groups: tuple[str, ...],
    media_sweep: Path | None = None,
) -> bytes:
    selection = {group: group in groups for group in GROUPS}
    command = [
        "node",
        str(source / "tools/burn/fuseplan_export.js"),
        str(source / "tools/fuseplan/fuseplan.html"),
        str(snap_path),
        json.dumps(selection),
    ]
    for group in groups:
        if group in (
            "speed_select",
            "reconfig",
            "nvlink",
            "a100_devid",
        ) or group.startswith("col_"):
            command.extend(("--allow-red-group", group))
    if media_sweep is not None:
        command.extend(("--media-sweep", str(media_sweep)))
        if "nvdec" in groups:
            command.extend(("--media-keep-off-nvdec", "0"))
        if "nvjpg_ofa" in groups:
            command.extend(("--media-keep-off-nvjpg-ofa", "0"))
    run = subprocess.run(command, cwd=source, check=False, capture_output=True)
    if run.returncode:
        raise AssertionError(
            run.stdout.decode(errors="replace") + run.stderr.decode(errors="replace")
        )
    return run.stdout


def _native_check(
    source: Path, snap_path: Path, plan_path: Path, groups: tuple[str, ...]
) -> dict:
    script = (
        "import json,sys; sys.path.insert(0,sys.argv[1]); import ffcheck as f; "
        "s=f.load_snapshot(json.load(open(sys.argv[2],encoding='utf-8'))); "
        "p=f.load_plan(json.load(open(sys.argv[3],encoding='utf-8'))); "
        "r=f.check_plan(s,p,allowed_groups=set(json.loads(sys.argv[4]))); "
        "print(json.dumps({'errors':r['errors']}))"
    )
    run = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            script,
            str(source / "tools/burn"),
            str(snap_path),
            str(plan_path),
            json.dumps(groups),
        ],
        cwd=source,
        check=False,
        capture_output=True,
        text=True,
    )
    if run.returncode:
        raise AssertionError(run.stderr or run.stdout)
    return json.loads(run.stdout)


def _physical_post(snap: dict, plan: dict) -> dict[int, int]:
    post = {row: int(word, 0) for row, word in enumerate(snap["rows"])}
    for operation in plan["burn"]:
        row = operation["row"]
        assert post[row] == 0
        post[row] = int(operation["record"], 0)
    for operation in plan.get("column_writes", []):
        row = operation["row"]
        assert post[row] == int(operation["before"], 0)
        post[row] = int(operation["after"], 0)
    return post


def _synthetic_owner_sweep(snap: dict, snap_path: Path, sweep_path: Path) -> Path:
    """Produce source-valid *synthetic* owner-untested media metadata.

    This tests the export grammar only. It is not a functional media sweep,
    real owner attestation, or evidence that any engine works.
    """
    label = "synthetic-test-card"
    sweep = {
        "schema": "ga100-media-sweep-v1",
        "utc": "2026-01-02T00:00:00Z",
        "tool": "synthetic-test",
        "die_id": "".join(f"{int(word, 0):08x}" for word in snap["rows"][8:16]),
        "snapshot_sha256": hashlib.sha256(snap_path.read_bytes()).hexdigest(),
        "mode": "owner_attestation",
        "attested_card": label,
        "attestation_phrase": f"ACCEPT UNTESTED {label}",
        "nvdec_mask": 0,
        "nvjpg_ofa": 0,
    }
    sweep_path.write_text(json.dumps(sweep), encoding="utf-8")
    return sweep_path


class CiMPNativeDifferentialTests(unittest.TestCase):
    @native_producer_test
    def test_pinned_native_green_and_red_exports_match_typed_replay(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = _pinned_tree(self, SOURCE, PIN, Path(temporary) / "pinned-cimp")
            specimens: list[tuple[dict[str, Any], tuple[str, ...]]] = [
                (
                    json.loads(
                        (source / "tests/burn_fixtures/synth-snap.json").read_text(
                            encoding="utf-8"
                        )
                    ),
                    ("compute", "memory", "pcie"),
                )
            ]
            green = specimens[0][0]
            for group in ("compute", "memory", "pcie"):
                specimens.append((green, (group,)))
            red = _native_post_green(source)
            for group in (
                "col_fp64",
                "col_ecc",
                "col_opengl",
                "speed_select",
                "reconfig",
            ):
                specimens.append((red, (group,)))
            specimens.extend(
                (red, groups)
                for groups in (
                    ("sys_pipe",),
                    ("nvlink",),
                    ("col_ecc", "col_row_remap"),
                    ("speed_select", "reconfig", "a100_devid"),
                    (
                        "speed_select",
                        "reconfig",
                        "nvlink",
                        "a100_devid",
                        "col_fp64",
                        "col_ecc",
                        "col_row_remap",
                    ),
                    ("nvdec",),
                    ("nvjpg_ofa",),
                    ("nvdec", "nvjpg_ofa", "sys_pipe"),
                )
            )
            for index, (snap, groups) in enumerate(specimens):
                with self.subTest(groups=groups):
                    snap_path = Path(temporary) / f"snap-{index}.json"
                    plan_path = Path(temporary) / f"plan-{index}.json"
                    snap_path.write_text(json.dumps(snap), encoding="utf-8")
                    sweep_path = None
                    if "nvdec" in groups or "nvjpg_ofa" in groups:
                        sweep_path = _synthetic_owner_sweep(
                            snap, snap_path, Path(temporary) / f"sweep-{index}.json"
                        )
                    raw = _native_export(source, snap_path, groups, sweep_path)
                    plan_path.write_bytes(raw)
                    plan = json.loads(raw)
                    native = _native_check(source, snap_path, plan_path, groups)
                    self.assertEqual(native["errors"], [])
                    baseline = parse_cimp_snapshot(snap_path.read_bytes())
                    expected = _physical_post(snap, plan)
                    parsed = parse_cimp_fuseplan(raw, baseline, expected)
                    self.assertIn("B4", parsed.roundtrip_levels)
                    self.assertEqual(dict(parsed.post_rows), expected)
                    self.assertEqual(plan["groups"], list(groups))
                    self.assertEqual(
                        [
                            (r.row, r.chain, r.block, r.before, r.after, r.encoded)
                            for r in parsed.records
                        ],
                        [
                            (
                                r["row"],
                                r["chain"],
                                r["block"],
                                int(r["old"], 0),
                                int(r["new"], 0),
                                int(r["record"], 0),
                            )
                            for r in plan["burn"]
                        ],
                    )
                    self.assertEqual(
                        [
                            (
                                c.group,
                                c.name,
                                c.row,
                                c.bit,
                                c.delta_mask,
                                c.before,
                                c.after,
                            )
                            for c in parsed.column_writes
                        ],
                        [
                            (
                                c["group"],
                                c["name"],
                                c["row"],
                                c["bit"],
                                int(c["delta_mask"], 0),
                                int(c["before"], 0),
                                int(c["after"], 0),
                            )
                            for c in plan.get("column_writes", [])
                        ],
                    )
                    if "nvdec" in groups or "nvjpg_ofa" in groups:
                        no_optin = deepcopy(plan)
                        no_optin.pop("allow_extended_groups")
                        with self.assertRaisesRegex(
                            FormatIRError, "allow_extended_groups"
                        ):
                            parse_cimp_fuseplan(no_optin, baseline, expected)
                        wrong_snapshot = deepcopy(plan)
                        wrong_snapshot["media_sweep"]["snapshot_sha256"] = "0" * 64
                        with self.assertRaisesRegex(
                            FormatIRError, "differs from baseline bytes"
                        ):
                            parse_cimp_fuseplan(wrong_snapshot, baseline, expected)
                        wrong_keep = deepcopy(plan)
                        field = "nvdec_mask" if "nvdec" in groups else "nvjpg_ofa"
                        wrong_keep["media_sweep"][field] = 1
                        with self.assertRaisesRegex(
                            FormatIRError, "differs from keep-off mask"
                        ):
                            parse_cimp_fuseplan(wrong_keep, baseline, expected)
                    if "a100_devid" in groups:
                        no_identity_target = deepcopy(plan)
                        no_identity_target.pop("devid_target")
                        with self.assertRaisesRegex(FormatIRError, "devid_target"):
                            parse_cimp_fuseplan(no_identity_target, baseline, expected)


if __name__ == "__main__":
    unittest.main()
