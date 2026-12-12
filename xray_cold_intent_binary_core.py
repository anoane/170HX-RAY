#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Review-only fixed binary fixture for a future signed cold-intent profile.

This is not a complete plan or signature format. It cannot authorize hardware.
It captures an independently parseable subset of a validated v3 JSON intent.
"""

from __future__ import annotations

import datetime
import hashlib
import re
import struct
from typing import Any, NoReturn

import xray_cold_intent_v3 as cold
import xray_crypto as crypto

MAGIC = b"XRAYCIF0"
VERSION = 0
HEADER = struct.Struct("<8sHHI32s")
SCALARS = struct.Struct("<32s32sQIHBBBBHHHHHIQQ")
HASHES = struct.Struct("<" + "32s" * 9)
IMAGES = struct.Struct("<1040I")
TOTAL_BYTES = HEADER.size + SCALARS.size + HASHES.size + IMAGES.size
BDF_RE = re.compile(r"^([0-9a-f]{4}):([0-9a-f]{2}):([0-9a-f]{2})\.([0-7])$")
HASH_KEYS = (
    "main_pre_sha256",
    "main_post_sha256",
    "rir_pre_sha256",
    "rir_post_sha256",
    "main_pre_idv2",
    "main_post_idv2",
    "policy_sha256",
    "waveform_profile_sha256",
    "programming_profile_sha256",
)


class BinaryCoreError(ValueError):
    """The review-only binary core fixture is malformed or inconsistent."""


def _fail(message: str) -> NoReturn:
    raise BinaryCoreError(message)


def _digest_bytes(value: str, label: str) -> bytes:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        _fail(label + " is not a lowercase SHA-256 digest")
    result = bytes.fromhex(value)
    if result == bytes(32):
        _fail(label + " cannot be zero")
    return result


def _whole_utc_seconds(value: str, label: str) -> int:
    try:
        observed = crypto._cib1_timestamp(value, label)
    except crypto.NativePlanError as exc:
        raise BinaryCoreError(str(exc)) from exc
    if observed.microsecond:
        _fail(label + " has subsecond precision not represented by this fixture")
    delta = observed - datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
    seconds = delta.days * 86400 + delta.seconds
    if not 0 <= seconds < 1 << 64:
        _fail(label + " is out of the unsigned binary range")
    return seconds


def _words(values: list[str], count: int, label: str) -> list[int]:
    if not isinstance(values, list) or len(values) != count:
        _fail(label + " must have the complete image")
    result = []
    for index, value in enumerate(values):
        if not isinstance(value, str) or re.fullmatch(r"0x[0-9a-f]{8}", value) is None:
            _fail(f"{label}[{index}] is not a canonical u32")
        result.append(int(value, 16))
    return result


def _pci_fields(pci: dict[str, Any]) -> tuple[int, ...]:
    match = BDF_RE.fullmatch(pci["domain_bdf"])
    if match is None:
        _fail("PCI BDF is not canonical")
    domain, bus, slot, function = (int(item, 16) for item in match.groups())
    if slot > 31:
        _fail("PCI slot exceeds 31")
    return (
        domain,
        bus,
        slot,
        function,
        int(pci["revision"], 16),
        int(pci["vendor"], 16),
        int(pci["device"], 16),
        int(pci["subsystem_vendor"], 16),
        int(pci["subsystem_device"], 16),
        int(pci["pci_class"], 16),
    )


def encode_core_fixture(intent_bytes: bytes) -> bytes:
    """Project a validated v3 intent into a non-signable fixed binary fixture."""
    try:
        intent = cold.load_cold_intent(intent_bytes)
    except cold.ColdIntentError as exc:
        raise BinaryCoreError(str(exc)) from exc
    main = intent["planes"]["main"]
    rir = intent["planes"]["rir"]
    images = (
        _words(main["pre_words"], 512, "MAIN pre"),
        _words(main["post_words"], 512, "MAIN post"),
        _words(rir["pre_words"], 8, "RIR pre"),
        _words(rir["post_words"], 8, "RIR post"),
    )
    pci = _pci_fields(intent["target"]["pci"])
    scalar_bytes = SCALARS.pack(
        hashlib.sha256(intent_bytes).digest(),
        _digest_bytes(intent["cold_capture_binding"]["sha256"], "cold capture"),
        intent["cold_capture_binding"]["size_bytes"],
        intent["campaign"]["epoch_index"],
        *pci[:9],
        int(intent["runtime_requirements"]["expected_held_pci"]["device"], 16),
        pci[9],
        _whole_utc_seconds(intent["validity"]["not_before_utc"], "not before"),
        _whole_utc_seconds(intent["validity"]["expires_utc"], "expiry"),
    )
    hash_values = (
        main["pre_sha256"],
        main["post_sha256"],
        rir["pre_sha256"],
        rir["post_sha256"],
        main["pre_idv2"],
        main["post_idv2"],
        intent["authorization_policy"]["policy_sha256"],
        intent["glitch_constraints"]["waveform_profile_sha256"],
        intent["programming_binding"]["profile_sha256"],
    )
    payload = (
        scalar_bytes
        + HASHES.pack(
            *(_digest_bytes(value, name) for name, value in zip(HASH_KEYS, hash_values))
        )
        + IMAGES.pack(*(word for image in images for word in image))
    )
    if HEADER.size + len(payload) != TOTAL_BYTES:
        _fail("internal fixed-length mismatch")
    header = HEADER.pack(
        MAGIC, VERSION, 0, TOTAL_BYTES, hashlib.sha256(payload).digest()
    )
    encoded = header + payload
    decode_core_fixture(encoded)
    return encoded


def decode_core_fixture(data: bytes) -> dict[str, Any]:
    """Strictly parse and cross-check a review-only binary core fixture."""
    if not isinstance(data, bytes) or len(data) != TOTAL_BYTES:
        _fail("binary core has an invalid exact length")
    magic, version, flags, total, payload_hash = HEADER.unpack_from(data)
    if magic != MAGIC or version != VERSION or flags or total != TOTAL_BYTES:
        _fail("binary core header is not canonical")
    payload = data[HEADER.size :]
    if hashlib.sha256(payload).digest() != payload_hash:
        _fail("binary core payload digest mismatch")
    scalar_values = SCALARS.unpack_from(data, HEADER.size)
    (
        source_hash,
        cold_hash,
        cold_size,
        epoch,
        domain,
        bus,
        slot,
        function,
        revision,
        vendor,
        device,
        subvendor,
        subdevice,
        held_device,
        pci_class,
        not_before,
        expiry,
    ) = scalar_values
    if (
        not cold_size
        or slot > 31
        or function > 7
        or vendor != 0x10DE
        or device != 0x20C2
        or held_device != 0x2080
        or pci_class > 0xFFFFFF
        or not_before >= expiry
    ):
        _fail("binary core scalar constraint failed")
    for name, value in (("source", source_hash), ("cold capture", cold_hash)):
        if value == bytes(32):
            _fail(name + " digest cannot be zero")
    offset = HEADER.size + SCALARS.size
    digests = dict(zip(HASH_KEYS, HASHES.unpack_from(data, offset)))
    if any(value == bytes(32) for value in digests.values()):
        _fail("binary core field digest cannot be zero")
    offset += HASHES.size
    words = IMAGES.unpack_from(data, offset)
    main_pre = list(words[:512])
    main_post = list(words[512:1024])
    rir_pre = list(words[1024:1032])
    rir_post = list(words[1032:1040])
    for name, values in (
        ("main_pre_sha256", main_pre),
        ("main_post_sha256", main_post),
        ("rir_pre_sha256", rir_pre),
        ("rir_post_sha256", rir_post),
    ):
        if bytes.fromhex(crypto.packed_u32le_sha256(values)) != digests[name]:
            _fail(name + " differs from complete packed image")
    for name, values in (("main_pre_idv2", main_pre), ("main_post_idv2", main_post)):
        if bytes.fromhex(crypto.state_id_v2(values)) != digests[name]:
            _fail(name + " differs from complete MAIN image")
    return {
        "schema": "170hx-xray-cold-binary-core-fixture-v0",
        "source_intent_sha256": source_hash.hex(),
        "cold_capture_sha256": cold_hash.hex(),
        "cold_capture_size_bytes": cold_size,
        "epoch_index": epoch,
        "pci": {
            "domain_bdf": f"{domain:04x}:{bus:02x}:{slot:02x}.{function}",
            "vendor": f"0x{vendor:04x}",
            "device": f"0x{device:04x}",
            "revision": f"0x{revision:02x}",
            "subsystem_vendor": f"0x{subvendor:04x}",
            "subsystem_device": f"0x{subdevice:04x}",
            "pci_class": f"0x{pci_class:06x}",
        },
        "held_device": f"0x{held_device:04x}",
        "not_before_seconds": not_before,
        "expires_seconds": expiry,
        "digests": {key: value.hex() for key, value in digests.items()},
        "images": {
            "main_pre": main_pre,
            "main_post": main_post,
            "rir_pre": rir_pre,
            "rir_post": rir_post,
        },
        "review_only": True,
        "signed_execution_profile": False,
        "execution_eligible": False,
        "physically_validated": False,
        "execution_authorized": False,
    }
