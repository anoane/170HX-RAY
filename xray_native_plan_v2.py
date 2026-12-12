# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Authenticated, hardware-inert native-plan v2 typed-plane contract.

Version 1 remains unchanged and represents only blank-row FF append.  Version
2 is a tagged union: one plan represents exactly one storage plane and one
epoch.  It cannot flatten a column, IFF command, volatile SW-IFF transcript,
RIR proposal, or VBIOS migration into a generic row write.

The module has no device, MMIO, ioctl, serial, signing-key, flash, or OTP
surface.  Its strongest positive result is an offline policy authorization of
immutable intent.  Exact-current execution eligibility and physical
validation always fail.
"""

from __future__ import annotations

import base64
import binascii
import copy
import datetime
import struct
from typing import (
    Any,
    Dict,
    Iterable,
    List,
    Mapping,
    NoReturn,
    Optional,
    Sequence,
    Tuple,
)

import xray_crypto as crypto
import xray_storage_planes as storage


NATIVE_PLAN_V2_SCHEMA = "170hx-xray-native-plan-v2"
APPROVAL_STATEMENT_V2_SCHEMA = "170hx-xray-plan-approval-statement-v2"
DETACHED_APPROVAL_V2_SCHEMA = "170hx-xray-detached-plan-approval-v2"
VERIFICATION_V2_SCHEMA = "170hx-xray-native-plan-verification-v2"
APPROVAL_DOMAIN_V2 = b"170HX-XRAY\0NATIVE-PLAN-APPROVAL\0V2\0"

TRANSACTION_GRAMMARS = {
    "ff-append": storage.FF_GRAMMAR,
    "fpf-columns": storage.FPF_GRAMMAR,
    "iff-prefix": storage.IFF_PREFIX_GRAMMAR,
    "iff-retarget": storage.IFF_RETARGET_GRAMMAR,
    "iff-empty-initialize": storage.IFF_GRAMMAR,
    "sw-iff-sandbox": storage.SWIFF_GRAMMAR,
    "rir-review-only": storage.RIR_GRAMMAR,
    "vbios-migration": "xray-vbios-migration-review-v1",
}

OTP_MAIN_KINDS = frozenset(
    (
        "ff-append",
        "fpf-columns",
        "iff-prefix",
        "iff-retarget",
        "iff-empty-initialize",
    )
)
REVIEW_ONLY_KINDS = frozenset(("rir-review-only",))


class NativePlanV2Error(crypto.NativePlanError):
    """Strict v2 schema, replay, cryptographic, or policy failure."""


def _fail(message: str) -> NoReturn:
    raise NativePlanV2Error(message)


def _object(
    value: Any, path: str, required: Iterable[str], optional: Iterable[str] = ()
) -> Mapping[str, Any]:
    try:
        return crypto._object(value, path, tuple(required), tuple(optional))
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc


def _string(value: Any, path: str) -> str:
    try:
        return crypto._string(value, path)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc


def _integer(
    value: Any, path: str, minimum: Optional[int] = None, maximum: Optional[int] = None
) -> int:
    try:
        return crypto._integer(value, path, minimum, maximum)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc


def _boolean(value: Any, path: str) -> bool:
    try:
        return crypto._boolean(value, path)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc


def _digest(value: Any, path: str, nullable: bool = False) -> Optional[str]:
    try:
        return crypto._digest(value, path, nullable=nullable)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc


def _timestamp(value: Any, path: str) -> datetime.datetime:
    try:
        return crypto._timestamp(value, path)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc


def _word(value: Any, path: str) -> int:
    try:
        return crypto._word(value, path)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc


def _words(value: Any, count: int, path: str) -> List[int]:
    try:
        return crypto._words(value, count, path)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc


def _json_normalize(value: Any) -> Any:
    """Convert immutable planner tuples into the signed JSON value language."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, (list, tuple)):
        return [_json_normalize(item) for item in value]
    if isinstance(value, Mapping):
        return {key: _json_normalize(item) for key, item in value.items()}
    _fail("typed planner result contains unsupported value %s" % type(value).__name__)


def typed_result_sha256(value: Any) -> str:
    """Hash the canonical JSON projection of one deterministic typed result."""
    return crypto.sha256_hex(crypto.canonical_json_bytes(_json_normalize(value)))


def load_plan(data: bytes) -> Dict[str, Any]:
    try:
        value = crypto.load_canonical_json(data, NATIVE_PLAN_V2_SCHEMA)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc
    if not isinstance(value, dict):
        _fail("native-plan-v2 root must be an object")
    return value


def _descriptor(value: Any) -> storage.IFFDescriptor:
    keys = (
        "fuseless_start",
        "fuseless_end",
        "active_start",
        "active_last",
        "image_sha256",
        "suffix_sha256",
        "source",
        "live_start",
        "live_last",
        "sw_override_active",
        "sw_fusing_active",
    )
    _object(value, "$.transaction.descriptor", keys)
    live_start = value["live_start"]
    live_last = value["live_last"]
    if live_start is not None:
        live_start = _integer(live_start, "$.transaction.descriptor.live_start", 0, 512)
    if live_last is not None:
        live_last = _integer(live_last, "$.transaction.descriptor.live_last", 0, 511)
    return storage.IFFDescriptor(
        fuseless_start=_integer(
            value["fuseless_start"], "$.transaction.descriptor.fuseless_start", 0, 511
        ),
        fuseless_end=_integer(
            value["fuseless_end"], "$.transaction.descriptor.fuseless_end", 0, 511
        ),
        active_start=_integer(
            value["active_start"], "$.transaction.descriptor.active_start", 0, 512
        ),
        active_last=_integer(
            value["active_last"], "$.transaction.descriptor.active_last", 0, 511
        ),
        image_sha256=str(
            _digest(value["image_sha256"], "$.transaction.descriptor.image_sha256")
        ),
        suffix_sha256=str(
            _digest(value["suffix_sha256"], "$.transaction.descriptor.suffix_sha256")
        ),
        source=_string(value["source"], "$.transaction.descriptor.source"),
        live_start=live_start,
        live_last=live_last,
        sw_override_active=_boolean(
            value["sw_override_active"], "$.transaction.descriptor.sw_override_active"
        ),
        sw_fusing_active=_boolean(
            value["sw_fusing_active"], "$.transaction.descriptor.sw_fusing_active"
        ),
    )


def _iff_reserve(value: Any) -> storage.IFFReservePolicy:
    keys = ("ff_future_rows", "correction_rows", "recovery_rows")
    _object(value, "$.transaction.reserve_policy", keys)
    return storage.IFFReservePolicy(
        *(
            _integer(value[key], "$.transaction.reserve_policy.%s" % key, 0, 512)
            for key in keys
        )
    )


def _iff_intents(value: Any) -> List[Any]:
    if not isinstance(value, list) or not value:
        _fail("$.transaction.intents must be a non-empty list")
    result = []
    seen = set()
    for index, item in enumerate(value):
        path = "$.transaction.intents[%d]" % index
        if not isinstance(item, dict):
            _fail("%s must be an object" % path)
        kind = item.get("operation")
        intent: Any
        if kind == "write-dword":
            _object(item, path, ("operation", "target_id", "value", "intent_id"))
            intent = storage.IFFWriteDwordIntent(
                _string(item["target_id"], path + ".target_id"),
                _word(item["value"], path + ".value"),
                _string(item["intent_id"], path + ".intent_id"),
            )
        elif kind == "modify-dword":
            _object(
                item,
                path,
                (
                    "operation",
                    "target_id",
                    "and_mask",
                    "or_mask",
                    "intent_id",
                ),
            )
            intent = storage.IFFModifyDwordIntent(
                _string(item["target_id"], path + ".target_id"),
                _word(item["and_mask"], path + ".and_mask"),
                _word(item["or_mask"], path + ".or_mask"),
                _string(item["intent_id"], path + ".intent_id"),
            )
        elif kind == "set-field":
            _object(
                item,
                path,
                (
                    "operation",
                    "target_id",
                    "bit_index",
                    "width",
                    "value",
                    "intent_id",
                ),
            )
            intent = storage.IFFSetFieldIntent(
                _string(item["target_id"], path + ".target_id"),
                _integer(item["bit_index"], path + ".bit_index", 0, 31),
                _integer(item["width"], path + ".width", 1, 6),
                _integer(item["value"], path + ".value", 0, 63),
                _string(item["intent_id"], path + ".intent_id"),
            )
        else:
            _fail("%s has an unsupported typed IFF operation" % path)
        if intent.intent_id in seen:
            _fail("IFF intent_id is duplicated")
        seen.add(intent.intent_id)
        result.append(intent)
    return result


def _retarget_intents(value: Any) -> List[storage.IFFRetargetIntent]:
    if not isinstance(value, list) or not value:
        _fail("$.transaction.intents must be a non-empty list")
    result = []
    seen = set()
    for index, item in enumerate(value):
        path = "$.transaction.intents[%d]" % index
        _object(item, path, ("policy_id", "intent_id"))
        intent = storage.IFFRetargetIntent(
            _string(item["policy_id"], path + ".policy_id"),
            _string(item["intent_id"], path + ".intent_id"),
        )
        if intent.intent_id in seen:
            _fail("IFF retarget intent_id is duplicated")
        seen.add(intent.intent_id)
        result.append(intent)
    return result


def _apply_physical_transitions(
    main_pre: Sequence[int], transitions: Sequence[Mapping[str, Any]]
) -> List[int]:
    image = list(main_pre)
    seen = set()
    for index, transition in enumerate(transitions):
        path = "transaction result transition[%d]" % index
        row = transition.get("row")
        if isinstance(row, bool) or not isinstance(row, int) or not 0 <= row < 512:
            _fail("%s row is invalid" % path)
        if row in seen:
            _fail("%s repeats a physical row" % path)
        seen.add(row)
        before = _word(transition.get("before"), path + ".before")
        after = _word(transition.get("after"), path + ".after")
        if image[row] != before:
            _fail("%s before value differs from complete MAIN replay" % path)
        if before & ~after:
            _fail("%s attempts a physical OTP 1-to-0 transition" % path)
        image[row] = after
    return image


def _result_must_match(
    result: Mapping[str, Any], expected_digest: Any, plannable: bool = True
) -> None:
    stages = result.get("evidence_stages", {})
    if plannable and stages.get("plannable") is not True:
        blockers = result.get("blockers", [])
        _fail("typed storage-plane replay is not plannable: %s" % blockers)
    if not plannable and stages.get("plannable") is not False:
        _fail("review-only transaction unexpectedly became plannable")
    if stages.get("execution_eligible") is not False:
        _fail("typed storage-plane replay claimed execution eligibility")
    if stages.get("physically_validated") is not False:
        _fail("typed storage-plane replay claimed physical validation")
    digest = str(_digest(expected_digest, "$.proofs.transaction_result_sha256"))
    if typed_result_sha256(result) != digest:
        _fail("transaction result digest differs from independent typed replay")


def _run_ff(
    transaction: Mapping[str, Any],
    main_pre: Sequence[int],
    main_post: Sequence[int],
    rir_pre: Sequence[int],
    rir_post: Sequence[int],
    result_digest: Any,
) -> Mapping[str, Any]:
    _object(
        transaction,
        "$.transaction",
        (
            "kind",
            "grammar",
            "descriptor",
            "reserve_policy",
            "intents",
            "inert_then_arm",
        ),
    )
    descriptor_value = transaction["descriptor"]
    _object(
        descriptor_value,
        "$.transaction.descriptor",
        (
            "fuseless_start",
            "fuseless_end",
            "iff_start",
            "image_sha256",
            "source",
        ),
    )
    descriptor = storage.FFWindowDescriptor(
        _integer(
            descriptor_value["fuseless_start"],
            "$.transaction.descriptor.fuseless_start",
            0,
            511,
        ),
        _integer(
            descriptor_value["fuseless_end"],
            "$.transaction.descriptor.fuseless_end",
            0,
            511,
        ),
        _integer(
            descriptor_value["iff_start"], "$.transaction.descriptor.iff_start", 0, 512
        ),
        str(
            _digest(
                descriptor_value["image_sha256"],
                "$.transaction.descriptor.image_sha256",
            )
        ),
        _string(descriptor_value["source"], "$.transaction.descriptor.source"),
    )
    reserve_value = transaction["reserve_policy"]
    reserve_keys = (
        "boot_buffer_rows",
        "correction_rows",
        "recovery_rows",
        "sm_redisable_rows",
        "revert_tail_rows",
    )
    _object(reserve_value, "$.transaction.reserve_policy", reserve_keys)
    reserve = storage.FFReservePolicy(
        *(
            _integer(
                reserve_value[key], "$.transaction.reserve_policy.%s" % key, 0, 512
            )
            for key in reserve_keys
        )
    )
    if not isinstance(transaction["intents"], list) or not transaction["intents"]:
        _fail("$.transaction.intents must be a non-empty list")
    intents = []
    for index, item in enumerate(transaction["intents"]):
        path = "$.transaction.intents[%d]" % index
        _object(item, path, ("chain", "block", "data", "intent_id"))
        intents.append(
            storage.FFRecordIntent(
                _integer(item["chain"], path + ".chain", 0, 31),
                _integer(item["block"], path + ".block", 0, 0x3FF),
                _integer(item["data"], path + ".data", 0, 0xFFFF),
                _string(item["intent_id"], path + ".intent_id"),
            )
        )
    result = storage.plan_ff_append(
        main_pre,
        descriptor,
        intents,
        reserve,
        inert_then_arm=_boolean(
            transaction["inert_then_arm"], "$.transaction.inert_then_arm"
        ),
    )
    _result_must_match(result, result_digest)
    replay = list(main_pre)
    for operation in result["details"]["operations"]:
        row = operation["row"]
        if replay[row] != int(operation["expected_blank_word"], 16):
            _fail("FF typed replay precondition differs from complete MAIN")
        replay[row] = int(operation["final_word"], 16)
    if replay != list(main_post):
        _fail("FF typed replay differs from complete MAIN post-image")
    if list(rir_pre) != list(rir_post):
        _fail("FF plan cannot mutate RIR")
    return result


def _run_fpf(
    transaction: Mapping[str, Any],
    main_pre: Sequence[int],
    main_post: Sequence[int],
    rir_pre: Sequence[int],
    rir_post: Sequence[int],
    result_digest: Any,
) -> Mapping[str, Any]:
    _object(
        transaction,
        "$.transaction",
        (
            "kind",
            "grammar",
            "actions",
            "rchk_columns",
        ),
    )
    if not isinstance(transaction["actions"], list) or not transaction["actions"]:
        _fail("$.transaction.actions must be a non-empty list")
    actions = []
    for index, item in enumerate(transaction["actions"]):
        path = "$.transaction.actions[%d]" % index
        _object(item, path, ("field_id", "action", "intent_id"))
        actions.append(
            storage.FPFAction(
                _string(item["field_id"], path + ".field_id"),
                _string(item["action"], path + ".action"),
                _string(item["intent_id"], path + ".intent_id"),
            )
        )
    result = storage.plan_fpf_actions(main_pre, actions, rir_pre)
    _result_must_match(result, result_digest)
    rchk = transaction["rchk_columns"]
    if (
        not isinstance(rchk, list)
        or any(
            isinstance(value, bool)
            or not isinstance(value, int)
            or not 0 <= value < 512 * 32
            for value in rchk
        )
        or rchk != sorted(set(rchk))
    ):
        _fail("$.transaction.rchk_columns must be sorted unique physical columns")
    if rchk != result["details"]["rchk_columns"]:
        _fail("FPF RCHK omits or invents a typed primary/redundant/adjacent column")
    replay = list(main_pre)
    for operation in result["details"]["operations"]:
        row, bit = operation["row"], operation["bit"]
        if ((replay[row] >> bit) & 1) != operation["before"]:
            _fail("FPF operation precondition differs from complete MAIN")
        replay[row] |= 1 << bit
    if replay != list(main_post):
        _fail("FPF typed replay differs from complete MAIN post-image")
    if list(rir_pre) != list(rir_post):
        _fail("FPF plan cannot mutate RIR")
    return result


def _run_iff(
    transaction: Mapping[str, Any],
    main_pre: Sequence[int],
    main_post: Sequence[int],
    rir_pre: Sequence[int],
    rir_post: Sequence[int],
    result_digest: Any,
) -> Mapping[str, Any]:
    kind = transaction["kind"]
    result: Mapping[str, Any]
    common = ("kind", "grammar", "descriptor", "intents")
    if kind == "iff-retarget":
        _object(transaction, "$.transaction", common)
        result = storage.plan_iff_retargets(
            main_pre,
            _descriptor(transaction["descriptor"]),
            _retarget_intents(transaction["intents"]),
        )
    else:
        _object(transaction, "$.transaction", common + ("reserve_policy",))
        descriptor = _descriptor(transaction["descriptor"])
        intents = _iff_intents(transaction["intents"])
        reserve = _iff_reserve(transaction["reserve_policy"])
        if kind == "iff-prefix":
            result = storage.plan_iff_prefix(main_pre, descriptor, intents, reserve)
        elif kind == "iff-empty-initialize":
            result = storage.plan_iff_replacement(
                main_pre, descriptor, intents, reserve
            )
        else:
            _fail("unsupported IFF transaction kind")
    _result_must_match(result, result_digest)
    transitions = result["details"].get("physical_transitions")
    if transitions is None:
        transitions = []
        for operation in result["details"]["operations"]:
            before_words = operation["before_words"]
            after_words = operation["after_words"]
            for offset, (before, after) in enumerate(zip(before_words, after_words)):
                transitions.append(
                    {
                        "row": operation["row_start"] + offset,
                        "before": before,
                        "after": after,
                    }
                )
    replay = _apply_physical_transitions(main_pre, transitions)
    if replay != list(main_post):
        _fail("IFF typed replay differs from complete MAIN post-image")
    if list(rir_pre) != list(rir_post):
        _fail("IFF plan cannot mutate RIR")
    return result


def _snapshot(value: Any, path: str) -> storage.SWIFFSnapshot:
    keys = (
        "en_sw_override",
        "iff_start",
        "iff_last",
        "iff_sw_fusing",
        "row_view",
        "visible_rows_sha256",
        "observation_id",
    )
    _object(value, path, keys)
    return storage.SWIFFSnapshot(
        _boolean(value["en_sw_override"], path + ".en_sw_override"),
        _integer(value["iff_start"], path + ".iff_start", 0, 512),
        _integer(value["iff_last"], path + ".iff_last", 0, 511),
        _boolean(value["iff_sw_fusing"], path + ".iff_sw_fusing"),
        _string(value["row_view"], path + ".row_view"),
        str(_digest(value["visible_rows_sha256"], path + ".visible_rows_sha256")),
        _string(value["observation_id"], path + ".observation_id"),
    )


def _hex_word_list(value: Any, path: str) -> List[int]:
    if not isinstance(value, list):
        _fail("%s must be a word list" % path)
    return [_word(word, "%s[%d]" % (path, index)) for index, word in enumerate(value)]


def _run_swiff(
    transaction: Mapping[str, Any],
    main_pre: Sequence[int],
    main_post: Sequence[int],
    rir_pre: Sequence[int],
    rir_post: Sequence[int],
    result_digest: Any,
) -> Mapping[str, Any]:
    _object(
        transaction,
        "$.transaction",
        (
            "kind",
            "grammar",
            "bounds",
            "saved_words",
            "saved_snapshot",
            "intents",
            "readback_words",
            "readback_snapshot",
            "restored_words",
            "restored_snapshot",
        ),
    )
    bounds_value = transaction["bounds"]
    _object(
        bounds_value,
        "$.transaction.bounds",
        (
            "fuseless_start",
            "fuseless_end",
            "source",
        ),
    )
    bounds = storage.SWIFFBounds(
        _integer(
            bounds_value["fuseless_start"],
            "$.transaction.bounds.fuseless_start",
            0,
            511,
        ),
        _integer(
            bounds_value["fuseless_end"], "$.transaction.bounds.fuseless_end", 0, 511
        ),
        _string(bounds_value["source"], "$.transaction.bounds.source"),
    )
    sandbox = storage.SWIFFSandbox(bounds)
    results = []
    results.append(
        sandbox.save(
            _hex_word_list(transaction["saved_words"], "$.transaction.saved_words"),
            _snapshot(transaction["saved_snapshot"], "$.transaction.saved_snapshot"),
        )
    )
    results.append(sandbox.apply(_iff_intents(transaction["intents"])))
    results.append(
        sandbox.readback(
            _hex_word_list(
                transaction["readback_words"], "$.transaction.readback_words"
            ),
            _snapshot(
                transaction["readback_snapshot"], "$.transaction.readback_snapshot"
            ),
        )
    )
    results.append(
        sandbox.restore(
            _hex_word_list(
                transaction["restored_words"], "$.transaction.restored_words"
            ),
            _snapshot(
                transaction["restored_snapshot"], "$.transaction.restored_snapshot"
            ),
        )
    )
    result = {
        "schema": "170hx-xray-sw-iff-transcript-v1",
        "steps": results,
        "final_state": sandbox.state,
        "evidence_stages": {
            "observed": True,
            "representable": True,
            "plannable": True,
            "execution_eligible": False,
            "physically_validated": False,
        },
        "hardware_access_performed": False,
    }
    _result_must_match(result, result_digest)
    if sandbox.state != "restored":
        _fail("SW-IFF transcript did not restore its exact saved baseline")
    if list(main_pre) != list(main_post) or list(rir_pre) != list(rir_post):
        _fail("volatile SW-IFF sandbox cannot change permanent MAIN/RIR images")
    return result


def _run_rir(
    transaction: Mapping[str, Any],
    main_pre: Sequence[int],
    main_post: Sequence[int],
    rir_pre: Sequence[int],
    rir_post: Sequence[int],
    result_digest: Any,
) -> Mapping[str, Any]:
    _object(
        transaction,
        "$.transaction",
        (
            "kind",
            "grammar",
            "rationale",
            "evidence_refs",
        ),
    )
    if list(main_pre) != list(main_post):
        _fail("RIR review-only proposal cannot change MAIN")
    result = storage.review_rir_change(
        rir_pre,
        rir_post,
        _string(transaction["rationale"], "$.transaction.rationale"),
        transaction["evidence_refs"],
    )
    _result_must_match(result, result_digest, plannable=False)
    if not result["details"]["review_only_changes"]:
        _fail("RIR review-only proposal must contain a change")
    return result


def _run_vbios(
    transaction: Mapping[str, Any],
    main_pre: Sequence[int],
    main_post: Sequence[int],
    rir_pre: Sequence[int],
    rir_post: Sequence[int],
    target: Mapping[str, Any],
    result_digest: Any,
) -> Mapping[str, Any]:
    keys = (
        "kind",
        "grammar",
        "pre_image",
        "post_image",
        "signature_bundle_sha256",
        "board_binding_sha256",
        "migration_policy_sha256",
        "external_spi_recovery_sha256",
    )
    _object(transaction, "$.transaction", keys)
    if list(main_pre) != list(main_post) or list(rir_pre) != list(rir_post):
        _fail("VBIOS migration is separate from MAIN/RIR storage planes")
    images = {}
    for name in ("pre_image", "post_image"):
        item = transaction[name]
        path = "$.transaction.%s" % name
        _object(item, path, ("sha256", "size_bytes"))
        images[name] = {
            "sha256": str(_digest(item["sha256"], path + ".sha256")),
            "size_bytes": _integer(item["size_bytes"], path + ".size_bytes", 1),
        }
    if images["pre_image"] == images["post_image"]:
        _fail("VBIOS migration pre/post images must differ")
    if target["card"]["spi_rom_sha256"] != images["pre_image"]["sha256"]:
        _fail("VBIOS pre-image differs from the target SPI identity")
    expected = target["expected_post_identity"]
    if expected.get("vbios_sha256") != images["post_image"]["sha256"]:
        _fail("expected post identity does not bind the VBIOS post-image")
    result = {
        "schema": "170hx-xray-vbios-migration-review-v1",
        "grammar": transaction["grammar"],
        "pre_image": images["pre_image"],
        "post_image": images["post_image"],
        "signature_bundle_sha256": str(
            _digest(
                transaction["signature_bundle_sha256"],
                "$.transaction.signature_bundle_sha256",
            )
        ),
        "board_binding_sha256": str(
            _digest(
                transaction["board_binding_sha256"],
                "$.transaction.board_binding_sha256",
            )
        ),
        "migration_policy_sha256": str(
            _digest(
                transaction["migration_policy_sha256"],
                "$.transaction.migration_policy_sha256",
            )
        ),
        "external_spi_recovery_sha256": str(
            _digest(
                transaction["external_spi_recovery_sha256"],
                "$.transaction.external_spi_recovery_sha256",
            )
        ),
        "evidence_stages": {
            "observed": True,
            "representable": True,
            "plannable": True,
            "execution_eligible": False,
            "physically_validated": False,
        },
        "hardware_access_performed": False,
    }
    _result_must_match(result, result_digest)
    return result


def _validate_expected_post(
    value: Any,
    main_post: Sequence[int],
    rir_post: Sequence[int],
    target: Mapping[str, Any],
) -> None:
    keys = (
        "main_sha256",
        "main_idv2",
        "rir_sha256",
        "expected_identity",
        "masked_runtime_conditions",
        "functional_validation_pending",
        "cold_rebase_required",
    )
    _object(value, "$.expected_post_state", keys)
    if _digest(
        value["main_sha256"], "$.expected_post_state.main_sha256"
    ) != crypto.packed_u32le_sha256(main_post):
        _fail("expected post MAIN digest mismatch")
    if _digest(
        value["main_idv2"], "$.expected_post_state.main_idv2"
    ) != crypto.state_id_v2(main_post):
        _fail("expected post MAIN IDV2 mismatch")
    if _digest(
        value["rir_sha256"], "$.expected_post_state.rir_sha256"
    ) != crypto.packed_u32le_sha256(rir_post):
        _fail("expected post RIR digest mismatch")
    if value["expected_identity"] != target["expected_post_identity"]:
        _fail("expected post identity differs from the exact target binding")
    conditions = value["masked_runtime_conditions"]
    if not isinstance(conditions, list):
        _fail("masked_runtime_conditions must be a list")
    seen = set()
    for index, condition in enumerate(conditions):
        path = "$.expected_post_state.masked_runtime_conditions[%d]" % index
        _object(condition, path, ("address", "expected", "mask"))
        address = _word(condition["address"], path + ".address")
        expected = _word(condition["expected"], path + ".expected")
        mask = _word(condition["mask"], path + ".mask")
        if address & 3 or mask == 0 or expected & ~mask:
            _fail("invalid masked runtime condition")
        if address in seen:
            _fail("masked runtime conditions repeat an address")
        seen.add(address)
    if value["functional_validation_pending"] is not True:
        _fail("functional_validation_pending must remain true")
    if value["cold_rebase_required"] is not True:
        _fail("cold_rebase_required must remain true")


def validate_plan(plan: Mapping[str, Any]) -> Dict[str, Any]:
    """Validate one strict v2 plan and replay its tagged storage grammar."""
    top = (
        "schema",
        "canonicalization",
        "created_utc",
        "validity",
        "campaign",
        "intent",
        "target",
        "toolchain",
        "capture_bindings",
        "waveform_binding",
        "planes",
        "transaction",
        "proofs",
        "expected_post_state",
        "authorization_policy",
        "execution_authorized",
    )
    _object(plan, "$", top)
    if plan["schema"] != NATIVE_PLAN_V2_SCHEMA:
        _fail("native-plan-v2 schema mismatch")
    if plan["canonicalization"] != crypto.CANONICALIZATION:
        _fail("native-plan-v2 canonicalization mismatch")
    created = _timestamp(plan["created_utc"], "$.created_utc")
    _object(
        plan["validity"],
        "$.validity",
        (
            "not_before_utc",
            "expires_utc",
            "max_live_capture_age_seconds",
        ),
    )
    not_before = _timestamp(
        plan["validity"]["not_before_utc"], "$.validity.not_before_utc"
    )
    expires = _timestamp(plan["validity"]["expires_utc"], "$.validity.expires_utc")
    if not_before >= expires or created >= expires:
        _fail("plan validity interval is empty or already expired at creation")
    max_age = _integer(
        plan["validity"]["max_live_capture_age_seconds"],
        "$.validity.max_live_capture_age_seconds",
        1,
        3600,
    )
    _object(
        plan["campaign"],
        "$.campaign",
        (
            "campaign_id",
            "route_id",
            "epoch_index",
            "prior_cold_receipt_sha256",
        ),
    )
    _string(plan["campaign"]["campaign_id"], "$.campaign.campaign_id")
    _string(plan["campaign"]["route_id"], "$.campaign.route_id")
    epoch = _integer(plan["campaign"]["epoch_index"], "$.campaign.epoch_index", 0)
    prior = _digest(
        plan["campaign"]["prior_cold_receipt_sha256"],
        "$.campaign.prior_cold_receipt_sha256",
        nullable=True,
    )
    if (epoch == 0 and prior is not None) or (epoch > 0 and prior is None):
        _fail("prior cold receipt presence must match epoch index")
    _object(
        plan["intent"],
        "$.intent",
        (
            "backend_id",
            "backend_version",
            "profile_id",
            "transaction_kind",
            "operation_grammar",
        ),
    )
    for key in ("backend_id", "backend_version", "profile_id"):
        _string(plan["intent"][key], "$.intent.%s" % key)
    kind = plan["intent"]["transaction_kind"]
    if kind not in TRANSACTION_GRAMMARS:
        _fail("intent transaction_kind is unsupported")
    grammar = TRANSACTION_GRAMMARS[kind]
    if plan["intent"]["operation_grammar"] != grammar:
        _fail("intent grammar differs from its typed transaction kind")
    transaction = plan["transaction"]
    if not isinstance(transaction, dict):
        _fail("transaction must be an object")
    if transaction.get("kind") != kind or transaction.get("grammar") != grammar:
        _fail("transaction tag/grammar differs from intent")
    _object(plan["planes"], "$.planes", ("main", "rir"))
    try:
        main_pre, main_post = crypto._validate_plane(
            plan["planes"]["main"], "main", 512
        )
        rir_pre, rir_post = crypto._validate_plane(plan["planes"]["rir"], "rir", 8)
        captured = crypto._validate_target(plan["target"], main_pre, rir_pre)
        crypto._validate_toolchain(plan["toolchain"])
        crypto._validate_capture_bindings(plan["capture_bindings"])
        crypto._validate_waveform(plan["waveform_binding"])
        crypto._validate_authorization_policy(plan["authorization_policy"])
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc
    if captured > created or (created - captured).total_seconds() > max_age:
        _fail("target capture is future-dated or stale at plan creation")
    if (
        plan["waveform_binding"]["glitch"]["campaign_id"]
        != plan["campaign"]["campaign_id"]
    ):
        _fail("waveform campaign ID differs from plan campaign")
    _object(
        plan["proofs"],
        "$.proofs",
        (
            "transaction_result_sha256",
            "storage_policy_sha256",
            "semantic_validator_sha256",
            "complete_image_replay",
            "cross_plane_isolation",
        ),
    )
    result_digest = plan["proofs"]["transaction_result_sha256"]
    _digest(plan["proofs"]["storage_policy_sha256"], "$.proofs.storage_policy_sha256")
    _digest(
        plan["proofs"]["semantic_validator_sha256"],
        "$.proofs.semantic_validator_sha256",
    )
    if plan["proofs"]["complete_image_replay"] is not True:
        _fail("complete_image_replay must be true")
    if plan["proofs"]["cross_plane_isolation"] is not True:
        _fail("cross_plane_isolation must be true")
    if kind in OTP_MAIN_KINDS and any(
        before & ~after for before, after in zip(main_pre, main_post)
    ):
        _fail("MAIN post-image attempts to clear an OTP bit")

    result: Mapping[str, Any]
    maximum_stage: str
    if kind == "ff-append":
        result = _run_ff(
            transaction, main_pre, main_post, rir_pre, rir_post, result_digest
        )
        maximum_stage = "plannable"
    elif kind == "fpf-columns":
        result = _run_fpf(
            transaction, main_pre, main_post, rir_pre, rir_post, result_digest
        )
        maximum_stage = "plannable"
    elif kind in ("iff-prefix", "iff-retarget", "iff-empty-initialize"):
        result = _run_iff(
            transaction, main_pre, main_post, rir_pre, rir_post, result_digest
        )
        maximum_stage = "plannable"
    elif kind == "sw-iff-sandbox":
        result = _run_swiff(
            transaction, main_pre, main_post, rir_pre, rir_post, result_digest
        )
        maximum_stage = "plannable"
    elif kind == "rir-review-only":
        result = _run_rir(
            transaction, main_pre, main_post, rir_pre, rir_post, result_digest
        )
        maximum_stage = "representable"
    elif kind == "vbios-migration":
        result = _run_vbios(
            transaction,
            main_pre,
            main_post,
            rir_pre,
            rir_post,
            plan["target"],
            result_digest,
        )
        maximum_stage = "plannable"
    else:  # pragma: no cover - tag is checked above
        _fail("unsupported transaction kind")
    _validate_expected_post(
        plan["expected_post_state"], main_post, rir_post, plan["target"]
    )
    if plan["execution_authorized"] is not False:
        _fail("immutable native plan must keep execution_authorized=false")
    return {
        "schema": NATIVE_PLAN_V2_SCHEMA,
        "campaign_id": plan["campaign"]["campaign_id"],
        "epoch_index": epoch,
        "transaction_kind": kind,
        "operation_grammar": grammar,
        "pre_idv2": crypto.state_id_v2(main_pre),
        "post_idv2": crypto.state_id_v2(main_post),
        "transaction_result_sha256": typed_result_sha256(result),
        "maximum_evidence_stage": maximum_stage,
        "semantic_correctness": True,
        "policy_authorized": False,
        "execution_eligible": False,
        "physically_validated": False,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


def validate_approval_statement(statement: Mapping[str, Any]) -> Mapping[str, Any]:
    keys = (
        "schema",
        "signature_algorithm",
        "trust_domain",
        "policy_id",
        "policy_sha256",
        "minimum_trust_epoch",
        "plan_schema",
        "plan_sha256",
        "plan_size_bytes",
        "campaign_id",
        "epoch_index",
        "transaction_kind",
        "role",
        "decision",
        "principal_id",
        "key_id",
        "signed_at_utc",
        "approval_expires_utc",
        "review_evidence",
    )
    _object(statement, "$approval", keys)
    if statement["schema"] != APPROVAL_STATEMENT_V2_SCHEMA:
        _fail("approval statement v2 schema mismatch")
    if statement["signature_algorithm"] != "Ed25519":
        _fail("only Ed25519 approvals are supported")
    for key in (
        "trust_domain",
        "policy_id",
        "campaign_id",
        "transaction_kind",
        "principal_id",
    ):
        _string(statement[key], "$approval.%s" % key)
    _digest(statement["policy_sha256"], "$approval.policy_sha256")
    _integer(statement["minimum_trust_epoch"], "$approval.minimum_trust_epoch", 0)
    if statement["plan_schema"] != NATIVE_PLAN_V2_SCHEMA:
        _fail("approval plan_schema mismatch")
    _digest(statement["plan_sha256"], "$approval.plan_sha256")
    _integer(statement["plan_size_bytes"], "$approval.plan_size_bytes", 1)
    _integer(statement["epoch_index"], "$approval.epoch_index", 0)
    if statement["role"] not in crypto.REQUIRED_APPROVAL_ROLES:
        _fail("approval role is not author/independent-reviewer")
    if statement["decision"] != "approve-reviewed-native-plan-v2-intent":
        _fail("approval decision mismatch")
    if (
        not isinstance(statement["key_id"], str)
        or crypto.KEY_ID_RE.fullmatch(statement["key_id"]) is None
    ):
        _fail("approval key_id is not an Ed25519 SPKI identity")
    signed = _timestamp(statement["signed_at_utc"], "$approval.signed_at_utc")
    expires = _timestamp(
        statement["approval_expires_utc"], "$approval.approval_expires_utc"
    )
    if expires <= signed:
        _fail("approval expiry must follow signing time")
    evidence = statement["review_evidence"]
    if not isinstance(evidence, list) or not evidence:
        _fail("approval requires review evidence")
    for index, item in enumerate(evidence):
        path = "$approval.review_evidence[%d]" % index
        _object(item, path, ("media_type", "sha256", "size_bytes"))
        _string(item["media_type"], path + ".media_type")
        _digest(item["sha256"], path + ".sha256")
        _integer(item["size_bytes"], path + ".size_bytes", 1)
    return statement


def approval_signing_preimage(statement: Mapping[str, Any]) -> bytes:
    validate_approval_statement(statement)
    canonical = crypto.canonical_json_bytes(statement)
    return APPROVAL_DOMAIN_V2 + struct.pack(">Q", len(canonical)) + canonical


def make_approval_statement(
    plan_bytes: bytes,
    role: str,
    principal_id: str,
    key_id: str,
    signed_at_utc: str,
    approval_expires_utc: str,
    review_evidence: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    plan = load_plan(plan_bytes)
    validate_plan(plan)
    policy = plan["authorization_policy"]
    statement = {
        "schema": APPROVAL_STATEMENT_V2_SCHEMA,
        "signature_algorithm": "Ed25519",
        "trust_domain": policy["trust_domain"],
        "policy_id": policy["policy_id"],
        "policy_sha256": policy["policy_sha256"],
        "minimum_trust_epoch": policy["minimum_trust_epoch"],
        "plan_schema": NATIVE_PLAN_V2_SCHEMA,
        "plan_sha256": crypto.sha256_hex(plan_bytes),
        "plan_size_bytes": len(plan_bytes),
        "campaign_id": plan["campaign"]["campaign_id"],
        "epoch_index": plan["campaign"]["epoch_index"],
        "transaction_kind": plan["intent"]["transaction_kind"],
        "role": role,
        "decision": "approve-reviewed-native-plan-v2-intent",
        "principal_id": principal_id,
        "key_id": key_id,
        "signed_at_utc": signed_at_utc,
        "approval_expires_utc": approval_expires_utc,
        "review_evidence": copy.deepcopy(list(review_evidence)),
    }
    validate_approval_statement(statement)
    if _timestamp(signed_at_utc, "approval signed") < _timestamp(
        plan["created_utc"], "plan created"
    ):
        _fail("approval cannot predate plan creation")
    if _timestamp(approval_expires_utc, "approval expiry") > _timestamp(
        plan["validity"]["expires_utc"], "plan expiry"
    ):
        _fail("approval cannot outlive plan")
    return statement


def assemble_detached_approval(
    statement: Mapping[str, Any], signature: bytes
) -> Dict[str, Any]:
    validate_approval_statement(statement)
    if not isinstance(signature, bytes) or len(signature) != 64:
        _fail("Ed25519 signature must be exactly 64 bytes")
    return {
        "schema": DETACHED_APPROVAL_V2_SCHEMA,
        "statement": copy.deepcopy(statement),
        "signature_algorithm": "Ed25519",
        "signature_base64": base64.b64encode(signature).decode("ascii"),
    }


def _load_detached(data: bytes) -> Tuple[Mapping[str, Any], bytes]:
    try:
        approval = crypto.load_canonical_json(data, DETACHED_APPROVAL_V2_SCHEMA)
    except crypto.NativePlanError as exc:
        raise NativePlanV2Error(str(exc)) from exc
    _object(
        approval,
        "$detached",
        (
            "schema",
            "statement",
            "signature_algorithm",
            "signature_base64",
        ),
    )
    if approval["signature_algorithm"] != "Ed25519":
        _fail("detached approval algorithm mismatch")
    statement = approval["statement"]
    validate_approval_statement(statement)
    try:
        signature = base64.b64decode(approval["signature_base64"], validate=True)
    except (binascii.Error, TypeError, ValueError) as exc:
        raise NativePlanV2Error("detached signature is not canonical base64") from exc
    if (
        len(signature) != 64
        or base64.b64encode(signature).decode("ascii") != approval["signature_base64"]
    ):
        _fail("detached Ed25519 signature has invalid encoding/length")
    return statement, signature


def _verdict(status: str, reasons: Sequence[str]) -> Dict[str, Any]:
    return {"status": status, "reasons": list(reasons)}


def verify_authorization(
    plan_bytes: bytes,
    approval_documents: Sequence[bytes],
    root_bytes: bytes,
    keyset_bytes: bytes,
    trusted_root_sha256: str,
    now: Optional[datetime.datetime] = None,
    minimum_seen_epoch: Optional[int] = None,
    retained_epoch: Optional[int] = None,
    retained_keyset_sha256: Optional[str] = None,
    retained_trust_domain: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify v2 intent and approvals while always denying live execution."""
    now = now or crypto.utc_now()
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        _fail("verification time must be timezone-aware")
    now = now.astimezone(datetime.timezone.utc)
    semantic_errors = []
    plan = None
    try:
        plan = load_plan(plan_bytes)
        validate_plan(plan)
    except crypto.NativePlanError as exc:
        semantic_errors.append(str(exc))
    semantic = _verdict("PASS" if not semantic_errors else "FAIL", semantic_errors)

    trust_errors = []
    try:
        pin = str(_digest(trusted_root_sha256, "trusted_root_sha256"))
    except crypto.NativePlanError as exc:
        trust_errors.append(str(exc))
        pin = ""
    actual_root = crypto.sha256_hex(root_bytes)
    if actual_root != pin:
        trust_errors.append("trust root differs from independently pinned digest")
    root = keyset = None
    try:
        root = crypto.load_canonical_json(root_bytes, crypto.TRUST_ROOT_SCHEMA)
        keyset = crypto.load_canonical_json(keyset_bytes, crypto.TRUST_KEYSET_SCHEMA)
        crypto.validate_trust_root(root)
        crypto.validate_trust_keyset(keyset)
        if root["trust_domain"] != keyset["trust_domain"]:
            trust_errors.append("root/keyset trust domains differ")
        if root["trusted_keyset_sha256"] != crypto.sha256_hex(keyset_bytes):
            trust_errors.append("keyset is not root-pinned")
        minimum = root["minimum_keyset_epoch"]
        if minimum_seen_epoch is not None:
            minimum = max(
                minimum, _integer(minimum_seen_epoch, "minimum_seen_epoch", 0)
            )
        if keyset["epoch"] < minimum:
            trust_errors.append("keyset epoch rollback")
        trust_errors.extend(crypto.keyset_continuity_errors(
            keyset, keyset_bytes, retained_epoch, retained_keyset_sha256,
            retained_trust_domain,
        ))
        if not (
            _timestamp(root["valid_from_utc"], "root start")
            <= now
            < _timestamp(root["expires_utc"], "root expiry")
        ):
            trust_errors.append("trust root is not currently valid")
        if not (
            _timestamp(keyset["valid_from_utc"], "keyset start")
            <= now
            < _timestamp(keyset["expires_utc"], "keyset expiry")
        ):
            trust_errors.append("trust keyset is not currently valid")
    except crypto.NativePlanError as exc:
        trust_errors.append(str(exc))

    trusted_keys = (
        {item["key_id"]: item for item in keyset.get("keys", [])}
        if isinstance(keyset, dict)
        else {}
    )
    revocations = (
        {item["key_id"]: item for item in keyset.get("revocations", [])}
        if isinstance(keyset, dict)
        else {}
    )
    approval_results = []
    crypto_errors = []
    for index, raw in enumerate(approval_documents):
        item_result: Dict[str, Any] = {"index": index, "verified": False, "errors": []}
        try:
            statement, signature = _load_detached(raw)
            key = trusted_keys.get(statement["key_id"])
            if key is None:
                _fail("approval key is not trusted")
            if key["principal_id"] != statement["principal_id"]:
                _fail("approval principal differs from trusted key owner")
            if statement["role"] not in key["roles"]:
                _fail("approval role is not allowed for key")
            der = base64.b64decode(key["spki_der_base64"], validate=True)
            crypto.verify_ed25519_spki_der(
                der, approval_signing_preimage(statement), signature
            )
            signed = _timestamp(statement["signed_at_utc"], "approval signed")
            approval_expiry = _timestamp(
                statement["approval_expires_utc"], "approval expiry"
            )
            key_start = _timestamp(key["not_before_utc"], "key start")
            key_expiry = _timestamp(key["expires_utc"], "key expiry")
            if (
                not key_start <= signed < key_expiry
                or not key_start <= now < key_expiry
            ):
                _fail("approval/key validity interval mismatch")
            if not signed <= now < approval_expiry:
                _fail("approval is not currently valid")
            revoked = revocations.get(statement["key_id"])
            if revoked is not None and now >= _timestamp(
                revoked["effective_utc"], "revocation"
            ):
                _fail("approval key is revoked")
            item_result.update(
                {
                    "verified": True,
                    "role": statement["role"],
                    "principal_id": statement["principal_id"],
                    "key_id": statement["key_id"],
                    "statement": statement,
                }
            )
        except (crypto.NativePlanError, binascii.Error, TypeError, ValueError) as exc:
            item_result["errors"].append(str(exc))
            crypto_errors.append("approval %d: %s" % (index, exc))
        approval_results.append(item_result)
    if not approval_documents:
        crypto_errors.append("no detached approvals supplied")
    cryptographic = _verdict(
        "PASS" if approval_results and not crypto_errors else "FAIL", crypto_errors
    )
    verified = [item for item in approval_results if item["verified"]]
    review_errors = []
    for role in crypto.REQUIRED_APPROVAL_ROLES:
        if len([item for item in verified if item["role"] == role]) != 1:
            review_errors.append("requires exactly one verified %s" % role)
    if len({item.get("key_id") for item in verified}) != len(verified):
        review_errors.append("approval keys are not distinct")
    if len({item.get("principal_id") for item in verified}) != len(verified):
        review_errors.append("approval principals are not distinct")
    independent = _verdict("PASS" if not review_errors else "FAIL", review_errors)

    authorization_errors = list(trust_errors)
    if semantic["status"] != "PASS":
        authorization_errors.append("semantic correctness did not pass")
    if cryptographic["status"] != "PASS":
        authorization_errors.append("cryptographic validity did not pass")
    if independent["status"] != "PASS":
        authorization_errors.append("independent review did not pass")
    if isinstance(plan, dict) and isinstance(keyset, dict):
        policy = plan["authorization_policy"]
        if policy["trust_domain"] != keyset["trust_domain"]:
            authorization_errors.append("plan trust domain differs from keyset")
        if keyset["epoch"] < policy["minimum_trust_epoch"]:
            authorization_errors.append("keyset epoch is below plan minimum")
        policies = [
            item
            for item in keyset["policies"]
            if item["policy_id"] == policy["policy_id"]
        ]
        if (
            len(policies) != 1
            or policies[0]["policy_sha256"] != policy["policy_sha256"]
        ):
            authorization_errors.append("plan policy is not exactly trusted")
        if not (
            _timestamp(plan["validity"]["not_before_utc"], "plan start")
            <= now
            < _timestamp(plan["validity"]["expires_utc"], "plan expiry")
        ):
            authorization_errors.append("plan is not currently valid")
        for item in verified:
            statement = item["statement"]
            expected = {
                "trust_domain": policy["trust_domain"],
                "policy_id": policy["policy_id"],
                "policy_sha256": policy["policy_sha256"],
                "minimum_trust_epoch": policy["minimum_trust_epoch"],
                "plan_schema": NATIVE_PLAN_V2_SCHEMA,
                "plan_sha256": crypto.sha256_hex(plan_bytes),
                "plan_size_bytes": len(plan_bytes),
                "campaign_id": plan["campaign"]["campaign_id"],
                "epoch_index": plan["campaign"]["epoch_index"],
                "transaction_kind": plan["intent"]["transaction_kind"],
            }
            for key, expected_value in expected.items():
                if statement.get(key) != expected_value:
                    authorization_errors.append(
                        "%s approval binding differs at %s" % (item["role"], key)
                    )
            if _timestamp(statement["signed_at_utc"], "approval signed") < _timestamp(
                plan["created_utc"], "plan created"
            ):
                authorization_errors.append("%s approval predates plan" % item["role"])
            if _timestamp(
                statement["approval_expires_utc"], "approval expiry"
            ) > _timestamp(plan["validity"]["expires_utc"], "plan expiry"):
                authorization_errors.append("%s approval outlives plan" % item["role"])
    else:
        authorization_errors.append("plan/trust data unavailable")
    authorization = _verdict(
        "PASS" if not authorization_errors else "FAIL", authorization_errors
    )
    execution = _verdict(
        "FAIL",
        [
            "offline policy authorization is not exact-current execution eligibility",
            "kernel ownership, durable poison journal and per-command revalidation are absent",
            "held glitch and electrically qualified waveform are not live-attested",
            "typed plane has not completed cold-reproduced physical qualification",
        ],
    )
    physical = _verdict(
        "FAIL",
        [
            "functional validation, repeated cold boots and independent reproduction are pending"
        ],
    )
    return {
        "schema": VERIFICATION_V2_SCHEMA,
        "verified_at_utc": now.isoformat(),
        "plan_sha256": crypto.sha256_hex(plan_bytes),
        "trust_root_sha256": actual_root,
        "trusted_root_sha256": pin,
        "trust_keyset_sha256": crypto.sha256_hex(keyset_bytes),
        "verdicts": {
            "cryptographic_validity": cryptographic,
            "semantic_correctness": semantic,
            "independent_approval": independent,
            "policy_authorization": authorization,
            "execution_eligibility": execution,
            "physical_validation": physical,
        },
        "approvals": approval_results,
        "execution_authorized": False,
        "hardware_access_performed": False,
    }


__all__ = [
    "APPROVAL_STATEMENT_V2_SCHEMA",
    "DETACHED_APPROVAL_V2_SCHEMA",
    "NATIVE_PLAN_V2_SCHEMA",
    "NativePlanV2Error",
    "TRANSACTION_GRAMMARS",
    "approval_signing_preimage",
    "assemble_detached_approval",
    "load_plan",
    "make_approval_statement",
    "typed_result_sha256",
    "validate_approval_statement",
    "validate_plan",
    "verify_authorization",
]
