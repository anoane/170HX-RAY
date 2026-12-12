# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Python/C differential vectors for inert XRAYCIB1 structural/image replay."""

import copy
import hashlib
import os
import random
import subprocess
import tempfile
import unittest
from pathlib import Path

import xray_cold_intent_binary_v1 as binary
import xray_cold_intent_v3 as cold
import xray_crypto as crypto
import xray_storage_planes as storage
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_v2 import (
    base_v2,
    descriptor_dict,
    ff_plan,
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
    iff_write,
)

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"


class Cib1CParserTests(unittest.TestCase):
    temporary: "tempfile.TemporaryDirectory[str]"
    checker: Path

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        configured = os.environ.get("XRAY_CIB1_CHECKER")
        if configured:
            cls.checker = Path(configured)
            return
        cls.checker = Path(cls.temporary.name) / "cib1-check"
        flags = subprocess.run(
            ["pkg-config", "--cflags", "--libs", "openssl"],
            text=True,
            capture_output=True,
            check=True,
        ).stdout.split()
        subprocess.run(
            [
                "cc",
                "-DXRAY_CIB1_HOST_TEST",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                f"-I{KERNEL}",
                str(KERNEL / "170hx_xray_cib1.c"),
                str(KERNEL / "170hx_xray_cib1_host_test.c"),
                "-o",
                str(cls.checker),
                *flags,
            ],
            capture_output=True,
            text=True,
            check=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def artifact(self, source=None):
        return binary.encode_binary_intent(
            crypto.canonical_json_bytes(
                intent_fixture(ff_plan() if source is None else source)
            )
        )

    def test_zero_core_binding_digests_refused_by_v3_and_c(self):
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            original = self.artifact(factory())
            self.assertEqual(self.check(original).returncode, 0)
            for label, path, offset in (
                ("cold capture", ("cold_capture_binding", "sha256"), 80),
                ("policy", ("authorization_policy", "policy_sha256"), 352),
                ("waveform", ("glitch_constraints", "waveform_profile_sha256"), 384),
                ("programming", ("programming_binding", "profile_sha256"), 416),
            ):
                with self.subTest(kind=factory.__name__, binding=label):
                    # The same rehashed-envelope construction must accept a
                    # changed nonzero digest, so zero rejection is isolated.
                    nonzero = intent_fixture(factory())
                    nonzero[path[0]][path[1]] = "1" * 64
                    if label == "cold capture":
                        nonzero["target"]["state"]["capture_sha256"] = "1" * 64
                    nonzero_forged = self.forge_with_matching_source_hash(
                        nonzero, original, ((offset, bytes.fromhex("11" * 32)),)
                    )
                    self.assertEqual(self.check(nonzero_forged).returncode, 0)
                    value = intent_fixture(factory())
                    value[path[0]][path[1]] = "0" * 64
                    if label == "cold capture":
                        value["target"]["state"]["capture_sha256"] = "0" * 64
                    raw = crypto.canonical_json_bytes(value)
                    with self.assertRaisesRegex(
                        cold.ColdIntentError, "zero CIB1 digest"
                    ):
                        cold.load_cold_intent(raw)
                    with self.assertRaises(binary.BinaryColdIntentError):
                        binary.encode_binary_intent(raw)
                    forged = self.forge_with_matching_source_hash(
                        value, original, ((offset, bytes(32)),)
                    )
                    self.assertNotEqual(self.check(forged).returncode, 0)

    def check(self, data, *extra):
        with tempfile.NamedTemporaryFile(dir=self.temporary.name) as artifact:
            artifact.write(data)
            artifact.flush()
            return subprocess.run(
                [str(self.checker), *extra, artifact.name],
                capture_output=True,
                text=True,
                check=False,
            )

    @staticmethod
    def rehash_outer(data):
        value = bytearray(data)
        value[24:56] = hashlib.sha256(value[56:]).digest()
        return bytes(value)

    @staticmethod
    def forge_with_matching_source_hash(value, original, core_replacements=()):
        """Adversarial bytes: C structural checks cannot assume Python validity."""
        record = binary._encode_value(value, 0, [0])
        core = bytearray(original[56:4664])
        core[48:80] = hashlib.sha256(crypto.canonical_json_bytes(value)).digest()
        for offset, replacement in core_replacements:
            core[offset : offset + len(replacement)] = replacement
        core[16:48] = hashlib.sha256(core[48:]).digest()
        payload = bytes(core) + record
        header = binary.HEADER.pack(
            binary.MAGIC,
            binary.VERSION,
            0,
            binary.HEADER.size + len(payload),
            len(core),
            len(record),
            hashlib.sha256(payload).digest(),
        )
        return header + payload

    def test_all_typed_python_vectors_have_matching_c_dispatch(self):
        for expected, factory in (
            (1, ff_plan),
            (2, fpf_plan),
            (3, iff_prefix_plan),
            (4, iff_retarget_plan),
            (5, iff_empty_plan),
        ):
            with self.subTest(factory=factory.__name__):
                data = self.artifact(factory())
                self.assertEqual(self.check(data).returncode, 0)
                self.assertIn(
                    f"structural-only kind={expected} ", self.check(data).stdout
                )
                self.assertIn(
                    "storage-result-digest=1",
                    self.check(data).stdout,
                )
                self.assertEqual(
                    binary.decode_binary_intent(data)["transaction_kind"],
                    intent_fixture(factory())["transaction"]["kind"],
                )

    def test_valid_shifted_and_multi_action_python_plans_match_c(self):
        hex32 = lambda value: f"0x{value:08x}"  # noqa: E731
        rir = [0] * 8

        ff_pre = [0] * 512
        ff_pre[222] = (0x1234 << 16) | (8 << 6) | 1
        ff_descriptor = storage.FFWindowDescriptor(
            222, 511, 512, storage.words_sha256(ff_pre), "shifted FF frontier"
        )
        ff_intents = [
            storage.FFRecordIntent(1, 8, 0x5678, "overwrite-existing"),
            storage.FFRecordIntent(2, 9, 0x2468, "new-block"),
        ]
        ff_reserve = storage.FFReservePolicy(1, 2, 1, 1, 1)
        ff_result = storage.plan_ff_append(
            ff_pre, ff_descriptor, ff_intents, ff_reserve, inert_then_arm=False
        )
        ff_post = ff_pre[:]
        for operation in ff_result["details"]["operations"]:
            ff_post[operation["row"]] = int(operation["final_word"], 16)
        ff_transaction = {
            "kind": "ff-append",
            "grammar": storage.FF_GRAMMAR,
            "descriptor": {
                "fuseless_start": 222,
                "fuseless_end": 511,
                "iff_start": 512,
                "image_sha256": storage.words_sha256(ff_pre),
                "source": "shifted FF frontier",
            },
            "reserve_policy": {
                "boot_buffer_rows": 1,
                "correction_rows": 2,
                "recovery_rows": 1,
                "sm_redisable_rows": 1,
                "revert_tail_rows": 1,
            },
            "intents": [
                {
                    "chain": intent.chain,
                    "block": intent.block,
                    "data": intent.data,
                    "intent_id": intent.intent_id,
                }
                for intent in ff_intents
            ],
            "inert_then_arm": False,
        }

        fpf_pre = [0] * 512
        rir[0] = (1000 << 2) | 1  # valid repair outside this RCHK closure
        fpf_actions = [
            storage.FPFAction("OPT_ECC_EN", "assert-primary", "ecc-primary"),
            storage.FPFAction(
                "OPT_SM_SPEED_SELECT_DP", "assert-adjacent", "dp-adjacent"
            ),
        ]
        fpf_result = storage.plan_fpf_actions(fpf_pre, fpf_actions, rir)
        fpf_post = fpf_pre[:]
        for operation in fpf_result["details"]["operations"]:
            fpf_post[operation["row"]] |= 1 << operation["bit"]
        fpf_transaction = {
            "kind": "fpf-columns",
            "grammar": storage.FPF_GRAMMAR,
            "actions": [
                {
                    "field_id": action.field_id,
                    "action": action.action,
                    "intent_id": action.intent_id,
                }
                for action in fpf_actions
            ],
            "rchk_columns": fpf_result["details"]["rchk_columns"],
        }

        iff_pre = [0] * 512
        iff_pre[500:502] = iff_write(0x000D568, 0x0000EF8F)
        iff_descriptor = storage.IFFDescriptor(
            222,
            511,
            500,
            501,
            storage.words_sha256(iff_pre),
            storage.words_sha256(iff_pre[500:512]),
            "shifted IFF suffix",
            live_start=500,
            live_last=501,
        )
        iff_intents = [
            storage.IFFWriteDwordIntent("FEAT_OVR_SM_SPD", 0x88888888, "ss0"),
            storage.IFFWriteDwordIntent("FEAT_OVR_SM_SPD_1", 8, "ss1"),
        ]
        iff_reserve = storage.IFFReservePolicy(3, 2, 1)
        iff_result = storage.plan_iff_prefix(
            iff_pre, iff_descriptor, iff_intents, iff_reserve
        )
        iff_post = iff_pre[:]
        for transition in iff_result["details"]["physical_transitions"]:
            iff_post[transition["row"]] = int(transition["after"], 16)
        iff_transaction = {
            "kind": "iff-prefix",
            "grammar": storage.IFF_PREFIX_GRAMMAR,
            "descriptor": {
                "fuseless_start": 222,
                "fuseless_end": 511,
                "active_start": 500,
                "active_last": 501,
                "image_sha256": storage.words_sha256(iff_pre),
                "suffix_sha256": storage.words_sha256(iff_pre[500:512]),
                "source": "shifted IFF suffix",
                "live_start": 500,
                "live_last": 501,
                "sw_override_active": False,
                "sw_fusing_active": False,
            },
            "reserve_policy": {
                "ff_future_rows": 3,
                "correction_rows": 2,
                "recovery_rows": 1,
            },
            "intents": [
                {
                    "operation": "write-dword",
                    "target_id": intent.target_id,
                    "value": hex32(intent.value),
                    "intent_id": intent.intent_id,
                }
                for intent in iff_intents
            ],
        }

        for kind, before, after, before_rir, transaction, result in (
            ("ff-append", ff_pre, ff_post, [0] * 8, ff_transaction, ff_result),
            ("fpf-columns", fpf_pre, fpf_post, rir, fpf_transaction, fpf_result),
            ("iff-prefix", iff_pre, iff_post, [0] * 8, iff_transaction, iff_result),
        ):
            with self.subTest(kind=kind):
                plan = base_v2(
                    kind,
                    before,
                    after,
                    before_rir,
                    before_rir,
                    transaction,
                    result,
                )
                data = self.artifact(plan)
                self.assertEqual(self.check(data).returncode, 0)
                self.assertEqual(
                    binary.decode_binary_intent(data)["transaction_kind"], kind
                )

    def test_every_current_fpf_field_role_matches_python(self):
        pre = [0] * 512
        rir = [0] * 8
        for field_id, policy in storage.FPF_FIELD_POLICIES.items():
            for role in storage.FPF_ACTION_ROLE:
                if not policy[storage.FPF_ACTION_ROLE[role]]:
                    continue
                with self.subTest(field_id=field_id, role=role):
                    action = storage.FPFAction(field_id, role, "field-one")
                    result = storage.plan_fpf_actions(pre, [action], rir)
                    self.assertTrue(result["evidence_stages"]["plannable"])
                    post = pre[:]
                    for operation in result["details"]["operations"]:
                        post[operation["row"]] |= 1 << operation["bit"]
                    transaction = {
                        "kind": "fpf-columns",
                        "grammar": storage.FPF_GRAMMAR,
                        "actions": [
                            {
                                "field_id": field_id,
                                "action": role,
                                "intent_id": "field-one",
                            }
                        ],
                        "rchk_columns": result["details"]["rchk_columns"],
                    }
                    plan = base_v2(
                        "fpf-columns", pre, post, rir, rir, transaction, result
                    )
                    data = self.artifact(plan)
                    self.assertEqual(self.check(data).returncode, 0)
                    self.assertEqual(
                        binary.decode_binary_intent(data)["transaction_kind"],
                        "fpf-columns",
                    )

    def test_ff_one_hot_and_word_boundaries_match_python(self):
        pre = [0] * 512
        rir = [0] * 8
        descriptor = storage.FFWindowDescriptor(
            222, 511, 512, storage.words_sha256(pre), "edge FF words"
        )
        reserve = storage.FFReservePolicy(1, 1, 1, 1, 1)
        for chain, block, value in (
            (1, 0, 0),
            (2, 1023, 65535),
            (4, 1, 0),
            (8, 1023, 1),
            (16, 0, 65535),
        ):
            with self.subTest(chain=chain, block=block, value=value):
                intent = storage.FFRecordIntent(chain, block, value, "edge-one")
                result = storage.plan_ff_append(
                    pre, descriptor, [intent], reserve, inert_then_arm=False
                )
                self.assertTrue(result["evidence_stages"]["plannable"])
                post = pre[:]
                operation = result["details"]["operations"][0]
                post[operation["row"]] = int(operation["final_word"], 16)
                transaction = {
                    "kind": "ff-append",
                    "grammar": storage.FF_GRAMMAR,
                    "descriptor": {
                        "fuseless_start": 222,
                        "fuseless_end": 511,
                        "iff_start": 512,
                        "image_sha256": storage.words_sha256(pre),
                        "source": "edge FF words",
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
                            "chain": chain,
                            "block": block,
                            "data": value,
                            "intent_id": "edge-one",
                        }
                    ],
                    "inert_then_arm": False,
                }
                plan = base_v2("ff-append", pre, post, rir, rir, transaction, result)
                data = self.artifact(plan)
                self.assertEqual(self.check(data).returncode, 0)
                self.assertEqual(
                    binary.decode_binary_intent(data)["transaction_kind"],
                    "ff-append",
                )

    def test_empty_iff_null_marker_replay_matches_python(self):
        pre = [0] * 512
        pre[510] = 0x20  # Inactive physical IFF marker, not a blank row.
        rir = [0] * 8
        descriptor = storage.IFFDescriptor(
            222,
            511,
            510,
            511,
            storage.words_sha256(pre),
            storage.words_sha256(pre[510:]),
            "null-marker IFF suffix",
            live_start=510,
            live_last=511,
        )
        intent = storage.IFFWriteDwordIntent("FEAT_OVR_SM_SPD", 0x88888888, "ss0")
        reserve = storage.IFFReservePolicy(1, 1, 1)
        result = storage.plan_iff_replacement(pre, descriptor, [intent], reserve)
        self.assertTrue(result["evidence_stages"]["plannable"])
        post = pre[:]
        for transition in result["details"]["physical_transitions"]:
            post[transition["row"]] = int(transition["after"], 16)
        transaction = {
            "kind": "iff-empty-initialize",
            "grammar": storage.IFF_GRAMMAR,
            "descriptor": {
                "fuseless_start": 222,
                "fuseless_end": 511,
                "active_start": 510,
                "active_last": 511,
                "image_sha256": storage.words_sha256(pre),
                "suffix_sha256": storage.words_sha256(pre[510:]),
                "source": "null-marker IFF suffix",
                "live_start": 510,
                "live_last": 511,
                "sw_override_active": False,
                "sw_fusing_active": False,
            },
            "reserve_policy": {
                "ff_future_rows": 1,
                "correction_rows": 1,
                "recovery_rows": 1,
            },
            "intents": [
                {
                    "operation": "write-dword",
                    "target_id": "FEAT_OVR_SM_SPD",
                    "value": "0x88888888",
                    "intent_id": "ss0",
                }
            ],
        }
        plan = base_v2("iff-empty-initialize", pre, post, rir, rir, transaction, result)
        data = self.artifact(plan)
        self.assertEqual(self.check(data).returncode, 0)
        self.assertEqual(
            binary.decode_binary_intent(data)["transaction_kind"],
            "iff-empty-initialize",
        )

        # A second physical null marker forces the reference allocator to
        # invalidate two rows and move the typed record backward.
        pre_with_tail = pre[:]
        pre_with_tail[511] = 0x20
        shifted_descriptor = storage.IFFDescriptor(
            222,
            511,
            510,
            511,
            storage.words_sha256(pre_with_tail),
            storage.words_sha256(pre_with_tail[510:]),
            "null-marker IFF suffix",
            live_start=510,
            live_last=511,
        )
        shifted_result = storage.plan_iff_replacement(
            pre_with_tail, shifted_descriptor, [intent], reserve
        )
        self.assertTrue(shifted_result["evidence_stages"]["plannable"])
        self.assertEqual(len(shifted_result["details"]["invalidations"]), 2)
        shifted_post = pre_with_tail[:]
        for transition in shifted_result["details"]["physical_transitions"]:
            shifted_post[transition["row"]] = int(transition["after"], 16)
        shifted_transaction = copy.deepcopy(transaction)
        shifted_descriptor_payload = shifted_transaction["descriptor"]
        if not isinstance(shifted_descriptor_payload, dict):
            raise AssertionError("shifted IFF descriptor fixture is malformed")
        shifted_descriptor_payload["image_sha256"] = storage.words_sha256(
            pre_with_tail
        )
        shifted_descriptor_payload["suffix_sha256"] = storage.words_sha256(
            pre_with_tail[510:]
        )
        shifted_plan = base_v2(
            "iff-empty-initialize",
            pre_with_tail,
            shifted_post,
            rir,
            rir,
            shifted_transaction,
            shifted_result,
        )
        shifted_data = self.artifact(shifted_plan)
        self.assertEqual(self.check(shifted_data).returncode, 0)
        self.assertEqual(
            binary.decode_binary_intent(shifted_data)["transaction_kind"],
            "iff-empty-initialize",
        )

    def test_ff_result_digest_matches_randomized_python_planner_vectors(self):
        rng = random.Random(0xC1B1)
        for case in range(24):
            with self.subTest(case=case):
                pre = [0] * 512
                for offset in range(case % 6):
                    chain = (1, 2, 4, 8, 16)[offset % 5]
                    pre[222 + offset] = (
                        ((rng.randrange(1, 0x10000) & 0xFFFF) << 16)
                        | ((offset % 3) << 6)
                        | chain
                    )
                if case % 5 == 0:
                    pre[222 + case % 6] = 0xFFFFFFFF
                elif case % 7 == 0:
                    pre[222 + case % 6] = (0x1234 << 16) | (9 << 6)
                elif case % 11 == 0:
                    pre[222 + case % 6] = (0x5678 << 16) | (9 << 6) | 31
                source = "unicode-λ" if case % 4 == 0 else "randomized FF prefix"
                descriptor = storage.FFWindowDescriptor(
                    222, 511, 512, storage.words_sha256(pre), source
                )
                intents = [
                    storage.FFRecordIntent(
                        (1, 2, 4, 8, 16)[index % 5],
                        20 + case * 3 + index,
                        rng.randrange(1, 0x10000),
                        (
                            f"case-{case}-μ-{index}"
                            if case % 4 == 0
                            else f"case-{case}-{index}"
                        ),
                    )
                    for index in range(1 + case % 3)
                ]
                reserve = storage.FFReservePolicy(1, 2, 1, 1, 1)
                inert_then_arm = bool(case % 2)
                result = storage.plan_ff_append(
                    pre, descriptor, intents, reserve,
                    inert_then_arm=inert_then_arm,
                )
                self.assertTrue(result["evidence_stages"]["plannable"])
                post = pre[:]
                for operation in result["details"]["operations"]:
                    post[operation["row"]] = int(operation["final_word"], 16)
                transaction = {
                    "kind": "ff-append",
                    "grammar": storage.FF_GRAMMAR,
                    "descriptor": {
                        "fuseless_start": 222,
                        "fuseless_end": 511,
                        "iff_start": 512,
                        "image_sha256": descriptor.image_sha256,
                        "source": source,
                    },
                    "reserve_policy": {
                        "boot_buffer_rows": 1,
                        "correction_rows": 2,
                        "recovery_rows": 1,
                        "sm_redisable_rows": 1,
                        "revert_tail_rows": 1,
                    },
                    "intents": [
                        {
                            "chain": intent.chain,
                            "block": intent.block,
                            "data": intent.data,
                            "intent_id": intent.intent_id,
                        }
                        for intent in intents
                    ],
                    "inert_then_arm": inert_then_arm,
                }
                rir = [0] * 8
                plan = base_v2("ff-append", pre, post, rir, rir, transaction, result)
                data = self.artifact(plan)
                checked = self.check(data)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertIn("storage-result-digest=1", checked.stdout)
                self.assertEqual(
                    binary.decode_binary_intent(data)["transaction_kind"],
                    "ff-append",
                )

    def test_fpf_result_digest_matches_randomized_python_planner_vectors(self):
        rng = random.Random(0xF0F1)
        fields = tuple(storage.FPF_FIELD_POLICIES)
        for case in range(24):
            with self.subTest(case=case):
                pre = [0] * 512
                rir = [0] * 8
                if case % 2:
                    rir[0] = 0x12340005  # One unrelated valid and one invalid half.
                selected = rng.sample(fields, 1 + case % 3)
                actions = []
                for index, field_id in enumerate(selected):
                    policy = storage.FPF_FIELD_POLICIES[field_id]
                    role = (
                        "adjacent"
                        if index and policy["adjacent"] and case % 2
                        else "primary"
                    )
                    if index and case % 3 == 0:
                        for row, bit in policy[role]:
                            pre[row] |= 1 << bit
                    actions.append(
                        storage.FPFAction(
                            field_id,
                            (
                                "assert-adjacent"
                                if role == "adjacent"
                                else "assert-primary"
                            ),
                            (
                                f"fpf-{case}-μ-{index}"
                                if case % 4 == 0
                                else f"fpf-{case}-{index}"
                            ),
                        )
                    )
                result = storage.plan_fpf_actions(pre, actions, rir)
                self.assertTrue(result["evidence_stages"]["plannable"])
                post = pre[:]
                for operation in result["details"]["operations"]:
                    post[operation["row"]] |= 1 << operation["bit"]
                transaction = {
                    "kind": "fpf-columns",
                    "grammar": storage.FPF_GRAMMAR,
                    "actions": [
                        {
                            "field_id": action.field_id,
                            "action": action.action,
                            "intent_id": action.intent_id,
                        }
                        for action in actions
                    ],
                    "rchk_columns": result["details"]["rchk_columns"],
                }
                plan = base_v2("fpf-columns", pre, post, rir, rir, transaction, result)
                data = self.artifact(plan)
                checked = self.check(data)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertIn("storage-result-digest=1", checked.stdout)
                self.assertEqual(
                    binary.decode_binary_intent(data)["transaction_kind"],
                    "fpf-columns",
                )

    def test_iff_result_digests_match_randomized_python_planner_vectors(self):
        rng = random.Random(0x1FF)
        rir = [0] * 8
        for case in range(36):
            kind = ("iff-prefix", "iff-retarget", "iff-empty-initialize")[case % 3]
            with self.subTest(case=case, kind=kind):
                pre = [0] * 512
                write_intents: list[storage.IFFWriteDwordIntent] = []
                retarget_intents: list[storage.IFFRetargetIntent] = []
                if case % 4:
                    pre[222] = 1  # An existing FF row outside the IFF suffix.
                source = f"IFF source λ-{case}" if case % 2 else f"IFF source {case}"
                if kind == "iff-prefix":
                    start = 492 + rng.randrange(0, 10)
                    pre[start : start + 2] = iff_write(
                        0x000D568, rng.randrange(1, 0xFFFF)
                    )
                    active_last = start + 1
                    if case % 2 and start + 4 <= 511:
                        # A distinct existing MODIFY_DW tests generic record decoding.
                        command = ((0x000D56C >> 2) << 6) | 0x3C
                        pre[start + 2 : start + 5] = [command, 0xFFFFFFFE, 1]
                        active_last = start + 4
                    if start + 6 <= 511:
                        pre[start + 6] = 0x60  # Python treats opcode-zero as null.
                    live_last = 511 if case % 2 else active_last
                    descriptor = storage.IFFDescriptor(
                        222, 511, start, active_last,
                        storage.words_sha256(pre),
                        storage.words_sha256(pre[start:]), source,
                        live_start=start, live_last=live_last,
                    )
                    write_intents = [
                        storage.IFFWriteDwordIntent(
                            "FEAT_OVR_SM_SPD", 0x88888888, f"ss0-μ-{case}"
                        )
                    ]
                    if case % 2:
                        write_intents.append(storage.IFFWriteDwordIntent(
                            "FEAT_OVR_SM_SPD_1", 8, f"ss1-{case}"
                        ))
                    reserve = storage.IFFReservePolicy(1, 2, 1)
                    result = storage.plan_iff_prefix(
                        pre, descriptor, write_intents, reserve)
                elif kind == "iff-retarget":
                    start = 482 + rng.randrange(0, 16)
                    source_row = start
                    if case % 2:
                        pre[start : start + 2] = iff_write(0x000D568, 0xEF8F)
                        source_row += 2
                    policy = storage.IFF_RETARGET_POLICIES[
                        "P2P_PRIV_FROM_FACTORY_TRAP13"
                    ]
                    pre[source_row : source_row + 2] = policy["source_words"]
                    active_last = source_row + 1
                    if case % 4 == 1:
                        command = ((0x000D56C >> 2) << 6) | 0x3B
                        pre[active_last + 1 : active_last + 4] = [command, 0xFFFF, 0xAB]
                        active_last += 3
                    if active_last + 2 <= 511:
                        pre[active_last + 2] = 0x60
                    live_last = 511 if case % 2 else active_last
                    descriptor = storage.IFFDescriptor(
                        222, 511, start, active_last,
                        storage.words_sha256(pre),
                        storage.words_sha256(pre[start:]), source,
                        live_start=start, live_last=live_last,
                    )
                    retarget_intents = [storage.IFFRetargetIntent(
                        "P2P_PRIV_FROM_FACTORY_TRAP13", f"p2p-μ-{case}"
                    )]
                    result = storage.plan_iff_retargets(
                        pre, descriptor, retarget_intents)
                else:
                    marker_rows = ((500, 501), (510, 511), (500, 510), ())[
                        case % 4
                    ]
                    for row in marker_rows:
                        pre[row] = 0x20 if row % 2 else 0x60
                    start = min(marker_rows) if marker_rows else 512
                    descriptor = storage.IFFDescriptor(
                        222, 511, start, 511,
                        storage.words_sha256(pre),
                        storage.words_sha256(pre[start:]), source,
                        live_start=start, live_last=511,
                    )
                    write_intents = [storage.IFFWriteDwordIntent(
                        "FEAT_OVR_SM_SPD", 0x88888888, f"ss0-μ-{case}"
                    )]
                    if case % 3 == 2:
                        write_intents.append(storage.IFFWriteDwordIntent(
                            "FEAT_OVR_SM_SPD_1", 8, f"ss1-{case}"
                        ))
                    reserve = storage.IFFReservePolicy(1, 2, 1)
                    result = storage.plan_iff_replacement(
                        pre, descriptor, write_intents, reserve
                    )
                self.assertTrue(result["evidence_stages"]["plannable"], result)
                post = pre[:]
                if kind == "iff-retarget":
                    for operation in result["details"]["operations"]:
                        for offset, value in enumerate(operation["after_words"]):
                            post[operation["row_start"] + offset] = int(value, 16)
                else:
                    for transition in result["details"]["physical_transitions"]:
                        post[transition["row"]] = int(transition["after"], 16)
                transaction = {
                    "kind": kind,
                    "grammar": result["grammar"],
                    "descriptor": descriptor_dict(
                        pre, descriptor.active_start, descriptor.active_last,
                        descriptor.live_start, descriptor.live_last,
                    ),
                }
                transaction["descriptor"]["source"] = source
                if kind == "iff-retarget":
                    transaction["intents"] = [
                        {"policy_id": intent.policy_id, "intent_id": intent.intent_id}
                        for intent in retarget_intents
                    ]
                else:
                    transaction["reserve_policy"] = {
                        "ff_future_rows": reserve.ff_future_rows,
                        "correction_rows": reserve.correction_rows,
                        "recovery_rows": reserve.recovery_rows,
                    }
                    transaction["intents"] = [
                        {
                            "operation": "write-dword",
                            "target_id": intent.target_id,
                            "value": f"0x{intent.value:08x}",
                            "intent_id": intent.intent_id,
                        }
                        for intent in write_intents
                    ]
                plan = base_v2(kind, pre, post, rir, rir, transaction, result)
                data = self.artifact(plan)
                checked = self.check(data)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertIn("storage-result-digest=1", checked.stdout)
                self.assertEqual(
                    binary.decode_binary_intent(data)["transaction_kind"], kind
                )

    def test_rehashed_whitespace_only_typed_text_is_rejected_by_both(self):
        cases = (
            (ff_plan, ("transaction", "intents", 0, "intent_id")),
            (ff_plan, ("transaction", "descriptor", "source")),
            (fpf_plan, ("transaction", "actions", 0, "intent_id")),
            (iff_prefix_plan, ("transaction", "intents", 0, "intent_id")),
            (iff_prefix_plan, ("transaction", "descriptor", "source")),
            (iff_retarget_plan, ("transaction", "intents", 0, "intent_id")),
            (iff_empty_plan, ("transaction", "intents", 0, "intent_id")),
        )
        for factory, path in cases:
            for whitespace in (" \t\x1c", "\u00a0\u2003"):
                with self.subTest(factory=factory.__name__, path=path, text=whitespace):
                    value = copy.deepcopy(intent_fixture(factory()))
                    entry = value
                    for part in path[:-1]:
                        entry = entry[part]
                    entry[path[-1]] = whitespace
                    forged = self.forge_with_matching_source_hash(
                        value, self.artifact(factory())
                    )
                    self.assertNotEqual(self.check(forged).returncode, 0)
                    with self.assertRaisesRegex(
                        binary.BinaryColdIntentError, "typed cold intent replay failed"
                    ):
                        binary.decode_binary_intent(forged)

    def test_python_unicode_whitespace_table_matches_c_rejection(self):
        codepoints = (
            *range(0x09, 0x0E),
            *range(0x1C, 0x21),
            0x85,
            0xA0,
            0x1680,
            *range(0x2000, 0x200B),
            0x2028,
            0x2029,
            0x202F,
            0x205F,
            0x3000,
        )
        original = self.artifact()
        for codepoint in codepoints:
            with self.subTest(codepoint=f"U+{codepoint:04X}"):
                space = chr(codepoint)
                self.assertTrue(space.isspace())
                value = copy.deepcopy(intent_fixture())
                value["transaction"]["intents"][0]["intent_id"] = space
                forged = self.forge_with_matching_source_hash(value, original)
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_every_one_bit_mutation_is_rejected(self):
        data = self.artifact()
        result = self.check(data, "--mutate-all")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"rejected {len(data)} one-bit mutations", result.stdout)

    def test_failed_parse_clears_previous_summary(self):
        result = self.check(self.artifact(), "--summary-zero")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("failed parse cleared summary", result.stdout)

    def test_rehashed_malformed_grammar_and_selected_bindings_are_rejected(self):
        original = self.artifact()
        document_offset = binary.HEADER.size + 4608
        mutations = {}
        data = bytearray(original)
        data[document_offset] = 9  # Unknown root type.
        mutations["unknown root tag"] = data
        data = bytearray(original)
        self.assertEqual(data[document_offset], 6)
        data[document_offset + 4] = ord("z")  # First sorted map key now last.
        mutations["unsorted map key"] = data
        data = bytearray(original)
        offset = data.index(b"PICO-TEST")
        data[offset] = 0xFF
        mutations["invalid UTF-8"] = data
        data = bytearray(original)
        data[offset] = 0
        mutations["embedded NUL"] = data
        data = bytearray(original)
        offset = data.index(b"\x0bepoch_index\x03") + len(b"\x0bepoch_index\x03")
        data[offset + 7] = 0x80
        mutations["oversized integer"] = data
        data = bytearray(original)
        offset = data.index(b"ff-append")
        data[offset] = ord("z")
        mutations["unknown typed transaction"] = data
        data = bytearray(original)
        offset = data.index(b"0x00000000", document_offset)
        data[offset + 9] = ord("1")
        mutations["document image differs from core"] = data
        for label, changed in mutations.items():
            with self.subTest(label=label):
                result = self.check(self.rehash_outer(changed))
                self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_core_image_mutation_with_recomputed_envelope_is_rejected(self):
        data = bytearray(self.artifact())
        data[56 + 448] ^= 1
        data[56 + 16 : 56 + 48] = hashlib.sha256(data[56 + 48 : 56 + 4608]).digest()
        result = self.check(self.rehash_outer(data))
        self.assertNotEqual(result.returncode, 0)

    def test_rehashed_unselected_field_is_now_bound_to_canonical_source(self):
        data = bytearray(self.artifact())
        offset = data.index(b"PICO-TEST")
        data[offset] = ord("Q")
        changed = self.rehash_outer(data)
        self.assertNotEqual(self.check(changed).returncode, 0)
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "fixed core differs"):
            binary.decode_binary_intent(changed)

    def test_bad_adapter_type_rejected_even_with_matching_source_hash(self):
        value = copy.deepcopy(intent_fixture())
        value["glitch_constraints"]["adapter_type"] = "badxx"
        forged = self.forge_with_matching_source_hash(value, self.artifact())
        self.assertNotEqual(self.check(forged).returncode, 0)
        with self.assertRaises(binary.BinaryColdIntentError):
            binary.decode_binary_intent(forged)

    def test_rehashed_fixed_core_projection_mismatches_are_rejected(self):
        original = self.artifact()
        changes = {
            "BDF": (("target", "pci", "domain_bdf"), "0000:02:00.0"),
            "revision": (("target", "pci", "revision"), "0xa2"),
            "vendor": (("target", "pci", "vendor"), "0x10df"),
            "cold device": (("target", "pci", "device"), "0x20b5"),
            "held device": (
                ("runtime_requirements", "expected_held_pci", "device"),
                "0x2081",
            ),
            "subsystem vendor": (
                ("target", "pci", "subsystem_vendor"),
                "0x10df",
            ),
            "subsystem device": (
                ("target", "pci", "subsystem_device"),
                "0x1586",
            ),
            "PCI class": (("target", "pci", "pci_class"), "0x030201"),
            "cold capture digest": (
                ("target", "state", "capture_sha256"),
                "c" * 64,
            ),
            "post MAIN digest": (
                ("expected_post_state", "main_sha256"),
                "c" * 64,
            ),
            "post RIR digest": (
                ("expected_post_state", "rir_sha256"),
                "c" * 64,
            ),
            "post IDV2": (
                ("expected_post_state", "main_idv2"),
                "c" * 64,
            ),
            "not-before UTC": (
                ("validity", "not_before_utc"),
                "2026-12-02T10:00:00+00:00",
            ),
            "expiry UTC": (
                ("validity", "expires_utc"),
                "2026-12-03T10:00:00+00:00",
            ),
        }
        for label, (path, replacement) in changes.items():
            with self.subTest(label=label):
                value = copy.deepcopy(intent_fixture())
                entry = value
                for key in path[:-1]:
                    entry = entry[key]
                entry[path[-1]] = replacement
                # Preserve the Python held/cold PCI equality in the BDF case;
                # the remaining mismatch is strictly fixed-core projection.
                if label == "BDF":
                    value["runtime_requirements"]["expected_held_pci"]["domain_bdf"] = (
                        replacement
                    )
                forged = self.forge_with_matching_source_hash(value, original)
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_rehashed_matching_capture_size_above_python_limit_is_rejected(self):
        value = copy.deepcopy(intent_fixture())
        value["cold_capture_binding"]["size_bytes"] = 1 << 31
        forged = self.forge_with_matching_source_hash(
            value,
            self.artifact(),
            core_replacements=((112, (1 << 31).to_bytes(8, "little")),),
        )
        self.assertNotEqual(self.check(forged).returncode, 0)
        with self.assertRaisesRegex(binary.BinaryColdIntentError, "size_bytes"):
            binary.decode_binary_intent(forged)

    def test_capture_size_upper_boundary_matches_python(self):
        value = copy.deepcopy(intent_fixture())
        value["cold_capture_binding"]["size_bytes"] = 1 << 30
        data = binary.encode_binary_intent(crypto.canonical_json_bytes(value))
        self.assertEqual(self.check(data).returncode, 0)
        self.assertEqual(
            binary.decode_binary_intent(data)["intent"]["cold_capture_binding"][
                "size_bytes"
            ],
            1 << 30,
        )

    def test_equivalent_whole_second_utc_spellings_still_match_core(self):
        for spelling in (
            "2026-12-02T09:00:00Z",
            "2026-12-02T10:00:00+01:00",
            "2026-12-02T10:00:00+01:00:00",
            "2026-12-02 09:00:00.000000+00:00",
            "2026-12-02T09:00:00+0000",
        ):
            with self.subTest(spelling=spelling):
                value = copy.deepcopy(intent_fixture())
                value["validity"]["not_before_utc"] = spelling
                data = binary.encode_binary_intent(crypto.canonical_json_bytes(value))
                self.assertEqual(self.check(data).returncode, 0)
                self.assertEqual(
                    binary.decode_binary_intent(data)["intent"]["validity"][
                        "not_before_utc"
                    ],
                    spelling,
                )

    def test_fractional_creation_capture_chronology_matches_all_five_kinds(self):
        cases = (
            (
                "same-second-valid",
                "2026-12-02T10:00:00.500000+01:00",
                "2026-12-02 08:59:00,499999Z",
                True,
            ),
            (
                "same-second-future",
                "2026-12-02T09:00:00.500000+00:00",
                "2026-12-02T09:00:00.500001+00:00",
                False,
            ),
            (
                "exact-age",
                "2026-12-02T09:00:00.500000+00:00",
                "2026-12-02T08:55:00.500000+00:00",
                True,
            ),
            (
                "one-micro-stale",
                "2026-12-02T09:00:00.500000+00:00",
                "2026-12-02T08:55:00.499999+00:00",
                False,
            ),
            (
                "one-micro-under",
                "2026-12-02T09:00:00.500000+00:00",
                "2026-12-02T08:55:00.500001+00:00",
                True,
            ),
            (
                "truncated-fraction",
                "2026-12-02T09:00:00.123456789+0000",
                "2026-12-02T08:59:00,1234567+00:00",
                True,
            ),
        )
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            original = self.artifact(factory())
            for label, created, captured, expected in cases:
                with self.subTest(kind=factory.__name__, case=label):
                    value = copy.deepcopy(intent_fixture(factory()))
                    value["created_utc"] = created
                    value["target"]["state"]["captured_utc"] = captured
                    data = self.forge_with_matching_source_hash(value, original)
                    checked = self.check(data)
                    self.assertEqual(checked.returncode == 0, expected)
                    if expected:
                        self.assertEqual(
                            binary.encode_binary_intent(
                                crypto.canonical_json_bytes(value)
                            ),
                            data,
                        )
                        self.assertFalse(
                            binary.decode_binary_intent(data)["execution_authorized"]
                        )
                    else:
                        with self.assertRaises(binary.BinaryColdIntentError):
                            binary.decode_binary_intent(data)

    def test_fraction_requires_explicit_seconds_across_all_five_kinds(self):
        fields = (
            (
                ("created_utc",),
                ("2026-12-02T09+00:00", "2026-12-02T09:00+00:00"),
                (
                    "2026-12-02T09.5+00:00",
                    "2026-12-02T09:00.5+00:00",
                    "2026-12-02 09.5+00:00",
                    "2026-12-02T09:00,5+00:00",
                ),
            ),
            (
                ("target", "state", "captured_utc"),
                ("2026-12-02T08:59+00:00", "2026-12-02T08:59:00+00:00"),
                (
                    "2026-12-02T08.5+00:00",
                    "2026-12-02T08:59.5+00:00",
                    "2026-12-02 08.5+00:00",
                    "2026-12-02T08:59,5+00:00",
                ),
            ),
        )
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            original = self.artifact(factory())
            for path, accepted, rejected in fields:
                for spelling in accepted + rejected:
                    with self.subTest(
                        kind=factory.__name__, path=path, spelling=spelling
                    ):
                        value = copy.deepcopy(intent_fixture(factory()))
                        node = value
                        for key in path[:-1]:
                            node = node[key]
                        node[path[-1]] = spelling
                        data = self.forge_with_matching_source_hash(value, original)
                        expected = spelling in accepted
                        self.assertEqual(self.check(data).returncode == 0, expected)
                        if expected:
                            self.assertEqual(
                                binary.encode_binary_intent(
                                    crypto.canonical_json_bytes(value)
                                ),
                                data,
                            )
                            binary.decode_binary_intent(data)
                        else:
                            with self.assertRaises(binary.BinaryColdIntentError):
                                binary.decode_binary_intent(data)

    def test_held_identity_fields_are_individually_core_bound(self):
        replacements = {
            "domain_bdf": "0000:02:00.0",
            "revision": "0xa2",
            "vendor": "0x10df",
            "subsystem_vendor": "0x10df",
            "subsystem_device": "0x1586",
            "pci_class": "0x030201",
        }
        original = self.artifact()
        for key, replacement in replacements.items():
            with self.subTest(key=key):
                value = copy.deepcopy(intent_fixture())
                value["runtime_requirements"]["expected_held_pci"][key] = replacement
                forged = self.forge_with_matching_source_hash(value, original)
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_typed_image_replay_rejects_rehashed_intent_changes(self):
        cases = (
            (
                ff_plan,
                lambda value: value["transaction"]["intents"][0].update(data=0x1235),
            ),
            (
                fpf_plan,
                lambda value: value["transaction"]["actions"][0].update(
                    action="assert-adjacent"
                ),
            ),
            (
                iff_prefix_plan,
                lambda value: value["transaction"]["intents"][0].update(
                    value="0x88888889"
                ),
            ),
            (
                iff_retarget_plan,
                lambda value: value["transaction"]["intents"][0].update(
                    policy_id="unknown-policy"
                ),
            ),
            (
                iff_empty_plan,
                lambda value: value["transaction"]["intents"][0].update(
                    target_id="FEAT_OVR_SM_SPD_1"
                ),
            ),
        )
        for factory, mutate in cases:
            with self.subTest(factory=factory.__name__):
                value = copy.deepcopy(intent_fixture(factory()))
                mutate(value)
                forged = self.forge_with_matching_source_hash(
                    value, self.artifact(factory())
                )
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaisesRegex(
                    binary.BinaryColdIntentError, "typed cold intent replay"
                ):
                    binary.decode_binary_intent(forged)

    def test_rehashed_typed_result_digest_is_checked_for_all_five_kinds(self):
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            with self.subTest(factory=factory.__name__):
                value = copy.deepcopy(intent_fixture(factory()))
                value["proofs"]["transaction_result_sha256"] = "c" * 64
                forged = self.forge_with_matching_source_hash(
                    value, self.artifact(factory())
                )
                checked = self.check(forged)
                self.assertNotEqual(checked.returncode, 0)
                with self.assertRaisesRegex(
                    binary.BinaryColdIntentError, "typed cold intent replay"
                ):
                    binary.decode_binary_intent(forged)

    def test_rehashed_outer_proof_formats_match_python_rejection(self):
        # A storage-result digest match cannot excuse malformed independent
        # policy/semantic proof digests in the surrounding signed document.
        for field in ("storage_policy_sha256", "semantic_validator_sha256"):
            for invalid in ("", "z" * 64, "A" * 64):
                with self.subTest(field=field, invalid=invalid):
                    value = copy.deepcopy(intent_fixture(ff_plan()))
                    value["proofs"][field] = invalid
                    forged = self.forge_with_matching_source_hash(
                        value, self.artifact(ff_plan())
                    )
                    self.assertNotEqual(self.check(forged).returncode, 0)
                    with self.assertRaises(binary.BinaryColdIntentError):
                        binary.decode_binary_intent(forged)

    def test_rehashed_outer_time_range_helper_and_identity_gates(self):
        cases = (
            (("created_utc",), ""),
            (("created_utc",), "not-a-time"),
            (("created_utc",), "2026-12-03T09:00:00+00:00"),
            (("target", "state", "captured_utc"), "not-a-time"),
            (("target", "state", "captured_utc"), "2026-12-02T09:01:00+00:00"),
            (("validity", "max_live_capture_age_seconds"), 0),
            (("validity", "max_live_capture_age_seconds"), 3601),
            (("runtime_requirements", "max_held_capture_age_seconds"), 0),
            (("runtime_requirements", "max_held_capture_age_seconds"), 301),
            (("target", "helper", "abi"), 0),
            (("expected_post_state", "expected_identity", "device"), "wrong"),
        )
        for path, replacement in cases:
            with self.subTest(path=path, replacement=replacement):
                value = copy.deepcopy(intent_fixture(ff_plan()))
                item = value
                for part in path[:-1]:
                    item = item[part]
                item[path[-1]] = replacement
                forged = self.forge_with_matching_source_hash(
                    value, self.artifact(ff_plan())
                )
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_rehashed_nondefault_valid_created_timestamp_is_not_overrestricted(self):
        value = copy.deepcopy(intent_fixture(ff_plan()))
        value["created_utc"] = "2026-12-02T09:02:00+00:00"
        forged = self.forge_with_matching_source_hash(value, self.artifact(ff_plan()))
        checked = self.check(forged)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertIn("storage-result-digest=1", checked.stdout)
        self.assertEqual(binary.decode_binary_intent(forged)["transaction_kind"],
                         "ff-append")

    def test_rehashed_outer_required_keys_match_python_rejection(self):
        paths = (
            ("target", "helper"),
            ("target", "card"),
            ("target", "expected_post_identity"),
            ("target", "helper", "abi"),
            ("target", "card", "board_id"),
            ("authorization_policy", "required_roles"),
            ("authorization_policy", "approvals_required"),
            ("authorization_policy", "require_distinct_keys"),
            ("authorization_policy", "owner_ack_required"),
            ("glitch_constraints", "parameter_bounds"),
            ("programming_binding", "controller_firmware_sha256"),
            ("runtime_requirements", "controller_idle"),
            ("runtime_requirements", "source_low"),
            ("runtime_requirements", "same_boot"),
            ("runtime_requirements", "same_power_cycle"),
        )
        for path in paths:
            with self.subTest(path=path):
                value = copy.deepcopy(intent_fixture(ff_plan()))
                item = value
                for part in path[:-1]:
                    item = item[part]
                del item[path[-1]]
                forged = self.forge_with_matching_source_hash(
                    value, self.artifact(ff_plan())
                )
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_rehashed_outer_policy_values_match_python_rejection(self):
        cases = (
            (("authorization_policy", "approvals_required"), 1),
            (("authorization_policy", "require_distinct_keys"), False),
            (("authorization_policy", "owner_ack_required"), False),
            (("authorization_policy", "required_roles"),
             ["independent-reviewer", "author"]),
            (("runtime_requirements", "controller_idle"), False),
            (("runtime_requirements", "source_low"), False),
            (("glitch_constraints", "campaign_id"), "different-campaign"),
            (("glitch_constraints", "firmware_sha256"), ""),
            (("programming_binding", "controller_firmware_sha256"), ""),
            (("cold_capture_binding", "role"), "held-capture"),
            (("campaign", "prior_cold_receipt_sha256"), "a" * 64),
        )
        for path, replacement in cases:
            with self.subTest(path=path, replacement=replacement):
                value = copy.deepcopy(intent_fixture(ff_plan()))
                item = value
                for part in path[:-1]:
                    item = item[part]
                item[path[-1]] = replacement
                forged = self.forge_with_matching_source_hash(
                    value, self.artifact(ff_plan())
                )
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_rehashed_toolchain_and_glitch_value_rules_match_python(self):
        cases = (
            (("toolchain", 0, "role"), ""),
            (("toolchain", 0, "role"), "not-a-required-role"),
            (("toolchain", 1, "role"), "adapter-firmware"),
            (("toolchain", 0, "name"), ""),
            (("toolchain", 0, "version"), ""),
            (("toolchain", 0, "sha256"), ""),
            (("toolchain", 0, "size_bytes"), 0),
            (("toolchain", 0, "abi"), ""),
            (("toolchain", 0, "build_id"), ""),
            (("glitch_constraints", "parameter_bounds", 0, "name"), ""),
            (("glitch_constraints", "parameter_bounds", 0, "name"), "Bad"),
            (("glitch_constraints", "parameter_bounds", 0, "unit"), "volts"),
            (("glitch_constraints", "parameter_bounds", 0, "step"), 0),
            (("glitch_constraints", "parameter_bounds", 0, "maximum"), 89),
            (("glitch_constraints", "parameter_bounds", 0, "step"), 7),
            (("target", "physical_path"), ""),
            (("target", "helper", "build_id"), ""),
            (("target", "card", "vbios_sha256"), ""),
            (("intent", "backend_id"), ""),
            (("cold_context", "boot_id"), ""),
        )
        for path, replacement in cases:
            with self.subTest(path=path, replacement=replacement):
                value = copy.deepcopy(intent_fixture(ff_plan()))
                item = value
                for part in path[:-1]:
                    item = item[part]
                item[path[-1]] = replacement
                forged = self.forge_with_matching_source_hash(
                    value, self.artifact(ff_plan())
                )
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_rehashed_outer_lists_and_masked_conditions_match_python(self):
        invalid_condition = {
            "address": "0x00820224",
            "expected": "0x00000000",
            "mask": "0x00000001",
        }
        cases = (
            ("allowed_identity_changes", ["device", "device"]),
            ("allowed_identity_changes", [""]),
            ("allowed_identity_changes", [None]),
            ("masked_runtime_conditions", [None]),
            ("masked_runtime_conditions", [""]),
            ("masked_runtime_conditions", [{**invalid_condition,
                                              "mask": "0x00000000"}]),
            ("masked_runtime_conditions", [{**invalid_condition,
                                              "address": "0x00820225"}]),
            ("masked_runtime_conditions", [invalid_condition,
                                              invalid_condition]),
        )
        for field, replacement in cases:
            with self.subTest(field=field, replacement=replacement):
                value = copy.deepcopy(intent_fixture(ff_plan()))
                if field == "allowed_identity_changes":
                    value["target"][field] = replacement
                else:
                    value["expected_post_state"][field] = replacement
                forged = self.forge_with_matching_source_hash(
                    value, self.artifact(ff_plan())
                )
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

        valid = copy.deepcopy(intent_fixture(ff_plan()))
        valid["expected_post_state"]["masked_runtime_conditions"] = [
            invalid_condition
        ]
        forged = self.forge_with_matching_source_hash(valid, self.artifact(ff_plan()))
        self.assertEqual(self.check(forged).returncode, 0)
        self.assertEqual(binary.decode_binary_intent(forged)["transaction_kind"],
                         "ff-append")

    def test_rehashed_proof_and_post_review_gates_cannot_be_weakened(self):
        for path in (
            ("proofs", "complete_image_replay"),
            ("proofs", "cross_plane_isolation"),
            ("expected_post_state", "functional_validation_pending"),
            ("expected_post_state", "cold_rebase_required"),
        ):
            with self.subTest(path=path):
                value = copy.deepcopy(intent_fixture())
                value[path[0]][path[1]] = False
                forged = self.forge_with_matching_source_hash(value, self.artifact())
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaises(binary.BinaryColdIntentError):
                    binary.decode_binary_intent(forged)

    def test_typed_boundaries_and_adjacent_rchk_reject_rehashed_forgeries(self):
        cases = (
            (
                ff_plan,
                lambda value: value["transaction"]["reserve_policy"].update(
                    boot_buffer_rows=512
                ),
            ),
            (
                ff_plan,
                lambda value: value["transaction"]["descriptor"].update(iff_start=511),
            ),
            (
                fpf_plan,
                lambda value: value["transaction"]["rchk_columns"].pop(),
            ),
            (
                iff_prefix_plan,
                lambda value: value["transaction"]["reserve_policy"].update(
                    ff_future_rows=512
                ),
            ),
            (
                iff_prefix_plan,
                lambda value: value["transaction"]["descriptor"].update(
                    suffix_sha256="c" * 64
                ),
            ),
            (
                iff_empty_plan,
                lambda value: value["transaction"]["reserve_policy"].update(
                    recovery_rows=512
                ),
            ),
            (
                iff_retarget_plan,
                lambda value: value["transaction"]["descriptor"].update(live_last=488),
            ),
        )
        for factory, mutate in cases:
            with self.subTest(factory=factory.__name__, mutate=repr(mutate)):
                value = copy.deepcopy(intent_fixture(factory()))
                mutate(value)
                forged = self.forge_with_matching_source_hash(
                    value, self.artifact(factory())
                )
                self.assertNotEqual(self.check(forged).returncode, 0)
                with self.assertRaisesRegex(
                    binary.BinaryColdIntentError, "typed cold intent replay"
                ):
                    binary.decode_binary_intent(forged)

    def test_python_ensure_ascii_json_escape_parity(self):
        for serial in (
            "serial\x7fdel",
            "serial-é-😀",
            'serial-"-\\-\n-\t-\b-\f-\r-\x1f',
        ):
            with self.subTest(serial=repr(serial)):
                value = copy.deepcopy(intent_fixture())
                value["target"]["card"]["serial"] = serial
                data = binary.encode_binary_intent(crypto.canonical_json_bytes(value))
                result = self.check(data)
                self.assertEqual(result.returncode, 0, result.stderr)

        rng = random.Random(170)
        alphabet = (
            "A",
            "0",
            "-",
            "/",
            "\\",
            '"',
            "\n",
            "\t",
            "\x1f",
            "\x7f",
            "\x80",
            "é",
            "\u2028",
            "\uffff",
            "😀",
            "\U0010ffff",
        )
        for index in range(32):
            with self.subTest(random_case=index):
                serial = "S" + "".join(rng.choice(alphabet) for _ in range(14))
                value = copy.deepcopy(intent_fixture())
                value["target"]["card"]["serial"] = serial
                data = binary.encode_binary_intent(crypto.canonical_json_bytes(value))
                result = self.check(data)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_truncation_and_oversize_are_rejected(self):
        data = self.artifact()
        for changed in (
            data[:-1],
            data + b"\x00",
            b"",
            b"\x00" * (binary.MAX_BYTES + 1),
        ):
            with self.subTest(size=len(changed)):
                self.assertNotEqual(self.check(changed).returncode, 0)


if __name__ == "__main__":
    unittest.main()
