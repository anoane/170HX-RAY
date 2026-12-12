# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One pinned CiMP/ffcalc producer-native PCIe intersection, offline only.

The baseline is synthetic. Two independent native generators emit the same
three FF records for four selected PCIe fields. This says nothing about
physical link training, electrical safety, or burn authorization.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from tests.native_producer_marker import native_producer_test
from tests.test_cimp_native_differential import (
    PIN as CIMP_PIN,
    SOURCE as CIMP_SOURCE,
    _native_check,
    _native_export,
)
from tests.test_native_ffcalc_console_bundle import (
    FFCALC_PIN,
    FFCALC_SOURCE,
    _pinned_tree,
)
from xray_cimp_format import parse_cimp_fuseplan, parse_cimp_snapshot
from xray_format_ir import FormatIRError, parse_ffcalc_plan, parse_ffcalc_snapshot

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/cimp_ea2878d"
FIELDS = (
    "disable_gen3_speed_bit9",
    "pcie_magic_gen4_dis",
    "pcie_boot_gen23_dis",
    "pcie_boot_gen3_dis",
)
RECORDS = (
    (251, 2, 39, 0x0782, 0x0582, 0x058209C2),
    (252, 2, 47, 0x0059, 0x0051, 0x00510BC2),
    (253, 2, 49, 0x00E4, 0x0024, 0x00240C42),
)


def _read_fixture(name: str) -> bytes:
    return (FIXTURE / name).read_bytes()


def _native_records(plan) -> tuple[tuple[int, int, int, int, int, int], ...]:
    return tuple(
        (item.row, item.chain, item.block, item.before, item.after, item.encoded)
        for item in plan.records
    )


def _post_image(base: list[int], document: dict) -> dict[int, int]:
    post = dict(enumerate(base))
    for item in document["burn"]:
        row = item["row"]
        assert post[row] == 0  # Synthetic blank-row fixture invariant.
        post[row] = int(item["record"], 0)
    return post


def _native_ffcalc(source: Path, dump_path: Path) -> dict:
    script = (
        "import json,sys; from ffcalc.dump import load_dump; "
        "from ffcalc.generate import plan; from ffcalc.simulate import simulate; "
        "d=load_dump(sys.argv[1]); keys=json.loads(sys.argv[2]); "
        "p=plan(d,only=keys,overrides={k:0 for k in keys},mig=False); "
        "s=simulate(d,p); "
        "print(json.dumps({'plan':p,'errors':s['errors'],"
        "'pending':s['pending']}))"
    )
    run = subprocess.run(
        [sys.executable, "-B", "-c", script, str(dump_path), json.dumps(FIELDS)],
        cwd=source,
        check=False,
        capture_output=True,
        text=True,
    )
    if run.returncode:
        raise AssertionError(run.stderr or run.stdout)
    return json.loads(run.stdout)


class CiMPFfcalcPcieNativeIntersectionTests(unittest.TestCase):
    def test_retained_native_outputs_share_exact_selected_pcie_image(self):
        snap = json.loads(_read_fixture("synth-snap.json"))
        bridge = json.loads(_read_fixture("pcie-ffcalc-dump.json"))
        self.assertEqual(
            [int(bridge["ff_rows"][str(i)], 0) for i in range(512)],
            [int(word, 0) for word in snap["rows"]],
        )
        regs = snap["regs"]
        self.assertEqual(
            bridge["option_words"],
            {
                "disable_gen3_speed_bit9": int(regs["OPT_DISABLE_GEN3_SPEED"], 0) & 1,
                "pcie_magic_gen4_dis": (int(regs["OPT_PCIE_MAGIC_BITS_D"], 0) >> 25)
                & 1,
                "pcie_boot_gen23_dis": int(regs["OPT_PCIE_BOOT_GEN23_DIS"], 0) & 1,
                "pcie_boot_gen3_dis": int(regs["OPT_PCIE_BOOT_GEN3_DIS"], 0) & 1,
            },
        )
        self.assertEqual(set(bridge["option_words"]), set(FIELDS))
        self.assertEqual(set(bridge["option_words"].values()), {1})

        cimp_raw = _read_fixture("pcie-cimp-plan.json")
        ffcalc_raw = _read_fixture("pcie-ffcalc-plan.json")
        cimp_doc = json.loads(cimp_raw)
        ffcalc_doc = json.loads(ffcalc_raw)
        self.assertEqual(cimp_doc["groups"], ["pcie"])
        self.assertEqual(set(cimp_doc["targets"]), set(FIELDS))
        self.assertEqual(
            set(ffcalc_doc["targets"]), set(FIELDS) | {"disable_gen3_speed_bit1"}
        )
        self.assertEqual(
            cimp_doc["targets"],
            {key: ffcalc_doc["targets"][key] for key in FIELDS},
        )
        self.assertEqual(set(cimp_doc["targets"].values()), {"0x0"})

        post = _post_image([int(word, 0) for word in snap["rows"]], cimp_doc)
        cimp = parse_cimp_fuseplan(
            cimp_raw, parse_cimp_snapshot(_read_fixture("synth-snap.json")), post
        )
        ffcalc = parse_ffcalc_plan(
            ffcalc_raw,
            parse_ffcalc_snapshot(_read_fixture("pcie-ffcalc-dump.json")),
            post,
        )
        self.assertIn("B4", cimp.roundtrip_levels)
        self.assertIn("B4", ffcalc.roundtrip_levels)
        self.assertEqual(_native_records(cimp), RECORDS)
        self.assertEqual(_native_records(ffcalc), RECORDS)
        self.assertEqual(
            ffcalc.validation["pending_declared_targets"], ("disable_gen3_speed_bit1",)
        )
        self.assertFalse(ffcalc.validation["declared_target_values_verified"])
        self.assertTrue(
            any("disable_gen3_speed_bit1" in loss for loss in ffcalc.projection_losses)
        )
        self.assertEqual(cimp.to_source_bytes(), cimp_raw)
        self.assertEqual(ffcalc.to_source_bytes(), ffcalc_raw)
        self.assertFalse(cimp.authorization["execution_eligible"])
        self.assertFalse(ffcalc.authorization["execution_eligible"])

        # A fifth Gen3 field is unobserved by this bridge. It is not silently
        # treated as zero or counted in the native intersection.
        self.assertNotIn("disable_gen3_speed_bit1", bridge["option_words"])
        self.assertNotIn("disable_gen3_speed_bit1", cimp_doc["targets"])
        self.assertEqual(ffcalc_doc["targets"]["disable_gen3_speed_bit1"], "0x0")

    @native_producer_test
    def test_two_pinned_native_generators_reproduce_retained_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cimp_source = _pinned_tree(self, CIMP_SOURCE, CIMP_PIN, root / "cimp")
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, root / "ffcalc"
            )
            cimp_raw = _native_export(
                cimp_source, (FIXTURE / "synth-snap.json").resolve(), ("pcie",)
            )
            self.assertEqual(
                json.loads(cimp_raw), json.loads(_read_fixture("pcie-cimp-plan.json"))
            )
            cimp_plan_path = root / "pcie-cimp-plan.json"
            cimp_plan_path.write_bytes(cimp_raw)
            self.assertEqual(
                _native_check(
                    cimp_source,
                    (FIXTURE / "synth-snap.json").resolve(),
                    cimp_plan_path,
                    ("pcie",),
                )["errors"],
                [],
            )
            relative_dump = Path("tests/fixtures/cimp_ea2878d/pcie-ffcalc-dump.json")
            pinned_dump = ffcalc_source / relative_dump
            pinned_dump.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(FIXTURE / "pcie-ffcalc-dump.json", pinned_dump)
            ffcalc_native = _native_ffcalc(ffcalc_source, relative_dump)
            self.assertEqual(ffcalc_native["errors"], [])
            self.assertEqual(ffcalc_native["pending"], ["disable_gen3_speed_bit1"])
            self.assertEqual(ffcalc_native["plan"]["incomplete"], [])
            self.assertEqual(
                ffcalc_native["plan"],
                json.loads(_read_fixture("pcie-ffcalc-plan.json")),
            )

    def test_mutated_native_record_cannot_inherit_intersection(self):
        original = json.loads(_read_fixture("pcie-ffcalc-plan.json"))
        changed = deepcopy(original)
        changed["burn"][0]["new"] = "0x0782"  # Would retain Gen3 disable.
        snap = json.loads(_read_fixture("synth-snap.json"))
        post = _post_image(
            [int(word, 0) for word in snap["rows"]],
            json.loads(_read_fixture("pcie-cimp-plan.json")),
        )
        with self.assertRaises(FormatIRError):
            parse_ffcalc_plan(
                changed,
                parse_ffcalc_snapshot(_read_fixture("pcie-ffcalc-dump.json")),
                post,
            )


if __name__ == "__main__":
    unittest.main()
