#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded regression cases for untrusted numeric tokens in format imports."""

import unittest

import xray_format_ir as ir


class NumericTokenLimitsTests(unittest.TestCase):
    def test_raw_json_large_integer_is_controlled_format_error(self):
        value = b'{"ff_rows":{"222":' + b"9" * 5000 + b"}}"
        with self.assertRaisesRegex(ir.FormatIRError, "integer token is too long"):
            ir.parse_ffcalc_snapshot(value)

    def test_mapping_large_ffcalc_value_is_controlled_format_error(self):
        value = {"ff_rows": {"222": "9" * 5000}}
        with self.assertRaisesRegex(ir.FormatIRError, "numeric token is too long"):
            ir.parse_ffcalc_snapshot(value)

    def test_mapping_large_ffcalc_row_key_is_controlled_format_error(self):
        value = {"ff_rows": {"9" * 5000: "0"}}
        with self.assertRaisesRegex(ir.FormatIRError, "numeric token is too long"):
            ir.parse_ffcalc_snapshot(value)

    def test_mapping_large_shared_row_index_is_controlled_format_error(self):
        value = {"rows": {"9" * 5000: "0"}}
        with self.assertRaisesRegex(ir.FormatIRError, "numeric token is too long"):
            ir.parse_pico_console_dump(value, bound=False)

    def test_json_duplicate_keys_remain_refused(self):
        with self.assertRaisesRegex(ir.FormatIRError, "duplicate key"):
            ir.strict_json_loads('{"x":1,"x":2}')


if __name__ == "__main__":
    unittest.main()
