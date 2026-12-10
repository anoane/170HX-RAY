# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline fail-closed checks for the CMP Wiki API-search discovery adjunct."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_cmp_wiki_discovery_test", ROOT / "tools" / "check_cmp_wiki_discovery.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load CMP Wiki discovery module")
discovery = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = discovery
SPEC.loader.exec_module(discovery)


def result(*titles):
    return {
        "batchcomplete": True,
        "query": {
            "searchinfo": {"totalhits": len(titles)},
            "search": [
                {"ns": 0, "title": title, "pageid": index + 10}
                for index, title in enumerate(titles)
            ],
        },
    }


class CmpWikiDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.pages = discovery.revisions.load_inventory()
        self.root = "Voltage-glitch unlock (GA100VFI)"
        self.baseline = {
            "hits": [
                {"title": self.root, "pageid": 10},
                {"title": "Unlocks", "pageid": 11},
            ]
        }

    def test_exact_pinned_hit_set_means_only_no_api_search_drift(self):
        document, code = discovery.check(
            self.pages, result(self.root, "Unlocks"), self.baseline
        )
        self.assertEqual((document["decision"], code), ("NO_CHANGE", 0))
        self.assertIn("not proof", document["scope_limit"])
        self.assertFalse(any(document["authority"].values()))

    def test_new_page_requires_review_without_importing_claims(self):
        document, code = discovery.check(
            self.pages, result(self.root, "New voltage-glitch page"), self.baseline
        )
        self.assertEqual((document["decision"], code), ("REVIEW_REQUIRED", 1))
        self.assertEqual(document["summary"]["new_candidates"], 1)
        self.assertEqual(
            document["new_candidates"][0]["title"], "New voltage-glitch page"
        )
        self.assertEqual(
            document["new_candidates"][0]["url"],
            "https://cmp.wiki/wiki/New_voltage-glitch_page",
        )
        self.assertFalse(document["authority"]["imported_claims"])

    def test_search_contraction_never_looks_clean(self):
        document, code = discovery.check(self.pages, result(self.root), self.baseline)
        self.assertEqual((document["decision"], code), ("REVIEW_REQUIRED", 1))
        self.assertEqual(document["missing_prior_titles"], ["Unlocks"])

    def test_incomplete_ambiguous_or_damaged_search_fails_closed(self):
        cases = []
        incomplete = result(self.root)
        incomplete["query"]["searchinfo"]["totalhits"] = 2
        cases.append(incomplete)
        continued = result(self.root)
        continued["continue"] = {"sroffset": 1}
        cases.append(continued)
        missing_root = result("Unlocks")
        cases.append(missing_root)
        duplicate = result(self.root, self.root)
        cases.append(duplicate)
        bool_pageid = result(self.root)
        bool_pageid["query"]["search"][0]["pageid"] = True
        cases.append(bool_pageid)
        error = {"error": {"code": "permissiondenied"}}
        cases.append(error)
        for document in cases:
            with self.subTest(document=document), self.assertRaises(
                discovery.SearchError
            ):
                discovery.parse_hits(document)

    def test_bootstrap_is_candidate_only_and_not_a_clean_watch_result(self):
        document = discovery.bootstrap(self.pages, result(self.root, "Unlocks"))
        self.assertEqual(document["decision"], "BASELINE_CANDIDATE_ONLY")
        self.assertEqual(len(document["candidate_baseline"]["hits"]), 2)
        self.assertFalse(document["authority"]["updated_pins"])

    def test_baseline_loader_requires_exact_schema_and_indexed_identities(self):
        candidate = discovery.bootstrap(self.pages, result(self.root, "Unlocks"))[
            "candidate_baseline"
        ]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "pins.json"
            path.write_text(json.dumps(candidate), encoding="utf-8")
            self.assertEqual(
                discovery.load_baseline(path, self.pages)["hits"], candidate["hits"]
            )
            candidate["hits"][1]["title"] = "Unindexed new page"
            path.write_text(json.dumps(candidate), encoding="utf-8")
            with self.assertRaises(discovery.SearchError):
                discovery.load_baseline(path, self.pages)
            path.write_bytes(b" " * (discovery.MAX_BASELINE_BYTES + 1))
            with self.assertRaisesRegex(discovery.SearchError, "size limit"):
                discovery.load_baseline(path, self.pages)

    def test_duplicate_json_keys_are_rejected_at_fetch_boundary(self):
        class FakeResponse:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, _exception_type, _exception, _traceback):
                return False

            def read(self, _limit):
                return b'{"batchcomplete":true,"query":{"searchinfo":{"totalhits":1,"totalhits":2},"search":[]}}'

        with (
            mock.patch.object(
                discovery.urllib.request, "urlopen", return_value=FakeResponse()
            ),
            self.assertRaisesRegex(discovery.SearchError, "duplicate"),
        ):
            discovery.fetch_search(5)

    def test_validate_only_does_not_query(self):
        output = io.StringIO()
        with (
            mock.patch.object(
                discovery, "fetch_search", side_effect=AssertionError("network")
            ),
            redirect_stdout(output),
        ):
            code = discovery.main(["--validate-only"])
        self.assertEqual(code, 0)
        self.assertIn("LOCAL_INPUTS_VALIDATED_ONLY", output.getvalue())
        self.assertIn('"baseline_api_hits": 31', output.getvalue())

    def test_validate_only_requires_baseline_without_network(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(
            discovery, "fetch_search", side_effect=AssertionError("network")
        ), redirect_stdout(output):
            code = discovery.main([
                "--validate-only", "--baseline", str(Path(temporary) / "absent.json")
            ])
        self.assertEqual(code, 3)
        self.assertIn("BASELINE_ERROR", output.getvalue())

    def test_normal_mode_requires_pinned_baseline_before_network(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(
            discovery, "fetch_search", side_effect=AssertionError("network")
        ), redirect_stdout(output):
            code = discovery.main(["--baseline", str(Path(temporary) / "absent.json")])
        self.assertEqual(code, 3)
        self.assertIn("BASELINE_ERROR", output.getvalue())


if __name__ == "__main__":
    unittest.main()
