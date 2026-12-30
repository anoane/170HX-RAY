#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only drift check for every checkable checkout in the dated source ledger.

Exit 0: all observed refs match, or the manifest alone was validated.
Exit 1: at least one remote ref changed and none failed.
Exit 2: one or more remote queries failed or were ambiguous.
Exit 3: the static manifest is invalid. No result imports source claims.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import json
import re
import sys
from collections import Counter
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
from tools import check_upstream_tips as priority  # noqa: E402

MANIFEST_PATH = Path(__file__).with_name("all_upstream_tip_pins.json")
MANIFEST_SCHEMA = "170hx-xray-all-upstream-pins-v2"
RESULT_SCHEMA = "170hx-xray-all-upstream-check-v1"
SOURCE = "R&D/research-evidence/upstream-refresh-2026-12-30-console.md"
BASELINE_SOURCE = "R&D/research-evidence/repository-refresh-ledger-2026-12-10.md"
PIN_BASIS = (
    "console_ref_observed_2026-12-30; other_refs_retained_from_2026-12-29; "
    "baseline checkout commits retained from 2026-12-10 ledger; "
    "source semantics independently reviewed"
)
CHECKOUT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*\Z")
PIN_ID_RE = re.compile(r"git-[0-9]{3}\Z")
UTC_RE = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")


class InventoryError(ValueError):
    """The dated broad inventory cannot be checked unambiguously."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InventoryError("duplicate JSON key %r" % key)
        result[key] = value
    return result


def _canonical_repo(url):
    return url.casefold().removesuffix(".git")


def _valid_ref(ref):
    return (
        isinstance(ref, str)
        and priority.REF_RE.fullmatch(ref) is not None
        and ref.startswith("refs/heads/")
        and ".." not in ref
        and "//" not in ref
    )


def _valid_sha(value):
    return isinstance(value, str) and priority.SHA_RE.fullmatch(value) is not None


def load_manifest(path=MANIFEST_PATH):
    try:
        document = json.loads(
            Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InventoryError("cannot read broad inventory: %s" % exc) from exc
    if not isinstance(document, dict) or set(document) != {
        "schema",
        "constructed_utc",
        "source",
        "baseline_source",
        "pin_basis",
        "remotes",
        "checkouts",
    }:
        raise InventoryError("inventory root has missing or unknown members")
    if (
        document["schema"] != MANIFEST_SCHEMA
        or document["source"] != SOURCE
        or document["baseline_source"] != BASELINE_SOURCE
    ):
        raise InventoryError("inventory schema or source differs")
    if document["pin_basis"] != PIN_BASIS:
        raise InventoryError("inventory pin basis differs")
    if not isinstance(document["constructed_utc"], str) or not UTC_RE.fullmatch(
        document["constructed_utc"]
    ):
        raise InventoryError("constructed_utc is not a UTC second")
    try:
        datetime.datetime.strptime(document["constructed_utc"], "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise InventoryError("constructed_utc is not a real UTC date") from exc
    remotes = document["remotes"]
    checkouts = document["checkouts"]
    if not isinstance(remotes, list) or len(remotes) != 45:
        raise InventoryError("dated inventory requires 45 unique checkable refs")
    if not isinstance(checkouts, list) or len(checkouts) != 57:
        raise InventoryError("dated inventory requires all 57 ledger checkouts")
    pins = {}
    seen_refs = set()
    for index, pin in enumerate(remotes):
        if not isinstance(pin, dict) or set(pin) != {
            "id", "url", "ref", "commit", "baseline_commit"
        }:
            raise InventoryError("pin %d has missing or unknown members" % index)
        pin_id, url, ref, commit = (pin["id"], pin["url"], pin["ref"], pin["commit"])
        if not isinstance(pin_id, str) or PIN_ID_RE.fullmatch(pin_id) is None:
            raise InventoryError("pin %d has an invalid ID" % index)
        if pin_id in pins or not priority._valid_url(url) or not _valid_ref(ref):
            raise InventoryError("pin %s repeats or has an unsafe URL/ref" % pin_id)
        if not _valid_sha(commit) or not _valid_sha(pin["baseline_commit"]):
            raise InventoryError("pin %s has no exact current/baseline commit" % pin_id)
        ref_key = (_canonical_repo(url), ref)
        if ref_key in seen_refs:
            raise InventoryError("duplicate URL/ref under another pin ID")
        seen_refs.add(ref_key)
        pins[pin_id] = pin
    seen_checkouts = set()
    used_pins = set()
    historical = 0
    for index, item in enumerate(checkouts):
        if not isinstance(item, dict):
            raise InventoryError("checkout %d is not an object" % index)
        status = item.get("remote_checkability")
        common = {
            "checkout",
            "url",
            "ref",
            "ledger_remote_commit",
            "remote_checkability",
        }
        required = common | ({"pin_id"} if status == "checkable" else {"reason"})
        if (
            status not in ("checkable", "historical_local_only")
            or set(item) != required
        ):
            raise InventoryError("checkout %d has missing or unknown members" % index)
        name, url, ref, commit = (
            item["checkout"],
            item["url"],
            item["ref"],
            item["ledger_remote_commit"],
        )
        if (
            not isinstance(name, str)
            or CHECKOUT_RE.fullmatch(name) is None
            or name.startswith("/")
            or ".." in name
            or "//" in name
            or any(part in ("", ".", "..") for part in PurePosixPath(name).parts)
            or name in seen_checkouts
        ):
            raise InventoryError("checkout %d has unsafe or repeated name" % index)
        seen_checkouts.add(name)
        if (
            not priority._valid_url(url)
            or not _valid_ref(ref)
            or not _valid_sha(commit)
        ):
            raise InventoryError("checkout %s has invalid source identity" % name)
        if status == "checkable":
            pin_id = item["pin_id"]
            if not isinstance(pin_id, str) or pin_id not in pins:
                raise InventoryError("checkout %s has an unknown pin" % name)
            pin = pins[pin_id]
            if (_canonical_repo(url), ref, commit) != (
                _canonical_repo(pin["url"]),
                pin["ref"],
                pin["baseline_commit"],
            ):
                raise InventoryError("checkout %s disagrees with its pin" % name)
            used_pins.add(pin_id)
        else:
            historical += 1
            reason = item["reason"]
            if not isinstance(reason, str) or not 1 <= len(reason) <= 256:
                raise InventoryError("historical checkout has no reason")
    if historical != 1 or used_pins != set(pins):
        raise InventoryError("historical status or pin coverage differs from ledger")
    return document


def check(manifest, timeout=30, workers=4, probe=None):
    """Probe each unique remote once; checkout aliases remain explicit."""
    probe = priority.probe if probe is None else probe
    aliases: dict[str, list[str]] = {
        pin["id"]: [] for pin in manifest["remotes"]
    }
    for item in manifest["checkouts"]:
        if item["remote_checkability"] == "checkable":
            aliases[item["pin_id"]].append(item["checkout"])
    requests = [
        {
            "name": pin["id"],
            "url": pin["url"],
            "ref": pin["ref"],
            "commit": pin["commit"],
        }
        for pin in manifest["remotes"]
    ]

    def call_one(pin):
        try:
            observed = probe(pin, timeout=timeout)
        except Exception as exc:  # noqa: BLE001 - a failed probe is an explicit no-authority error
            observed = {
                "name": pin["name"],
                "url": pin["url"],
                "ref": pin["ref"],
                "pinned_commit": pin["commit"],
                "status": "remote_error",
                "reason": "probe raised %s" % type(exc).__name__,
            }
        if (
            not isinstance(observed, dict)
            or observed.get("name") != pin["name"]
            or observed.get("url") != pin["url"]
            or observed.get("ref") != pin["ref"]
            or observed.get("pinned_commit") != pin["commit"]
            or observed.get("status") not in ("current", "changed", "remote_error")
            or (
                observed.get("status") in ("current", "changed")
                and (
                    not _valid_sha(observed.get("observed_commit"))
                    or (observed["observed_commit"] == pin["commit"])
                    != (observed["status"] == "current")
                )
            )
            or (
                observed.get("status") == "remote_error"
                and not isinstance(observed.get("reason"), str)
            )
        ):
            observed = {
                "name": pin["name"],
                "url": pin["url"],
                "ref": pin["ref"],
                "pinned_commit": pin["commit"],
                "status": "remote_error",
                "reason": "probe returned malformed or mismatched result",
            }
        return {**observed, "checkouts": aliases[pin["name"]]}

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(call_one, requests))
    counts = Counter(item["status"] for item in results)
    if counts["remote_error"]:
        decision, exit_code = "REMOTE_ERROR", 2
    elif counts["changed"]:
        decision, exit_code = "REVIEW_REQUIRED", 1
    else:
        decision, exit_code = "NO_CHANGE", 0
    return {
        "schema": RESULT_SCHEMA,
        "source": manifest["source"],
        "pin_basis": manifest["pin_basis"],
        "decision": decision,
        "summary": {
            "checkable_refs": len(results),
            "checkable_checkout_aliases": sum(len(v) for v in aliases.values()),
            "historical_local_only": 1,
            "current": counts["current"],
            "changed": counts["changed"],
            "remote_error": counts["remote_error"],
        },
        "results": results,
        "authority": {
            "updated_pins": False,
            "imported_coordinates": False,
            "execution_authorized": False,
        },
    }, exit_code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= 120 or not 1 <= args.workers <= 4:
        parser.error("--timeout must be 1..120 and --workers must be 1..4")
    try:
        manifest = load_manifest(args.manifest)
    except InventoryError as exc:
        print(
            json.dumps(
                {
                    "schema": RESULT_SCHEMA,
                    "decision": "MANIFEST_ERROR",
                    "error": str(exc),
                },
                sort_keys=True,
            )
        )
        return 3
    if args.validate_only:
        report = {
            "schema": RESULT_SCHEMA,
            "decision": "MANIFEST_VALIDATED_ONLY",
            "source": manifest["source"],
            "summary": {
                "checkable_refs": 45,
                "checkout_entries": 57,
                "remote_queries": 0,
            },
            "authority": {
                "updated_pins": False,
                "imported_coordinates": False,
                "execution_authorized": False,
            },
        }
        print(json.dumps(report, sort_keys=True, indent=2))
        return 0
    report, status = check(manifest, timeout=args.timeout, workers=args.workers)
    print(json.dumps(report, sort_keys=True, indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
