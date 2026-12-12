# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline provenance and archive-integrity tests for CMP Wiki Source catalog."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_cmp_wiki_catalog_test", ROOT / "tools" / "catalog_cmp_wiki_sources.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load CMP Wiki source-catalog module")
catalog = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = catalog
SPEC.loader.exec_module(catalog)


class SourceCatalogTests(unittest.TestCase):
    def test_balanced_templates_skip_inactive_markup(self):
        source = (
            "<!-- {{Source|link=https://example.com/hidden}} -->\n"
            "<nowiki>{{Source|link=https://example.com/also-hidden}}</nowiki>\n"
            "<pre>{{Source|link=https://example.com/code}}</pre>\n"
            "A {{Source|handle=Kate|note={{Other|a=b}}|"
            "link=https://discord.com/channels/1/2/3}} B\n"
            "{{Source|date={{{date|2026-11-10}}}|repo=https://github.com/x/y}}\n"
        )
        templates, issues = catalog.source_templates(source)
        self.assertEqual(len(templates), 2)
        self.assertEqual(issues, [])
        self.assertIn("note={{Other|a=b}}", templates[0]["raw_template"])
        self.assertEqual(len(catalog._top_level_parts(templates[1]["body"], "|")), 3)

    def test_unclosed_template_is_reported(self):
        templates, issues = catalog.source_templates(
            "x {{Source|link=https://example.com"
        )
        self.assertEqual(templates, [])
        self.assertEqual(issues[0]["kind"], "unclosed_source_template")

    def test_url_identity_is_conservative(self):
        one = catalog.source_identity("https://discord.com/channels/1/2/3?utm_source=x")
        two = catalog.source_identity("https://discordapp.com/channels/1/2/3")
        self.assertEqual(one, two)
        self.assertEqual(one[0], "discord:1:2:3")
        sha = "a" * 40
        blob = catalog.source_identity(
            f"https://github.com/Org/Repo/blob/{sha}/doc.md#L7"
        )
        self.assertEqual(
            blob, (f"github-blob:org/repo@{sha}:doc.md", "github-blob", False)
        )
        self.assertNotEqual(
            catalog.source_identity("https://github.com/a/b/issues/1#issuecomment-2")[
                0
            ],
            catalog.source_identity("https://github.com/a/b/issues/1#issuecomment-3")[
                0
            ],
        )
        self.assertEqual(catalog.source_identity("no URL")[0], None)

    @staticmethod
    def _fixture(base: Path, status: str = "complete") -> Path:
        archive = base / "archive"
        archive.mkdir()
        pages = []
        contents = [
            "{{Source|handle=Kate|date=2026-11-10|link=https://discord.com/channels/1/2/3}}\n",
            (
                "{{Source|handle=Kate|date=2026-11-10|link=https://discordapp.com/channels/1/2/3}}\n"
                "{{Source|handle=Anon|date=2026-99-99|note=no link yet}}\n"
            ),
        ]
        for pageid, content in enumerate(contents, 1):
            revid = 100 + pageid
            relative = f"pages/{pageid:06d}/{revid}.wikitext"
            location = archive / relative
            location.parent.mkdir(parents=True)
            raw = content.encode("utf-8")
            location.write_bytes(raw)
            pages.append(
                {
                    "pageid": pageid,
                    "ns": 0,
                    "revision_id": revid,
                    "title": f"Page {pageid}",
                    "url": f"https://cmp.wiki/wiki/Page_{pageid}",
                    "last_edit_utc": "2026-12-08T00:00:00Z",
                    "path": relative,
                    "bytes": len(raw),
                    "expected_length": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
        stamp = "2026-12-12T00:00:00Z"
        folder = "data/20261212T000000Z"
        names = ("Confirmation", "Platform", "Recipe", "SellerReport", "Unlocks")
        index = {
            "generated": stamp,
            "license": "CC BY-SA 4.0",
            "tables": [
                {
                    "table": name,
                    "url": f"https://cmp.wiki/data/{name}.json",
                    "count": 0,
                    "fields": ["id"],
                }
                for name in names
            ],
        }
        index_bytes = json.dumps(index).encode("utf-8")
        (archive / folder).mkdir(parents=True)
        (archive / folder / "index.json").write_bytes(index_bytes)
        tables = []
        for name in names:
            relative = f"{folder}/{name}.json"
            raw = json.dumps(
                {
                    "table": name,
                    "generated": stamp,
                    "license": "CC BY-SA 4.0",
                    "fields": ["id"],
                    "count": 0,
                    "rows": [],
                }
            ).encode("utf-8")
            (archive / relative).write_bytes(raw)
            tables.append(
                {
                    "table": name,
                    "url": f"https://cmp.wiki/data/{name}.json",
                    "count": 0,
                    "path": relative,
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "bytes": len(raw),
                }
            )
        (archive / "manifest.json").write_text(
            json.dumps(
                {
                    "schema": catalog.ARCHIVE_SCHEMA,
                    "status": status,
                    "captured_utc": "2026-12-12T00:00:00Z",
                    "license": "CC BY-SA 4.0",
                    "attribution": "cmp.wiki authors",
                    "pages": pages,
                    "summary": {
                        "captured_pages": 2,
                        "discovered_main": 2,
                        "discovered_files": 0,
                        "imageinfo_pages": 0,
                        "downloaded_files": 0,
                        "outbound_links": 0,
                    },
                    "file_metadata": {},
                    "cargo": {
                        "index_path": f"{folder}/index.json",
                        "index_sha256": hashlib.sha256(index_bytes).hexdigest(),
                        "index_url": "https://cmp.wiki/data/index.json",
                        "generated": stamp,
                        "license": "CC BY-SA 4.0",
                        "tables": tables,
                    },
                    "errors": [],
                    "drift": [],
                    "skipped": [],
                }
            ),
            encoding="utf-8",
        )
        return archive

    def test_catalog_dedupes_repeated_report_and_retains_dates(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            archive = self._fixture(base)
            summary, occurrences, sources = catalog.catalog(archive)
            self.assertEqual(summary["pages_cataloged"], 2)
            self.assertEqual(summary["source_template_occurrences"], 3)
            self.assertEqual(summary["distinct_linked_sources"], 1)
            self.assertEqual(summary["duplicate_occurrences"], 1)
            self.assertEqual(summary["repeated_across_pages"], 1)
            self.assertEqual(summary["unlinked_occurrences"], 1)
            self.assertEqual(
                summary["template_issue_counts"]["source_date_malformed"], 1
            )
            self.assertEqual(sources[0]["source_id"], "discord:1:2:3")
            self.assertEqual(sources[0]["distinct_pages"], 2)
            self.assertEqual(
                occurrences[0]["wiki_last_edit_utc"], "2026-12-08T00:00:00Z"
            )
            self.assertEqual(occurrences[0]["source_date"], "2026-11-10")
            output = base / "catalog"
            catalog.write_catalog(output, summary, occurrences, sources)
            self.assertEqual(
                len((output / "occurrences.jsonl").read_text().splitlines()), 3
            )
            self.assertEqual(
                len((output / "sources.jsonl").read_text().splitlines()), 1
            )
            with self.assertRaises(catalog.CatalogError):
                catalog.write_catalog(output, summary, occurrences, sources)

    def test_incomplete_capture_and_tamper_refuse(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            archive = self._fixture(base, status="incomplete")
            with self.assertRaises(catalog.CatalogError):
                catalog.catalog(archive)
            summary, _, _ = catalog.catalog(archive, allow_incomplete=True)
            self.assertEqual(summary["capture_status"], "incomplete")
            page = archive / "pages/000001/101.wikitext"
            page.write_text("tampered", encoding="utf-8")
            with self.assertRaises(catalog.CatalogError):
                catalog.catalog(archive, allow_incomplete=True)

    def test_truncated_456_to_2_complete_manifest_refuses(self):
        """The catalog must not trust a stale complete marker or count."""
        with tempfile.TemporaryDirectory() as temporary:
            archive = self._fixture(Path(temporary))
            manifest_path = archive / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["summary"]["captured_pages"] = 456
            manifest["summary"]["discovered_main"] = 456
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            for allow_incomplete in (False, True):
                with self.assertRaisesRegex(
                    catalog.CatalogError, "archive summary page count differs"
                ):
                    catalog.catalog(archive, allow_incomplete=allow_incomplete)

    def test_conflicting_dates_on_same_immutable_message_are_flagged(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive = self._fixture(Path(temporary))
            path = archive / "pages/000002/102.wikitext"
            raw = path.read_bytes().replace(b"2026-11-10", b"2026-11-11")
            path.write_bytes(raw)
            manifest_path = archive / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["pages"][1]["sha256"] = hashlib.sha256(raw).hexdigest()
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            summary, _, sources = catalog.catalog(archive)
            self.assertEqual(summary["immutable_source_date_conflicts"], 1)
            self.assertTrue(sources[0]["immutable_date_conflict"])
            self.assertEqual(sources[0]["source_dates"], ["2026-11-10", "2026-11-11"])

    def test_snowflake_dates_message_separately_from_wiki_citation(self):
        source_id = "discord:1:2:1558298536813006952"
        self.assertEqual(
            catalog.discord_message_created_utc(source_id),
            "2026-10-10T02:02:02.963Z",
        )
        self.assertIsNone(
            catalog.discord_message_created_utc("discord:1:2:18446744073709551616")
        )
        with tempfile.TemporaryDirectory() as temporary:
            archive = self._fixture(Path(temporary))
            manifest_path = archive / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for index, (old_date, new_date) in enumerate(
                (("2026-11-10", "2026-10-09"), ("2026-11-10", "2026-10-10"))
            ):
                path = archive / manifest["pages"][index]["path"]
                raw = path.read_bytes().replace(b"/1/2/3", b"/1/2/1558298536813006952")
                raw = raw.replace(old_date.encode(), new_date.encode())
                path.write_bytes(raw)
                manifest["pages"][index]["bytes"] = len(raw)
                manifest["pages"][index]["expected_length"] = len(raw)
                manifest["pages"][index]["sha256"] = hashlib.sha256(raw).hexdigest()
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            summary, occurrences, sources = catalog.catalog(archive)
            self.assertEqual(summary["discord_message_sources_with_derived_utc"], 1)
            self.assertEqual(
                summary["discord_message_sources_with_cited_date_over_one_day_away"],
                0,
            )
            self.assertEqual(sources[0]["source_id"], source_id)
            self.assertEqual(
                sources[0]["source_date_day_offsets_from_message_utc"], [-1, 0]
            )
            self.assertEqual(
                [
                    item["source_date_day_offset_from_message_utc"]
                    for item in occurrences
                ],
                [-1, 0, None],
            )


if __name__ == "__main__":
    unittest.main()
