#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only API-search discovery adjunct to the pinned CMP Wiki page watch.

Exit 0: exact pinned API hit set matched, or a bootstrap/validate-only read.
Exit 1: the API hit set changed or returned an unindexed page.
Exit 2: API transport/shape/completeness failure.
Exit 3: invalid static inventory.

This API query is not equivalent to the original Special:Search HTML result.
It cannot establish that the 138-page inventory is exhaustive.
"""

from __future__ import annotations

import argparse
import datetime
import importlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
revisions = importlib.import_module("check_cmp_wiki_revisions")

SCHEMA = "170hx-xray-cmp-wiki-api-discovery-v1"
BASELINE_SCHEMA = "170hx-xray-cmp-wiki-api-search-pins-v1"
BASELINE_PATH = Path(__file__).with_name("cmp_wiki_api_search_pins.json")
SEARCH_TEXT = "Voltage-glitch unlock"
SEARCH_LIMIT = 500
MAX_BASELINE_BYTES = 128 * 1024


class SearchError(ValueError):
    """The API discovery result was incomplete or ambiguous."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SearchError(f"duplicate wiki search JSON key: {key}")
        result[key] = value
    return result


def fetch_search(timeout: int = 20) -> dict:
    params = {
        "action": "query",
        "list": "search",
        "srsearch": SEARCH_TEXT,
        "srnamespace": "0",
        "srlimit": str(SEARCH_LIMIT),
        "format": "json",
        "formatversion": "2",
    }
    url = revisions.API_URL + "?" + urllib.parse.urlencode(params)
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme, parsed.netloc, parsed.path) != (
        "https", "cmp.wiki", "/w/api.php"
    ):
        raise SearchError("wiki search origin changed unexpectedly")
    request = urllib.request.Request(url, headers={"User-Agent": revisions.USER_AGENT})
    # Fixed, checked HTTPS origin; only URL-encoded static API parameters.
    with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310
        if response.status != 200:
            raise SearchError("wiki API search returned non-200 status")
        data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise SearchError("wiki API search response exceeds size limit")
    return json.loads(data, object_pairs_hook=_unique_pairs)


def parse_hits(document: dict) -> list[dict]:
    if (
        not isinstance(document, dict)
        or document.get("batchcomplete") is not True
        or "continue" in document
        or "error" in document
        or "warnings" in document
    ):
        raise SearchError("wiki API search is incomplete or returned an error")
    query = document.get("query")
    if not isinstance(query, dict):
        raise SearchError("wiki API search has no query object")
    info = query.get("searchinfo")
    hits = query.get("search")
    if not isinstance(info, dict) or not isinstance(hits, list):
        raise SearchError("wiki API search has no total or results array")
    total = info.get("totalhits")
    if type(total) is not int or not 1 <= total <= SEARCH_LIMIT or total != len(hits):
        raise SearchError("wiki API search total is invalid or truncated")
    seen_titles = set()
    seen_ids = set()
    found = []
    for hit in hits:
        if not isinstance(hit, dict):
            raise SearchError("wiki API search hit is not an object")
        title, pageid = hit.get("title"), hit.get("pageid")
        if (
            hit.get("ns") != 0
            or type(title) is not str
            or not title
            or "|" in title
            or type(pageid) is not int
            or pageid < 1
            or title in seen_titles
            or pageid in seen_ids
        ):
            raise SearchError("wiki API search hit has ambiguous identity")
        seen_titles.add(title)
        seen_ids.add(pageid)
        found.append({
            "title": title,
            "pageid": pageid,
            "url": "https://cmp.wiki/wiki/"
            + urllib.parse.quote(title.replace(" ", "_"), safe="/:()"),
        })
    if "Voltage-glitch unlock (GA100VFI)" not in seen_titles:
        raise SearchError("wiki API search omitted its root page")
    return found


def load_baseline(path: Path, pages: list[dict]) -> dict:
    try:
        with Path(path).open("rb") as stream:
            data = stream.read(MAX_BASELINE_BYTES + 1)
        if len(data) > MAX_BASELINE_BYTES:
            raise SearchError("API-search baseline exceeds size limit")
        value = json.loads(
            data, object_pairs_hook=_unique_pairs
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SearchError(f"cannot read API-search baseline: {exc}") from exc
    if not isinstance(value, dict) or set(value) != {
        "schema", "source", "query", "captured_utc", "hits"
    }:
        raise SearchError("API-search baseline has missing or unknown members")
    if (
        value["schema"] != BASELINE_SCHEMA
        or value["source"] != revisions.SOURCE
        or value["query"] != SEARCH_TEXT
        or not isinstance(value["captured_utc"], str)
        or revisions.UTC_RE.fullmatch(value["captured_utc"]) is None
    ):
        raise SearchError("API-search baseline identity/date differs")
    try:
        datetime.datetime.strptime(value["captured_utc"], "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise SearchError("API-search baseline date is invalid") from exc
    hits = value["hits"]
    if not isinstance(hits, list) or not 1 <= len(hits) <= SEARCH_LIMIT:
        raise SearchError("API-search baseline has no bounded hit list")
    indexed = {page["title"] for page in pages}
    titles = set()
    ids = set()
    for item in hits:
        if (
            not isinstance(item, dict)
            or set(item) != {"title", "pageid"}
            or type(item["title"]) is not str
            or item["title"] not in indexed
            or type(item["pageid"]) is not int
            or item["pageid"] < 1
            or item["title"] in titles
            or item["pageid"] in ids
        ):
            raise SearchError("API-search baseline hit is ambiguous or unindexed")
        titles.add(item["title"])
        ids.add(item["pageid"])
    if "Voltage-glitch unlock (GA100VFI)" not in titles:
        raise SearchError("API-search baseline omitted the root page")
    return value


def check(pages: list[dict], document: dict, baseline: dict):
    found = parse_hits(document)
    indexed = {page["title"] for page in pages}
    expected = {item["title"]: item["pageid"] for item in baseline["hits"]}
    observed = {item["title"]: item["pageid"] for item in found}
    changed_ids = sorted(
        title for title in expected.keys() & observed.keys()
        if expected[title] != observed[title]
    )
    if changed_ids:
        raise SearchError("API-search page ID changed for pinned title(s)")
    missing = sorted(expected.keys() - observed.keys())
    new = [item for item in found if item["title"] not in expected]
    unindexed = [item for item in found if item["title"] not in indexed]
    decision = "REVIEW_REQUIRED" if missing or new or unindexed else "NO_CHANGE"
    return {
        "schema": SCHEMA,
        "source": revisions.SOURCE,
        "checked_utc": datetime.datetime.now(datetime.timezone.utc).strftime(  # noqa: UP017 -- Python 3.9
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "query": SEARCH_TEXT,
        "decision": decision,
        "summary": {
            "inventory_pages": len(pages),
            "baseline_api_hits": len(expected),
            "api_search_hits": len(found),
            "new_candidates": len(new),
            "missing_prior_hits": len(missing),
            "unindexed_candidates": len(unindexed),
        },
        "new_candidates": new,
        "missing_prior_titles": missing,
        "unindexed_candidates": unindexed,
        "scope_limit": (
            "MediaWiki list=search namespace 0; not equivalent to Special:Search "
            "HTML and not proof that the full wiki or source inventory is complete"
        ),
        "authority": {
            "updated_pins": False,
            "imported_claims": False,
            "imported_coordinates": False,
            "execution_authorized": False,
        },
    }, 1 if decision == "REVIEW_REQUIRED" else 0


def bootstrap(pages: list[dict], document: dict) -> dict:
    """Emit a reviewable baseline candidate without claiming source coverage."""
    found = parse_hits(document)
    indexed = {page["title"] for page in pages}
    return {
        "schema": SCHEMA,
        "decision": "BASELINE_CANDIDATE_ONLY",
        "candidate_baseline": {
            "schema": BASELINE_SCHEMA,
            "source": revisions.SOURCE,
            "query": SEARCH_TEXT,
            "captured_utc": datetime.datetime.now(datetime.timezone.utc).strftime(  # noqa: UP017 -- Python 3.9
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "hits": [
                {"title": item["title"], "pageid": item["pageid"]}
                for item in found
            ],
        },
        "unindexed_candidates": [
            item for item in found if item["title"] not in indexed
        ],
        "authority": {
            "updated_pins": False,
            "imported_claims": False,
            "imported_coordinates": False,
            "execution_authorized": False,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=revisions.SOURCE_PATH)
    parser.add_argument("--baseline", type=Path, default=BASELINE_PATH)
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--bootstrap", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= 120:
        parser.error("--timeout must be 1..120")
    if args.validate_only and args.bootstrap:
        parser.error("--validate-only and --bootstrap cannot be combined")
    try:
        pages = revisions.load_inventory(args.inventory)
    except revisions.InventoryError as exc:
        print(json.dumps({"schema": SCHEMA, "decision": "INVENTORY_ERROR", "error": str(exc)}))
        return 3
    if args.validate_only:
        try:
            validated_baseline = load_baseline(args.baseline, pages)
        except SearchError as exc:
            print(json.dumps({
                "schema": SCHEMA,
                "decision": "BASELINE_ERROR",
                "error": str(exc),
            }, sort_keys=True))
            return 3
        report = {
            "schema": SCHEMA,
            "source": revisions.SOURCE,
            "decision": "LOCAL_INPUTS_VALIDATED_ONLY",
            "summary": {
                "inventory_pages": len(pages),
                "baseline_api_hits": len(validated_baseline["hits"]),
                "remote_queries": 0,
            },
            "authority": {"updated_pins": False, "imported_claims": False,
                          "imported_coordinates": False, "execution_authorized": False},
        }
        print(json.dumps(report, sort_keys=True, indent=2))
        return 0
    baseline: dict | None = None
    if not args.bootstrap:
        try:
            baseline = load_baseline(args.baseline, pages)
        except SearchError as exc:
            print(json.dumps({
                "schema": SCHEMA,
                "decision": "BASELINE_ERROR",
                "error": str(exc),
            }, sort_keys=True))
            return 3
    try:
        response = fetch_search(args.timeout)
        if args.bootstrap:
            report, status = bootstrap(pages, response), 0
        else:
            if baseline is None:
                raise SearchError("API-search baseline was not loaded")
            report, status = check(pages, response, baseline)
    except Exception as exc:  # noqa: BLE001 - malformed/failed API is not clean
        report, status = {
            "schema": SCHEMA,
            "source": revisions.SOURCE,
            "decision": "REMOTE_ERROR",
            "error": f"{type(exc).__name__}: {str(exc)[:160]}",
            "authority": {"updated_pins": False, "imported_claims": False,
                          "imported_coordinates": False, "execution_authorized": False},
        }, 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
