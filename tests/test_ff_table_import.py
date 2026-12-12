# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_ff_table_import", ROOT / "xray_ff_table_import.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load FF table import module")
FF = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = FF
SPEC.loader.exec_module(FF)


def sample(rows=None, command_outside=False):
    if rows is None:
        rows = [
            "0x16B 0x00000681  1       0x01A   0x0000  row 0x147  tpc_gpc3_reconfig",
            "0x16C 0x00001382  2       0x04E   0x0000  (new)       sm_speed",
        ]
    command = "reg w 0x820000 0x2\n" if command_outside else ""
    return (
        "CARD SERIAL (ECID): TEST\n"
        "## FF-TABLE-BEGIN serial=TEST recipe=all  "
        "(data rows: col1=FUSEADDR row, col2=FUSEWDATA record)\n"
        "Final Calculated FF Table\n"
        "row   record       chain   offset  data    supersedes fields\n"
        "--------------------------------------------------------------------------------------------\n"
        + "\n".join(rows)
        + "\n\n2 record(s), rows 0x16B-0x16C  (0 carry preserved live data)\n"
        "## FF-TABLE-END\n" + command
    )


class FFTableImportTests(unittest.TestCase):
    def test_lossless_read_only_projection_and_untrusted_command(self):
        source = b"\xef\xbb\xbf" + sample(command_outside=True).replace(
            "\n", "\r\n"
        ).encode("utf-8")
        parsed = FF.parse_ff_table(source)
        self.assertEqual(parsed.to_source_bytes(), source)
        self.assertEqual(parsed.compatibility, ("B0", "P"))
        self.assertFalse(parsed.execution_eligible)
        self.assertFalse(parsed.complete_post_image)
        self.assertEqual(len(parsed.unknown_physical_rows), 512)
        self.assertEqual(
            [(r.row, r.word) for r in parsed.claimed_rows],
            [(0x16B, 0x00000681), (0x16C, 0x00001382)],
        )
        self.assertEqual(parsed.untrusted_command_lines, ("reg w 0x820000 0x2",))

    def test_duplicate_row_and_out_of_range_row_fail(self):
        source = sample()
        with self.assertRaisesRegex(FF.FFTableError, "duplicate"):
            FF.parse_ff_table(source.replace("0x16C 0x00001382", "0x16B 0x00001382"))
        with self.assertRaisesRegex(FF.FFTableError, "outside"):
            FF.parse_ff_table(source.replace("0x16C 0x00001382", "0x200 0x00001382"))

    def test_historical_producer_bounds_not_universal_geometry(self):
        source = sample()
        boundary = (
            source.replace("0x16B 0x00000681", "0x0DE 0x00000681")
            .replace("0x16C 0x00001382", "0x1E7 0x00001382")
            .replace("rows 0x16B-0x16C", "rows 0x0DE-0x1E7")
        )
        parsed = FF.parse_ff_table(boundary)
        self.assertEqual([row.row for row in parsed.claimed_rows], [222, 487])
        for invalid in ("0x0DD", "0x1E8", "0x006"):
            with (
                self.subTest(row=invalid),
                self.assertRaisesRegex(FF.FFTableError, "producer's 222..487"),
            ):
                FF.parse_ff_table(
                    source.replace("0x16B 0x00000681", invalid + " 0x00000681")
                )

    def test_bad_hex_inconsistent_columns_and_commands_in_table_fail(self):
        source = sample()
        with self.assertRaises(FF.FFTableError):
            FF.parse_ff_table(source.replace("0x00000681", "0x00000GG1"))
        with self.assertRaisesRegex(FF.FFTableError, "disagree"):
            FF.parse_ff_table(source.replace("0x00000681", "0x00000682"))
        with self.assertRaisesRegex(FF.FFTableError, "unrecognized"):
            FF.parse_ff_table(
                source.replace("## FF-TABLE-END", "reg w 0x820000 0x2\n## FF-TABLE-END")
            )

    def test_marker_pair_and_summary_are_mandatory(self):
        source = sample()
        with self.assertRaisesRegex(FF.FFTableError, "marker pair"):
            FF.parse_ff_table(source + source)
        with self.assertRaisesRegex(FF.FFTableError, "summary"):
            FF.parse_ff_table(source.replace("2 record(s)", "1 record(s)"))

    def test_producer_empty_table_is_claim_only(self):
        empty = (
            "## FF-TABLE-BEGIN serial=TEST recipe=all  "
            "(data rows: col1=FUSEADDR row, col2=FUSEWDATA record)\n"
            "Final Calculated FF Table\n"
            "No records needed — target already satisfied.\n"
            "## FF-TABLE-END\n"
        )
        parsed = FF.parse_ff_table(empty)
        self.assertEqual(parsed.claimed_rows, ())
        self.assertEqual(len(parsed.unknown_physical_rows), 512)
        self.assertFalse(parsed.execution_eligible)

    def test_retained_discord_specimen_if_available(self):
        specimen = (
            ROOT.parent
            / "discord-export/1518634379604136178/1518695328008638516/media"
            / "Unbenanntes_Dokument-b4c1bd0a8c91a66c.txt"
        )
        if not specimen.is_file():
            self.skipTest("retained Discord specimen is outside this checkout")
        source = specimen.read_bytes()
        self.assertEqual(
            hashlib.sha256(source).hexdigest(),
            "8e3e0c7997ac3ecd6a5e357cc1ff6dcedbc5c7437f4e07a0c67981948b5d8719",
        )
        parsed = FF.parse_ff_table(source)
        self.assertEqual(parsed.to_source_bytes(), source)
        self.assertEqual(
            [(r.row, r.word) for r in parsed.claimed_rows],
            [(0x16B, 0x00000681), (0x16C, 0x00001382), (0x16D, 0xDD0013C2)],
        )
        self.assertEqual(parsed.unknown_physical_rows, tuple(range(512)))
        self.assertFalse(parsed.execution_eligible)


if __name__ == "__main__":
    unittest.main()
