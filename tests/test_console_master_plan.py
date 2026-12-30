# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adversarial offline fixtures for the console 2.0 master-plan groups."""

import copy
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from xray_console_compat import SS0_ADDRESS, SS1_ADDRESS, SS_OVERRIDE_ROWS
from xray_console_master_plan import MasterPlanError, review_master_plan


def fixture():
    rows = [0] * 512
    rows[300] = (5 << 6) | 1
    rows[488] = 0x3F
    digest = hashlib.sha256(struct.pack("<512I", *rows)).hexdigest()
    direct = {
        "kind": "direct", "row": 6, "rows": [6, 7], "field": "OPT_ECC_EN",
        "delta_bit": 28, "undo_bit": 29, "rchk_columns": [220, 221],
        "before": 0, "after": 1 << 28,
    }
    ff = {
        "kind": "ff", "row": 301, "chain": 1, "block": 11,
        "before": 0, "after": 2, "word": (2 << 16) | (11 << 6) | 1,
    }
    ss = [
        {"kind": "iff", "row": row, "word": word,
         "address": SS0_ADDRESS if row < 486 else SS1_ADDRESS,
         "role": "WRITE_DW header" if row % 2 == 0 else "data",
         "feature": "ss_override"}
        for row, word in SS_OVERRIDE_ROWS.items()
    ]
    groups = [
        {"id": "fpf-columns", "kind": "direct", "entries": [direct],
         "refusals": [["OPT_ROW_REMAPPER_EN", "ECC unavailable"]]},
        {"id": "ff-chain1", "kind": "ff", "entries": [ff]},
        {"id": "ff-chain2", "kind": "ff", "entries": []},
        {"id": "iff-ss", "kind": "iff", "entries": ss},
        {"id": "iff-retarget-p2p", "kind": "iff_patch", "entries": []},
    ]
    payload = {
        "bdf": "0000:01:00.0", "source_sha256": digest,
        "iff_start": 488, "free_rows": 187,
        "groups": groups, "selected": ["ecc", "ss_override"],
        "features": [{"name": "ecc", "status": "ready"}],
        "requested_features": None, "refusals": ["policy unknown"],
    }
    return payload, rows


class MasterPlanTests(unittest.TestCase):
    def test_digest_bound_group_review_keeps_refusals_and_denies_authority(self):
        payload, rows = fixture()
        result = review_master_plan(payload, rows, trusted_rows=[True] * 512)
        self.assertEqual(result["source_refusals"], ["policy unknown"])
        self.assertEqual(result["groups"][0]["refusals"][0][0], "OPT_ROW_REMAPPER_EN")
        self.assertEqual([x["id"] for x in result["groups"]],
                         [g["id"] for g in payload["groups"]])
        self.assertFalse(result["exact_current_planning_eligible"])
        self.assertFalse(result["execution_eligible"])
        self.assertEqual(result["untrusted_referenced_or_iff_rows"], [])

    def test_untrusted_iff_tail_is_explicit(self):
        payload, rows = fixture()
        trust = [True] * 512
        trust[488:] = [False] * 24
        result = review_master_plan(payload, rows, trusted_rows=trust)
        self.assertEqual(result["untrusted_referenced_or_iff_rows"], list(range(488, 512)))

    def test_rejects_digest_free_count_or_direct_column_mismatch(self):
        payload, rows = fixture()
        bad = copy.deepcopy(payload)
        bad["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(MasterPlanError, "digest"):
            review_master_plan(bad, rows, trusted_rows=[True] * 512)
        bad = copy.deepcopy(payload)
        bad["free_rows"] = 188
        with self.assertRaisesRegex(MasterPlanError, "free-row"):
            review_master_plan(bad, rows, trusted_rows=[True] * 512)
        bad = copy.deepcopy(payload)
        bad["groups"][0]["entries"][0]["rchk_columns"] = [220]
        with self.assertRaisesRegex(MasterPlanError, "RCHK"):
            review_master_plan(bad, rows, trusted_rows=[True] * 512)

    def test_selected_direct_bits_rebase_sequentially_within_group(self):
        payload, rows = fixture()
        payload["groups"][0]["entries"].append({
            "kind": "direct", "row": 6, "rows": [6, 7],
            "field": "OPT_SM_SPEED_SELECT_DP_CONTROL",
            "delta_bit": 27, "undo_bit": 27,
            "rchk_columns": [219, 218],
            "before": 1 << 28, "after": (1 << 28) | (1 << 27),
        })
        payload["groups"][0]["entries"].append({
            "kind": "direct", "row": 2, "rows": [2, 3],
            "field": "OPT_SM_TTU_EN_CONTROL",
            "delta_bit": 21, "undo_bit": 21,
            "rchk_columns": [85, 84],
            "before": 0, "after": 1 << 21,
        })
        result = review_master_plan(payload, rows, trusted_rows=[True] * 512)
        self.assertEqual(len(result["groups"][0]["entries"]), 3)
        invalid = copy.deepcopy(payload)
        invalid["groups"][0]["entries"][1]["before"] = 0
        with self.assertRaisesRegex(MasterPlanError, "baseline"):
            review_master_plan(invalid, rows, trusted_rows=[True] * 512)

    def test_optional_column_group_rebases_from_original_main(self):
        payload, rows = fixture()
        payload["groups"].insert(1, {
            "id": "fpf-extra-opengl", "kind": "direct", "entries": [{
                "kind": "direct", "row": 6, "rows": [6, 7],
                "field": "OPT_OPENGL_EN", "delta_bit": 18,
                "undo_bit": 19, "rchk_columns": [210, 211],
                "before": 0, "after": 1 << 18,
            }],
        })
        result = review_master_plan(payload, rows, trusted_rows=[True] * 512)
        self.assertEqual(result["groups"][1]["entries"][0]["before"], 0)

    def test_rejects_partial_ss_tuple_and_occupied_append(self):
        payload, rows = fixture()
        bad = copy.deepcopy(payload)
        bad["groups"][3]["entries"].pop()
        with self.assertRaisesRegex(MasterPlanError, "four ordered"):
            review_master_plan(bad, rows, trusted_rows=[True] * 512)
        bad = copy.deepcopy(payload)
        bad["groups"][1]["entries"][0]["row"] = 300
        with self.assertRaisesRegex(MasterPlanError, "occupied"):
            review_master_plan(bad, rows, trusted_rows=[True] * 512)

    def test_synthetic_zero_record_is_visible_and_ineligible(self):
        payload, rows = fixture()
        payload["groups"][1]["entries"].append({
            "kind": "ff", "row": None, "chain": 1, "block": 26,
            "before": 0, "after": 0, "word": (26 << 6) | 1,
            "synthetic": True, "zero_record": True,
        })
        result = review_master_plan(payload, rows, trusted_rows=[True] * 512)
        self.assertEqual(result["synthetic_whole_block_zero_records"],
                         [{"chain": 1, "block": 26}])
        self.assertFalse(result["groups"][1]["entries"][1]["execution_eligible"])

    def test_strict_json_rejects_duplicate_members_and_trust_guessing(self):
        payload, rows = fixture()
        with self.assertRaisesRegex(MasterPlanError, "trust"):
            review_master_plan(payload, rows, trusted_rows=[])
        encoded = json.dumps(payload).replace('"bdf":', '"bdf": "0000:02:00.0", "bdf":', 1)
        with self.assertRaises(ValueError):
            review_master_plan(encoded, rows, trusted_rows=[True] * 512)

    def test_cli_bin_main_explicit_trust_and_no_default_trust(self):
        payload, rows = fixture()
        tool = Path(__file__).resolve().parents[1] / "tools/170hx_console_master_plan_review.py"
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            plan = base / "plan.json"
            main = base / "main.bin"
            trust = base / "trust.json"
            output = base / "review.json"
            plan.write_text(json.dumps(payload), encoding="utf-8")
            main.write_bytes(struct.pack("<512I", *rows))
            trust.write_text(json.dumps([True] * 512), encoding="utf-8")
            command = [sys.executable, "-B", str(tool), "--plan", str(plan),
                       "--main", str(main), "--trusted-rows", str(trust),
                       "--output", str(output)]
            completed = subprocess.run(command, capture_output=True, text=True,
                                       check=False)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(json.loads(output.read_text())["execution_eligible"])
            missing_trust = subprocess.run(command[:-4], capture_output=True,
                                           text=True, check=False)
            self.assertEqual(missing_trust.returncode, 2)
            self.assertIn("--trusted-rows", missing_trust.stderr)

    def test_cli_complete_json_map_and_binary_trust(self):
        payload, rows = fixture()
        tool = Path(__file__).resolve().parents[1] / "tools/170hx_console_master_plan_review.py"
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            plan = base / "plan.json"
            main = base / "main.json"
            trust = base / "trust.bin"
            plan.write_text(json.dumps(payload), encoding="utf-8")
            main.write_text(json.dumps({"rows": {str(i): f"0x{value:08x}"
                                                     for i, value in enumerate(rows)}}),
                            encoding="utf-8")
            trust.write_bytes(bytes([1] * 488 + [0] * 24))
            command = [sys.executable, "-B", str(tool), "--plan", str(plan),
                       "--main", str(main), "--trusted-rows", str(trust)]
            completed = subprocess.run(command, capture_output=True, text=True,
                                       check=False)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(json.loads(completed.stdout)["untrusted_referenced_or_iff_rows"],
                             list(range(488, 512)))
            incomplete = {"rows": {str(i): rows[i] for i in range(511)}}
            main.write_text(json.dumps(incomplete), encoding="utf-8")
            refused = subprocess.run(command, capture_output=True, text=True,
                                     check=False)
            self.assertEqual(refused.returncode, 2)
            self.assertIn("missing row", refused.stderr)


if __name__ == "__main__":
    unittest.main()
