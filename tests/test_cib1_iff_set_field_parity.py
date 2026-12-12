# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Full-envelope Python/C refusal for active, unmapped IFF SET_FIELD records."""

import hashlib
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import xray_cold_intent_binary_core as core
import xray_cold_intent_binary_v1 as binary
import xray_crypto as crypto
import xray_native_plan_v2 as native
import xray_storage_planes as storage
from tests.test_cold_intent_v3 import intent_fixture
from tests.test_native_plan_v2 import iff_prefix_plan, plane

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"


def _forged_set_field(command):
    """Rebuild images, typed-result proof and every enclosing hash."""
    source = iff_prefix_plan()
    baseline = binary.encode_binary_intent(
        crypto.canonical_json_bytes(intent_fixture(source))
    )
    original_pre = [int(word, 16) for word in source["planes"]["main"]["pre_words"]]
    original_descriptor = storage.IFFDescriptor(
        222,
        511,
        488,
        489,
        storage.words_sha256(original_pre),
        storage.words_sha256(original_pre[488:]),
        "unit-test exact complete image",
        live_start=488,
        live_last=489,
    )
    result = storage.plan_iff_prefix(
        original_pre,
        original_descriptor,
        [
            storage.IFFWriteDwordIntent("FEAT_OVR_SM_SPD", 0x88888888, "ss0"),
            storage.IFFWriteDwordIntent("FEAT_OVR_SM_SPD_1", 8, "ss1"),
        ],
        storage.IFFReservePolicy(2, 2, 1),
    )
    assert result["evidence_stages"]["plannable"]
    pre = original_pre[:]
    post = [int(word, 16) for word in source["planes"]["main"]["post_words"]]
    pre[488:490] = [command, 0]
    post[488:490] = [command, 0]
    source["planes"]["main"] = plane(pre, post, main=True)
    pre_digest = storage.words_sha256(pre)
    post_digest = storage.words_sha256(post)
    suffix_digest = storage.words_sha256(pre[488:])
    source["transaction"]["descriptor"].update(
        active_last=488,
        live_last=488,
        image_sha256=pre_digest,
        suffix_sha256=suffix_digest,
    )
    source["target"]["state"].update(
        main_sha256=pre_digest,
        main_idv2=crypto.state_id_v2(pre),
    )
    source["expected_post_state"].update(
        main_sha256=post_digest,
        main_idv2=crypto.state_id_v2(post),
    )
    details = result["details"]
    details["base_sha256"] = pre_digest
    details["post_sha256"] = post_digest
    details["descriptor"].update(
        active_last=488,
        live_last=488,
        image_sha256=pre_digest,
        suffix_sha256=suffix_digest,
    )
    details["original_suffix_sha256"] = suffix_digest
    details["post_decoded_records"] = storage._decode_iff_stream(post[484:489], 484)
    details["post_physical_decoded_records"] = storage._decode_iff_stream(
        post[484:512], 484
    )
    source["proofs"]["transaction_result_sha256"] = native.typed_result_sha256(result)
    value = intent_fixture(source)
    document = crypto.canonical_json_bytes(value)
    fixed = bytearray(
        baseline[binary.HEADER.size : binary.HEADER.size + core.TOTAL_BYTES]
    )
    fixed[48:80] = hashlib.sha256(document).digest()
    for offset, words in ((160, pre), (192, post)):
        fixed[offset : offset + 32] = bytes.fromhex(storage.words_sha256(words))
    for offset, words in ((288, pre), (320, post)):
        fixed[offset : offset + 32] = bytes.fromhex(crypto.state_id_v2(words))
    fixed[448 : 448 + 2048] = struct.pack("<512I", *pre)
    fixed[448 + 2048 : 448 + 4096] = struct.pack("<512I", *post)
    fixed[16:48] = hashlib.sha256(fixed[48:]).digest()
    record = binary._encode_value(value, 0, [0])
    payload = bytes(fixed) + record
    header = binary.HEADER.pack(
        binary.MAGIC,
        binary.VERSION,
        0,
        binary.HEADER.size + len(payload),
        len(fixed),
        len(record),
        hashlib.sha256(payload).digest(),
    )
    return baseline, header + payload


class Cib1IffSetFieldParityTests(unittest.TestCase):
    temporary: "tempfile.TemporaryDirectory[str]"
    checker: Path

    @classmethod
    def setUpClass(cls):
        if shutil.which("cc") is None or shutil.which("pkg-config") is None:
            raise unittest.SkipTest("C compiler or OpenSSL pkg-config unavailable")
        flags = subprocess.run(
            ["pkg-config", "--cflags", "--libs", "openssl"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        cls.temporary = tempfile.TemporaryDirectory()
        cls.checker = Path(cls.temporary.name) / "cib1-set-field"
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

    def _c_accepts(self, artifact):
        path = Path(self.temporary.name) / "candidate.xraycib1"
        path.write_bytes(artifact)
        checked = subprocess.run(
            [str(self.checker), str(path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertIn(checked.returncode, (0, 1), checked.stderr)
        if checked.returncode == 0:
            self.assertIn("storage-result-digest=1", checked.stdout)
        return checked.returncode == 0

    def test_rehashed_set_field_escapes_are_refused_with_valid_control(self):
        for label, command in (
            ("zero-width", 0x3E),
            ("crosses-dword", 0x3E | (4 << 6) | (31 << 13)),
            ("valid-structure-unmapped-effect", 0xBE),
        ):
            with self.subTest(case=label):
                baseline, forged = _forged_set_field(command)
                self.assertTrue(self._c_accepts(baseline))
                self.assertFalse(self._c_accepts(forged))
                with self.assertRaisesRegex(
                    binary.BinaryColdIntentError, "typed cold intent replay failed"
                ):
                    binary.decode_binary_intent(forged)


if __name__ == "__main__":
    unittest.main()
