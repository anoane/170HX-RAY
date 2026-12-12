#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Capture a revision-bound, local CMP Wiki research archive.

The wiki text and Cargo rows retain their CC BY-SA 4.0 source license. This
tool makes no claim that a wiki statement describes a verified GPU behavior.
It never changes wiki content or imports a field into XRAY's planner.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import http.client
import json
import os
import re
import stat
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API_URL = "https://cmp.wiki/w/api.php"
DATA_INDEX_URL = "https://cmp.wiki/data/index.json"
USER_AGENT = "170HX-XRAY CMP Wiki research archive (fabiano.anemone@gmail.com)"
SCHEMA = "170hx-xray-cmp-wiki-snapshot-v1"
MAX_API_BYTES = 16_000_000
MAX_DATA_BYTES = 16_000_000
MAX_FILE_BYTES = 10_000_000
MAX_TOTAL_FILE_BYTES = 100_000_000
MAX_PAGES = 10_000
MAX_DISCOVERY_BATCHES = 100
MAX_LINKS = 500_000
MAX_LINK_ARCHIVE_BYTES = 512_000_000
EXPECTED_CARGO_TABLES = frozenset(
    {"Recipe", "Platform", "Confirmation", "Unlocks", "SellerReport"}
)
LINK_RE = re.compile(r"https?://[^\s\]\[<>\"'|{}]+")
TABLE_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
UTC_RE = re.compile(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ\Z")


class ScrapeError(ValueError):
    """The archive or remote reply is incomplete or ambiguous."""


class WikiHTTPError(ScrapeError):
    """A bounded request failed with an HTTP status."""

    def __init__(self, code: int, reason: str):
        super().__init__(f"HTTP {code}: {reason}")
        self.code = code


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ScrapeError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _json_bytes(raw: bytes) -> dict:
    try:
        parsed = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ScrapeError(f"invalid UTF-8/JSON reply: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ScrapeError("JSON reply is not an object")
    return parsed


def _utc(value: object) -> str:
    if not isinstance(value, str) or UTC_RE.fullmatch(value) is None:
        raise ScrapeError("missing or malformed UTC timestamp")
    try:
        datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ScrapeError("invalid UTC timestamp") from exc
    return value


def _now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime(  # noqa: UP017 -- Python 3.9
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _same_origin(url: str, prefix: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    allowed_path = (
        parsed.path == prefix
        if prefix == "/w/api.php"
        else parsed.path.startswith(prefix)
    )
    return (
        parsed.scheme == "https"
        and parsed.netloc == "cmp.wiki"
        and allowed_path
        and not parsed.username
        and not parsed.password
        and not parsed.fragment
    )


def _permitted_data_url(url: str) -> bool:
    return (
        _same_origin(url, "/w/api.php")
        or _same_origin(url, "/data/")
        or _same_origin(url, "/w/images/")
    )


class _StrictRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        if not _permitted_data_url(new_url):
            raise ScrapeError("wiki redirected outside the allowed origin/path")
        return super().redirect_request(request, fp, code, message, headers, new_url)


def _urllib_fetch(url: str, timeout: int, maximum: int):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
    )
    opener = urllib.request.build_opener(_StrictRedirect())
    # The caller constrains requests and redirects to cmp.wiki HTTPS paths.
    with opener.open(request, timeout=timeout) as response:  # nosec B310
        final_url = response.geturl()
        status = response.status
        raw = response.read(maximum + 1)
    return raw, final_url, status


class WikiClient:
    """Small rate-limited client with bounded retry and exact-origin checks."""

    def __init__(
        self,
        timeout=30,
        interval=1.0,
        attempts=3,
        max_requests=1000,
        fetcher=None,
        sleeper=None,
        clock=None,
    ):
        self.timeout = timeout
        self.interval = interval
        self.attempts = attempts
        self.max_requests = max_requests
        self.fetcher = fetcher or _urllib_fetch
        self.sleeper = sleeper or time.sleep
        self.clock = clock or time.monotonic
        self.last_request = None
        self.requests = 0

    def _pace(self):
        if self.last_request is not None:
            delay = self.interval - (self.clock() - self.last_request)
            if delay > 0:
                self.sleeper(delay)
        self.last_request = self.clock()

    def get_bytes(self, url: str, maximum: int = MAX_API_BYTES) -> bytes:
        if not _permitted_data_url(url):
            raise ScrapeError(
                "request URL is outside the permitted wiki API/data paths"
            )
        last_error: ScrapeError | None = None
        for attempt in range(self.attempts):
            if self.requests >= self.max_requests:
                raise ScrapeError("request budget exhausted")
            self._pace()
            self.requests += 1
            try:
                raw, final_url, status = self.fetcher(url, self.timeout, maximum)
                if not _permitted_data_url(final_url):
                    raise ScrapeError(
                        "wiki request redirected outside the allowed origin/path"
                    )
                if status != 200:
                    raise WikiHTTPError(status, "non-200 reply")
                if len(raw) > maximum:
                    raise ScrapeError("wiki response exceeded the size cap")
                return raw
            except urllib.error.HTTPError as exc:
                code = exc.code
                exc.close()
                last_error = WikiHTTPError(code, str(exc.reason))
                if (
                    code not in (429, 500, 502, 503, 504)
                    or attempt + 1 == self.attempts
                ):
                    raise last_error from exc
            except (
                urllib.error.URLError,
                http.client.IncompleteRead,
                TimeoutError,
            ) as exc:
                last_error = ScrapeError(f"wiki transport failed: {exc}")
                if attempt + 1 == self.attempts:
                    raise last_error from exc
            except WikiHTTPError as exc:
                last_error = exc
                if (
                    exc.code not in (429, 500, 502, 503, 504)
                    or attempt + 1 == self.attempts
                ):
                    raise
            self.sleeper(min(2**attempt, 8))
        raise last_error or ScrapeError("wiki request failed")

    def get_json(self, url: str, maximum: int = MAX_API_BYTES) -> dict:
        return _json_bytes(self.get_bytes(url, maximum))

    def api(self, params: dict) -> dict:
        full = {"format": "json", "formatversion": "2", "maxlag": "5", **params}
        url = API_URL + "?" + urllib.parse.urlencode(full)
        last = None
        for attempt in range(self.attempts):
            result = self.get_json(url)
            error = result.get("error")
            if error is None:
                if result.get("warnings"):
                    raise ScrapeError("wiki API returned warnings")
                return result
            if not isinstance(error, dict) or error.get("code") != "maxlag":
                raise ScrapeError(f"wiki API error: {error!r}")
            last = error
            if attempt + 1 < self.attempts:
                self.sleeper(min(2**attempt, 8))
        raise ScrapeError(f"wiki maxlag persisted: {last!r}")


def _query_complete(document: dict) -> list[dict]:
    if (
        document.get("batchcomplete") is not True
        or "error" in document
        or "warnings" in document
    ):
        raise ScrapeError("wiki query did not complete cleanly")
    query = document.get("query")
    if not isinstance(query, dict) or not isinstance(query.get("pages"), list):
        raise ScrapeError("wiki query has no page array")
    if "continue" in document:
        raise ScrapeError("wiki query returned unconsumed continuation")
    return query["pages"]


def discover_namespace(client: WikiClient, namespace: int) -> list[dict]:
    if namespace not in (0, 6):
        raise ScrapeError("unsupported namespace")
    observed_ids = set()
    observed_titles = set()
    observed_tokens = set()
    result = []
    continuation: dict[str, str] = {}
    for _ in range(MAX_DISCOVERY_BATCHES):
        document = client.api(
            {
                "action": "query",
                "list": "allpages",
                "apnamespace": str(namespace),
                "aplimit": "max",
                **continuation,
            }
        )
        if document.get("batchcomplete") is not True or "warnings" in document:
            raise ScrapeError("wiki allpages reply did not complete cleanly")
        query = document.get("query")
        pages = query.get("allpages") if isinstance(query, dict) else None
        if not isinstance(pages, list):
            raise ScrapeError("wiki allpages reply has no page list")
        for page in pages:
            if (
                not isinstance(page, dict)
                or type(page.get("pageid")) is not int
                or page["pageid"] < 1
                or page.get("ns") != namespace
                or not isinstance(page.get("title"), str)
                or not page["title"]
                or page["pageid"] in observed_ids
                or page["title"] in observed_titles
            ):
                raise ScrapeError(
                    "wiki allpages has malformed or duplicate page identity"
                )
            observed_ids.add(page["pageid"])
            observed_titles.add(page["title"])
            result.append(
                {"pageid": page["pageid"], "ns": namespace, "title": page["title"]}
            )
            if len(result) > MAX_PAGES:
                raise ScrapeError("wiki allpages exceeded the page cap")
        token = document.get("continue")
        if token is None:
            return result
        if not isinstance(token, dict) or not isinstance(token.get("apcontinue"), str):
            raise ScrapeError("wiki allpages continuation is malformed")
        next_token = {
            key: value
            for key, value in token.items()
            if key in ("apcontinue", "continue")
        }
        if any(not isinstance(value, str) for value in next_token.values()):
            raise ScrapeError("wiki allpages continuation contains a non-string value")
        marker = tuple(sorted(next_token.items()))
        if marker in observed_tokens:
            raise ScrapeError("wiki allpages continuation looped")
        observed_tokens.add(marker)
        continuation = next_token
    raise ScrapeError("wiki allpages exceeded the continuation cap")


def _split_query(
    client: WikiClient, field: str, values: list[int], params: dict
) -> list[dict]:
    request = {
        "action": "query",
        **params,
        field: "|".join(str(value) for value in values),
    }
    try:
        return _query_complete(client.api(request))
    except WikiHTTPError as exc:
        if exc.code not in (403, 414) or len(values) <= 1:
            raise
        middle = len(values) // 2
        return _split_query(client, field, values[:middle], params) + _split_query(
            client, field, values[middle:], params
        )


def latest_metadata(client: WikiClient, pages: list[dict]) -> dict[int, dict]:
    ids = [page["pageid"] for page in pages]
    raw = _split_query(
        client,
        "pageids",
        ids,
        {
            "prop": "info|revisions",
            "inprop": "url",
            "rvprop": "ids|timestamp",
        },
    )
    expected = {page["pageid"]: page for page in pages}
    found = {}
    for page in raw:
        if (
            not isinstance(page, dict)
            or type(page.get("pageid")) is not int
            or page["pageid"] not in expected
            or page["pageid"] in found
            or page.get("ns") != expected[page["pageid"]]["ns"]
            or page.get("title") != expected[page["pageid"]]["title"]
        ):
            raise ScrapeError("wiki revision metadata page identity changed")
        revisions = page.get("revisions")
        if not isinstance(revisions, list) or len(revisions) != 1:
            raise ScrapeError("wiki page lacks one latest revision")
        revision = revisions[0]
        if (
            not isinstance(revision, dict)
            or type(revision.get("revid")) is not int
            or revision["revid"] < 1
            or page.get("lastrevid") != revision["revid"]
        ):
            raise ScrapeError("wiki page revision metadata is inconsistent")
        if type(page.get("length")) is not int or page["length"] < 0:
            raise ScrapeError("wiki page length metadata is malformed")
        url = page.get("fullurl")
        if not isinstance(url, str) or not _same_origin(url, "/wiki/"):
            raise ScrapeError("wiki canonical page URL is malformed")
        found[page["pageid"]] = {
            **expected[page["pageid"]],
            "revision_id": revision["revid"],
            "last_edit_utc": _utc(revision.get("timestamp")),
            "url": url,
            "expected_length": page["length"],
        }
    if set(found) != set(expected):
        raise ScrapeError("wiki revision metadata omitted pages")
    return found


def exact_contents(
    client: WikiClient, metadata: list[dict]
) -> dict[int, tuple[dict, bytes]]:
    ids = [page["revision_id"] for page in metadata]
    raw = _split_query(
        client,
        "revids",
        ids,
        {
            "prop": "revisions",
            "rvprop": "ids|timestamp|contentmodel|content",
            "rvslots": "main",
        },
    )
    expected = {page["pageid"]: page for page in metadata}
    found = {}
    for page in raw:
        if (
            not isinstance(page, dict)
            or type(page.get("pageid")) is not int
            or page["pageid"] not in expected
            or page["pageid"] in found
        ):
            raise ScrapeError("exact-revision reply returned an unexpected page")
        baseline = expected[page["pageid"]]
        if page.get("ns") != baseline["ns"] or page.get("title") != baseline["title"]:
            raise ScrapeError("exact revision moved during capture")
        revisions = page.get("revisions")
        if not isinstance(revisions, list) or len(revisions) != 1:
            raise ScrapeError("exact-revision reply omitted a requested revision")
        revision = revisions[0]
        if (
            not isinstance(revision, dict)
            or revision.get("revid") != baseline["revision_id"]
            or _utc(revision.get("timestamp")) != baseline["last_edit_utc"]
        ):
            raise ScrapeError("exact-revision identity differs from metadata pass")
        main = revision.get("slots", {}).get("main")
        if (
            not isinstance(main, dict)
            or not isinstance(main.get("content"), str)
            or not isinstance(main.get("contentmodel"), str)
        ):
            raise ScrapeError("exact revision has no main-slot wikitext")
        content = main["content"].encode("utf-8")
        if len(content) != baseline["expected_length"]:
            raise ScrapeError("exact revision byte length differs from page metadata")
        found[page["pageid"]] = ({"contentmodel": main["contentmodel"]}, content)
    if set(found) != set(expected):
        raise ScrapeError("exact-revision reply omitted one or more requested IDs")
    return found


def file_metadata(client: WikiClient, pages: list[dict]) -> dict[int, dict]:
    if not pages:
        return {}
    raw = _split_query(
        client,
        "pageids",
        [page["pageid"] for page in pages],
        {
            "prop": "imageinfo",
            "iiprop": "url|size|sha1|timestamp|mime",
        },
    )
    expected = {page["pageid"]: page for page in pages}
    found = {}
    for page in raw:
        if (
            not isinstance(page, dict)
            or page.get("pageid") not in expected
            or page["pageid"] in found
            or page.get("ns") != expected[page["pageid"]]["ns"]
            or page.get("title") != expected[page["pageid"]]["title"]
        ):
            raise ScrapeError("imageinfo returned an unexpected File-page identity")
        infos = page.get("imageinfo")
        if infos is None:
            found[page["pageid"]] = {"status": "no-upload"}
            continue
        if (
            not isinstance(infos, list)
            or len(infos) != 1
            or not isinstance(infos[0], dict)
        ):
            raise ScrapeError("imageinfo is incomplete")
        info = infos[0]
        if (
            type(info.get("size")) is not int
            or info["size"] < 0
            or not isinstance(info.get("sha1"), str)
            or re.fullmatch(r"[0-9a-f]{40}", info["sha1"]) is None
            or not isinstance(info.get("mime"), str)
            or not isinstance(info.get("url"), str)
            or not _same_origin(info["url"], "/w/images/")
        ):
            raise ScrapeError("imageinfo has malformed file facts")
        found[page["pageid"]] = {
            "status": "metadata-only",
            "size": info["size"],
            "sha1": info["sha1"],
            "mime": info["mime"],
            "url": info["url"],
            "timestamp": _utc(info.get("timestamp")),
        }
    if set(found) != set(expected):
        raise ScrapeError("imageinfo omitted file pages")
    return found


def _immutable_bytes(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.stat().st_size != len(raw) or path.read_bytes() != raw:
            raise ScrapeError(f"immutable archive file differs: {path}")
        return
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=".wiki-", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    except FileExistsError as exc:
        if not path.exists() or path.read_bytes() != raw:
            raise ScrapeError(
                f"archive file raced with another writer: {path}"
            ) from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    _fsync_dir(path.parent)


def _fsync_dir(directory: Path) -> None:
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _atomic_json(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (
        json.dumps(document, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    with tempfile.NamedTemporaryFile(
        mode="wb", dir=path.parent, prefix=".wiki-", delete=False
    ) as stream:
        temporary = Path(stream.name)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(temporary, path)
        _fsync_dir(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def _state_path(root: Path, pageid: int) -> Path:
    return root / "state" / f"{pageid:06d}.json"


def _captured_page(root: Path, metadata: dict) -> dict | None:
    state_path = _state_path(root, metadata["pageid"])
    if not state_path.exists():
        return None
    state = _json_bytes(state_path.read_bytes())
    if state.get("pageid") != metadata["pageid"]:
        raise ScrapeError("resume state page ID differs")
    revision = state.get("revision_id")
    if type(revision) is not int or revision < 1:
        raise ScrapeError("resume state revision is malformed")
    relative = state.get("path")
    if relative != f"pages/{metadata['pageid']:06d}/{revision}.wikitext":
        raise ScrapeError("resume state path is unexpected")
    raw = (root / relative).read_bytes()
    if _sha256(raw) != state.get("sha256") or len(raw) != state.get("bytes"):
        raise ScrapeError("resumed page content hash differs")
    if revision != metadata["revision_id"]:
        return None
    for key in ("ns", "title", "url", "last_edit_utc", "expected_length"):
        if state.get(key) != metadata[key]:
            raise ScrapeError("resume state identity differs")
    return state


def _store_page(root: Path, metadata: dict, model: str, content: bytes) -> dict:
    relative = f"pages/{metadata['pageid']:06d}/{metadata['revision_id']}.wikitext"
    _immutable_bytes(root / relative, content)
    state = {
        **metadata,
        "contentmodel": model,
        "path": relative,
        "sha256": _sha256(content),
        "bytes": len(content),
    }
    _atomic_json(_state_path(root, metadata["pageid"]), state)
    return state


def _download_cargo(client: WikiClient, root: Path) -> dict:
    index_raw = client.get_bytes(DATA_INDEX_URL, MAX_DATA_BYTES)
    index = _json_bytes(index_raw)
    generated = _utc(index.get("generated"))
    if index.get("license") != "CC BY-SA 4.0" or not isinstance(
        index.get("tables"), list
    ):
        raise ScrapeError("Cargo index lacks licensed table inventory")
    if len(index["tables"]) != len(EXPECTED_CARGO_TABLES):
        raise ScrapeError("Cargo index does not list the five expected tables")
    folder = "data/" + generated.replace("-", "").replace(":", "")
    _immutable_bytes(root / folder / "index.json", index_raw)
    seen = set()
    tables = []
    for table in index["tables"]:
        if not isinstance(table, dict):
            raise ScrapeError("Cargo index table is not an object")
        name, url, count, fields = (
            table.get(key) for key in ("table", "url", "count", "fields")
        )
        if (
            not isinstance(name, str)
            or TABLE_RE.fullmatch(name) is None
            or name in seen
            or url != f"https://cmp.wiki/data/{name}.json"
            or type(count) is not int
            or count < 0
            or not isinstance(fields, list)
            or not fields
            or any(not isinstance(field, str) or not field for field in fields)
        ):
            raise ScrapeError("Cargo index has malformed or duplicate table metadata")
        seen.add(name)
        raw = client.get_bytes(url, MAX_DATA_BYTES)
        document = _json_bytes(raw)
        if (
            document.get("table") != name
            or document.get("generated") != generated
            or document.get("license") != index["license"]
            or document.get("fields") != fields
            or document.get("count") != count
            or not isinstance(document.get("rows"), list)
            or len(document["rows"]) != count
        ):
            raise ScrapeError(f"Cargo table {name} differs from index")
        if any(not isinstance(row, dict) for row in document["rows"]):
            raise ScrapeError(f"Cargo table {name} has a malformed row")
        if any(not set(fields).issubset(row) for row in document["rows"]):
            raise ScrapeError(f"Cargo table {name} has a row missing declared fields")
        relative = f"{folder}/{name}.json"
        _immutable_bytes(root / relative, raw)
        tables.append(
            {
                "table": name,
                "url": url,
                "count": count,
                "path": relative,
                "sha256": _sha256(raw),
                "bytes": len(raw),
            }
        )
    if seen != EXPECTED_CARGO_TABLES:
        raise ScrapeError("Cargo index table names differ from the expected inventory")
    return {
        "generated": generated,
        "license": index["license"],
        "attribution": index.get("attribution"),
        "index_url": DATA_INDEX_URL,
        "index_path": f"{folder}/index.json",
        "index_sha256": _sha256(index_raw),
        "tables": tables,
    }


def _download_file(client: WikiClient, root: Path, pageid: int, info: dict) -> dict:
    if info.get("status") != "metadata-only":
        raise ScrapeError("file has no upload metadata")
    if info["size"] > MAX_FILE_BYTES:
        raise ScrapeError(f"file {pageid} exceeds the per-file size cap")
    relative = f"files/{pageid:06d}/{info['sha1']}.bin"
    path = root / relative
    if path.exists():
        if path.stat().st_size != info["size"]:
            raise ScrapeError(f"cached file {pageid} size differs from imageinfo")
        raw = path.read_bytes()
    else:
        if not _same_origin(info["url"], "/w/images/"):
            raise ScrapeError("file upload URL is outside the permitted wiki path")
        raw = client.get_bytes(info["url"], MAX_FILE_BYTES)
    if (
        len(raw) != info["size"]
        or hashlib.sha1(raw, usedforsecurity=False).hexdigest() != info["sha1"]
    ):
        raise ScrapeError(f"file {pageid} bytes differ from imageinfo size/SHA1")
    _immutable_bytes(path, raw)
    return {
        "path": relative,
        "bytes": len(raw),
        "sha256": _sha256(raw),
        "source_sha1": info["sha1"],
        "source_url": info["url"],
    }


def _links(root: Path, pages: list[dict]) -> list[dict]:
    result = []
    for page in pages:
        content = (root / page["path"]).read_text(encoding="utf-8")
        for number, line in enumerate(content.splitlines(), 1):
            for match in LINK_RE.finditer(line):
                result.append(
                    {
                        "pageid": page["pageid"],
                        "revision_id": page["revision_id"],
                        "source_url": page["url"],
                        "line": number,
                        "url": match.group(0).rstrip(".,;:)"),
                    }
                )
                if len(result) > MAX_LINKS:
                    raise ScrapeError("wiki link inventory exceeds cap")
    return result


def capture(
    client: WikiClient,
    root: Path,
    resume=False,
    batch_size=10,
    stability_check=True,
    include_cargo=True,
    download_files=True,
) -> tuple[dict, int]:
    if root.exists() and not resume:
        raise ScrapeError(
            "output directory exists; pass --resume to verify and continue"
        )
    if resume and (root / "manifest.json").exists():
        integrity, _ = verify(root)
        if integrity["status"] == "failed":
            raise ScrapeError(
                f"existing archive failed integrity verification: {integrity['error']}"
            )
    root.mkdir(parents=True, exist_ok=True)
    errors = []
    discovered = []
    captured = {}
    file_info = {}
    cargo = None
    drift = []
    try:
        for namespace in (0, 6):
            discovered.extend(discover_namespace(client, namespace))
        if len({page["pageid"] for page in discovered}) != len(discovered):
            raise ScrapeError("page IDs collide across namespaces")
        metadata = {}
        for start in range(0, len(discovered), batch_size):
            chunk = discovered[start : start + batch_size]
            metadata.update(latest_metadata(client, chunk))
        for start in range(0, len(discovered), batch_size):
            chunk = [
                metadata[page["pageid"]]
                for page in discovered[start : start + batch_size]
            ]
            missing = []
            for page in chunk:
                try:
                    state = _captured_page(root, page)
                except (OSError, UnicodeError, ScrapeError) as exc:
                    errors.append(
                        {"pageid": page["pageid"], "stage": "resume", "error": str(exc)}
                    )
                    continue
                if state is None:
                    missing.append(page)
                else:
                    captured[page["pageid"]] = state
            if not missing:
                continue
            try:
                content = exact_contents(client, missing)
            except (OSError, UnicodeError, ScrapeError) as exc:
                errors.extend(
                    {"pageid": page["pageid"], "stage": "content", "error": str(exc)}
                    for page in missing
                )
                continue
            for page in missing:
                try:
                    model, raw = content[page["pageid"]]
                    captured[page["pageid"]] = _store_page(
                        root, page, model["contentmodel"], raw
                    )
                except (OSError, UnicodeError, ScrapeError) as exc:
                    errors.append(
                        {"pageid": page["pageid"], "stage": "store", "error": str(exc)}
                    )
        files = [page for page in discovered if page["ns"] == 6]
        for start in range(0, len(files), batch_size):
            chunk = files[start : start + batch_size]
            try:
                file_info.update(file_metadata(client, chunk))
            except (OSError, UnicodeError, ScrapeError) as exc:
                errors.extend(
                    {"pageid": page["pageid"], "stage": "imageinfo", "error": str(exc)}
                    for page in chunk
                )
        # Keep the first imageinfo observation separate from entries that gain
        # a local `download` member below. Uploads can change without a new
        # File-page wikitext revision, so revision checks alone are insufficient.
        initial_file_info = {pageid: dict(info) for pageid, info in file_info.items()}
        if download_files:
            total_file_bytes = 0
            for pageid, info in file_info.items():
                if info.get("status") == "no-upload":
                    continue
                if total_file_bytes + info["size"] > MAX_TOTAL_FILE_BYTES:
                    errors.append(
                        {
                            "pageid": pageid,
                            "stage": "file-download",
                            "error": "attachment total would exceed the size cap",
                        }
                    )
                    continue
                try:
                    info["download"] = _download_file(client, root, pageid, info)
                    total_file_bytes += info["size"]
                except (OSError, UnicodeError, ScrapeError) as exc:
                    errors.append(
                        {"pageid": pageid, "stage": "file-download", "error": str(exc)}
                    )
        if include_cargo:
            try:
                cargo = _download_cargo(client, root)
            except (OSError, UnicodeError, ScrapeError) as exc:
                errors.append({"stage": "cargo", "error": str(exc)})
        if stability_check:
            try:
                after = []
                for namespace in (0, 6):
                    after.extend(discover_namespace(client, namespace))
                if {page["pageid"]: page for page in after} != {
                    page["pageid"]: page for page in discovered
                }:
                    drift.append("page inventory changed during capture")
                else:
                    for start in range(0, len(after), batch_size):
                        chunk = after[start : start + batch_size]
                        latest = latest_metadata(client, chunk)
                        for page in chunk:
                            saved = metadata[page["pageid"]]
                            if (
                                latest[page["pageid"]]["revision_id"]
                                != saved["revision_id"]
                            ):
                                drift.append(
                                    f"page {page['pageid']} changed revision during capture"
                                )
                for start in range(0, len(files), batch_size):
                    chunk = files[start : start + batch_size]
                    latest_files = file_metadata(client, chunk)
                    for page in chunk:
                        pageid = page["pageid"]
                        if (
                            pageid in initial_file_info
                            and latest_files[pageid] != initial_file_info[pageid]
                        ):
                            drift.append(
                                f"file {pageid} upload metadata changed during capture"
                            )
            except (OSError, UnicodeError, ScrapeError) as exc:
                errors.append({"stage": "stability", "error": str(exc)})
    except (OSError, UnicodeError, ScrapeError) as exc:
        errors.append({"stage": "discovery-or-metadata", "error": str(exc)})
    pages = [captured[pageid] for pageid in sorted(captured)]
    links = []
    try:
        links = _links(root, pages)
    except (OSError, UnicodeError, ScrapeError) as exc:
        errors.append({"stage": "links", "error": str(exc)})
    link_relative = None
    links_sha256 = None
    if links:
        try:
            raw_links = "".join(
                json.dumps(item, sort_keys=True) + "\n" for item in links
            ).encode("utf-8")
            links_sha256 = _sha256(raw_links)
            link_relative = f"outbound-links/{links_sha256}.jsonl"
            _immutable_bytes(root / link_relative, raw_links)
        except (OSError, UnicodeError, ScrapeError) as exc:
            errors.append({"stage": "links", "error": str(exc)})
            link_relative = None
            links_sha256 = None
            links = []
    skipped = []
    if not stability_check:
        skipped.append("stability_check")
    if not include_cargo:
        skipped.append("cargo")
    if not download_files:
        skipped.append("file_downloads")
    manifest = {
        "schema": SCHEMA,
        "captured_utc": _now_utc(),
        "source": API_URL,
        "source_guidance": "https://cmp.wiki/wiki/CMP_Wiki:For_agents",
        "license": "CC BY-SA 4.0",
        "attribution": "cmp.wiki and the credited page authors",
        "authority": {
            "imported_claims": False,
            "imported_coordinates": False,
            "execution_authorized": False,
        },
        "status": "complete"
        if (
            not errors
            and not drift
            and not skipped
            and len(captured) == len(discovered)
        )
        else "incomplete",
        "requested_scope": {
            "namespace_0": True,
            "namespace_6": True,
            "imageinfo": True,
            "cargo": include_cargo,
            "stability_check": stability_check,
            "file_downloads": download_files,
        },
        "skipped": skipped,
        "summary": {
            "discovered_main": sum(page["ns"] == 0 for page in discovered),
            "discovered_files": sum(page["ns"] == 6 for page in discovered),
            "captured_pages": len(pages),
            "imageinfo_pages": len(file_info),
            "downloaded_files": sum("download" in info for info in file_info.values()),
            "outbound_links": len(links),
            "requests": client.requests,
        },
        "pages": pages,
        "file_metadata": file_info,
        "cargo": cargo,
        "outbound_links_path": link_relative,
        "outbound_links_sha256": links_sha256,
        "errors": errors,
        "drift": drift,
    }
    _atomic_json(root / "manifest.json", manifest)
    return manifest, 0 if manifest["status"] == "complete" else 2


def _read_archive_file(root: Path, relative: str, maximum: int) -> bytes:
    """Read a bounded regular archive file without following component links."""
    if (
        not isinstance(relative, str)
        or not relative
        or "\\" in relative
        or any(part in ("", ".", "..") for part in relative.split("/"))
        or not hasattr(os, "O_NOFOLLOW")
        or not hasattr(os, "O_DIRECTORY")
    ):
        raise ScrapeError("archive path is malformed or safe opening is unavailable")
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_NOFOLLOW
    descriptors = []
    try:
        descriptors.append(os.open(root, directory_flags))
        parts = relative.split("/")
        for component in parts[:-1]:
            descriptors.append(
                os.open(component, directory_flags, dir_fd=descriptors[-1])
            )
        descriptors.append(os.open(parts[-1], file_flags, dir_fd=descriptors[-1]))
        metadata = os.fstat(descriptors[-1])
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > maximum:
            raise ScrapeError("archive member is not a bounded regular file")
        with os.fdopen(os.dup(descriptors[-1]), "rb") as stream:
            raw = stream.read(maximum + 1)
        if len(raw) > maximum:
            raise ScrapeError("archive member exceeds its size cap")
        return raw
    except OSError as exc:
        raise ScrapeError(
            f"archive member is unavailable or unsafe: {relative}"
        ) from exc
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def verify(root: Path) -> tuple[dict, int]:
    try:
        manifest = _json_bytes(_read_archive_file(root, "manifest.json", MAX_API_BYTES))
        if manifest.get("schema") != SCHEMA or not isinstance(
            manifest.get("pages"), list
        ):
            raise ScrapeError("archive manifest schema or page list differs")
        seen_ids = set()
        seen_revisions = set()
        for page in manifest["pages"]:
            if not isinstance(page, dict):
                raise ScrapeError("archive page entry is malformed")
            if (
                type(page.get("pageid")) is not int
                or type(page.get("revision_id")) is not int
                or page["pageid"] in seen_ids
                or page["revision_id"] in seen_revisions
            ):
                raise ScrapeError("archive page identities are malformed or duplicated")
            seen_ids.add(page["pageid"])
            seen_revisions.add(page["revision_id"])
            expected = f"pages/{page['pageid']:06d}/{page['revision_id']}.wikitext"
            if page.get("path") != expected:
                raise ScrapeError("archive page path differs")
            raw = _read_archive_file(root, expected, MAX_API_BYTES)
            if (
                len(raw) != page.get("bytes")
                or len(raw) != page.get("expected_length")
                or _sha256(raw) != page.get("sha256")
            ):
                raise ScrapeError(f"archive page hash differs: {expected}")
        summary = manifest.get("summary")
        if not isinstance(summary, dict) or summary.get("captured_pages") != len(
            seen_ids
        ):
            raise ScrapeError("archive summary page count differs")
        file_page_ids = {
            str(page["pageid"]) for page in manifest["pages"] if page.get("ns") == 6
        }
        if manifest.get("status") == "complete" and (
            manifest.get("errors")
            or manifest.get("drift")
            or manifest.get("skipped")
            or summary.get("discovered_main")
            != sum(page.get("ns") == 0 for page in manifest["pages"])
            or summary.get("discovered_files") != len(file_page_ids)
            or any(page.get("ns") not in (0, 6) for page in manifest["pages"])
            or summary.get("discovered_files") != summary.get("imageinfo_pages")
            or manifest.get("cargo") is None
        ):
            raise ScrapeError("complete archive has skipped or missing capture stages")
        file_info = manifest.get("file_metadata")
        if not isinstance(file_info, dict):
            raise ScrapeError("file metadata inventory is malformed")
        if (
            not set(file_info).issubset(file_page_ids)
            or summary.get("imageinfo_pages") != len(file_info)
            or (
                manifest.get("status") == "complete" and set(file_info) != file_page_ids
            )
        ):
            raise ScrapeError("file metadata inventory differs from File pages")
        downloaded = 0
        for pageid_text, info in file_info.items():
            if not isinstance(info, dict) or not pageid_text.isdigit():
                raise ScrapeError("file metadata page identity is malformed")
            if info.get("status") == "no-upload":
                continue
            if info.get("status") != "metadata-only":
                raise ScrapeError("file metadata status is malformed")
            if (
                type(info.get("size")) is not int
                or info["size"] < 0
                or not isinstance(info.get("sha1"), str)
                or re.fullmatch(r"[0-9a-f]{40}", info["sha1"]) is None
                or not isinstance(info.get("url"), str)
                or not _same_origin(info["url"], "/w/images/")
                or not isinstance(info.get("mime"), str)
            ):
                raise ScrapeError("saved imageinfo facts are malformed")
            _utc(info.get("timestamp"))
            entry = info.get("download")
            if entry is None:
                continue
            if not isinstance(entry, dict):
                raise ScrapeError("downloaded file entry is malformed")
            expected = f"files/{int(pageid_text):06d}/{info['sha1']}.bin"
            if (
                entry.get("path") != expected
                or entry.get("source_sha1") != info["sha1"]
                or entry.get("source_url") != info["url"]
            ):
                raise ScrapeError("downloaded file identity differs from imageinfo")
            raw = _read_archive_file(root, expected, MAX_FILE_BYTES)
            if (
                len(raw) != info["size"]
                or len(raw) != entry.get("bytes")
                or _sha256(raw) != entry.get("sha256")
                or hashlib.sha1(raw, usedforsecurity=False).hexdigest() != info["sha1"]
            ):
                raise ScrapeError(f"downloaded file hash differs: {expected}")
            downloaded += 1
        if downloaded != manifest.get("summary", {}).get("downloaded_files"):
            raise ScrapeError("downloaded file count differs")
        if manifest.get("status") == "complete" and downloaded != sum(
            info.get("status") == "metadata-only" for info in file_info.values()
        ):
            raise ScrapeError("complete archive omitted uploaded file bytes")
        cargo = manifest.get("cargo")
        if cargo is not None:
            if not isinstance(cargo, dict):
                raise ScrapeError("saved Cargo manifest is malformed")
            generated = _utc(cargo.get("generated"))
            folder = "data/" + generated.replace("-", "").replace(":", "")
            if (
                cargo.get("license") != "CC BY-SA 4.0"
                or cargo.get("index_url") != DATA_INDEX_URL
                or cargo.get("index_path") != f"{folder}/index.json"
                or not isinstance(cargo.get("index_sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}", cargo["index_sha256"]) is None
                or not isinstance(cargo.get("tables"), list)
                or len(cargo["tables"]) != len(EXPECTED_CARGO_TABLES)
            ):
                raise ScrapeError("saved Cargo index identity is malformed")
            seen_tables = set()
            for entry in cargo["tables"]:
                if not isinstance(entry, dict):
                    raise ScrapeError("saved Cargo table entry is malformed")
                name = entry.get("table")
                if (
                    name not in EXPECTED_CARGO_TABLES
                    or name in seen_tables
                    or entry.get("url") != f"https://cmp.wiki/data/{name}.json"
                    or entry.get("path") != f"{folder}/{name}.json"
                    or not isinstance(entry.get("sha256"), str)
                    or re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) is None
                    or type(entry.get("bytes")) is not int
                    or not 0 <= entry["bytes"] <= MAX_DATA_BYTES
                    or type(entry.get("count")) is not int
                    or entry["count"] < 0
                ):
                    raise ScrapeError("saved Cargo table identity is malformed")
                seen_tables.add(name)
            if seen_tables != EXPECTED_CARGO_TABLES:
                raise ScrapeError("saved Cargo table names are incomplete")
            cargo_raw = {}
            for path, digest in [(cargo["index_path"], cargo["index_sha256"])] + [
                (table["path"], table["sha256"]) for table in cargo["tables"]
            ]:
                raw = _read_archive_file(root, path, MAX_DATA_BYTES)
                if _sha256(raw) != digest:
                    raise ScrapeError(f"Cargo archive hash differs: {path}")
                cargo_raw[path] = raw
            index = _json_bytes(cargo_raw[cargo["index_path"]])
            index_tables = index.get("tables")
            if (
                index.get("generated") != cargo.get("generated")
                or index.get("license") != cargo.get("license")
                or not isinstance(index_tables, list)
                or len(index_tables) != len(EXPECTED_CARGO_TABLES)
                or any(not isinstance(table, dict) for table in index_tables)
            ):
                raise ScrapeError("saved Cargo index metadata differs from manifest")
            inventory = {table.get("table"): table for table in index_tables}
            if set(inventory) != EXPECTED_CARGO_TABLES or len(cargo["tables"]) != len(
                inventory
            ):
                raise ScrapeError("saved Cargo table inventory is incomplete")
            for entry in cargo["tables"]:
                metadata = inventory.get(entry["table"])
                document = _json_bytes(cargo_raw[entry["path"]])
                if (
                    metadata is None
                    or metadata.get("url") != entry["url"]
                    or metadata.get("count") != entry["count"]
                    or not isinstance(metadata.get("fields"), list)
                    or document.get("table") != entry["table"]
                    or document.get("generated") != index["generated"]
                    or document.get("license") != index["license"]
                    or document.get("fields") != metadata.get("fields")
                    or document.get("count") != metadata.get("count")
                    or not isinstance(document.get("rows"), list)
                    or len(document["rows"]) != metadata.get("count")
                    or any(not isinstance(row, dict) for row in document["rows"])
                    or len(cargo_raw[entry["path"]]) != entry["bytes"]
                ):
                    raise ScrapeError(
                        f"saved Cargo table {entry['table']} differs from index"
                    )
        links_path = manifest.get("outbound_links_path")
        if links_path:
            if not isinstance(links_path, str) or not re.fullmatch(
                r"outbound-links/[0-9a-f]{64}\.jsonl", links_path
            ):
                raise ScrapeError("outbound link path is malformed")
            link_bytes = _read_archive_file(root, links_path, MAX_LINK_ARCHIVE_BYTES)
            if (
                _sha256(link_bytes) != manifest.get("outbound_links_sha256")
                or links_path != f"outbound-links/{_sha256(link_bytes)}.jsonl"
            ):
                raise ScrapeError("outbound link hash differs")
            links = link_bytes.decode("utf-8").splitlines()
            if len(links) != manifest["summary"]["outbound_links"]:
                raise ScrapeError("outbound link count differs")
        elif manifest.get("summary", {}).get("outbound_links") != 0:
            raise ScrapeError("outbound links are missing from the archive")
        complete = manifest.get("status") == "complete"
        return (
            {
                "schema": SCHEMA,
                "status": "verified-complete" if complete else "verified-incomplete",
                "pages": len(manifest["pages"]),
                "source_status": manifest.get("status"),
            },
            0 if complete else 2,
        )
    except (OSError, UnicodeError, KeyError, TypeError, ValueError) as exc:
        return {"schema": SCHEMA, "status": "failed", "error": str(exc)}, 2


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "Output: manifest.json; pages/<pageid>/<revid>.wikitext; "
            "state/<pageid>.json; files/<pageid>/<sha1>.bin; "
            "data/<generated>/{index,table}.json; "
            "outbound-links/<sha256>.jsonl. "
            "A complete default capture exits 0. Any skipped or failed stage "
            "is recorded in manifest.json and exits 2. "
            "Use --resume for a local partial archive, and --verify-only offline."
        ),
    )
    parser.add_argument(
        "output_dir", type=Path, help="local, private archive directory"
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="verify existing page bytes and fetch new revisions",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="verify saved archive without network access",
    )
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="minimum seconds between remote requests",
    )
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--max-requests", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=10)
    parser.add_argument("--no-stability-check", action="store_true")
    parser.add_argument("--no-cargo", action="store_true")
    parser.add_argument(
        "--no-file-downloads",
        action="store_true",
        help="retain imageinfo metadata only; archive remains incomplete",
    )
    args = parser.parse_args(argv)
    if args.verify_only:
        result, status = verify(args.output_dir)
    else:
        if (
            not 1 <= args.timeout <= 120
            or not 1 <= args.attempts <= 5
            or not 1 <= args.max_requests <= 10000
            or not 1 <= args.batch_size <= 20
            or not 0.1 <= args.interval <= 60
        ):
            parser.error(
                "timeout, attempts, request budget, batch size or interval is outside bounds"
            )
        client = WikiClient(
            timeout=args.timeout,
            interval=args.interval,
            attempts=args.attempts,
            max_requests=args.max_requests,
        )
        try:
            result, status = capture(
                client,
                args.output_dir,
                resume=args.resume,
                batch_size=args.batch_size,
                stability_check=not args.no_stability_check,
                include_cargo=not args.no_cargo,
                download_files=not args.no_file_downloads,
            )
        except (OSError, UnicodeError, ScrapeError) as exc:
            result, status = (
                {"schema": SCHEMA, "status": "failed", "error": str(exc)},
                2,
            )
    print(
        json.dumps(
            {
                key: value
                for key, value in result.items()
                if key != "pages" or not isinstance(value, list)
            },
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
        )
    )
    return status


if __name__ == "__main__":
    sys.exit(main())
