#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Independent binary-format, signature and replay regression tests."""

import argparse
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xray_ga100_artifact_frontend", ROOT / "170HX-XRAY.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("cannot load 170HX-XRAY.py")
XRAY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(XRAY)
ART = XRAY.GA100_ARTIFACTS


def frame(tag, payload):
    return ART.FRAME.pack(tag, len(payload), hashlib.sha256(payload).digest()) + payload


def sections(items):
    return b"".join(frame(tag, payload) for tag, payload in items)


def register_snapshot(seed=0, overrides=None):
    overrides = {} if overrides is None else dict(overrides)
    return b"".join(
        struct.pack("<II", address, overrides.get(address, address ^ seed) & 0xFFFFFFFF)
        for address in sorted(ART.GA100DMP_REGISTER_ADDRESSES)
    )


def pci_config_snapshot():
    value = bytearray(256)
    struct.pack_into("<HH", value, 0, 0x10DE, 0x20C2)
    value[8:12] = bytes((0xA1, 0x00, 0x02, 0x03))
    struct.pack_into("<HH", value, 0x2C, 0x10DE, 0x145F)
    return bytes(value)


def make_dmp(rows=None, rir=None, bdf="0000:01:00.0", version=2,
             before_registers=None, after_registers=None,
             v1_idv2_extension=False):
    rows = list(range(ART.MAIN_ROWS)) if rows is None else list(rows)
    packed = struct.pack("<512I", *rows)
    meta = sections((
        (b"TIME", b"2026-12-02T12:00:00+00:00"),
        (b"BOOT", b"11111111-2222-3333-4444-555555555555"),
        (b"UUID", uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee").bytes),
        (b"HASH", hashlib.sha256(b"collector").digest()),
    ))
    card_items = [
        (b"BDF ", bdf.encode("ascii")),
        (b"TIME", b"2026-12-02T12:00:01+00:00"),
        (b"VEND", b"0x10de"),
        (b"DEVI", b"0x20c2"),
        (b"SVID", b"0x10de"),
        (b"SDID", b"0x145f"),
        (b"REVI", b"0xa1"),
        (b"CLAS", b"0x030200"),
        (b"RSRC", b"resource-map"),
        (b"DRVR", b"unbound"),
        (b"PCIC", pci_config_snapshot()),
        (b"REGB", register_snapshot(0x11111111, before_registers)),
        (b"ROW0", packed),
        (b"ROW1", packed),
        (b"REGA", register_snapshot(0x22222222, after_registers)),
    ]
    if version == 2:
        card_items.append((b"IDV2", ART.state_id_v2(rows)))
    else:
        rir = list(range(ART.RIR_ROWS)) if rir is None else list(rir)
        packed_rir = struct.pack("<8I", *rir)
        card_items.extend((
            (b"RIR0", packed_rir),
            (b"RIR1", packed_rir),
            (b"IDV1", hashlib.sha256(b"synthetic-v1").digest()),
        ))
        if v1_idv2_extension:
            card_items.append((b"IDV2", ART.state_id_v2(rows)))
    card = sections(card_items)
    body = frame(b"META", meta) + frame(b"CARD", card) + frame(
        b"DONE", struct.pack("<II", 1, 1)
    )
    return ART.HEADER.pack(b"GA100DMP", version, 0) + body


def plan_unsigned(rchk=None, conditions=None, unknown_direct=False):
    base = [0] * ART.MAIN_ROWS
    image = list(base)
    direct_row, direct_bit = (10, 12) if unknown_direct else (2, 21)
    direct_delta = 1 << direct_bit
    steps = [
        (direct_row, image[direct_row], direct_delta, image[direct_row] | direct_delta),
    ]
    image[direct_row] |= direct_delta
    inert = 0x12340040
    steps.append((222, image[222], inert, inert))
    image[222] = inert
    steps.append((222, image[222], 1, inert | 1))
    image[222] |= 1
    if rchk is None:
        rchk = [direct_row * 32 + direct_bit]
        if not unknown_direct:
            rchk.append(2 * 32 + 20)
    if conditions is None:
        conditions = [
            (0x00820158, 0x00000055, 0x000000FF),
            (0x00820158, 0x00000100, 0x0000FF00),
        ]
    card = sections((
        (b"IDV2", ART.state_id_v2(base)),
        (b"BASE", struct.pack("<512I", *base)),
        (b"RCHK", b"".join(struct.pack("<I", value) for value in rchk)),
        (b"COND", b"".join(ART.COND.pack(*value) for value in conditions)),
        (b"STEP", b"".join(ART.STEP.pack(*value) for value in steps)),
        (b"POST", ART.state_id_v2(image)),
    ))
    meta = sections((
        (b"UUID", uuid.UUID("01234567-89ab-cdef-0123-456789abcdef").bytes),
        (b"TIME", b"2026-12-02T12:34:56+00:00"),
    ))
    payload = frame(b"META", meta) + frame(b"CARD", card)
    return ART.HEADER.pack(b"GA100PLN", 2, len(payload)) + payload


def sign_plan(unsigned, private_key):
    with tempfile.TemporaryDirectory() as directory:
        message = Path(directory) / "message.bin"
        signature = Path(directory) / "signature.bin"
        message.write_bytes(unsigned)
        subprocess.run(
            [
                "openssl", "pkeyutl", "-sign", "-rawin", "-inkey",
                str(private_key), "-in", str(message), "-out", str(signature),
            ],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        value = signature.read_bytes()
    if len(value) != ART.PLAN_SIGNATURE_BYTES:
        raise AssertionError("unexpected Ed25519 signature length")
    return unsigned + value


class Ga100ArtifactTests(unittest.TestCase):
    keys: tempfile.TemporaryDirectory
    private_key: Path
    public_key: Path

    @classmethod
    def setUpClass(cls):
        if not shutil_which("openssl"):
            raise unittest.SkipTest("OpenSSL is unavailable")
        cls.keys = tempfile.TemporaryDirectory()
        cls.private_key = Path(cls.keys.name) / "private.pem"
        cls.public_key = Path(cls.keys.name) / "public.pem"
        subprocess.run(
            ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(cls.private_key)],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        subprocess.run(
            [
                "openssl", "pkey", "-in", str(cls.private_key), "-pubout",
                "-out", str(cls.public_key),
            ],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )

    @classmethod
    def tearDownClass(cls):
        cls.keys.cleanup()

    def test_signed_plan_verifies_without_granting_authority(self):
        value = sign_plan(plan_unsigned(), self.private_key)
        parsed = ART.parse_ga100pln(
            value, public_key=self.public_key, require_valid_signature=True
        )
        self.assertTrue(parsed["signature"]["verified"])
        self.assertTrue(parsed["verification"]["ordered_step_replay"])
        self.assertTrue(parsed["verification"]["typed_adjacent_rchk_complete"])
        self.assertFalse(parsed["verification"]["runtime_condition_values_verified"])
        self.assertFalse(parsed["verification"]["physical_plane_descriptor_verified"])
        self.assertTrue(all(
            step["plane_assignment_verified"] is False
            for step in parsed["cards"][0]["steps"]
        ))
        self.assertFalse(parsed["authority"]["plan_correct"])
        self.assertFalse(parsed["authority"]["authorized"])
        self.assertFalse(parsed["authority"]["execution_eligible"])

    def test_signature_reports_the_exact_verified_key_bytes(self):
        value = sign_plan(plan_unsigned(), self.private_key)
        original_key = self.public_key.read_bytes()
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "mutable-public.pem"
            source.write_bytes(original_key)
            real_run = subprocess.run

            def replace_source_before_openssl(argv, **kwargs):
                self.assertNotEqual(argv[argv.index("-inkey") + 1], str(source))
                source.write_bytes(b"replaced after verification key capture")
                return real_run(argv, **kwargs)

            with mock.patch.object(
                ART.subprocess, "run", side_effect=replace_source_before_openssl
            ):
                parsed = ART.parse_ga100pln(
                    value, public_key=source, require_valid_signature=True
                )
            self.assertTrue(parsed["signature"]["verified"])
            self.assertEqual(
                parsed["signature"]["public_key_sha256"],
                hashlib.sha256(original_key).hexdigest(),
            )
            self.assertNotEqual(source.read_bytes(), original_key)

    def test_signature_rejects_nonregular_or_oversized_public_key(self):
        value = sign_plan(plan_unsigned(), self.private_key)
        with tempfile.TemporaryDirectory() as directory:
            oversized = Path(directory) / "oversized.pem"
            oversized.write_bytes(b"A" * (ART.MAX_PUBLIC_KEY_PEM_BYTES + 1))
            with self.assertRaisesRegex(ART.ArtifactError, "exceeds 1 MiB"):
                ART.parse_ga100pln(
                    value, public_key=oversized, require_valid_signature=True
                )
            if hasattr(os, "mkfifo"):
                fifo = Path(directory) / "public-key-fifo"
                os.mkfifo(fifo)
                with self.assertRaisesRegex(ART.ArtifactError, "regular file"):
                    ART.parse_ga100pln(
                        value, public_key=fifo, require_valid_signature=True
                    )

    def test_inspection_frontend_reports_signature_without_authority(self):
        value = sign_plan(plan_unsigned(), self.private_key)
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "plan.bin"
            output = Path(directory) / "inspection.json"
            source.write_bytes(value)
            args = argparse.Namespace(
                input=str(source), artifact_type="ga100pln",
                public_key=str(self.public_key), require_valid_signature=True,
                openssl="openssl", include_images=False, output=str(output),
            )
            self.assertEqual(XRAY.command_inspect_ga100_artifact(args), 0)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertTrue(report["inspection"]["signature"]["verified"])
        self.assertFalse(report["inspection"]["authority"]["plan_correct"])
        self.assertFalse(report["inspection"]["authority"]["authorized"])
        self.assertFalse(report["inspection"]["authority"]["execution_eligible"])
        self.assertNotIn("base_rows", report["inspection"]["cards"][0])

    def test_wrong_key_and_tampering_fail_closed(self):
        value = sign_plan(plan_unsigned(), self.private_key)
        with tempfile.TemporaryDirectory() as directory:
            other_private = Path(directory) / "private.pem"
            other_public = Path(directory) / "public.pem"
            subprocess.run(
                ["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(other_private)],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            subprocess.run(
                ["openssl", "pkey", "-in", str(other_private), "-pubout", "-out", str(other_public)],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            with self.assertRaises(ART.ArtifactError):
                ART.parse_ga100pln(
                    value, public_key=other_public, require_valid_signature=True
                )
        tampered = bytearray(value)
        tampered[ART.HEADER.size + ART.FRAME.size + 1] ^= 1
        with self.assertRaises(ART.ArtifactError):
            ART.parse_ga100pln(bytes(tampered), public_key=self.public_key)

    def test_rchk_is_typed_not_generic_neighbor_guess(self):
        missing_adjacent = sign_plan(
            plan_unsigned(rchk=[2 * 32 + 21]), self.private_key
        )
        parsed = ART.parse_ga100pln(
            missing_adjacent, public_key=self.public_key,
            require_valid_signature=True,
        )
        analysis = parsed["cards"][0]["rchk"]
        self.assertTrue(parsed["signature"]["verified"])
        self.assertEqual(analysis["missing_typed_adjacent_columns"], [2 * 32 + 20])
        self.assertFalse(analysis["typed_complete"])
        self.assertFalse(parsed["authority"]["plan_correct"])
        self.assertFalse(parsed["authority"]["execution_eligible"])

        unknown = sign_plan(plan_unsigned(unknown_direct=True), self.private_key)
        unknown_analysis = ART.parse_ga100pln(unknown)["cards"][0]["rchk"]
        self.assertEqual(
            unknown_analysis["unknown_direct_delta_coordinates"],
            [{"row": 10, "bit": 12, "column": 10 * 32 + 12}],
        )
        self.assertFalse(unknown_analysis["typed_complete"])

    def test_missing_primary_rchk_and_conflicting_conditions_are_rejected(self):
        with self.assertRaisesRegex(ART.ArtifactError, "RCHK omits"):
            ART.parse_ga100pln(sign_plan(plan_unsigned(rchk=[]), self.private_key))
        conflicting = [
            (0x00820158, 0x1, 0x1),
            (0x00820158, 0x0, 0x1),
        ]
        with self.assertRaisesRegex(ART.ArtifactError, "COND entries conflict"):
            ART.parse_ga100pln(
                sign_plan(plan_unsigned(conditions=conflicting), self.private_key)
            )

    def test_ga100dmp_import_verifies_complete_images_and_idv2(self):
        value = make_dmp()
        parsed = ART.parse_ga100dmp(value)
        self.assertTrue(parsed["container_integrity_verified"])
        self.assertTrue(parsed["cards"][0]["main_passes_match"])
        self.assertEqual(parsed["cards"][0]["rir_capture_status"], "NOT_CAPTURED")
        self.assertIsNone(parsed["cards"][0]["rir_passes_match"])
        self.assertFalse(parsed["cards"][0]["rir_effective_state_verified"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture.bin"
            path.write_bytes(value)
            loaded = XRAY.load_row_passes(str(path), input_format="auto")
            self.assertEqual(loaded["detected_format"], "GA100DMP-v2")
            self.assertEqual(len(loaded["passes"]), 2)
            self.assertEqual(loaded["passes"][1][511], 511)

    def test_ga100dmp_rejects_disagreement_and_v1_imports_rir(self):
        value = bytearray(make_dmp())
        marker = struct.pack("<512I", *range(ART.MAIN_ROWS))
        first = value.find(marker)
        second = value.find(marker, first + len(marker))
        self.assertGreater(second, first)
        value[second] ^= 1
        with self.assertRaises(ART.ArtifactError):
            ART.parse_ga100dmp(bytes(value))

        v1 = make_dmp(version=1)
        parsed = ART.parse_ga100dmp(v1)
        self.assertTrue(parsed["cards"][0]["rir_passes_match"])
        self.assertEqual(
            parsed["cards"][0]["rir_capture_status"], "TWO_EQUAL_RAW_PASSES"
        )
        self.assertFalse(parsed["cards"][0]["rir_effective_state_verified"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture-v1.bin"
            path.write_bytes(v1)
            loaded = XRAY.load_rir_words(str(path), input_format="ga100dmp")
            self.assertEqual(loaded["words"], list(range(8)))
            self.assertTrue(loaded["coherent_repeated_passes"])

    def test_reference_plan_import_replays_but_does_not_verify_signature(self):
        value = sign_plan(plan_unsigned(), self.private_key)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.bin"
            path.write_bytes(value)
            summary = XRAY.summarize_reference_plan(str(path))
        self.assertEqual(summary["format"], "GA100PLN-v2")
        self.assertTrue(summary["container_and_replay_verified"]["post_idv2"])
        self.assertIsNone(summary["signature_verified"])
        self.assertFalse(summary["imported_as_authority"])
        self.assertFalse(summary["used_to_construct_operations"])

    def test_reference_plan_can_verify_signature_without_importing_authority(self):
        value = sign_plan(plan_unsigned(), self.private_key)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.bin"
            path.write_bytes(value)
            summary = XRAY.summarize_reference_plan(
                str(path), public_key=str(self.public_key),
                require_valid_signature=True,
            )
        self.assertTrue(summary["signature_verified"])
        self.assertFalse(summary["imported_as_authority"])
        self.assertFalse(summary["used_to_construct_operations"])

    def test_binary_artifacts_reemit_byte_identically_only(self):
        for value, kind in (
            (make_dmp(), "ga100dmp"),
            (sign_plan(plan_unsigned(), self.private_key), "ga100pln"),
        ):
            with self.subTest(kind=kind):
                output, report = ART.reemit_unmodified_artifact(
                    value,
                    artifact_type=kind,
                    public_key=self.public_key if kind == "ga100pln" else None,
                    require_valid_signature=(kind == "ga100pln"),
                )
                self.assertEqual(output, value)
                self.assertEqual(report["roundtrip_level"], "B0")
                self.assertTrue(report["byte_identical"])
                self.assertFalse(report["semantic_mutation_allowed"])
                self.assertFalse(report["authority_created"])

    def test_dmp_plan_binding_requires_idv2_and_complete_base_equality(self):
        rows = [0] * ART.MAIN_ROWS
        dump = make_dmp(rows=rows)
        plan = sign_plan(plan_unsigned(), self.private_key)
        binding = ART.bind_ga100dmp_to_ga100pln(
            dump, plan, public_key=self.public_key,
            require_valid_signature=True,
        )
        self.assertTrue(binding["idv2_equal"])
        self.assertTrue(binding["complete_base_equal"])
        self.assertTrue(binding["signature"]["verified"])
        self.assertEqual(binding["roundtrip_level"], "B4-MAIN-image-input-binding")
        self.assertEqual(binding["binding_scope"]["rir_capture_status"], "NOT_CAPTURED")
        self.assertTrue(binding["binding_scope"]["typed_rchk_complete"])
        self.assertTrue(binding["binding_scope"]["typed_main_plan_binding_complete"])
        self.assertIsNone(binding["binding_scope"]["rir_raw_passes_equal"])
        self.assertFalse(binding["binding_scope"]["effective_fuse_state_bound"])
        self.assertFalse(binding["binding_scope"]["plan_contains_rir_base"])
        self.assertFalse(binding["authority"]["plan_correct"])
        self.assertFalse(binding["authority"]["authorized"])
        self.assertFalse(binding["condition_snapshot_comparison"]["execution_preconditions_verified"])

        changed = list(rows)
        changed[511] = 1
        with self.assertRaisesRegex(ART.ArtifactError, "IDV2 does not match"):
            ART.bind_ga100dmp_to_ga100pln(make_dmp(rows=changed), plan)

    def test_v1_idv2_extension_cannot_upgrade_legacy_dump_to_b4_binding(self):
        rows = [0] * ART.MAIN_ROWS
        v1 = make_dmp(rows=rows, version=1, v1_idv2_extension=True)
        parsed = ART.parse_ga100dmp(v1)
        self.assertEqual(parsed["version"], 1)
        self.assertEqual(parsed["cards"][0]["idv2"], ART.state_id_v2(rows).hex())
        self.assertEqual(parsed["cards"][0]["idv2_format_role"], "V1_EXTENSION_ONLY")
        self.assertEqual(
            parsed["cards"][0]["rir_capture_status"], "TWO_EQUAL_RAW_PASSES"
        )
        self.assertEqual(ART.reemit_unmodified_artifact(v1)[0], v1)

        signed = sign_plan(plan_unsigned(), self.private_key)
        with self.assertRaisesRegex(ART.ArtifactError, "GA100DMP v2"):
            ART.bind_ga100dmp_to_ga100pln(
                v1, signed, public_key=self.public_key,
                require_valid_signature=True,
            )

    def test_signed_plan_with_missing_adjacent_rchk_cannot_earn_b4_binding(self):
        dump = make_dmp(rows=[0] * ART.MAIN_ROWS)
        plan = sign_plan(
            plan_unsigned(rchk=[2 * 32 + 21]), self.private_key
        )
        binding = ART.bind_ga100dmp_to_ga100pln(
            dump, plan, public_key=self.public_key,
            require_valid_signature=True,
        )
        self.assertTrue(binding["signature"]["verified"])
        self.assertTrue(binding["complete_base_equal"])
        self.assertEqual(binding["roundtrip_level"], "P-MAIN-image-input-binding")
        self.assertFalse(binding["binding_scope"]["typed_rchk_complete"])
        self.assertFalse(binding["binding_scope"]["typed_main_plan_binding_complete"])
        self.assertFalse(binding["authority"]["execution_eligible"])

    def test_dmp_plan_binding_compares_masked_conditions_without_authority(self):
        address = 0x00820158
        dump = make_dmp(
            rows=[0] * ART.MAIN_ROWS,
            before_registers={address: 0xABCD0155},
            after_registers={address: 0xABCD0055},
        )
        signed = sign_plan(plan_unsigned(), self.private_key)
        binding = ART.bind_ga100dmp_to_ga100pln(
            dump, signed, public_key=self.public_key,
            require_valid_signature=True,
        )
        snapshots = binding["condition_snapshot_comparison"]["snapshots"]
        self.assertEqual(snapshots["REGB"]["status"], "MATCH")
        self.assertEqual(snapshots["REGB"]["counts"], {
            "MATCH": 2, "MISMATCH": 0, "NOT_CAPTURED": 0,
        })
        self.assertEqual(snapshots["REGA"]["status"], "MISMATCH")
        self.assertEqual(snapshots["REGA"]["counts"]["MISMATCH"], 1)
        self.assertEqual(
            snapshots["REGA"]["entries"][1]["observed_masked"], "0x00000000"
        )
        self.assertFalse(binding["condition_snapshot_comparison"]["execution_preconditions_verified"])
        self.assertTrue(binding["signature"]["verified"])
        self.assertFalse(binding["authority"]["execution_eligible"])

    def test_missing_condition_register_is_unknown_not_zero(self):
        outside_census = 0x00830000
        self.assertNotIn(outside_census, ART.GA100DMP_REGISTER_ADDRESSES)
        unsigned = plan_unsigned(conditions=[
            (outside_census, 0, 0xFFFFFFFF),
        ])
        binding = ART.bind_ga100dmp_to_ga100pln(
            make_dmp(rows=[0] * ART.MAIN_ROWS),
            sign_plan(unsigned, self.private_key),
            public_key=self.public_key,
            require_valid_signature=True,
        )
        for snapshot in binding["condition_snapshot_comparison"]["snapshots"].values():
            self.assertEqual(snapshot["status"], "INCOMPLETE")
            self.assertEqual(snapshot["counts"]["NOT_CAPTURED"], 1)
            self.assertIsNone(snapshot["entries"][0]["observed"])
            self.assertTrue(snapshot["missing_register_is_not_zero"])

    def test_empty_condition_list_is_not_reported_as_a_live_pass(self):
        binding = ART.bind_ga100dmp_to_ga100pln(
            make_dmp(rows=[0] * ART.MAIN_ROWS),
            sign_plan(plan_unsigned(conditions=[]), self.private_key),
            public_key=self.public_key,
            require_valid_signature=True,
        )
        for snapshot in binding["condition_snapshot_comparison"]["snapshots"].values():
            self.assertEqual(snapshot["status"], "NO_CONDITIONS")
            self.assertEqual(snapshot["entries"], [])
        self.assertFalse(binding["authority"]["execution_eligible"])

    def test_condition_aggregate_keeps_mismatch_and_absence_distinct(self):
        unsigned = plan_unsigned(conditions=[
            (0x00820158, 0x55, 0xFF),
            (0x00830000, 0, 0xFFFFFFFF),
        ])
        binding = ART.bind_ga100dmp_to_ga100pln(
            make_dmp(rows=[0] * ART.MAIN_ROWS),
            sign_plan(unsigned, self.private_key),
            public_key=self.public_key,
            require_valid_signature=True,
        )
        for snapshot in binding["condition_snapshot_comparison"]["snapshots"].values():
            self.assertEqual(snapshot["status"], "MISMATCH_AND_INCOMPLETE")
            self.assertEqual(snapshot["counts"]["MISMATCH"], 1)
            self.assertEqual(snapshot["counts"]["NOT_CAPTURED"], 1)

    def test_public_dump_formats_have_identical_rows_and_decode(self):
        rows = [((index * 0x01010101) ^ 0xA55A5AA5) & 0xFFFFFFFF
                for index in range(ART.MAIN_ROWS)]
        dmp = make_dmp(rows=rows)
        public_shapes = {
            "ffcalc.json": {
                "ff_rows": {str(index): "0x%08x" % value
                            for index, value in enumerate(rows)},
            },
            "xpatrik-ga100-ff-tools.json": {
                "rows": [
                    {"row": index, "raw": "0x%08x" % value, "record": None}
                    for index, value in enumerate(rows)
                ],
            },
            "console.json": {
                "bdf": "0000:01:00.0",
                "rows": {str(index): value for index, value in enumerate(rows)},
                "status": {},
                "shadow": {},
            },
            "public-capture.json": {
                "schema": "ga100-public-capture-v1",
                "raw_rows": [rows, list(rows)],
                "complete": True,
                "ok": True,
                "raw_requested": True,
                "physical_rows_captured": True,
                "raw_match": True,
            },
        }
        expected = {index: value for index, value in enumerate(rows)}
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            dmp_path = Path(directory) / "capture.ga100dmp"
            dmp_path.write_bytes(dmp)
            paths.append((dmp_path, "auto"))
            for name, value in public_shapes.items():
                path = Path(directory) / name
                path.write_text(json.dumps(value), encoding="utf-8")
                paths.append((path, "auto"))
            reference_decode = None
            for path, input_format in paths:
                with self.subTest(path=path.name):
                    loaded = XRAY.load_row_passes(
                        str(path), input_format=input_format
                    )
                    self.assertEqual(loaded["passes"][0], expected)
                    decoded = XRAY.decode_ff_iff(
                        [loaded["passes"][0][index]
                         for index in range(ART.MAIN_ROWS)],
                        222, 511,
                    )
                    if reference_decode is None:
                        reference_decode = decoded
                    else:
                        self.assertEqual(decoded, reference_decode)


def shutil_which(name):
    import shutil
    return shutil.which(name)


if __name__ == "__main__":
    unittest.main()
