#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Independent synthetic adversarial checks for the native binary reader.

These builders follow the public frame grammar. They are deliberately not
presented as correction-author artifact fixtures or hardware evidence.
"""

import hashlib
import struct
import unittest
from unittest import mock

import xray_ga100_artifacts as artifact


def frame(tag, payload):
    return (
        struct.pack("<4sI32s", tag, len(payload), hashlib.sha256(payload).digest())
        + payload
    )


def sections(items):
    return b"".join(frame(tag, payload) for tag, payload in items)


REGISTERS = b"".join(
    struct.pack("<II", address, 0)
    for address in sorted(artifact.GA100DMP_REGISTER_ADDRESSES)
)


def pci_config_image():
    value = bytearray(256)
    struct.pack_into("<HH", value, 0, 0x10DE, 0x20C2)
    value[8:12] = bytes((0xA1, 0x00, 0x02, 0x03))
    struct.pack_into("<HH", value, 0x2C, 0x10DE, 0x145F)
    return bytes(value)


def dump_card(bdf, row_zero, second_pass_row_zero=None):
    rows = [0] * artifact.MAIN_ROWS
    rows[0] = row_zero
    image = struct.pack("<512I", *rows)
    second_rows = list(rows)
    if second_pass_row_zero is not None:
        second_rows[0] = second_pass_row_zero
    second_image = struct.pack("<512I", *second_rows)
    return sections(
        (
            (b"BDF ", bdf.encode("ascii")),
            (b"TIME", b"2026-12-10T12:00:00Z"),
            (b"VEND", b"0x10de"),
            (b"DEVI", b"0x20c2"),
            (b"SVID", b"0x10de"),
            (b"SDID", b"0x145f"),
            (b"REVI", b"0xa1"),
            (b"CLAS", b"0x030200"),
            (b"RSRC", b"resource-map"),
            (b"DRVR", b"unbound"),
            (b"PCIC", pci_config_image()),
            (b"REGB", REGISTERS),
            (b"ROW0", image),
            (b"ROW1", second_image),
            (b"REGA", REGISTERS),
            (b"IDV2", artifact.state_id_v2(rows)),
        )
    )


def dump(*cards):
    metadata = sections(
        (
            (b"TIME", b"2026-12-10T12:00:00Z"),
            (b"BOOT", b"synthetic-boot"),
            (b"UUID", bytes(range(16))),
            (b"HASH", hashlib.sha256(b"synthetic-collector").digest()),
        )
    )
    payload = frame(b"META", metadata)
    payload += b"".join(frame(b"CARD", value) for value in cards)
    payload += frame(b"DONE", struct.pack("<II", len(cards), len(cards)))
    return struct.pack("<8sII", b"GA100DMP", 2, 0) + payload


def compound_plan(rchk, post_override=None):
    base = [0] * artifact.MAIN_ROWS
    image = list(base)
    steps = []
    for row, bit in ((2, 21), (3, 21), (6, 28), (7, 28), (48, 5), (49, 5)):
        delta = 1 << bit
        steps.append(struct.pack("<IIII", row, 0, delta, delta))
        image[row] = delta
    # This first FF-area row does not create an FPF RCHK obligation.
    steps.append(struct.pack("<IIII", 222, 0, 0x40, 0x40))
    image[222] = 0x40
    card = sections(
        (
            (b"IDV2", artifact.state_id_v2(base)),
            (b"BASE", struct.pack("<512I", *base)),
            (b"RCHK", b"".join(struct.pack("<I", column) for column in rchk)),
            (b"COND", struct.pack("<III", 0x820158, 0x55, 0xFF)),
            (b"STEP", b"".join(steps)),
            (
                b"POST",
                post_override
                if post_override is not None
                else artifact.state_id_v2(image),
            ),
        )
    )
    metadata = sections(
        (
            (b"UUID", bytes(range(16))),
            (b"TIME", b"2026-12-10T12:00:00Z"),
        )
    )
    payload = frame(b"META", metadata) + frame(b"CARD", card)
    # Signature is present but deliberately unverified. Parsing these bytes
    # must never turn them into an authorized or executable plan.
    return struct.pack("<8sII", b"GA100PLN", 2, len(payload)) + payload + bytes(64)


class NativeBinaryAdversarialTests(unittest.TestCase):
    def test_b0_snapshots_mutable_input_before_validation_and_reemit(self):
        source = bytearray(dump(dump_card("0000:01:00.0", 1)))
        original = bytes(source)
        real_parse = artifact.parse_artifact

        def mutate_caller_buffer(captured, **kwargs):
            self.assertIsInstance(captured, bytes)
            source[-1] ^= 1
            return real_parse(captured, **kwargs)

        with mock.patch.object(
            artifact, "parse_artifact", side_effect=mutate_caller_buffer
        ):
            emitted, report = artifact.reemit_unmodified_artifact(source)
        self.assertNotEqual(source, original)
        self.assertEqual(emitted, original)
        self.assertEqual(report["sha256"], hashlib.sha256(original).hexdigest())
        self.assertTrue(report["byte_identical"])

    def test_direct_parsers_accept_byteslike_but_refuse_other_inputs(self):
        value = dump(dump_card("0000:01:00.0", 1))
        self.assertEqual(
            artifact.parse_ga100dmp(memoryview(value))["sha256"],
            hashlib.sha256(value).hexdigest(),
        )
        with self.assertRaisesRegex(artifact.ArtifactError, "bytes-like"):
            artifact.parse_ga100dmp("GA100DMP")
        with self.assertRaisesRegex(artifact.ArtifactError, "bytes-like"):
            artifact.parse_ga100pln("GA100PLN")

    def test_dump_rejects_repeated_bdf_with_distinct_main_images(self):
        value = dump(
            dump_card("0000:01:00.0", 1),
            dump_card("0000:01:00.0", 2),
        )
        with self.assertRaisesRegex(artifact.ArtifactError, "BDF"):
            artifact.parse_ga100dmp(value)

    def test_dump_accepts_distinct_bdf_and_idv2_and_preserves_bytes(self):
        value = dump(
            dump_card("0000:01:00.0", 1),
            dump_card("0000:02:00.0", 2),
        )
        parsed = artifact.parse_ga100dmp(value)
        self.assertEqual(len(parsed["cards"]), 2)
        self.assertEqual(
            {card["bdf"] for card in parsed["cards"]}, {"0000:01:00.0", "0000:02:00.0"}
        )
        emitted, report = artifact.reemit_unmodified_artifact(value)
        self.assertEqual(emitted, value)
        self.assertEqual(report["roundtrip_level"], "B0")
        self.assertFalse(report["authority_created"])

    def test_equal_main_images_on_distinct_bdfs_do_not_become_card_identity(self):
        value = dump(
            dump_card("0000:01:00.0", 0),
            dump_card("0000:02:00.0", 0),
        )
        parsed = artifact.parse_ga100dmp(value)
        self.assertEqual(len(parsed["cards"]), 2)
        self.assertEqual(parsed["cards"][0]["idv2"], parsed["cards"][1]["idv2"])
        self.assertEqual(
            {card["bdf"] for card in parsed["cards"]},
            {"0000:01:00.0", "0000:02:00.0"},
        )

        plan = compound_plan(
            sorted(
                {
                    2 * 32 + 20,
                    2 * 32 + 21,
                    3 * 32 + 20,
                    3 * 32 + 21,
                    6 * 32 + 28,
                    6 * 32 + 29,
                    7 * 32 + 28,
                    7 * 32 + 29,
                    48 * 32 + 5,
                    49 * 32 + 5,
                }
            )
        )
        with self.assertRaisesRegex(artifact.ArtifactError, "exact DMP card selector"):
            artifact.bind_ga100dmp_to_ga100pln(value, plan)
        with self.assertRaisesRegex(artifact.ArtifactError, "matched 2 cards"):
            artifact.bind_ga100dmp_to_ga100pln(
                value, plan, dump_card=parsed["cards"][0]["idv2"]
            )
        bound = artifact.bind_ga100dmp_to_ga100pln(
            value, plan, dump_card="0000:01:00.0"
        )
        self.assertEqual(bound["dump_card"]["bdf"], "0000:01:00.0")
        self.assertFalse(bound["authority"]["authorized"])

    def test_dump_rejects_disagreeing_main_passes_with_valid_frame_hashes(self):
        value = dump(dump_card("0000:01:00.0", 1, second_pass_row_zero=2))
        with self.assertRaisesRegex(artifact.ArtifactError, "MAIN passes disagree"):
            artifact.parse_ga100dmp(value)

    def test_compound_rchk_requires_only_typed_adjacent_columns(self):
        direct = {
            (row * 32 + bit)
            for row, bit in ((2, 21), (3, 21), (6, 28), (7, 28), (48, 5), (49, 5))
        }
        adjacent = {
            (row * 32 + bit) for row, bit in ((2, 20), (3, 20), (6, 29), (7, 29))
        }
        complete = artifact.parse_ga100pln(compound_plan(sorted(direct | adjacent)))
        self.assertTrue(complete["verification"]["typed_adjacent_rchk_complete"])
        self.assertEqual(complete["cards"][0]["rchk"]["extra_protected_columns"], [])
        self.assertFalse(complete["authority"]["execution_eligible"])

        missing_one = artifact.parse_ga100pln(
            compound_plan(sorted((direct | adjacent) - {7 * 32 + 29}))
        )
        self.assertFalse(missing_one["verification"]["typed_adjacent_rchk_complete"])
        self.assertEqual(
            missing_one["cards"][0]["rchk"]["missing_typed_adjacent_columns"],
            [7 * 32 + 29],
        )

        # Row 48/49 bit 5 has no asserted neighboring-bit relationship.
        extra_neighbor = artifact.parse_ga100pln(
            compound_plan(sorted(direct | adjacent | {48 * 32 + 4}))
        )
        self.assertEqual(
            extra_neighbor["cards"][0]["rchk"]["extra_protected_columns"],
            [48 * 32 + 4],
        )

    def test_plan_rejects_valid_frames_with_wrong_post_identity(self):
        with self.assertRaisesRegex(artifact.ArtifactError, "POST"):
            artifact.parse_ga100pln(compound_plan([], post_override=bytes(32)))


if __name__ == "__main__":
    unittest.main()
