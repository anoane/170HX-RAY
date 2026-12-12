#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Catalog CMP Wiki Source templates without treating repeated citations as votes.

Input is a private revision archive made by scrape_cmp_wiki.py. Output contains
wiki text excerpts and belongs in a local research directory, not a public
release. This tool is offline and never changes XRAY's fuse map or planner.
"""

from __future__ import annotations

import argparse
import bisect
import datetime
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.parse
from collections import defaultdict
from pathlib import Path

ARCHIVE_SCHEMA = "170hx-xray-cmp-wiki-snapshot-v1"
CATALOG_SCHEMA = "170hx-xray-cmp-wiki-source-catalog-v1"
MAX_MANIFEST_BYTES = 32_000_000
MAX_PAGE_BYTES = 16_000_000
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
URL_RE = re.compile(r"https?://[^\s\]\[<>\"'|{}]+")
MASK_RE = re.compile(
    r"<!--.*?-->|<(?:nowiki|pre|syntaxhighlight)(?:\s[^>]*)?>.*?</(?:nowiki|pre|syntaxhighlight)\s*>",
    re.IGNORECASE | re.DOTALL,
)
DISCORD_HOSTS = {
    "discord.com",
    "discordapp.com",
    "ptb.discord.com",
    "canary.discord.com",
}
DISCORD_EPOCH_UTC = datetime.datetime(
    2015,
    1,
    1,
    tzinfo=datetime.timezone.utc,  # noqa: UP017 -- Python 3.9
)
TRACKING_KEYS = {"fbclid", "gclid"}


class CatalogError(ValueError):
    """The archive or a requested output is incomplete or ambiguous."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CatalogError("duplicate JSON key in archive manifest")
        result[key] = value
    return result


def _json_file(path: Path, maximum: int) -> dict:
    with path.open("rb") as stream:
        raw = stream.read(maximum + 1)
    if len(raw) > maximum:
        raise CatalogError(f"input exceeds size cap: {path}")
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"invalid JSON: {path}: {exc}") from exc
    if not isinstance(document, dict):
        raise CatalogError("manifest is not a JSON object")
    return document


def _verified_archive_status(root: Path) -> str:
    """Use the scraper's offline closure check before counting any sources."""
    script = Path(__file__).with_name("scrape_cmp_wiki.py")
    spec = importlib.util.spec_from_file_location(
        "xray_cmp_wiki_archive_verifier", script
    )
    if spec is None or spec.loader is None:
        raise CatalogError("CMP Wiki archive verifier is unavailable")
    verifier = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(verifier)
        result, _ = verifier.verify(root)
    except (OSError, ImportError) as exc:
        raise CatalogError(f"CMP Wiki archive verifier is unavailable: {exc}") from exc
    if result.get("status") == "failed":
        raise CatalogError(
            "wiki archive failed offline verification: "
            + str(result.get("error", "unspecified integrity failure"))
        )
    if result.get("status") not in ("verified-complete", "verified-incomplete"):
        raise CatalogError("wiki archive verifier returned an unknown status")
    return result["source_status"]


def _mask_inactive(text: str) -> str:
    """Preserve character offsets while excluding comments and nowiki blocks."""
    return MASK_RE.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), text)


def _token_at(text: str, index: int, top: str | None) -> str | None:
    """Resolve contiguous closing braces using the actual open construct."""
    if top == "{{{" and text.startswith("}}}", index):
        return "}}}"
    if top == "{{" and text.startswith("}}", index):
        return "}}"
    if top == "[[" and text.startswith("]]", index):
        return "]]"
    for candidate in ("{{{", "{{", "[["):
        if text.startswith(candidate, index):
            return candidate
    return None


def _top_level_parts(body: str, separator: str) -> list[str]:
    parts = []
    stack: list[str] = []
    start = 0
    index = 0
    while index < len(body):
        token = _token_at(body, index, stack[-1] if stack else None)
        if token is not None:
            if token in ("{{{", "{{", "[["):
                stack.append(token)
            elif stack and stack[-1] == {"}}}": "{{{", "}}": "{{", "]]": "[["}.get(
                token
            ):
                stack.pop()
            index += len(token)
            continue
        if body[index] == separator and not stack:
            parts.append(body[start:index])
            start = index + 1
        index += 1
    parts.append(body[start:])
    return parts


def _source_name(body: str) -> bool:
    return _top_level_parts(body, "|")[0].strip().casefold() == "source"


def source_templates(text: str) -> tuple[list[dict], list[dict]]:
    """Return complete Source templates and explicit unclosed-template issues."""
    masked = _mask_inactive(text)
    stack: list[tuple[str, int]] = []
    templates = []
    issues = []
    position = 0
    while position < len(masked):
        token = _token_at(masked, position, stack[-1][0] if stack else None)
        if token is None:
            position += 1
            continue
        if token in ("{{{", "{{", "[["):
            stack.append((token, position))
        elif (
            token in ("}}}", "]]")
            and stack
            and stack[-1][0] == {"}}}": "{{{", "]]": "[["}[token]
        ):
            stack.pop()
        elif token == "}" * 2 and stack and stack[-1][0] == "{{":
            _, start = stack.pop()
            body = text[start + 2 : position]
            if _source_name(body):
                templates.append(
                    {
                        "char_offset": start,
                        "end_char_offset": position + 2,
                        "raw_template": text[start : position + 2],
                        "body": body,
                    }
                )
        position += len(token)
    for kind, start in stack:
        if kind == "{{" and _source_name(text[start + 2 :]):
            issues.append({"kind": "unclosed_source_template", "char_offset": start})
    def template_offset(item: dict[str, object]) -> int:
        offset = item["char_offset"]
        if not isinstance(offset, int):
            raise CatalogError("source template has no numeric offset")
        return offset

    templates.sort(key=template_offset)
    return templates, issues


def _first_url(value: str) -> str | None:
    match = URL_RE.search(value)
    return match.group(0).rstrip(".,;)") if match else None


def source_identity(value: str | None) -> tuple[str | None, str, bool]:
    """Return conservative underlying-source key, type, and mutable flag."""
    if not value:
        return None, "unlinked", True
    url = _first_url(value)
    if url is None:
        return None, "non-url", True
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return None, "invalid-url", True
    host = (parsed.hostname or "").casefold()
    if (
        parsed.scheme.casefold() not in ("http", "https")
        or not host
        or parsed.username
        or parsed.password
    ):
        return None, "invalid-url", True
    path = urllib.parse.unquote(parsed.path)
    parts = [part for part in path.split("/") if part]
    if (
        host in DISCORD_HOSTS
        and len(parts) >= 4
        and parts[0] == "channels"
        and all(part.isdecimal() for part in parts[1:4])
    ):
        return "discord:" + ":".join(parts[1:4]), "discord-message", False
    if host == "github.com" and len(parts) >= 4:
        repo = "/".join(part.casefold() for part in parts[:2])
        action, commit = parts[2], parts[3]
        if action == "commit" and re.fullmatch(r"[0-9a-fA-F]{7,40}", commit):
            return (
                f"github-commit:{repo}@{commit.casefold()}",
                "github-commit",
                len(commit) < 40,
            )
        if action in ("blob", "tree") and re.fullmatch(r"[0-9a-fA-F]{40}", commit):
            suffix = "/".join(parts[4:])
            return (
                f"github-{action}:{repo}@{commit.casefold()}:{suffix}",
                f"github-{action}",
                False,
            )
    if (
        host == "gist.github.com"
        and len(parts) >= 2
        and re.fullmatch(r"[0-9a-fA-F]{8,40}", parts[1])
    ):
        revision = (
            parts[2].casefold()
            if len(parts) >= 3 and re.fullmatch(r"[0-9a-fA-F]{40}", parts[2])
            else None
        )
        return (
            f"github-gist:{parts[1].casefold()}" + (f"@{revision}" if revision else ""),
            "github-gist",
            revision is None,
        )
    query = [
        (key, item)
        for key, item in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        if not key.casefold().startswith("utm_") and key.casefold() not in TRACKING_KEYS
    ]
    try:
        port = parsed.port
    except ValueError:
        return None, "invalid-url", True
    scheme = parsed.scheme.casefold()
    default_port = 80 if scheme == "http" else 443
    authority = host + (f":{port}" if port is not None and port != default_port else "")
    canonical = urllib.parse.urlunsplit(
        (
            scheme,
            authority,
            parsed.path.rstrip("/") or "/",
            urllib.parse.urlencode(sorted(query)),
            parsed.fragment,
        )
    )
    return f"url:{canonical}", "url", True


def _date_status(value: str | None) -> str:
    if value is None or value == "":
        return "missing"
    if DATE_RE.fullmatch(value) is None:
        return "malformed"
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return "malformed"
    return "valid"


def discord_message_created_utc(source_id: str | None) -> str | None:
    """Derive a Discord message's UTC creation time from its Snowflake ID.

    This dates the linked message, not necessarily the event described in it.
    An out-of-range or malformed ID has no derived time; never use the wiki's
    editable source date as a silent replacement.
    """
    if not source_id or not source_id.startswith("discord:"):
        return None
    message_id = source_id.rsplit(":", 1)[-1]
    if not message_id.isdecimal() or len(message_id) > 20:
        return None
    number = int(message_id)
    if number > (1 << 64) - 1:
        return None
    created = DISCORD_EPOCH_UTC + datetime.timedelta(milliseconds=number >> 22)
    return created.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _parse_template(template: dict, page: dict, line_starts: list[int]) -> dict:
    parts = _top_level_parts(template["body"], "|")
    fields = {}
    issues = []
    positional = []
    for part in parts[1:]:
        pair = _top_level_parts(part, "=")
        if len(pair) < 2:
            positional.append(part.strip())
            continue
        key = pair[0].strip().casefold()
        value = "=".join(pair[1:]).strip()
        if not key or key in fields:
            issues.append("empty_or_duplicate_field")
            continue
        fields[key] = value
    if positional:
        issues.append("positional_field")
    report_date = fields.get("date")
    date_status = _date_status(report_date)
    if date_status != "valid":
        issues.append(f"source_date_{date_status}")
    link = fields.get("link")
    repo = fields.get("repo")
    if link and repo:
        issues.append("link_and_repo_both_present")
    if len(URL_RE.findall(link or repo or "")) > 1:
        issues.append("multiple_urls_in_source_field")
    source_id, source_type, mutable = source_identity(link or repo)
    if source_id is None:
        issues.append("source_identity_missing")
    message_created_utc = discord_message_created_utc(source_id)
    source_date_day_offset = None
    if (message_created_utc is not None and date_status == "valid" and
            report_date is not None):
        source_date_day_offset = (
            datetime.date.fromisoformat(report_date)
            - datetime.date.fromisoformat(message_created_utc[:10])
        ).days
    offset = template["char_offset"]
    return {
        "pageid": page["pageid"],
        "revision_id": page["revision_id"],
        "page_title": page["title"],
        "page_url": page["url"],
        "wiki_last_edit_utc": page["last_edit_utc"],
        "line": bisect.bisect_right(line_starts, offset),
        "char_offset": offset,
        "raw_template": template["raw_template"],
        "handle": fields.get("handle"),
        "source_date": report_date,
        "source_date_status": date_status,
        "link": link,
        "repo": repo,
        "note": fields.get("note"),
        "fields": fields,
        "source_id": source_id,
        "source_type": source_type,
        "source_url_mutable": mutable,
        "message_created_utc_from_snowflake": message_created_utc,
        "source_date_day_offset_from_message_utc": source_date_day_offset,
        "issues": sorted(set(issues)),
    }


def _pages(root: Path, manifest: dict):
    if manifest.get("schema") != ARCHIVE_SCHEMA or not isinstance(
        manifest.get("pages"), list
    ):
        raise CatalogError("unsupported or malformed wiki archive manifest")
    seen = set()
    for page in manifest["pages"]:
        if not isinstance(page, dict):
            raise CatalogError("malformed manifest page entry")
        pageid, revid = page.get("pageid"), page.get("revision_id")
        if (
            type(pageid) is not int
            or pageid < 1
            or type(revid) is not int
            or revid < 1
            or pageid in seen
        ):
            raise CatalogError("duplicate or malformed page identity")
        seen.add(pageid)
        relative = f"pages/{pageid:06d}/{revid}.wikitext"
        if page.get("path") != relative:
            raise CatalogError("unexpected page path")
        for key in ("title", "url", "last_edit_utc"):
            if not isinstance(page.get(key), str):
                raise CatalogError(f"missing page {key}")
        location = root / relative
        if not location.resolve().is_relative_to(root.resolve()):
            raise CatalogError("page path escapes archive")
        with location.open("rb") as stream:
            raw = stream.read(MAX_PAGE_BYTES + 1)
        if len(raw) > MAX_PAGE_BYTES or page.get("bytes") != len(raw):
            raise CatalogError("page byte count differs or exceeds cap")
        if hashlib.sha256(raw).hexdigest() != page.get("sha256"):
            raise CatalogError("page SHA-256 differs")
        try:
            text = raw.decode("utf-8")
        except UnicodeError as exc:
            raise CatalogError("page is not UTF-8") from exc
        yield page, text


def catalog(
    root: Path, allow_incomplete: bool = False
) -> tuple[dict, list[dict], list[dict]]:
    manifest = _json_file(root / "manifest.json", MAX_MANIFEST_BYTES)
    verified_status = _verified_archive_status(root)
    capture_status = manifest.get("status")
    if capture_status != verified_status:
        raise CatalogError("wiki archive status changed during verification")
    if capture_status != "complete" and not allow_incomplete:
        raise CatalogError(
            "wiki capture is incomplete; pass --allow-incomplete to catalog its captured subset"
        )
    occurrences = []
    parser_issues = []
    for page, content in _pages(root, manifest):
        line_starts = [0] + [match.end() for match in re.finditer("\n", content)]
        templates, issues = source_templates(content)
        for issue in issues:
            parser_issues.append(
                {"pageid": page["pageid"], "revision_id": page["revision_id"], **issue}
            )
        for template in templates:
            occurrences.append(_parse_template(template, page, line_starts))
    grouped = defaultdict(list)
    unlinked = 0
    for item in occurrences:
        if item["source_id"] is None:
            unlinked += 1
        else:
            grouped[item["source_id"]].append(item)
    sources = []
    for source_id, items in grouped.items():
        source_dates = sorted(
            {
                item["source_date"]
                for item in items
                if item["source_date_status"] == "valid"
            }
        )
        mutable = any(item["source_url_mutable"] for item in items)
        message_created_utc = items[0]["message_created_utc_from_snowflake"]
        sources.append(
            {
                "source_id": source_id,
                "source_type": items[0]["source_type"],
                "occurrences": len(items),
                "distinct_pages": len({item["pageid"] for item in items}),
                "pageids": sorted({item["pageid"] for item in items}),
                "source_dates": source_dates,
                "message_created_utc_from_snowflake": message_created_utc,
                "source_date_day_offsets_from_message_utc": sorted(
                    {
                        item["source_date_day_offset_from_message_utc"]
                        for item in items
                        if item["source_date_day_offset_from_message_utc"] is not None
                    }
                ),
                "immutable_date_conflict": not mutable and len(source_dates) > 1,
                "handles": sorted({item["handle"] for item in items if item["handle"]}),
                "raw_urls": sorted(
                    {
                        (item["link"] or item["repo"])
                        for item in items
                        if item["link"] or item["repo"]
                    }
                ),
                "mutable": mutable,
            }
        )
    sources.sort(key=lambda item: (-item["occurrences"], item["source_id"]))
    issue_counts: defaultdict[str, int] = defaultdict(int)
    for item in occurrences:
        for issue in item["issues"]:
            issue_counts[issue] += 1
    summary = {
        "schema": CATALOG_SCHEMA,
        "archive_schema": ARCHIVE_SCHEMA,
        "capture_status": capture_status,
        "capture_time_utc": manifest.get("captured_utc"),
        "archive_license": manifest.get("license"),
        "archive_attribution": manifest.get("attribution"),
        "pages_cataloged": len(manifest["pages"]),
        "source_template_occurrences": len(occurrences),
        "distinct_linked_sources": len(sources),
        "unlinked_occurrences": unlinked,
        "duplicate_occurrences": sum(
            max(0, item["occurrences"] - 1) for item in sources
        ),
        "repeated_across_pages": sum(item["distinct_pages"] > 1 for item in sources),
        "immutable_source_date_conflicts": sum(
            item["immutable_date_conflict"] for item in sources
        ),
        "discord_message_sources_with_derived_utc": sum(
            item["source_type"] == "discord-message"
            and item["message_created_utc_from_snowflake"] is not None
            for item in sources
        ),
        "discord_message_sources_with_cited_date_over_one_day_away": sum(
            item["source_type"] == "discord-message"
            and any(
                abs(offset) > 1
                for offset in item["source_date_day_offsets_from_message_utc"]
            )
            for item in sources
        ),
        "template_issue_counts": dict(sorted(issue_counts.items())),
        "parser_issues": parser_issues,
        "interpretation": "A normalized source ID groups repeated links; neither an ID nor an occurrence is automatically an independent report or verified GPU observation.",
    }
    return summary, occurrences, sources


def write_catalog(
    output_dir: Path, summary: dict, occurrences: list[dict], sources: list[dict]
) -> None:
    if output_dir.exists():
        raise CatalogError(
            "output directory already exists; choose a fresh local research path"
        )
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(
        tempfile.mkdtemp(prefix=".cmp-wiki-catalog-", dir=output_dir.parent)
    )
    try:
        payloads = {
            "summary.json": json.dumps(
                summary, sort_keys=True, indent=2, ensure_ascii=False
            )
            + "\n",
            "occurrences.jsonl": "".join(
                json.dumps(item, sort_keys=True, ensure_ascii=False) + "\n"
                for item in occurrences
            ),
            "sources.jsonl": "".join(
                json.dumps(item, sort_keys=True, ensure_ascii=False) + "\n"
                for item in sources
            ),
        }
        for name, payload in payloads.items():
            with (temporary / name).open("xb") as stream:
                stream.write(payload.encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
        if output_dir.exists():
            raise CatalogError("output directory appeared during catalog write")
        temporary.rename(output_dir)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "archive_dir", type=Path, help="private output directory of scrape_cmp_wiki.py"
    )
    parser.add_argument(
        "output_dir", type=Path, help="fresh local directory for JSON/JSONL catalog"
    )
    parser.add_argument(
        "--allow-incomplete",
        action="store_true",
        help="label and catalog an incomplete snapshot",
    )
    args = parser.parse_args(argv)
    try:
        summary, occurrences, sources = catalog(args.archive_dir, args.allow_incomplete)
        write_catalog(args.output_dir, summary, occurrences, sources)
    except (OSError, UnicodeError, CatalogError) as exc:
        print(f"source catalog failed: {exc}", file=sys.stderr)
        return 2
    print(
        json.dumps(
            {key: value for key, value in summary.items() if key != "parser_issues"},
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
