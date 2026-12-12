# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unknown protected columns cannot receive a typed-complete claim."""

import unittest

from tests.test_ga100_binary_boundaries import plan
from xray_ga100_artifacts import parse_ga100pln


class RchkExtraBoundaryTests(unittest.TestCase):
    def test_extra_protected_column_withholds_typed_complete(self):
        required = (2 * 32 + 20, 2 * 32 + 21)
        complete = parse_ga100pln(plan(rchk=list(required)))
        self.assertTrue(complete["verification"]["typed_adjacent_rchk_complete"])

        extra_column = 48 * 32 + 4
        with_extra = parse_ga100pln(plan(rchk=[*required, extra_column]))
        card = with_extra["cards"][0]
        self.assertEqual(card["rchk"]["extra_protected_columns"], [extra_column])
        self.assertFalse(card["rchk"]["typed_complete"])
        self.assertFalse(with_extra["verification"]["typed_adjacent_rchk_complete"])
        self.assertFalse(with_extra["authority"]["execution_eligible"])


if __name__ == "__main__":
    unittest.main()
