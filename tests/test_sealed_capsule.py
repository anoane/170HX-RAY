#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline tests for the sealed-capsule bridge; no hardware is accessed."""

from __future__ import annotations

import fcntl
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, ClassVar

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto
import xray_otp_journal_model as journal
import xray_sealed_capsule as capsule


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load test fixture module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FIXTURE = _load_module(
    "xray_native_plan_fixture", ROOT / "tests" / "test_native_plan_auth.py"
)
CLI = _load_module(
    "xray_sealed_capsule_cli_test", ROOT / "tools" / "170hx_sealed_capsule.py"
)
NOW_SECONDS = int(FIXTURE.NOW.timestamp())


def _rehash_capsule(value: bytearray) -> None:
    value[capsule.CAPSULE_SHA256_OFFSET : capsule.CAPSULE_SHA256_OFFSET + 32] = (
        capsule.ZERO_SHA256
    )
    value[capsule.CAPSULE_SHA256_OFFSET : capsule.CAPSULE_SHA256_OFFSET + 32] = (
        capsule._sha256(bytes(value))
    )


def _entry(value: bytes | bytearray, index: int) -> list[Any]:
    offset = capsule.HEADER_STRUCT.size + index * capsule.SECTION_STRUCT.size
    return list(capsule.SECTION_STRUCT.unpack_from(value, offset))


def _replace_entry(value: bytearray, index: int, fields: list[Any]) -> None:
    offset = capsule.HEADER_STRUCT.size + index * capsule.SECTION_STRUCT.size
    capsule.SECTION_STRUCT.pack_into(value, offset, *fields)


def _replace_same_length_json_section(
    source: bytes, section_index: int, mutator
) -> bytes:
    value = bytearray(source)
    fields = _entry(value, section_index)
    payload = bytes(value[fields[2] : fields[2] + fields[3]])
    document = crypto.strict_json_loads(payload)
    mutator(document)
    replacement = crypto.canonical_json_bytes(document)
    if len(replacement) != len(payload):
        raise AssertionError("test mutation changed section length")
    value[fields[2] : fields[2] + fields[3]] = replacement
    fields[4] = capsule._sha256(replacement)
    _replace_entry(value, section_index, fields)
    if fields[0] == capsule.SECTION_IDS["authorization_policy"]:
        value[capsule.POLICY_SHA256_OFFSET : capsule.POLICY_SHA256_OFFSET + 32] = (
            fields[4]
        )
    _rehash_capsule(value)
    return bytes(value)


class SealedCapsuleTests(unittest.TestCase):
    plan: ClassVar[dict[str, Any]]
    plan_bytes: ClassVar[bytes]
    author_private: ClassVar[Any]
    author_key: ClassVar[dict[str, Any]]
    reviewer_private: ClassVar[Any]
    reviewer_key: ClassVar[dict[str, Any]]
    approvals: ClassVar[list[bytes]]
    root: ClassVar[bytes]
    keyset: ClassVar[bytes]
    root_pin: ClassVar[str]
    build: ClassVar[capsule.CapsuleBuild]

    @classmethod
    def setUpClass(cls):
        cls.plan = FIXTURE.valid_plan()
        cls.plan_bytes = crypto.canonical_json_bytes(cls.plan)
        cls.author_private, cls.author_key = FIXTURE.key_material("alice", ("author",))
        cls.reviewer_private, cls.reviewer_key = FIXTURE.key_material(
            "bob", ("independent-reviewer",)
        )
        cls.approvals = [
            FIXTURE.signed_approval(
                cls.plan_bytes, cls.author_private, cls.author_key, "author"
            ),
            FIXTURE.signed_approval(
                cls.plan_bytes,
                cls.reviewer_private,
                cls.reviewer_key,
                "independent-reviewer",
            ),
        ]
        cls.root, cls.keyset = FIXTURE.trust_documents(
            [cls.author_key, cls.reviewer_key]
        )
        cls.root_pin = crypto.sha256_hex(cls.root)
        cls.build = capsule.compile_authenticated_capsule(
            cls.plan_bytes,
            cls.approvals,
            cls.root,
            cls.keyset,
            cls.root_pin,
            now=FIXTURE.NOW,
        )

    def inspect(self, value: bytes) -> dict[str, Any]:
        return capsule.inspect_capsule(value, trustworthy_time_seconds=NOW_SECONDS)

    def test_python_layout_matches_kernel_contract(self):
        self.assertEqual(capsule.HEADER_STRUCT.size, 144)
        self.assertEqual(capsule.SECTION_STRUCT.size, 56)
        self.assertEqual(capsule.CAPSULE_SHA256_OFFSET, 80)
        self.assertEqual(capsule.POLICY_SHA256_OFFSET, 112)
        policy_header = (ROOT / "kernel" / "170hx_xray_otp_policy.h").read_text(
            encoding="utf-8"
        )
        self.assertIn('#define XRAY_OTP_CAPSULE_MAGIC "XRAYOTP1"', policy_header)
        self.assertIn("XRAY_OTP_CAPSULE_FORMAT_VERSION 1U", policy_header)
        for name in (
            "TARGET",
            "MAIN_PRE",
            "MAIN_POST",
            "RIR_PRE",
            "RIR_POST",
            "CONDITIONS",
            "RCHK",
            "TYPED_OPERATIONS",
            "EXPECTED_POST",
            "TOOLCHAIN",
            "WAVEFORM",
            "AUTHORIZATION_POLICY",
            "COMMIT_GROUPS",
        ):
            self.assertIn(f"XRAY_OTP_SECTION_{name}", policy_header)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux ABI probe")
    def test_compiled_c_struct_probe_matches_python_parser(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if compiler is None:
            self.skipTest("no C compiler")
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "capsule-abi-probe"
            command = [
                compiler,
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-I",
                str(ROOT / "kernel"),
                str(ROOT / "kernel" / "170hx_xray_otp_capsule_abi_probe.c"),
                "-o",
                str(output),
            ]
            subprocess.run(command, check=True, capture_output=True)  # nosec B603
            result = subprocess.run(  # nosec B603
                [str(output)], check=True, capture_output=True, text=True
            )
        observed = json.loads(result.stdout)
        self.assertEqual(
            observed,
            {
                "header_size": 144,
                "section_size": 56,
                "capsule_sha256_offset": 80,
                "policy_sha256_offset": 112,
                "section_offset_offset": 8,
                "section_length_offset": 16,
                "section_sha256_offset": 24,
            },
        )

    def test_authenticated_compile_is_deterministic_and_inert(self):
        reversed_build = capsule.compile_authenticated_capsule(
            self.plan_bytes,
            list(reversed(self.approvals)),
            self.root,
            self.keyset,
            self.root_pin,
            now=FIXTURE.NOW,
        )
        self.assertEqual(self.build.capsule, reversed_build.capsule)
        report = self.inspect(self.build.capsule)
        self.assertEqual(report["header"]["section_count"], 13)
        self.assertEqual(
            [item["name"] for item in report["sections"]],
            list(capsule.SECTION_IDS),
        )
        self.assertEqual(report["semantic"]["operation_count"], 1)
        self.assertEqual(report["semantic"]["commit_group_count"], 1)
        self.assertEqual(
            report["semantic"]["rchk_applicability"],
            "not-applicable-to-blank-row-ff-append",
        )
        self.assertFalse(report["execution_authorized"])
        self.assertFalse(report["hardware_access_performed"])
        self.assertFalse(report["ioctl_performed"])

    def test_authentication_failure_prevents_compilation(self):
        broken = bytearray(self.approvals[0])
        broken[-2] = ord("A") if broken[-2] != ord("A") else ord("B")
        with self.assertRaisesRegex(capsule.CapsuleError, "not authenticated"):
            capsule.compile_authenticated_capsule(
                self.plan_bytes,
                [bytes(broken), self.approvals[1]],
                self.root,
                self.keyset,
                self.root_pin,
                now=FIXTURE.NOW,
            )
        with self.assertRaisesRegex(capsule.CapsuleError, "not authenticated"):
            capsule.compile_authenticated_capsule(
                self.plan_bytes,
                self.approvals,
                self.root,
                self.keyset,
                "0" * 64,
                now=FIXTURE.NOW,
            )

    def test_complete_images_and_header_policy_are_bound(self):
        report = self.inspect(self.build.capsule)
        auth = next(
            item
            for item in report["sections"]
            if item["name"] == "authorization_policy"
        )
        self.assertEqual(report["header"]["policy_sha256"], auth["sha256"])
        self.assertEqual(
            report["semantic"]["pre_main_sha256"],
            self.plan["planes"]["main"]["pre_sha256"],
        )
        self.assertEqual(
            report["semantic"]["post_main_idv2"],
            self.plan["planes"]["main"]["post_idv2"],
        )

    def test_unknown_duplicate_zero_and_overflow_sections_fail_closed(self):
        unknown = bytearray(self.build.capsule)
        fields = _entry(unknown, 0)
        fields[0] = 14
        _replace_entry(unknown, 0, fields)
        with self.assertRaisesRegex(capsule.CapsuleError, "unknown mandatory"):
            self.inspect(bytes(unknown))

        duplicate = bytearray(self.build.capsule)
        fields = _entry(duplicate, 1)
        fields[0] = 1
        _replace_entry(duplicate, 1, fields)
        with self.assertRaisesRegex(capsule.CapsuleError, "duplicated or noncanonical"):
            self.inspect(bytes(duplicate))

        zero = bytearray(self.build.capsule)
        fields = _entry(zero, 0)
        fields[3] = 0
        _replace_entry(zero, 0, fields)
        with self.assertRaisesRegex(capsule.CapsuleError, "zero length"):
            self.inspect(bytes(zero))

        overflow = bytearray(self.build.capsule)
        fields = _entry(overflow, 0)
        fields[3] = capsule.U64_MAX
        _replace_entry(overflow, 0, fields)
        with self.assertRaisesRegex(capsule.CapsuleError, "overflows u64"):
            self.inspect(bytes(overflow))

    def test_gap_truncation_trailing_data_and_payload_mutation_fail_closed(self):
        gap = bytearray(self.build.capsule)
        fields = _entry(gap, 0)
        fields[2] += 1
        _replace_entry(gap, 0, fields)
        with self.assertRaisesRegex(capsule.CapsuleError, "gap, overlap"):
            self.inspect(bytes(gap))

        with self.assertRaises(capsule.CapsuleError):
            self.inspect(self.build.capsule[:-1])
        with self.assertRaises(capsule.CapsuleError):
            self.inspect(self.build.capsule + b"x")

        mutation = bytearray(self.build.capsule)
        first = _entry(mutation, 0)
        mutation[first[2]] ^= 1
        with self.assertRaisesRegex(capsule.CapsuleError, "section 1 SHA-256"):
            self.inspect(bytes(mutation))

    def test_capsule_and_policy_hash_mismatches_fail_closed(self):
        capsule_hash = bytearray(self.build.capsule)
        capsule_hash[capsule.CAPSULE_SHA256_OFFSET] ^= 1
        with self.assertRaisesRegex(capsule.CapsuleError, "capsule SHA-256"):
            self.inspect(bytes(capsule_hash))

        policy_hash = bytearray(self.build.capsule)
        policy_hash[capsule.POLICY_SHA256_OFFSET] ^= 1
        _rehash_capsule(policy_hash)
        with self.assertRaisesRegex(capsule.CapsuleError, "policy digest"):
            self.inspect(bytes(policy_hash))

    def test_noncanonical_json_payload_fails_even_with_recomputed_hashes(self):
        damaged = bytearray(self.build.capsule)
        first = _entry(damaged, 0)
        payload_offset = first[2]
        self.assertEqual(damaged[payload_offset], ord("{"))
        damaged[payload_offset] = ord("[")
        payload = bytes(damaged[first[2] : first[2] + first[3]])
        first[4] = capsule._sha256(payload)
        _replace_entry(damaged, 0, first)
        _rehash_capsule(damaged)
        with self.assertRaisesRegex(capsule.CapsuleError, "strict canonical JSON"):
            self.inspect(bytes(damaged))

    def test_expired_or_premature_capsule_fails_closed(self):
        header = self.build.inspection["header"]
        with self.assertRaisesRegex(capsule.CapsuleError, "validity interval"):
            capsule.inspect_capsule(
                self.build.capsule,
                trustworthy_time_seconds=header["not_before_seconds"] - 1,
            )
        with self.assertRaisesRegex(capsule.CapsuleError, "validity interval"):
            capsule.inspect_capsule(
                self.build.capsule,
                trustworthy_time_seconds=header["expires_seconds"],
            )

        empty_interval = bytearray(self.build.capsule)
        header_fields = list(capsule.HEADER_STRUCT.unpack_from(empty_interval, 0))
        header_fields[7] = header_fields[8]
        header_fields[12] = capsule.ZERO_SHA256
        capsule.HEADER_STRUCT.pack_into(empty_interval, 0, *header_fields)
        _rehash_capsule(empty_interval)
        with self.assertRaisesRegex(capsule.CapsuleError, "validity interval"):
            capsule.inspect_capsule(
                bytes(empty_interval),
                trustworthy_time_seconds=header["expires_seconds"],
            )

    def test_ff_capsule_requires_rir_pre_and_post_to_be_identical(self):
        damaged = bytearray(self.build.capsule)
        rir_post_index = capsule.SECTION_IDS["rir_post"] - 1
        fields = _entry(damaged, rir_post_index)
        payload = bytearray(damaged[fields[2] : fields[2] + fields[3]])
        payload[0] = 1
        damaged[fields[2] : fields[2] + fields[3]] = payload
        fields[4] = capsule._sha256(bytes(payload))
        _replace_entry(damaged, rir_post_index, fields)
        _rehash_capsule(damaged)
        with self.assertRaisesRegex(capsule.CapsuleError, "RIR must remain unchanged"):
            self.inspect(bytes(damaged))

    def test_authorization_cross_links_fail_closed_after_rehash(self):
        auth_index = capsule.SECTION_IDS["authorization_policy"] - 1

        wrong_pin = _replace_same_length_json_section(
            self.build.capsule,
            auth_index,
            lambda value: value.__setitem__(
                "independently_pinned_trust_root_sha256", "0" * 64
            ),
        )
        with self.assertRaisesRegex(capsule.CapsuleError, "compilation-time pin"):
            self.inspect(wrong_pin)

        def duplicate_key(value):
            value["approval_bindings"][0]["key_id"] = value["approval_bindings"][1][
                "key_id"
            ]

        duplicated = _replace_same_length_json_section(
            self.build.capsule, auth_index, duplicate_key
        )
        with self.assertRaisesRegex(capsule.CapsuleError, "must be distinct"):
            self.inspect(duplicated)

        low_epoch = _replace_same_length_json_section(
            self.build.capsule,
            auth_index,
            lambda value: value.__setitem__("trust_keyset_epoch", 2),
        )
        with self.assertRaisesRegex(capsule.CapsuleError, "below plan policy"):
            self.inspect(low_epoch)

    def test_cli_compile_and_inspect_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            inputs = {
                "plan": self.plan_bytes,
                "author": self.approvals[0],
                "reviewer": self.approvals[1],
                "trust-root": self.root,
                "trust-keyset": self.keyset,
            }
            paths = {}
            for name, data in inputs.items():
                path = root / (name + ".json")
                path.write_bytes(data)
                paths[name] = path
            output = root / "plan.xrayotp"
            report = root / "build-report.json"
            self.assertEqual(
                CLI.main(
                    [
                        "compile",
                        "--plan",
                        str(paths["plan"]),
                        "--approval",
                        str(paths["author"]),
                        "--approval",
                        str(paths["reviewer"]),
                        "--trust-root",
                        str(paths["trust-root"]),
                        "--trust-keyset",
                        str(paths["trust-keyset"]),
                        "--trusted-root-sha256",
                        self.root_pin,
                        "--now",
                        FIXTURE.NOW.isoformat(),
                        "--output",
                        str(output),
                        "--report",
                        str(report),
                    ]
                ),
                0,
            )
            inspection = root / "inspection.json"
            self.assertEqual(
                CLI.main(
                    [
                        "inspect",
                        "--capsule",
                        str(output),
                        "--now",
                        FIXTURE.NOW.isoformat(),
                        "--output",
                        str(inspection),
                    ]
                ),
                0,
            )
            self.assertEqual(output.read_bytes(), self.build.capsule)
            inspected = crypto.load_canonical_json(
                inspection.read_bytes(), capsule.INSPECTION_SCHEMA
            )
            self.assertEqual(inspected["verdicts"]["capsule_hash"], "PASS")

    def test_cli_has_no_execution_or_device_operation(self):
        commands = CLI.parser()._subparsers._group_actions[0].choices
        self.assertEqual(set(commands), {"compile", "inspect"})
        help_text = CLI.parser().format_help().lower()
        self.assertNotIn("execute", commands)
        self.assertNotIn("ioctl", commands)
        self.assertNotIn("mmio", commands)
        self.assertIn("device", help_text)
        self.assertIn("offline", help_text)

    @unittest.skipUnless(
        hasattr(os, "memfd_create")
        and hasattr(fcntl, "F_ADD_SEALS")
        and hasattr(fcntl, "F_GET_SEALS"),
        "Linux sealed memfd",
    )
    def test_memfd_helper_applies_all_required_seals(self):
        fd = capsule.create_sealed_memfd(self.build.capsule)
        try:
            expected = (
                getattr(fcntl, "F_SEAL_WRITE")
                | getattr(fcntl, "F_SEAL_GROW")
                | getattr(fcntl, "F_SEAL_SHRINK")
                | getattr(fcntl, "F_SEAL_SEAL")
            )
            get_seals = getattr(fcntl, "F_GET_SEALS")
            self.assertEqual(fcntl.fcntl(fd, get_seals) & expected, expected)
            self.assertEqual(os.read(fd, len(self.build.capsule)), self.build.capsule)
            with self.assertRaises(OSError):
                os.write(fd, b"x")
        finally:
            os.close(fd)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux live-ioctl probe")
    def test_hardware_inert_live_ioctl_probe_compiles_without_device_access(self):
        compiler = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
        if compiler is None:
            self.skipTest("no C compiler")
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "otp-live-ioctl-probe"
            command = [
                compiler,
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-I",
                str(ROOT / "kernel"),
                str(ROOT / "kernel" / "170hx_xray_otp_live_ioctl_test.c"),
                "-o",
                str(output),
            ]
            subprocess.run(command, check=True, capture_output=True)  # nosec B603
            result = subprocess.run(  # nosec B603
                [str(output)], check=False, capture_output=True, text=True
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("DEVICE CAPSULE CAPSULE_SHA256", result.stderr)


class JournalFaultModelTests(unittest.TestCase):
    def test_every_durable_power_loss_boundary_has_a_closed_disposition(self):
        boundaries = (None,) + journal.RECORD_ORDER
        results = [journal.simulate_unexpected_power_loss(item) for item in boundaries]
        self.assertEqual(len(results), len(boundaries))
        for result in results:
            self.assertFalse(result.same_session_retry_permitted)

        for result in results[: journal.SETUP_INDEX + 1]:
            self.assertEqual(result.disposition, "refused-before-setup")
            self.assertFalse(result.poisoned)
            self.assertTrue(result.fresh_session_permitted)

        dirty = results[journal.SETUP_INDEX + 1 : journal.PENDING_COLD_INDEX + 1]
        for result in dirty:
            self.assertEqual(result.disposition, "poisoned-after-setup")
            self.assertTrue(result.poisoned)
            self.assertFalse(result.fresh_session_permitted)

        self.assertEqual(
            results[journal.PENDING_COLD_INDEX + 1].disposition, "pending-cold-recovery"
        )
        self.assertEqual(results[journal.COMPLETE_INDEX + 1].disposition, "complete")

    def test_attempt_record_is_the_irreversible_retry_boundary(self):
        before = journal.simulate_unexpected_power_loss(
            journal.JournalRecord.SOURCE_ASSERTED
        )
        after = journal.simulate_unexpected_power_loss(
            journal.JournalRecord.ATTEMPT_CONSUMED
        )
        self.assertFalse(before.attempt_consumed)
        self.assertTrue(after.attempt_consumed)
        self.assertTrue(before.poisoned)
        self.assertTrue(after.poisoned)

    def test_journal_must_be_an_exact_append_only_prefix(self):
        prefix = journal.RECORD_ORDER[:5]
        self.assertEqual(journal.validate_durable_prefix(prefix), prefix)
        with self.assertRaisesRegex(journal.JournalModelError, "gap"):
            journal.validate_durable_prefix(
                (
                    journal.JournalRecord.SESSION_CREATED,
                    journal.JournalRecord.PREFLIGHT_VERIFIED,
                )
            )
        with self.assertRaisesRegex(journal.JournalModelError, "unknown"):
            journal.validate_durable_prefix(("NOT_A_RECORD",))


if __name__ == "__main__":
    unittest.main()
