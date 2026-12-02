#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adversarial tests for typed, authenticated native-plan v2."""

import copy
import datetime
import importlib.util
import struct
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import xray_crypto as CRYPTO  # noqa: E402
import xray_native_plan_v2 as V2  # noqa: E402
import xray_storage_planes as PLANES  # noqa: E402
from tests.test_native_plan_auth import (  # noqa: E402
    key_material,
    signed_approval,
    trust_documents,
    valid_plan,
)


CLI_PATH = ROOT / "tools" / "170hx_native_plan_v2.py"
CLI_SPEC = importlib.util.spec_from_file_location(
    "xray_native_plan_v2_cli_test", CLI_PATH
)
if CLI_SPEC is None or CLI_SPEC.loader is None:
    raise RuntimeError("cannot load native-plan-v2 CLI")
CLI = importlib.util.module_from_spec(CLI_SPEC)
CLI_SPEC.loader.exec_module(CLI)


def hx(value):
    return "0x%08x" % value


def iff_write(address, value):
    return (((address >> 2) << 6) | 0x3D, value)


def plane(words_pre, words_post, main=False, required_unchanged=False):
    value = {
        "encoding": "u32le",
        "word_count": len(words_pre),
        "pre_words": [hx(word) for word in words_pre],
        "post_words": [hx(word) for word in words_post],
        "pre_sha256": CRYPTO.packed_u32le_sha256(words_pre),
        "post_sha256": CRYPTO.packed_u32le_sha256(words_post),
    }
    if main:
        value["pre_idv2"] = CRYPTO.state_id_v2(words_pre)
        value["post_idv2"] = CRYPTO.state_id_v2(words_post)
    else:
        value["required_unchanged"] = required_unchanged
    return value


def descriptor_dict(image, active_start, active_last, live_start=None, live_last=None):
    return {
        "fuseless_start": 222,
        "fuseless_end": 511,
        "active_start": active_start,
        "active_last": active_last,
        "image_sha256": PLANES.words_sha256(image),
        "suffix_sha256": PLANES.words_sha256(image[active_start:512]),
        "source": "unit-test exact complete image",
        "live_start": live_start,
        "live_last": live_last,
        "sw_override_active": False,
        "sw_fusing_active": False,
    }


def base_v2(kind, main_pre, main_post, rir_pre, rir_post, transaction, result):
    common = valid_plan()
    target = copy.deepcopy(common["target"])
    target["state"].update(
        {
            "main_idv2": CRYPTO.state_id_v2(main_pre),
            "main_sha256": CRYPTO.packed_u32le_sha256(main_pre),
            "rir_sha256": CRYPTO.packed_u32le_sha256(rir_pre),
        }
    )
    grammar = V2.TRANSACTION_GRAMMARS[kind]
    return {
        "schema": V2.NATIVE_PLAN_V2_SCHEMA,
        "canonicalization": CRYPTO.CANONICALIZATION,
        "created_utc": common["created_utc"],
        "validity": copy.deepcopy(common["validity"]),
        "campaign": copy.deepcopy(common["campaign"]),
        "intent": {
            "backend_id": "xray-native-v2-offline",
            "backend_version": "2",
            "profile_id": "typed-" + kind,
            "transaction_kind": kind,
            "operation_grammar": grammar,
        },
        "target": target,
        "toolchain": copy.deepcopy(common["toolchain"]),
        "capture_bindings": copy.deepcopy(common["capture_bindings"]),
        "waveform_binding": copy.deepcopy(common["waveform_binding"]),
        "planes": {
            "main": plane(main_pre, main_post, main=True),
            "rir": plane(rir_pre, rir_post, required_unchanged=(rir_pre == rir_post)),
        },
        "transaction": transaction,
        "proofs": {
            "transaction_result_sha256": V2.typed_result_sha256(result),
            "storage_policy_sha256": "a" * 64,
            "semantic_validator_sha256": "b" * 64,
            "complete_image_replay": True,
            "cross_plane_isolation": True,
        },
        "expected_post_state": {
            "main_sha256": CRYPTO.packed_u32le_sha256(main_post),
            "main_idv2": CRYPTO.state_id_v2(main_post),
            "rir_sha256": CRYPTO.packed_u32le_sha256(rir_post),
            "expected_identity": copy.deepcopy(target["expected_post_identity"]),
            "masked_runtime_conditions": [],
            "functional_validation_pending": True,
            "cold_rebase_required": True,
        },
        "authorization_policy": copy.deepcopy(common["authorization_policy"]),
        "execution_authorized": False,
    }


def ff_plan():
    main_pre = [0] * 512
    rir = [0] * 8
    descriptor = PLANES.FFWindowDescriptor(
        222, 511, 512, PLANES.words_sha256(main_pre), "unit-test exact image"
    )
    intent = PLANES.FFRecordIntent(1, 8, 0x1234, "ff-one")
    reserve = PLANES.FFReservePolicy(1, 1, 1, 1, 1)
    result = PLANES.plan_ff_append(
        main_pre, descriptor, [intent], reserve, inert_then_arm=True
    )
    main_post = list(main_pre)
    operation = result["details"]["operations"][0]
    main_post[operation["row"]] = int(operation["final_word"], 16)
    transaction = {
        "kind": "ff-append",
        "grammar": PLANES.FF_GRAMMAR,
        "descriptor": {
            "fuseless_start": 222,
            "fuseless_end": 511,
            "iff_start": 512,
            "image_sha256": PLANES.words_sha256(main_pre),
            "source": "unit-test exact image",
        },
        "reserve_policy": {
            "boot_buffer_rows": 1,
            "correction_rows": 1,
            "recovery_rows": 1,
            "sm_redisable_rows": 1,
            "revert_tail_rows": 1,
        },
        "intents": [
            {
                "chain": 1,
                "block": 8,
                "data": 0x1234,
                "intent_id": "ff-one",
            }
        ],
        "inert_then_arm": True,
    }
    return base_v2("ff-append", main_pre, main_post, rir, rir, transaction, result)


def fpf_plan():
    main_pre = [0] * 512
    rir = [0] * 8
    actions = [PLANES.FPFAction("OPT_ECC_EN", "assert-primary", "ecc")]
    result = PLANES.plan_fpf_actions(main_pre, actions, rir)
    main_post = list(main_pre)
    for operation in result["details"]["operations"]:
        main_post[operation["row"]] |= 1 << operation["bit"]
    transaction = {
        "kind": "fpf-columns",
        "grammar": PLANES.FPF_GRAMMAR,
        "actions": [
            {
                "field_id": "OPT_ECC_EN",
                "action": "assert-primary",
                "intent_id": "ecc",
            }
        ],
        "rchk_columns": result["details"]["rchk_columns"],
    }
    return base_v2("fpf-columns", main_pre, main_post, rir, rir, transaction, result)


def iff_prefix_plan():
    main_pre = [0] * 512
    main_pre[488:490] = iff_write(0x000D568, 0x0000EF8F)
    rir = [0] * 8
    descriptor = PLANES.IFFDescriptor(
        222,
        511,
        488,
        489,
        PLANES.words_sha256(main_pre),
        PLANES.words_sha256(main_pre[488:512]),
        "unit-test exact complete image",
        live_start=488,
        live_last=489,
    )
    intents = [
        PLANES.IFFWriteDwordIntent("FEAT_OVR_SM_SPD", 0x88888888, "ss0"),
        PLANES.IFFWriteDwordIntent("FEAT_OVR_SM_SPD_1", 0x00000008, "ss1"),
    ]
    reserve = PLANES.IFFReservePolicy(2, 2, 1)
    result = PLANES.plan_iff_prefix(main_pre, descriptor, intents, reserve)
    main_post = list(main_pre)
    for transition in result["details"]["physical_transitions"]:
        main_post[transition["row"]] = int(transition["after"], 16)
    transaction = {
        "kind": "iff-prefix",
        "grammar": PLANES.IFF_PREFIX_GRAMMAR,
        "descriptor": descriptor_dict(main_pre, 488, 489, 488, 489),
        "reserve_policy": {
            "ff_future_rows": 2,
            "correction_rows": 2,
            "recovery_rows": 1,
        },
        "intents": [
            {
                "operation": "write-dword",
                "target_id": "FEAT_OVR_SM_SPD",
                "value": hx(0x88888888),
                "intent_id": "ss0",
            },
            {
                "operation": "write-dword",
                "target_id": "FEAT_OVR_SM_SPD_1",
                "value": hx(8),
                "intent_id": "ss1",
            },
        ],
    }
    return base_v2("iff-prefix", main_pre, main_post, rir, rir, transaction, result)


def iff_retarget_plan():
    main_pre = [0] * 512
    policy = PLANES.IFF_RETARGET_POLICIES["P2P_PRIV_FROM_FACTORY_TRAP13"]
    main_pre[488:490] = policy["source_words"]
    rir = [0] * 8
    descriptor = PLANES.IFFDescriptor(
        222,
        511,
        488,
        489,
        PLANES.words_sha256(main_pre),
        PLANES.words_sha256(main_pre[488:512]),
        "unit-test exact complete image",
        live_start=488,
        live_last=489,
    )
    result = PLANES.plan_iff_retargets(
        main_pre,
        descriptor,
        [PLANES.IFFRetargetIntent("P2P_PRIV_FROM_FACTORY_TRAP13", "p2p")],
    )
    main_post = list(main_pre)
    for operation in result["details"]["operations"]:
        for offset, value in enumerate(operation["after_words"]):
            main_post[operation["row_start"] + offset] = int(value, 16)
    transaction = {
        "kind": "iff-retarget",
        "grammar": PLANES.IFF_RETARGET_GRAMMAR,
        "descriptor": descriptor_dict(main_pre, 488, 489, 488, 489),
        "intents": [
            {
                "policy_id": "P2P_PRIV_FROM_FACTORY_TRAP13",
                "intent_id": "p2p",
            }
        ],
    }
    return base_v2("iff-retarget", main_pre, main_post, rir, rir, transaction, result)


def iff_empty_plan():
    main_pre = [0] * 512
    rir = [0] * 8
    descriptor = PLANES.IFFDescriptor(
        222,
        511,
        512,
        511,
        PLANES.words_sha256(main_pre),
        PLANES.words_sha256([]),
        "unit-test exact complete image",
    )
    intents = [PLANES.IFFWriteDwordIntent("FEAT_OVR_SM_SPD", 0x88888888, "ss0")]
    reserve = PLANES.IFFReservePolicy(2, 2, 1)
    result = PLANES.plan_iff_replacement(main_pre, descriptor, intents, reserve)
    main_post = list(main_pre)
    for transition in result["details"]["physical_transitions"]:
        main_post[transition["row"]] = int(transition["after"], 16)
    transaction = {
        "kind": "iff-empty-initialize",
        "grammar": PLANES.IFF_GRAMMAR,
        "descriptor": descriptor_dict(main_pre, 512, 511, None, None),
        "reserve_policy": {
            "ff_future_rows": 2,
            "correction_rows": 2,
            "recovery_rows": 1,
        },
        "intents": [
            {
                "operation": "write-dword",
                "target_id": "FEAT_OVR_SM_SPD",
                "value": hx(0x88888888),
                "intent_id": "ss0",
            }
        ],
    }
    return base_v2(
        "iff-empty-initialize",
        main_pre,
        main_post,
        rir,
        rir,
        transaction,
        result,
    )


def swiff_plan():
    main = [0] * 512
    rir = [0] * 8
    saved_words = [0] * 20
    saved = PLANES.SWIFFSnapshot(
        False,
        488,
        507,
        False,
        "physical",
        PLANES.words_sha256(saved_words),
        "save-1",
    )
    intents = [
        PLANES.IFFWriteDwordIntent("FEAT_OVR_SM_SPD", 0x88888888, "ss0"),
        PLANES.IFFWriteDwordIntent("FEAT_OVR_SM_SPD_1", 8, "ss1"),
    ]
    sandbox = PLANES.SWIFFSandbox(PLANES.SWIFFBounds(222, 511, "unit-test"))
    results = [sandbox.save(saved_words, saved), sandbox.apply(intents)]
    expected = results[-1]["details"]["expected_snapshot"]
    readback_words = [
        int(value, 16) for value in results[-1]["details"]["expected_words"]
    ]
    readback = PLANES.SWIFFSnapshot(
        expected["en_sw_override"],
        expected["iff_start"],
        expected["iff_last"],
        expected["iff_sw_fusing"],
        expected["row_view"],
        expected["visible_rows_sha256"],
        "readback-2",
    )
    restored = PLANES.SWIFFSnapshot(
        False,
        488,
        507,
        False,
        "physical",
        PLANES.words_sha256(saved_words),
        "restore-3",
    )
    results.extend(
        [
            sandbox.readback(readback_words, readback),
            sandbox.restore(saved_words, restored),
        ]
    )
    result = {
        "schema": "170hx-xray-sw-iff-transcript-v1",
        "steps": results,
        "final_state": "restored",
        "evidence_stages": {
            "observed": True,
            "representable": True,
            "plannable": True,
            "execution_eligible": False,
            "physically_validated": False,
        },
        "hardware_access_performed": False,
    }

    def snapshot(value):
        return {
            "en_sw_override": value.en_sw_override,
            "iff_start": value.iff_start,
            "iff_last": value.iff_last,
            "iff_sw_fusing": value.iff_sw_fusing,
            "row_view": value.row_view,
            "visible_rows_sha256": value.visible_rows_sha256,
            "observation_id": value.observation_id,
        }

    transaction = {
        "kind": "sw-iff-sandbox",
        "grammar": PLANES.SWIFF_GRAMMAR,
        "bounds": {"fuseless_start": 222, "fuseless_end": 511, "source": "unit-test"},
        "saved_words": [hx(value) for value in saved_words],
        "saved_snapshot": snapshot(saved),
        "intents": [
            {
                "operation": "write-dword",
                "target_id": "FEAT_OVR_SM_SPD",
                "value": hx(0x88888888),
                "intent_id": "ss0",
            },
            {
                "operation": "write-dword",
                "target_id": "FEAT_OVR_SM_SPD_1",
                "value": hx(8),
                "intent_id": "ss1",
            },
        ],
        "readback_words": [hx(value) for value in readback_words],
        "readback_snapshot": snapshot(readback),
        "restored_words": [hx(value) for value in saved_words],
        "restored_snapshot": snapshot(restored),
    }
    return base_v2("sw-iff-sandbox", main, main, rir, rir, transaction, result)


def rir_plan():
    main = [0] * 512
    rir_pre = [0] * 8
    rir_post = list(rir_pre)
    rir_post[0] = 1
    result = PLANES.review_rir_change(
        rir_pre, rir_post, "review polarity only", ["evidence:unit-test"]
    )
    transaction = {
        "kind": "rir-review-only",
        "grammar": PLANES.RIR_GRAMMAR,
        "rationale": "review polarity only",
        "evidence_refs": ["evidence:unit-test"],
    }
    return base_v2(
        "rir-review-only", main, main, rir_pre, rir_post, transaction, result
    )


def vbios_plan():
    main = [0] * 512
    rir = [0] * 8
    transaction = {
        "kind": "vbios-migration",
        "grammar": V2.TRANSACTION_GRAMMARS["vbios-migration"],
        "pre_image": {"sha256": "d" * 64, "size_bytes": 1048576},
        "post_image": {"sha256": "f" * 64, "size_bytes": 1048576},
        "signature_bundle_sha256": "1" * 64,
        "board_binding_sha256": "2" * 64,
        "migration_policy_sha256": "3" * 64,
        "external_spi_recovery_sha256": "4" * 64,
    }
    result = {
        "schema": "170hx-xray-vbios-migration-review-v1",
        "grammar": transaction["grammar"],
        "pre_image": copy.deepcopy(transaction["pre_image"]),
        "post_image": copy.deepcopy(transaction["post_image"]),
        "signature_bundle_sha256": transaction["signature_bundle_sha256"],
        "board_binding_sha256": transaction["board_binding_sha256"],
        "migration_policy_sha256": transaction["migration_policy_sha256"],
        "external_spi_recovery_sha256": transaction["external_spi_recovery_sha256"],
        "evidence_stages": {
            "observed": True,
            "representable": True,
            "plannable": True,
            "execution_eligible": False,
            "physically_validated": False,
        },
        "hardware_access_performed": False,
    }
    plan = base_v2("vbios-migration", main, main, rir, rir, transaction, result)
    expected_identity = {"device": "0x20b5", "vbios_sha256": "f" * 64}
    plan["target"]["expected_post_identity"] = copy.deepcopy(expected_identity)
    plan["target"]["allowed_identity_changes"] = ["device", "vbios_sha256"]
    plan["expected_post_state"]["expected_identity"] = expected_identity
    return plan


class NativePlanV2Tests(unittest.TestCase):
    def test_v1_remains_unchanged_and_v2_ff_replays(self):
        old = valid_plan()
        self.assertTrue(CRYPTO.validate_native_plan(old)["semantic_correctness"])
        plan = ff_plan()
        summary = V2.validate_plan(plan)
        self.assertEqual(summary["transaction_kind"], "ff-append")
        self.assertEqual(summary["maximum_evidence_stage"], "plannable")
        self.assertFalse(summary["execution_eligible"])

    def test_fpf_requires_complete_typed_rchk_and_both_copies(self):
        plan = fpf_plan()
        self.assertTrue(V2.validate_plan(plan)["semantic_correctness"])
        missing = copy.deepcopy(plan)
        missing["transaction"]["rchk_columns"].pop()
        with self.assertRaisesRegex(V2.NativePlanV2Error, "RCHK"):
            V2.validate_plan(missing)
        one_copy = copy.deepcopy(plan)
        one_copy["planes"]["main"]["post_words"][7] = hx(0)
        post = [
            _word
            for _word in (
                int(value, 16) for value in one_copy["planes"]["main"]["post_words"]
            )
        ]
        one_copy["planes"]["main"]["post_sha256"] = CRYPTO.packed_u32le_sha256(post)
        one_copy["planes"]["main"]["post_idv2"] = CRYPTO.state_id_v2(post)
        one_copy["expected_post_state"]["main_sha256"] = CRYPTO.packed_u32le_sha256(
            post
        )
        one_copy["expected_post_state"]["main_idv2"] = CRYPTO.state_id_v2(post)
        with self.assertRaisesRegex(V2.NativePlanV2Error, "FPF typed replay"):
            V2.validate_plan(one_copy)

    def test_iff_binds_complete_suffix_and_rejects_stale_epochs(self):
        plan = iff_prefix_plan()
        self.assertTrue(V2.validate_plan(plan)["semantic_correctness"])
        bad_suffix = copy.deepcopy(plan)
        bad_suffix["transaction"]["descriptor"]["suffix_sha256"] = "0" * 64
        with self.assertRaisesRegex(V2.NativePlanV2Error, "not plannable"):
            V2.validate_plan(bad_suffix)
        stale = copy.deepcopy(plan)
        stale["transaction"]["descriptor"]["active_start"] = 484
        stale["transaction"]["descriptor"]["active_last"] = 489
        stale["transaction"]["descriptor"]["suffix_sha256"] = PLANES.words_sha256(
            [int(value, 16) for value in stale["planes"]["main"]["pre_words"]][484:512]
        )
        with self.assertRaisesRegex(V2.NativePlanV2Error, "not plannable"):
            V2.validate_plan(stale)

    def test_iff_retarget_and_empty_initializer_keep_distinct_grammars(self):
        retarget = V2.validate_plan(iff_retarget_plan())
        self.assertEqual(retarget["transaction_kind"], "iff-retarget")
        initialized = V2.validate_plan(iff_empty_plan())
        self.assertEqual(initialized["transaction_kind"], "iff-empty-initialize")
        smuggled = iff_empty_plan()
        smuggled["intent"]["transaction_kind"] = "iff-prefix"
        smuggled["intent"]["operation_grammar"] = PLANES.IFF_PREFIX_GRAMMAR
        smuggled["transaction"]["kind"] = "iff-prefix"
        smuggled["transaction"]["grammar"] = PLANES.IFF_PREFIX_GRAMMAR
        with self.assertRaises(V2.NativePlanV2Error):
            V2.validate_plan(smuggled)

    def test_cross_plane_smuggling_and_otp_bit_clears_fail(self):
        plan = ff_plan()
        smuggled = copy.deepcopy(plan)
        smuggled["intent"]["transaction_kind"] = "fpf-columns"
        smuggled["intent"]["operation_grammar"] = PLANES.FPF_GRAMMAR
        smuggled["transaction"]["kind"] = "fpf-columns"
        smuggled["transaction"]["grammar"] = PLANES.FPF_GRAMMAR
        with self.assertRaises(V2.NativePlanV2Error):
            V2.validate_plan(smuggled)

        cleared = ff_plan()
        cleared["planes"]["main"]["pre_words"][0] = hx(1)
        pre = [int(value, 16) for value in cleared["planes"]["main"]["pre_words"]]
        cleared["planes"]["main"]["pre_sha256"] = CRYPTO.packed_u32le_sha256(pre)
        cleared["planes"]["main"]["pre_idv2"] = CRYPTO.state_id_v2(pre)
        cleared["target"]["state"]["main_sha256"] = CRYPTO.packed_u32le_sha256(pre)
        cleared["target"]["state"]["main_idv2"] = CRYPTO.state_id_v2(pre)
        cleared["transaction"]["descriptor"]["image_sha256"] = PLANES.words_sha256(pre)
        with self.assertRaisesRegex(V2.NativePlanV2Error, "clear an OTP bit"):
            V2.validate_plan(cleared)

    def test_swiff_is_exact_restore_only_and_rir_never_becomes_plannable(self):
        swiff = swiff_plan()
        self.assertEqual(V2.validate_plan(swiff)["maximum_evidence_stage"], "plannable")
        bad = copy.deepcopy(swiff)
        bad["transaction"]["restored_snapshot"]["observation_id"] = "save-1"
        with self.assertRaises(V2.NativePlanV2Error):
            V2.validate_plan(bad)
        rir = rir_plan()
        summary = V2.validate_plan(rir)
        self.assertEqual(summary["maximum_evidence_stage"], "representable")
        self.assertFalse(summary["execution_eligible"])

    def test_vbios_is_a_separate_digest_bound_migration_not_otp(self):
        plan = vbios_plan()
        summary = V2.validate_plan(plan)
        self.assertEqual(summary["transaction_kind"], "vbios-migration")
        self.assertFalse(summary["execution_eligible"])
        self.assertFalse(summary["physically_validated"])
        mislabeled = copy.deepcopy(plan)
        mislabeled["intent"]["transaction_kind"] = "ff-append"
        mislabeled["intent"]["operation_grammar"] = PLANES.FF_GRAMMAR
        mislabeled["transaction"]["kind"] = "ff-append"
        mislabeled["transaction"]["grammar"] = PLANES.FF_GRAMMAR
        with self.assertRaises(V2.NativePlanV2Error):
            V2.validate_plan(mislabeled)
        authorized = copy.deepcopy(plan)
        authorized["execution_authorized"] = True
        with self.assertRaisesRegex(V2.NativePlanV2Error, "execution_authorized"):
            V2.validate_plan(authorized)

    def test_noncanonical_duplicate_float_and_result_tamper_fail(self):
        raw = CRYPTO.canonical_json_bytes(ff_plan())
        self.assertEqual(V2.load_plan(raw)["schema"], V2.NATIVE_PLAN_V2_SCHEMA)
        with self.assertRaises(V2.NativePlanV2Error):
            V2.load_plan(raw + b"\n")
        with self.assertRaises(CRYPTO.NativePlanError):
            CRYPTO.strict_json_loads(b'{"a":1,"a":2}')
        with self.assertRaises(CRYPTO.NativePlanError):
            CRYPTO.strict_json_loads(b'{"a":1.5}')
        tampered = ff_plan()
        tampered["proofs"]["transaction_result_sha256"] = "0" * 64
        with self.assertRaisesRegex(V2.NativePlanV2Error, "result digest"):
            V2.validate_plan(tampered)

    def test_cli_build_inspect_and_no_execution_or_private_key_surface(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            draft = root / "draft.json"
            plan_path = root / "plan.json"
            report = root / "report.json"
            draft.write_bytes(CRYPTO.canonical_json_bytes(ff_plan()))
            self.assertEqual(
                CLI.main(
                    [
                        "build",
                        "--input",
                        str(draft),
                        "--output",
                        str(plan_path),
                    ]
                ),
                0,
            )
            self.assertEqual(
                CLI.main(
                    [
                        "inspect",
                        "--plan",
                        str(plan_path),
                        "--output",
                        str(report),
                    ]
                ),
                0,
            )
            value = CRYPTO.strict_json_loads(report.read_bytes())
            self.assertEqual(value["summary"]["transaction_kind"], "ff-append")
            self.assertFalse(value["execution_authorized"])
        commands = CLI.parser()._subparsers._group_actions[0].choices
        self.assertNotIn("execute", commands)
        self.assertNotIn("sign", commands)
        help_text = CLI.parser().format_help().lower()
        self.assertNotIn("private-key", help_text)

    def test_two_person_ed25519_authorizes_intent_not_execution(self):
        plan_bytes = CRYPTO.canonical_json_bytes(ff_plan())
        author_private, author = key_material("alice-v2", ("author",))
        reviewer_private, reviewer = key_material("bob-v2", ("independent-reviewer",))
        root, keyset = trust_documents([author, reviewer])

        def approval(private, key, role):
            statement = V2.make_approval_statement(
                plan_bytes,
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
            signature = private.sign(V2.approval_signing_preimage(statement))
            return CRYPTO.canonical_json_bytes(
                V2.assemble_detached_approval(statement, signature)
            )

        result = V2.verify_authorization(
            plan_bytes,
            [
                approval(author_private, author, "author"),
                approval(reviewer_private, reviewer, "independent-reviewer"),
            ],
            root,
            keyset,
            CRYPTO.sha256_hex(root),
            now=datetime.datetime(2026, 12, 2, 12, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual(result["verdicts"]["cryptographic_validity"]["status"], "PASS")
        self.assertEqual(result["verdicts"]["semantic_correctness"]["status"], "PASS")
        self.assertEqual(result["verdicts"]["independent_approval"]["status"], "PASS")
        self.assertEqual(result["verdicts"]["policy_authorization"]["status"], "PASS")
        self.assertEqual(result["verdicts"]["execution_eligibility"]["status"], "FAIL")
        self.assertEqual(result["verdicts"]["physical_validation"]["status"], "FAIL")
        self.assertFalse(result["execution_authorized"])


class NativePlanV2AuthorizationAdversarialTests(unittest.TestCase):
    def setUp(self):
        self.plan_bytes = CRYPTO.canonical_json_bytes(ff_plan())
        self.author_private, self.author = key_material("alice-v2", ("author",))
        self.reviewer_private, self.reviewer = key_material(
            "bob-v2", ("independent-reviewer",)
        )
        self.now = datetime.datetime(2026, 12, 2, 12, tzinfo=datetime.timezone.utc)

    def approval(self, private, key, role, plan_bytes=None):
        plan_bytes = plan_bytes or self.plan_bytes
        statement = V2.make_approval_statement(
            plan_bytes,
            role,
            key["principal_id"],
            key["key_id"],
            "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            [{"media_type": "application/json", "sha256": "c" * 64, "size_bytes": 10}],
        )
        signature = private.sign(V2.approval_signing_preimage(statement))
        return CRYPTO.canonical_json_bytes(
            V2.assemble_detached_approval(statement, signature)
        )

    def verify(
        self,
        approvals,
        root=None,
        keyset=None,
        pin=None,
        minimum_seen_epoch=None,
        now=None,
    ):
        if root is None or keyset is None:
            root, keyset = trust_documents([self.author, self.reviewer])
        return V2.verify_authorization(
            self.plan_bytes,
            approvals,
            root,
            keyset,
            CRYPTO.sha256_hex(root) if pin is None else pin,
            now=now or self.now,
            minimum_seen_epoch=minimum_seen_epoch,
        )

    def normal_approvals(self):
        return [
            self.approval(self.author_private, self.author, "author"),
            self.approval(self.reviewer_private, self.reviewer, "independent-reviewer"),
        ]

    def test_wrong_external_pin_and_epoch_rollback_fail_policy(self):
        bad_pin = self.verify(self.normal_approvals(), pin="0" * 64)
        self.assertEqual(bad_pin["verdicts"]["policy_authorization"]["status"], "FAIL")
        rollback = self.verify(self.normal_approvals(), minimum_seen_epoch=4)
        self.assertEqual(rollback["verdicts"]["policy_authorization"]["status"], "FAIL")
        self.assertTrue(
            any(
                "rollback" in reason
                for reason in rollback["verdicts"]["policy_authorization"]["reasons"]
            )
        )

    def test_revocation_and_expired_key_or_approval_fail_crypto(self):
        root, keyset = trust_documents(
            [self.author, self.reviewer],
            revocations=[
                {
                    "key_id": self.reviewer["key_id"],
                    "effective_utc": "2026-12-02T11:00:00+00:00",
                    "reason": "test revocation",
                }
            ],
        )
        revoked = self.verify(self.normal_approvals(), root, keyset)
        self.assertEqual(
            revoked["verdicts"]["cryptographic_validity"]["status"], "FAIL"
        )

        expired_reviewer = copy.deepcopy(self.reviewer)
        expired_reviewer["expires_utc"] = "2026-12-02T11:00:00+00:00"
        root, keyset = trust_documents([self.author, expired_reviewer])
        expired_key = self.verify(self.normal_approvals(), root, keyset)
        self.assertEqual(
            expired_key["verdicts"]["cryptographic_validity"]["status"], "FAIL"
        )

        expired_approval = self.verify(
            self.normal_approvals(),
            now=datetime.datetime(2026, 12, 3, 8, 30, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual(
            expired_approval["verdicts"]["cryptographic_validity"]["status"],
            "FAIL",
        )

    def test_expired_plan_and_policy_mismatch_fail_authorization(self):
        expired = self.verify(
            self.normal_approvals(),
            now=datetime.datetime(2026, 12, 3, 9, 0, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual(expired["verdicts"]["policy_authorization"]["status"], "FAIL")

        root_bytes, keyset_bytes = trust_documents([self.author, self.reviewer])
        keyset = CRYPTO.strict_json_loads(keyset_bytes)
        keyset["policies"][0]["policy_sha256"] = "8" * 64
        keyset_bytes = CRYPTO.canonical_json_bytes(keyset)
        root = CRYPTO.strict_json_loads(root_bytes)
        root["trusted_keyset_sha256"] = CRYPTO.sha256_hex(keyset_bytes)
        root_bytes = CRYPTO.canonical_json_bytes(root)
        mismatch = self.verify(
            self.normal_approvals(),
            root_bytes,
            keyset_bytes,
            pin=CRYPTO.sha256_hex(root_bytes),
        )
        self.assertEqual(mismatch["verdicts"]["policy_authorization"]["status"], "FAIL")

    def test_same_principal_duplicate_roles_and_keys_fail_independence(self):
        reviewer_private, reviewer = key_material("alice-v2", ("independent-reviewer",))
        root, keyset = trust_documents([self.author, reviewer])
        same_principal = self.verify(
            [
                self.approval(self.author_private, self.author, "author"),
                self.approval(reviewer_private, reviewer, "independent-reviewer"),
            ],
            root,
            keyset,
        )
        self.assertEqual(
            same_principal["verdicts"]["independent_approval"]["status"], "FAIL"
        )

        duplicate_role = self.verify(
            [
                self.approval(self.author_private, self.author, "author"),
                self.approval(self.author_private, self.author, "author"),
            ]
        )
        self.assertEqual(
            duplicate_role["verdicts"]["independent_approval"]["status"], "FAIL"
        )

    def test_v1_v2_schema_and_signature_domains_do_not_cross(self):
        statement = V2.make_approval_statement(
            self.plan_bytes,
            "author",
            self.author["principal_id"],
            self.author["key_id"],
            "2026-12-02T10:00:00+00:00",
            "2026-12-03T08:00:00+00:00",
            [{"media_type": "application/json", "sha256": "c" * 64, "size_bytes": 10}],
        )
        canonical = CRYPTO.canonical_json_bytes(statement)
        wrong_preimage = (
            CRYPTO.APPROVAL_DOMAIN + struct.pack(">Q", len(canonical)) + canonical
        )
        wrong_signature = self.author_private.sign(wrong_preimage)
        wrong_domain = CRYPTO.canonical_json_bytes(
            V2.assemble_detached_approval(statement, wrong_signature)
        )
        result = self.verify(
            [
                wrong_domain,
                self.approval(
                    self.reviewer_private, self.reviewer, "independent-reviewer"
                ),
            ]
        )
        self.assertEqual(result["verdicts"]["cryptographic_validity"]["status"], "FAIL")
        with self.assertRaises(CRYPTO.NativePlanError):
            CRYPTO.load_canonical_json(wrong_domain, CRYPTO.DETACHED_APPROVAL_SCHEMA)

        v1_bytes = CRYPTO.canonical_json_bytes(valid_plan())
        v1_approval = signed_approval(
            v1_bytes, self.author_private, self.author, "author"
        )
        mixed = self.verify(
            [
                v1_approval,
                self.approval(
                    self.reviewer_private, self.reviewer, "independent-reviewer"
                ),
            ]
        )
        self.assertEqual(mixed["verdicts"]["cryptographic_validity"]["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
