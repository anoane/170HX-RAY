#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only revision drift check for the dated 138-page CMP Wiki inventory.

Exit 0: all pinned revisions match, or the inventory alone was validated.
Exit 1: at least one revision changed and no query failed.
Exit 2: a query failed or returned ambiguous/incomplete data.
Exit 3: the static inventory is invalid. No result imports wiki claims.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SOURCE = "R&D/research-evidence/cmp-wiki-voltage-search-index-2026-12-10.md"
SOURCE_PATH = Path(__file__).resolve().parent.parent / SOURCE
API_URL = "https://cmp.wiki/w/api.php"
SCHEMA = "170hx-xray-cmp-wiki-revision-check-v1"
USER_AGENT = "170HX-XRAY source revision monitor (fabiano.anemone@gmail.com)"
ROW_RE = re.compile(
    r"\| \[(?P<title>.+)\]\((?P<url>https://cmp\.wiki/wiki/[^ ]+)\)"
    r" \| (?P<revision>[1-9][0-9]*)"
    r" \| (?P<timestamp>20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)"
    r" \| `(?P<sha256>[0-9a-f]{64})` \|"
)
UTC_RE = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")


class InventoryError(ValueError):
    """The dated wiki inventory cannot be checked unambiguously."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate wiki API JSON key: {key}")
        result[key] = value
    return result


def load_inventory(path: Path = SOURCE_PATH) -> list[dict]:
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise InventoryError(f"cannot read wiki inventory: {exc}") from exc
    pages = []
    seen_titles = set()
    seen_urls = set()
    for line in lines:
        if not line.startswith("| ["):
            continue
        match = ROW_RE.fullmatch(line)
        if match is None:
            raise InventoryError("malformed wiki inventory row")
        page = match.groupdict()
        decoded_title = urllib.parse.unquote(
            page["url"].removeprefix("https://cmp.wiki/wiki/")
        ).replace("_", " ")
        if (
            decoded_title != page["title"]
            or "|" in page["title"]
            or page["title"] in seen_titles
            or page["url"] in seen_urls
        ):
            raise InventoryError("duplicate or mismatched wiki title/URL")
        if UTC_RE.fullmatch(page["timestamp"]) is None:
            raise InventoryError("invalid wiki edit timestamp")
        try:
            datetime.datetime.strptime(page["timestamp"], "%Y-%m-%dT%H:%M:%SZ")
        except ValueError as exc:
            raise InventoryError("invalid wiki edit timestamp") from exc
        seen_titles.add(page["title"])
        seen_urls.add(page["url"])
        page["revision"] = int(page["revision"])
        pages.append(page)
    if len(pages) != 138:
        raise InventoryError("dated wiki inventory must contain exactly 138 pages")
    return pages


def fetch_batch(titles: list[str], timeout: int) -> dict:
    params = {
        "action": "query",
        "prop": "revisions",
        "rvprop": "ids|timestamp",
        "titles": "|".join(titles),
        "format": "json",
        "formatversion": "2",
    }
    url = API_URL + "?" + urllib.parse.urlencode(params)
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme, parsed.netloc, parsed.path) != (
        "https", "cmp.wiki", "/w/api.php"
    ):
        raise ValueError("wiki API origin changed unexpectedly")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    # The origin and path are checked constants; the query is URL-encoded data.
    with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310
        if response.status != 200:
            raise ValueError("wiki API returned non-200 status")
        # A revision-only batch is tiny; a large response is ambiguous.
        data = response.read(1_000_001)
        if len(data) > 1_000_000:
            raise ValueError("wiki API response exceeds size limit")
    return json.loads(data, object_pairs_hook=_unique_pairs)


def _checked_batch(document: dict, titles: list[str]) -> dict[str, dict]:
    if (
        not isinstance(document, dict)
        or document.get("batchcomplete") is not True
        or "continue" in document
        or "error" in document
        or "warnings" in document
    ):
        raise ValueError("wiki API batch is incomplete or returned an error")
    query = document.get("query")
    if not isinstance(query, dict) or not isinstance(query.get("pages"), list):
        raise TypeError("wiki API batch has no page array")
    wanted = set(titles)
    observed = {}
    seen_pageids = set()
    for page in query["pages"]:
        if not isinstance(page, dict):
            raise TypeError("wiki API returned a malformed page")
        title = page.get("title")
        if title not in wanted or title in observed or page.get("ns") != 0:
            raise ValueError("wiki API returned an unexpected or duplicate title")
        if (
            type(page.get("pageid")) is not int
            or page["pageid"] < 1
            or page["pageid"] in seen_pageids
            or "missing" in page
            or "redirect" in page
        ):
            raise ValueError("wiki page missing, moved or redirected")
        revisions = page.get("revisions")
        if not isinstance(revisions, list) or len(revisions) != 1:
            raise ValueError("wiki page has no unique latest revision")
        revision = revisions[0]
        if (
            not isinstance(revision, dict)
            or type(revision.get("revid")) is not int
            or revision["revid"] < 1
            or not isinstance(revision.get("timestamp"), str)
            or UTC_RE.fullmatch(revision["timestamp"]) is None
        ):
            raise ValueError("wiki revision metadata malformed")
        try:
            datetime.datetime.strptime(revision["timestamp"], "%Y-%m-%dT%H:%M:%SZ")
        except ValueError as exc:
            raise ValueError("wiki revision timestamp invalid") from exc
        observed[title] = {
            "pageid": page["pageid"],
            "revision": revision["revid"],
            "timestamp": revision["timestamp"],
        }
        seen_pageids.add(page["pageid"])
    if set(observed) != wanted:
        raise ValueError("wiki API omitted one or more requested titles")
    return observed


def _read_batch(titles: list[str], timeout: int, fetch) -> dict[str, dict]:
    try:
        return _checked_batch(fetch(titles, timeout), titles)
    except urllib.error.HTTPError as exc:
        # CMP Wiki's edge currently rejects some combined title queries even
        # though each title is valid. A bounded split preserves exact checks.
        code = exc.code
        # Python 3.9 raises KeyError when closing a synthetic HTTPError with
        # no response stream. There is no resource to release in that case.
        if exc.fp is not None:
            exc.close()
        if code not in (403, 414) or len(titles) == 1:
            raise
        midpoint = len(titles) // 2
        return {
            **_read_batch(titles[:midpoint], timeout, fetch),
            **_read_batch(titles[midpoint:], timeout, fetch),
        }


def check(pages: list[dict], timeout: int = 20, batch_size: int = 40, fetch=None):
    fetch = fetch_batch if fetch is None else fetch
    results = []
    halted = False
    halt_reason = ""
    for offset in range(0, len(pages), batch_size):
        batch = pages[offset : offset + batch_size]
        titles = [page["title"] for page in batch]
        if halted:
            observed = None
            reason = halt_reason
        else:
            try:
                observed = _read_batch(titles, timeout, fetch)
            except Exception as exc:  # noqa: BLE001 - all fetch failures deny a clean result
                observed = None
                reason = f"{type(exc).__name__}: {str(exc)[:160]}"
                if isinstance(exc, urllib.error.HTTPError) and getattr(exc, "code", None) == 403:
                    halted = True
                    halt_reason = "wiki API denied a single page; remaining pages not probed"
        for page in batch:
            item = {
                "title": page["title"],
                "url": page["url"],
                "pinned_revision": page["revision"],
                "pinned_timestamp": page["timestamp"],
            }
            if observed is None:
                item.update(status="remote_error", reason=reason)
            else:
                revision = observed[page["title"]]
                item.update(
                    status=(
                        "current"
                        if revision["revision"] == page["revision"]
                        and revision["timestamp"] == page["timestamp"]
                        else "changed"
                    ),
                    pageid=revision["pageid"],
                    observed_revision=revision["revision"],
                    observed_timestamp=revision["timestamp"],
                )
            results.append(item)
    counts = {name: sum(item["status"] == name for item in results) for name in (
        "current", "changed", "remote_error"
    )}
    decision = (
        "REMOTE_ERROR" if counts["remote_error"] else
        "REVIEW_REQUIRED" if counts["changed"] else "NO_CHANGE"
    )
    return {
        "schema": SCHEMA,
        "source": SOURCE,
        "checked_utc": datetime.datetime.now(datetime.timezone.utc).strftime(  # noqa: UP017 -- Python 3.9
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "decision": decision,
        "summary": {"pinned_pages": len(pages), **counts},
        "results": results,
        "authority": {
            "updated_pins": False,
            "imported_claims": False,
            "imported_coordinates": False,
            "execution_authorized": False,
        },
    }, {"NO_CHANGE": 0, "REVIEW_REQUIRED": 1, "REMOTE_ERROR": 2}[decision]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=SOURCE_PATH)
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=40)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= 120 or not 1 <= args.batch_size <= 40:
        parser.error("--timeout must be 1..120 and --batch-size must be 1..40")
    try:
        pages = load_inventory(args.inventory)
    except InventoryError as exc:
        print(json.dumps({"schema": SCHEMA, "decision": "INVENTORY_ERROR", "error": str(exc)}))
        return 3
    if args.validate_only:
        print(json.dumps({
            "schema": SCHEMA,
            "source": SOURCE,
            "decision": "INVENTORY_VALIDATED_ONLY",
            "summary": {"pinned_pages": len(pages), "remote_queries": 0},
            "authority": {"updated_pins": False, "imported_claims": False,
                          "imported_coordinates": False, "execution_authorized": False},
        }, sort_keys=True, indent=2))
        return 0
    report, status = check(pages, timeout=args.timeout, batch_size=args.batch_size)
    print(json.dumps(report, sort_keys=True, indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
