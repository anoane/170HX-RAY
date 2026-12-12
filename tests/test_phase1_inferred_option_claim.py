#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Producer option claims must agree with the captured FF record image."""

import hashlib
import importlib.util
import unittest
from copy import deepcopy
from pathlib import Path

import xray_format_ir as ir
from tests.native_producer_marker import native_producer_test
from tests.test_format_ir import cmp_dump
from xray_format_ir import FormatIRError, parse_cmpglitch_dump

ROOT = Path(__file__).resolve().parents[1]
PINNED_DUMP_SHA256 = "4d6e703500349171a7b4d582df4a1b51ba40edfd71a6f7d0f5c5a5b2b79e0791"
PRODUCER_COPIES = (
    ROOT.parent / "research-sources/cmpglitch-archive/CMPGlitch/tools/ff_dump.py",
    ROOT.parent / "research-sources/kprinssu-ga100-ff-tools/planner/ff_dump.py",
)


class InferredOptionClaimTests(unittest.TestCase):
    @native_producer_test
    def test_pinned_ff_dump_option_map_matches_importer(self):
        for index, path in enumerate(PRODUCER_COPIES):
            with self.subTest(path=str(path)):
                if not path.is_file():
                    self.skipTest("pinned public ff_dump.py copy is unavailable")
                source = path.read_bytes()
                self.assertEqual(hashlib.sha256(source).hexdigest(), PINNED_DUMP_SHA256)
                spec = importlib.util.spec_from_file_location(
                    "pinned_inferred_ff_dump_%d" % index, path
                )
                if spec is None or spec.loader is None:
                    raise RuntimeError(f"cannot load {path}")
                native = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(native)
                native_map = {
                    name: (chain, low, high)
                    for name, chain, low, high in native.FF_OPTIONS
                }
                self.assertEqual(native_map, ir._PUBLIC_FF_OPTION_SPECS)

    def test_known_values_and_absent_chain_are_checked(self):
        source = cmp_dump()
        source["inferred_ff_options"].update(
            {
                "OPT_FBPA_DISABLE": "0x24680",
                "OPT_PCIE_DEVIDA": None,
            }
        )
        for producer in ("CMPGlitch", "ga100-ff-tools"):
            with self.subTest(producer=producer):
                parsed = parse_cmpglitch_dump(source, producer)
                self.assertIn("B3", parsed.roundtrip_levels)
                self.assertEqual(
                    parsed.metadata["checked_inferred_option_claims"],
                    ["OPT_FBPA_DISABLE", "OPT_GPC_DISABLE", "OPT_PCIE_DEVIDA"],
                )

    def test_contradictory_known_value_cannot_earn_b3(self):
        source = cmp_dump()
        source["inferred_ff_options"]["OPT_FBPA_DISABLE"] = "0x24681"
        for producer in ("CMPGlitch", "ga100-ff-tools"):
            with self.subTest(producer=producer):
                with self.assertRaisesRegex(
                    FormatIRError,
                    "inferred_ff_options.OPT_FBPA_DISABLE disagrees",
                ):
                    parse_cmpglitch_dump(deepcopy(source), producer)

        absent_chain = cmp_dump()
        absent_chain["inferred_ff_options"]["OPT_PCIE_DEVIDA"] = "0x0"
        with self.assertRaisesRegex(FormatIRError, "absent chain 2"):
            parse_cmpglitch_dump(absent_chain)

    def test_unmapped_claim_preserves_rows_but_withholds_b3(self):
        source = cmp_dump()
        source["inferred_ff_options"]["OPT_FUTURE_EXTENSION"] = "0x1"
        parsed = parse_cmpglitch_dump(source)
        self.assertIn("B2", parsed.roundtrip_levels)
        self.assertNotIn("B3", parsed.roundtrip_levels)
        self.assertEqual(
            parsed.metadata["unmapped_inferred_option_claims"],
            ["OPT_FUTURE_EXTENSION"],
        )
        self.assertIn("lack a pinned producer map", " ".join(parsed.projection_losses))

    def test_b3_does_not_imply_complete_native_inferred_container(self):
        source = cmp_dump()
        partial = parse_cmpglitch_dump(source)
        self.assertIn("B3", partial.roundtrip_levels)
        self.assertFalse(partial.metadata["native_inferred_option_shape_complete"])
        self.assertIn("complete 18-field map", " ".join(partial.projection_losses))

        rows = {entry["row"]: int(entry["raw"], 0) for entry in source["rows"]}
        replayed = ir.replay_ff(rows, ir.FF_FIRST, ir.FF_LAST)
        chains: dict[int, int] = {}
        for (chain, block), data in replayed.items():
            chains[chain] = chains.get(chain, 0) | (data << (16 * block))
        source["inferred_ff_options"] = {}
        for name, (chain, low, high) in ir._PUBLIC_FF_OPTION_SPECS.items():
            source["inferred_ff_options"][name] = (
                None
                if chain not in chains
                else "0x%x" % ((chains[chain] >> low) & ((1 << (high - low + 1)) - 1))
            )
        complete = parse_cmpglitch_dump(source)
        self.assertIn("B3", complete.roundtrip_levels)
        self.assertTrue(complete.metadata["native_inferred_option_shape_complete"])
        self.assertNotIn("complete 18-field map", " ".join(complete.projection_losses))


if __name__ == "__main__":
    unittest.main()
