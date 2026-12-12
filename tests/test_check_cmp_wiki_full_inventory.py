# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline tests for the dated full CMP Wiki metadata watch."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import check_cmp_wiki_full_inventory as watch


def small_pins():
    return {
        "schema": watch.SCHEMA,
        "source": watch.wiki.API_URL,
        "scope": [0, 6],
        "captured_utc": "2026-12-12T00:31:16Z",
        "snapshot_manifest_sha256": "a" * 64,
        "authority": {"imported_claims": False, "execution_authorized": False},
        "page_count": 2,
        "pages": [
            {
                "pageid": 1,
                "ns": 0,
                "title": "Main Page",
                "url": "https://cmp.wiki/wiki/Main_Page",
                "revision_id": 10,
                "last_edit_utc": "2026-12-11T00:00:00Z",
            },
            {
                "pageid": 2,
                "ns": 6,
                "title": "File:Map.txt",
                "url": "https://cmp.wiki/wiki/File:Map.txt",
                "revision_id": 11,
                "last_edit_utc": "2026-12-11T00:00:01Z",
                "upload": {
                    "sha1": "b" * 40,
                    "size": 42,
                    "url": "https://cmp.wiki/w/images/f/f1/Map.txt",
                    "timestamp": "2026-12-10T00:00:00Z",
                },
            },
        ],
    }


def current(pins):
    discovered = [
        {key: page[key] for key in ("pageid", "ns", "title")} for page in pins["pages"]
    ]
    metadata = {
        page["pageid"]: {
            key: page[key]
            for key in ("pageid", "ns", "title", "url", "revision_id", "last_edit_utc")
        }
        for page in pins["pages"]
    }
    uploads = {2: {"status": "metadata-only", **pins["pages"][1]["upload"]}}
    return discovered, metadata, uploads


class FullWatchTests(unittest.TestCase):
    def test_real_pins_are_static_and_complete(self):
        pins = watch.load_pins()
        self.assertEqual(pins["page_count"], 456)
        self.assertEqual(sum(page["ns"] == 0 for page in pins["pages"]), 418)
        self.assertEqual(sum(page["ns"] == 6 for page in pins["pages"]), 38)
        self.assertEqual(
            pins["snapshot_manifest_sha256"],
            "f581263f3486c2e1c6b071081a9bea24326fb92eff87e50c0b2b0a4e28636dc1",
        )

    def test_pins_reject_duplicates_bad_time_and_upload(self):
        pins = small_pins()
        watch.validate_pins(pins)
        duplicate = copy.deepcopy(pins)
        duplicate["pages"][1]["pageid"] = 1
        with self.assertRaises(watch.PinsError):
            watch.validate_pins(duplicate)
        bad_time = copy.deepcopy(pins)
        bad_time["pages"][0]["last_edit_utc"] = "2026-02-31T00:00:00Z"
        with self.assertRaises(watch.PinsError):
            watch.validate_pins(bad_time)
        bad_upload = copy.deepcopy(pins)
        bad_upload["pages"][1]["upload"]["sha1"] = "x" * 40
        with self.assertRaises(watch.PinsError):
            watch.validate_pins(bad_upload)

    def test_duplicate_json_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pins.json"
            path.write_text('{"schema":"a","schema":"b"}')
            with self.assertRaises(watch.PinsError):
                watch.load_pins(path)

    def test_no_change_and_distinct_revision_upload_drift(self):
        pins = small_pins()
        discovered, metadata, uploads = current(pins)
        same = watch.compare(pins, discovered, metadata, uploads)
        self.assertTrue(all(not values for values in same.values()))
        metadata[1]["revision_id"] = 12
        uploads[2]["sha1"] = "c" * 40
        drift = watch.compare(pins, discovered, metadata, uploads)
        self.assertEqual([item["pageid"] for item in drift["revision_changed"]], [1])
        self.assertEqual([item["pageid"] for item in drift["upload_changed"]], [2])

    def test_new_missing_and_identity_are_distinct(self):
        pins = small_pins()
        discovered, metadata, uploads = current(pins)
        discovered.pop(0)
        metadata.pop(1)
        discovered[0]["title"] = "File:Renamed.txt"
        metadata[2]["title"] = "File:Renamed.txt"
        discovered.append({"pageid": 3, "ns": 0, "title": "New"})
        metadata[3] = {
            "pageid": 3,
            "ns": 0,
            "title": "New",
            "url": "https://cmp.wiki/wiki/New",
            "revision_id": 13,
            "last_edit_utc": "2026-12-12T00:00:00Z",
        }
        drift = watch.compare(pins, discovered, metadata, uploads)
        self.assertEqual([item["pageid"] for item in drift["new_pages"]], [3])
        self.assertEqual([item["pageid"] for item in drift["missing_pages"]], [1])
        self.assertEqual([item["pageid"] for item in drift["identity_changed"]], [2])

    def test_incomplete_live_metadata_is_error(self):
        pins = small_pins()
        discovered, metadata, uploads = current(pins)
        metadata.pop(1)
        with self.assertRaises(watch.wiki.ScrapeError):
            watch.compare(pins, discovered, metadata, uploads)

    def test_run_reports_error_without_claiming_no_change(self):
        client = watch.wiki.WikiClient(fetcher=lambda *_: None)
        with mock.patch.object(
            watch,
            "collect_current",
            side_effect=watch.wiki.ScrapeError("remote failed"),
        ):
            result, exit_code = watch.run(client, small_pins())
        self.assertEqual(exit_code, 2)
        self.assertEqual(result["status"], "error")

    def test_validate_only_cli_makes_no_network_call(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pins.json"
            path.write_text(json.dumps(small_pins()))
            with (
                mock.patch.object(watch, "collect_current") as network,
                mock.patch("builtins.print"),
            ):
                exit_code = watch.main(["--pins", str(path), "--validate-only"])
            self.assertEqual(exit_code, 0)
            network.assert_not_called()


if __name__ == "__main__":
    unittest.main()
