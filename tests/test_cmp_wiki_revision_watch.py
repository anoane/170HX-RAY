# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline regressions for the dated, read-only CMP Wiki revision watch."""

from __future__ import annotations

import importlib.util
import io
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from email.message import Message
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_cmp_wiki_watch_test", ROOT / "tools" / "check_cmp_wiki_revisions.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load CMP Wiki revision-watch module")
wiki = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = wiki
SPEC.loader.exec_module(wiki)


class CmpWikiRevisionWatchTests(unittest.TestCase):
    def setUp(self):
        self.pages = wiki.load_inventory()

    def fake_fetch(self, titles, timeout):
        del timeout
        selected = {page["title"]: page for page in self.pages}
        return {
            "batchcomplete": True,
            "query": {
                "pages": [
                    {
                        "pageid": index + 1,
                        "ns": 0,
                        "title": title,
                        "revisions": [
                            {
                                "revid": selected[title]["revision"],
                                "timestamp": selected[title]["timestamp"],
                            }
                        ],
                    }
                    for index, title in enumerate(titles)
                ]
            },
        }

    def test_inventory_and_clean_read_only_result(self):
        self.assertEqual(len(self.pages), 138)
        report, code = wiki.check(self.pages, fetch=self.fake_fetch)
        self.assertEqual((report["decision"], code), ("NO_CHANGE", 0))
        self.assertEqual(report["summary"]["current"], 138)
        self.assertFalse(any(report["authority"].values()))

    def test_revision_change_and_query_failure_are_distinct(self):
        first_title = self.pages[0]["title"]

        def changed(titles, timeout):
            result = self.fake_fetch(titles, timeout)
            for page in result["query"]["pages"]:
                if page["title"] == first_title:
                    page["revisions"][0]["revid"] += 1
            return result

        report, code = wiki.check(self.pages, fetch=changed)
        self.assertEqual((report["decision"], code), ("REVIEW_REQUIRED", 1))
        self.assertEqual(report["summary"]["changed"], 1)

        def failed(titles, timeout):
            if first_title in titles:
                raise TimeoutError("wiki unreachable")
            return changed(titles, timeout)

        report, code = wiki.check(self.pages, fetch=failed)
        self.assertEqual((report["decision"], code), ("REMOTE_ERROR", 2))
        self.assertIn("TimeoutError", report["results"][0]["reason"])

    def test_edge_403_splits_queries_without_losing_page_identity(self):
        calls = []

        def edge(titles, timeout):
            calls.append(tuple(titles))
            if len(titles) > 5 and self.pages[0]["title"] in titles:
                raise urllib.error.HTTPError(wiki.API_URL, 403, "Forbidden", Message(), None)
            return self.fake_fetch(titles, timeout)

        report, code = wiki.check(self.pages, fetch=edge)
        self.assertEqual((report["decision"], code), ("NO_CHANGE", 0))
        self.assertGreater(len(calls), 4)

        denied_calls = []

        def single_denial(titles, timeout):
            denied_calls.append(tuple(titles))
            if self.pages[0]["title"] in titles:
                raise urllib.error.HTTPError(wiki.API_URL, 403, "Forbidden", Message(), None)
            return self.fake_fetch(titles, timeout)

        report, code = wiki.check(self.pages, fetch=single_denial)
        self.assertEqual((report["decision"], code), ("REMOTE_ERROR", 2))
        self.assertLessEqual(len(denied_calls), 7)
        self.assertIn("not probed", report["results"][-1]["reason"])

    def test_missing_duplicate_redirect_and_incomplete_batches_fail_closed(self):
        scenarios = [
            lambda doc: doc["query"]["pages"].pop(),
            lambda doc: doc["query"]["pages"][1].update(
                pageid=doc["query"]["pages"][0]["pageid"]
            ),
            lambda doc: doc["query"]["pages"][0].update(redirect=True),
            lambda doc: doc.update(batchcomplete=False),
            lambda doc: doc.update(continue_={"rvcontinue": "unseen"}),
        ]
        for mutate in scenarios:
            with self.subTest(mutate=mutate):
                def broken(titles, timeout, mutate=mutate):
                    result = self.fake_fetch(titles, timeout)
                    mutate(result)
                    if "continue_" in result:
                        result["continue"] = result.pop("continue_")
                    return result

                report, code = wiki.check(self.pages, fetch=broken)
                self.assertEqual((report["decision"], code), ("REMOTE_ERROR", 2))
                self.assertEqual(report["summary"]["current"], 0)

    def test_api_duplicate_revision_key_cannot_hide_a_changed_revision(self):
        class FakeResponse:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, _exception_type, _exception, _traceback):
                return False

            def read(self, _limit):
                return (
                    b'{"batchcomplete":true,"query":{"pages":[{"pageid":1,'
                    b'"ns":0,"title":"Unlocks","revisions":[{"revid":999999,'
                    b'"revid":2907,"timestamp":"2026-12-08T21:39:52Z"}]}]}}'
                )

        with (
            mock.patch.object(wiki.urllib.request, "urlopen", return_value=FakeResponse()),
            self.assertRaisesRegex(ValueError, "duplicate wiki API JSON key"),
        ):
            wiki.fetch_batch(["Unlocks"], 5)

    def test_inventory_tampering_and_validate_only_never_query(self):
        source = wiki.SOURCE_PATH.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "wiki.md"
            path.write_text(source.replace(" | 2880 | ", " | 0 | ", 1), encoding="utf-8")
            with self.assertRaises(wiki.InventoryError):
                wiki.load_inventory(path)
            path.write_text(source.replace("2026-12-08T21:11:11Z", "2026-99-99T21:11:11Z", 1), encoding="utf-8")
            with self.assertRaises(wiki.InventoryError):
                wiki.load_inventory(path)
            first_row = next(line for line in source.splitlines() if line.startswith("| ["))
            path.write_text(source + first_row + "\n", encoding="utf-8")
            with self.assertRaises(wiki.InventoryError):
                wiki.load_inventory(path)

        output = io.StringIO()
        with (
            mock.patch.object(wiki, "fetch_batch", side_effect=AssertionError("network")),
            redirect_stdout(output),
        ):
            code = wiki.main(["--validate-only"])
        self.assertEqual(code, 0)
        self.assertIn("INVENTORY_VALIDATED_ONLY", output.getvalue())


if __name__ == "__main__":
    unittest.main()
