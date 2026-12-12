#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare CMP Wiki page revisions and upload metadata with a dated full inventory.

Exit 0: exact pins match, or --validate-only succeeded.
Exit 1: a page or upload changed, appeared, or disappeared.
Exit 2: remote capture failed or became ambiguous.
Exit 3: invalid static pins. Argparse uses exit 2 for invalid CLI syntax.

This read-only monitor never imports wiki claims into XRAY's fuse map or planner.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from tools import scrape_cmp_wiki as wiki  # noqa: E402

SCHEMA = "170hx-xray-cmp-wiki-full-pins-v1"
RESULT_SCHEMA = "170hx-xray-cmp-wiki-full-watch-v1"
DEFAULT_PINS = Path(__file__).with_name("cmp_wiki_full_pins.json")
MAX_PIN_BYTES = 2_000_000
SHA1_RE = re.compile(r"[0-9a-f]{40}\Z")
SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")


class PinsError(ValueError):
    """The dated static baseline cannot be used unambiguously."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PinsError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def load_pins(path: Path = DEFAULT_PINS) -> dict:
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(MAX_PIN_BYTES + 1)
    except OSError as exc:
        raise PinsError(f"cannot read pins: {exc}") from exc
    if len(raw) > MAX_PIN_BYTES:
        raise PinsError("pins file exceeds size cap")
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise PinsError(f"invalid pins JSON: {exc}") from exc
    validate_pins(document)
    return document


def validate_pins(document: object) -> None:
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise PinsError("unsupported pins schema")
    if not isinstance(
        document.get("snapshot_manifest_sha256"), str
    ) or not SHA256_RE.fullmatch(document["snapshot_manifest_sha256"]):
        raise PinsError("missing snapshot manifest digest")
    if document.get("source") != wiki.API_URL or document.get("scope") != [0, 6]:
        raise PinsError("unexpected source or namespace scope")
    if document.get("authority") != {
        "imported_claims": False,
        "execution_authorized": False,
    }:
        raise PinsError("baseline authority boundary differs")
    try:
        wiki._utc(document.get("captured_utc"))
    except wiki.ScrapeError as exc:
        raise PinsError("invalid baseline capture time") from exc
    pages = document.get("pages")
    if not isinstance(pages, list) or not 1 <= len(pages) <= wiki.MAX_PAGES:
        raise PinsError("missing or oversized baseline page inventory")
    if document.get("page_count") != len(pages):
        raise PinsError("baseline page count differs")
    seen_ids = set()
    seen_titles = set()
    for page in pages:
        if not isinstance(page, dict):
            raise PinsError("malformed page entry")
        pageid, ns, revid = (page.get(key) for key in ("pageid", "ns", "revision_id"))
        title, url = page.get("title"), page.get("url")
        if (
            type(pageid) is not int
            or pageid < 1
            or type(ns) is not int
            or ns not in (0, 6)
            or type(revid) is not int
            or revid < 1
            or not isinstance(title, str)
            or not title
            or not isinstance(url, str)
            or not wiki._same_origin(url, "/wiki/")
            or pageid in seen_ids
            or (ns, title) in seen_titles
        ):
            raise PinsError("duplicate or malformed page identity")
        seen_ids.add(pageid)
        seen_titles.add((ns, title))
        try:
            wiki._utc(page.get("last_edit_utc"))
        except wiki.ScrapeError as exc:
            raise PinsError(f"invalid edit time for page {pageid}") from exc
        upload = page.get("upload")
        if ns == 0:
            if upload is not None:
                raise PinsError("article page unexpectedly has upload metadata")
        elif upload is not None and (
            not isinstance(upload, dict)
            or type(upload.get("size")) is not int
            or upload["size"] < 0
            or not isinstance(upload.get("sha1"), str)
            or SHA1_RE.fullmatch(upload["sha1"]) is None
            or not isinstance(upload.get("url"), str)
            or not wiki._same_origin(upload["url"], "/w/images/")
        ):
            raise PinsError(f"invalid upload metadata for File page {pageid}")
        if ns == 6 and upload is not None:
            try:
                wiki._utc(upload.get("timestamp"))
            except wiki.ScrapeError as exc:
                raise PinsError(f"invalid upload time for File page {pageid}") from exc
    if [page["pageid"] for page in pages] != sorted(seen_ids):
        raise PinsError("baseline pages must be sorted by unique page ID")


def collect_current(
    client: wiki.WikiClient, batch_size: int = 10
) -> tuple[list[dict], dict[int, dict], dict[int, dict]]:
    if not 1 <= batch_size <= 20:
        raise ValueError("batch size must be 1..20")
    discovered = []
    for ns in (0, 6):
        discovered.extend(wiki.discover_namespace(client, ns))
    if len({page["pageid"] for page in discovered}) != len(discovered):
        raise wiki.ScrapeError("page IDs collide across namespaces")
    metadata = {}
    for start in range(0, len(discovered), batch_size):
        metadata.update(
            wiki.latest_metadata(client, discovered[start : start + batch_size])
        )
    files = [page for page in discovered if page["ns"] == 6]
    uploads = {}
    for start in range(0, len(files), batch_size):
        uploads.update(wiki.file_metadata(client, files[start : start + batch_size]))
    if len(metadata) != len(discovered) or len(uploads) != len(files):
        raise wiki.ScrapeError("live metadata omitted a discovered page")
    return discovered, metadata, uploads


def compare(
    pins: dict,
    discovered: list[dict],
    metadata: dict[int, dict],
    uploads: dict[int, dict],
) -> dict:
    """Compare complete metadata without interpreting any hardware claim."""
    baseline = {page["pageid"]: page for page in pins["pages"]}
    live = {page["pageid"]: page for page in discovered}
    if len(live) != len(discovered) or set(metadata) != set(live):
        raise wiki.ScrapeError("live page inventory and metadata disagree")
    if set(uploads) != {pageid for pageid, page in live.items() if page["ns"] == 6}:
        raise wiki.ScrapeError("live upload inventory is incomplete")
    added = []
    for pageid in sorted(set(live) - set(baseline)):
        item = dict(metadata[pageid])
        if item["ns"] == 6:
            item["upload"] = uploads[pageid]
        added.append(item)
    missing = [baseline[pageid] for pageid in sorted(set(baseline) - set(live))]
    identity_changed = []
    revision_changed = []
    upload_changed = []
    for pageid in sorted(set(baseline) & set(live)):
        before, after = baseline[pageid], metadata[pageid]
        before_identity = {key: before[key] for key in ("ns", "title", "url")}
        after_identity = {key: after[key] for key in ("ns", "title", "url")}
        if before_identity != after_identity:
            identity_changed.append(
                {"pageid": pageid, "before": before_identity, "after": after_identity}
            )
        if (before["revision_id"], before["last_edit_utc"]) != (
            after["revision_id"],
            after["last_edit_utc"],
        ):
            revision_changed.append(
                {
                    "pageid": pageid,
                    "before": {
                        "revision_id": before["revision_id"],
                        "last_edit_utc": before["last_edit_utc"],
                    },
                    "after": {
                        "revision_id": after["revision_id"],
                        "last_edit_utc": after["last_edit_utc"],
                    },
                }
            )
        if after["ns"] == 6:
            current = uploads[pageid]
            current_upload = (
                None
                if current.get("status") == "no-upload"
                else {key: current[key] for key in ("sha1", "size", "url", "timestamp")}
            )
            if before.get("upload") != current_upload:
                upload_changed.append(
                    {
                        "pageid": pageid,
                        "before": before.get("upload"),
                        "after": current_upload,
                    }
                )
    return {
        "new_pages": added,
        "missing_pages": missing,
        "identity_changed": identity_changed,
        "revision_changed": revision_changed,
        "upload_changed": upload_changed,
    }


def run(client: wiki.WikiClient, pins: dict, batch_size: int = 10) -> tuple[dict, int]:
    try:
        discovered, metadata, uploads = collect_current(client, batch_size)
        changes = compare(pins, discovered, metadata, uploads)
    except (OSError, UnicodeError, ValueError, wiki.ScrapeError) as exc:
        return {
            "schema": RESULT_SCHEMA,
            "status": "error",
            "source": wiki.API_URL,
            "baseline_sha256": pins["snapshot_manifest_sha256"],
            "error": str(exc),
            "requests": client.requests,
        }, 2
    changed = any(changes.values())
    return {
        "schema": RESULT_SCHEMA,
        "status": "drift" if changed else "no_change",
        "source": wiki.API_URL,
        "baseline_captured_utc": pins["captured_utc"],
        "baseline_sha256": pins["snapshot_manifest_sha256"],
        "observed_utc": wiki._now_utc(),
        "summary": {
            "baseline_pages": pins["page_count"],
            "current_pages": len(discovered),
            "requests": client.requests,
            **{key: len(value) for key, value in changes.items()},
        },
        "changes": changes,
        "authority": {"imported_claims": False, "execution_authorized": False},
    }, 1 if changed else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pins", type=Path, default=DEFAULT_PINS)
    parser.add_argument(
        "--validate-only", action="store_true", help="check pins without network"
    )
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--max-requests", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=10)
    args = parser.parse_args(argv)
    try:
        pins = load_pins(args.pins)
    except PinsError as exc:
        print(
            json.dumps(
                {"schema": RESULT_SCHEMA, "status": "invalid_pins", "error": str(exc)},
                sort_keys=True,
            )
        )
        return 3
    if args.validate_only:
        print(
            json.dumps(
                {
                    "schema": RESULT_SCHEMA,
                    "status": "valid_pins",
                    "pages": pins["page_count"],
                    "snapshot_manifest_sha256": pins["snapshot_manifest_sha256"],
                },
                sort_keys=True,
            )
        )
        return 0
    if not (
        1 <= args.timeout <= 120
        and 0.1 <= args.interval <= 60
        and 1 <= args.attempts <= 5
        and 1 <= args.max_requests <= 10000
        and 1 <= args.batch_size <= 20
    ):
        parser.error(
            "timeout, interval, attempts, request budget or batch size outside bounds"
        )
    client = wiki.WikiClient(
        timeout=args.timeout,
        interval=args.interval,
        attempts=args.attempts,
        max_requests=args.max_requests,
    )
    result, status = run(client, pins, args.batch_size)
    print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False))
    return status


if __name__ == "__main__":
    sys.exit(main())
