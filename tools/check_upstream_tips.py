#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only upstream-tip drift check against reviewed, dated Git pins.

Exit 0: all nine refs still match. Exit 1: at least one ref changed and every
probe succeeded. Exit 2: a remote probe failed or returned ambiguous data.
Exit 3: the pinned manifest is invalid. A changed tip is a request for human
source review, never a new fuse coordinate or execution authorization.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

PIN_PATH = Path(__file__).with_name("upstream_tip_pins.json")
PIN_SCHEMA = "170hx-xray-upstream-tip-pins-v1"
RESULT_SCHEMA = "170hx-xray-upstream-tip-check-v1"
SHA_RE = re.compile(r"[0-9a-f]{40}\Z")
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
REF_RE = re.compile(r"(?:HEAD|refs/heads/[A-Za-z0-9][A-Za-z0-9._/-]*)\Z")


class PinError(ValueError):
    """The manifest cannot be used as an unambiguous source pin."""


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PinError("duplicate JSON key %r" % key)
        result[key] = value
    return result


def _valid_url(value):
    if not isinstance(value, str):
        return False
    parts = urlsplit(value)
    if (
        parts.scheme != "https"
        or parts.hostname not in ("github.com", "gist.github.com")
        or parts.netloc != parts.hostname
        or parts.query
        or parts.fragment
    ):
        return False
    segments = parts.path.strip("/").split("/")
    expected = 1 if parts.hostname == "gist.github.com" else 2
    return (
        len(segments) == expected
        and segments[-1].endswith(".git")
        and all(NAME_RE.fullmatch(segment) for segment in segments)
        and all(segment not in (".", "..") for segment in segments)
    )


def load_manifest(path=PIN_PATH):
    try:
        document = json.loads(
            Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PinError("cannot read pinned JSON manifest: %s" % exc) from exc
    if not isinstance(document, dict) or set(document) != {
        "schema",
        "observed_utc",
        "source",
        "remotes",
    }:
        raise PinError("manifest root has missing or unknown members")
    if document["schema"] != PIN_SCHEMA:
        raise PinError("manifest schema differs from pinned v1")
    if not isinstance(document["observed_utc"], str) or not re.fullmatch(
        r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
        document["observed_utc"],
    ):
        raise PinError("manifest observed_utc must be an explicit UTC second")
    if (
        document["source"]
        != "R&D/research-evidence/repository-refresh-ledger-2026-12-10.md"
    ):
        raise PinError(
            "manifest source ledger is not the reviewed December 10 inventory"
        )
    remotes = document["remotes"]
    if not isinstance(remotes, list) or len(remotes) != 9:
        raise PinError("manifest must pin exactly nine high-priority remotes")
    seen_names = set()
    seen_refs = set()
    for index, pin in enumerate(remotes):
        if not isinstance(pin, dict) or set(pin) != {"name", "url", "ref", "commit"}:
            raise PinError("remote %d has missing or unknown members" % index)
        name, url, ref, commit = (pin["name"], pin["url"], pin["ref"], pin["commit"])
        if not isinstance(name, str) or not NAME_RE.fullmatch(name):
            raise PinError("remote %d has invalid name" % index)
        if not _valid_url(url):
            raise PinError("remote %s has a non-GitHub HTTPS URL" % name)
        if not isinstance(ref, str) or not REF_RE.fullmatch(ref) or ".." in ref:
            raise PinError("remote %s has an unsafe or ambiguous ref" % name)
        if not isinstance(commit, str) or not SHA_RE.fullmatch(commit):
            raise PinError("remote %s has no exact 40-digit lowercase commit" % name)
        if name in seen_names or (url, ref) in seen_refs:
            raise PinError("remote %s repeats a name or URL/ref" % name)
        seen_names.add(name)
        seen_refs.add((url, ref))
    return document


def probe(pin, timeout=30):
    """Read exactly one remote ref; distinguish transport failure from drift."""
    # Never inherit GIT_CONFIG_COUNT/PARAMETERS, URL rewrites, TLS bypasses,
    # credential helpers, Git repository selectors, or proxy/CA overrides.
    # A fresh /tmp cwd is outside both this checkout and any caller-supplied
    # TMPDIR, so no repository-local config participates in ls-remote.
    environment = {
        "PATH": os.environ.get("PATH", os.defpath),
        "LC_ALL": "C",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_COUNT": "0",
        "GIT_ALLOW_PROTOCOL": "https",
        "GIT_SSL_NO_VERIFY": "false",
    }
    command = [
        "git",
        "-c",
        "http.sslVerify=true",
        "-c",
        "credential.helper=",
        "ls-remote",
        "--exit-code",
        pin["url"],
        pin["ref"],
    ]
    entry = {
        "name": pin["name"],
        "url": pin["url"],
        "ref": pin["ref"],
        "pinned_commit": pin["commit"],
    }
    try:
        with tempfile.TemporaryDirectory(
            prefix="xray-upstream-",
            dir="/tmp",  # nosec B108
        ) as scratch:
            environment["XDG_CONFIG_HOME"] = scratch
            environment["GIT_CEILING_DIRECTORIES"] = scratch
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout,
                env=environment,
                cwd=scratch,
            )
    except subprocess.TimeoutExpired:
        return {**entry, "status": "remote_error", "reason": "timeout"}
    except OSError as exc:
        return {
            **entry,
            "status": "remote_error",
            "reason": "git invocation failed: %s" % type(exc).__name__,
        }
    if result.returncode:
        return {
            **entry,
            "status": "remote_error",
            "reason": "ls-remote exited %d: %s"
            % (result.returncode, result.stderr.strip()[:300] or "no diagnostic"),
        }
    lines = result.stdout.splitlines()
    if len(lines) != 1:
        return {
            **entry,
            "status": "remote_error",
            "reason": "expected exactly one ls-remote line; got %d" % len(lines),
        }
    fields = lines[0].split("\t")
    if len(fields) != 2 or not SHA_RE.fullmatch(fields[0]) or fields[1] != pin["ref"]:
        return {
            **entry,
            "status": "remote_error",
            "reason": "ls-remote returned a malformed or different ref",
        }
    observed = fields[0]
    return {
        **entry,
        "observed_commit": observed,
        "status": "current" if observed == pin["commit"] else "changed",
    }


def check(manifest, timeout=30):
    results = [probe(pin, timeout=timeout) for pin in manifest["remotes"]]
    counts = Counter(item["status"] for item in results)
    if counts["remote_error"]:
        decision, exit_code = "REMOTE_ERROR", 2
    elif counts["changed"]:
        decision, exit_code = "REVIEW_REQUIRED", 1
    else:
        decision, exit_code = "NO_CHANGE", 0
    return {
        "schema": RESULT_SCHEMA,
        "pin_observed_utc": manifest["observed_utc"],
        "source": manifest["source"],
        "decision": decision,
        "summary": {
            status: counts[status] for status in ("current", "changed", "remote_error")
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
    parser.add_argument("--manifest", type=Path, default=PIN_PATH)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= 120:
        parser.error("--timeout must be between 1 and 120 seconds")
    try:
        manifest = load_manifest(args.manifest)
    except PinError as exc:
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
    report, status = check(manifest, timeout=args.timeout)
    print(json.dumps(report, sort_keys=True, indent=2))
    return status


if __name__ == "__main__":
    sys.exit(main())
