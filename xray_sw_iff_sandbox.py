# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Deterministic, hardware-inert SW-IFF transcript compiler and replayer.

This module consumes only caller-supplied images and observations.  It has no
device discovery, transport, register access, driver control, glitch control,
or fuse operation.  ``apply`` in the underlying typed model means "compile an
expected volatile image"; it never changes a GPU.

The wrapper strengthens :class:`xray_storage_planes.SWIFFSandbox` with exact
complete MAIN/RIR save-and-restore images, card/capture/toolchain hashes, a
hash-chained transcript, deterministic fault injection, and explicit
restoration uncertainty.  Exact replay establishes artifact consistency only;
it is not evidence that a physical SW-IFF mechanism works or was restored.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, NoReturn, Optional

import xray_crypto as crypto
import xray_storage_planes as storage

REQUEST_SCHEMA = "170hx-xray-sw-iff-sandbox-request-v1"
TRANSCRIPT_SCHEMA = "170hx-xray-sw-iff-sandbox-transcript-v1"
REPLAY_SCHEMA = "170hx-xray-sw-iff-sandbox-replay-v1"
TOOL_VERSION = "0.1.0"
EVENT_DOMAIN = b"170HX-XRAY\0SW-IFF-SANDBOX-EVENT\0V1\0"
ZERO_SHA256 = "0" * 64

FAULT_BOUNDARIES = (
    "before-save",
    "after-save",
    "after-apply-model",
    "after-readback",
    "before-restore-recapture",
    "during-restore",
    "after-restore-before-recapture",
    "after-restore-verified",
)

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_WORD_RE = re.compile(r"^0x[0-9a-f]{8}$")


class SWIFFSandboxError(ValueError):
    """Strict request, transcript, or replay validation failure."""


@dataclass(frozen=True)
class _ParsedRequest:
    normalized: dict[str, Any]
    bounds: storage.SWIFFBounds
    main_words: tuple[int, ...]
    rir_words: tuple[int, ...]
    saved_words: tuple[int, ...]
    saved_snapshot: storage.SWIFFSnapshot
    intents: tuple[storage.IFFWriteDwordIntent, ...]
    readback_words: tuple[int, ...]
    readback_snapshot: storage.SWIFFSnapshot
    restored_words: tuple[int, ...]
    restored_snapshot: storage.SWIFFSnapshot
    restored_main_words: tuple[int, ...]
    restored_rir_words: tuple[int, ...]


def _fail(message: str) -> NoReturn:
    raise SWIFFSandboxError(message)


def _object(
    value: Any, path: str, required: Sequence[str]
) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        _fail(f"{path} must be an object")
    missing = sorted(set(required) - set(value))
    extra = sorted(set(value) - set(required))
    if missing or extra:
        _fail(f"{path} key mismatch; missing={missing} extra={extra}")
    return value


def _text(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        _fail(f"{path} must be non-empty text")
    return value


def _integer(value: Any, path: str, minimum: int, maximum: int) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < minimum
        or value > maximum
    ):
        _fail(f"{path} must be an integer in [{minimum}, {maximum}]")
    return value


def _boolean(value: Any, path: str) -> bool:
    if not isinstance(value, bool):
        _fail(f"{path} must be boolean")
    return value


def _digest(value: Any, path: str) -> str:
    if not isinstance(value, str) or _SHA256_RE.fullmatch(value) is None:
        _fail(f"{path} must be a lowercase SHA-256 digest")
    if value == ZERO_SHA256:
        _fail(f"{path} must not be the all-zero digest")
    return value


def _word(value: Any, path: str) -> int:
    if not isinstance(value, str) or _WORD_RE.fullmatch(value) is None:
        _fail(f"{path} must be canonical 0x00000000 u32 text")
    return int(value, 16)


def _word_list(
    value: Any,
    path: str,
    exact_count: Optional[int] = None,  # noqa: UP045 -- Python 3.9 support
) -> tuple[int, ...]:
    if not isinstance(value, list):
        _fail(f"{path} must be a word list")
    if exact_count is not None and len(value) != exact_count:
        _fail(f"{path} must contain exactly {exact_count} words")
    return tuple(_word(item, f"{path}[{index}]") for index, item in enumerate(value))


def _hex_words(values: Sequence[int]) -> list[str]:
    return [f"0x{value:08x}" for value in values]


def _json_value(value: Any) -> Any:
    """Convert tuples and typed mappings into canonical-JSON data."""
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if value is None or isinstance(value, (str, int, bool)):
        return value
    _fail(f"transcript contains unsupported value type {type(value).__name__}")


def _sha256_json(value: Any) -> str:
    return hashlib.sha256(crypto.canonical_json_bytes(_json_value(value))).hexdigest()


def _snapshot(value: Any, path: str) -> storage.SWIFFSnapshot:
    item = _object(
        value,
        path,
        (
            "en_sw_override",
            "iff_start",
            "iff_last",
            "iff_sw_fusing",
            "row_view",
            "visible_rows_sha256",
            "observation_id",
        ),
    )
    return storage.SWIFFSnapshot(
        _boolean(item["en_sw_override"], path + ".en_sw_override"),
        _integer(item["iff_start"], path + ".iff_start", 0, storage.MAIN_ROWS),
        _integer(item["iff_last"], path + ".iff_last", 0, storage.MAIN_ROWS - 1),
        _boolean(item["iff_sw_fusing"], path + ".iff_sw_fusing"),
        _text(item["row_view"], path + ".row_view"),
        _digest(item["visible_rows_sha256"], path + ".visible_rows_sha256"),
        _text(item["observation_id"], path + ".observation_id"),
    )


def _snapshot_dict(snapshot: storage.SWIFFSnapshot) -> dict[str, Any]:
    return {
        "en_sw_override": snapshot.en_sw_override,
        "iff_start": snapshot.iff_start,
        "iff_last": snapshot.iff_last,
        "iff_sw_fusing": snapshot.iff_sw_fusing,
        "row_view": snapshot.row_view,
        "visible_rows_sha256": snapshot.visible_rows_sha256,
        "observation_id": snapshot.observation_id,
    }


def _observation(
    value: Any, path: str
) -> tuple[tuple[int, ...], storage.SWIFFSnapshot, dict[str, Any]]:
    item = _object(value, path, ("visible_words", "snapshot"))
    words = _word_list(item["visible_words"], path + ".visible_words")
    snapshot = _snapshot(item["snapshot"], path + ".snapshot")
    return words, snapshot, {
        "visible_words": _hex_words(words),
        "snapshot": _snapshot_dict(snapshot),
    }


def _validate_request(value: Any) -> _ParsedRequest:
    root = _object(
        value,
        "$",
        (
            "schema",
            "session_id",
            "bounds",
            "card",
            "toolchain",
            "physical_main_words",
            "physical_rir_words",
            "saved",
            "intents",
            "readback",
            "restore",
        ),
    )
    if root["schema"] != REQUEST_SCHEMA:
        _fail(f"$.schema must be {REQUEST_SCHEMA}")
    session_id = _text(root["session_id"], "$.session_id")

    bounds_value = _object(
        root["bounds"], "$.bounds", ("fuseless_start", "fuseless_end", "source")
    )
    bounds = storage.SWIFFBounds(
        _integer(bounds_value["fuseless_start"], "$.bounds.fuseless_start", 0, 511),
        _integer(bounds_value["fuseless_end"], "$.bounds.fuseless_end", 0, 511),
        _text(bounds_value["source"], "$.bounds.source"),
    )
    if bounds.fuseless_start > bounds.fuseless_end:
        _fail("$.bounds start must not exceed end")

    card_value = _object(
        root["card"],
        "$.card",
        ("card_identity_sha256", "board_identity_sha256", "capture_sha256"),
    )
    card = {
        key: _digest(card_value[key], "$.card." + key)
        for key in (
            "card_identity_sha256",
            "board_identity_sha256",
            "capture_sha256",
        )
    }
    toolchain_value = _object(
        root["toolchain"],
        "$.toolchain",
        (
            "sandbox_tool_sha256",
            "storage_model_sha256",
            "capture_helper_sha256",
        ),
    )
    toolchain = {
        key: _digest(toolchain_value[key], "$.toolchain." + key)
        for key in (
            "sandbox_tool_sha256",
            "storage_model_sha256",
            "capture_helper_sha256",
        )
    }

    main_words = _word_list(
        root["physical_main_words"], "$.physical_main_words", storage.MAIN_ROWS
    )
    rir_words = _word_list(
        root["physical_rir_words"], "$.physical_rir_words", storage.RIR_ROWS
    )
    saved_words, saved_snapshot, saved = _observation(root["saved"], "$.saved")
    readback_words, readback_snapshot, readback = _observation(
        root["readback"], "$.readback"
    )

    intents_value = root["intents"]
    if not isinstance(intents_value, list) or not intents_value:
        _fail("$.intents must be a non-empty typed-intent list")
    intents: list[storage.IFFWriteDwordIntent] = []
    normalized_intents: list[dict[str, Any]] = []
    for index, raw_intent in enumerate(intents_value):
        path = f"$.intents[{index}]"
        item = _object(
            raw_intent, path, ("kind", "target_id", "value", "intent_id")
        )
        if item["kind"] != "write-dword":
            _fail(path + ".kind is outside the SW-IFF typed allowlist")
        intent = storage.IFFWriteDwordIntent(
            _text(item["target_id"], path + ".target_id"),
            _word(item["value"], path + ".value"),
            _text(item["intent_id"], path + ".intent_id"),
        )
        intents.append(intent)
        normalized_intents.append(
            {
                "kind": "write-dword",
                "target_id": intent.target_id,
                "value": f"0x{intent.value:08x}",
                "intent_id": intent.intent_id,
            }
        )

    restore_value = _object(
        root["restore"],
        "$.restore",
        (
            "visible_words",
            "snapshot",
            "physical_main_words",
            "physical_rir_words",
        ),
    )
    restored_words = _word_list(
        restore_value["visible_words"], "$.restore.visible_words"
    )
    restored_snapshot = _snapshot(restore_value["snapshot"], "$.restore.snapshot")
    restored_main_words = _word_list(
        restore_value["physical_main_words"],
        "$.restore.physical_main_words",
        storage.MAIN_ROWS,
    )
    restored_rir_words = _word_list(
        restore_value["physical_rir_words"],
        "$.restore.physical_rir_words",
        storage.RIR_ROWS,
    )

    if saved_snapshot.row_view != "physical":
        _fail("$.saved.snapshot must be a physical row view")
    if saved_snapshot.iff_start <= bounds.fuseless_end:
        expected_saved = main_words[
            saved_snapshot.iff_start : saved_snapshot.iff_last + 1
        ]
    else:
        expected_saved = ()
    if saved_words != expected_saved:
        _fail("$.saved visible words differ from the complete physical MAIN image")

    normalized = {
        "schema": REQUEST_SCHEMA,
        "session_id": session_id,
        "bounds": {
            "fuseless_start": bounds.fuseless_start,
            "fuseless_end": bounds.fuseless_end,
            "source": bounds.source,
        },
        "card": card,
        "toolchain": toolchain,
        "physical_main_words": _hex_words(main_words),
        "physical_rir_words": _hex_words(rir_words),
        "saved": saved,
        "intents": normalized_intents,
        "readback": readback,
        "restore": {
            "visible_words": _hex_words(restored_words),
            "snapshot": _snapshot_dict(restored_snapshot),
            "physical_main_words": _hex_words(restored_main_words),
            "physical_rir_words": _hex_words(restored_rir_words),
        },
    }
    return _ParsedRequest(
        normalized=normalized,
        bounds=bounds,
        main_words=main_words,
        rir_words=rir_words,
        saved_words=saved_words,
        saved_snapshot=saved_snapshot,
        intents=tuple(intents),
        readback_words=readback_words,
        readback_snapshot=readback_snapshot,
        restored_words=restored_words,
        restored_snapshot=restored_snapshot,
        restored_main_words=restored_main_words,
        restored_rir_words=restored_rir_words,
    )


def _append_step(
    steps: list[dict[str, Any]], prior_hash: str, phase: str, result: Any
) -> str:
    payload = {
        "index": len(steps),
        "phase": phase,
        "result": _json_value(result),
    }
    result_sha256 = _sha256_json(payload["result"])
    event_sha256 = hashlib.sha256(
        EVENT_DOMAIN
        + bytes.fromhex(prior_hash)
        + crypto.canonical_json_bytes(payload)
    ).hexdigest()
    steps.append(
        {
            "index": payload["index"],
            "phase": phase,
            "prior_event_sha256": prior_hash,
            "result_sha256": result_sha256,
            "event_sha256": event_sha256,
            "result": payload["result"],
        }
    )
    return event_sha256


def _final_state(
    state: str,
    restoration_state: str,
    reason: str,
    supplied_permanent_images_match: bool,
) -> dict[str, Any]:
    return {
        "state": state,
        "restoration_state": restoration_state,
        "reason": reason,
        "artifact_restoration_verified": restoration_state == "verified-restored",
        "supplied_permanent_images_match": supplied_permanent_images_match,
        "physical_restoration_proven": False,
        "physical_permanent_state_proven": False,
        "hardware_access_performed": False,
        "live_execution_performed": False,
        "glitch_performed": False,
        "fuse_programming_performed": False,
        "arbitrary_address_surface": False,
        "execution_eligible": False,
        "physically_validated": False,
    }


def _fault_disposition(boundary: str) -> tuple[str, str, str]:
    if boundary == "before-save":
        return "refused-before-save", "not-required", "baseline was not accepted"
    if boundary in ("after-save",):
        return "saved-only", "not-required", "no volatile apply boundary was crossed"
    if boundary in (
        "after-apply-model",
        "during-restore",
        "after-restore-before-recapture",
    ):
        return (
            "restore-uncertain",
            "required-unproven",
            "the modeled live boundary would be ambiguous without independent recapture",
        )
    if boundary in ("after-readback", "before-restore-recapture"):
        return (
            "restore-required",
            "required-unproven",
            "applied-state evidence exists but exact restoration has not been recaptured",
        )
    if boundary == "after-restore-verified":
        return "restored", "verified-restored", "fault occurs after exact replay proof"
    _fail("unknown fault boundary")


def compile_transcript(
    request: Mapping[str, Any],
    fault_at: Optional[str] = None,  # noqa: UP045 -- Python 3.9 support
) -> dict[str, Any]:
    """Compile one deterministic offline transcript.

    ``fault_at`` models a stop at a named lifecycle boundary; it does not cause
    or emulate a hardware action.  Any boundary after the hypothetical apply
    point is conservatively reported as restoration-required or uncertain.
    """

    if fault_at is not None and fault_at not in FAULT_BOUNDARIES:
        _fail("fault_at is not a named SW-IFF boundary")
    parsed = _validate_request(request)
    sandbox = storage.SWIFFSandbox(parsed.bounds)
    steps: list[dict[str, Any]] = []
    chain = ZERO_SHA256

    bindings = {
        "physical_main_sha256": storage.words_sha256(parsed.main_words),
        "physical_rir_sha256": storage.words_sha256(parsed.rir_words),
        "restored_main_sha256": storage.words_sha256(parsed.restored_main_words),
        "restored_rir_sha256": storage.words_sha256(parsed.restored_rir_words),
        "card": parsed.normalized["card"],
        "toolchain": parsed.normalized["toolchain"],
    }
    supplied_images_match = (
        parsed.main_words == parsed.restored_main_words
        and parsed.rir_words == parsed.restored_rir_words
    )
    final: Optional[dict[str, Any]] = None  # noqa: UP045 -- Python 3.9 support

    def inject(boundary: str) -> bool:
        nonlocal chain, final
        if fault_at != boundary:
            return False
        state, restoration, reason = _fault_disposition(boundary)
        fault = {
            "boundary": boundary,
            "disposition": state,
            "restoration_state": restoration,
            "deterministic_injection": True,
            "physical_fault_injected": False,
        }
        chain = _append_step(steps, chain, "fault", fault)
        final = _final_state(state, restoration, reason, supplied_images_match)
        return True

    if not inject("before-save"):
        save = sandbox.save(parsed.saved_words, parsed.saved_snapshot)
        chain = _append_step(steps, chain, "save", save)
        if not inject("after-save"):
            apply = sandbox.apply(parsed.intents)
            chain = _append_step(steps, chain, "apply-model", apply)
            if not apply["evidence_stages"]["plannable"]:
                final = _final_state(
                    "refused-before-apply",
                    "not-required",
                    "typed intent was outside the SW-IFF allowlist or bounds",
                    supplied_images_match,
                )
            elif not inject("after-apply-model"):
                readback = sandbox.readback(
                    parsed.readback_words, parsed.readback_snapshot
                )
                chain = _append_step(steps, chain, "readback", readback)
                if not readback["evidence_stages"]["plannable"]:
                    final = _final_state(
                        "readback-mismatch",
                        "required-unproven",
                        "applied-state observation disagrees with the typed image",
                        supplied_images_match,
                    )
                elif not inject("after-readback") and not inject(
                    "before-restore-recapture"
                ):
                    if inject("during-restore") or inject(
                        "after-restore-before-recapture"
                    ):
                        pass
                    else:
                        restore = sandbox.restore(
                            parsed.restored_words, parsed.restored_snapshot
                        )
                        chain = _append_step(steps, chain, "restore-recapture", restore)
                        if (
                            not restore["evidence_stages"]["plannable"]
                            or not supplied_images_match
                        ):
                            reason = (
                                "restored interval or complete permanent image differs "
                                "from the saved baseline"
                            )
                            final = _final_state(
                                "restore-uncertain",
                                "required-unproven",
                                reason,
                                supplied_images_match,
                            )
                        elif not inject("after-restore-verified"):
                            final = _final_state(
                                "restored",
                                "verified-restored",
                                "exact interval and complete MAIN/RIR replay match",
                                True,
                            )

    if final is None:
        _fail("internal SW-IFF lifecycle did not produce a final state")
    body = {
        "schema": TRANSCRIPT_SCHEMA,
        "tool_version": TOOL_VERSION,
        "grammar": storage.SWIFF_GRAMMAR,
        "request": parsed.normalized,
        "request_sha256": _sha256_json(parsed.normalized),
        "bindings": bindings,
        "fault_at": fault_at,
        "steps": steps,
        "event_chain_sha256": chain,
        "final": final,
    }
    body["transcript_body_sha256"] = _sha256_json(body)
    return body


def replay_transcript(transcript: Mapping[str, Any]) -> dict[str, Any]:
    """Recompile and compare an entire transcript byte-for-byte."""

    item = _object(
        transcript,
        "$",
        (
            "schema",
            "tool_version",
            "grammar",
            "request",
            "request_sha256",
            "bindings",
            "fault_at",
            "steps",
            "event_chain_sha256",
            "final",
            "transcript_body_sha256",
        ),
    )
    if item["schema"] != TRANSCRIPT_SCHEMA:
        _fail("transcript schema mismatch")
    if item["tool_version"] != TOOL_VERSION:
        _fail("transcript tool version mismatch")
    if item["grammar"] != storage.SWIFF_GRAMMAR:
        _fail("transcript grammar mismatch")
    expected = compile_transcript(item["request"], item["fault_at"])
    if crypto.canonical_json_bytes(_json_value(item)) != crypto.canonical_json_bytes(
        expected
    ):
        _fail("transcript differs from deterministic replay")
    transcript_sha256 = _sha256_json(expected)
    return {
        "schema": REPLAY_SCHEMA,
        "transcript_sha256": transcript_sha256,
        "request_sha256": expected["request_sha256"],
        "event_chain_sha256": expected["event_chain_sha256"],
        "final": expected["final"],
        "exact_replay": True,
        "hardware_access_performed": False,
        "live_execution_performed": False,
        "execution_eligible": False,
        "physically_validated": False,
    }


__all__ = [
    "FAULT_BOUNDARIES",
    "REPLAY_SCHEMA",
    "REQUEST_SCHEMA",
    "TOOL_VERSION",
    "TRANSCRIPT_SCHEMA",
    "SWIFFSandboxError",
    "compile_transcript",
    "replay_transcript",
]
