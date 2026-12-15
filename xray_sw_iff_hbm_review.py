# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline review of one eight-register GA100 HBM SW-IFF experiment.

This module accepts captured images and claimed observations.  It has no
hardware transport, execution method, or relationship to permanent-IFF target
policy.  A consistent report cannot authenticate a capture or authorize a
volatile or irreversible operation.
"""

from __future__ import annotations

import re
from typing import Any

from xray_storage_planes import (
    MAIN_ROWS,
    RIR_ROWS,
    IFFDescriptor,
    decode_iff_suffix,
    words_sha256,
)

REQUEST_SCHEMA = "170hx-xray-hbm-swiff-review-request-v1"
REPORT_SCHEMA = "170hx-xray-hbm-swiff-review-report-v1"
HEX_WORD = re.compile(r"^0x[0-9a-f]{8}$")
HEX_DIGEST = re.compile(r"^[0-9a-f]{64}$")
PAIR_MAP = {
    "0-3": (0, 3),
    "1-4": (1, 4),
    "2-5": (2, 5),
    "6-11": (6, 11),
    "7-8": (7, 8),
    "9-10": (9, 10),
}
FIELD_ADDRESSES = {
    "OPT_FBP_DISABLE": 0x00820364,
    "OPT_FBPA_DISABLE": 0x00820368,
    "OPT_FBIO_DISABLE": 0x0082036C,
    "OPT_ROP_L2_DISABLE": 0x008202C4,
    "OPT_FBP_DEFECTIVE": 0x008205CC,
    "OPT_FBPA_DEFECTIVE": 0x008205D0,
    "OPT_FBIO_DEFECTIVE": 0x008205D4,
    "OPT_ROP_L2_DEFECTIVE": 0x008205E8,
}
FIELDS = tuple(FIELD_ADDRESSES)
FBP_FIELDS = ("OPT_FBP_DISABLE", "OPT_FBP_DEFECTIVE")
COMPANION_FIELDS = tuple(field for field in FIELDS if field not in FBP_FIELDS)


class HBMReviewError(ValueError):
    """The review request is incomplete, inconsistent, or out of scope."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise HBMReviewError(message)


def _object(value: Any, label: str, required: tuple[str, ...]) -> dict[str, Any]:
    _require(isinstance(value, dict), f"{label} must be an object")
    _require(set(value) == set(required), f"{label} must contain exactly {required}")
    return value


def _u32(value: Any, label: str) -> int:
    _require(
        isinstance(value, str) and HEX_WORD.fullmatch(value) is not None,
        f"{label} must be a lowercase eight-digit hex word",
    )
    return int(value, 16)


def _digest(value: Any, label: str) -> str:
    _require(
        isinstance(value, str) and HEX_DIGEST.fullmatch(value) is not None,
        f"{label} must be a lowercase SHA-256 digest",
    )
    return value


def _index(value: Any, label: str) -> int:
    _require(
        type(value) is int and 0 <= value < MAIN_ROWS,
        f"{label} must be a MAIN row index",
    )
    return value


def _words(value: Any, count: int, label: str) -> list[int]:
    _require(
        isinstance(value, list) and len(value) == count,
        f"{label} must contain exactly {count} words",
    )
    return [_u32(word, f"{label}[{index}]") for index, word in enumerate(value)]


def _hex(value: int) -> str:
    return f"0x{value:08x}"


def _expand_fbp(mask: int) -> int:
    """Expand each of twelve FBP bits to one two-bit companion field."""
    return sum(3 << (2 * bit) for bit in range(12) if mask & (1 << bit))


def _popcount(value: int) -> int:
    # int.bit_count() is unavailable on the oldest supported Python 3.9 host.
    return bin(value).count("1")  # noqa: FURB161


def _option_words(value: Any, label: str) -> dict[str, int]:
    obj = _object(value, label, FIELDS)
    words = {field: _u32(obj[field], f"{label}.{field}") for field in FIELDS}
    for kind in ("DISABLE", "DEFECTIVE"):
        fbp = words[f"OPT_FBP_{kind}"]
        _require(fbp <= 0xFFF, f"{label} OPT_FBP_{kind} exceeds twelve bits")
        expanded = _expand_fbp(fbp)
        for prefix in ("OPT_FBPA", "OPT_FBIO", "OPT_ROP_L2"):
            name = f"{prefix}_{kind}"
            _require(
                words[name] == expanded,
                f"{label}.{name} disagrees with FBP two-bit expansion",
            )
    return words


def _iff_descriptor(value: Any, main: list[int]) -> IFFDescriptor:
    keys = (
        "fuseless_start",
        "fuseless_end",
        "active_start",
        "active_last",
        "live_start",
        "live_last",
        "image_sha256",
        "suffix_sha256",
        "source",
        "sw_override_active",
        "sw_fusing_active",
    )
    obj = _object(value, "baseline.iff", keys)
    start = _index(obj["fuseless_start"], "baseline.iff.fuseless_start")
    end = _index(obj["fuseless_end"], "baseline.iff.fuseless_end")
    active_start = _index(obj["active_start"], "baseline.iff.active_start")
    active_last = _index(obj["active_last"], "baseline.iff.active_last")
    live_start = _index(obj["live_start"], "baseline.iff.live_start")
    live_last = _index(obj["live_last"], "baseline.iff.live_last")
    _require(
        start <= active_start <= active_last <= end,
        "baseline.iff must have a nonempty active stock interval within live bounds",
    )
    _require(
        (live_start, live_last) == (active_start, active_last),
        "baseline physical/live IFF bounds describe different epochs",
    )
    image_digest = _digest(obj["image_sha256"], "baseline.iff.image_sha256")
    suffix_digest = _digest(obj["suffix_sha256"], "baseline.iff.suffix_sha256")
    _require(image_digest == words_sha256(main), "baseline MAIN digest mismatch")
    _require(
        suffix_digest == words_sha256(main[active_start : end + 1]),
        "baseline physical IFF suffix digest mismatch",
    )
    _require(
        isinstance(obj["source"], str) and bool(obj["source"].strip()),
        "baseline.iff.source must identify the capture",
    )
    _require(
        obj["sw_override_active"] is False and obj["sw_fusing_active"] is False,
        "baseline physical IFF requires both software controls inactive",
    )
    return IFFDescriptor(
        start,
        end,
        active_start,
        active_last,
        image_digest,
        suffix_digest,
        obj["source"],
        live_start=live_start,
        live_last=live_last,
        sw_override_active=False,
        sw_fusing_active=False,
    )


def _fixed_write(address: int, value: int) -> list[int]:
    # Fixed named diagnostic fields only.  This is never accepted as a writer.
    return [((address >> 2) << 6) | 0x3D, value]


def review(request: Any) -> dict[str, Any]:
    """Check one proposed HBM pair and classify caller-supplied observations."""
    obj = _object(
        request,
        "request",
        ("schema", "card", "baseline", "selection", "post_flr", "post_cold"),
    )
    _require(obj["schema"] == REQUEST_SCHEMA, "wrong review request schema")
    card = _object(
        obj["card"], "card", ("card_identity_sha256", "board_identity_sha256")
    )
    card_id = _digest(card["card_identity_sha256"], "card.card_identity_sha256")
    board_id = _digest(card["board_identity_sha256"], "card.board_identity_sha256")
    baseline = _object(
        obj["baseline"],
        "baseline",
        (
            "main_words",
            "rir_words",
            "iff",
            "stock_iff_words",
            "option_registers",
            "capture_id",
            "gfw_boot",
            "status_opt_fbp",
        ),
    )
    main = _words(baseline["main_words"], MAIN_ROWS, "baseline.main_words")
    rir = _words(baseline["rir_words"], RIR_ROWS, "baseline.rir_words")
    _require(
        isinstance(baseline["capture_id"], str)
        and bool(baseline["capture_id"].strip()),
        "baseline.capture_id is required",
    )
    iff = _iff_descriptor(baseline["iff"], main)
    decoded = decode_iff_suffix(main, iff)
    _require(
        decoded["evidence_stages"]["representable"],
        "baseline physical IFF does not decode: " + "; ".join(decoded["blockers"]),
    )
    stock = _words(
        baseline["stock_iff_words"],
        iff.active_last - iff.active_start + 1,
        "baseline.stock_iff_words",
    )
    _require(
        stock == main[iff.active_start : iff.active_last + 1],
        "supplied stock IFF must match the bound physical MAIN interval exactly",
    )
    options = _option_words(baseline["option_registers"], "baseline.option_registers")
    baseline_gfw = _u32(baseline["gfw_boot"], "baseline.gfw_boot")
    baseline_status = _u32(baseline["status_opt_fbp"], "baseline.status_opt_fbp")
    _require(baseline_gfw == 0x3FF, "baseline GFW_BOOT is not complete (0x3ff)")
    _require(
        baseline_status == options["OPT_FBP_DISABLE"],
        "baseline STATUS_OPT_FBP differs from baseline FBP disable field",
    )
    _require(
        options["OPT_FBP_DEFECTIVE"] & ~options["OPT_FBP_DISABLE"] == 0,
        "baseline DEFECTIVE bits must be a subset of DISABLE bits in this model",
    )

    selection = _object(
        obj["selection"], "selection", ("pair_id", "fbp_mask", "companion_mask")
    )
    pair_id = selection["pair_id"]
    _require(
        isinstance(pair_id, str) and pair_id in PAIR_MAP,
        "selection.pair_id is not one of the six fixed GA100 pair hypotheses",
    )
    pair = PAIR_MAP[pair_id]
    pair_mask = sum(1 << bit for bit in pair)
    companion_mask = _expand_fbp(pair_mask)
    _require(
        _u32(selection["fbp_mask"], "selection.fbp_mask") == pair_mask,
        "selection.fbp_mask does not match pair_id",
    )
    _require(
        _u32(selection["companion_mask"], "selection.companion_mask") == companion_mask,
        "selection.companion_mask does not match pair_id",
    )
    for name in FBP_FIELDS:
        _require(
            options[name] & pair_mask == pair_mask,
            f"baseline {name} does not disable both selected FBPs",
        )
    target = {}
    for name in FIELDS:
        mask = pair_mask if name in FBP_FIELDS else companion_mask
        target[name] = options[name] & ~mask
    _require(
        target["OPT_FBP_DEFECTIVE"] & ~target["OPT_FBP_DISABLE"] == 0,
        "target DEFECTIVE bits exceed target DISABLE bits",
    )

    # Review the reported stock-first composition, with EN_SW first and the
    # eight fixed HBM option fields last.  No generic address input exists.
    sw_words = _fixed_write(0x00820040, 1) + stock
    for name in FIELDS:
        sw_words.extend(_fixed_write(FIELD_ADDRESSES[name], target[name]))
    sw_start = iff.active_last - len(sw_words) + 1
    _require(
        sw_start >= iff.fuseless_start,
        "SW-IFF preview exceeds the captured fuseless interval",
    )
    _require(
        all(word == 0xFFFFFFFF for word in main[sw_start : iff.active_start]),
        "SW-IFF preview overlaps nonblank physical FF rows",
    )
    _require(
        sw_start + len(sw_words) - 1 == iff.active_last,
        "SW-IFF preview interval arithmetic failed",
    )

    checks = {
        "baseline_complete_and_bound": True,
        "pair_and_companions_consistent": True,
        "post_flr_capture_submitted": obj["post_flr"] is not None,
        "post_flr_claim_consistent": False,
        "post_flr_physical_main_submitted": False,
        "post_flr_physical_main_unchanged_claim_consistent": False,
        "post_cold_capture_submitted": obj["post_cold"] is not None,
        "post_cold_restoration_claim_consistent": False,
    }
    issues: list[str] = []
    reported_observations: dict[str, Any] = {}
    if obj["post_flr"] is not None:
        flr = _object(
            obj["post_flr"],
            "post_flr",
            (
                "visible_swiff_image_words",
                "physical_main_words",
                "rir_words",
                "iff_start",
                "iff_last",
                "option_registers",
                "gfw_boot",
                "status_opt_fbp",
                "active_ltcs",
                "mmu_lmr",
                "capture_id",
                "card_identity_sha256",
                "board_identity_sha256",
            ),
        )
        flr_visible = _words(
            flr["visible_swiff_image_words"],
            MAIN_ROWS,
            "post_flr.visible_swiff_image_words",
        )
        flr_rir = _words(flr["rir_words"], RIR_ROWS, "post_flr.rir_words")
        if flr["physical_main_words"] is not None:
            physical_main = _words(
                flr["physical_main_words"], MAIN_ROWS, "post_flr.physical_main_words"
            )
            checks["post_flr_physical_main_submitted"] = True
            physical_ok = physical_main == main
            checks["post_flr_physical_main_unchanged_claim_consistent"] = physical_ok
            if not physical_ok:
                issues.append("submitted physical post-FLR MAIN differs from baseline")
            physical_digest: str | None = words_sha256(physical_main)
        else:
            physical_digest = None
        flr_options = _option_words(
            flr["option_registers"], "post_flr.option_registers"
        )
        _require(
            isinstance(flr["capture_id"], str) and bool(flr["capture_id"].strip()),
            "post_flr.capture_id is required",
        )
        _require(
            flr["capture_id"] != baseline["capture_id"],
            "post_flr.capture_id must differ from baseline",
        )
        _require(
            _digest(flr["card_identity_sha256"], "post_flr.card_identity_sha256")
            == card_id,
            "post_flr card identity differs from baseline",
        )
        _require(
            _digest(flr["board_identity_sha256"], "post_flr.board_identity_sha256")
            == board_id,
            "post_flr board identity differs from baseline",
        )
        flr_start = _index(flr["iff_start"], "post_flr.iff_start")
        flr_last = _index(flr["iff_last"], "post_flr.iff_last")
        gfw = _u32(flr["gfw_boot"], "post_flr.gfw_boot")
        status = _u32(flr["status_opt_fbp"], "post_flr.status_opt_fbp")
        mmu_lmr = _u32(flr["mmu_lmr"], "post_flr.mmu_lmr")
        ltcs = flr["active_ltcs"]
        _require(
            type(ltcs) is int and 0 <= ltcs <= 24,
            "post_flr.active_ltcs must be an integer from 0 to 24",
        )
        expected_main = main.copy()
        expected_main[sw_start : iff.active_last + 1] = sw_words
        if flr_visible != expected_main:
            issues.append(
                "submitted post-FLR volatile SW-IFF view differs from preview"
            )
        if flr_rir != rir:
            issues.append("submitted post-FLR RIR differs from baseline")
        if (flr_start, flr_last) != (sw_start, iff.active_last):
            issues.append("submitted post-FLR IFF interval differs from preview")
        if flr_options != target:
            issues.append("submitted post-FLR options differ from eight targets")
        if gfw != 0x3FF:
            issues.append("submitted post-FLR GFW_BOOT is not complete (0x3ff)")
        if status != target["OPT_FBP_DISABLE"]:
            issues.append("submitted post-FLR STATUS_OPT_FBP differs from target")
        expected_ltcs = 2 * (12 - _popcount(target["OPT_FBP_DISABLE"]))
        if ltcs != expected_ltcs:
            issues.append(
                "submitted post-FLR active LTC count differs from FBP arithmetic"
            )
        checks["post_flr_claim_consistent"] = not issues
        reported_observations["post_flr"] = {
            "capture_id": flr["capture_id"],
            "visible_swiff_image_sha256": words_sha256(flr_visible),
            "physical_main_sha256": physical_digest,
            "rir_sha256": words_sha256(flr_rir),
            "gfw_boot": _hex(gfw),
            "status_opt_fbp": _hex(status),
            "active_ltcs": ltcs,
            "mmu_lmr": _hex(mmu_lmr),
        }
    if obj["post_cold"] is not None:
        cold = _object(
            obj["post_cold"],
            "post_cold",
            (
                "main_words",
                "rir_words",
                "option_registers",
                "capture_id",
                "card_identity_sha256",
                "board_identity_sha256",
                "iff_start",
                "iff_last",
                "en_sw_override",
                "iff_sw_fusing",
                "gfw_boot",
                "status_opt_fbp",
            ),
        )
        cold_main = _words(cold["main_words"], MAIN_ROWS, "post_cold.main_words")
        cold_rir = _words(cold["rir_words"], RIR_ROWS, "post_cold.rir_words")
        cold_options = _option_words(
            cold["option_registers"], "post_cold.option_registers"
        )
        _require(
            isinstance(cold["capture_id"], str) and bool(cold["capture_id"].strip()),
            "post_cold.capture_id is required",
        )
        _require(
            cold["capture_id"] != baseline["capture_id"],
            "post_cold.capture_id must differ from baseline",
        )
        if obj["post_flr"] is not None:
            _require(
                cold["capture_id"] != obj["post_flr"]["capture_id"],
                "post_cold.capture_id must differ from post_flr",
            )
        _require(
            _digest(cold["card_identity_sha256"], "post_cold.card_identity_sha256")
            == card_id,
            "post_cold card identity differs from baseline",
        )
        _require(
            _digest(cold["board_identity_sha256"], "post_cold.board_identity_sha256")
            == board_id,
            "post_cold board identity differs from baseline",
        )
        cold_start = _index(cold["iff_start"], "post_cold.iff_start")
        cold_last = _index(cold["iff_last"], "post_cold.iff_last")
        _require(
            type(cold["en_sw_override"]) is bool,
            "post_cold.en_sw_override must be boolean",
        )
        _require(
            type(cold["iff_sw_fusing"]) is bool,
            "post_cold.iff_sw_fusing must be boolean",
        )
        cold_gfw = _u32(cold["gfw_boot"], "post_cold.gfw_boot")
        cold_status = _u32(cold["status_opt_fbp"], "post_cold.status_opt_fbp")
        cold_ok = (
            cold_main == main
            and cold_rir == rir
            and cold_options == options
            and (cold_start, cold_last) == (iff.active_start, iff.active_last)
            and cold["en_sw_override"] is False
            and cold["iff_sw_fusing"] is False
            and cold_gfw == baseline_gfw
            and cold_status == baseline_status
        )
        if not cold_ok:
            issues.append(
                "submitted cold MAIN/RIR/options/IFF state did not restore to baseline"
            )
        checks["post_cold_restoration_claim_consistent"] = cold_ok
        reported_observations["post_cold"] = {
            "capture_id": cold["capture_id"],
            "main_sha256": words_sha256(cold_main),
            "rir_sha256": words_sha256(cold_rir),
            "iff_start": cold_start,
            "iff_last": cold_last,
            "en_sw_override": cold["en_sw_override"],
            "iff_sw_fusing": cold["iff_sw_fusing"],
            "gfw_boot": _hex(cold_gfw),
            "status_opt_fbp": _hex(cold_status),
        }

    return {
        "schema": REPORT_SCHEMA,
        "card_identity_sha256": card_id,
        "board_identity_sha256": board_id,
        "baseline_capture_id": baseline["capture_id"],
        "main_sha256": words_sha256(main),
        "rir_sha256": words_sha256(rir),
        "stock_iff_sha256": words_sha256(stock),
        "baseline_gfw_boot": _hex(baseline_gfw),
        "baseline_status_opt_fbp": _hex(baseline_status),
        "selection": {
            "pair_id": pair_id,
            "fbp_mask": _hex(pair_mask),
            "companion_mask": _hex(companion_mask),
            "physical_pair_mapping_proven": False,
        },
        "target_option_registers": {name: _hex(target[name]) for name in FIELDS},
        "swiff_preview": {
            "layout": "en-sw-first-stock-first-eight-fixed-hbm-fields",
            "start": sw_start,
            "last": iff.active_last,
            "word_count": len(sw_words),
            "words_sha256": words_sha256(sw_words),
            "words": [_hex(word) for word in sw_words],
        },
        "theoretical_active_fbp": 12 - _popcount(target["OPT_FBP_DISABLE"]),
        "theoretical_hbm_gib": 8 * (12 - _popcount(target["OPT_FBP_DISABLE"])),
        "checks": checks,
        "reported_observations": reported_observations,
        "issues": issues,
        "execution_authorized": False,
        "hardware_access_performed": False,
        "volatile_write_performed": False,
        "otp_write_performed": False,
        "physical_validation_proven": False,
        "limitations": [
            "Caller-supplied post-FLR and cold captures are claims, not authenticated proof.",
            "Separate physical and volatile arrays have no independent acquisition attestation.",
            "Bound physical IFF bytes are not proof that the stream is factory stock.",
            "Full two-bit companion expansion is a narrow pair model; partial defects are refused.",
            "FBP status equality and two LTCs per FBP are specimen-model checks, not universal GA100 rules.",
            "Pair topology and 8 GiB per active FBP are hypotheses, not a population guarantee.",
            "No memory health, ECC, Xid, driver capacity, or long-run stability test is performed.",
            "A consistent preview is never a live SW-IFF or permanent fuse authorization.",
        ],
    }
