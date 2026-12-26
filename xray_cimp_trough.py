# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded offline replay of pinned CiMP adaptive and rail-trough strategies.

The vendored MIT planners contain no hardware transport. Their numerical
profiles describe the pinned upstream bench, not electrically qualified
defaults for another board. This API never restores caller-provided internal
planner state: it deterministically replays a bounded observation sequence.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import re
from collections.abc import Mapping
from pathlib import Path
import random
import sys
from typing import Any


def _load_vendor() -> tuple[Any, Any]:
    root = Path(__file__).resolve().parent / "third_party" / "cimp_hunter_5ae5a44"
    name = "_xray_cimp_hunter_5ae5a44"
    spec = importlib.util.spec_from_file_location(
        name, root / "__init__.py", submodule_search_locations=[str(root)]
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("bundled pure CiMP package is unavailable")
    package = importlib.util.module_from_spec(spec)
    sys.modules[name] = package
    spec.loader.exec_module(package)
    return (importlib.import_module(name + ".adaptive_sampler"),
            importlib.import_module(name + ".trough_hunter"))


sampler, trough = _load_vendor()

SOURCE_COMMIT = "5ae5a44484dd4b721f9660a2c71a3113aabe2a2a"
SOURCE_URL = "https://github.com/darkmaniac7/cmp170hx-8gb-vfi-tools/blob/" + SOURCE_COMMIT
SCHEMA = "170hx-xray-cimp-strategy-replay-v1"
MAX_OBSERVATIONS = 512
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_OUTCOMES = frozenset((
    "under", "crc_fail", "warm", "hit", "over", "lost", "poisoned",
    "goldilocks", "partial", "sent0", "stall_01", "stall_warm", "poison",
))
_STOPS = frozenset(("goldilocks", "partial", "lost", "poisoned", "poison", "over"))


class CimpStrategyError(ValueError):
    """The retained replay input is invalid or exceeds a bounded budget."""


def _integer(value: Any, label: str, lo: int, hi: int) -> int:
    if type(value) is not int or not lo <= value <= hi:
        raise CimpStrategyError("%s must be an integer in %d..%d" % (label, lo, hi))
    return value


def _boolean(value: Any, label: str) -> bool:
    if type(value) is not bool:
        raise CimpStrategyError(label + " must be boolean")
    return value


def _object(value: Any, label: str, keys: set[str]) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or set(value) != keys:
        raise CimpStrategyError(label + " has missing or unknown fields")
    return value


def verify_vendor() -> dict[str, str]:
    """Bind replay to the retained, locally adapted pure upstream modules."""
    root = Path(__file__).resolve().parent / "third_party" / "cimp_hunter_5ae5a44"
    ledger = json.loads((root / "SOURCE.json").read_text(encoding="utf-8"))
    if ledger.get("commit") != SOURCE_COMMIT:
        raise CimpStrategyError("vendored strategy source identity mismatch")
    result: dict[str, str] = {}
    for name in ("adaptive_sampler.py", "trough_hunter.py"):
        digest = hashlib.sha256((root / name).read_bytes()).hexdigest()
        if digest != ledger["files"][name]["bundled_sha256"]:
            raise CimpStrategyError("vendored strategy bytes changed: " + name)
        result[name] = digest
    return result


def strategy_catalog() -> dict[str, Any]:
    """Expose exact source policy and its evidence limits without hardware."""
    return {
        "schema": "170hx-xray-cimp-strategy-catalog-v1",
        "source_commit": SOURCE_COMMIT,
        "source_url": SOURCE_URL + "/tools/hunter/trough_hunter.py",
        "source_semantics_confidence_percent": 100,
        "physical_population_qualification": "not established",
        "known_source_defects": [
            "fast3d may propose delay=420 us beyond native bench BOUNDS 400 us; replay refuses it",
            "native telemetry calls some stalled holds gold while hunter correctly treats all stalled holds as partial",
        ],
        "modes": ["trough", "turbo", "fast3d", "slow", "overlap"],
        "vid_step_microvolts": 6250,
        "slow_untraced_vids_mv": list(trough.SLOW_UNTRACED_VIDS),
        "slow_edge_tds_us": list(trough.SLOW_EDGE_TDS),
        "overlap_pass_shot_cap": trough.OVERLAP_PASS_SHOT_CAP,
        "overlap_pass_hot_cap": trough.OVERLAP_PASS_HOT_CAP,
        "fallback_bands": [
            {"name": "slow_short", "pw_us": trough.SLOW_SHORT_PW_US,
             "td_us": trough.SLOW_SHORT_TD_US, "restore_mv": trough.SLOW_SHORT_VR_MV,
             "delay_us": trough.SLOW_SHORT_DELAY_US},
            {"name": "slow_mid", "pw_us": trough.SLOW_MID_PW_US,
             "td_us": trough.SLOW_MID_TD_US, "restore_mv": trough.SLOW_MID_VR_MV,
             "delay_us": trough.SLOW_MID_DELAY_US},
        ],
        "changes": [
            "394 mV removed from untraced head; timing order includes odd td values",
            "stall-only cliff requires distinct 375 mV timing probes before escalation",
            "no measured or observed cliff skips overlap and enters fallback",
            "lost is separate from hot; mixed under/lost prunes cold overlap cells",
            "overlap pass yields at 24 cold or 36 hot observations",
            "short and mid nonoverlap fallback bands supplement fast/train regimes",
            "first-shot trace excluded from trough calibration",
        ],
        "live_transport_present": False,
        "eligible_to_burn": False,
    }


def vrm_mapping_catalog() -> dict[str, Any]:
    """Retain documented register roles; unknown vendor bitfields stay unknown."""
    registers = [
        (0xBA, "transient_profile_ba", "vendor profile word; bitfields unconfirmed"),
        (0xB9, "transient_profile_b9", "vendor profile word; bitfields unconfirmed"),
        (0x30, "transient_profile_30", "vendor profile word; bitfields unconfirmed"),
        (0x31, "transient_profile_31", "vendor profile word; bitfields unconfirmed"),
        (0x32, "transient_profile_32", "vendor profile word; bitfields unconfirmed"),
        (0x45, "transient_profile_45", "vendor profile word; bitfields unconfirmed"),
    ]
    return {
        "schema": "170hx-xray-mp2888b-mapping-review-v1",
        "source_commit": SOURCE_COMMIT,
        "i2c_address": "0x25",
        "new_profile_bitfields_since_dec20": [],
        "profile_words": [
            {"register": "0x%02x" % reg, "width_bytes": 2, "name": name,
             "interpretation": meaning, "capture_restore_role_confidence_percent": 100,
             "bitfield_semantics_confidence_percent": 0,
             "source": SOURCE_URL + "/firmware/0001-firmware-restore-the-card-s-own-VRM-profile-after-th.patch"}
            for reg, name, meaning in registers
        ],
        "handback": {
            "register": "0xe1", "gpu_control": "0xc2ea", "pmbus_control": "0xc2fa",
            "confidence_percent": 95,
            "reason": "multiple unchanged firmware and host paths agree; no per-board electrical requalification",
            "source": SOURCE_URL + "/tools/runner/park.py",
        },
        "voltage_encoding": {
            "step_microvolts": 6250, "confidence_percent": 95,
            "reason": "unchanged CiMP and Pico VID conversion; not a calibration of measured NVVDD",
            "source": SOURCE_URL + "/tools/hunter/trough_hunter.py#L16",
        },
        "warning": "Save and restore each card's own six words; stock tables are not universal.",
    }


def classify_hold_line(line: str) -> str:
    """Conservative native-log classification: labels alone cannot prove a hold."""
    if len(line) > 16384:
        raise CimpStrategyError("hold line exceeds byte budget")
    lower = line.lower()
    if "mistimed" in lower:
        return "unqualified"
    if "held" not in lower and "hold seen" not in lower:
        return "unqualified"
    # CiMP goldilocks_hunt.py classifies every stalled hold as partial, even
    # when its separate telemetry exporter calls CRC55/full-PLM a gold hold.
    if "stall dsov0 held" in lower:
        return "partial_hold"
    crc = re.search(r"\bcrc=0x([0-9a-f]{1,8})\b", lower)
    plm = re.search(r"\b(?:plm|priv)=0x([0-9a-f]{1,8})\b", lower)
    if crc and plm:
        return "goldilocks_candidate" if (
            int(crc.group(1), 16) == 0x55 and int(plm.group(1), 16) == 0xFFFFFFFF
        ) else "partial_hold"
    if "[partial]" in lower or "partial held" in lower:
        return "partial_hold"
    return "unqualified"


def replay(value: Any) -> dict[str, Any]:
    """Replay source algorithms deterministically; return no hardware command."""
    doc = _object(value, "replay", {
        "schema", "mode", "min_v_mv", "max_v_mv", "allow_overlap", "has_trace",
        "seed", "bindings", "observations",
    })
    if doc["schema"] != SCHEMA or doc["mode"] not in ("trough", "turbo", "fast3d", "slow", "overlap"):
        raise CimpStrategyError("unknown replay schema or mode")
    lo = _integer(doc["min_v_mv"], "min_v_mv", 300, 450)
    hi = _integer(doc["max_v_mv"], "max_v_mv", lo, 450)
    overlap = _boolean(doc["allow_overlap"], "allow_overlap")
    trace = _boolean(doc["has_trace"], "has_trace")
    seed = _integer(doc["seed"], "seed", 0, 0xFFFFFFFF)
    binding = _object(doc["bindings"], "bindings", {
        "board_profile_sha256", "vrm_profile_sha256", "firmware_sha256",
    })
    for item in binding.values():
        if not isinstance(item, str) or _HEX.fullmatch(item) is None or item == "0" * 64:
            raise CimpStrategyError("bindings must be nonzero SHA-256 digests")
    observations = doc["observations"]
    if not isinstance(observations, list) or len(observations) > MAX_OBSERVATIONS:
        raise CimpStrategyError("observations must be a list of at most 512 entries")
    vendor_hashes = verify_vendor()
    if doc["mode"] == "trough":
        planner: Any = trough.TroughPlanner(
            min_v=lo, max_v=hi, allow_overlap=overlap, has_trace=trace,
            rng=random.Random(seed),
        )
    else:
        planner = sampler.TurboPlanner(
            mode=doc["mode"], min_v=lo, max_v=hi, allow_overlap=overlap, rng=random.Random(seed),
        )
    events: list[dict[str, Any]] = []
    stop: str | None = None
    for index, raw in enumerate(observations):
        obs = _object(raw, "observation", {
            "outcome", "crc", "gfw", "is_first", "sent0", "latched", "trace_summary",
        })
        outcome = obs["outcome"]
        if not isinstance(outcome, str) or outcome not in _OUTCOMES:
            raise CimpStrategyError("unknown observation outcome")
        crc = obs["crc"]
        gfw = obs["gfw"]
        if crc is not None:
            _integer(crc, "crc", 0, 255)
        if gfw is not None:
            _integer(gfw, "gfw", 0, 0xFFFFFFFF)
        first = _boolean(obs["is_first"], "is_first")
        sent0 = _boolean(obs["sent0"], "sent0")
        latched = _boolean(obs["latched"], "latched")
        summary = obs["trace_summary"]
        if summary is not None:
            summary = dict(_object(summary, "trace_summary", {"n", "base_mv", "trough_mv"}))
            _integer(summary["n"], "trace n", 0, 1000000)
            _integer(summary["base_mv"], "trace baseline", 0, 2000)
            _integer(summary["trough_mv"], "trace trough", 0, 2000)
        shot = planner.next_shot()
        errors = sampler.validate_regime_shot(shot, min_v=lo, max_v=hi)
        if errors:
            raise CimpStrategyError("source produced out-of-bound shot: " + "; ".join(errors))
        planner.record(shot, outcome, crc_byte=crc, gfw=gfw, is_first=first,
                       sent0=sent0, latched=latched, trace_summary=summary)
        events.append({"index": index, "proposal": shot.to_dict(), "outcome": outcome,
                       "summary_after": planner.summary()})
        if outcome in _STOPS or latched:
            stop = "controller_latched" if latched else outcome
            if index != len(observations) - 1:
                raise CimpStrategyError("observations continue after terminal state")
    candidate = None
    if stop is None:
        shot = planner.next_shot()
        errors = sampler.validate_regime_shot(shot, min_v=lo, max_v=hi)
        if errors:
            raise CimpStrategyError("source produced out-of-bound shot: " + "; ".join(errors))
        candidate = shot.to_dict()
    return {
        "schema": "170hx-xray-cimp-strategy-replay-result-v1",
        "source_commit": SOURCE_COMMIT, "vendor_sha256": vendor_hashes,
        "bindings": dict(binding), "mode": doc["mode"], "seed": seed,
        "events": events, "next_offline_candidate": candidate, "stop_reason": stop,
        "state": planner.to_dict(), "strategy_catalog": strategy_catalog(),
        "authority": {"hardware_transport_present": False, "writes_performed": 0,
                      "eligible_to_burn": False, "profile_electrically_qualified": False},
    }
