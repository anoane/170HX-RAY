#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compile/replay sealed XRAY glitch artifacts without hardware access."""

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(name, filename):
    path = ROOT / filename
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {filename}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


BENCH = load_module("xray_glitch_bench", "xray_glitch_bench.py")
ADAPTERS = load_module("xray_glitch_adapters", "xray_glitch_adapters.py")


def emit_json(value, path):
    text = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if path == "-":
        sys.stdout.write(text)
    else:
        Path(path).write_text(text, encoding="utf-8")


def campaign_summary(campaign):
    return {
        "schema": "170hx-xray-glitch-campaign-inspection-v1",
        "campaign_id": campaign.campaign_id,
        "campaign_sha256": campaign.sha256,
        "adapter_type": campaign.adapter_type,
        "strategy": campaign.strategy,
        "maximum_attempts": campaign.maximum_attempts,
        "bindings": dict(campaign.bindings),
        "execution": {
            "mode": campaign.document["execution"]["mode"],
            "hardware_transport_present": False,
            "pulses_issued": 0,
            "writes_performed": 0,
        },
        "successful_glitch": None,
        "eligible_to_burn": False,
        "eligibility_reason": (
            "inspection cannot establish electrical qualification, approvals, "
            "exact-current kernel ownership, or OTP policy"
        ),
    }


def command_schema(args):
    emit_json(BENCH.schema_document(), args.output)
    return 0


def command_inspect(args):
    campaign = BENCH.parse_campaign(Path(args.campaign).read_bytes())
    result = campaign_summary(campaign)
    result["compiled_point_count"] = len(BENCH.compile_points(campaign))
    emit_json(result, args.output)
    return 0


def command_plan(args):
    campaign = BENCH.parse_campaign(Path(args.campaign).read_bytes())
    points = BENCH.compile_points(campaign)
    result = campaign_summary(campaign)
    result.update(
        {
            "schema": "170hx-xray-glitch-campaign-points-v1",
            "points": [
                {"attempt": index, "parameters": parameters}
                for index, parameters in enumerate(points, 1)
            ],
            "point_count": len(points),
        }
    )
    emit_json(result, args.output)
    return 0


def command_simulate(args):
    campaign = BENCH.parse_campaign(Path(args.campaign).read_bytes())
    samples = BENCH.parse_jsonl_samples(Path(args.samples).read_bytes())
    result = BENCH.simulate_campaign(campaign, samples)
    emit_json(result, args.output)
    if args.telemetry is not None:
        lines = "".join(
            json.dumps(event, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n"
            for event in result["telemetry"]
        )
        Path(args.telemetry).write_text(lines, encoding="utf-8")
    return 0


def load_adapter_pair(campaign_path, profile_path):
    campaign = BENCH.parse_campaign(Path(campaign_path).read_bytes())
    profile = ADAPTERS.parse_profile(Path(profile_path).read_bytes(), campaign)
    return campaign, profile


def command_adapter_schema(args):
    emit_json(ADAPTERS.schema_document(), args.output)
    return 0


def command_adapter_inspect(args):
    campaign, profile = load_adapter_pair(args.campaign, args.profile)
    emit_json(ADAPTERS.profile_summary(profile, campaign), args.output)
    return 0


def command_adapter_compile(args):
    campaign, profile = load_adapter_pair(args.campaign, args.profile)
    emit_json(ADAPTERS.compile_frames(campaign, profile), args.output)
    return 0


def command_adapter_replay(args):
    campaign, profile = load_adapter_pair(args.campaign, args.profile)
    transcript = Path(args.transcript).read_bytes()
    emit_json(
        ADAPTERS.verify_transcript(transcript, campaign, profile),
        args.output,
    )
    return 0


def command_adapter_loopback(args):
    campaign, profile = load_adapter_pair(args.campaign, args.profile)
    outcomes = args.outcome if args.outcome else ["ordinary"]
    emit_json(
        ADAPTERS.loopback_transcript(campaign, profile, outcomes),
        args.output,
    )
    return 0


def command_parse_native(args):
    raw = Path(args.input).read_bytes()
    parsers = {
        "portz3r0": ADAPTERS.parse_portz3r0_observation,
        "rp2040-wire3": ADAPTERS.parse_rp2040_wire3_reply,
        "esp32-0.5.11": ADAPTERS.parse_esp32_ga100vfi_observation,
    }
    emit_json(parsers[args.format](raw), args.output)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Hardware-inert XRAY glitch compiler/replay verifier. This program "
            "has no execute, pulse, firmware, or hardware transport command."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    schema = subparsers.add_parser("schema")
    schema.add_argument("--output", default="-")
    schema.set_defaults(handler=command_schema)
    inspect = subparsers.add_parser("inspect")
    inspect.add_argument("campaign")
    inspect.add_argument("--output", default="-")
    inspect.set_defaults(handler=command_inspect)
    plan = subparsers.add_parser("plan")
    plan.add_argument("campaign")
    plan.add_argument("--output", default="-")
    plan.set_defaults(handler=command_plan)
    simulate = subparsers.add_parser("simulate")
    simulate.add_argument("campaign")
    simulate.add_argument("--samples", required=True)
    simulate.add_argument("--telemetry", default=None)
    simulate.add_argument("--output", default="-")
    simulate.set_defaults(handler=command_simulate)
    adapter_schema = subparsers.add_parser("adapter-schema")
    adapter_schema.add_argument("--output", default="-")
    adapter_schema.set_defaults(handler=command_adapter_schema)
    adapter_inspect = subparsers.add_parser("adapter-inspect")
    adapter_inspect.add_argument("campaign")
    adapter_inspect.add_argument("profile")
    adapter_inspect.add_argument("--output", default="-")
    adapter_inspect.set_defaults(handler=command_adapter_inspect)
    adapter_compile = subparsers.add_parser("adapter-compile")
    adapter_compile.add_argument("campaign")
    adapter_compile.add_argument("profile")
    adapter_compile.add_argument("--output", default="-")
    adapter_compile.set_defaults(handler=command_adapter_compile)
    adapter_replay = subparsers.add_parser("adapter-replay")
    adapter_replay.add_argument("campaign")
    adapter_replay.add_argument("profile")
    adapter_replay.add_argument("transcript")
    adapter_replay.add_argument("--output", default="-")
    adapter_replay.set_defaults(handler=command_adapter_replay)
    adapter_loopback = subparsers.add_parser("adapter-loopback")
    adapter_loopback.add_argument("campaign")
    adapter_loopback.add_argument("profile")
    adapter_loopback.add_argument(
        "--outcome",
        action="append",
        choices=BENCH.ALL_OUTCOMES,
        help="repeat to construct an inert deterministic response sequence",
    )
    adapter_loopback.add_argument("--output", default="-")
    adapter_loopback.set_defaults(handler=command_adapter_loopback)
    parse_native = subparsers.add_parser("parse-native")
    parse_native.add_argument(
        "--format",
        required=True,
        choices=("portz3r0", "rp2040-wire3", "esp32-0.5.11"),
    )
    parse_native.add_argument("input")
    parse_native.add_argument("--output", default="-")
    parse_native.set_defaults(handler=command_parse_native)
    return parser


def main(argv=None):
    try:
        args = build_parser().parse_args(argv)
        return args.handler(args)
    except (
        BENCH.GlitchBenchError,
        ADAPTERS.GlitchAdapterError,
        OSError,
        ValueError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
