#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compile/replay XRAY glitch and DSOV qualification artifacts offline."""

import argparse
import importlib.util
import json
import os
import stat
import sys
import tempfile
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
CIMP = load_module("xray_cimp_trough", "xray_cimp_trough.py")
PICO_TIMING = load_module("xray_pico_timing_review", "xray_pico_timing_review.py")
MAX_INPUT_BYTES = 64 * 1024 * 1024


def read_input(path):
    descriptor = os.open(
        os.fspath(path),
        os.O_RDONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0),
    )
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_INPUT_BYTES:
            raise BENCH.GlitchBenchError("input must be a bounded regular file")
        chunks = []
        total = 0
        while True:
            chunk = os.read(
                descriptor, min(1024 * 1024, MAX_INPUT_BYTES - total + 1)
            )
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > MAX_INPUT_BYTES:
                raise BENCH.GlitchBenchError("input grew past the size limit")
        after = os.fstat(descriptor)
        before_identity = (
            before.st_dev, before.st_ino, before.st_mode, before.st_size,
            before.st_mtime_ns, before.st_ctime_ns,
        )
        after_identity = (
            after.st_dev, after.st_ino, after.st_mode, after.st_size,
            after.st_mtime_ns, after.st_ctime_ns,
        )
        if before_identity != after_identity:
            raise BENCH.GlitchBenchError("input changed while read")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def write_output(path, data):
    if path == "-":
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        return
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=destination.name + ".", suffix=".tmp", dir=str(destination.parent)
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        os.link(temporary, destination, follow_symlinks=False)
        os.unlink(temporary)
        directory_fd = os.open(
            destination.parent,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0),
        )
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def emit_json(value, path):
    text = json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
    write_output(path, text.encode("utf-8"))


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


def command_cimp_catalog(args):
    emit_json({"strategies": CIMP.strategy_catalog(),
               "vrm_mapping": CIMP.vrm_mapping_catalog()}, args.output)
    return 0


def command_cimp_replay(args):
    value = BENCH.strict_json_loads(read_input(args.input))
    emit_json(CIMP.replay(value), args.output)
    return 0


def command_pico_timing_review(args):
    emit_json(PICO_TIMING.review_pico_timing(
        pulses=args.pulses,
        t_dip_us=args.t_dip_us,
        delay_us=args.delay_us,
        pw_us=args.pw_us,
        v_dip_mv=args.v_dip_mv,
        gap_us=args.gap_us,
        v_restore_mv=args.v_restore_mv,
    ), args.output)
    return 0


def command_inspect(args):
    campaign = BENCH.parse_campaign(read_input(args.campaign))
    result = campaign_summary(campaign)
    result["compiled_point_count"] = len(BENCH.compile_points(campaign))
    emit_json(result, args.output)
    return 0


def command_plan(args):
    campaign = BENCH.parse_campaign(read_input(args.campaign))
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
    campaign = BENCH.parse_campaign(read_input(args.campaign))
    samples = BENCH.parse_jsonl_samples(read_input(args.samples))
    result = BENCH.simulate_campaign(campaign, samples)
    emit_json(result, args.output)
    if args.telemetry is not None:
        lines = "".join(
            json.dumps(event, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n"
            for event in result["telemetry"]
        )
        write_output(args.telemetry, lines.encode("utf-8"))
    return 0


def command_dsov_simulate(args):
    campaign = BENCH.parse_campaign(read_input(args.campaign))
    emit_json(BENCH.build_dsov_simulation(campaign, args.fault), args.output)
    return 0


def command_dsov_evaluate(args):
    campaign = BENCH.parse_campaign(read_input(args.campaign))
    artifact = read_input(args.qualification)
    emit_json(BENCH.evaluate_dsov_qualification(artifact, campaign), args.output)
    return 0


def load_adapter_pair(campaign_path, profile_path):
    campaign = BENCH.parse_campaign(read_input(campaign_path))
    profile = ADAPTERS.parse_profile(read_input(profile_path), campaign)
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
    transcript = read_input(args.transcript)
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
    raw = read_input(args.input)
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
            "also evaluates DSOV/pre-SW-IFF evidence and has no execute, pulse, "
            "firmware, or hardware transport command."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    schema = subparsers.add_parser("schema")
    schema.add_argument("--output", default="-")
    schema.set_defaults(handler=command_schema)
    cimp_catalog = subparsers.add_parser(
        "cimp-catalog", help="show pinned CiMP strategies and documented VRM roles"
    )
    cimp_catalog.add_argument("--output", default="-")
    cimp_catalog.set_defaults(handler=command_cimp_catalog)
    cimp_replay = subparsers.add_parser(
        "cimp-trough-replay", help="bounded offline replay of pinned trough/turbo planners"
    )
    cimp_replay.add_argument("input")
    cimp_replay.add_argument("--output", default="-")
    cimp_replay.set_defaults(handler=command_cimp_replay)
    pico_timing = subparsers.add_parser(
        "pico-timing-review",
        help="offline nominal Pico VOUT timing and VID review; no hardware command",
    )
    pico_timing.add_argument("--pulses", type=int, required=True)
    pico_timing.add_argument("--t-dip-us", type=int, required=True)
    pico_timing.add_argument("--delay-us", type=int, required=True)
    pico_timing.add_argument("--pw-us", type=int, required=True)
    pico_timing.add_argument("--v-dip-mv", type=int, required=True)
    pico_timing.add_argument("--gap-us", type=int)
    pico_timing.add_argument("--v-restore-mv", type=int)
    pico_timing.add_argument("--output", default="-")
    pico_timing.set_defaults(handler=command_pico_timing_review)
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
    dsov_simulate = subparsers.add_parser(
        "dsov-simulate",
        help="build deterministic offline DSOV/SW-IFF qualification evidence",
    )
    dsov_simulate.add_argument("campaign")
    dsov_simulate.add_argument(
        "--fault", choices=BENCH.DSOV_SIMULATION_FAULTS, default="none"
    )
    dsov_simulate.add_argument("--output", default="-")
    dsov_simulate.set_defaults(handler=command_dsov_simulate)
    dsov_evaluate = subparsers.add_parser(
        "dsov-evaluate",
        help="validate a retained DSOV qualification artifact without hardware access",
    )
    dsov_evaluate.add_argument("campaign")
    dsov_evaluate.add_argument("qualification")
    dsov_evaluate.add_argument("--output", default="-")
    dsov_evaluate.set_defaults(handler=command_dsov_evaluate)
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
