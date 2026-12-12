#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic, fully rehashed boundary cases for GA100 binary imports.

No test value is represented as a native producer artifact or hardware proof.
The independent builders keep malformed semantic cases past frame validation.
"""

import hashlib
import random
import struct
import unittest

import xray_ga100_artifacts as reader


def sha256(data):
    return hashlib.sha256(data).digest()


def frame(tag, payload):
    return struct.pack("<4sI32s", tag, len(payload), sha256(payload)) + payload


def sections(items):
    return b"".join(frame(tag, payload) for tag, payload in items)


def state_id(rows):
    return sha256(b"GA100-OTP-state-v2\0" + struct.pack("<512I", *rows))


REGISTER_IMAGE = b"".join(
    struct.pack("<II", address, 0)
    for address in sorted(reader.GA100DMP_REGISTER_ADDRESSES)
)


def pci_config_image():
    value = bytearray(256)
    struct.pack_into("<HH", value, 0, 0x10DE, 0x20C2)
    value[8:12] = bytes((0xA1, 0x00, 0x02, 0x03))
    struct.pack_into("<HH", value, 0x2C, 0x10DE, 0x145F)
    return bytes(value)


def dmp_card(bdf="0000:01:00.0", rows0=None, rows1=None, identity=None, edit=None):
    rows0 = [0] * 512 if rows0 is None else list(rows0)
    rows1 = list(rows0) if rows1 is None else list(rows1)
    packed0 = struct.pack("<512I", *rows0)
    packed1 = struct.pack("<512I", *rows1)
    entries = [
        (b"BDF ", bdf.encode("ascii")),
        (b"TIME", b"2026-12-10T12:00:00Z"),
        (b"VEND", b"0x10de"),
        (b"DEVI", b"0x20c2"),
        (b"SVID", b"0x10de"),
        (b"SDID", b"0x145f"),
        (b"REVI", b"0xa1"),
        (b"CLAS", b"0x030200"),
        (b"RSRC", b"synthetic-resource"),
        (b"DRVR", b"unbound"),
        (b"PCIC", pci_config_image()),
        (b"REGB", REGISTER_IMAGE),
        (b"ROW0", packed0),
        (b"ROW1", packed1),
        (b"REGA", REGISTER_IMAGE),
        (b"IDV2", state_id(rows0) if identity is None else identity),
    ]
    return sections(edit(entries) if edit else entries)


def dmp(cards=None):
    if cards is None:
        cards = [dmp_card()]
    meta = sections(
        (
            (b"TIME", b"2026-12-10T12:00:00Z"),
            (b"BOOT", b"synthetic-boot"),
            (b"UUID", bytes(range(16))),
            (b"HASH", sha256(b"synthetic-collector")),
        )
    )
    payload = frame(b"META", meta)
    payload += b"".join(frame(b"CARD", card) for card in cards)
    payload += frame(b"DONE", struct.pack("<II", len(cards), len(cards)))
    return struct.pack("<8sII", b"GA100DMP", 2, 0) + payload


def plan(
    steps=None,
    rchk=None,
    conditions=None,
    base=None,
    base_identity=None,
    post_identity=None,
    edit=None,
):
    base = [0] * 512 if base is None else list(base)
    if steps is None:
        steps = [(2, 0, 1 << 21, 1 << 21), (222, 0, 0x40, 0x40)]
    if rchk is None:
        rchk = [2 * 32 + 20, 2 * 32 + 21]
    if conditions is None:
        conditions = [(0x820158, 0x55, 0xFF)]
    image = list(base)
    for row, _before, _delta, after in steps:
        image[row] = after
    entries = [
        (b"IDV2", state_id(base) if base_identity is None else base_identity),
        (b"BASE", struct.pack("<512I", *base)),
        (b"RCHK", b"".join(struct.pack("<I", value) for value in rchk)),
        (b"COND", b"".join(struct.pack("<III", *item) for item in conditions)),
        (b"STEP", b"".join(struct.pack("<IIII", *item) for item in steps)),
        (b"POST", state_id(image) if post_identity is None else post_identity),
    ]
    card = sections(edit(entries) if edit else entries)
    meta = sections(
        (
            (b"UUID", bytes(range(16))),
            (b"TIME", b"2026-12-10T12:00:00Z"),
        )
    )
    payload = frame(b"META", meta) + frame(b"CARD", card)
    return struct.pack("<8sII", b"GA100PLN", 2, len(payload)) + payload + bytes(64)


class BinaryBoundaryTests(unittest.TestCase):
    def test_dmp_distinct_four_byte_extension_tags_never_collide_in_summary(self):
        tags = (b"XTR ", b"XTR\t", b"BDF\t")
        keys = ("tag:58545220", "tag:58545209", "tag:42444609")
        for size in (1, 64):
            with self.subTest(payload_size=size):
                value = dmp(
                    [
                        dmp_card(
                            edit=lambda entries: (
                                entries
                                + [
                                    (tag, bytes([65 + index]) * size)
                                    for index, tag in enumerate(tags)
                                ]
                            )
                        )
                    ]
                )
                parsed = reader.parse_ga100dmp(value)
                card = parsed["cards"][0]
                self.assertEqual(card["metadata"]["BDF"], "0000:01:00.0")
                self.assertEqual(
                    card["unknown_section_tag_hex"], [tag.hex() for tag in tags]
                )
                self.assertEqual(set(keys) & set(card["metadata"]), set(keys))
                for index, key in enumerate(keys):
                    item = card["metadata"][key]
                    self.assertEqual(
                        item["sha256"], sha256(bytes([65 + index]) * size).hex()
                    )
                    self.assertEqual(
                        item["hex"],
                        (bytes([65 + index]) * size).hex() if size <= 32 else None,
                    )
                omitted = parsed["summary_projection"]["omitted_original_payloads"]
                self.assertEqual(
                    [(item["section"], item["tag_hex"]) for item in omitted],
                    [("CARD[0].PCIC", b"PCIC".hex())]
                    + (
                        [("CARD[0]." + key, tag.hex()) for key, tag in zip(keys, tags)]
                        if size > 32
                        else []
                    ),
                )
                emitted, report = reader.reemit_unmodified_artifact(value)
                self.assertEqual(emitted, value)
                self.assertTrue(report["byte_identical"])

    def test_dmp_refuses_impossible_pci_slot_even_with_valid_frame_hashes(self):
        self.assertEqual(
            reader.parse_ga100dmp(dmp([dmp_card(bdf="0000:01:1f.7")]))["cards"][0][
                "bdf"
            ],
            "0000:01:1f.7",
        )
        for bdf in ("0000:01:20.0", "0000:01:ff.0"):
            with self.subTest(bdf=bdf):
                with self.assertRaisesRegex(
                    reader.ArtifactError, "BDF is not canonical"
                ):
                    reader.parse_ga100dmp(dmp([dmp_card(bdf=bdf)]))

    def test_dmp_missing_and_duplicate_required_section_fail_after_rehash(self):
        def missing(entries):
            return [(tag, value) for tag, value in entries if tag != b"ROW1"]

        def duplicate(entries):
            return entries + [(b"REGA", REGISTER_IMAGE)]

        with self.assertRaisesRegex(reader.ArtifactError, "missing required section"):
            reader.parse_ga100dmp(dmp([dmp_card(edit=missing)]))
        with self.assertRaisesRegex(reader.ArtifactError, "duplicate section"):
            reader.parse_ga100dmp(dmp([dmp_card(edit=duplicate)]))

    def test_plan_missing_duplicate_and_unknown_sections_fail_after_rehash(self):
        def missing(entries):
            return [(tag, value) for tag, value in entries if tag != b"COND"]

        def duplicate(entries):
            return entries + [(b"POST", entries[-1][1])]

        def unknown(entries):
            return entries + [(b"XTRA", b"opaque")]

        for edit in (missing, duplicate, unknown):
            with self.subTest(edit=edit.__name__):
                with self.assertRaises(reader.ArtifactError):
                    reader.parse_ga100pln(plan(edit=edit))

    def test_valid_frames_do_not_hide_dmp_image_or_digest_disagreement(self):
        rows0 = [0] * 512
        rows1 = list(rows0)
        rows1[511] = 1
        with self.assertRaisesRegex(reader.ArtifactError, "MAIN passes disagree"):
            reader.parse_ga100dmp(dmp([dmp_card(rows0=rows0, rows1=rows1)]))
        with self.assertRaisesRegex(reader.ArtifactError, "IDV2 does not match"):
            reader.parse_ga100dmp(dmp([dmp_card(identity=state_id(rows1))]))

    def test_valid_frames_do_not_hide_plan_base_post_or_step_mismatch(self):
        with self.assertRaisesRegex(reader.ArtifactError, "BASE does not hash"):
            reader.parse_ga100pln(plan(base_identity=bytes(32)))
        with self.assertRaisesRegex(reader.ArtifactError, "POST"):
            reader.parse_ga100pln(plan(post_identity=bytes(32)))
        with self.assertRaisesRegex(reader.ArtifactError, "before mismatch"):
            reader.parse_ga100pln(plan(steps=[(222, 1, 0x40, 0x41)]))

    def test_cond_overlap_is_masked_and_conflict_is_rejected(self):
        consistent = [
            (0x820158, 0xAB55, 0xFF),
            (0x820158, 0x1255, 0xFF),
            (0x820158, 0xAB55, 0xFF),
            (0x820158, 0x1200, 0xFF00),
        ]
        parsed = reader.parse_ga100pln(plan(conditions=consistent))
        card = parsed["cards"][0]
        self.assertEqual(card["condition_duplicate_count"], 1)
        self.assertEqual(card["conditions"][0]["expected_outside_mask"], "0x0000ab00")
        self.assertFalse(parsed["authority"]["authorized"])

        conflict = [(0x820158, 0x55, 0xFF), (0x820158, 0x54, 0x03)]
        with self.assertRaisesRegex(reader.ArtifactError, "COND entries conflict"):
            reader.parse_ga100pln(plan(conditions=conflict))

    def test_cond_accumulation_matches_independent_pairwise_model(self):
        rng = random.Random(0xC0DE)
        seen_conflict = False
        seen_consistent = False
        for _ in range(250):
            conditions = [
                (
                    rng.choice((0x820158, 0x82015C)),
                    rng.getrandbits(16),
                    1 << rng.randrange(8),
                )
                for _ in range(rng.randrange(0, 20))
            ]
            pairwise_conflict = any(
                address == prior_address
                and ((expected ^ prior_expected) & mask & prior_mask) != 0
                for index, (address, expected, mask) in enumerate(conditions)
                for prior_address, prior_expected, prior_mask in conditions[:index]
            )
            payload = b"".join(struct.pack("<III", *item) for item in conditions)
            if pairwise_conflict:
                seen_conflict = True
                with self.assertRaisesRegex(
                    reader.ArtifactError, "COND entries conflict"
                ):
                    reader._condition_analysis(payload, 0)
            else:
                seen_consistent = True
                parsed, _ = reader._condition_analysis(payload, 0)
                self.assertEqual(len(parsed), len(conditions))
        self.assertTrue(seen_conflict)
        self.assertTrue(seen_consistent)

    def test_plan_replay_preserves_shifted_iff_area_without_fixed_endpoint(self):
        base = [0] * 512
        base[487] = 0x20
        value = plan(
            base=base,
            steps=[(500, 0, 0x100, 0x100), (511, 0, 1, 1)],
            rchk=[],
            conditions=[],
        )
        parsed = reader.parse_ga100pln(value)
        self.assertEqual(
            [step["row"] for step in parsed["cards"][0]["steps"]], [500, 511]
        )
        self.assertEqual(
            [step["plane"] for step in parsed["cards"][0]["steps"]],
            ["ff-or-iff", "ff-or-iff"],
        )
        self.assertTrue(parsed["verification"]["post_idv2"])
        self.assertFalse(parsed["authority"]["execution_eligible"])
        invalid_row = plan(
            steps=[(511, 0, 1, 1)],
            rchk=[],
            edit=lambda entries: [
                (tag, struct.pack("<IIII", 512, 0, 1, 1) if tag == b"STEP" else payload)
                for tag, payload in entries
            ],
        )
        with self.assertRaisesRegex(reader.ArtifactError, "out of range"):
            reader.parse_ga100pln(invalid_row)

    def test_unknown_direct_rchk_never_infers_generic_adjacent_column(self):
        row, bit = 10, 12
        steps = [(row, 0, 1 << bit, 1 << bit)]
        parsed = reader.parse_ga100pln(
            plan(steps=steps, rchk=[row * 32 + bit, row * 32 + bit + 1])
        )
        analysis = parsed["cards"][0]["rchk"]
        self.assertFalse(analysis["typed_complete"])
        self.assertEqual(
            analysis["unknown_direct_delta_coordinates"],
            [{"row": row, "bit": bit, "column": row * 32 + bit}],
        )
        self.assertEqual(analysis["extra_protected_columns"], [row * 32 + bit + 1])
        self.assertFalse(parsed["authority"]["execution_eligible"])

    def test_console_known_dp_opengl_vgx_rchk_adjacency_is_typed(self):
        # These relations are from the pinned console producer grammar. A
        # synthetic signed-plan envelope checks format recognition only.
        cases = (
            ("DP", 6, 27, 26), ("DP", 7, 27, 26),
            ("OpenGL", 6, 18, 19), ("OpenGL", 7, 18, 19),
            ("VGX", 22, 19, 20), ("VGX", 23, 19, 20),
        )
        for name, row, bit, adjacent in cases:
            with self.subTest(name=name, row=row):
                primary = row * 32 + bit
                neighbor = row * 32 + adjacent
                steps = [(row, 0, 1 << bit, 1 << bit)]
                parsed = reader.parse_ga100pln(
                    plan(steps=steps, rchk=[primary, neighbor], conditions=[])
                )
                analysis = parsed["cards"][0]["rchk"]
                self.assertTrue(analysis["typed_complete"])
                self.assertEqual(analysis["missing_typed_adjacent_columns"], [])
                self.assertEqual(analysis["extra_protected_columns"], [])
                self.assertIn(
                    "pico-ga100vfi-console ColumnField",
                    analysis["typed_delta_relations"][0]["typed_relation_source"],
                )
                self.assertFalse(parsed["authority"]["execution_eligible"])

                incomplete = reader.parse_ga100pln(
                    plan(steps=steps, rchk=[primary], conditions=[])
                )
                missing = incomplete["cards"][0]["rchk"]
                self.assertFalse(missing["typed_complete"])
                self.assertEqual(
                    missing["missing_typed_adjacent_columns"], [neighbor]
                )

    def test_signed_plan_rchk_registry_agrees_with_console_codec(self):
        # A future change to either importer must not silently split the
        # producer-format interpretation of a typed direct column.
        import xray_console_compat as console

        for coordinate, (_name, adjacent) in console.COLUMN_ALLOWLIST.items():
            row, _bit = coordinate
            expected = () if adjacent is None else ((row, adjacent),)
            self.assertEqual(
                reader.RCHK_TYPED_ADJACENCY.get(coordinate), expected,
                coordinate,
            )

    def test_dmp_unknown_extension_is_byte_preserved_but_plan_rejects_it(self):
        value = dmp(
            [dmp_card(edit=lambda entries: entries + [(b"XTRA", b"future" * 10)])]
        )
        parsed = reader.parse_ga100dmp(value)
        self.assertEqual(parsed["cards"][0]["unknown_sections"], ["XTRA"])
        self.assertEqual(parsed["summary_projection"]["level"], "P")
        self.assertEqual(
            [
                item["section"]
                for item in parsed["summary_projection"]["omitted_original_payloads"]
            ],
            ["CARD[0].PCIC", "CARD[0].tag:58545241"],
        )
        emitted, report = reader.reemit_unmodified_artifact(value)
        self.assertEqual(emitted, value)
        self.assertEqual(report["roundtrip_level"], "B0")
        self.assertFalse(report["authority_created"])

    def test_bdf_case_variants_cannot_alias_one_device(self):
        value = dmp(
            [
                dmp_card(bdf="0000:0A:00.0", rows0=[1] + [0] * 511),
                dmp_card(bdf="0000:0a:00.0", rows0=[2] + [0] * 511),
            ]
        )
        with self.assertRaisesRegex(reader.ArtifactError, "BDF"):
            reader.parse_ga100dmp(value)

    def test_truncation_and_signed_region_bit_flip_grid_fail_closed(self):
        for value, parse in (
            (dmp(), reader.parse_ga100dmp),
            (plan(), reader.parse_ga100pln),
        ):
            for cut in sorted({0, 1, 7, 15, 16, 17, len(value) // 2, len(value) - 1}):
                with self.subTest(format=value[:8], cut=cut):
                    with self.assertRaises(reader.ArtifactError):
                        parse(value[:cut])
            for offset in (20, 75, len(value) // 2):
                with self.subTest(format=value[:8], flip=offset):
                    altered = bytearray(value)
                    altered[offset] ^= 1
                    with self.assertRaises(reader.ArtifactError):
                        parse(bytes(altered))

    def test_unverified_signature_mutation_never_creates_authority(self):
        value = bytearray(plan())
        value[-1] ^= 1
        parsed = reader.parse_ga100pln(bytes(value))
        self.assertIsNone(parsed["signature"]["verified"])
        self.assertFalse(parsed["authority"]["signature_valid"])
        self.assertFalse(parsed["authority"]["authorized"])
        self.assertFalse(parsed["authority"]["execution_eligible"])
        self.assertEqual(parsed["summary_projection"]["level"], "P")
        self.assertEqual(
            parsed["summary_projection"]["omitted_original_payloads"][0]["section"],
            "SIGNATURE",
        )


if __name__ == "__main__":
    unittest.main()
