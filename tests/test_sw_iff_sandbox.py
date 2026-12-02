# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adversarial tests for the hardware-inert SW-IFF sandbox transcript."""

from __future__ import annotations

import importlib.util
import inspect
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as crypto
import xray_storage_planes as storage
import xray_sw_iff_sandbox as swiff

CLI_PATH = ROOT / "tools" / "170hx_sw_iff_sandbox.py"
CLI_SPEC = importlib.util.spec_from_file_location("swiff_sandbox_cli", CLI_PATH)
if CLI_SPEC is None or CLI_SPEC.loader is None:
    raise RuntimeError("cannot load SW-IFF sandbox CLI")
CLI = importlib.util.module_from_spec(CLI_SPEC)
CLI_SPEC.loader.exec_module(CLI)


def hex_words(values):
    return [f"0x{value:08x}" for value in values]


def snapshot(
    en_sw_override,
    iff_start,
    iff_last,
    iff_sw_fusing,
    row_view,
    words,
    observation_id,
):
    return {
        "en_sw_override": en_sw_override,
        "iff_start": iff_start,
        "iff_last": iff_last,
        "iff_sw_fusing": iff_sw_fusing,
        "row_view": row_view,
        "visible_rows_sha256": storage.words_sha256(words),
        "observation_id": observation_id,
    }


def request_fixture():
    main = [0] * storage.MAIN_ROWS
    rir = [0] * storage.RIR_ROWS
    saved = [0] * 20
    intents = [
        storage.IFFWriteDwordIntent("FEAT_OVR_SM_SPD", 0x88888888, "ss0"),
        storage.IFFWriteDwordIntent("FEAT_OVR_SM_SPD_1", 0x00000008, "ss1"),
    ]
    model = storage.SWIFFSandbox(storage.SWIFFBounds(222, 511, "capture-bound"))
    model.save(
        saved,
        storage.SWIFFSnapshot(
            False,
            488,
            507,
            False,
            "physical",
            storage.words_sha256(saved),
            "save-1",
        ),
    )
    applied = model.apply(intents)
    expected_words = [int(word, 16) for word in applied["details"]["expected_words"]]
    expected = applied["details"]["expected_snapshot"]
    return {
        "schema": swiff.REQUEST_SCHEMA,
        "session_id": "offline-swiff-test-1",
        "bounds": {
            "fuseless_start": 222,
            "fuseless_end": 511,
            "source": "capture-bound",
        },
        "card": {
            "card_identity_sha256": "1" * 64,
            "board_identity_sha256": "2" * 64,
            "capture_sha256": "3" * 64,
        },
        "toolchain": {
            "sandbox_tool_sha256": "4" * 64,
            "storage_model_sha256": "5" * 64,
            "capture_helper_sha256": "6" * 64,
        },
        "physical_main_words": hex_words(main),
        "physical_rir_words": hex_words(rir),
        "saved": {
            "visible_words": hex_words(saved),
            "snapshot": snapshot(
                False, 488, 507, False, "physical", saved, "save-1"
            ),
        },
        "intents": [
            {
                "kind": "write-dword",
                "target_id": "FEAT_OVR_SM_SPD",
                "value": "0x88888888",
                "intent_id": "ss0",
            },
            {
                "kind": "write-dword",
                "target_id": "FEAT_OVR_SM_SPD_1",
                "value": "0x00000008",
                "intent_id": "ss1",
            },
        ],
        "readback": {
            "visible_words": hex_words(expected_words),
            "snapshot": {
                "en_sw_override": expected["en_sw_override"],
                "iff_start": expected["iff_start"],
                "iff_last": expected["iff_last"],
                "iff_sw_fusing": expected["iff_sw_fusing"],
                "row_view": expected["row_view"],
                "visible_rows_sha256": expected["visible_rows_sha256"],
                "observation_id": "readback-2",
            },
        },
        "restore": {
            "visible_words": hex_words(saved),
            "snapshot": snapshot(
                False, 488, 507, False, "physical", saved, "restore-3"
            ),
            "physical_main_words": hex_words(main),
            "physical_rir_words": hex_words(rir),
        },
    }


class SWIFFTranscriptTests(unittest.TestCase):
    def test_happy_path_binds_complete_images_and_replays_exactly(self):
        transcript = swiff.compile_transcript(request_fixture())
        self.assertEqual(transcript["final"]["state"], "restored")
        self.assertTrue(transcript["final"]["artifact_restoration_verified"])
        self.assertTrue(transcript["final"]["supplied_permanent_images_match"])
        self.assertFalse(transcript["final"]["physical_restoration_proven"])
        self.assertFalse(transcript["final"]["hardware_access_performed"])
        self.assertEqual(
            transcript["bindings"]["physical_main_sha256"],
            storage.words_sha256([0] * storage.MAIN_ROWS),
        )
        self.assertEqual(
            transcript["bindings"]["physical_rir_sha256"],
            storage.words_sha256([0] * storage.RIR_ROWS),
        )
        self.assertEqual(
            [step["phase"] for step in transcript["steps"]],
            ["save", "apply-model", "readback", "restore-recapture"],
        )
        replay = swiff.replay_transcript(transcript)
        self.assertTrue(replay["exact_replay"])
        self.assertEqual(replay["final"], transcript["final"])

    def test_compilation_is_deterministic(self):
        request = request_fixture()
        self.assertEqual(
            swiff.compile_transcript(request), swiff.compile_transcript(request)
        )

    def test_every_fault_boundary_has_fail_closed_disposition(self):
        expected = {
            "before-save": ("refused-before-save", "not-required"),
            "after-save": ("saved-only", "not-required"),
            "after-apply-model": ("restore-uncertain", "required-unproven"),
            "after-readback": ("restore-required", "required-unproven"),
            "before-restore-recapture": (
                "restore-required",
                "required-unproven",
            ),
            "during-restore": ("restore-uncertain", "required-unproven"),
            "after-restore-before-recapture": (
                "restore-uncertain",
                "required-unproven",
            ),
            "after-restore-verified": ("restored", "verified-restored"),
        }
        for boundary, disposition in expected.items():
            with self.subTest(boundary=boundary):
                first = swiff.compile_transcript(request_fixture(), boundary)
                second = swiff.compile_transcript(request_fixture(), boundary)
                self.assertEqual(first, second)
                self.assertEqual(first["final"]["state"], disposition[0])
                self.assertEqual(
                    first["final"]["restoration_state"], disposition[1]
                )
                self.assertFalse(first["final"]["live_execution_performed"])
                self.assertTrue(swiff.replay_transcript(first)["exact_replay"])

    def test_readback_mismatch_stops_before_restore(self):
        request = request_fixture()
        request["readback"]["visible_words"][-1] = "0x00000009"
        transcript = swiff.compile_transcript(request)
        self.assertEqual(transcript["final"]["state"], "readback-mismatch")
        self.assertEqual(
            transcript["final"]["restoration_state"], "required-unproven"
        )
        self.assertNotIn(
            "restore-recapture", [step["phase"] for step in transcript["steps"]]
        )

    def test_complete_restore_image_mismatch_remains_uncertain(self):
        request = request_fixture()
        request["restore"]["physical_main_words"][0] = "0x00000001"
        transcript = swiff.compile_transcript(request)
        self.assertEqual(transcript["final"]["state"], "restore-uncertain")
        self.assertFalse(transcript["final"]["artifact_restoration_verified"])
        self.assertFalse(transcript["final"]["supplied_permanent_images_match"])

    def test_saved_interval_must_match_complete_physical_image(self):
        request = request_fixture()
        request["saved"]["visible_words"][0] = "0x00000001"
        request["saved"]["snapshot"]["visible_rows_sha256"] = storage.words_sha256(
            [1] + [0] * 19
        )
        with self.assertRaisesRegex(
            swiff.SWIFFSandboxError, "complete physical MAIN"
        ):
            swiff.compile_transcript(request)

    def test_raw_target_or_operation_is_not_accepted(self):
        request = request_fixture()
        request["intents"][0]["kind"] = "raw-address-write"
        with self.assertRaisesRegex(swiff.SWIFFSandboxError, "typed allowlist"):
            swiff.compile_transcript(request)

        request = request_fixture()
        request["intents"][0]["target_id"] = "RAW_0x0082381c"
        transcript = swiff.compile_transcript(request)
        self.assertEqual(transcript["final"]["state"], "refused-before-apply")
        self.assertFalse(transcript["final"]["arbitrary_address_surface"])

        request = request_fixture()
        request["intents"][0]["target_id"] = "RAW_0x0082381c"
        request["restore"]["physical_main_words"][0] = "0x00000001"
        transcript = swiff.compile_transcript(request)
        self.assertEqual(transcript["final"]["state"], "refused-before-apply")
        self.assertFalse(transcript["final"]["supplied_permanent_images_match"])

    def test_tampered_transcript_is_rejected(self):
        transcript = swiff.compile_transcript(request_fixture())
        transcript["final"]["artifact_restoration_verified"] = False
        with self.assertRaisesRegex(swiff.SWIFFSandboxError, "deterministic replay"):
            swiff.replay_transcript(transcript)

    def test_cli_compile_and_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            transcript_path = root / "transcript.json"
            replay_path = root / "replay.json"
            request_path.write_bytes(crypto.canonical_json_bytes(request_fixture()))
            self.assertEqual(
                CLI.main(
                    [
                        "compile",
                        "--request",
                        str(request_path),
                        "--output",
                        str(transcript_path),
                    ]
                ),
                0,
            )
            self.assertEqual(
                CLI.main(
                    [
                        "replay",
                        "--transcript",
                        str(transcript_path),
                        "--output",
                        str(replay_path),
                    ]
                ),
                0,
            )
            replay = crypto.load_canonical_json(
                replay_path.read_bytes(), swiff.REPLAY_SCHEMA
            )
            self.assertTrue(replay["exact_replay"])

    def test_cli_refuses_output_overwrite_and_special_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request_path = root / "request.json"
            output_path = root / "existing.json"
            request_path.write_bytes(crypto.canonical_json_bytes(request_fixture()))
            output_path.write_bytes(b"preserve")
            self.assertEqual(
                CLI.main(
                    [
                        "compile",
                        "--request",
                        str(request_path),
                        "--output",
                        str(output_path),
                    ]
                ),
                2,
            )
            self.assertEqual(output_path.read_bytes(), b"preserve")
            if hasattr(os, "mkfifo"):
                fifo = root / "input.fifo"
                os.mkfifo(fifo)
                with self.assertRaises(swiff.SWIFFSandboxError):
                    CLI._read(fifo)

    def test_public_surface_contains_no_device_or_generic_writer(self):
        source = inspect.getsource(swiff)
        for forbidden in (
            "import mmap",
            "resource0",
            "CMD_PROGRAM",
            "FUSEADDR",
            "os.open(",
        ):
            self.assertNotIn(forbidden, source)
        self.assertEqual(
            set(swiff.__all__),
            {
                "FAULT_BOUNDARIES",
                "REPLAY_SCHEMA",
                "REQUEST_SCHEMA",
                "SWIFFSandboxError",
                "TOOL_VERSION",
                "TRANSCRIPT_SCHEMA",
                "compile_transcript",
                "replay_transcript",
            },
        )


if __name__ == "__main__":
    unittest.main()
