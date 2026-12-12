# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline byte-semantic check for one retained volatile SW-IFF A/B package.

All input comes from caller-supplied regular files.  This module has no device,
driver, controller, transport, or writer.  It checks a normalized evidence
profile and recompiles the existing typed SW-IFF sandbox after the experiment.
It cannot establish that the submitted observations came from a GPU.
"""

from __future__ import annotations

import datetime
import hashlib
import os
import re
import stat
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any, NoReturn

import xray_crypto as crypto
import xray_physical_evidence as physical
import xray_storage_planes as storage
import xray_sw_iff_sandbox as sandbox

REPORT_SCHEMA = "170hx-xray-swiff-ab-semantic-report-v1"
CAPTURE_SCHEMA = "170hx-xray-swiff-ab-capture-v1"
OBSERVATION_SCHEMA = "170hx-xray-swiff-ab-observation-v1"
INTENT_SCHEMA = "170hx-xray-swiff-ab-hypothesis-v1"
COMMAND_SCHEMA = "170hx-xray-swiff-ab-command-transcript-v1"
EVENT_SCHEMA = "170hx-xray-swiff-ab-command-event-v1"
MAX_ROLE_BYTES = 4 * 1024 * 1024
WORD_RE = re.compile(r"^0x[0-9a-f]{8}$")
HEX_RE = re.compile(r"^(?:[0-9a-f]{2})*$")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@+-]{0,127}$")
READ_ROLES = (
    "normal-main-rir-pass-1",
    "normal-main-rir-pass-2",
    "held-main-rir-pass-1",
    "held-main-rir-pass-2",
    "post-cold-main-rir-pass-1",
    "post-cold-main-rir-pass-2",
)
OBS_ROLES = (
    "swiff-saved-image",
    "swiff-applied-readback",
    "post-transition-readback",
    "swiff-restored-readback",
)


class SWIFFABError(ValueError):
    """Malformed or inconsistent offline SW-IFF A/B evidence."""


def _fail(message: str) -> NoReturn:
    raise SWIFFABError(message)


def _require(condition: bool, message: str) -> None:
    if not condition:
        _fail(message)


def _object(value: Any, label: str, keys: Sequence[str]) -> Mapping[str, Any]:
    _require(isinstance(value, dict), f"{label} must be an object")
    missing = sorted(set(keys) - set(value))
    extra = sorted(set(value) - set(keys))
    _require(
        not (missing or extra), f"{label} keys differ: missing={missing} extra={extra}"
    )
    return value


def _id(value: Any, label: str) -> str:
    _require(
        isinstance(value, str) and ID_RE.fullmatch(value) is not None,
        f"{label} must be a bounded identifier",
    )
    return value


def _digest(value: Any, label: str) -> str:
    _require(
        isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
        f"{label} must be lowercase SHA-256",
    )
    _require(value != "0" * 64, f"{label} cannot be the all-zero placeholder")
    return value


def _time(value: Any, label: str) -> datetime.datetime:
    _require(
        isinstance(value, str) and value.endswith("+00:00"),
        f"{label} needs canonical UTC",
    )
    try:
        parsed = datetime.datetime.fromisoformat(value)
    except ValueError as exc:
        raise SWIFFABError(f"{label} is invalid ISO-8601") from exc
    _require(
        parsed.utcoffset() == datetime.timedelta(0) and parsed.isoformat() == value,
        f"{label} needs canonical UTC",
    )
    return parsed


def _words(value: Any, count: int, label: str) -> tuple[int, ...]:
    _require(
        isinstance(value, list) and len(value) == count,
        f"{label} must contain exactly {count} words",
    )
    parsed = []
    for index, word in enumerate(value):
        _require(
            isinstance(word, str) and WORD_RE.fullmatch(word) is not None,
            f"{label}[{index}] must be canonical u32 text",
        )
        parsed.append(int(word, 16))
    return tuple(parsed)


def _read_relative(root_fd: int, relative: str, expected_size: int) -> bytes:
    """Read one content-addressed regular file through no-follow dirfds."""
    _require(0 < expected_size <= MAX_ROLE_BYTES, "normalized role exceeds byte limit")
    parts = PurePosixPath(relative).parts
    directory_fd = os.dup(root_fd)
    file_fd = -1
    directory_flags = (
        os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0)
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
    )
    file_flags = (
        os.O_RDONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, directory_flags, dir_fd=directory_fd)
            os.close(directory_fd)
            directory_fd = next_fd
        file_fd = os.open(parts[-1], file_flags, dir_fd=directory_fd)
        before = os.fstat(file_fd)
        _require(
            stat.S_ISREG(before.st_mode) and before.st_size == expected_size,
            "normalized role is not the declared bounded regular file",
        )
        chunks = []
        total = 0
        while total < expected_size:
            chunk = os.read(file_fd, min(65536, expected_size - total))
            _require(bool(chunk), "normalized role ended early")
            chunks.append(chunk)
            total += len(chunk)
        _require(not os.read(file_fd, 1), "normalized role grew during read")
        after = os.fstat(file_fd)
        before_identity = (
            before.st_dev,
            before.st_ino,
            before.st_mode,
            before.st_size,
            before.st_mtime_ns,
            before.st_ctime_ns,
        )
        after_identity = (
            after.st_dev,
            after.st_ino,
            after.st_mode,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        )
        _require(
            before_identity == after_identity, "normalized role changed during read"
        )
        return b"".join(chunks)
    finally:
        if file_fd >= 0:
            os.close(file_fd)
        os.close(directory_fd)


def _local_source_sha256(module: Any) -> str:
    """Hash the checked-out source file; this is not runtime code attestation."""
    source = getattr(module, "__file__", None)
    if not isinstance(source, str):
        _fail("loaded local model has no source path")
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    descriptor = os.open(source, flags)
    try:
        before = os.fstat(descriptor)
        _require(
            stat.S_ISREG(before.st_mode) and 0 < before.st_size <= MAX_ROLE_BYTES,
            "local model source is not a bounded regular file",
        )
        chunks = []
        remaining = before.st_size
        while remaining:
            chunk = os.read(descriptor, min(65536, remaining))
            _require(bool(chunk), "local model source ended early")
            chunks.append(chunk)
            remaining -= len(chunk)
        _require(not os.read(descriptor, 1), "local model source grew while read")
        after = os.fstat(descriptor)
        _require(
            (
                before.st_dev,
                before.st_ino,
                before.st_size,
                before.st_mtime_ns,
                before.st_ctime_ns,
            )
            == (
                after.st_dev,
                after.st_ino,
                after.st_size,
                after.st_mtime_ns,
                after.st_ctime_ns,
            ),
            "local model source changed while read",
        )
        return hashlib.sha256(b"".join(chunks)).hexdigest()
    finally:
        os.close(descriptor)


def _load_role(root_fd: int, roles: Mapping[str, Any], role: str, schema: str) -> dict:
    metadata = roles[role]
    raw = _read_relative(root_fd, metadata["path"], metadata["size_bytes"])
    _require(
        hashlib.sha256(raw).hexdigest() == metadata["sha256"],
        f"{role} bytes differ from the evidence manifest",
    )
    try:
        value = crypto.load_canonical_json(raw, schema)
    except crypto.NativePlanError as exc:
        raise SWIFFABError(f"{role}: {exc}") from exc
    _require(isinstance(value, dict), f"{role} must be a JSON object")
    return value


def _common(
    value: Mapping[str, Any],
    role: str,
    manifest: Mapping[str, Any],
    metadata: Mapping[str, Any],
) -> None:
    target = manifest["target"]
    _require(
        value["campaign_id"] == manifest["campaign_id"], f"{role} campaign differs"
    )
    for key in (
        "bdf",
        "pci_vendor",
        "subsystem_vendor",
        "subsystem_device",
        "board_revision",
    ):
        expected_key = "vendor" if key == "pci_vendor" else key
        _require(
            value[key] == target[expected_key],
            f"{role} {key} differs from the evidence manifest",
        )
    _require(
        _digest(value["card_identity_sha256"], role + ".card")
        == target["die_identity_sha256"],
        f"{role} card identity differs",
    )
    _require(
        _digest(value["board_identity_sha256"], role + ".board")
        == target["board_identity_sha256"],
        f"{role} board identity differs",
    )
    _id(value["power_epoch_id"], role + ".power_epoch_id")
    _id(value["device_epoch_id"], role + ".device_epoch_id")
    _require(
        value["observed_at_utc"] == metadata["capture_utc"],
        f"{role} content time differs from manifest",
    )
    _time(value["observed_at_utc"], role + ".observed_at_utc")
    _require(
        value["device_id"] in ("0x20c2", "0x2080"),
        f"{role} device ID is outside this CMP profile",
    )


def _capture(
    value: Mapping[str, Any],
    role: str,
    manifest: Mapping[str, Any],
    metadata: Mapping[str, Any],
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    _object(
        value,
        role,
        (
            "schema",
            "campaign_id",
            "bdf",
            "pci_vendor",
            "subsystem_vendor",
            "subsystem_device",
            "board_revision",
            "card_identity_sha256",
            "board_identity_sha256",
            "power_epoch_id",
            "device_epoch_id",
            "device_id",
            "observed_at_utc",
            "physical_main_words",
            "physical_rir_words",
        ),
    )
    _common(value, role, manifest, metadata)
    return (
        _words(value["physical_main_words"], storage.MAIN_ROWS, role + ".MAIN"),
        _words(value["physical_rir_words"], storage.RIR_ROWS, role + ".RIR"),
    )


def _observation(
    value: Mapping[str, Any],
    role: str,
    manifest: Mapping[str, Any],
    metadata: Mapping[str, Any],
    physical_words: tuple,
) -> None:
    _object(
        value,
        role,
        (
            "schema",
            "campaign_id",
            "bdf",
            "pci_vendor",
            "subsystem_vendor",
            "subsystem_device",
            "board_revision",
            "card_identity_sha256",
            "board_identity_sha256",
            "power_epoch_id",
            "device_epoch_id",
            "device_id",
            "observed_at_utc",
            "bounds",
            "visible_words",
            "snapshot",
            "physical_main_words",
            "physical_rir_words",
        ),
    )
    _common(value, role, manifest, metadata)
    _require(value["device_id"] == "0x2080", f"{role} must remain held 0x2080")
    _require(
        (
            _words(value["physical_main_words"], storage.MAIN_ROWS, role + ".MAIN"),
            _words(value["physical_rir_words"], storage.RIR_ROWS, role + ".RIR"),
        )
        == physical_words,
        f"{role} physical MAIN/RIR differ from held baseline",
    )
    _require(isinstance(value["bounds"], dict), f"{role}.bounds must be an object")
    _require(
        isinstance(value["visible_words"], list)
        and isinstance(value["snapshot"], dict),
        f"{role} visible/snapshot shape is invalid",
    )


def _intent(
    value: Mapping[str, Any], manifest: Mapping[str, Any], metadata: Mapping[str, Any]
) -> None:
    _object(
        value,
        "swiff-intent",
        (
            "schema",
            "campaign_id",
            "hypothesis_id",
            "feature_id",
            "target_ids",
            "transition",
            "created_utc",
            "intents",
        ),
    )
    claims = manifest["claims"]
    _require(value["campaign_id"] == manifest["campaign_id"], "intent campaign differs")
    for key in ("hypothesis_id", "feature_id", "transition"):
        _require(value[key] == claims[key], f"intent {key} differs from manifest")
    _require(
        value["target_ids"] == claims["target_ids"],
        "intent target IDs differ from manifest",
    )
    _require(
        value["created_utc"] == metadata["capture_utc"],
        "intent content time differs from manifest",
    )
    _time(value["created_utc"], "intent.created_utc")
    _require(
        isinstance(value["intents"], list) and bool(value["intents"]),
        "intent needs at least one typed write",
    )
    _require(
        all(isinstance(item, dict) for item in value["intents"]),
        "intent entries must be objects",
    )
    ids = []
    targets = []
    for index, item in enumerate(value["intents"]):
        _object(item, f"intents[{index}]", ("kind", "target_id", "value", "intent_id"))
        _require(item["kind"] == "write-dword", "only typed write-dword is modeled")
        _id(item["target_id"], f"intents[{index}].target_id")
        _id(item["intent_id"], f"intents[{index}].intent_id")
        _require(
            isinstance(item["value"], str)
            and WORD_RE.fullmatch(item["value"]) is not None,
            f"intents[{index}].value is not canonical u32",
        )
        ids.append(item["intent_id"])
        targets.append(item["target_id"])
    _require(
        len(ids) == len(set(ids)) and len(targets) == len(set(targets)),
        "intent IDs and target IDs must be unique",
    )
    _require(
        set(targets) == set(value["target_ids"]),
        "typed targets differ from declared target set",
    )


def _event(value: Mapping[str, Any], label: str, manifest: Mapping[str, Any]) -> None:
    _require(isinstance(value, dict), f"{label} must be an object")
    kind = value.get("kind")
    _require(
        kind in ("save", "apply", "transition", "restore"), f"{label} kind is invalid"
    )
    extra = (
        ("post_owner_generation", "post_device_epoch_id", "reacquired_at_utc")
        if kind == "transition"
        else ()
    )
    _object(
        value,
        label,
        (
            "schema",
            "campaign_id",
            "sequence",
            "kind",
            "event_utc",
            "owner_generation",
            "device_epoch_id",
            "status",
            "transport_calls",
            "intents",
            "observation_sha256",
        )
        + extra,
    )
    _require(value["schema"] == EVENT_SCHEMA, f"{label} schema differs")
    _require(
        value["campaign_id"] == manifest["campaign_id"], f"{label} campaign differs"
    )
    _require(
        isinstance(value["sequence"], int)
        and not isinstance(value["sequence"], bool)
        and 0 <= value["sequence"] <= 3,
        f"{label} sequence is invalid",
    )
    _time(value["event_utc"], label + ".event_utc")
    _require(
        isinstance(value["owner_generation"], int)
        and not isinstance(value["owner_generation"], bool)
        and value["owner_generation"] > 0,
        f"{label} owner generation is invalid",
    )
    _id(value["device_epoch_id"], label + ".device_epoch_id")
    if kind == "transition":
        _require(
            isinstance(value["post_owner_generation"], int)
            and not isinstance(value["post_owner_generation"], bool)
            and value["post_owner_generation"] > value["owner_generation"],
            f"{label} post owner generation must advance",
        )
        _require(
            _id(value["post_device_epoch_id"], label + ".post_device_epoch_id")
            != value["device_epoch_id"],
            f"{label} post device epoch must advance",
        )
        _require(
            _time(value["reacquired_at_utc"], label + ".reacquired_at_utc")
            > _time(value["event_utc"], label + ".event_utc"),
            f"{label} reacquisition must follow control completion",
        )
    _require(value["status"] == "ok", f"{label} command status is not ok")
    _digest(value["observation_sha256"], label + ".observation_sha256")
    _require(isinstance(value["intents"], list), f"{label}.intents must be an array")
    calls = value["transport_calls"]
    _require(
        isinstance(calls, list) and bool(calls),
        f"{label} needs raw transport calls",
    )
    call_times = []
    for index, call in enumerate(calls):
        path = f"{label}.transport_calls[{index}]"
        _object(
            call,
            path,
            (
                "transport",
                "direction",
                "endpoint",
                "request_hex",
                "response_hex",
                "event_utc",
                "status",
            ),
        )
        _require(
            call["transport"] in ("mmio", "ioctl", "controller"),
            f"{path} transport is unsupported",
        )
        _require(
            call["direction"] in ("read", "write", "control"),
            f"{path} direction is unsupported",
        )
        _require(
            isinstance(call["endpoint"], str)
            and 0 < len(call["endpoint"]) <= 128
            and all(0x20 <= ord(character) <= 0x7E for character in call["endpoint"]),
            f"{path} endpoint is invalid",
        )
        for key in ("request_hex", "response_hex"):
            field = call[key]
            _require(
                isinstance(field, str)
                and len(field) <= 8192
                and HEX_RE.fullmatch(field) is not None,
                f"{path}.{key} must be bounded lowercase hex bytes",
            )
        call_times.append(_time(call["event_utc"], path + ".event_utc"))
        _require(call["status"] == "ok", f"{path} status is not ok")
    _require(
        call_times == sorted(call_times)
        and call_times[-1] == _time(value["event_utc"], label + ".event_utc"),
        f"{label} raw calls are out of order or outside event completion",
    )
    direction = {
        "save": "read",
        "apply": "write",
        "transition": "control",
        "restore": "write",
    }[value["kind"]]
    _require(
        any(call["direction"] == direction for call in calls),
        f"{label} lacks its expected transport direction",
    )
    if kind == "save":
        _require(
            all(call["direction"] == "read" for call in calls),
            f"{label} save contains a declared write or control call",
        )


def _check_commands(
    transcript: Mapping[str, Any],
    individual: Mapping[str, Mapping[str, Any]],
    manifest: Mapping[str, Any],
    roles: Mapping[str, Any],
    captures: Mapping[str, Mapping[str, Any]],
    observations: Mapping[str, Mapping[str, Any]],
    intent: Mapping[str, Any],
) -> None:
    _object(
        transcript,
        "swiff-command-transcript",
        (
            "schema",
            "campaign_id",
            "created_utc",
            "events",
        ),
    )
    _require(
        transcript["campaign_id"] == manifest["campaign_id"],
        "command transcript campaign differs",
    )
    _require(
        transcript["created_utc"] == roles["swiff-command-transcript"]["capture_utc"],
        "command transcript time differs from manifest",
    )
    _time(transcript["created_utc"], "command transcript.created_utc")
    expected_kinds = ["save", "apply"]
    if manifest["claims"]["transition"] != "none":
        expected_kinds.append("transition")
    expected_kinds.append("restore")
    events = transcript["events"]
    _require(
        isinstance(events, list) and len(events) == len(expected_kinds),
        "command event count differs from declared transition",
    )
    times = []
    for index, (event, kind) in enumerate(zip(events, expected_kinds)):
        _event(event, f"events[{index}]", manifest)
        _require(
            event["sequence"] == index and event["kind"] == kind,
            "command event order differs",
        )
        times.append(_time(event["event_utc"], f"events[{index}].event_utc"))
    _require(times == sorted(times), "command event time differs")
    prerequisite_roles = {
        "save": ("held-main-rir-pass-2", "held-registers"),
        "apply": ("swiff-saved-image",),
        "transition": ("swiff-applied-readback",),
        "restore": ("post-transition-readback", "applied-workload"),
    }
    prior = _time(roles["held-main-rir-pass-2"]["capture_utc"], "held")
    for event in events:
        first_call = _time(event["transport_calls"][0]["event_utc"], "first raw call")
        lower_bound = max(
            [prior]
            + [
                _time(roles[role]["capture_utc"], role)
                for role in prerequisite_roles[event["kind"]]
            ]
        )
        if event["kind"] == "restore" and "transition" in expected_kinds:
            transition = next(item for item in events if item["kind"] == "transition")
            lower_bound = max(
                lower_bound,
                _time(transition["reacquired_at_utc"], "reacquisition"),
            )
        _require(
            first_call >= lower_bound,
            "raw transport call predates its prerequisite or prior command event",
        )
        prior = _time(event["event_utc"], "command completion")
    event_by_kind = {item["kind"]: item for item in events}
    prior_generation = event_by_kind["save"]["owner_generation"]
    _require(
        event_by_kind["apply"]["owner_generation"] == prior_generation,
        "save/apply owner generations differ",
    )
    if "transition" in event_by_kind:
        transition = event_by_kind["transition"]
        after_generation = transition["post_owner_generation"]
        _require(
            transition["owner_generation"] == prior_generation
            and event_by_kind["restore"]["owner_generation"] == after_generation,
            "transition control/restore owner generations are not pre/post",
        )
        reacquired = _time(transition["reacquired_at_utc"], "reacquisition")
        _require(
            reacquired
            <= _time(
                roles["post-transition-readback"]["capture_utc"],
                "post-transition readback",
            )
            and reacquired
            <= _time(event_by_kind["restore"]["event_utc"], "restore event"),
            "reacquisition was declared after readback or restore",
        )
    else:
        _require(
            event_by_kind["restore"]["owner_generation"] == prior_generation,
            "none transition changed owner generation",
        )
    for kind, role in (
        ("apply", "swiff-apply-command"),
        ("restore", "swiff-restore-command"),
        ("transition", "swiff-transition-log"),
    ):
        if role in individual:
            _require(
                individual[role] == event_by_kind[kind],
                f"{role} differs from full command transcript",
            )
            _require(
                individual[role]["event_utc"] == roles[role]["capture_utc"],
                f"{role} event time differs from manifest",
            )
    _require(
        event_by_kind["apply"]["intents"] == intent["intents"],
        "apply command intents differ from pre-held hypothesis",
    )
    for kind in ("save", "restore", "transition"):
        if kind in event_by_kind:
            _require(
                event_by_kind[kind]["intents"] == [],
                f"{kind} must not silently add an intent",
            )
    held_epoch = captures["held-main-rir-pass-1"]["device_epoch_id"]
    post_epoch = observations["post-transition-readback"]["device_epoch_id"]
    _require(
        event_by_kind["save"]["device_epoch_id"] == held_epoch
        and event_by_kind["apply"]["device_epoch_id"] == held_epoch,
        "save/apply command epoch differs from held capture",
    )
    _require(
        event_by_kind["restore"]["device_epoch_id"] == post_epoch,
        "restore command epoch differs from post-transition readback",
    )
    if "transition" in event_by_kind:
        _require(
            event_by_kind["transition"]["device_epoch_id"] == held_epoch
            and event_by_kind["transition"]["post_device_epoch_id"] == post_epoch
            and post_epoch != held_epoch,
            "transition control/reacquisition device epochs are not pre/post",
        )
    else:
        _require(post_epoch == held_epoch, "none transition changed the device epoch")
    expected_observation_roles = {
        "save": "swiff-saved-image",
        "apply": "swiff-applied-readback",
        "restore": "swiff-restored-readback",
        "transition": "post-transition-readback",
    }
    for kind, event in event_by_kind.items():
        role = expected_observation_roles[kind]
        _require(
            event["observation_sha256"] == roles[role]["sha256"],
            f"{kind} event does not bind {role} bytes",
        )
        _require(
            times[event["sequence"]] <= _time(roles[role]["capture_utc"], role),
            f"{kind} event was declared after its observation",
        )
    _require(
        times[0] >= _time(roles["held-main-rir-pass-2"]["capture_utc"], "held")
        and times[-1]
        <= _time(roles["swiff-command-transcript"]["capture_utc"], "transcript"),
        "commands are outside the held/retained transcript interval",
    )


def verify_package(manifest_bytes: bytes, evidence_root: Path) -> dict[str, Any]:
    """Check retained normalized bytes; return no physical or write authority."""
    try:
        manifest = crypto.load_canonical_json(manifest_bytes, physical.MANIFEST_SCHEMA)
        package = physical.assess_manifest(
            manifest, raw_bytes=manifest_bytes, evidence_root=evidence_root
        )
        _require(
            package["overall_status"] == "REVIEW_READY",
            "physical evidence envelope is not review-ready",
        )
        _require(
            manifest["campaign_type"] == "swiff-volatile-ab",
            "evidence campaign is not volatile SW-IFF A/B",
        )
        roles = physical.validate_manifest(manifest)["roles"]
        root = Path(evidence_root)
        _require(
            not root.is_symlink() and root.is_dir(),
            "evidence root must be a real directory",
        )
        root_fd = os.open(
            root,
            os.O_RDONLY
            | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_NOFOLLOW", 0)
            | getattr(os, "O_CLOEXEC", 0),
        )
        try:
            captures = {
                role: _load_role(root_fd, roles, role, CAPTURE_SCHEMA)
                for role in READ_ROLES
            }
            observations = {
                role: _load_role(root_fd, roles, role, OBSERVATION_SCHEMA)
                for role in OBS_ROLES
            }
            intent = _load_role(root_fd, roles, "swiff-intent", INTENT_SCHEMA)
            transcript = _load_role(
                root_fd, roles, "swiff-command-transcript", COMMAND_SCHEMA
            )
            individual = {
                role: _load_role(root_fd, roles, role, EVENT_SCHEMA)
                for role in (
                    "swiff-apply-command",
                    "swiff-restore-command",
                    "swiff-transition-log",
                )
                if role in roles
            }
        finally:
            os.close(root_fd)
        images = {
            role: _capture(captures[role], role, manifest, roles[role])
            for role in READ_ROLES
        }
        normal = images["normal-main-rir-pass-1"]
        held = images["held-main-rir-pass-1"]
        cold = images["post-cold-main-rir-pass-1"]
        for first, second in (
            ("normal-main-rir-pass-1", "normal-main-rir-pass-2"),
            ("held-main-rir-pass-1", "held-main-rir-pass-2"),
            ("post-cold-main-rir-pass-1", "post-cold-main-rir-pass-2"),
        ):
            _require(
                images[first] == images[second],
                f"{first}/{second} complete physical images differ",
            )
            _require(
                captures[first]["power_epoch_id"] == captures[second]["power_epoch_id"]
                and captures[first]["device_epoch_id"]
                == captures[second]["device_epoch_id"],
                f"{first}/{second} declared epoch differs",
            )
        _require(
            normal == held == cold,
            "normal/held/post-cold complete physical MAIN/RIR differ",
        )
        for role in ("normal-main-rir-pass-1", "normal-main-rir-pass-2"):
            _require(
                captures[role]["device_id"] == "0x20c2",
                f"{role} is not normal CMP 0x20c2",
            )
        for role in ("held-main-rir-pass-1", "held-main-rir-pass-2"):
            _require(
                captures[role]["device_id"] == "0x2080", f"{role} is not held 0x2080"
            )
        for role in ("post-cold-main-rir-pass-1", "post-cold-main-rir-pass-2"):
            _require(
                captures[role]["device_id"] == "0x20c2",
                f"{role} is not restored CMP 0x20c2",
            )
        normal_power = captures["normal-main-rir-pass-1"]["power_epoch_id"]
        held_power = captures["held-main-rir-pass-1"]["power_epoch_id"]
        cold_power = captures["post-cold-main-rir-pass-1"]["power_epoch_id"]
        _require(
            normal_power == held_power and cold_power != held_power,
            "declared cold capture does not use a distinct power epoch",
        )
        normal_epoch = captures["normal-main-rir-pass-1"]["device_epoch_id"]
        held_epoch = captures["held-main-rir-pass-1"]["device_epoch_id"]
        cold_epoch = captures["post-cold-main-rir-pass-1"]["device_epoch_id"]
        _require(
            len({normal_epoch, held_epoch, cold_epoch}) == 3,
            "normal/held/post-cold device epochs must be distinct",
        )
        for role in OBS_ROLES:
            _observation(observations[role], role, manifest, roles[role], held)
            _require(
                observations[role]["power_epoch_id"] == held_power,
                f"{role} power epoch differs from held capture",
            )
        for role in ("swiff-saved-image", "swiff-applied-readback"):
            _require(
                observations[role]["device_epoch_id"] == held_epoch,
                f"{role} device epoch differs from held capture",
            )
        post_epoch = observations["post-transition-readback"]["device_epoch_id"]
        _require(
            observations["swiff-restored-readback"]["device_epoch_id"] == post_epoch,
            "restore epoch differs from post-transition",
        )
        bounds = observations["swiff-saved-image"]["bounds"]
        for role in OBS_ROLES:
            _require(
                observations[role]["bounds"] == bounds, f"{role} SW-IFF bounds differ"
            )
        _intent(intent, manifest, roles["swiff-intent"])
        _require(
            intent["created_utc"] <= roles["held-main-rir-pass-1"]["capture_utc"],
            "pre-held hypothesis was declared after held capture",
        )
        saved = observations["swiff-saved-image"]
        applied = observations["swiff-applied-readback"]
        post = observations["post-transition-readback"]
        restored = observations["swiff-restored-readback"]
        _require(
            post["visible_words"] == applied["visible_words"],
            "post-transition SW-IFF words differ from applied readback",
        )
        _require(
            post["snapshot"]["observation_id"] != applied["snapshot"]["observation_id"],
            "post-transition readback needs an independent observation",
        )
        _require(
            {
                key: value
                for key, value in post["snapshot"].items()
                if key != "observation_id"
            }
            == {
                key: value
                for key, value in applied["snapshot"].items()
                if key != "observation_id"
            },
            "post-transition SW-IFF state differs from applied readback",
        )
        sandbox_source_sha256 = _local_source_sha256(sandbox)
        storage_source_sha256 = _local_source_sha256(storage)
        request = {
            "schema": sandbox.REQUEST_SCHEMA,
            "session_id": manifest["campaign_id"],
            "bounds": bounds,
            "card": {
                "card_identity_sha256": manifest["target"]["die_identity_sha256"],
                "board_identity_sha256": manifest["target"]["board_identity_sha256"],
                "capture_sha256": roles["held-main-rir-pass-1"]["sha256"],
            },
            "toolchain": {
                "sandbox_tool_sha256": sandbox_source_sha256,
                "storage_model_sha256": storage_source_sha256,
                "capture_helper_sha256": manifest["environment"]["helper_sha256"],
            },
            "physical_main_words": captures["held-main-rir-pass-1"][
                "physical_main_words"
            ],
            "physical_rir_words": captures["held-main-rir-pass-1"][
                "physical_rir_words"
            ],
            "saved": {
                "visible_words": saved["visible_words"],
                "snapshot": saved["snapshot"],
            },
            "intents": intent["intents"],
            "readback": {
                "visible_words": applied["visible_words"],
                "snapshot": applied["snapshot"],
            },
            "restore": {
                "visible_words": restored["visible_words"],
                "snapshot": restored["snapshot"],
                "physical_main_words": restored["physical_main_words"],
                "physical_rir_words": restored["physical_rir_words"],
            },
        }
        model = sandbox.compile_transcript(request)
        _require(
            model["final"]["artifact_restoration_verified"],
            "typed SW-IFF model did not verify exact restoration",
        )
        _check_commands(
            transcript, individual, manifest, roles, captures, observations, intent
        )
        return {
            "schema": REPORT_SCHEMA,
            "campaign_id": manifest["campaign_id"],
            "status": "OFFLINE_SEMANTIC_MATCH",
            "semantic_consistency_verified": True,
            "normal_held_cold_physical_images_equal": True,
            "modeled_request_sha256": crypto.sha256_hex(
                crypto.canonical_json_bytes(request)
            ),
            "modeled_transcript_sha256": crypto.sha256_hex(
                crypto.canonical_json_bytes(model)
            ),
            "model_source_file_sha256": {
                "sandbox": sandbox_source_sha256,
                "storage": storage_source_sha256,
            },
            "physical_evidence_envelope_status": package["overall_status"],
            "independent_source_provenance_verified": False,
            "command_transport_semantics_verified": False,
            "functional_effect_verified": False,
            "physical_restoration_proven": False,
            "execution_eligible": False,
            "physically_validated": False,
            "execution_authorized": False,
            "hardware_access_performed": False,
        }
    except (
        SWIFFABError,
        sandbox.SWIFFSandboxError,
        storage.StoragePlaneError,
        crypto.NativePlanError,
        physical.PhysicalEvidenceError,
        OSError,
        KeyError,
    ) as exc:
        return {
            "schema": REPORT_SCHEMA,
            "status": "FAIL",
            "semantic_consistency_verified": False,
            "errors": [str(exc)],
            "independent_source_provenance_verified": False,
            "command_transport_semantics_verified": False,
            "functional_effect_verified": False,
            "physical_restoration_proven": False,
            "execution_eligible": False,
            "physically_validated": False,
            "execution_authorized": False,
            "hardware_access_performed": False,
        }
