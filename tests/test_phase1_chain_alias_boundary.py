#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A decoded chain claim must have one unambiguous logical key per field."""

import json
import unittest

from tests.test_format_ir import cmp_dump
from xray_format_ir import FormatIRError, parse_cmpglitch_dump


class ChainAliasBoundaryTests(unittest.TestCase):
    def test_conflicting_chain_alias_cannot_be_overwritten_to_claim_b3(self):
        source = cmp_dump()
        source["chains"] = {
            "0x1": {"7": "0x0000"},
            "1": {"7": "0x1234"},
        }
        for producer in ("CMPGlitch", "ga100-ff-tools"):
            with self.subTest(producer=producer):
                with self.assertRaisesRegex(FormatIRError, "repeats logical chain 1"):
                    parse_cmpglitch_dump(json.dumps(source).encode("utf-8"), producer)

    def test_conflicting_block_alias_cannot_be_overwritten_to_claim_b3(self):
        source = cmp_dump()
        source["chains"] = {
            "1": {"0x7": "0x0000", "7": "0x1234"},
        }
        with self.assertRaisesRegex(FormatIRError, "logical chain/block 1/7"):
            parse_cmpglitch_dump(source)

    def test_identical_aliases_are_ambiguous_but_canonical_claim_survives(self):
        source = cmp_dump()
        source["chains"] = {
            "0x1": {"7": "0x1234"},
            "1": {"7": "0x1234"},
        }
        with self.assertRaisesRegex(FormatIRError, "repeats logical chain 1"):
            parse_cmpglitch_dump(source)

        source["chains"] = {"1": {"7": "0x1234"}}
        parsed = parse_cmpglitch_dump(json.dumps(source).encode("utf-8"))
        self.assertIn("B0", parsed.roundtrip_levels)
        self.assertIn("B3", parsed.roundtrip_levels)
        self.assertEqual(parsed.to_source_document(), source)


if __name__ == "__main__":
    unittest.main()
