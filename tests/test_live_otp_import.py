# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Console/CiMP/dalzyu typed OTP import without any hardware command."""

import base64
import copy
import datetime
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

import otp_vfi_append as otp
from tests.test_console_master_plan import fixture
from xray_inforom_apply import InfoRomApplyError, _host_lock
from xray_live_otp_import import (
    GPIO_REG,
    GPIO_TRIGGER,
    HOST_LIVE_LOCK,
    ConsoleTypedSession,
    TypedOtpImportError,
    assert_v3_ff_equivalence,
    bind_cimp_review,
    preflight_transport,
    review_cimp_burn,
    review_typed_burn,
    run_typed_session,
    verify_two_person_approval,
)


class FakeJournal:
    def __init__(self):
        self.events = []
        self.records = []

    def append(self, _state, event, **details):
        self.events.append(event)
        self.records.append((event, details))


class FakeBar:
    def __init__(self, rows, poison_on_program=False):
        self.rows = list(rows)
        self.address = 0
        self.wdata = 0
        self.poison_on_program = poison_on_program
        self.poisoned = False
        self.program_commands = 0
        self.writes = []
        self.regs = {
            otp.FUSECTRL: otp.IDLE_VALUE,
            otp.GFW_BOOT: 0xFF,
            otp.CRC_STATUS: 0x55,
            otp.FUSECTRL_PLM: 0xFFFFFFFF,
            otp.OPT_PRIV_MASK: 0xFFFFFFFF,
            otp.FUSEWDATA_PLM: 0xFFFFFFFF,
            otp.EFP_STATUS: 0,
        }

    def read32(self, offset):
        if offset == otp.FUSERDATA:
            return self.rows[self.address]
        if offset == otp.FUSEADDR:
            return self.address
        if offset == otp.FUSECTRL and self.poisoned:
            return 0xBADF0000
        return self.regs.get(offset, 0)

    def write32(self, offset, value):
        self.writes.append((offset, value))
        if offset == otp.FUSEADDR:
            self.address = value
        elif offset == otp.FUSEWDATA:
            self.wdata = value
        elif offset == otp.FUSECTRL and value == otp.CMD_READ:
            self.regs[otp.FUSECTRL] = otp.IDLE_VALUE
        elif offset == otp.FUSECTRL and value == otp.CMD_SENSE:
            self.regs[otp.EFP_STATUS] = 1
            self.regs[otp.RESENSE_DISABLE] = 1
        elif offset == otp.FUSECTRL and value == otp.CMD_PROGRAM:
            self.program_commands += 1
            self.regs[otp.FUSECTRL] = otp.IDLE_VALUE
            if self.poison_on_program:
                self.poisoned = True
            else:
                self.rows[self.address] |= self.wdata
        elif offset == GPIO_TRIGGER and value == 1:
            self.regs[GPIO_TRIGGER] = 0
        else:
            self.regs[offset] = value


def bound_fixture(two_direct=False):
    plan, rows = fixture()
    plan["groups"][0]["refusals"] = []
    plan["groups"][1]["entries"] = []
    plan["groups"][3]["entries"] = []
    plan["refusals"] = []
    if two_direct:
        plan["groups"][0]["entries"].append({
            "kind": "direct", "row": 6, "rows": [6, 7],
            "field": "OPT_SM_SPEED_SELECT_DP_CONTROL", "delta_bit": 27,
            "undo_bit": 27, "rchk_columns": [219, 218],
            "before": 1 << 28, "after": (1 << 28) | (1 << 27),
        })
    identity = {"domain_bdf": plan["bdf"], "vendor": 0x10DE,
                "device": 0x20C2, "subsystem_vendor": 0x10DE,
                "subsystem_device": 0x1585, "revision": 0xA1}
    expiry = (datetime.datetime.now(datetime.timezone.utc) +  # noqa: UP017  # Python 3.9
              datetime.timedelta(days=1)).replace(microsecond=0).isoformat(
                  ).replace("+00:00", "Z")
    result = review_typed_burn(plan, rows, [True] * 512,
                               identity=identity, rir=[0] * 8,
                               expires_utc=expiry)
    # Transport-only fixture: the CiMP direct-delta flow is exercised with
    # synthetic words; production imports must use review_cimp_burn.
    result["source_variant"] = "cimp"
    result["source_format"] = "cimp-vfi-burn-00ae163"
    from xray_live_otp_import import _canonical, _sha
    result["intent_sha256"] = _sha(_canonical({key: value for key, value in
                                             result.items() if key != "intent_sha256"}))
    return result, rows


def cimp_fixture():
    rows = [0] * 512
    rows[488:] = [0x3F] * 24
    snap_path = (Path(__file__).resolve().parent / "fixtures" /
                 "cimp-00ae163" / "synth-snap.json")
    snapshot = json.loads(snap_path.read_text(encoding="utf-8"))
    snapshot["bdf"] = "0000:01:00.0"
    snapshot["rows"] = rows
    snapshot["die_id_match"] = True
    plan: dict[str, Any] = {
        "sku": "8gb", "groups": ["compute", "col_ecc", "speed_select"],
        "source": "fuseplan.html (vfi_snap snapshot)",
        "uuid": None, "fingerprint": None,
        "order": "compute, columns, speed_select", "targets": {},
        "allow_red_groups": ["col_ecc", "speed_select"],
        "column_writes": [
            {"group": "col_ecc", "name": "OPT_ECC_EN", "row": row,
             "bit": 28, "delta_mask": 1 << 28, "before": 0,
             "after": 1 << 28} for row in (6, 7)],
        "burn": [
            {"row": 300, "chain": 1, "block": 8, "old": 1, "new": 0,
             "record": (8 << 6) | 1, "fields": ["gpc_disable"]},
            {"row": 301, "chain": 2, "block": 78, "old": 0, "new": 1,
             "record": (1 << 16) | (78 << 6) | 2,
             "fields": ["speed_select_o78"]},
        ],
        "warnings": [],
    }
    return plan, snapshot


def console_bound_fixture():
    from xray_live_otp_import import _sha
    plan: dict[str, Any]
    plan, rows = fixture()
    rows[488:] = [0x3F] * 24
    plan["source_sha256"] = _sha(struct.pack("<512I", *rows))
    plan["groups"][0]["refusals"] = []
    plan["refusals"] = []
    complete_console_ecc_pair(plan)
    identity = {"domain_bdf": plan["bdf"], "vendor": 0x10DE,
                "device": 0x20C2, "subsystem_vendor": 0x10DE,
                "subsystem_device": 0x1585, "revision": 0xA1}
    expiry = (datetime.datetime.now(datetime.timezone.utc) +  # noqa: UP017
              datetime.timedelta(days=1)).replace(microsecond=0).isoformat(
                  ).replace("+00:00", "Z")
    intent = review_typed_burn(plan, rows, [True] * 512,
                               identity=identity, rir=[0] * 8,
                               expires_utc=expiry)
    return intent, rows


def complete_console_ecc_pair(plan):
    partner = copy.deepcopy(plan["groups"][0]["entries"][0])
    partner.update(row=7, rows=[7, 6], rchk_columns=[252, 253])
    plan["groups"][0]["entries"].append(partner)


class TypedOtpImportTests(unittest.TestCase):
    def test_categorical_never_write_gate_precedes_live_dispatch(self):
        from xray_live_otp_import import _reject_never_write

        for plane, row, after in (
            ("fpf", 0, 1),
            ("ff", 223, 0x21),
            ("iff", 484, ((0x823824 >> 2) << 6) | 0x3D),
            ("iff", 484, ((0x823808 >> 2) << 6) | 0x3D),
        ):
            with self.subTest(plane=plane, row=row, after=after):
                with self.assertRaises(TypedOtpImportError):
                    _reject_never_write({"plane": plane, "row": row,
                                         "after": after})
        _reject_never_write({"plane": "fpf", "row": 48, "after": 1 << 5})

    def test_typed_otp_uses_the_shared_maintenance_host_lock(self):
        self.assertEqual(str(HOST_LIVE_LOCK), "/run/lock/170hx-xray-live.lock")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "shared-live.lock"
            busy = self.assertRaisesRegex(
                InfoRomApplyError, "another XRAY maintenance transaction")
            with _host_lock(path), busy, _host_lock(path):
                self.fail("second host lock unexpectedly succeeded")

    def test_live_preflight_reads_complete_main_without_programming(self):
        rows = [0] * 512
        rows[488:] = [0x3F] * 24
        bar = FakeBar(rows)
        result = preflight_transport(bar, rows, 488)
        self.assertEqual(result["status"], "LIVE_PREFLIGHT_PASS_NO_OTP")
        self.assertEqual(result["controller_read_commands"], 1024)
        self.assertEqual(result["otp_program_commands"], 0)
        self.assertEqual(bar.program_commands, 0)

    def test_typed_single_column_mock_executes_once_and_verifies_full_image(self):
        intent, _source_rows = bound_fixture()
        rows = [0] * 512
        rows[488:] = [0x3F] * 24
        # A held-state fixture differs in the IFF tail only; the native
        # execution gate checks the complete held image before setup.
        bar = FakeBar(rows)
        journal = FakeJournal()
        session = otp.VfiAppendSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=journal, ownership_check=lambda: True,
            held_baseline=rows,
            write_strategy=otp.STRATEGY_EVIDENCE_GUARDED)
        result = run_typed_session(session, intent,
                                   pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(result["program_commands"], 1)
        self.assertEqual(bar.rows[6], 1 << 28)
        self.assertLess(journal.events.index("typed-operator-confirmed"),
                        journal.events.index("setup-intent"))
        self.assertLess(journal.events.index("attempt-committed"),
                        journal.events.index("program-command-issued"))
        self.assertEqual(bar.program_commands, 1)

    def test_poison_after_command_stops_without_retry_or_cleanup(self):
        intent, _source_rows = bound_fixture()
        rows = [0] * 512
        rows[488:] = [0x3F] * 24
        bar = FakeBar(rows, poison_on_program=True)
        session = otp.VfiAppendSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows,
            write_strategy=otp.STRATEGY_EVIDENCE_GUARDED)
        with self.assertRaises(otp.VfiAppendPoison):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.program_commands, 1)
        self.assertTrue(session.poisoned)
        self.assertTrue(session.command_uncertain)
        self.assertLess(session.journal.events.index("attempt-committed"),
                        session.journal.events.index("program-command-issued"))

    def test_occupied_first_target_refuses_before_program(self):
        intent, _source_rows = bound_fixture()
        rows = [0] * 512
        rows[6] = 1 << 28
        rows[488:] = [0x3F] * 24
        bar = FakeBar(rows)
        session = otp.VfiAppendSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows,
            write_strategy=otp.STRATEGY_EVIDENCE_GUARDED)
        with self.assertRaisesRegex(TypedOtpImportError, "held physical target"):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.program_commands, 0)
        self.assertEqual(bar.writes, [])

    def test_same_row_direct_rebase_uses_expected_prior_word(self):
        intent, _source_rows = bound_fixture(two_direct=True)
        rows = [0] * 512
        rows[488:] = [0x3F] * 24
        bar = FakeBar(rows)
        session = otp.VfiAppendSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows,
            write_strategy=otp.STRATEGY_EVIDENCE_GUARDED)
        result = run_typed_session(session, intent,
                                   pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(result["program_commands"], 2)
        self.assertEqual(bar.rows[6], (1 << 28) | (1 << 27))
        self.assertEqual([value for offset, value in bar.writes
                          if offset == otp.FUSEWDATA], [1 << 28, 1 << 27])

    def test_two_person_signatures_bind_exact_intent(self):
        try:
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric.ed25519 import (
                Ed25519PrivateKey,
            )
        except ImportError:
            self.skipTest("cryptography Ed25519 is not installed")
        intent, _rows = bound_fixture()
        digest = intent["intent_sha256"]
        message = b"170HX-XRAY typed OTP intent v1\0" + bytes.fromhex(digest)
        signatures, keys, private_keys = [], [], []
        for role in ("author", "reviewer"):
            private = Ed25519PrivateKey.generate()
            private_keys.append(private)
            public = private.public_key().public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            ).decode("ascii")
            keys.append({"id": role, "role": role, "revoked": False,
                         "public_key_pem": public})
            signatures.append({"key_id": role, "signature_base64":
                               base64.b64encode(private.sign(message)).decode("ascii")})
        approvals = {"schema": "170hx-xray-typed-otp-approvals-v1",
                     "intent_sha256": digest, "signatures": signatures}
        trust = {"schema": "170hx-xray-typed-otp-trust-v1", "keys": keys}
        self.assertEqual(set(verify_two_person_approval(intent, approvals, trust)["signers"].values()),
                         {"author", "reviewer"})
        bad = copy.deepcopy(approvals)
        bad["signatures"][1]["signature_base64"] = bad["signatures"][0]["signature_base64"]
        with self.assertRaises(TypedOtpImportError):
            verify_two_person_approval(intent, bad, trust)
        from xray_live_otp_import import _canonical, _sha
        expired = copy.deepcopy(intent)
        expired["live_binding"]["expires_utc"] = "2025-01-01T00:00:00Z"
        expired["intent_sha256"] = _sha(_canonical({key: value for key, value in
                                                    expired.items()
                                                    if key != "intent_sha256"}))
        historical_message = (b"170HX-XRAY typed OTP intent v1\0" +
                              bytes.fromhex(expired["intent_sha256"]))
        historical = {"schema": "170hx-xray-typed-otp-approvals-v1",
                      "intent_sha256": expired["intent_sha256"],
                      "signatures": [
                          {"key_id": role, "signature_base64": base64.b64encode(
                              private.sign(historical_message)).decode("ascii")}
                          for role, private in zip(("author", "reviewer"), private_keys)]}
        with self.assertRaisesRegex(TypedOtpImportError, "expired"):
            verify_two_person_approval(expired, historical, trust)
        self.assertEqual(set(verify_two_person_approval(
            expired, historical, trust, allow_historical_expiry=True)["signers"].values()),
            {"author", "reviewer"})

    @mock.patch("os.geteuid", return_value=0)
    def test_live_execution_refuses_noncanonical_sysfs_before_hardware(self, _root):
        from xray_live_otp_import import execute_typed_live
        intent, _rows = bound_fixture()
        with self.assertRaisesRegex(TypedOtpImportError, "canonical PCI sysfs"):
            execute_typed_live(intent, Path("/tmp/intent.json"), {}, {},
                               Path("/tmp/held.json"), Path("/tmp/journal.jsonl"),
                               write_strategy=otp.STRATEGY_EVIDENCE_GUARDED,
                               source_variant="cimp",
                               sysfs_root="/tmp/fake")

    def test_source_variant_mismatch_refuses_before_any_mmio_write(self):
        intent, _source_rows = bound_fixture()
        rows = [0] * 512
        rows[488:] = [0x3F] * 24
        bar = FakeBar(rows)
        session = otp.VfiAppendSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows,
            write_strategy=otp.STRATEGY_EVIDENCE_GUARDED)
        with self.assertRaisesRegex(TypedOtpImportError, "source variant differs"):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True,
                              source_variant="console")
        self.assertEqual(bar.writes, [])
        self.assertEqual(bar.program_commands, 0)

    def test_cimp_wrong_arm_strategy_refuses_before_any_mmio_write(self):
        intent, _source_rows = bound_fixture()
        rows = [0] * 512
        rows[488:] = [0x3F] * 24
        bar = FakeBar(rows)
        session = otp.VfiAppendSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows,
            write_strategy=otp.STRATEGY_PUBLIC_DIRECT)
        with self.assertRaisesRegex(TypedOtpImportError, "EN-before-SENSE"):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True,
                              source_variant="cimp")
        self.assertEqual(bar.writes, [])

    def test_cimp_already_efp_state_refuses_before_any_mmio_write(self):
        intent, _source_rows = bound_fixture()
        rows = [0] * 512
        rows[488:] = [0x3F] * 24
        bar = FakeBar(rows)
        bar.regs[otp.EFP_STATUS] = 1
        session = otp.VfiAppendSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows,
            write_strategy=otp.STRATEGY_EVIDENCE_GUARDED)
        with self.assertRaisesRegex(TypedOtpImportError, "EFP=0"):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True,
                              source_variant="cimp")
        self.assertEqual(bar.writes, [])

    def test_cimp_variant_rejects_unissued_iff_plane(self):
        from xray_console_compat import SS_OVERRIDE_ROWS
        from xray_live_otp_import import _canonical, _sha, _validate_typed_live_intent
        intent, _source_rows = bound_fixture()
        for row, word in SS_OVERRIDE_ROWS.items():
            intent["operations"].append({"plane": "iff", "row": row,
                                         "word": word, "before": 0,
                                         "after": word})
        intent["intent_sha256"] = _sha(_canonical({key: value for key, value in
                                                 intent.items() if key != "intent_sha256"}))
        with self.assertRaisesRegex(TypedOtpImportError, "no live IFF transaction"):
            _validate_typed_live_intent(intent)

    def test_console_typed_flow_never_silently_uses_cimp_no_gpio(self):
        intent, rows = console_bound_fixture()
        bar = FakeBar(rows)
        session = otp.VfiAppendSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows,
            write_strategy=otp.STRATEGY_EVIDENCE_GUARDED)
        with self.assertRaisesRegex(TypedOtpImportError, "GPIO19/EN session"):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True,
                              source_variant="console")
        self.assertEqual(bar.writes, [])

    def test_console_direct_ff_iff_mock_follows_gpio_and_inert_arm_order(self):
        intent, rows = console_bound_fixture()
        bar = FakeBar(rows)
        journal = FakeJournal()
        session = ConsoleTypedSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=journal, ownership_check=lambda: True,
            held_baseline=rows, sleeper=lambda _seconds: None,
            write_strategy=otp.STRATEGY_PUBLIC_DIRECT)
        result = run_typed_session(session, intent,
                                   pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(result["program_commands"], 8)
        self.assertEqual([pulse["step"] for pulse in result["pulse_reports"]],
                         ["single", "single", "A", "B", "single", "single",
                          "single", "single"])
        ff_word = intent["operations"][2]["word"]
        self.assertEqual([word for off, word in bar.writes if off == otp.FUSEWDATA][2:4],
                         [ff_word & ~0x1F, ff_word & 0x1F])
        self.assertEqual(bar.rows[301], ff_word)
        self.assertEqual([word for off, word in bar.writes if off == GPIO_REG].count(0x3000),
                         8)
        self.assertEqual([word for off, word in bar.writes if off == GPIO_REG].count(0x2000),
                         8)
        self.assertEqual(bar.read32(GPIO_REG), 0)
        self.assertEqual(bar.read32(otp.EN_SW_OVERRIDE), 0)
        self.assertEqual(journal.events.count("attempt-committed"), 8)
        self.assertEqual(journal.events.count("row-verified"), 8)
        self.assertLess(journal.events.index("attempt-committed"),
                        journal.events.index("gpio-high-boundary"))
        self.assertEqual(journal.events[-1], "typed-final-image-verified")
        self.assertEqual(result["final_complete_main_u32le_sha256"],
                         intent["proposed_main_sha256"])

    def test_console_poison_stops_without_gpio_cleanup_or_second_pulse(self):
        intent, rows = console_bound_fixture()
        bar = FakeBar(rows, poison_on_program=True)
        session = ConsoleTypedSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows, sleeper=lambda _seconds: None,
            write_strategy=otp.STRATEGY_PUBLIC_DIRECT)
        with self.assertRaises(otp.VfiAppendPoison):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.program_commands, 1)
        self.assertTrue(session.poisoned)
        self.assertTrue(session.command_uncertain)
        self.assertEqual(bar.writes[-1], (otp.FUSECTRL, otp.CMD_PROGRAM))

    def test_console_post_command_journal_failure_issues_no_cleanup_mmio(self):
        class FailAfterCommand(FakeJournal):
            def append(self, _state, event, **details):
                if event == "program-command-issued":
                    raise OSError("simulated durable journal loss")
                super().append(_state, event, **details)

        intent, rows = console_bound_fixture()
        bar = FakeBar(rows)
        journal = FailAfterCommand()
        session = ConsoleTypedSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=journal, ownership_check=lambda: True,
            held_baseline=rows, sleeper=lambda _seconds: None,
            write_strategy=otp.STRATEGY_PUBLIC_DIRECT)
        with self.assertRaisesRegex(OSError, "durable journal loss"):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.program_commands, 1)
        self.assertTrue(session.command_uncertain)
        self.assertEqual(bar.writes[-1], (otp.FUSECTRL, otp.CMD_PROGRAM))

    def test_console_gpio_preflight_and_strategy_fail_before_any_write(self):
        intent, rows = console_bound_fixture()
        bar = FakeBar(rows)
        bar.regs[GPIO_REG] = 0x1000
        session = ConsoleTypedSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows, write_strategy=otp.STRATEGY_PUBLIC_DIRECT)
        with self.assertRaisesRegex(TypedOtpImportError, "GPIO19 mux/latch"):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.writes, [])
        bar.regs[GPIO_REG] = 0
        wrong = ConsoleTypedSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows, write_strategy=otp.STRATEGY_EVIDENCE_GUARDED)
        with self.assertRaisesRegex(TypedOtpImportError, "source-order SENSE"):
            run_typed_session(wrong, intent,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.writes, [])

    def test_console_ff_tamper_and_untrusted_row_refuse_pre_mmio(self):
        from xray_live_otp_import import _canonical, _sha
        intent, rows = console_bound_fixture()
        bad = copy.deepcopy(intent)
        bad["operations"][2]["chain"] = 2
        bad["intent_sha256"] = _sha(_canonical({key: value for key, value in
                                               bad.items() if key != "intent_sha256"}))
        bar = FakeBar(rows)
        session = ConsoleTypedSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": bad["operations"]},
            journal=FakeJournal(), ownership_check=lambda: True,
            held_baseline=rows, write_strategy=otp.STRATEGY_PUBLIC_DIRECT)
        with self.assertRaisesRegex(TypedOtpImportError, "FF word/placement"):
            run_typed_session(session, bad,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.writes, [])
        plan, source_rows = fixture()
        source_rows[488:] = [0x3F] * 24
        plan["source_sha256"] = hashlib.sha256(
            struct.pack("<512I", *source_rows)).hexdigest()
        plan["groups"][0]["refusals"] = []
        plan["refusals"] = []
        trust = [True] * 512
        trust[100] = False  # unrelated to selected rows but still part of MAIN.
        untrusted = review_typed_burn(plan, source_rows, trust)
        self.assertIn(100, untrusted["untrusted_rows"])
        bad = copy.deepcopy(intent)
        bad["untrusted_rows"] = [301]
        bad["intent_sha256"] = _sha(_canonical({key: value for key, value in
                                               bad.items() if key != "intent_sha256"}))
        with self.assertRaisesRegex(TypedOtpImportError, "unresolved source blockers"):
            run_typed_session(session, bad,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.writes, [])

    def test_console_block8_fbpa_defect_gate_stops_before_first_pulse(self):
        from xray_live_otp_import import _sha
        plan, rows = fixture()
        rows[300] = (7 << 16) | (8 << 6) | 1
        rows[488:] = [0x3F] * 24
        plan["source_sha256"] = _sha(struct.pack("<512I", *rows))
        plan["groups"][0]["refusals"] = []
        plan["refusals"] = []
        complete_console_ecc_pair(plan)
        ff = plan["groups"][1]["entries"][0]
        ff.update(block=8, before=7, after=0, word=(8 << 6) | 1)
        identity = {"domain_bdf": plan["bdf"], "vendor": 0x10DE,
                    "device": 0x20C2, "subsystem_vendor": 0x10DE,
                    "subsystem_device": 0x1585, "revision": 0xA1}
        expiry = (datetime.datetime.now(datetime.timezone.utc) +  # noqa: UP017
                  datetime.timedelta(days=1)).replace(microsecond=0).isoformat(
                      ).replace("+00:00", "Z")
        intent = review_typed_burn(plan, rows, [True] * 512,
                                   identity=identity, rir=[0] * 8,
                                   expires_utc=expiry)
        bar = FakeBar(rows)
        bar.regs[0x8205D0] = 0xC00000
        journal = FakeJournal()
        session = ConsoleTypedSession(
            bar, {"iff_boundary": 488, "baseline": rows,
                  "operations": intent["operations"]},
            journal=journal, ownership_check=lambda: True,
            held_baseline=rows, sleeper=lambda _seconds: None,
            write_strategy=otp.STRATEGY_PUBLIC_DIRECT)
        with self.assertRaisesRegex(TypedOtpImportError,
                                    "newly enables defective FBPA_DISABLE"):
            run_typed_session(session, intent,
                              pre_arm_confirmation=lambda _digest: True)
        self.assertEqual(bar.program_commands, 0)
        self.assertNotIn("attempt-committed", journal.events)

    def test_console_incomplete_fpf_mirror_refuses_before_mmio(self):
        from xray_live_otp_import import _validate_typed_live_intent
        plan, rows = fixture()
        rows[488:] = [0x3F] * 24
        plan["source_sha256"] = hashlib.sha256(
            struct.pack("<512I", *rows)).hexdigest()
        plan["groups"][0]["refusals"] = []
        plan["refusals"] = []
        identity = {"domain_bdf": plan["bdf"], "vendor": 0x10DE,
                    "device": 0x20C2, "subsystem_vendor": 0x10DE,
                    "subsystem_device": 0x1585, "revision": 0xA1}
        expiry = (datetime.datetime.now(datetime.timezone.utc) +  # noqa: UP017
                  datetime.timedelta(days=1)).replace(microsecond=0).isoformat(
                      ).replace("+00:00", "Z")
        intent = review_typed_burn(plan, rows, [True] * 512,
                                   identity=identity, rir=[0] * 8,
                                   expires_utc=expiry)
        with self.assertRaisesRegex(TypedOtpImportError, "mirror pair is incomplete"):
            _validate_typed_live_intent(intent)

    def test_console_identity_ff_requires_explicit_signed_post_identity(self):
        from xray_live_otp_import import _validate_typed_live_intent
        plan, rows = fixture()
        rows[488:] = [0x3F] * 24
        plan["source_sha256"] = hashlib.sha256(
            struct.pack("<512I", *rows)).hexdigest()
        plan["groups"][0]["refusals"] = []
        plan["refusals"] = []
        complete_console_ecc_pair(plan)
        plan["selected"].append("devid")
        plan["groups"][2]["entries"] = [{
            "kind": "ff", "row": 302, "chain": 2, "block": 37,
            "before": 0, "after": 0x20B5,
            "word": (0x20B5 << 16) | (37 << 6) | 2}]
        identity = {"domain_bdf": plan["bdf"], "vendor": 0x10DE,
                    "device": 0x20C2, "subsystem_vendor": 0x10DE,
                    "subsystem_device": 0x1585, "revision": 0xA1}
        post = {**identity, "device": 0x20B5}
        expiry = (datetime.datetime.now(datetime.timezone.utc) +  # noqa: UP017
                  datetime.timedelta(days=1)).replace(microsecond=0).isoformat(
                      ).replace("+00:00", "Z")
        with self.assertRaisesRegex(TypedOtpImportError, "explicit signed post-cold"):
            review_typed_burn(plan, rows, [True] * 512,
                              identity=identity, rir=[0] * 8,
                              expires_utc=expiry)
        intent = review_typed_burn(plan, rows, [True] * 512,
                                   identity=identity, rir=[0] * 8,
                                   expires_utc=expiry, post_cold_identity=post)
        with self.assertRaisesRegex(TypedOtpImportError, "identity FF live is blocked"):
            _validate_typed_live_intent(intent)
        self.assertEqual(intent["live_binding"]["post_cold_identity"], post)
        self.assertTrue(intent["live_binding"]["post_cold_identity_explicit"])
        plan["groups"][2]["entries"].append({
            "kind": "ff", "row": 303, "chain": 2, "block": 38,
            "before": 0, "after": 0x20B5,
            "word": (0x20B5 << 16) | (38 << 6) | 2})
        paired = review_typed_burn(plan, rows, [True] * 512,
                                   identity=identity, rir=[0] * 8,
                                   expires_utc=expiry, post_cold_identity=post)
        with self.assertRaisesRegex(TypedOtpImportError, "identity FF live is blocked"):
            _validate_typed_live_intent(paired)

    def test_cimp_review_preserves_normal_ff_columns_red_ff_source_order(self):
        from xray_live_otp_import import _validate_typed_live_intent
        plan, snapshot = cimp_fixture()
        intent = review_cimp_burn(plan, snapshot, [True] * 512)
        self.assertEqual(intent["source_variant"], "cimp")
        self.assertEqual([(op["plane"], op["row"]) for op in intent["operations"]],
                         [("ff", 300), ("fpf", 6), ("fpf", 7), ("ff", 301)])
        self.assertFalse(intent["authority"]["imported_plan_authorized"])
        with self.assertRaisesRegex(TypedOtpImportError, "signed intent lacks exact"):
            _validate_typed_live_intent(intent)
        bad = copy.deepcopy(plan)
        bad["column_writes"] = bad["column_writes"][:1]
        with self.assertRaisesRegex(TypedOtpImportError, "column pair/order"):
            review_cimp_burn(bad, snapshot, [True] * 512)
        missing = copy.deepcopy(plan)
        missing["records"] = missing.pop("burn")
        with self.assertRaisesRegex(TypedOtpImportError, "native JSON requires burn"):
            review_cimp_burn(missing, snapshot, [True] * 512)

    def test_exact_native_cimp_vendored_upstream_fixture(self):
        upstream = Path(__file__).resolve().parent / "fixtures" / "cimp-00ae163"
        plan_file = upstream / "synth-plan.json"
        snap_file = upstream / "synth-snap.json"
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
        snapshot = json.loads(snap_file.read_text(encoding="utf-8"))
        result = review_cimp_burn(plan, snapshot, [True] * 512)
        self.assertEqual(len(result["operations"]), len(plan["burn"]))
        self.assertEqual([op["row"] for op in result["operations"]],
                         [item["row"] for item in plan["burn"]])

    def test_cimp_column_only_can_form_exact_bound_typed_intent(self):
        from xray_live_otp_import import _validate_typed_live_intent
        plan, snapshot = cimp_fixture()
        plan["burn"] = []
        plan["groups"] = ["col_ecc"]
        plan["allow_red_groups"] = ["col_ecc"]
        reviewed = review_cimp_burn(plan, snapshot, [True] * 512)
        identity = {"domain_bdf": snapshot["bdf"], "vendor": 0x10DE,
                    "device": 0x20C2, "subsystem_vendor": 0x10DE,
                    "subsystem_device": 0x1585, "revision": 0xA1}
        expiry = (datetime.datetime.now(datetime.timezone.utc) +  # noqa: UP017  # Python 3.9
                  datetime.timedelta(days=1)).replace(microsecond=0).isoformat(
                      ).replace("+00:00", "Z")
        bound = bind_cimp_review(reviewed, snapshot["rows"], identity,
                                 [0] * 8, expiry, "a" * 64)
        _validate_typed_live_intent(bound)
        self.assertEqual(bound["source_variant"], "cimp")
        self.assertEqual([op["plane"] for op in bound["operations"]],
                         ["fpf", "fpf"])

    def test_cimp_row_remapper_remains_review_only(self):
        from xray_live_otp_import import _validate_typed_live_intent
        plan, snapshot = cimp_fixture()
        plan["burn"] = []
        plan["groups"] = ["col_row_remap"]
        plan["allow_red_groups"] = ["col_row_remap"]
        snapshot["rows"][6] = 1 << 28
        snapshot["rows"][7] = 1 << 28
        plan["column_writes"] = [
            {"group": "col_row_remap", "name": "OPT_ROW_REMAPPER_EN",
             "row": row, "bit": 5, "delta_mask": 1 << 5,
             "before": 0, "after": 1 << 5} for row in (48, 49)]
        reviewed = review_cimp_burn(plan, snapshot, [True] * 512)
        with self.assertRaisesRegex(TypedOtpImportError, "signed intent lacks exact"):
            _validate_typed_live_intent(reviewed)

    def test_cli_review_cimp_exact_source_path(self):
        plan, snapshot = cimp_fixture()
        script = Path(__file__).resolve().parents[1] / "xray_live_otp_import.py"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, cold, trust = (root / "plan.json", root / "cold.json",
                                   root / "trust.bin")
            source.write_text(json.dumps(plan), encoding="utf-8")
            cold.write_text(json.dumps(snapshot), encoding="utf-8")
            trust.write_bytes(bytes([1] * 512))
            result = subprocess.run(
                [sys.executable, "-B", str(script), "review-cimp",
                 "--plan", str(source), "--snapshot", str(cold),
                  "--trusted-rows", str(trust)], check=False,
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["source_variant"], "cimp")

    def test_cli_review_cimp_emits_exact_live_binding(self):
        plan, snapshot = cimp_fixture()
        plan["burn"] = []
        plan["groups"] = ["col_ecc"]
        plan["allow_red_groups"] = ["col_ecc"]
        script = Path(__file__).resolve().parents[1] / "xray_live_otp_import.py"
        identity = {"domain_bdf": snapshot["bdf"], "vendor": 0x10DE,
                    "device": 0x20C2, "subsystem_vendor": 0x10DE,
                    "subsystem_device": 0x1585, "revision": 0xA1}
        expiry = (datetime.datetime.now(datetime.timezone.utc) +  # noqa: UP017  # Python 3.9
                  datetime.timedelta(days=1)).replace(microsecond=0).isoformat(
                      ).replace("+00:00", "Z")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, cold, trust = (root / "plan.json", root / "cold.json",
                                   root / "trusted.bin")
            ident, rir, policy = (root / "identity.json", root / "RIR.bin",
                                  root / "policy.json")
            source.write_text(json.dumps(plan), encoding="utf-8")
            cold.write_text(json.dumps(snapshot), encoding="utf-8")
            trust.write_bytes(bytes([1] * 512))
            ident.write_text(json.dumps(identity), encoding="utf-8")
            rir.write_bytes(bytes(32))
            policy.write_text('{"schema":"170hx-xray-typed-otp-trust-v1","keys":[]}',
                              encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-B", str(script), "review-cimp",
                 "--plan", str(source), "--snapshot", str(cold),
                 "--trusted-rows", str(trust), "--identity", str(ident),
                 "--rir", str(rir), "--expires-utc", expiry,
                 "--trust-store", str(policy)], check=False,
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = json.loads(result.stdout)
            self.assertEqual(output["live_binding"]["identity"], identity)
            self.assertEqual(output["baseline_main_rows"], snapshot["rows"])

    def test_import_preserves_typed_order_and_denies_authority(self):
        plan, rows = fixture()
        result = review_typed_burn(plan, rows, [True] * 512)
        self.assertEqual([op["plane"] for op in result["operations"]],
                         ["fpf", "ff", "iff", "iff", "iff", "iff"])
        self.assertEqual(result["operations"][1]["before"], 0)
        self.assertEqual(result["operations"][1]["after"],
                         result["operations"][1]["word"])
        self.assertFalse(result["authority"]["imported_plan_authorized"])
        self.assertEqual(result["source_refusals"], ["policy unknown"])

    def test_ff_subset_needs_exact_v3_rows_words_and_no_refusals(self):
        plan, rows = fixture()
        plan["groups"][0]["entries"] = []
        plan["groups"][0]["refusals"] = []
        plan["groups"][3]["entries"] = []
        plan["refusals"] = []
        result = review_typed_burn(plan, rows, [True] * 512)
        self.assertTrue(result["authority"]["ff_v3_subset_representable"])
        sealed = {"bdf": result["bdf"], "baseline": rows,
                  "iff_boundary": result["iff_start"],
                  "operations": [{"row": 301,
                                  "word": result["operations"][0]["word"]}]}
        assert_v3_ff_equivalence(result, sealed)
        bad = copy.deepcopy(sealed)
        bad["operations"][0]["row"] = 302
        with self.assertRaisesRegex(TypedOtpImportError, "rows/words"):
            assert_v3_ff_equivalence(result, bad)
        result["untrusted_rows"] = [488]
        with self.assertRaisesRegex(TypedOtpImportError, "untrusted"):
            assert_v3_ff_equivalence(result, sealed)

    def test_synthetic_and_optional_are_visible_but_not_implicit_writes(self):
        plan, rows = fixture()
        plan["groups"].insert(1, {
            "id": "fpf-extra-opengl", "kind": "direct", "entries": [{
                "kind": "direct", "row": 6, "rows": [6, 7],
                "field": "OPT_OPENGL_EN", "delta_bit": 18,
                "undo_bit": 19, "rchk_columns": [210, 211],
                "before": 0, "after": 1 << 18,
            }],
        })
        plan["groups"][2]["entries"].append({
            "kind": "ff", "row": None, "chain": 1, "block": 26,
            "before": 0, "after": 0, "word": (26 << 6) | 1,
            "synthetic": True, "zero_record": True,
        })
        result = review_typed_burn(plan, rows, [True] * 512)
        self.assertEqual(len([op for op in result["operations"]
                              if op["plane"] == "fpf"]), 1)
        self.assertEqual(result["synthetic_whole_block_zero_records"],
                         [{"chain": 1, "block": 26}])

    def test_cli_review_is_create_only_and_execute_refuses_missing_v3(self):
        plan, rows = fixture()
        script = Path(__file__).resolve().parents[1] / "xray_live_otp_import.py"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, main, trust, output = (root / "plan.json", root / "main.bin",
                                           root / "trust.bin", root / "intent.json")
            source.write_text(json.dumps(plan), encoding="utf-8")
            main.write_bytes(struct.pack("<512I", *rows))
            trust.write_bytes(bytes([1] * 512))
            command = [sys.executable, "-B", str(script), "review", "--plan",
                       str(source), "--main", str(main), "--trusted-rows",
                       str(trust), "--output", str(output)]
            first = subprocess.run(command, check=False, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(json.loads(output.read_text())["schema"],
                             "170hx-xray-upstream-typed-otp-intent-v1")
            second = subprocess.run(command, check=False, capture_output=True, text=True)
            self.assertEqual(second.returncode, 2)
            missing = subprocess.run(command[:3] + ["execute-v3-ff"] + command[4:-2],
                                     check=False, capture_output=True, text=True)
            self.assertEqual(missing.returncode, 2)
            self.assertIn("requires --sealed-v3", missing.stderr)


if __name__ == "__main__":
    unittest.main()
