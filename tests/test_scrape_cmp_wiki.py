# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline contract tests for the revision-bound CMP Wiki archiver."""

import hashlib
import importlib.util
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "scrape_cmp_wiki.py"
SPEC = importlib.util.spec_from_file_location("scrape_cmp_wiki", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load CMP Wiki scraper module")
wiki = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wiki)


def document(*pages):
    return {"batchcomplete": True, "query": {"pages": list(pages)}}


def discovered(pageid=1, title="Main", ns=0):
    return {"pageid": pageid, "ns": ns, "title": title}


def metadata(pageid=1, title="Main", revid=11, content="Example"):
    return {
        **discovered(pageid, title),
        "revision_id": revid,
        "last_edit_utc": "2026-12-11T12:00:00Z",
        "url": f"https://cmp.wiki/wiki/{title}",
        "expected_length": len(content.encode("utf-8")),
    }


class ApiStub:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def api(self, params):
        self.calls.append(params)
        value = self.replies.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


class ScraperTests(unittest.TestCase):
    def test_namespace_continuation_and_duplicates(self):
        first = {
            "batchcomplete": True,
            "continue": {"apcontinue": "B", "continue": "-||"},
            "query": {"allpages": [discovered(1, "A")]},
        }
        second = {"batchcomplete": True, "query": {"allpages": [discovered(2, "B")]}}
        client = ApiStub([first, second])
        self.assertEqual(
            [1, 2], [p["pageid"] for p in wiki.discover_namespace(client, 0)]
        )
        self.assertEqual("B", client.calls[1]["apcontinue"])
        with self.assertRaisesRegex(wiki.ScrapeError, "duplicate"):
            wiki.discover_namespace(
                ApiStub(
                    [
                        first,
                        {
                            "batchcomplete": True,
                            "query": {"allpages": [discovered(1, "B")]},
                        },
                    ]
                ),
                0,
            )

    def test_namespace_continuation_loop_and_wrong_namespace(self):
        same = {
            "batchcomplete": True,
            "continue": {"apcontinue": "X", "continue": "-||"},
            "query": {"allpages": []},
        }
        with self.assertRaisesRegex(wiki.ScrapeError, "looped"):
            wiki.discover_namespace(ApiStub([same, same]), 0)
        with self.assertRaisesRegex(wiki.ScrapeError, "malformed"):
            wiki.discover_namespace(
                ApiStub(
                    [
                        {
                            "batchcomplete": True,
                            "query": {"allpages": [discovered(1, "File:X", 6)]},
                        }
                    ]
                ),
                0,
            )

    def test_latest_metadata_uses_multi_page_compatible_api(self):
        pages = [discovered(1, "A"), discovered(2, "B")]

        def revision(page):
            return {
                **page,
                "lastrevid": page["pageid"] + 10,
                "length": 1,
                "fullurl": "https://cmp.wiki/wiki/" + page["title"],
                "revisions": [
                    {"revid": page["pageid"] + 10, "timestamp": "2026-12-11T12:00:00Z"}
                ],
            }

        client = ApiStub([document(*(revision(p) for p in pages))])
        result = wiki.latest_metadata(client, pages)
        self.assertEqual({1, 2}, set(result))
        self.assertNotIn("rvlimit", client.calls[0])
        self.assertEqual(1, result[1]["expected_length"])

    def test_exact_revision_rejects_missing_and_short_content(self):
        meta = metadata(content="ABC")
        body: dict[str, Any] = {
            "pageid": 1,
            "ns": 0,
            "title": "Main",
            "revisions": [
                {
                    "revid": 11,
                    "timestamp": meta["last_edit_utc"],
                    "slots": {"main": {"contentmodel": "wikitext", "content": "AB"}},
                }
            ],
        }
        with self.assertRaisesRegex(wiki.ScrapeError, "byte length"):
            wiki.exact_contents(ApiStub([document(body)]), [meta])
        with self.assertRaisesRegex(wiki.ScrapeError, "omitted"):
            wiki.exact_contents(ApiStub([document()]), [meta])
        body["revisions"][0]["slots"]["main"].pop("content")
        with self.assertRaisesRegex(wiki.ScrapeError, "main-slot"):
            wiki.exact_contents(ApiStub([document(body)]), [meta])

    def test_403_and_414_split_without_ignoring_single_failure(self):
        class Split:
            def __init__(self, code):
                self.code = code
                self.calls = []

            def api(self, params):
                ids = params["pageids"].split("|")
                self.calls.append(ids)
                if len(ids) > 1:
                    raise wiki.WikiHTTPError(self.code, "batch rejected")
                return document({"pageid": int(ids[0])})

        for code in (403, 414):
            client = Split(code)
            result = wiki._split_query(client, "pageids", [1, 2, 3], {})
            self.assertEqual([1, 2, 3], [p["pageid"] for p in result])
            self.assertGreater(len(client.calls), 3)

            class RejectOne:
                def __init__(self, status):
                    self.status = status

                def api(self, _params):
                    raise wiki.WikiHTTPError(self.status, "singleton rejected")

            with self.assertRaises(wiki.WikiHTTPError):
                wiki._split_query(RejectOne(code), "pageids", [1], {})

    def test_bounded_transport_retry_and_json_truncation(self):
        calls = []

        def fetch(_url, _timeout, _max):
            calls.append(1)
            if len(calls) == 1:
                raise urllib.error.URLError("temporary")
            if len(calls) == 2:
                raise wiki.WikiHTTPError(503, "temporary")
            return b'{"ready":true}', wiki.API_URL, 200

        client = wiki.WikiClient(
            interval=0, attempts=3, fetcher=fetch, sleeper=lambda _: None
        )
        self.assertEqual({"ready": True}, client.get_json(wiki.API_URL))
        self.assertEqual(3, client.requests)
        with self.assertRaisesRegex(wiki.ScrapeError, "invalid UTF-8/JSON"):
            wiki._json_bytes(b'{"page":')
        with self.assertRaisesRegex(wiki.ScrapeError, "duplicate JSON key"):
            wiki._json_bytes(b'{"a":1,"a":2}')

    def test_api_maxlag_retries_and_external_redirect_rejected(self):
        replies = [b'{"error":{"code":"maxlag"}}', b'{"batchcomplete":true}']

        def fetch(_url, _timeout, _max):
            return replies.pop(0), wiki.API_URL, 200

        client = wiki.WikiClient(
            interval=0, attempts=2, fetcher=fetch, sleeper=lambda _: None
        )
        self.assertEqual({"batchcomplete": True}, client.api({"action": "query"}))
        self.assertEqual(2, client.requests)
        with self.assertRaisesRegex(wiki.ScrapeError, "outside"):
            wiki._StrictRedirect().redirect_request(
                None, None, 302, "Found", {}, "https://example.org/file"
            )

    def test_resume_revalidates_current_and_superseded_revision(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            old = metadata(revid=11, content="ABC")
            wiki._store_page(root, old, "wikitext", b"ABC")
            self.assertIsNotNone(wiki._captured_page(root, old))
            new = metadata(revid=12, content="ABD")
            self.assertIsNone(wiki._captured_page(root, new))
            (root / "pages/000001/11.wikitext").write_bytes(b"BAD")
            with self.assertRaisesRegex(wiki.ScrapeError, "hash differs"):
                wiki._captured_page(root, new)

    def test_cargo_must_match_five_table_index(self):
        names = sorted(wiki.EXPECTED_CARGO_TABLES)
        stamp = "2026-12-11T14:40:12Z"
        tables = [
            {
                "table": name,
                "url": f"https://cmp.wiki/data/{name}.json",
                "count": 0,
                "fields": ["id"],
            }
            for name in names
        ]
        index = {"generated": stamp, "license": "CC BY-SA 4.0", "tables": tables}

        class CargoClient:
            def __init__(self, broken):
                self.broken = broken

            def get_bytes(self, url, _maximum):
                if url == wiki.DATA_INDEX_URL:
                    return json.dumps(index).encode()
                table = url.rsplit("/", 1)[-1].removesuffix(".json")
                result = {
                    "table": table,
                    "generated": stamp,
                    "license": "CC BY-SA 4.0",
                    "fields": ["id"],
                    "count": 0,
                    "rows": [],
                }
                if self.broken and table == names[0]:
                    result["count"] = 1
                return json.dumps(result).encode()

        with tempfile.TemporaryDirectory() as name:
            result = wiki._download_cargo(CargoClient(False), Path(name))
            self.assertEqual(5, len(result["tables"]))
        failure = self.assertRaisesRegex(wiki.ScrapeError, "differs from index")
        with tempfile.TemporaryDirectory() as name, failure:
            wiki._download_cargo(CargoClient(True), Path(name))

    def test_attachment_bytes_match_imageinfo_and_cached_tamper_fails(self):
        payload = b"local attachment evidence\n"
        info = {
            "status": "metadata-only",
            "size": len(payload),
            "sha1": hashlib.sha1(payload, usedforsecurity=False).hexdigest(),
            "url": "https://cmp.wiki/w/images/a/aa/evidence.txt",
        }

        class FileClient:
            calls = 0

            def get_bytes(self, _url, _maximum):
                self.calls += 1
                return payload

        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            client = FileClient()
            entry = wiki._download_file(client, root, 6, info)
            self.assertEqual(hashlib.sha256(payload).hexdigest(), entry["sha256"])
            self.assertEqual(entry, wiki._download_file(client, root, 6, info))
            self.assertEqual(1, client.calls)
            (root / entry["path"]).write_bytes(b"corrupt")
            with self.assertRaisesRegex(wiki.ScrapeError, "size differs"):
                wiki._download_file(client, root, 6, info)

    def test_capture_resume_links_are_revision_keyed_and_verify_incomplete(self):
        class LocalClient:
            requests = 0

        with tempfile.TemporaryDirectory() as name:
            root = Path(name) / "archive"
            current = metadata(revid=11, content="https://example.test/one")

            def fake_discover(_client, ns):
                return [discovered()] if ns == 0 else []

            def fake_metadata(_client, _pages):
                return {1: current}

            def fake_contents(_client, _pages):
                return {
                    1: (
                        {"contentmodel": "wikitext"},
                        (
                            "https://example.test/one"
                            if current["revision_id"] == 11
                            else "https://example.test/two"
                        ).encode(),
                    )
                }

            with (
                mock.patch.object(wiki, "discover_namespace", fake_discover),
                mock.patch.object(wiki, "latest_metadata", fake_metadata),
                mock.patch.object(wiki, "exact_contents", fake_contents),
            ):
                first, status = wiki.capture(
                    LocalClient(), root, stability_check=False, include_cargo=False
                )
                self.assertEqual(2, status)
                first_path = first["outbound_links_path"]
                current = metadata(revid=12, content="https://example.test/two")
                second, status = wiki.capture(
                    LocalClient(),
                    root,
                    resume=True,
                    stability_check=False,
                    include_cargo=False,
                )
                self.assertEqual(2, status)
                self.assertNotEqual(first_path, second["outbound_links_path"])
                self.assertTrue((root / first_path).exists())
                self.assertEqual("verified-incomplete", wiki.verify(root)[0]["status"])
                self.assertEqual(2, wiki.verify(root)[1])
                (root / second["outbound_links_path"]).write_text("tampered\n")
                self.assertEqual("failed", wiki.verify(root)[0]["status"])

    def test_capture_detects_upload_drift_without_page_revision_change(self):
        page = discovered(7, "File:Board.png", 6)
        current = {**metadata(7, "File:Board.png", 17, "File"), "ns": 6}

        def fake_discover(_client, namespace):
            return [page] if namespace == 6 else []

        def fake_metadata(_client, pages):
            self.assertEqual([page], pages)
            return {7: current}

        def fake_contents(_client, pages):
            self.assertEqual([current], pages)
            return {7: ({"contentmodel": "wikitext"}, b"File")}

        for upload_changed in (False, True):
            with self.subTest(upload_changed=upload_changed):
                observations = [
                    {"status": "no-upload"},
                    (
                        {"status": "metadata-only", "sha1": "0" * 40}
                        if upload_changed
                        else {"status": "no-upload"}
                    ),
                ]

                def fake_file_metadata(_client, pages):
                    self.assertEqual([page], pages)
                    return {7: observations.pop(0)}

                class LocalClient:
                    requests = 0

                with tempfile.TemporaryDirectory() as name:
                    with (
                        mock.patch.object(wiki, "discover_namespace", fake_discover),
                        mock.patch.object(wiki, "latest_metadata", fake_metadata),
                        mock.patch.object(wiki, "exact_contents", fake_contents),
                        mock.patch.object(wiki, "file_metadata", fake_file_metadata),
                    ):
                        report, status = wiki.capture(
                            LocalClient(), Path(name) / "archive", include_cargo=False
                        )
                self.assertEqual(2, status)  # Cargo was explicitly skipped.
                self.assertEqual([], observations)
                self.assertEqual([], report["errors"])
                self.assertEqual(
                    ["file 7 upload metadata changed during capture"]
                    if upload_changed
                    else [],
                    report["drift"],
                )

    def test_complete_verify_binds_file_metadata_to_file_pages(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name) / "archive"
            pages = [
                wiki._store_page(root, metadata(), "wikitext", b"Example"),
                wiki._store_page(
                    root,
                    {
                        **metadata(
                            pageid=2, title="File:Missing", revid=12, content="File"
                        ),
                        "ns": 6,
                    },
                    "wikitext",
                    b"File",
                ),
            ]
            stamp = "2026-12-12T12:00:00Z"
            folder = "data/20261212T120000Z"
            names = sorted(wiki.EXPECTED_CARGO_TABLES)
            index = {
                "generated": stamp,
                "license": "CC BY-SA 4.0",
                "tables": [
                    {
                        "table": table,
                        "url": f"https://cmp.wiki/data/{table}.json",
                        "count": 0,
                        "fields": ["id"],
                    }
                    for table in names
                ],
            }
            index_raw = json.dumps(index).encode()
            wiki._immutable_bytes(root / folder / "index.json", index_raw)
            tables = []
            for table in names:
                raw = json.dumps(
                    {
                        "table": table,
                        "generated": stamp,
                        "license": "CC BY-SA 4.0",
                        "fields": ["id"],
                        "count": 0,
                        "rows": [],
                    }
                ).encode()
                relative = f"{folder}/{table}.json"
                wiki._immutable_bytes(root / relative, raw)
                tables.append(
                    {
                        "table": table,
                        "url": f"https://cmp.wiki/data/{table}.json",
                        "count": 0,
                        "path": relative,
                        "sha256": wiki._sha256(raw),
                        "bytes": len(raw),
                    }
                )
            manifest = {
                "schema": wiki.SCHEMA,
                "status": "complete",
                "pages": pages,
                "summary": {
                    "captured_pages": 2,
                    "discovered_main": 1,
                    "discovered_files": 1,
                    "imageinfo_pages": 1,
                    "downloaded_files": 0,
                    "outbound_links": 0,
                },
                "file_metadata": {"2": {"status": "no-upload"}},
                "cargo": {
                    "index_path": f"{folder}/index.json",
                    "index_sha256": wiki._sha256(index_raw),
                    "index_url": wiki.DATA_INDEX_URL,
                    "generated": stamp,
                    "license": "CC BY-SA 4.0",
                    "tables": tables,
                },
                "errors": [],
                "drift": [],
                "skipped": [],
            }
            wiki._atomic_json(root / "manifest.json", manifest)
            self.assertEqual("verified-complete", wiki.verify(root)[0]["status"])

            # A matching file outside the archive must not satisfy a
            # manifest-controlled Cargo path, even if its digest is correct.
            outside = Path(name) / "outside-index.json"
            outside.write_bytes(index_raw)
            manifest["cargo"]["index_path"] = "../outside-index.json"
            wiki._atomic_json(root / "manifest.json", manifest)
            self.assertIn("Cargo index identity", wiki.verify(root)[0]["error"])
            manifest["cargo"]["index_path"] = f"{folder}/index.json"

            outside_table = Path(name) / "outside-Recipe.json"
            outside_table.write_bytes((root / folder / "Recipe.json").read_bytes())
            recipe = next(
                entry
                for entry in manifest["cargo"]["tables"]
                if entry["table"] == "Recipe"
            )
            recipe["path"] = "../outside-Recipe.json"
            wiki._atomic_json(root / "manifest.json", manifest)
            self.assertIn("Cargo table identity", wiki.verify(root)[0]["error"])
            recipe["path"] = f"{folder}/Recipe.json"

            # Exact lexical paths are still unsafe if a member or parent
            # directory is replaced by a symlink after capture.
            recipe_path = root / folder / "Recipe.json"
            recipe_bytes = recipe_path.read_bytes()
            recipe_path.unlink()
            recipe_path.symlink_to(outside_table)
            wiki._atomic_json(root / "manifest.json", manifest)
            self.assertIn("unsafe", wiki.verify(root)[0]["error"])
            recipe_path.unlink()
            recipe_path.write_bytes(recipe_bytes)
            data_path = root / "data"
            saved_data = root / "data.saved"
            data_path.rename(saved_data)
            data_path.symlink_to(saved_data, target_is_directory=True)
            self.assertIn("unsafe", wiki.verify(root)[0]["error"])
            data_path.unlink()
            saved_data.rename(data_path)
            self.assertEqual("verified-complete", wiki.verify(root)[0]["status"])

            # An intentionally incomplete capture may retain imageinfo for
            # an upload above the download cap without any local file bytes.
            manifest["status"] = "incomplete"
            manifest["file_metadata"]["2"] = {
                "status": "metadata-only",
                "size": wiki.MAX_FILE_BYTES + 1,
                "sha1": "0" * 40,
                "mime": "application/octet-stream",
                "url": "https://cmp.wiki/w/images/a/aa/Large.bin",
                "timestamp": stamp,
            }
            wiki._atomic_json(root / "manifest.json", manifest)
            self.assertEqual("verified-incomplete", wiki.verify(root)[0]["status"])
            manifest["status"] = "complete"
            manifest["file_metadata"]["2"] = {"status": "no-upload"}

            manifest["pages"][1]["ns"] = 99
            manifest["summary"]["discovered_files"] = 0
            manifest["summary"]["imageinfo_pages"] = 0
            manifest["file_metadata"] = {}
            wiki._atomic_json(root / "manifest.json", manifest)
            self.assertEqual("failed", wiki.verify(root)[0]["status"])
            manifest["pages"][1]["ns"] = 6
            manifest["summary"]["discovered_files"] = 1
            manifest["summary"]["imageinfo_pages"] = 1
            manifest["file_metadata"] = {"2": {"status": "no-upload"}}

            manifest["file_metadata"] = {}
            manifest["summary"]["imageinfo_pages"] = 0
            wiki._atomic_json(root / "manifest.json", manifest)
            result, code = wiki.verify(root)
            self.assertEqual(("failed", 2), (result["status"], code))

    def test_imageinfo_refuses_file_page_move_during_fetch(self):
        expected = {"pageid": 7, "ns": 6, "title": "File:Board.png"}
        actual = {
            **expected,
            "imageinfo": [
                {
                    "size": 1,
                    "sha1": "0" * 40,
                    "mime": "image/png",
                    "url": "https://cmp.wiki/w/images/a.png",
                    "timestamp": "2026-12-12T00:00:00Z",
                }
            ],
        }
        self.assertEqual(
            wiki.file_metadata(ApiStub([document(actual)]), [expected])[7]["size"],
            1,
        )
        for mutation in ({"title": "File:Moved.png"}, {"ns": 0}):
            moved = {**actual, **mutation}
            with self.assertRaisesRegex(wiki.ScrapeError, "File-page identity"):
                wiki.file_metadata(ApiStub([document(moved)]), [expected])


if __name__ == "__main__":
    unittest.main()
