#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Evaluate strict XRAY feature-stage evidence without device access."""

import argparse
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_feature_stages as stages  # noqa: E402


BUNDLE_SCHEMA = "170hx-xray-feature-evidence-bundle-v1"


def _duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise stages.EvidenceStageError("duplicate JSON key %r" % key)
        result[key] = value
    return result


def _reject(value):
    raise stages.EvidenceStageError("non-integer JSON number %s is forbidden" % value)


def load_json(path):
    data = sys.stdin.buffer.read() if path == "-" else Path(path).read_bytes()
    try:
        text = data.decode("utf-8", errors="strict")
        return json.loads(
            text,
            object_pairs_hook=_duplicates,
            parse_float=_reject,
            parse_constant=_reject,
        )
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise stages.EvidenceStageError("invalid evidence JSON: %s" % exc) from exc


def emit(value, path):
    data = json.dumps(
        value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False
    ) + "\n"
    if path == "-":
        sys.stdout.write(data)
    else:
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(data, encoding="ascii")


def exact_keys(value, required, label):
    if not isinstance(value, dict) or set(value) != set(required):
        raise stages.EvidenceStageError("%s has an invalid key set" % label)


def record_from_json(value, index):
    required = (
        "feature", "stage", "source", "reason", "confidence", "observed_at",
        "coordinate_status", "claims", "disposition", "artifact_sha256",
        "scope", "supersedes",
    )
    exact_keys(value, required, "records[%d]" % index)
    if not isinstance(value["supersedes"], list):
        raise stages.EvidenceStageError("records[%d].supersedes must be a list" % index)
    return stages.EvidenceRecord(
        feature=value["feature"],
        stage=value["stage"],
        source=value["source"],
        reason=value["reason"],
        confidence=value["confidence"],
        observed_at=value["observed_at"],
        coordinate_status=value["coordinate_status"],
        claims=value["claims"],
        disposition=value["disposition"],
        artifact_sha256=value["artifact_sha256"],
        scope=value["scope"],
        supersedes=tuple(value["supersedes"]),
    )


def route_from_json(value, index):
    exact_keys(value, ("route_id", "description", "requirements"), "routes[%d]" % index)
    if not isinstance(value["requirements"], list):
        raise stages.EvidenceStageError("route requirements must be a list")
    requirements = []
    for req_index, requirement in enumerate(value["requirements"]):
        exact_keys(
            requirement, ("feature", "minimum_stage", "optional"),
            "routes[%d].requirements[%d]" % (index, req_index),
        )
        requirements.append(stages.RouteRequirement(
            requirement["feature"], requirement["minimum_stage"],
            requirement["optional"],
        ))
    return stages.RouteDefinition(
        route_id=value["route_id"],
        description=value["description"],
        requirements=tuple(requirements),
    )


def evaluate_bundle(value):
    exact_keys(value, ("schema", "records", "routes"), "bundle")
    if value["schema"] != BUNDLE_SCHEMA:
        raise stages.EvidenceStageError("unsupported evidence bundle schema")
    if not isinstance(value["records"], list) or not isinstance(value["routes"], list):
        raise stages.EvidenceStageError("records and routes must be lists")
    states: dict[str, stages.FeatureState] = {}
    for index, raw in enumerate(value["records"]):
        record = record_from_json(raw, index)
        state = states.setdefault(record.feature, stages.FeatureState(record.feature))
        states[record.feature] = state.with_evidence(record)
    routes = [route_from_json(raw, index) for index, raw in enumerate(value["routes"])]
    return {
        "schema": "170hx-xray-feature-evidence-evaluation-v1",
        "features": {name: state.as_dict() for name, state in sorted(states.items())},
        "routes": [stages.aggregate_route(route, states) for route in routes],
        "authority": {
            "planning_authority": False,
            "execution_authority": False,
            "device_access_performed": False,
        },
    }


def parser():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="command", required=True)
    catalog = commands.add_parser("catalog", help="emit the feature/stage contract")
    catalog.add_argument("--output", default="-")
    evaluate = commands.add_parser("evaluate", help="evaluate one strict evidence bundle")
    evaluate.add_argument("input")
    evaluate.add_argument("--output", default="-")
    return ap


def main(argv=None):
    try:
        args = parser().parse_args(argv)
        if args.command == "catalog":
            emit(stages.catalog_schema(), args.output)
        else:
            emit(evaluate_bundle(load_json(args.input)), args.output)
        return 0
    except (OSError, stages.EvidenceStageError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
