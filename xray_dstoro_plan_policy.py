# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only independent policy replay for the retained Danylo GA100 plan.

This verifies source-shaped backup and plan *data*. It neither reads a GPU nor
authorizes an operation. The exact policy and map digest refer to the retained
2026-11-21 release; another revision needs a separate audit and policy ID.
"""

from __future__ import annotations

import hashlib
import json
import struct
from collections.abc import Mapping


class DanyloPolicyError(ValueError):
    """The backup or plan does not satisfy this pinned offline policy."""


POLICY = "ga100-20c2-xpatrik-pcie-v2"
MAP_SHA256 = "4e931cc33ebb8c55c0ae1c2d0ce3b8107407b1888d76fad3e37db92087714b71"
SOURCE_SHA256 = "04c13b043a7003a13306c55e99b4585a4aa7bde2a97641dc91df5d06cb331a01"
FF_FIRST, FF_LAST = 222, 486
GROUPS = frozenset(("memory", "compute", "nvlink", "pcie-known", "pcie-full"))

# Source release's fixed field grammar, expressed independently as
# (option stem, feature group, chain, first bit, width).
FIELDS = (
    ("FBIO", "memory", 1, 83, 24),
    ("FBPA", "memory", 1, 107, 24),
    ("GPC", "compute", 1, 131, 8),
    *((f"TPC_GPC{i}", "compute", 1, 187 + 8 * i, 8) for i in range(8)),
    ("PES", "compute", 1, 251, 24),
    ("FBP", "memory", 1, 307, 12),
    ("ROP_L2", "memory", 1, 319, 24),
    ("NVLINK", "nvlink", 1, 368, 3),
)
STATUS_STEMS = frozenset(("FBIO", "FBPA", "FBP", "GPC", "NVLINK"))


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise DanyloPolicyError(message)


def _object(value, label: str) -> Mapping:
    _check(isinstance(value, Mapping), f"{label} must be an object")
    return value


def _integer(value, high: int, label: str) -> int:
    _check(type(value) is int and 0 <= value <= high, f"{label} is outside 0..{high}")
    return value


def _words(value, count: int, label: str) -> list[int]:
    _check(
        type(value) is list and len(value) == count, f"{label} must have {count} words"
    )
    return [_integer(word, 0xFFFFFFFF, f"{label}[{i}]") for i, word in enumerate(value)]


def _digest_json(value) -> str:
    try:
        payload = json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise DanyloPolicyError("backup cannot be canonically hashed") from exc
    return hashlib.sha256(payload).hexdigest()


def _digest_words(words: list[int]) -> str:
    return hashlib.sha256(struct.pack(f"<{len(words)}I", *words)).hexdigest()


def _popcount(value: int) -> int:
    """Count set bits on every supported Python runtime, including 3.9."""
    return bin(value).count("1")


def _replay(rows: list[int]) -> dict[tuple[int, int], int]:
    state = {}
    for row in range(FF_FIRST, FF_LAST + 1):
        word = rows[row]
        if word:
            _check(
                word & 0x20 == 0, f"IFF command appears in pinned FF pool at row {row}"
            )
            state[(word & 31, (word >> 6) & 1023)] = word >> 16
    return state


def _field(
    state: Mapping[tuple[int, int], int], chain: int, start: int, width: int
) -> int:
    return sum(
        ((state.get((chain, (start + bit) // 16), 0) >> ((start + bit) % 16)) & 1)
        << bit
        for bit in range(width)
    )


def _option(backup: Mapping, stem: str) -> int:
    options = _object(
        _object(backup.get("named"), "backup.named").get("options"),
        "backup.named.options",
    )
    name = f"NV_FUSE_OPT_{stem}"
    value = _integer(options.get(name), 0xFFFFFFFF, name)
    _check(
        value != 0xFFFFFFFF and value & 0xFFFF0000 != 0xBADF0000,
        f"{name} is inaccessible",
    )
    return value


def _backup_state(backup: Mapping) -> tuple[list[int], dict[tuple[int, int], int]]:
    _check(
        type(backup.get("schema")) is int and backup["schema"] == 1,
        "backup schema must be integer 1",
    )
    _check(backup.get("policy") == POLICY, "backup policy differs from pinned release")
    _check(backup.get("complete") is True, "backup is not marked complete")
    _check(
        backup.get("shadow_matches_main") is True,
        "backup FF shadow is not attested against MAIN",
    )
    _check(
        backup.get("map_hash") == MAP_SHA256,
        "backup register-map hash differs from pinned release",
    )
    rows = _words(backup.get("main"), 512, "backup.main")
    rir = _words(backup.get("rir"), 8, "backup.rir")
    _check(backup.get("main_hash") == _digest_words(rows), "backup MAIN digest differs")
    _check(backup.get("rir_hash") == _digest_words(rir), "backup RIR digest differs")
    identity = _object(backup.get("identity"), "backup.identity")
    serial = identity.get("serial")
    _check(
        type(serial) is str and bool(serial) and serial.isdigit(),
        "backup needs a decimal board serial",
    )
    _check(identity.get("pci_id") == "10de:20c2", "backup is not a 20c2 board")
    _check(
        any(rows[row] for row in range(FF_FIRST, FF_LAST + 1)),
        "backup has no FF history",
    )
    _check(
        any(rows[row] & 1 for row in (0, 1)),
        "physical programming-enable copies are absent",
    )
    _check(
        not any(rows[row] & 2 for row in (0, 1)),
        "physical programming-disable copy is present",
    )
    state = _replay(rows)
    status = _object(
        _object(backup.get("named"), "backup.named").get("status"),
        "backup.named.status",
    )
    for stem, _group, chain, start, width in FIELDS:
        disabled = _option(backup, f"{stem}_DISABLE")
        defective = _option(backup, f"{stem}_DEFECTIVE")
        _check(defective < 1 << width, f"{stem} defect mask exceeds width")
        _check(
            _field(state, chain, start, width) == disabled,
            f"{stem} physical FF and option shadow disagree",
        )
        _check(
            disabled & defective == defective, f"{stem} shadow enables a known defect"
        )
        status_name = (
            f"STATUS_OPT_TPC_GPC[{stem[-1]}]"
            if stem.startswith("TPC_GPC")
            else f"STATUS_OPT_{stem}"
            if stem in STATUS_STEMS
            else None
        )
        if status_name is not None:
            effective = _integer(status.get(status_name), 0xFFFFFFFF, status_name)
            _check(
                effective != 0xFFFFFFFF and effective & 0xFFFF0000 != 0xBADF0000,
                f"{status_name} is inaccessible",
            )
            _check(
                effective & defective == defective,
                f"{status_name} enables a known defect",
            )
    for stem, start in (("PCIE_DEVIDA", 593), ("PCIE_DEVIDB", 609)):
        _check(
            _field(state, 2, start, 16) == _option(backup, stem) == 0x20C2,
            f"{stem} physical identity disagrees",
        )
    _check(
        _field(state, 2, 730, 32) == _option(backup, "PCIE_MAGIC_BITS_D"),
        "PCIE_MAGIC_BITS_D physical and shadow values disagree",
    )
    for stem, start in (
        ("PCIE_BOOT_GEN23_DISABLE", 790),
        ("PCIE_BOOT_GEN3_DISABLE", 791),
    ):
        _check(
            _field(state, 2, start, 1) == _option(backup, stem),
            f"{stem} physical and shadow values disagree",
        )
    for i in range(8):
        _check(
            _option(backup, f"TPC_GPC{i}_RECONFIG") <= 255,
            f"TPC_GPC{i}_RECONFIG is invalid",
        )
    return rows, state


def _expected_changes(
    backup: Mapping, selected: list[str], base: Mapping[tuple[int, int], int]
) -> dict[str, tuple]:
    allowed = {}
    for stem, group, chain, start, width in FIELDS:
        if group in selected:
            allowed[stem] = (
                chain,
                start,
                width,
                _option(backup, f"{stem}_DISABLE"),
                _option(backup, f"{stem}_DEFECTIVE"),
            )
    if "pcie-known" in selected or "pcie-full" in selected:
        for stem, start in (
            ("PCIE_BOOT_GEN23_DISABLE", 790),
            ("PCIE_BOOT_GEN3_DISABLE", 791),
        ):
            allowed[stem] = (2, start, 1, _option(backup, stem), 0)
        magic = _option(backup, "PCIE_MAGIC_BITS_D")
        if "pcie-full" in selected:
            target = magic & ~sum(1 << bit for bit in (19, 22, 25, 26, 28))
            _check(
                target == 0x00200000, "full PCIe profile has unrecognized MAGIC_D bits"
            )
            gen3 = _option(backup, "DISABLE_GEN3_SPEED")
            _check(gen3 in (0, 1), "Gen3 speed shadow is invalid")
            _check(
                gen3 == 0 or _field(base, 2, 625, 1) != 0
                or _field(base, 2, 633, 1) != 0,
                "Gen3 candidate bits disagree with speed shadow",
            )
            for bit in (1, 9):
                allowed[f"PCIE_GEN3_CANDIDATE_BIT{bit}"] = (
                    2,
                    624 + bit,
                    1,
                    _field(base, 2, 624 + bit, 1),
                    0,
                )
            allowed["PCIE_MAGIC_BITS_D"] = (2, 730, 32, magic, target)
        else:
            allowed["PCIE_MAGIC_BITS_D[25]"] = (2, 755, 1, (magic >> 25) & 1, 0)
    return allowed


def _prediction(backup: Mapping, selected: list[str]) -> dict[str, int]:
    gpc = _option(backup, "GPC_DEFECTIVE" if "compute" in selected else "GPC_DISABLE")
    tpcs = [
        _option(
            backup,
            f"TPC_GPC{i}_" + ("DEFECTIVE" if "compute" in selected else "DISABLE"),
        )
        for i in range(8)
    ]
    reconfig = [_option(backup, f"TPC_GPC{i}_RECONFIG") for i in range(8)]
    fbp = _option(backup, "FBP_DEFECTIVE" if "memory" in selected else "FBP_DISABLE")
    if "memory" in selected:
        _check(
            _popcount(fbp) >= 2, "memory target exceeds pinned 80-GiB geometry scope"
        )
    return {
        "hbm_geometry_ceiling_gib": 8 * (12 - _popcount(fbp)),
        "sm_with_reconfig_retained": sum(
            2 * (8 - _popcount(tpcs[i] | reconfig[i]))
            for i in range(8)
            if not gpc & (1 << i)
        ),
    }


def validate_danylo_plan(backup, plan) -> dict:
    """Return exact offline replay and checks; refuse unsupported claims.

    No GPU, filesystem, network, or programming operation occurs here. The
    result's authority flags remain false regardless of successful validation.
    """
    backup = _object(backup, "backup")
    plan = _object(plan, "plan")
    rows, base = _backup_state(backup)
    _check(
        type(plan.get("schema")) is int and plan["schema"] == 1,
        "plan schema must be integer 1",
    )
    _check(plan.get("policy") == POLICY, "plan policy differs")
    _check(plan.get("backup_hash") == _digest_json(backup), "plan backup hash differs")
    _check(plan.get("identity") == backup["identity"], "plan identity differs")
    selected = plan.get("features")
    _check(
        type(selected) is list
        and bool(selected)
        and all(type(name) is str for name in selected)
        and selected == sorted(set(selected))
        and set(selected) <= GROUPS,
        "plan feature set is unsupported or noncanonical",
    )
    _check(
        not {"pcie-full", "pcie-known"} <= set(selected),
        "PCIe profiles are mutually exclusive",
    )
    _check(
        ("memory" in selected) == ("compute" in selected),
        "memory and compute must be selected together",
    )
    expected = _expected_changes(backup, selected, base)
    changes = plan.get("changes")
    _check(
        type(changes) is list and len(changes) == len(expected),
        "plan field-change count differs from selected policy",
    )
    seen_names = set()
    permitted_bits: dict[tuple[int, int], int] = {}
    for index, raw in enumerate(changes):
        item = _object(raw, f"changes[{index}]")
        name = item.get("name")
        if type(name) is not str or name not in expected or name in seen_names:
            raise DanyloPolicyError(
                f"changes[{index}] has unknown or repeated field"
            )
        seen_names.add(name)
        chain, first, width, before, after = expected[name]
        actual = (
            _integer(item.get("chain"), 31, f"{name}.chain"),
            _integer(item.get("bit"), 16383, f"{name}.bit"),
            _integer(item.get("width"), 32, f"{name}.width"),
            _integer(item.get("before"), 0xFFFFFFFF, f"{name}.before"),
            _integer(item.get("after"), 0xFFFFFFFF, f"{name}.after"),
        )
        _check(
            actual == (chain, first, width, before, after),
            f"{name} coordinates or target differ from pinned policy",
        )
        for bit in range(first, first + width):
            key = chain, bit // 16
            permitted_bits[key] = permitted_bits.get(key, 0) | 1 << (bit % 16)
    _check(seen_names == set(expected), "plan omits a selected field")
    records = plan.get("records")
    _check(type(records) is list, "plan records must be a list")
    used = [row for row in range(FF_FIRST, FF_LAST + 1) if rows[row]]
    last_used = max(used)
    post = list(rows)
    seen_rows, seen_blocks = set(), set()
    for index, raw in enumerate(records):
        rec = _object(raw, f"records[{index}]")
        row = _integer(rec.get("row"), FF_LAST, f"records[{index}].row")
        chain = _integer(rec.get("chain"), 31, f"records[{index}].chain")
        block = _integer(rec.get("block"), 1023, f"records[{index}].block")
        before = _integer(rec.get("old"), 0xFFFF, f"records[{index}].old")
        after = _integer(rec.get("new"), 0xFFFF, f"records[{index}].new")
        encoded = _integer(rec.get("record"), 0xFFFFFFFF, f"records[{index}].record")
        key = chain, block
        _check(
            last_used < row <= FF_LAST and row not in seen_rows and rows[row] == 0,
            f"records[{index}] has occupied/repeated/out-of-pool row",
        )
        _check(key not in seen_blocks, f"records[{index}] repeats a chain/block")
        _check(before == base.get(key, 0), f"records[{index}] old block differs")
        _check(
            encoded == (after << 16) | (block << 6) | chain,
            f"records[{index}] has incorrect encoding",
        )
        _check(
            ((before ^ after) & ~permitted_bits.get(key, 0)) == 0,
            f"records[{index}] changes unselected bits",
        )
        seen_rows.add(row)
        seen_blocks.add(key)
        post[row] = encoded
    final = _replay(post)
    for name, (chain, first, width, _before, after) in expected.items():
        _check(
            _field(final, chain, first, width) == after,
            f"{name} declared target not reached",
        )
    for key in base.keys() | final.keys():
        _check(
            ((base.get(key, 0) ^ final.get(key, 0)) & ~permitted_bits.get(key, 0)) == 0,
            "unselected neighboring FF bits changed",
        )
    for stem, _group, chain, first, width in FIELDS:
        defects = _option(backup, f"{stem}_DEFECTIVE")
        _check(
            _field(final, chain, first, width) & defects == defects,
            f"{stem} final state clears known defects",
        )
    for first in (593, 609):
        _check(
            _field(final, 2, first, 16) == 0x20C2, "plan changes CMP device identity"
        )
    predicted = _prediction(backup, selected)
    actual_prediction = _object(plan.get("prediction"), "plan.prediction")
    _check(
        set(actual_prediction) == set(predicted)
        and all(
            type(actual_prediction[key]) is int and actual_prediction[key] == value
            for key, value in predicted.items()
        ),
        "plan resource prediction differs from pinned formula",
    )
    limits = plan.get("limits")
    _check(
        type(limits) is list and all(type(x) is str and x for x in limits),
        "plan limits must be a list of nonempty text",
    )
    return {
        "policy": POLICY,
        "map_hash": MAP_SHA256,
        "source_sha256": SOURCE_SHA256,
        "base_rows": list(rows),
        "post_rows": post,
        "decoded_base": dict(base),
        "decoded_post": final,
        "declared_targets_verified": True,
        "selected_bit_masks_verified": True,
        "known_defects_preserved": True,
        "identity_preserved": True,
        "record_count": len(records),
        "prediction": predicted,
        "execution_authorized": False,
        "physically_validated": False,
    }
