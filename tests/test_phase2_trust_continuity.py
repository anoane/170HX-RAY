# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Caller-retained keyset facts detect equal-epoch replacement and bad links."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import xray_crypto as crypto
import xray_native_plan_v2 as native_v2
from tests.test_native_plan_auth import (
    NOW,
    key_material,
    signed_approval,
    trust_documents,
    valid_plan,
)
from tests.test_native_plan_v2 import ff_plan

ROOT = Path(__file__).resolve().parents[1]


class RetainedKeysetContinuityTests(unittest.TestCase):
    def setUp(self):
        self.author_private, self.author = key_material("alice", ("author",))
        self.reviewer_private, self.reviewer = key_material(
            "bob", ("independent-reviewer",)
        )
        self.root_bytes, self.keyset_bytes = trust_documents(
            [self.author, self.reviewer]
        )
        self.retained_digest = crypto.sha256_hex(self.keyset_bytes)

    def candidate(self, *, epoch=3, backlink=None, change=False, domain=None):
        keyset = crypto.load_canonical_json(self.keyset_bytes)
        keyset["epoch"] = epoch
        keyset["previous_keyset_sha256"] = backlink
        if domain is not None:
            keyset["trust_domain"] = domain
        if change:
            keyset["expires_utc"] = "2027-12-02T00:00:00+00:00"
        keyset_bytes = crypto.canonical_json_bytes(keyset)
        root = crypto.load_canonical_json(self.root_bytes)
        root["trusted_keyset_sha256"] = crypto.sha256_hex(keyset_bytes)
        root["trust_domain"] = keyset["trust_domain"]
        root_bytes = crypto.canonical_json_bytes(root)
        return root_bytes, keyset_bytes, crypto.sha256_hex(root_bytes)

    def status(self, root, keyset, pin, **kwargs):
        return crypto.trust_status(root, keyset, pin, now=NOW, **kwargs)

    def test_equal_epoch_replacement_requires_exact_retained_digest(self):
        root, keyset, pin = self.candidate(change=True)
        self.assertEqual(
            self.status(root, keyset, pin, minimum_seen_epoch=3)["status"], "PASS"
        )
        checked = self.status(
            root,
            keyset,
            pin,
            retained_epoch=3,
            retained_keyset_sha256=self.retained_digest,
            retained_trust_domain="xray-test",
        )
        self.assertEqual(checked["status"], "FAIL")
        self.assertIn("same-epoch", " ".join(checked["errors"]))
        self.assertTrue(checked["retained_keyset_continuity_checked"])

    def test_replay_and_one_step_backlink_pass_and_skip_refuses(self):
        replay = self.status(
            self.root_bytes,
            self.keyset_bytes,
            crypto.sha256_hex(self.root_bytes),
            retained_epoch=3,
            retained_keyset_sha256=self.retained_digest,
            retained_trust_domain="xray-test",
        )
        self.assertEqual(replay["status"], "PASS")
        next_root, next_keyset, next_pin = self.candidate(
            epoch=4, backlink=self.retained_digest
        )
        self.assertEqual(
            self.status(
                next_root,
                next_keyset,
                next_pin,
                retained_epoch=3,
                retained_keyset_sha256=self.retained_digest,
                retained_trust_domain="xray-test",
            )["status"],
            "PASS",
        )
        for epoch, backlink in ((4, "0" * 64), (5, self.retained_digest)):
            root, keyset, pin = self.candidate(epoch=epoch, backlink=backlink)
            self.assertEqual(
                self.status(
                    root,
                    keyset,
                    pin,
                    retained_epoch=3,
                    retained_keyset_sha256=self.retained_digest,
                    retained_trust_domain="xray-test",
                )["status"],
                "FAIL",
            )

    def test_partial_retained_fact_fails_closed(self):
        pin = crypto.sha256_hex(self.root_bytes)
        for facts in (
            {"retained_epoch": 3},
            {"retained_keyset_sha256": self.retained_digest},
            {"retained_epoch": 3, "retained_keyset_sha256": self.retained_digest},
        ):
            result = self.status(self.root_bytes, self.keyset_bytes, pin, **facts)
            self.assertEqual(result["status"], "FAIL")
            self.assertIn("together", " ".join(result["errors"]))

    def test_domain_change_refuses_even_with_valid_hash_backlink(self):
        root, keyset, pin = self.candidate(
            epoch=4, backlink=self.retained_digest, domain="other-domain"
        )
        checked = self.status(
            root,
            keyset,
            pin,
            retained_epoch=3,
            retained_keyset_sha256=self.retained_digest,
            retained_trust_domain="xray-test",
        )
        self.assertEqual(checked["status"], "FAIL")
        self.assertIn("domain", " ".join(checked["errors"]))

    def test_out_of_range_epoch_is_rejected_before_host_parity(self):
        keyset = crypto.load_canonical_json(self.keyset_bytes)
        keyset["epoch"] = 1 << 64
        with self.assertRaisesRegex(crypto.NativePlanError, "epoch must be <="):
            crypto.validate_trust_keyset(keyset)
        root = crypto.load_canonical_json(self.root_bytes)
        root["minimum_keyset_epoch"] = 1 << 64
        with self.assertRaisesRegex(crypto.NativePlanError, "epoch must be <="):
            crypto.validate_trust_root(root)

    def test_cli_retained_facts_propagate_to_fail_closed_status(self):
        root, keyset, pin = self.candidate(change=True)
        with tempfile.TemporaryDirectory() as directory:
            root_path = Path(directory) / "root.json"
            keyset_path = Path(directory) / "keyset.json"
            root_path.write_bytes(root)
            keyset_path.write_bytes(keyset)
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "170hx_native_plan.py"),
                    "trust-status",
                    "--trust-root",
                    str(root_path),
                    "--trust-keyset",
                    str(keyset_path),
                    "--trusted-root-sha256",
                    pin,
                    "--retained-keyset-epoch",
                    "3",
                    "--retained-keyset-sha256",
                    self.retained_digest,
                    "--retained-trust-domain",
                    "xray-test",
                    "--now",
                    NOW.isoformat(),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 2)
        status = json.loads(result.stdout)
        self.assertEqual(status["status"], "FAIL")
        self.assertIn("same-epoch", " ".join(status["errors"]))

    def test_two_valid_approvals_do_not_override_continuity_failure(self):
        plan_bytes = crypto.canonical_json_bytes(valid_plan())
        approvals = [
            signed_approval(plan_bytes, self.author_private, self.author, "author"),
            signed_approval(
                plan_bytes,
                self.reviewer_private,
                self.reviewer,
                "independent-reviewer",
            ),
        ]
        root, keyset, pin = self.candidate(change=True)
        unchecked = crypto.verify_native_authorization(
            plan_bytes,
            approvals,
            root,
            keyset,
            pin,
            now=NOW,
            minimum_seen_epoch=3,
        )
        self.assertEqual(unchecked["verdicts"]["authorization"]["status"], "PASS")
        checked = crypto.verify_native_authorization(
            plan_bytes,
            approvals,
            root,
            keyset,
            pin,
            now=NOW,
            retained_epoch=3,
            retained_keyset_sha256=self.retained_digest,
            retained_trust_domain="xray-test",
        )
        self.assertEqual(
            checked["verdicts"]["cryptographic_validity"]["status"], "PASS"
        )
        self.assertEqual(checked["verdicts"]["independent_approval"]["status"], "PASS")
        self.assertEqual(checked["verdicts"]["authorization"]["status"], "FAIL")
        self.assertFalse(checked["execution_authorized"])

    def test_v2_two_valid_approvals_do_not_override_continuity_failure(self):
        plan_bytes = crypto.canonical_json_bytes(ff_plan())
        approvals = []
        for private, key, role in (
            (self.author_private, self.author, "author"),
            (self.reviewer_private, self.reviewer, "independent-reviewer"),
        ):
            statement = native_v2.make_approval_statement(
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
            approvals.append(
                crypto.canonical_json_bytes(
                    native_v2.assemble_detached_approval(
                        statement,
                        private.sign(native_v2.approval_signing_preimage(statement)),
                    )
                )
            )
        root, keyset, pin = self.candidate(change=True)
        checked = native_v2.verify_authorization(
            plan_bytes,
            approvals,
            root,
            keyset,
            pin,
            now=NOW,
            retained_epoch=3,
            retained_keyset_sha256=self.retained_digest,
            retained_trust_domain="xray-test",
        )
        self.assertEqual(
            checked["verdicts"]["cryptographic_validity"]["status"], "PASS"
        )
        self.assertEqual(checked["verdicts"]["independent_approval"]["status"], "PASS")
        self.assertEqual(checked["verdicts"]["policy_authorization"]["status"], "FAIL")
        self.assertFalse(checked["execution_authorized"])


if __name__ == "__main__":
    unittest.main()
