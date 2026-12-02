# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adversarial tests for the offline typed-v2 sealed-capsule bridge."""

import copy
import datetime
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as CRYPTO
import xray_native_plan_v2 as NATIVE
import xray_sealed_capsule as OUTER
import xray_sealed_capsule_v2 as BRIDGE
from tests.test_native_plan_auth import (
    key_material,
    signed_approval,
    trust_documents,
    valid_plan,
)
from tests.test_native_plan_v2 import (
    ff_plan,
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
    rir_plan,
    swiff_plan,
    vbios_plan,
)

CLI_PATH = ROOT / "tools" / "170hx_sealed_capsule_v2.py"
CLI_SPEC = importlib.util.spec_from_file_location("sealed_capsule_v2_cli", CLI_PATH)
if CLI_SPEC is None or CLI_SPEC.loader is None:
    raise RuntimeError("cannot load sealed-capsule-v2 CLI")
CLI = importlib.util.module_from_spec(CLI_SPEC)
CLI_SPEC.loader.exec_module(CLI)

NOW = datetime.datetime(
    2026,
    12,
    2,
    12,
    tzinfo=datetime.timezone.utc,  # noqa: UP017 -- Python 3.9
)
NOW_TEXT = "2026-12-02T12:00:00+00:00"


class Fixture:
    def __init__(self, plan):
        self.plan = plan
        self.plan_bytes = CRYPTO.canonical_json_bytes(plan)
        self.author_private, self.author = key_material("capsule-author", ("author",))
        self.reviewer_private, self.reviewer = key_material(
            "capsule-reviewer", ("independent-reviewer",)
        )
        self.root, self.keyset = trust_documents([self.author, self.reviewer])
        self.pin = CRYPTO.sha256_hex(self.root)
        self.approvals = [
            self.approval(self.author_private, self.author, "author"),
            self.approval(self.reviewer_private, self.reviewer, "independent-reviewer"),
        ]

    def approval(self, private, key, role):
        statement = NATIVE.make_approval_statement(
            self.plan_bytes,
            role,
            key["principal_id"],
            key["key_id"],
            "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            [
                {
                    "media_type": "application/json",
                    "sha256": "c" * 64,
                    "size_bytes": 10,
                }
            ],
        )
        return CRYPTO.canonical_json_bytes(
            NATIVE.assemble_detached_approval(
                statement, private.sign(NATIVE.approval_signing_preimage(statement))
            )
        )

    def compile(self):
        return BRIDGE.compile_authenticated_capsule_v2(
            self.plan_bytes,
            self.approvals,
            self.root,
            self.keyset,
            self.pin,
            now=NOW,
        )


def mutate_section(capsule, plan, name, mutate):
    _, entries = OUTER._parse_directory(capsule, int(NOW.timestamp()))
    sections = {entry.type_id: entry.payload for entry in entries}
    type_id = OUTER.SECTION_IDS[name]
    value = CRYPTO.strict_json_loads(sections[type_id])
    mutate(value)
    sections[type_id] = CRYPTO.canonical_json_bytes(value)
    return OUTER._assemble_capsule(plan, sections)


class SealedCapsuleV2Tests(unittest.TestCase):
    def test_all_typed_profiles_compile_replay_and_never_authorize_execution(self):
        cases = (
            (ff_plan, "otp-main-typed-review-only"),
            (fpf_plan, "otp-main-typed-review-only"),
            (iff_prefix_plan, "otp-main-typed-review-only"),
            (iff_retarget_plan, "otp-main-typed-review-only"),
            (iff_empty_plan, "otp-main-typed-review-only"),
            (swiff_plan, "volatile-sw-iff-sandbox-review-only"),
            (vbios_plan, "vbios-migration-review-only"),
        )
        for factory, capsule_class in cases:
            with self.subTest(factory=factory.__name__):
                fixture = Fixture(factory())
                result = fixture.compile()
                self.assertEqual(result.capsule[:8], OUTER.CAPSULE_MAGIC)
                self.assertEqual(result.inspection["header"]["version"], 1)
                self.assertEqual(
                    result.inspection["verdicts"]["policy_authorization"]["status"],
                    "PASS",
                )
                self.assertFalse(result.inspection["execution_eligible"])
                self.assertFalse(result.inspection["execution_authorized"])
                self.assertFalse(result.inspection["hardware_access_performed"])
                structural = BRIDGE.inspect_capsule_v2(
                    result.capsule,
                    trustworthy_time_seconds=int(NOW.timestamp()),
                )
                self.assertEqual(
                    structural["verdicts"]["policy_authorization"]["status"],
                    "NOT_REVERIFIED",
                )
                _, entries = OUTER._parse_directory(
                    result.capsule, int(NOW.timestamp())
                )
                target = CRYPTO.strict_json_loads(
                    next(item.payload for item in entries if item.name == "target")
                )
                self.assertEqual(target["capsule_class"], capsule_class)

    def test_rir_is_valid_review_input_but_refused_for_capsule_compilation(self):
        fixture = Fixture(rir_plan())
        self.assertEqual(
            NATIVE.validate_plan(fixture.plan)["maximum_evidence_stage"],
            "representable",
        )
        with self.assertRaisesRegex(BRIDGE.CapsuleV2Error, "RIR is review-only"):
            fixture.compile()

    def test_complete_images_rchk_and_dependency_groups_are_bound(self):
        fixture = Fixture(fpf_plan())
        result = fixture.compile()
        _, entries = OUTER._parse_directory(result.capsule, int(NOW.timestamp()))
        by_name = {item.name: item for item in entries}
        self.assertEqual(len(by_name), 13)
        self.assertEqual(len(by_name["main_pre"].payload), 512 * 4)
        self.assertEqual(len(by_name["main_post"].payload), 512 * 4)
        self.assertEqual(len(by_name["rir_pre"].payload), 8 * 4)
        self.assertEqual(len(by_name["rir_post"].payload), 8 * 4)
        rchk = CRYPTO.strict_json_loads(by_name["rchk"].payload)
        self.assertTrue(rchk["physical_columns"])
        self.assertEqual(
            rchk["physical_columns"], fixture.plan["transaction"]["rchk_columns"]
        )
        groups = CRYPTO.strict_json_loads(by_name["commit_groups"].payload)["groups"]
        self.assertTrue(groups)
        self.assertIsNone(groups[0]["depends_on_group_sha256"])
        # Keep Python 3.9 compatibility; itertools.pairwise starts at 3.10.
        for prior, current in zip(groups, groups[1:]):  # noqa: RUF007
            self.assertEqual(current["depends_on_group_sha256"], prior["group_sha256"])
        self.assertTrue(all(not item["execution_authorized"] for item in groups))

    def test_plane_tag_and_rchk_smuggling_fail_even_with_rehashed_outer_envelope(self):
        ff = Fixture(ff_plan())
        ff_capsule = ff.compile().capsule
        smuggled = mutate_section(
            ff_capsule,
            ff.plan,
            "typed_operations",
            lambda value: value.__setitem__("plane_tag", "main-otp-fpf"),
        )
        with self.assertRaisesRegex(BRIDGE.CapsuleV2Error, "plane/tag smuggling"):
            BRIDGE.inspect_capsule_v2(
                smuggled, trustworthy_time_seconds=int(NOW.timestamp())
            )

        fpf = Fixture(fpf_plan())
        fpf_capsule = fpf.compile().capsule

        def omit_adjacent(value):
            value["physical_columns"].pop()

        missing = mutate_section(fpf_capsule, fpf.plan, "rchk", omit_adjacent)
        with self.assertRaisesRegex(BRIDGE.CapsuleV2Error, "RCHK"):
            BRIDGE.inspect_capsule_v2(
                missing, trustworthy_time_seconds=int(NOW.timestamp())
            )

    def test_suffix_baseline_and_policy_tamper_are_rejected(self):
        plan = iff_prefix_plan()
        tampered = copy.deepcopy(plan)
        tampered["transaction"]["descriptor"]["suffix_sha256"] = "0" * 64
        fixture = Fixture(plan)
        with self.assertRaisesRegex(BRIDGE.CapsuleV2Error, "not plannable"):
            BRIDGE.compile_authenticated_capsule_v2(
                CRYPTO.canonical_json_bytes(tampered),
                fixture.approvals,
                fixture.root,
                fixture.keyset,
                fixture.pin,
                now=NOW,
            )

        original = Fixture(plan)
        capsule = original.compile().capsule

        _, entries = OUTER._parse_directory(capsule, int(NOW.timestamp()))
        sections = {entry.type_id: entry.payload for entry in entries}
        changed_main = bytearray(sections[OUTER.SECTION_IDS["main_pre"]])
        changed_main[0] ^= 1
        sections[OUTER.SECTION_IDS["main_pre"]] = bytes(changed_main)
        baseline_drift = OUTER._assemble_capsule(original.plan, sections)
        with self.assertRaises(BRIDGE.CapsuleV2Error):
            BRIDGE.inspect_capsule_v2(
                baseline_drift, trustworthy_time_seconds=int(NOW.timestamp())
            )

        def drift(value):
            value["authorization_policy"]["policy_sha256"] = "0" * 64

        drifted = mutate_section(capsule, original.plan, "authorization_policy", drift)
        with self.assertRaises(BRIDGE.CapsuleV2Error):
            BRIDGE.inspect_capsule_v2(
                drifted, trustworthy_time_seconds=int(NOW.timestamp())
            )

    def test_malformed_section_and_v1_v2_signature_domain_confusion_fail(self):
        fixture = Fixture(ff_plan())
        result = fixture.compile()
        malformed = bytearray(result.capsule)
        malformed[-1] ^= 1
        with self.assertRaises(BRIDGE.CapsuleV2Error):
            BRIDGE.inspect_capsule_v2(
                bytes(malformed), trustworthy_time_seconds=int(NOW.timestamp())
            )

        old_plan_bytes = CRYPTO.canonical_json_bytes(valid_plan())
        old_author = signed_approval(
            old_plan_bytes, fixture.author_private, fixture.author, "author"
        )
        old_reviewer = signed_approval(
            old_plan_bytes,
            fixture.reviewer_private,
            fixture.reviewer,
            "independent-reviewer",
        )
        with self.assertRaisesRegex(BRIDGE.CapsuleV2Error, "authentication failed"):
            BRIDGE.compile_authenticated_capsule_v2(
                fixture.plan_bytes,
                [old_author, old_reviewer],
                fixture.root,
                fixture.keyset,
                fixture.pin,
                now=NOW,
            )

    def test_root_pin_revocation_and_rollback_are_checked_before_compilation(self):
        fixture = Fixture(ff_plan())
        with self.assertRaisesRegex(BRIDGE.CapsuleV2Error, "authentication failed"):
            BRIDGE.compile_authenticated_capsule_v2(
                fixture.plan_bytes,
                fixture.approvals,
                fixture.root,
                fixture.keyset,
                "0" * 64,
                now=NOW,
            )
        revoked_root, revoked_keyset = trust_documents(
            [fixture.author, fixture.reviewer],
            revocations=[
                {
                    "key_id": fixture.author["key_id"],
                    "effective_utc": "2026-12-02T11:00:00+00:00",
                    "reason": "unit test",
                }
            ],
        )
        with self.assertRaisesRegex(BRIDGE.CapsuleV2Error, "revoked"):
            BRIDGE.compile_authenticated_capsule_v2(
                fixture.plan_bytes,
                fixture.approvals,
                revoked_root,
                revoked_keyset,
                CRYPTO.sha256_hex(revoked_root),
                now=NOW,
            )
        with self.assertRaisesRegex(BRIDGE.CapsuleV2Error, "rollback"):
            BRIDGE.compile_authenticated_capsule_v2(
                fixture.plan_bytes,
                fixture.approvals,
                fixture.root,
                fixture.keyset,
                fixture.pin,
                now=NOW,
                minimum_seen_epoch=4,
            )

    def test_authenticated_inspect_rejects_detached_material_drift(self):
        fixture = Fixture(ff_plan())
        result = fixture.compile()
        other = Fixture(ff_plan())
        with self.assertRaises(BRIDGE.CapsuleV2Error):
            BRIDGE.inspect_authenticated_capsule_v2(
                result.capsule,
                other.approvals,
                other.root,
                other.keyset,
                other.pin,
                now=NOW,
            )

    def test_cli_compile_inspect_replay_and_no_execution_surface(self):
        fixture = Fixture(ff_plan())
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            paths = {
                "plan": directory / "plan.json",
                "a1": directory / "author.json",
                "a2": directory / "reviewer.json",
                "root": directory / "root.json",
                "keyset": directory / "keyset.json",
                "capsule": directory / "capsule.bin",
                "report": directory / "report.json",
                "inspect": directory / "inspect.json",
                "replay": directory / "replay.json",
            }
            paths["plan"].write_bytes(fixture.plan_bytes)
            paths["a1"].write_bytes(fixture.approvals[0])
            paths["a2"].write_bytes(fixture.approvals[1])
            paths["root"].write_bytes(fixture.root)
            paths["keyset"].write_bytes(fixture.keyset)
            trust = [
                "--approval",
                str(paths["a1"]),
                "--approval",
                str(paths["a2"]),
                "--trust-root",
                str(paths["root"]),
                "--trust-keyset",
                str(paths["keyset"]),
                "--trusted-root-sha256",
                fixture.pin,
                "--now",
                NOW_TEXT,
            ]
            self.assertEqual(
                CLI.main(
                    [
                        "compile",
                        "--plan",
                        str(paths["plan"]),
                        *trust,
                        "--output",
                        str(paths["capsule"]),
                        "--report",
                        str(paths["report"]),
                    ]
                ),
                0,
            )
            self.assertEqual(
                CLI.main(
                    [
                        "inspect",
                        "--capsule",
                        str(paths["capsule"]),
                        *trust,
                        "--output",
                        str(paths["inspect"]),
                    ]
                ),
                0,
            )
            self.assertEqual(
                CLI.main(
                    [
                        "replay-structural",
                        "--capsule",
                        str(paths["capsule"]),
                        "--now",
                        NOW_TEXT,
                        "--output",
                        str(paths["replay"]),
                    ]
                ),
                0,
            )
            replay = CRYPTO.strict_json_loads(paths["replay"].read_bytes())
            self.assertEqual(
                replay["verdicts"]["policy_authorization"]["status"],
                "NOT_REVERIFIED",
            )
        commands = CLI.parser()._subparsers._group_actions[0].choices
        self.assertNotIn("execute", commands)
        self.assertNotIn("write", commands)
        self.assertNotIn("sign", commands)
        help_text = CLI.parser().format_help().lower()
        self.assertIn("no execute", help_text)
        for absent_surface in ("device", "ioctl", "mmio", "signing-key"):
            self.assertIn(absent_surface, help_text)

    def test_v1_module_contract_is_untouched_and_rejects_v2_payload_profile(self):
        self.assertEqual(OUTER.CAPSULE_FORMAT_VERSION, 1)
        self.assertEqual(OUTER.CAPSULE_MAGIC, b"XRAYOTP1")
        fixture = Fixture(ff_plan())
        capsule = fixture.compile().capsule
        with self.assertRaises(OUTER.CapsuleError):
            OUTER.inspect_capsule(
                capsule, trustworthy_time_seconds=int(NOW.timestamp())
            )


if __name__ == "__main__":
    unittest.main()
