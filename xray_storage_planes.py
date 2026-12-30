# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hardware-inert, typed GA100 storage-plane planning contracts.

The module intentionally contains no device discovery, BAR mapping, controller
register, GPIO, PMBus, ioctl, or OTP-command primitive.  It can only validate
complete caller-supplied images and produce review artifacts.  Each storage
plane has a different grammar and policy; there is no generic row or MMIO
writer hiding underneath them.

All returned artifacts deny authority and hardware eligibility.  In
particular, ``plannable`` means only that an offline transformation satisfies
this grammar.  It does not mean that the transformation is correct for a card,
safe to execute, reviewed, authorized, electrically qualified, or recoverable.
"""

import hashlib
import struct
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional, Tuple, cast

MAIN_ROWS = 512
RIR_ROWS = 8
U32_MAX = 0xFFFFFFFF
IFF_TYPE_BIT = 0x20
IFF_OPCODE_MASK = 0x1F

RESULT_SCHEMA = "170hx-xray-typed-storage-result-v1"
FF_GRAMMAR = "xray-blank-row-ff-append-v1"
FPF_GRAMMAR = "xray-typed-fpf-columns-v1"
IFF_GRAMMAR = "xray-typed-iff-replacement-v1"
IFF_PREFIX_GRAMMAR = "xray-typed-iff-prefix-v1"
IFF_RETARGET_GRAMMAR = "xray-typed-iff-retarget-v1"
SWIFF_GRAMMAR = "xray-volatile-sw-iff-sandbox-v1"
RIR_GRAMMAR = "xray-rir-review-only-v1"


class StoragePlaneError(ValueError):
    """Malformed input to a typed, hardware-inert storage-plane grammar."""


def _require(condition, message):
    if not condition:
        raise StoragePlaneError(message)


def _u32(value, label):
    _require(
        isinstance(value, int) and not isinstance(value, bool)
        and 0 <= value <= U32_MAX,
        f"{label} must be a u32",
    )
    return value


def _count(value, label):
    _require(
        isinstance(value, int) and not isinstance(value, bool) and value >= 0,
        f"{label} must be a non-negative integer",
    )
    return value


def _words(values, count, label):
    _require(isinstance(values, (list, tuple)), f"{label} must be a sequence")
    _require(len(values) == count, f"{label} must contain exactly {count} words")
    return [_u32(value, f"{label}[{index}]")
            for index, value in enumerate(values)]


def _packed_words(values):
    return struct.pack(f"<{len(values)}I", *values)


def words_sha256(values):
    """Return the SHA-256 of a sequence's canonical packed-u32le bytes."""
    values = list(values)
    for index, value in enumerate(values):
        _u32(value, f"values[{index}]")
    return hashlib.sha256(_packed_words(values)).hexdigest()


def _sha256(value, label):
    _require(
        isinstance(value, str) and len(value) == 64
        and all(character in "0123456789abcdef" for character in value),
        f"{label} must be a lowercase SHA-256 hex digest",
    )
    return value


def _text(value, label):
    _require(isinstance(value, str) and value.strip(), f"{label} must be non-empty text")
    return value


def _hex32(value):
    return f"0x{_u32(value, 'hex value'):08x}"


def _result(plane, grammar, observed, representable, plannable,
            details=None, blockers=None, warnings=None):
    observed = bool(observed)
    representable = bool(representable)
    plannable = bool(plannable)
    _require(not representable or observed,
             "representable cannot precede observed in the evidence stages")
    _require(not plannable or representable,
             "plannable cannot precede representable in the evidence stages")
    return {
        "schema": RESULT_SCHEMA,
        "plane": plane,
        "grammar": grammar,
        "authority": False,
        "authority_reason": (
            "offline structural result only; it is not correctness, review, "
            "authorization, hardware eligibility, or permission to execute"
        ),
        "hardware_access_performed": False,
        "evidence_stages": {
            "observed": observed,
            "representable": representable,
            "plannable": plannable,
            "execution_eligible": False,
            "physically_validated": False,
        },
        "details": {} if details is None else details,
        "blockers": [] if blockers is None else list(blockers),
        "warnings": [] if warnings is None else list(warnings),
    }


def _semantic_refusal(plane, grammar, observed, representable, blockers,
                      details=None, warnings=None):
    return _result(
        plane, grammar, observed, representable, False,
        details=details, blockers=blockers, warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Blank-row FF append
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FFRecordIntent:
    """One logical FF last-wins record, with no caller-selected physical row."""

    chain: int
    block: int
    data: int
    intent_id: str


@dataclass(frozen=True)
class FFWindowDescriptor:
    """Exact-current descriptor binding for the shared FF/IFF interval."""

    fuseless_start: int
    fuseless_end: int
    iff_start: int
    image_sha256: str
    source: str


@dataclass(frozen=True)
class FFReservePolicy:
    """Named, hard FF tail reserves.  A warning-only reserve is not accepted."""

    boot_buffer_rows: int = 0
    correction_rows: int = 0
    recovery_rows: int = 0
    sm_redisable_rows: int = 0
    revert_tail_rows: int = 0

    def total(self):
        values = (
            (self.boot_buffer_rows, "boot_buffer_rows"),
            (self.correction_rows, "correction_rows"),
            (self.recovery_rows, "recovery_rows"),
            (self.sm_redisable_rows, "sm_redisable_rows"),
            (self.revert_tail_rows, "revert_tail_rows"),
        )
        return sum(_count(value, label) for value, label in values)

    def as_dict(self):
        return {
            "boot_buffer_rows": self.boot_buffer_rows,
            "correction_rows": self.correction_rows,
            "recovery_rows": self.recovery_rows,
            "sm_redisable_rows": self.sm_redisable_rows,
            "revert_tail_rows": self.revert_tail_rows,
            "total_rows": self.total(),
        }


def encode_ff_record(intent):
    """Encode only a typed logical FF intent; physical row selection is separate."""
    _require(isinstance(intent, FFRecordIntent), "FF intent has the wrong type")
    _text(intent.intent_id, "FF intent_id")
    _require(
        isinstance(intent.chain, int) and not isinstance(intent.chain, bool)
        and intent.chain in (1, 2, 4, 8, 16),
        "FF chain must be a supported one-hot value",
    )
    _require(
        isinstance(intent.block, int) and not isinstance(intent.block, bool)
        and 0 <= intent.block <= 0x3FF,
        "FF block must fit 10 bits",
    )
    _require(
        isinstance(intent.data, int) and not isinstance(intent.data, bool)
        and 0 <= intent.data <= 0xFFFF,
        "FF data must fit 16 bits",
    )
    return (intent.data << 16) | (intent.block << 6) | intent.chain


def _validate_ff_descriptor(image, descriptor):
    _require(isinstance(descriptor, FFWindowDescriptor),
             "FF descriptor has the wrong type")
    _require(0 <= descriptor.fuseless_start <= descriptor.fuseless_end < MAIN_ROWS,
             "FF descriptor bounds are invalid")
    _require(descriptor.fuseless_start <= descriptor.iff_start <= descriptor.fuseless_end + 1,
             "FF descriptor iff_start is outside the shared interval")
    _sha256(descriptor.image_sha256, "FF descriptor image_sha256")
    _text(descriptor.source, "FF descriptor source")
    if words_sha256(image) != descriptor.image_sha256:
        return "complete MAIN image digest does not match the descriptor"
    observed_iff = descriptor.fuseless_end + 1
    for row in range(descriptor.fuseless_start, descriptor.fuseless_end + 1):
        word = image[row]
        if word != U32_MAX and word & IFF_TYPE_BIT:
            observed_iff = row
            break
    if observed_iff != descriptor.iff_start:
        return "descriptor IFF start does not match replay of the complete image"
    return None


def _replay_ff(image, descriptor):
    logical = {}
    records = []
    frontier = descriptor.fuseless_start
    for row in range(descriptor.fuseless_start, descriptor.iff_start):
        word = image[row]
        if word != 0:
            frontier = row + 1
        if word in (0, U32_MAX):
            continue
        if word & IFF_TYPE_BIT:
            raise StoragePlaneError("IFF type word appeared before the verified boundary")
        chain = word & IFF_OPCODE_MASK
        block = (word >> 6) & 0x3FF
        data = (word >> 16) & 0xFFFF
        if chain not in (0, 1, 2, 4, 8, 16, 0x1F):
            raise StoragePlaneError(
                f"unsupported non-one-hot FF chain 0x{chain:02x} at row {row}"
            )
        record = {
            "row": row, "word": _hex32(word), "chain": chain,
            "block": block, "data": _hex32(data),
        }
        if chain == 0:
            record["effect"] = "null"
        elif chain == 0x1F:
            record["effect"] = "invalidated"
        else:
            record["effect"] = "last-wins"
            logical[(chain, block)] = data
        records.append(record)
    return logical, records, frontier


def plan_ff_append(main_words, descriptor, intents, reserve_policy,
                   inert_then_arm=False):
    """Allocate typed FF records only onto the contiguous blank append frontier.

    ``inert_then_arm`` represents two independently reviewed irreversible
    transitions per record.  It never promotes the result to hardware
    eligibility and refuses a zero inert word.
    """
    image = _words(main_words, MAIN_ROWS, "MAIN image")
    _require(isinstance(reserve_policy, FFReservePolicy),
             "FF reserve policy has the wrong type")
    _require(isinstance(inert_then_arm, bool), "inert_then_arm must be boolean")
    descriptor_error = _validate_ff_descriptor(image, descriptor)
    descriptor_details = {
        "fuseless_start": descriptor.fuseless_start,
        "fuseless_end": descriptor.fuseless_end,
        "iff_start": descriptor.iff_start,
        "source": descriptor.source,
        "image_sha256": descriptor.image_sha256,
    }
    if descriptor_error:
        return _semantic_refusal(
            "ff-append", FF_GRAMMAR, True, False, [descriptor_error],
            details={"descriptor": descriptor_details},
        )
    _require(isinstance(intents, (list, tuple)) and intents,
             "FF append requires at least one typed intent")
    logical, decoded, frontier = _replay_ff(image, descriptor)
    encoded = []
    seen = set()
    for index, intent in enumerate(intents):
        word = encode_ff_record(intent)
        key = (intent.chain, intent.block)
        _require(key not in seen, "FF intents repeat one logical chain/block")
        seen.add(key)
        if logical.get(key) == intent.data:
            return _semantic_refusal(
                "ff-append", FF_GRAMMAR, True, True,
                [f"intent {intent.intent_id} is a logical no-op and would waste OTP capacity"],
                details={"descriptor": descriptor_details, "frontier": frontier},
            )
        inert_word = word & ~IFF_OPCODE_MASK
        if inert_then_arm and inert_word == 0:
            return _semantic_refusal(
                "ff-append", FF_GRAMMAR, True, True,
                [f"intent {intent.intent_id} has a zero inert phase"],
                details={"descriptor": descriptor_details, "frontier": frontier},
            )
        encoded.append((intent, word, inert_word))

    reserve = reserve_policy.total()
    available = descriptor.iff_start - frontier
    needed = len(encoded) + reserve
    if available < needed:
        return _semantic_refusal(
            "ff-append", FF_GRAMMAR, True, True,
            ["blank append capacity is smaller than intents plus hard reserves"],
            details={
                "descriptor": descriptor_details, "frontier": frontier,
                "available_rows": available, "required_rows": needed,
                "reserve_policy": reserve_policy.as_dict(),
            },
        )
    targets = list(range(frontier, frontier + len(encoded)))
    if any(image[row] != 0 for row in targets):
        return _semantic_refusal(
            "ff-append", FF_GRAMMAR, True, True,
            ["derived append target is not physically blank"],
            details={"descriptor": descriptor_details, "frontier": frontier},
        )

    post = list(image)
    operations = []
    after_logical = dict(logical)
    for index, (row, encoded_item) in enumerate(zip(targets, encoded)):
        intent, word, inert_word = encoded_item
        post[row] = word
        after_logical[(intent.chain, intent.block)] = intent.data
        operation = {
            "index": index,
            "operation": "append-typed-ff-record",
            "intent_id": intent.intent_id,
            "row": row,
            "expected_blank_word": _hex32(0),
            "final_word": _hex32(word),
            "logical_record": {
                "chain": intent.chain, "block": intent.block,
                "data": _hex32(intent.data),
                "previous_data": (
                    None if logical.get((intent.chain, intent.block)) is None
                    else _hex32(logical[(intent.chain, intent.block)])
                ),
            },
        }
        if inert_then_arm:
            operation["transaction_model"] = "inert-then-arm-review-only"
            operation["phases"] = [
                {
                    "phase": "inert", "expected_before": _hex32(0),
                    "after": _hex32(inert_word),
                    "semantic": "chain-zero record is not active",
                },
                {
                    "phase": "arm", "expected_before": _hex32(inert_word),
                    "one_bits_delta": _hex32(intent.chain),
                    "after": _hex32(word),
                    "semantic": "activate only the typed one-hot chain",
                },
            ]
        else:
            operation["transaction_model"] = "single-final-word-review-only"
        operations.append(operation)

    replay_after, _, frontier_after = _replay_ff(post, descriptor)
    _require(replay_after == after_logical, "internal FF replay mismatch")
    reserve_start = frontier_after
    reserve_end = reserve_start + reserve - 1 if reserve else None
    details = {
        "descriptor": descriptor_details,
        "base_sha256": words_sha256(image),
        "post_sha256": words_sha256(post),
        "frontier_before": frontier,
        "frontier_after": frontier_after,
        "decoded_prefix_records": decoded,
        "operations": operations,
        "reserve_policy": reserve_policy.as_dict(),
        "reserved_contiguous_rows": (
            [] if not reserve else [reserve_start, reserve_end]
        ),
        "blank_rows_after_reserve": descriptor.iff_start - frontier_after - reserve,
        "inert_then_arm": inert_then_arm,
    }
    return _result("ff-append", FF_GRAMMAR, True, True, True, details=details,
                   warnings=[
                       "offline allocation does not qualify either irreversible pulse"
                       if inert_then_arm else
                       "offline allocation does not qualify an irreversible pulse"
                   ])


# ---------------------------------------------------------------------------
# Conventional / FPF columns
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FPFAction:
    """A named field action; callers cannot supply row/bit coordinates."""

    field_id: str
    action: str
    intent_id: str


def _coords(*values):
    return tuple((row, bit) for row, bit in values)


# Coordinate roles are deliberately explicit.  The neighboring columns have
# direct names/coordinates, but their high-level sense is not uniformly
# proven.  They are therefore called ``adjacent`` here, while a per-policy
# label records whether the current evidence calls the column a control or a
# proposed control/undo.  RCHK closure never silently promotes that label into
# a semantic or execution claim.
_FPF_FIELD_POLICY_DATA = {
    "OPT_SM_TTU_EN": {
        "primary": _coords((2, 20), (3, 20)),
        "adjacent": _coords((2, 21), (3, 21)),
        "adjacent_semantic": "named-control; functional sense not proven here",
        "rchk_roles": ("primary", "adjacent"),
        "evidence": "typed rows 2/3 bit-20 and bit-21 relationship",
    },
    "OPT_SM_SPEED_SELECT_DP": {
        "primary": _coords((6, 26), (7, 26)),
        "adjacent": _coords((6, 27), (7, 27)),
        "adjacent_semantic": "named-control; proposed undo behavior is unproven",
        "rchk_roles": ("primary", "adjacent"),
        "evidence": "named DP selector and adjacent named-control column",
    },
    "OPT_ECC_EN": {
        "primary": _coords((6, 28), (7, 28)),
        "adjacent": _coords((6, 29), (7, 29)),
        "adjacent_semantic": "named-control; polarity and sufficiency unproven",
        "rchk_roles": ("primary", "adjacent"),
        "evidence": "typed ECC data and adjacent named-control columns on rows 6/7",
    },
    "OPT_ROW_REMAPPER_EN": {
        "primary": _coords((48, 5), (49, 5)),
        "adjacent": (),
        "adjacent_semantic": "none asserted",
        "rchk_roles": ("primary",),
        "evidence": "direct rows 48/49 bit-5 pair; no adjacent role asserted",
    },
    "OPT_OPENGL_EN": {
        "primary": _coords((6, 18), (7, 18)),
        "adjacent": _coords((6, 19), (7, 19)),
        "adjacent_semantic": "named-control; functional sense not proven here",
        "rchk_roles": ("primary", "adjacent"),
        "evidence": "typed OpenGL data and adjacent control columns on rows 6/7",
    },
    "OPT_VGX_EN": {
        "primary": _coords((22, 19), (23, 19)),
        "adjacent": _coords((22, 20), (23, 20)),
        "adjacent_semantic": "named-control; functional sense not proven here",
        "rchk_roles": ("primary", "adjacent"),
        "evidence": "typed VGX data and adjacent control columns on rows 22/23",
    },
}
FPF_FIELD_POLICIES = MappingProxyType({
    field_id: MappingProxyType(policy)
    for field_id, policy in _FPF_FIELD_POLICY_DATA.items()
})

# Native-target review is deliberately separate from typed FPF placement.  The
# targets are the console v2 proposal, not proof of isolated cold behavior or
# of a working ECC/DP/graphics datapath.  A reviewer sees the physical and
# loaded senses independently; a physical target alone is never called done.
_NATIVE_COLUMN_TARGET_DATA = {
    "OPT_ECC_EN": ("ecc", 1, "primary", 0x00820228),
    "OPT_ROW_REMAPPER_EN": ("ecc", 1, "primary", 0x0082102C),
    "OPT_SM_TTU_EN": ("ecc", 0, "adjacent", 0x00820168),
    "OPT_SM_SPEED_SELECT_DP": ("dp", 0, "adjacent", 0x00820224),
    "OPT_OPENGL_EN": ("opengl", 1, "primary", 0x00820200),
    "OPT_VGX_EN": ("vgx", 1, "primary", 0x00820510),
}
NATIVE_COLUMN_TARGETS = MappingProxyType(_NATIVE_COLUMN_TARGET_DATA)
NATIVE_COLUMN_REVIEW_GRAMMAR = "xray-native-column-target-review-v1"

FPF_ACTION_ROLE = {
    "assert-primary": "primary",
    "assert-adjacent": "adjacent",
}


def _column(row, bit):
    return row * 32 + bit


def _decode_rir_targets(rir_words):
    rir = _words(rir_words, RIR_ROWS, "RIR image")
    records = []
    for row, word in enumerate(rir):
        for half, shift in enumerate((0, 16)):
            value = (word >> shift) & 0xFFFF
            records.append({
                "rir_row": row,
                "half": half,
                "word": f"0x{value:04x}",
                "valid": bool(value & 1),
                "target_column": (value >> 2) if value & 1 else None,
            })
    return rir, records


def _native_option_value(readouts, field_id):
    """Use explicit live readouts; never substitute a physical-row inference."""
    aliases = (field_id, "NV_FUSE_" + field_id)
    values = [readouts[name] for name in aliases if name in readouts]
    if not values or any(type(value) is not int or value not in (0, 1)
                         for value in values) or len(set(values)) != 1:
        return None
    return values[0]


def review_native_column_targets(column_words, rir_words, live_readouts,
                                 active_iff_start, features=("ecc", "dp", "opengl", "vgx")):
    """Review console-v2 native column targets against complete supplied images.

    The result is hardware inert and cannot authorize a burn.  A missing live
    readout, uncertain IFF suffix, ECC subrevision, or RIR conflict is a
    blocker; no default-zero or optimistic physical-to-live inference exists.
    """
    base = _words(column_words, MAIN_ROWS, "native column MAIN image")
    rir, rir_records = _decode_rir_targets(rir_words)
    _require(isinstance(live_readouts, Mapping),
             "native column live_readouts must be a mapping")
    _require(isinstance(features, (list, tuple)) and features,
             "native column features must be a non-empty sequence")
    _require(all(isinstance(feature, str) for feature in features)
             and len(set(features)) == len(features)
             and all(feature in ("ecc", "dp", "opengl", "vgx") for feature in features),
             "native column features contain a duplicate or unknown feature")
    _require(type(active_iff_start) is int
             and 0 <= active_iff_start <= MAIN_ROWS,
             "native column active_iff_start must be 0..512")
    try:
        iff_records = _decode_iff_stream(base[active_iff_start:], active_iff_start)
        iff_error = None
    except StoragePlaneError as exc:
        iff_records = []
        iff_error = str(exc)
    # SET_FIELD cannot be mapped to these register addresses here.
    field_reviews = []
    feature_blockers: Dict[str, List[str]] = {feature: [] for feature in features}
    if iff_error is not None:
        for feature in features:
            feature_blockers[feature].append("IFF suffix cannot be decoded: " + iff_error)
    elif any(record["active"] and record["operation"] == "set-field"
             for record in iff_records):
        for feature in features:
            feature_blockers[feature].append(
                "active SET_FIELD effect is not resolved against the target register")
    if "ecc" in features:
        physical_subrevision = (
            (((base[16] | base[17]) >> 31) & 1)
            | (((base[18] | base[19]) & 7) << 1)
        )
        live_subrevision = live_readouts.get(
            "NV_FUSE_OPT_SUBREVISION", live_readouts.get("subrevision")
        )
        if type(live_subrevision) is not int or not 0 <= live_subrevision <= 15:
            feature_blockers["ecc"].append("missing or invalid live subrevision")
        elif live_subrevision != physical_subrevision:
            feature_blockers["ecc"].append("physical/live subrevision differs")
        elif physical_subrevision < 1:
            feature_blockers["ecc"].append(
                "post-ECO ECC prerequisite subrevision >= 1 is absent")
    else:
        physical_subrevision = None

    for field_id, (feature, target, burn_role, address) in NATIVE_COLUMN_TARGETS.items():
        if feature not in features:
            continue
        policy = FPF_FIELD_POLICIES[field_id]
        primary = policy["primary"]
        adjacent = policy["adjacent"]
        relevant = tuple(zip(primary, adjacent)) if adjacent else tuple((x, None) for x in primary)
        raw_copies = []
        for primary_coord, adjacent_coord in relevant:
            row, bit = primary_coord
            data = (base[row] >> bit) & 1
            undo = ((base[adjacent_coord[0]] >> adjacent_coord[1]) & 1
                    if adjacent_coord is not None else 0)
            raw_copies.append((data, undo))
        copies_agree = len(set(raw_copies)) == 1
        physical = (raw_copies[0][0] & ~raw_copies[0][1]
                    if copies_agree else None)
        live = _native_option_value(live_readouts, field_id)
        blockers = []
        refusal = []
        if not copies_agree:
            refusal.append("primary/redundant copies disagree; no retry inferred")
        if live is None:
            blockers.append("missing, invalid, or conflicting live option readout")
        elif physical is not None and live != physical:
            blockers.append("physical/live option senses differ")
        if target == 1 and raw_copies[0][1]:
            refusal.append("adjacent control/undo is asserted; data bit cannot reach target")
        burn_coords = policy[burn_role]
        burn_before = [((base[row] >> bit) & 1) for row, bit in burn_coords]
        if physical != target and any(burn_before):
            refusal.append("selected burn column already asserted without target effect")
        protected = {_column(row, bit) for role in policy["rchk_roles"]
                     for row, bit in policy[role]}
        collisions = [record for record in rir_records
                      if record["valid"] and record["target_column"] in protected]
        if collisions:
            blockers.append("RIR targets a data/control/undo column")
        if iff_error is None and not any(record["active"]
                                         and record["operation"] == "set-field"
                                         for record in iff_records):
            # Start from the desired native target, as a counterfactual, then
            # ask whether the already-burned IFF suffix would override it.
            state = (U32_MAX, target)
            for record in iff_records:
                if not record["active"] or record.get("address") != _hex32(address):
                    continue
                if record["operation"] == "write-dword":
                    state = (U32_MAX, int(record["value"], 16))
                elif record["operation"] == "modify-dword":
                    known, value = state
                    and_mask = int(record["and_mask"], 16)
                    or_mask = int(record["or_mask"], 16)
                    state = ((known & and_mask) | (~and_mask & U32_MAX) | or_mask,
                             (value & and_mask) | or_mask)
            if not (state[0] & 1) or (state[1] & 1) != target:
                blockers.append("existing IFF stream conflicts with native target")
        status = ("refused" if refusal else "blocked" if blockers
                  else "at-target" if physical == target else "review-candidate")
        field_reviews.append({
            "field_id": field_id,
            "feature": feature,
            "target_register_mmio": _hex32(address),
            "target_option_bit": target,
            "physical_option_bit": physical,
            "live_option_bit": live,
            "primary_redundant_data_undo": [list(value) for value in raw_copies],
            "burn_role": burn_role,
            "burn_columns": [_column(row, bit) for row, bit in burn_coords],
            "rchk_columns": sorted(protected),
            "rir_collisions": collisions,
            "status": status,
            "field_refusals": refusal,
            "field_blockers": blockers,
        })

    # Native remapping is proposed only with physically present or separately
    # reviewable ECC and an unasserted ECC control/undo bit.  A software ECC
    # override does not satisfy this irreversible dependency.
    if "ecc" in features:
        by_name = {field["field_id"]: field for field in field_reviews}
        remap = by_name["OPT_ROW_REMAPPER_EN"]
        ecc = by_name["OPT_ECC_EN"]
        ecc_undo = bool((base[6] | base[7]) & (1 << 29))
        if remap["status"] not in ("at-target", "refused"):
            if ecc_undo:
                remap["field_refusals"].append(
                    "ECC control/undo is asserted; remapper could break software ECC")
                remap["status"] = "refused"
            elif ecc["status"] not in ("at-target", "review-candidate"):
                remap["field_refusals"].append(
                    "ECC is neither physically on nor an unblocked candidate")
                remap["status"] = "refused"
    for feature in features:
        feature_fields = [field for field in field_reviews if field["feature"] == feature]
        if any(field["field_blockers"] for field in feature_fields):
            feature_blockers[feature].append("one or more field-level review blockers")
        if feature_blockers[feature]:
            for field in feature_fields:
                if field["status"] == "review-candidate":
                    field["status"] = "blocked"
    feature_reviews = [
        {
            "feature": feature,
            "status": ("blocked" if feature_blockers[feature] else
                       "partial-refusal" if any(field["status"] == "refused"
                                                for field in field_reviews
                                                if field["feature"] == feature) else
                       "review-candidate" if any(field["status"] == "review-candidate"
                                                 for field in field_reviews
                                                 if field["feature"] == feature) else
                       "at-target"),
            "blockers": feature_blockers[feature],
            "fields": [field["field_id"] for field in field_reviews
                       if field["feature"] == feature],
        }
        for feature in features
    ]
    return _result(
        "fpf-native-target-review", NATIVE_COLUMN_REVIEW_GRAMMAR,
        True, True, False,
        details={
            "main_sha256": words_sha256(base),
            "rir_sha256": words_sha256(rir),
            "active_iff_start": active_iff_start,
            "physical_subrevision": physical_subrevision,
            "source_revision": "portz3r0/pico-ga100vfi-console@160ae9a518e1b96299ed14c429a21f5ecf0de369",
            "feature_reviews": feature_reviews,
            "field_reviews": field_reviews,
            "review_only": True,
        },
        blockers=["native target review cannot authorize a physical column burn"],
        warnings=["column aliases and target senses remain feature-level hypotheses"],
    )


def plan_fpf_actions(column_words, actions, rir_words):
    """Plan only allowlisted named FPF actions and their typed RCHK closure."""
    base = _words(column_words, MAIN_ROWS, "FPF column image")
    rir, rir_records = _decode_rir_targets(rir_words)
    _require(isinstance(actions, (list, tuple)) and actions,
             "FPF planning requires at least one typed action")
    unknown = []
    normalized = []
    seen = set()
    seen_intent_ids = set()
    for action in actions:
        _require(isinstance(action, FPFAction), "FPF action has the wrong type")
        _text(action.field_id, "FPF field_id")
        _text(action.action, "FPF action")
        _text(action.intent_id, "FPF intent_id")
        _require(action.intent_id not in seen_intent_ids,
                 "FPF intent_id is duplicated")
        seen_intent_ids.add(action.intent_id)
        key = (action.field_id, action.action)
        _require(key not in seen, "FPF action is duplicated")
        seen.add(key)
        policy = FPF_FIELD_POLICIES.get(action.field_id)
        role = FPF_ACTION_ROLE.get(action.action)
        if policy is None:
            unknown.append({
                "intent_id": action.intent_id, "field_id": action.field_id,
                "action": action.action, "reason": "unknown field coordinate policy",
            })
            continue
        if role is None:
            unknown.append({
                "intent_id": action.intent_id, "field_id": action.field_id,
                "action": action.action, "reason": "unknown typed action",
            })
            continue
        if not policy[role]:
            unknown.append({
                "intent_id": action.intent_id, "field_id": action.field_id,
                "action": action.action,
                "reason": "requested role has no confirmed coordinates",
            })
            continue
        normalized.append((action, policy, role))
    if unknown:
        return _semantic_refusal(
            "fpf-columns", FPF_GRAMMAR, True, False,
            ["one or more fields/actions lack an allowlisted typed coordinate policy"],
            details={
                "base_sha256": words_sha256(base),
                "review_only_unknowns": unknown,
                "operations": [],
            },
        )

    post = list(base)
    operations = []
    rchk = set()
    relationships = []
    selected = set()
    protected = set()
    for action, policy, role in normalized:
        direct = policy[role]
        for related_role in policy["rchk_roles"]:
            for row, bit in policy[related_role]:
                column = _column(row, bit)
                rchk.add(column)
                protected.add(column)
        direct_values = [((base[row] >> bit) & 1) for row, bit in direct]
        if len(set(direct_values)) != 1:
            message = (
                f"{action.field_id} {role} primary/redundant copies disagree; "
                "no retry or repair is inferred"
            )
            return _semantic_refusal(
                "fpf-columns", FPF_GRAMMAR, True, True,
                [message],
                details={
                    "base_sha256": words_sha256(base),
                    "rir_sha256": words_sha256(rir),
                    "operations": [],
                },
            )
        for row, bit in direct:
            coordinate = (row, bit)
            _require(coordinate not in selected,
                     "FPF actions overlap one physical coordinate")
            selected.add(coordinate)
            before = (base[row] >> bit) & 1
            if before == 0:
                post[row] |= 1 << bit
                operations.append({
                    "operation": "assert-typed-fpf-column",
                    "intent_id": action.intent_id,
                    "field_id": action.field_id,
                    "role": role,
                    "row": row,
                    "bit": bit,
                    "column": _column(row, bit),
                    "before": 0,
                    "after": 1,
                })
        for related_role in policy["rchk_roles"]:
            if related_role == role:
                continue
            for direct_coord, related_coord in zip(direct, policy[related_role]):
                if direct_coord[0] == related_coord[0]:
                    relationships.append({
                        "field_id": action.field_id,
                        "selected_role": role,
                        "selected_column": _column(*direct_coord),
                        "related_role": related_role,
                        "related_column": _column(*related_coord),
                        "related_semantic": policy.get(
                            "adjacent_semantic", "typed coordinate relationship"
                        ),
                        "relationship": "typed-same-row-policy",
                    })

    rir_collisions = [record for record in rir_records
                      if record["valid"] and record["target_column"] in protected]
    if rir_collisions:
        return _semantic_refusal(
            "fpf-columns", FPF_GRAMMAR, True, True,
            ["RIR targets a selected data/control/undo column"],
            details={
                "base_sha256": words_sha256(base),
                "rir_sha256": words_sha256(rir),
                "rir_collisions": rir_collisions,
                "rchk_columns": sorted(rchk),
                "operations": [],
            },
        )

    if not operations:
        return _semantic_refusal(
            "fpf-columns", FPF_GRAMMAR, True, True,
            ["all requested typed columns are already asserted"],
            details={
                "base_sha256": words_sha256(base),
                "rir_sha256": words_sha256(rir),
                "rchk_columns": sorted(rchk),
                "typed_relationships": relationships,
                "operations": [],
            },
        )
    for operation in operations:
        _require(operation["column"] in rchk,
                 "internal FPF RCHK closure omitted a direct delta")
    return _result(
        "fpf-columns", FPF_GRAMMAR, True, True, True,
        details={
            "base_sha256": words_sha256(base),
            "post_sha256": words_sha256(post),
            "rir_sha256": words_sha256(rir),
            "rir_checked_records": rir_records,
            "operations": operations,
            "rchk_columns": sorted(rchk),
            "typed_relationships": relationships,
            "policy_evidence": sorted({policy["evidence"]
                                       for _, policy, _ in normalized}),
        },
        warnings=[
            "RCHK relationship coverage is not proof of field semantics or burn safety"
        ],
    )


# ---------------------------------------------------------------------------
# Permanent IFF records
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class IFFDescriptor:
    """Live physical-IFF descriptor plus exact complete-image/suffix binding."""

    fuseless_start: int
    fuseless_end: int
    active_start: int
    active_last: int
    image_sha256: str
    suffix_sha256: str
    source: str
    live_start: Optional[int] = None  # noqa: UP045 -- Python 3.9 support
    live_last: Optional[int] = None  # noqa: UP045 -- Python 3.9 support
    sw_override_active: bool = False
    sw_fusing_active: bool = False


@dataclass(frozen=True)
class IFFReservePolicy:
    """Hard gap retained between final FF frontier and final IFF start."""

    ff_future_rows: int = 0
    correction_rows: int = 0
    recovery_rows: int = 0

    def total(self):
        return sum((
            _count(self.ff_future_rows, "ff_future_rows"),
            _count(self.correction_rows, "correction_rows"),
            _count(self.recovery_rows, "recovery_rows"),
        ))

    def as_dict(self):
        return {
            "ff_future_rows": self.ff_future_rows,
            "correction_rows": self.correction_rows,
            "recovery_rows": self.recovery_rows,
            "total_rows": self.total(),
        }


@dataclass(frozen=True)
class IFFWriteDwordIntent:
    target_id: str
    value: int
    intent_id: str


@dataclass(frozen=True)
class IFFModifyDwordIntent:
    target_id: str
    and_mask: int
    or_mask: int
    intent_id: str


@dataclass(frozen=True)
class IFFSetFieldIntent:
    target_id: str
    bit_index: int
    width: int
    value: int
    intent_id: str


@dataclass(frozen=True)
class IFFRetargetIntent:
    """One allowlisted in-place transformation of an exact existing command."""

    policy_id: str
    intent_id: str


# This is an intentionally small target allowlist, not a general address map.
# The exact values reproduce the currently evidenced SS0/SS1 recipe while
# retaining review-only status.  Extending it requires a new named policy and
# tests; supplying a raw address is never accepted by a planning API.
_IFF_TARGET_POLICY_DATA: Dict[str, Dict[str, Any]] = {
    "FEAT_OVR_SM_SPD": {
        "address": 0x0082381C,
        "operations": ("write-dword",),
        "allowed_values": (0x88888888,),
        "evidence": "named SS0 override target and exact retained recipe value",
    },
    "FEAT_OVR_SM_SPD_1": {
        "address": 0x00823820,
        "operations": ("write-dword",),
        "allowed_values": (0x00000008,),
        "evidence": "named SS1/IMLA4 override target and exact retained recipe value",
    },
}
IFF_TARGET_POLICIES: Mapping[str, Mapping[str, Any]] = MappingProxyType({
    target_id: MappingProxyType(policy)
    for target_id, policy in _IFF_TARGET_POLICY_DATA.items()
})

_IFF_RETARGET_POLICY_DATA: Dict[str, Dict[str, Any]] = {
    "P2P_PRIV_FROM_FACTORY_TRAP13": {
        "source_address": 0x00122634,
        "source_words": (((0x00122634 >> 2) << 6) | 0x3D, 0x00000008),
        "target_address": 0x0013AFFC,
        "target_words": (((0x0013AFFC >> 2) << 6) | 0x3D, 0xFFFFFFFF),
        "evidence": (
            "exact factory trap-13 WRITE_DW to P2P privilege-mask retarget; "
            "boot replay and peer access remain physically unvalidated here"
        ),
    },
}
IFF_RETARGET_POLICIES: Mapping[str, Mapping[str, Any]] = MappingProxyType({
    policy_id: MappingProxyType(policy)
    for policy_id, policy in _IFF_RETARGET_POLICY_DATA.items()
})


def _iff_command_word(address, opcode):
    _require(address & 3 == 0, "IFF dword address must be four-byte aligned")
    _require(0 <= address <= 0x00FFFFFC,
             "IFF dword address exceeds the 22-bit dword field")
    return ((address >> 2) << 6) | IFF_TYPE_BIT | opcode


def _compile_iff_intents(intents):
    _require(isinstance(intents, (list, tuple)) and intents,
             "IFF planning requires at least one typed intent")
    records = []
    unknown = []
    seen_ids = set()
    for intent in intents:
        _require(isinstance(intent, (IFFWriteDwordIntent,
                                     IFFModifyDwordIntent,
                                     IFFSetFieldIntent)),
                 "IFF intent has the wrong type")
        _text(intent.intent_id, "IFF intent_id")
        _require(intent.intent_id not in seen_ids, "IFF intent_id is duplicated")
        seen_ids.add(intent.intent_id)
        _text(intent.target_id, "IFF target_id")
        policy = IFF_TARGET_POLICIES.get(intent.target_id)
        if policy is None:
            unknown.append({
                "intent_id": intent.intent_id, "target_id": intent.target_id,
                "reason": "unknown target policy; raw addresses are not accepted",
            })
            continue
        address = policy["address"]
        words: Tuple[int, ...]
        if isinstance(intent, IFFWriteDwordIntent):
            operation = "write-dword"
            value = _u32(intent.value, "IFF write value")
            if operation not in policy["operations"] or value not in policy["allowed_values"]:
                unknown.append({
                    "intent_id": intent.intent_id, "target_id": intent.target_id,
                    "reason": "value/operation is outside the named target policy",
                })
                continue
            words = (_iff_command_word(address, 0x1D), value)
        elif isinstance(intent, IFFModifyDwordIntent):
            operation = "modify-dword"
            and_mask = _u32(intent.and_mask, "IFF AND mask")
            or_mask = _u32(intent.or_mask, "IFF OR mask")
            if operation not in policy["operations"]:
                unknown.append({
                    "intent_id": intent.intent_id, "target_id": intent.target_id,
                    "reason": "modify-dword is outside the named target policy",
                })
                continue
            words = (_iff_command_word(address, 0x1C), and_mask, or_mask)
        else:
            operation = "set-field"
            _require(0 <= intent.bit_index <= 31, "IFF field bit index is invalid")
            _require(1 <= intent.width <= 6, "IFF field width must be 1..6")
            _require(intent.bit_index + intent.width <= 32,
                     "IFF field exceeds one dword")
            _require(0 <= intent.value < (1 << intent.width),
                     "IFF field value exceeds its width")
            if operation not in policy["operations"]:
                unknown.append({
                    "intent_id": intent.intent_id, "target_id": intent.target_id,
                    "reason": "set-field is outside the named target policy",
                })
                continue
            # A target policy that enables this operation must additionally
            # define the bounded space selector and offset.  Current policies
            # deliberately do not.
            space = policy.get("space")
            offset = policy.get("space_offset")
            if space is None or offset is None:
                unknown.append({
                    "intent_id": intent.intent_id, "target_id": intent.target_id,
                    "reason": "target lacks a typed SET_FIELD space policy",
                })
                continue
            field_spec = (1 << intent.width) | intent.value
            words = (
                ((offset >> 2) << 22) | (space << 18)
                | (intent.bit_index << 13) | (field_spec << 6)
                | IFF_TYPE_BIT | 0x1E,
            )
        records.append({
            "intent_id": intent.intent_id,
            "target_id": intent.target_id,
            "operation": operation,
            "address": address,
            "words": tuple(words),
            "evidence": policy["evidence"],
        })
    return records, unknown


def _decode_iff_stream(words, start_row):
    records = []
    index = 0
    while index < len(words):
        first = words[index]
        row = start_row + index
        opcode = first & IFF_OPCODE_MASK
        type_set = bool(first & IFF_TYPE_BIT)
        if first == U32_MAX:
            records.append({
                "row_start": row, "row_last": row,
                "operation": "invalidated", "words": [_hex32(first)],
                "active": False,
            })
            index += 1
            continue
        if first == 0 or (type_set and opcode == 0):
            records.append({
                "row_start": row, "row_last": row,
                "operation": "null", "words": [_hex32(first)],
                "active": False,
            })
            index += 1
            continue
        if not type_set:
            raise StoragePlaneError(
                f"non-IFF word 0x{first:08x} appears inside the supplied IFF suffix"
            )
        lengths = {0x1B: 3, 0x1C: 3, 0x1D: 2, 0x1E: 1}
        length = lengths.get(opcode)
        if length is None:
            raise StoragePlaneError(f"unknown IFF opcode 0x{opcode:02x} at row {row}")
        if index + length > len(words):
            raise StoragePlaneError(f"truncated IFF record at row {row}")
        payload = tuple(words[index:index + length])
        record = {
            "row_start": row,
            "row_last": row + length - 1,
            "words": [_hex32(value) for value in payload],
            "active": True,
        }
        if opcode in (0x1B, 0x1C, 0x1D):
            address = (((first >> 6) & 0x3FFFFF) << 2)
            record["address"] = _hex32(address)
        if opcode == 0x1B:
            record.update(operation="poll-dword", mask=_hex32(payload[1]),
                          value=_hex32(payload[2]))
        elif opcode == 0x1C:
            record.update(operation="modify-dword", and_mask=_hex32(payload[1]),
                          or_mask=_hex32(payload[2]))
        elif opcode == 0x1D:
            record.update(operation="write-dword", value=_hex32(payload[1]))
        else:
            field_spec = (first >> 6) & 0x7F
            width = field_spec.bit_length() - 1
            bit_index = (first >> 13) & 0x1F
            record.update(
                operation="set-field",
                field_spec=_hex32(field_spec),
                width=width,
                value=(field_spec & ((1 << width) - 1)) if width >= 0 else None,
                bit_index=bit_index,
                space=(first >> 18) & 0xF,
                space_offset=_hex32(((first >> 22) & 0x3FF) << 2),
                structurally_valid=1 <= width <= 6 and bit_index + width <= 32,
            )
        records.append(record)
        index += length
    return records


def _validate_iff_descriptor(image, descriptor):
    _require(isinstance(descriptor, IFFDescriptor),
             "IFF descriptor has the wrong type")
    _require(0 <= descriptor.fuseless_start <= descriptor.fuseless_end < MAIN_ROWS,
             "IFF descriptor bounds are invalid")
    empty_start = descriptor.fuseless_end + 1
    _require(descriptor.fuseless_start <= descriptor.active_start <= empty_start,
             "IFF active_start is invalid")
    if descriptor.active_start == empty_start:
        _require(descriptor.active_last == descriptor.fuseless_end,
                 "empty IFF descriptor must use active_last=fuseless_end")
    else:
        _require(descriptor.active_start <= descriptor.active_last <= descriptor.fuseless_end,
                 "IFF active_last is invalid")
    live_start = (descriptor.active_start if descriptor.live_start is None
                  else descriptor.live_start)
    live_last = (descriptor.active_last if descriptor.live_last is None
                 else descriptor.live_last)
    if descriptor.active_start == empty_start:
        _require(live_start == empty_start and live_last == descriptor.fuseless_end,
                 "empty IFF descriptor cannot claim a live interval")
    else:
        _require(descriptor.active_start <= live_start <= descriptor.active_last,
                 "IFF live_start must be at or after the physical boundary")
        _require(live_start <= live_last <= descriptor.fuseless_end,
                 "IFF live_last is invalid")
    _sha256(descriptor.image_sha256, "IFF descriptor image_sha256")
    _sha256(descriptor.suffix_sha256, "IFF descriptor suffix_sha256")
    _text(descriptor.source, "IFF descriptor source")
    _require(isinstance(descriptor.sw_override_active, bool),
             "IFF sw_override_active must be boolean")
    _require(isinstance(descriptor.sw_fusing_active, bool),
             "IFF sw_fusing_active must be boolean")
    errors = []
    if words_sha256(image) != descriptor.image_sha256:
        errors.append("complete MAIN image digest does not match the descriptor")
    suffix = image[descriptor.active_start:descriptor.fuseless_end + 1]
    if words_sha256(suffix) != descriptor.suffix_sha256:
        errors.append("exact physical IFF suffix digest does not match")
    observed_start = empty_start
    for row in range(descriptor.fuseless_start, descriptor.fuseless_end + 1):
        word = image[row]
        if word != U32_MAX and word & IFF_TYPE_BIT:
            observed_start = row
            break
    if observed_start != descriptor.active_start:
        errors.append("active_start does not match complete-image replay")
    if descriptor.sw_override_active or descriptor.sw_fusing_active:
        errors.append("physical-IFF provenance is contaminated by active software override/fusing")
    return errors


def decode_iff_suffix(main_words, descriptor):
    """Decode and bind an exact physical IFF suffix without planning a change."""
    image = _words(main_words, MAIN_ROWS, "MAIN image")
    errors = _validate_iff_descriptor(image, descriptor)
    descriptor_details = {
        "fuseless_start": descriptor.fuseless_start,
        "fuseless_end": descriptor.fuseless_end,
        "active_start": descriptor.active_start,
        "active_last": descriptor.active_last,
        "live_start": (descriptor.active_start if descriptor.live_start is None
                       else descriptor.live_start),
        "live_last": (descriptor.active_last if descriptor.live_last is None
                      else descriptor.live_last),
        "image_sha256": descriptor.image_sha256,
        "suffix_sha256": descriptor.suffix_sha256,
        "source": descriptor.source,
    }
    if errors:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, False, errors,
            details={"descriptor": descriptor_details},
        )
    suffix = image[descriptor.active_start:descriptor.fuseless_end + 1]
    try:
        records = _decode_iff_stream(suffix, descriptor.active_start)
    except StoragePlaneError as exc:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, False, [str(exc)],
            details={"descriptor": descriptor_details},
        )
    active = [record for record in records if record["active"]]
    computed_last = (descriptor.fuseless_end if not active
                     else active[-1]["row_last"])
    if computed_last != descriptor.active_last:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, False,
            ["active_last does not match decoded command extent"],
            details={"descriptor": descriptor_details, "decoded_records": records},
        )
    invalid_fields = [record["row_start"] for record in active
                      if record["operation"] == "set-field"
                      and not record["structurally_valid"]]
    if invalid_fields:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, False,
            ["IFF suffix contains malformed SET_FIELD commands"],
            details={
                "descriptor": descriptor_details,
                "decoded_records": records,
                "malformed_set_field_rows": invalid_fields,
            },
        )
    if active:
        command_starts = {record["row_start"] for record in active}
        record_ends = {record["row_last"] for record in records}
        if descriptor_details["live_start"] not in command_starts:
            return _semantic_refusal(
                "iff", IFF_GRAMMAR, True, False,
                ["live IFF start points into an operand or non-command row"],
                details={"descriptor": descriptor_details, "decoded_records": records},
            )
        if descriptor_details["live_last"] not in record_ends:
            return _semantic_refusal(
                "iff", IFF_GRAMMAR, True, False,
                ["live IFF last points into an operand or non-command row"],
                details={"descriptor": descriptor_details, "decoded_records": records},
            )
    return _result(
        "iff", IFF_GRAMMAR, True, True, False,
        details={
            "descriptor": descriptor_details,
            "decoded_records": records,
            "active_record_count": len(active),
            "review_only": True,
        },
        blockers=["decode alone contains no requested typed target state"],
    )


def _iff_current_boundary_blocker(observed):
    """Return a blocker when physical and loaded IFF epochs are not rebased."""
    descriptor = observed["details"]["descriptor"]
    if descriptor["active_start"] != descriptor["live_start"]:
        return (
            "physical and live IFF boundaries describe different epochs; cold-load "
            "and take a fresh complete capture before planning another change"
        )
    if any(record["active"] and record["row_last"] > descriptor["live_last"]
           for record in observed["details"]["decoded_records"]):
        return (
            "active physical IFF commands exist beyond the loaded IFF last pointer; "
            "take a fresh complete capture and resolve the epoch before planning"
        )
    if any(record["active"] and record["operation"] == "set-field"
           for record in observed["details"]["decoded_records"]):
        return (
            "active SET_FIELD effects have no named target mapping; "
            "typed target-state replay cannot prove noninterference"
        )
    return None


def _iff_records_in_interval(records, start, last):
    """Select complete records in an inclusive execution interval."""
    selected = []
    for record in records:
        overlaps = record["row_last"] >= start and record["row_start"] <= last
        contained = record["row_start"] >= start and record["row_last"] <= last
        if overlaps and not contained:
            raise StoragePlaneError("IFF execution interval splits a command")
        if contained:
            selected.append(record)
    return selected


def _active_record_words(records):
    return [tuple(int(value, 16) for value in record["words"])
            for record in records if record["active"]]


def _iff_effective_state(records, addresses):
    state = {address: (0, 0) for address in addresses}
    for record in records:
        if not record["active"] or "address" not in record:
            continue
        address = int(record["address"], 16)
        if address not in state:
            continue
        operation = record["operation"]
        if operation == "write-dword":
            state[address] = (U32_MAX, int(record["value"], 16))
        elif operation == "modify-dword":
            known, value = state[address]
            and_mask = int(record["and_mask"], 16)
            or_mask = int(record["or_mask"], 16)
            state[address] = (
                (known & and_mask) | (~and_mask & U32_MAX) | or_mask,
                (value & and_mask) | or_mask,
            )
    return state


def _iff_state_matches(state, address, target):
    known, value = state[address]
    return known == U32_MAX and value == target


def _iff_frontier(image, start, boundary):
    frontier = start
    for row in range(start, boundary):
        if image[row] != 0:
            frontier = row + 1
    return frontier


def plan_iff_prefix(main_words, descriptor, intents, reserve_policy):
    """Place typed commands immediately before, and preserve, the live suffix.

    This models the conditioned prefix route used by the four-word SS0/SS1
    recipe.  It requires every destination row to be physically zero, preserves
    every byte of the supplied suffix, and verifies the combined command order.
    It does not generalize a specimen row number into a portable boundary.
    """
    image = _words(main_words, MAIN_ROWS, "MAIN image")
    _require(isinstance(reserve_policy, IFFReservePolicy),
             "IFF reserve policy has the wrong type")
    observed = decode_iff_suffix(image, descriptor)
    if not observed["evidence_stages"]["representable"]:
        return observed
    boundary_blocker = _iff_current_boundary_blocker(observed)
    if boundary_blocker:
        return _semantic_refusal(
            "iff", IFF_PREFIX_GRAMMAR, True, True, [boundary_blocker],
            details={
                "descriptor": observed["details"]["descriptor"],
                "operations": [],
            },
        )
    compiled, unknown = _compile_iff_intents(intents)
    if unknown:
        return _semantic_refusal(
            "iff", IFF_PREFIX_GRAMMAR, True, False,
            ["one or more IFF targets/operations are outside the typed allowlist"],
            details={"review_only_unknowns": unknown, "operations": []},
        )
    words = tuple(word for record in compiled for word in record["words"])
    final_start = descriptor.active_start - len(words)
    if final_start < descriptor.fuseless_start:
        return _semantic_refusal(
            "iff", IFF_PREFIX_GRAMMAR, True, True,
            ["typed IFF prefix crosses the shared descriptor start"],
            details={"word_count": len(words)},
        )
    targets = list(range(final_start, descriptor.active_start))
    nonblank = [row for row in targets if image[row] != 0]
    if nonblank:
        return _semantic_refusal(
            "iff", IFF_PREFIX_GRAMMAR, True, True,
            ["IFF prefix destination contains nonblank/spent rows"],
            details={"nonblank_rows": nonblank, "operations": []},
        )
    frontier = _iff_frontier(image, descriptor.fuseless_start, final_start)
    gap = final_start - frontier
    reserve = reserve_policy.total()
    if gap < reserve:
        return _semantic_refusal(
            "iff", IFF_PREFIX_GRAMMAR, True, True,
            ["post-prefix FF/IFF gap is smaller than the hard reserve"],
            details={
                "final_iff_start": final_start,
                "final_ff_frontier": frontier,
                "final_gap_rows": gap,
                "reserve_policy": reserve_policy.as_dict(),
            },
        )
    post = list(image)
    operations = []
    word_index = 0
    for record in compiled:
        start = final_start + word_index
        for offset, word in enumerate(record["words"]):
            post[start + offset] = word
        operations.append({
            "operation": "append-typed-iff-prefix-record",
            "intent_id": record["intent_id"],
            "target_id": record["target_id"],
            "row_start": start,
            "row_last": start + len(record["words"]) - 1,
            "expected_blank_words": [_hex32(0)] * len(record["words"]),
            "after_words": [_hex32(value) for value in record["words"]],
        })
        word_index += len(record["words"])
    physical_final_records = _decode_iff_stream(
        post[final_start:descriptor.fuseless_end + 1], final_start
    )
    original_records = observed["details"]["decoded_records"]
    live_last = observed["details"]["descriptor"]["live_last"]
    original_live_records = _iff_records_in_interval(
        original_records,
        observed["details"]["descriptor"]["live_start"],
        live_last,
    )
    final_records = _iff_records_in_interval(
        physical_final_records, final_start, live_last
    )
    target_states = {record["address"]: record["words"][1]
                     for record in compiled if record["operation"] == "write-dword"}
    original_state = _iff_effective_state(original_live_records, target_states)
    already_effective = [record["target_id"] for record in compiled
                         if record["operation"] == "write-dword"
                         and _iff_state_matches(
                             original_state, record["address"], record["words"][1]
                         )]
    if already_effective:
        return _semantic_refusal(
            "iff", IFF_PREFIX_GRAMMAR, True, True,
            ["one or more requested targets are already established by the suffix"],
            details={"already_effective_targets": already_effective, "operations": []},
        )
    expected_active = (
        [record["words"] for record in compiled]
        + _active_record_words(original_live_records)
    )
    if _active_record_words(final_records) != expected_active:
        raise StoragePlaneError("internal IFF prefix replay mismatch")
    final_state = _iff_effective_state(final_records, target_states)
    defeated = [record["target_id"] for record in compiled
                if record["operation"] == "write-dword"
                and not _iff_state_matches(
                    final_state, record["address"], record["words"][1]
                )]
    if defeated:
        return _semantic_refusal(
            "iff", IFF_PREFIX_GRAMMAR, True, True,
            ["later existing IFF commands defeat one or more requested targets"],
            details={
                "defeated_targets": defeated,
                "post_decoded_records": final_records,
                "operations": [],
            },
        )
    _require(post[descriptor.active_start:descriptor.fuseless_end + 1]
             == image[descriptor.active_start:descriptor.fuseless_end + 1],
             "internal IFF prefix allocator changed the supplied suffix")
    transitions = [{
        "operation": "typed-iff-prefix-blank-row",
        "row": row,
        "before": _hex32(0),
        "one_bits_delta": _hex32(post[row]),
        "after": _hex32(post[row]),
    } for row in targets]
    return _result(
        "iff", IFF_PREFIX_GRAMMAR, True, True, True,
        details={
            "descriptor": observed["details"]["descriptor"],
            "base_sha256": words_sha256(image),
            "post_sha256": words_sha256(post),
            "compiled_records": compiled,
            "operations": operations,
            "physical_transitions": transitions,
            "original_suffix_preserved": True,
            "original_suffix_sha256": descriptor.suffix_sha256,
            "post_decoded_records": final_records,
            "post_physical_decoded_records": physical_final_records,
            "final_target_state": {
                _hex32(address): {"known_mask": _hex32(known), "value": _hex32(value)}
                for address, (known, value) in sorted(final_state.items())
            },
            "final_iff_start": final_start,
            "final_ff_frontier": frontier,
            "final_gap_rows": gap,
            "reserve_policy": reserve_policy.as_dict(),
        },
        warnings=[
            "prefix replay is an offline representation, not an eligible IFF burn"
        ],
    )


def plan_iff_retargets(main_words, descriptor, intents):
    """Represent only exact, named, monotonic in-place IFF retarget policies."""
    image = _words(main_words, MAIN_ROWS, "MAIN image")
    observed = decode_iff_suffix(image, descriptor)
    if not observed["evidence_stages"]["representable"]:
        return observed
    boundary_blocker = _iff_current_boundary_blocker(observed)
    if boundary_blocker:
        return _semantic_refusal(
            "iff", IFF_RETARGET_GRAMMAR, True, True, [boundary_blocker],
            details={
                "descriptor": observed["details"]["descriptor"],
                "operations": [],
            },
        )
    _require(isinstance(intents, (list, tuple)) and intents,
             "IFF retarget planning requires at least one typed intent")
    unknown = []
    policies: List[Tuple[IFFRetargetIntent, Mapping[str, Any]]] = []
    seen = set()
    for intent in intents:
        _require(isinstance(intent, IFFRetargetIntent),
                 "IFF retarget intent has the wrong type")
        _text(intent.policy_id, "IFF retarget policy_id")
        _text(intent.intent_id, "IFF retarget intent_id")
        _require(intent.policy_id not in seen, "IFF retarget policy is duplicated")
        seen.add(intent.policy_id)
        policy = IFF_RETARGET_POLICIES.get(intent.policy_id)
        if policy is None:
            unknown.append({
                "intent_id": intent.intent_id,
                "policy_id": intent.policy_id,
                "reason": "unknown exact retarget policy",
            })
        else:
            policies.append((intent, policy))
    if unknown:
        return _semantic_refusal(
            "iff", IFF_RETARGET_GRAMMAR, True, False,
            ["one or more IFF retargets are outside the typed allowlist"],
            details={"review_only_unknowns": unknown, "operations": []},
        )
    decoded = observed["details"]["decoded_records"]
    post = list(image)
    operations = []
    live_start = observed["details"]["descriptor"]["live_start"]
    live_last = observed["details"]["descriptor"]["live_last"]
    for intent, policy in policies:
        source_matches = [record for record in decoded
                          if record["active"]
                          and record.get("operation") == "write-dword"
                          and int(record.get("address", "0"), 16) == policy["source_address"]
                          and tuple(int(value, 16) for value in record["words"])
                          == policy["source_words"]]
        target_matches = [record for record in decoded
                          if record["active"]
                          and record.get("operation") == "write-dword"
                          and int(record.get("address", "0"), 16) == policy["target_address"]]
        if len(source_matches) != 1 or target_matches:
            return _semantic_refusal(
                "iff", IFF_RETARGET_GRAMMAR, True, True,
                ["exact source command is absent/ambiguous or the target already exists"],
                details={"intent_id": intent.intent_id, "operations": []},
            )
        source = source_matches[0]
        if not (live_start <= source["row_start"]
                and source["row_last"] <= live_last):
            return _semantic_refusal(
                "iff", IFF_RETARGET_GRAMMAR, True, True,
                ["exact retarget source is outside the attested live IFF interval"],
                details={"intent_id": intent.intent_id, "operations": []},
            )
        before = policy["source_words"]
        after = policy["target_words"]
        if any((old & ~new) != 0 or old == new
               for old, new in zip(before, after)):
            raise StoragePlaneError("IFF retarget policy is not a strict monotonic addition")
        for offset, value in enumerate(after):
            post[source["row_start"] + offset] = value
        operations.append({
            "operation": "typed-iff-in-place-retarget",
            "intent_id": intent.intent_id,
            "policy_id": intent.policy_id,
            "row_start": source["row_start"],
            "row_last": source["row_last"],
            "before_words": [_hex32(value) for value in before],
            "one_bits_deltas": [_hex32(new & ~old)
                                for old, new in zip(before, after)],
            "after_words": [_hex32(value) for value in after],
            "evidence": policy["evidence"],
        })
    physical_final_records = _decode_iff_stream(
        post[descriptor.active_start:descriptor.fuseless_end + 1],
        descriptor.active_start,
    )
    final_records = _iff_records_in_interval(
        physical_final_records, live_start, live_last
    )
    for _, policy in policies:
        exact = [record for record in final_records
                 if record["active"]
                 and tuple(int(value, 16) for value in record["words"])
                 == policy["target_words"]]
        if len(exact) != 1:
            raise StoragePlaneError("internal IFF retarget replay mismatch")
    target_addresses = {policy["target_address"] for _, policy in policies}
    final_state = _iff_effective_state(final_records, target_addresses)
    if any(not _iff_state_matches(final_state, policy["target_address"],
                                  policy["target_words"][1])
           for _, policy in policies):
        return _semantic_refusal(
            "iff", IFF_RETARGET_GRAMMAR, True, True,
            ["a later IFF command defeats the retargeted register state"],
            details={"operations": [], "post_decoded_records": final_records},
        )
    return _result(
        "iff", IFF_RETARGET_GRAMMAR, True, True, True,
        details={
            "descriptor": observed["details"]["descriptor"],
            "base_sha256": words_sha256(image),
            "post_sha256": words_sha256(post),
            "operations": operations,
            "post_decoded_records": final_records,
            "post_physical_decoded_records": physical_final_records,
            "row_count_consumed": 0,
        },
        warnings=[
            "strict OTP-addition representability does not prove boot replay or peer access"
        ],
    )


def plan_iff_replacement(main_words, descriptor, intents, reserve_policy):
    """Initialize an empty physical IFF stream with typed records.

    Existing active streams are deliberately refused: this typed API cannot
    prove that removing or invalidating a factory command is semantically
    safe.  The allocator protects every pre-existing FF row, materializes each
    monotonic transition on a clone, and never accepts raw row words or target
    addresses.
    """
    image = _words(main_words, MAIN_ROWS, "MAIN image")
    _require(isinstance(reserve_policy, IFFReservePolicy),
             "IFF reserve policy has the wrong type")
    observed = decode_iff_suffix(image, descriptor)
    if not observed["evidence_stages"]["representable"]:
        return observed
    boundary_blocker = _iff_current_boundary_blocker(observed)
    if boundary_blocker:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, True, [boundary_blocker],
            details={
                "descriptor": observed["details"]["descriptor"],
                "operations": [],
            },
        )
    if any(record["active"]
           for record in observed["details"]["decoded_records"]):
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, True,
            [
                "whole-stream initialization requires an empty physical IFF stream; "
                "use the preserving prefix or an exact named in-place policy"
            ],
            details={
                "descriptor": observed["details"]["descriptor"],
                "operations": [],
            },
        )
    compiled, unknown = _compile_iff_intents(intents)
    if unknown:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, False,
            ["one or more IFF targets/operations are outside the typed allowlist"],
            details={
                "descriptor": observed["details"]["descriptor"],
                "review_only_unknowns": unknown,
                "operations": [],
            },
        )
    desired = [record["words"] for record in compiled]
    post = list(image)
    reserve = reserve_policy.total()
    immutable_ff_frontier = _iff_frontier(
        image, descriptor.fuseless_start, descriptor.active_start
    )
    minimum_iff_start = immutable_ff_frontier + reserve
    cursor = descriptor.fuseless_end
    placements = []
    invalidations = []
    for record in reversed(compiled):
        new_words = record["words"]
        while True:
            start = cursor - len(new_words) + 1
            if start < minimum_iff_start:
                return _semantic_refusal(
                    "iff", IFF_GRAMMAR, True, True,
                    [
                        "typed IFF stream cannot fit without touching existing FF state "
                        "or consuming the hard reserve"
                    ],
                    details={
                        "descriptor": observed["details"]["descriptor"],
                        "compiled_records": compiled,
                        "immutable_ff_frontier": immutable_ff_frontier,
                        "minimum_iff_start": minimum_iff_start,
                        "reserve_policy": reserve_policy.as_dict(),
                    },
                )
            old_words = tuple(post[start:cursor + 1])
            if all((old & ~new) == 0 for old, new in zip(old_words, new_words)):
                for offset, new_word in enumerate(new_words):
                    post[start + offset] = new_word
                placements.append({
                    "intent_id": record["intent_id"],
                    "target_id": record["target_id"],
                    "row_start": start,
                    "row_last": cursor,
                    "before_words": [_hex32(value) for value in old_words],
                    "after_words": [_hex32(value) for value in new_words],
                })
                cursor = start - 1
                break
            old = post[cursor]
            if old != 0 and old != U32_MAX:
                post[cursor] = U32_MAX
                invalidations.append({
                    "row": cursor,
                    "reason": "mismatching IFF tail while preserving record order",
                    "before": _hex32(old),
                    "after": _hex32(U32_MAX),
                })
            cursor -= 1

    if descriptor.active_start <= descriptor.fuseless_end:
        for row in range(descriptor.active_start, cursor + 1):
            if post[row] not in (0, U32_MAX):
                old = post[row]
                post[row] = U32_MAX
                invalidations.append({
                    "row": row,
                    "reason": "obsolete active IFF suffix record",
                    "before": _hex32(old),
                    "after": _hex32(U32_MAX),
                })
    if any((before & ~after) != 0 for before, after in zip(image, post)):
        raise StoragePlaneError("internal IFF allocator attempted a physical 1-to-0 transition")

    final_start = descriptor.fuseless_end + 1
    for row in range(descriptor.fuseless_start, descriptor.fuseless_end + 1):
        word = post[row]
        if word != U32_MAX and word & IFF_TYPE_BIT:
            final_start = row
            break
    try:
        final_records = _decode_iff_stream(
            post[final_start:descriptor.fuseless_end + 1], final_start
        )
    except StoragePlaneError as exc:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, True,
            [f"post-image IFF replay failed: {exc}"],
            details={"compiled_records": compiled},
        )
    if _active_record_words(final_records) != desired:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, True,
            ["post-image active IFF replay is not exactly the requested ordered stream"],
            details={
                "compiled_records": compiled,
                "post_decoded_records": final_records,
            },
        )
    ff_frontier = descriptor.fuseless_start
    for row in range(descriptor.fuseless_start, final_start):
        if post[row] != 0:
            ff_frontier = row + 1
    gap = final_start - ff_frontier
    if gap < reserve:
        return _semantic_refusal(
            "iff", IFF_GRAMMAR, True, True,
            ["final materialized FF/IFF gap is smaller than the hard reserve"],
            details={
                "final_iff_start": final_start,
                "final_ff_frontier": ff_frontier,
                "final_gap_rows": gap,
                "reserve_policy": reserve_policy.as_dict(),
                "compiled_records": compiled,
                "invalidations": sorted(invalidations, key=lambda item: item["row"]),
            },
        )

    transitions = []
    for row, (before, after) in enumerate(zip(image, post)):
        if before != after:
            transitions.append({
                "operation": "typed-iff-monotonic-transition",
                "row": row,
                "before": _hex32(before),
                "one_bits_delta": _hex32(after & ~before),
                "after": _hex32(after),
            })
    return _result(
        "iff", IFF_GRAMMAR, True, True, True,
        details={
            "descriptor": observed["details"]["descriptor"],
            "base_sha256": words_sha256(image),
            "post_sha256": words_sha256(post),
            "compiled_records": compiled,
            "placements": list(reversed(placements)),
            "invalidations": sorted(invalidations, key=lambda item: item["row"]),
            "post_decoded_records": final_records,
            "physical_transitions": transitions,
            "final_iff_start": final_start,
            "final_ff_frontier": ff_frontier,
            "final_gap_rows": gap,
            "reserve_policy": reserve_policy.as_dict(),
            "requires_empty_physical_stream": True,
        },
        warnings=[
            "monotonic representability and replay do not establish safe IFF programming"
        ],
    )


# ---------------------------------------------------------------------------
# Volatile SW-IFF sandbox transcript
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SWIFFBounds:
    fuseless_start: int
    fuseless_end: int
    source: str


@dataclass(frozen=True)
class SWIFFSnapshot:
    en_sw_override: bool
    iff_start: int
    iff_last: int
    iff_sw_fusing: bool
    row_view: str
    visible_rows_sha256: str
    observation_id: str


def _validate_swiff_bounds(bounds):
    _require(isinstance(bounds, SWIFFBounds), "SW-IFF bounds have the wrong type")
    _require(0 <= bounds.fuseless_start <= bounds.fuseless_end < MAIN_ROWS,
             "SW-IFF bounds are invalid")
    _text(bounds.source, "SW-IFF bounds source")


def _validate_swiff_snapshot(snapshot, bounds=None):
    _require(isinstance(snapshot, SWIFFSnapshot),
             "SW-IFF snapshot has the wrong type")
    _require(isinstance(snapshot.en_sw_override, bool),
             "SW-IFF EN_SW state must be boolean")
    _require(isinstance(snapshot.iff_sw_fusing, bool),
             "SW-IFF fusing state must be boolean")
    _require(0 <= snapshot.iff_start <= MAIN_ROWS,
             "SW-IFF snapshot start is invalid")
    _require(0 <= snapshot.iff_last < MAIN_ROWS,
             "SW-IFF snapshot last is invalid")
    _require(snapshot.row_view in ("physical", "software"),
             "SW-IFF row_view must be physical or software")
    _sha256(snapshot.visible_rows_sha256, "SW-IFF visible_rows_sha256")
    _text(snapshot.observation_id, "SW-IFF observation_id")
    if bounds is not None:
        _validate_swiff_bounds(bounds)
        _require(bounds.fuseless_start <= snapshot.iff_start <= bounds.fuseless_end + 1,
                 "SW-IFF snapshot start is outside the supplied bounds")
        if snapshot.iff_start == bounds.fuseless_end + 1:
            _require(snapshot.iff_last == bounds.fuseless_end,
                     "empty SW-IFF snapshot must use last=fuseless_end")
        else:
            _require(snapshot.iff_start <= snapshot.iff_last <= bounds.fuseless_end,
                     "SW-IFF snapshot interval is outside the supplied bounds")


def _swiff_snapshot_word_count(snapshot, bounds):
    _validate_swiff_snapshot(snapshot, bounds)
    if snapshot.iff_start == bounds.fuseless_end + 1:
        return 0
    return snapshot.iff_last - snapshot.iff_start + 1


def _snapshot_state(snapshot):
    return {
        "en_sw_override": snapshot.en_sw_override,
        "iff_start": snapshot.iff_start,
        "iff_last": snapshot.iff_last,
        "iff_sw_fusing": snapshot.iff_sw_fusing,
        "row_view": snapshot.row_view,
        "visible_rows_sha256": snapshot.visible_rows_sha256,
    }


class SWIFFSandbox:
    """In-memory transcript checker; every apparent action consumes observations.

    No method talks to a GPU.  ``apply`` compiles an expected volatile image;
    ``readback`` and ``restore`` only compare caller-supplied observations.
    A mismatch poisons the transcript and forbids continuation.
    """

    def __init__(self, bounds):
        _validate_swiff_bounds(bounds)
        self.bounds: SWIFFBounds = bounds
        self.state = "new"
        self.saved: Optional[SWIFFSnapshot] = None
        self.saved_words: Optional[Tuple[int, ...]] = None
        self.expected_words: Optional[Tuple[int, ...]] = None
        self.expected_state: Optional[Dict[str, Any]] = None
        self.readback_observation_id: Optional[str] = None

    def _base_details(self):
        return {
            "sandbox_state": self.state,
            "bounds": {
                "fuseless_start": self.bounds.fuseless_start,
                "fuseless_end": self.bounds.fuseless_end,
                "source": self.bounds.source,
            },
        }

    def save(self, visible_words, snapshot):
        _require(self.state == "new", "SW-IFF save is only valid in the new state")
        count = _swiff_snapshot_word_count(snapshot, self.bounds)
        words = _words(visible_words, count, "SW-IFF saved visible rows")
        _require(snapshot.row_view == "physical",
                 "SW-IFF saved baseline must be certified as a physical row view")
        _require(not snapshot.en_sw_override and not snapshot.iff_sw_fusing,
                 "SW-IFF saved baseline must have software override/fusing inactive")
        _require(words_sha256(words) == snapshot.visible_rows_sha256,
                 "SW-IFF saved words do not match the snapshot digest")
        self.saved = snapshot
        self.saved_words = tuple(words)
        self.state = "saved"
        details = self._base_details()
        details["saved_snapshot"] = _snapshot_state(snapshot)
        details["saved_observation_id"] = snapshot.observation_id
        details["saved_words_sha256"] = words_sha256(words)
        details["saved_word_count"] = len(words)
        return _result("sw-iff", SWIFF_GRAMMAR, True, True, True, details=details)

    def apply(self, intents):
        _require(self.state == "saved", "SW-IFF apply requires a saved baseline")
        compiled, unknown = _compile_iff_intents(intents)
        if unknown:
            return _semantic_refusal(
                "sw-iff", SWIFF_GRAMMAR, True, False,
                ["one or more SW-IFF targets/operations are outside the typed allowlist"],
                details={"review_only_unknowns": unknown, "sandbox_state": self.state},
            )
        words = tuple(word for record in compiled for word in record["words"])
        _require(words, "empty SW-IFF images are forbidden")
        capacity = self.bounds.fuseless_end - self.bounds.fuseless_start + 1
        if len(words) > capacity:
            return _semantic_refusal(
                "sw-iff", SWIFF_GRAMMAR, True, True,
                ["typed SW-IFF image exceeds the supplied bounds"],
                details={"word_count": len(words), "capacity": capacity},
            )
        start = self.bounds.fuseless_end - len(words) + 1
        self.expected_words = words
        self.expected_state = {
            "en_sw_override": True,
            "iff_start": start,
            "iff_last": self.bounds.fuseless_end,
            "iff_sw_fusing": False,
            "row_view": "software",
            "visible_rows_sha256": words_sha256(words),
        }
        self.state = "applied-awaiting-readback"
        details = self._base_details()
        details.update({
            "compiled_records": compiled,
            "expected_words": [_hex32(value) for value in words],
            "expected_snapshot": dict(self.expected_state),
            "required_sequence": [
                "save exact physical baseline",
                "stage bounded volatile image",
                "independently read back every selected row",
                "observe intended effect without claiming persistence",
                "restore and independently recapture exact physical baseline",
            ],
        })
        return _result(
            "sw-iff", SWIFF_GRAMMAR, True, True, True, details=details,
            warnings=[
                "apply is a compiled expectation only; no volatile device write was performed"
            ],
        )

    def readback(self, visible_words, snapshot):
        _require(self.state == "applied-awaiting-readback",
                 "SW-IFF readback is out of sequence")
        _validate_swiff_snapshot(snapshot, self.bounds)
        expected_words = cast(Tuple[int, ...], self.expected_words)
        expected_state = cast(Dict[str, Any], self.expected_state)
        saved = cast(SWIFFSnapshot, self.saved)
        actual_words = _words(visible_words, len(expected_words),
                              "SW-IFF visible rows")
        mismatches = []
        if snapshot.observation_id == saved.observation_id:
            mismatches.append("readback must be a distinct observation from save")
        if tuple(actual_words) != expected_words:
            mismatches.append("visible SW-IFF words differ from the compiled image")
        actual_state = _snapshot_state(snapshot)
        if actual_state != expected_state:
            mismatches.append("SW-IFF controller/view snapshot differs from expectation")
        if mismatches:
            self.state = "poisoned"
            details = self._base_details()
            details.update({
                "expected_snapshot": dict(expected_state),
                "observed_snapshot": actual_state,
                "observed_words_sha256": words_sha256(actual_words),
            })
            return _semantic_refusal(
                "sw-iff", SWIFF_GRAMMAR, True, True, mismatches,
                details=details,
            )
        self.state = "readback-verified"
        self.readback_observation_id = snapshot.observation_id
        details = self._base_details()
        details["verified_observation_id"] = snapshot.observation_id
        details["verified_words_sha256"] = words_sha256(actual_words)
        return _result("sw-iff", SWIFF_GRAMMAR, True, True, True, details=details)

    def restore(self, visible_words, snapshot):
        _require(self.state == "readback-verified",
                 "SW-IFF restore requires verified applied-state readback")
        saved = cast(SWIFFSnapshot, self.saved)
        saved_words = cast(Tuple[int, ...], self.saved_words)
        count = _swiff_snapshot_word_count(snapshot, self.bounds)
        actual_words = _words(visible_words, count, "SW-IFF restored visible rows")
        mismatches = []
        if _snapshot_state(snapshot) != _snapshot_state(saved):
            mismatches.append("restored physical/controller state differs from saved baseline")
        if tuple(actual_words) != saved_words:
            mismatches.append("restored physical rows differ from the saved baseline")
        if words_sha256(actual_words) != snapshot.visible_rows_sha256:
            mismatches.append("restored visible rows do not match the snapshot digest")
        if snapshot.observation_id in (
                saved.observation_id, self.readback_observation_id):
            mismatches.append("restore must be proven by a third distinct observation")
        if mismatches:
            self.state = "poisoned"
            details = self._base_details()
            details.update({
                "saved_snapshot": _snapshot_state(saved),
                "observed_snapshot": _snapshot_state(snapshot),
                "saved_words_sha256": words_sha256(saved_words),
                "observed_words_sha256": words_sha256(actual_words),
            })
            return _semantic_refusal(
                "sw-iff", SWIFF_GRAMMAR, True, True, mismatches,
                details=details,
            )
        self.state = "restored"
        details = self._base_details()
        details.update({
            "saved_observation_id": saved.observation_id,
            "restore_observation_id": snapshot.observation_id,
            "exact_state_restored": True,
            "exact_visible_rows_restored": True,
            "persistence_proven": False,
        })
        return _result("sw-iff", SWIFF_GRAMMAR, True, True, True, details=details)


# ---------------------------------------------------------------------------
# RIR: representable review material, never a plan
# ---------------------------------------------------------------------------


def review_rir_change(base_words, proposed_words, rationale, evidence_refs):
    """Describe an RIR delta while making execution structurally impossible."""
    base = _words(base_words, RIR_ROWS, "RIR base image")
    proposed = _words(proposed_words, RIR_ROWS, "RIR proposed image")
    _text(rationale, "RIR rationale")
    _require(isinstance(evidence_refs, (list, tuple)) and evidence_refs,
             "RIR review requires at least one evidence reference")
    refs = [_text(value, "RIR evidence reference") for value in evidence_refs]
    changes = []
    for row, (before, after) in enumerate(zip(base, proposed)):
        if before != after:
            changes.append({
                "row": row,
                "before": _hex32(before),
                "after": _hex32(after),
                "changed_mask": _hex32(before ^ after),
                "one_to_zero_mask": _hex32(before & ~after),
                "zero_to_one_mask": _hex32(after & ~before),
            })
    return _result(
        "rir", RIR_GRAMMAR, True, True, False,
        details={
            "base_sha256": words_sha256(base),
            "proposed_sha256": words_sha256(proposed),
            "rationale": rationale,
            "evidence_refs": refs,
            "review_only_changes": changes,
            "execution_surface": None,
        },
        blockers=[
            "RIR polarity, precedence, physical programming behavior, and cold recovery are not proven",
            "this grammar has no allocator, command representation, or execution transition",
        ],
    )


__all__ = [
    "FPF_FIELD_POLICIES",
    "IFF_RETARGET_POLICIES",
    "IFF_TARGET_POLICIES",
    "NATIVE_COLUMN_TARGETS",
    "FFRecordIntent",
    "FFReservePolicy",
    "FFWindowDescriptor",
    "FPFAction",
    "IFFDescriptor",
    "IFFModifyDwordIntent",
    "IFFReservePolicy",
    "IFFRetargetIntent",
    "IFFSetFieldIntent",
    "IFFWriteDwordIntent",
    "SWIFFBounds",
    "SWIFFSandbox",
    "SWIFFSnapshot",
    "StoragePlaneError",
    "decode_iff_suffix",
    "encode_ff_record",
    "plan_ff_append",
    "plan_fpf_actions",
    "plan_iff_prefix",
    "plan_iff_replacement",
    "plan_iff_retargets",
    "review_native_column_targets",
    "review_rir_change",
    "words_sha256",
]
