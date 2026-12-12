#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned producer FF+FPF bundle against the console's typed representation.

This compares complete synthetic physical images and one common decoded
NVLink value. Neither producer's feature label proves a runtime effect,
electrical column safety, or write authorization.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path, PurePosixPath

import xray_console_compat as console
import xray_format_ir as ir
from tests.native_producer_marker import native_producer_test

ROOT = Path(__file__).resolve().parents[1]
FFCALC_SOURCE = ROOT.parent / "research-sources" / "cmp170hx-ffcalc-2026-12-10"
FFCALC_PIN = "30f46ff663fe6d631a70b42d0399926aab06b943"
CONSOLE_SOURCE = (
    ROOT.parent / "research-sources" / "portz3r0-pico-ga100vfi-console-2026-12-10"
)
CONSOLE_PIN = "5575e2d93bf345bb3051f6797f1a42cdd97b3e6c"
CMPGLITCH_ARCHIVE = ROOT.parent / "CMPGlitch.zip"
CMPGLITCH_DERIVE_SHA256 = (
    "b564a55e00c6ad5662cd87855548886e0415f4323b1f2cbe3770e43b37ef9dc7"
)


def _pinned_tree(test: unittest.TestCase, source: Path, pin: str, dest: Path) -> Path:
    """Run native checks from committed bytes, never a mutable checkout."""
    if not source.is_dir():
        test.skipTest(f"pinned external source is absent: {source.name}")
    revision = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "HEAD"],
        check=False, capture_output=True, text=True,
    )
    if revision.returncode or revision.stdout.strip() != pin:
        test.skipTest(f"external source is not at pinned revision: {source.name}")
    archived = subprocess.run(
        ["git", "-C", str(source), "archive", "--format=tar", pin],
        check=False, capture_output=True,
    )
    test.assertEqual(archived.returncode, 0, archived.stderr.decode(errors="replace"))
    test.assertLessEqual(len(archived.stdout), 64 * 1024 * 1024)
    dest.mkdir(parents=True, exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(archived.stdout), mode="r:") as bundle:
        for member in bundle:
            name = PurePosixPath(member.name)
            test.assertFalse(name.is_absolute() or ".." in name.parts)
            target = dest.joinpath(*name.parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                source_bytes = bundle.extractfile(member)
                if source_bytes is None:
                    test.fail(f"archive member could not be read: {name}")
                with target.open("wb") as output:
                    shutil.copyfileobj(source_bytes, output)
            else:
                test.fail(f"pinned archive contains unsupported member: {name}")
    return dest


def _record(chain: int, block: int, data: int) -> int:
    return (data << 16) | (block << 6) | chain


def _images() -> tuple[list[int], list[int]]:
    base = [0] * 512
    base[6] = base[7] = 0x86500003
    base[48] = 0x000FDFD6
    base[49] = 0xA62FDFD6
    base[237] = _record(1, 23, 0x002F)
    base[238:241] = [0x000209C2, 0x00080BC2, 0x00C00C42]
    base[488] = console.TRAP13_HEADER
    base[489] = console.TRAP13_DATA
    post = list(base)
    post[6] = post[7] = 0x9E500003
    post[48] = 0x000FDFF6
    post[49] = 0xA62FDFF6
    post[241] = _record(1, 23, 0x0028)
    return base, post


def _post_eco_images() -> tuple[list[int], list[int]]:
    """Set a synthetic post-ECO subrevision without changing the planned delta."""
    base, post = _images()
    for image in (base, post):
        image[16] = image[17] = 1 << 31
    return base, post


def _ffcalc_dump(base: list[int]) -> dict:
    return {
        "sku": "8gb",
        "source": "synthetic",
        "uuid": "GPU-native-bundle-format-only",
        "fingerprint": "synthetic",
        "ff_rows": {str(row): f"0x{value:08x}" for row, value in enumerate(base)},
        "option_words": {},
        "info": {},
    }


def _hbm_fixture() -> tuple[list[int], list[int], dict]:
    """One FF-disabled, hard-defect-free FBP in a full synthetic image.

    The four source words encode the same FBP-0 decision in their 12-bit and
    24-bit layouts. This is format evidence only: the synthetic hard rows do
    not demonstrate a populated twelfth HBM partition or a viable 96-GiB SKU.
    """
    base, _ = _post_eco_images()
    base[222:226] = [
        _record(1, 5, 0x0018),   # FBIO 0x3 at chain-1 bit 83
        _record(1, 6, 0x1800),   # FBPA 0x3 at chain-1 bit 107
        _record(1, 19, 0x8008),  # FBP 0x1 and ROP/L2 0x3
        _record(1, 20, 0x0001),
    ]
    post = list(base)
    post[241:245] = [
        _record(1, 5, 0), _record(1, 6, 0),
        _record(1, 19, 0), _record(1, 20, 0),
    ]
    dump = _ffcalc_dump(base)
    dump["option_words"] = {
        "fbio_disable": 3, "fbpa_disable": 3,
        "fbp_disable": 1, "rop_l2_disable": 3,
        "fbio_defective": 0, "fbpa_defective": 0,
        "fbp_defective": 0, "rop_l2_defective": 0,
    }
    return base, post, dump


def _columns() -> list[dict]:
    columns = []
    for group, name, bit, pairs in (
        (
            "col_fp64",
            "OPT_SM_SPEED_SELECT_DP_CONTROL",
            27,
            ((6, 0x86500003, 0x8E500003), (7, 0x86500003, 0x8E500003)),
        ),
        (
            "col_ecc",
            "OPT_ECC_EN",
            28,
            ((6, 0x8E500003, 0x9E500003), (7, 0x8E500003, 0x9E500003)),
        ),
        (
            "col_row_remap",
            "OPT_ROW_REMAPPER_EN",
            5,
            ((48, 0x000FDFD6, 0x000FDFF6), (49, 0xA62FDFD6, 0xA62FDFF6)),
        ),
    ):
        for row, before, after in pairs:
            columns.append(
                {
                    "group": group,
                    "name": name,
                    "row": row,
                    "bit": bit,
                    "delta_mask": 1 << bit,
                    "before": before,
                    "after": after,
                }
            )
    return columns


def _ffcalc_plan() -> dict:
    return {
        "sku": "8gb",
        "source": "synthetic",
        "uuid": "GPU-native-bundle-format-only",
        "fingerprint": "synthetic",
        "burn": [
            {
                "row": 241,
                "chain": 1,
                "block": 23,
                "old": "0x002f",
                "new": "0x0028",
                "record": f"0x{_record(1, 23, 0x0028):08x}",
                "fields": ["nvlink_disable"],
            }
        ],
        "column": _columns(),
        "targets": {
            "nvlink_disable": "0x0",
            "disable_gen3_speed_bit1": "0x0",
            "disable_gen3_speed_bit9": "0x0",
            "pcie_magic_gen4_dis": "0x0",
            "pcie_boot_gen23_dis": "0x0",
            "pcie_boot_gen3_dis": "0x0",
        },
        "analysis": {},
        "warnings": [],
        "incomplete": [],
    }


def _console_snapshot(base: list[int]) -> dict:
    return {
        "bdf": "0000:01:00.0",
        "rows": base,
        "registers": {"iff": (511 << 16) | 488},
        "boot_id": "synthetic-boot",
        "pci_device": 0x20C2,
        "captured_utc": "2026-12-10T12:00:00+00:00",
        "rir_rows": [0] * 8,
        "card_id": "synthetic-card",
    }


def _console_plan(snapshot: console.ConsoleSnapshotIR) -> dict:
    return {
        "bdf": snapshot.bdf,
        "boot_id": snapshot.boot_id,
        "source_sha256": snapshot.source_sha256,
        "features": ["nvlink", "sm_speed", "ecc"],
        "targets": {"nvlink_disable": 0, "dp_control": 1, "ecc_enable": 1},
        "records": [
            {"row": 241, "chain": 1, "block": 23, "before": 0x002F, "after": 0x0028}
        ],
        "free_before": 247,
        "gen3_bit": None,
        "iff_records": [],
        "iff_start_after": 488,
        "column_records": [
            {
                "row": item["row"],
                "bit": item["bit"],
                "before": item["before"],
                "after": item["after"],
                "name": item["name"],
            }
            for item in _columns()
        ],
        "iff_patches": [],
    }


def _native_console_generator_script() -> str:
    """Produce source-native typed plans from supplied rows and feature names."""
    return textwrap.dedent(
        """\
        import json, sys
        from dataclasses import asdict
        from ga100vfi.console import ga100_ff as native
        rows = json.load(open(sys.argv[1], encoding='utf-8'))
        selected = tuple(json.loads(sys.argv[2]))
        blocks = native.decode(rows, 488)
        registers = {
            'iff': (511 << 16) | 488,
            'pcie_magic_d': native.get_field(
                blocks, native.FIELDS['gen4']) << 25,
            'gen3': (blocks.get((2, 39), 0) >> native.GEN3_BIT) & 1,
            'nvlink_cp': 0, 'lane_disable': 0,
            'lane_defective': 0,
            'subrevision': native.physical_subrevision(rows),
        }
        for name in native.CP_REGISTERS:
            registers[name + '_cp'] = 0
        for index in range(8):
            registers['tpc_extend' + str(index)] = 0
        for field in native.READ_FIELDS:
            if field.register:
                registers[field.name] = native.get_field(blocks, field)
            if field.defect_slices:
                registers[field.name + '_defective'] = (
                    native.physical_defect(rows, field))
        for field in native.ALL_COLUMN_FIELDS:
            registers[field.register_key] = (
                native.column_value(rows, field))
        for name in native.SPEED_REGISTERS:
            registers[name] = 0
        snapshot = native.Snapshot(
            '0000:01:00.0', rows, registers, 'synthetic-boot',
            0x20C2, '2026-12-10T12:00:00+00:00',
            [0] * 8, 'synthetic-card')
        snapshot.validate()
        result = native.make_plan(snapshot, selected)
        print(json.dumps({'snapshot': asdict(snapshot),
                          'plan': asdict(result)}))
        """
    )


class NativeFfcalcConsoleBundleTests(unittest.TestCase):
    @native_producer_test
    def test_pinned_archive_uses_committed_bytes_when_checkout_is_dirty(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo = Path(temporary) / "source"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            payload = repo / "payload.py"
            payload.write_text("committed\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "payload.py"], check=True)
            subprocess.run(
                [
                    "git", "-C", str(repo),
                    "-c", "user.name=XRAY test",
                    "-c", "user.email=xray-test@example.invalid",
                    "-c", "commit.gpgsign=false",
                    "commit", "-qm", "pinned fixture",
                ],
                check=True,
            )
            pin = subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
            ).strip()
            payload.write_text("dirty replacement\n", encoding="utf-8")
            (repo / "untracked_module.py").write_text(
                "untracked executable\n", encoding="utf-8"
            )
            snapshot = _pinned_tree(self, repo, pin, Path(temporary) / "snapshot")
            self.assertEqual(
                (snapshot / "payload.py").read_text(encoding="utf-8"),
                "committed\n",
            )
            self.assertFalse((snapshot / "untracked_module.py").exists())

    def test_complete_native_shaped_bundle_has_same_physical_post(self):
        base, post = _images()
        ffcalc = ir.parse_ffcalc_plan(
            _ffcalc_plan(), ir.parse_ffcalc_snapshot(_ffcalc_dump(base)), post
        )
        snapshot = console.parse_console_snapshot(_console_snapshot(base))
        other = console.parse_console_plan(_console_plan(snapshot), snapshot, post)

        self.assertIn("B4", ffcalc.roundtrip_levels)
        self.assertIn("B4", other.roundtrip_levels)
        self.assertEqual([ffcalc.post_rows[row] for row in range(512)], post)
        self.assertEqual(list(other.post_rows), post)
        self.assertEqual(
            [
                (write.row, write.bit, write.before, write.after)
                for write in ffcalc.column_writes
            ],
            [
                (op.row, op.metadata["bit"], op.before, op.after)
                for op in other.operations[:6]
            ],
        )
        self.assertEqual(other.operations[6].plane, "ff-append")
        self.assertEqual(other.operations[6].row, 241)
        self.assertEqual(
            other.required_rchk_columns,
            tuple(
                sorted(
                    [row * 32 + bit for row in (6, 7) for bit in (26, 27, 28, 29)]
                    + [row * 32 + 5 for row in (48, 49)]
                )
            ),
        )
        report = ffcalc.validation["declared_target_values"]
        self.assertEqual(report["nvlink_disable"]["status"], "MATCH")
        self.assertEqual(other.original["targets"]["nvlink_disable"], 0)
        self.assertEqual(
            set(ffcalc.validation["pending_declared_targets"]),
            {
                "disable_gen3_speed_bit1",
                "pcie_magic_gen4_dis",
                "pcie_boot_gen23_dis",
                "pcie_boot_gen3_dis",
            },
        )
        self.assertFalse(ffcalc.validation["declared_target_values_verified"])
        self.assertFalse(ffcalc.validation["emitter_field_list_complete_verified"])
        self.assertTrue(other.validation["rir_collision_gate"])
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(other.validation["execution_eligible"])

        missing_rir = _console_snapshot(base)
        missing_rir["rir_rows"] = None
        unresolved = console.parse_console_snapshot(missing_rir)
        unverified = console.parse_console_plan(
            _console_plan(unresolved), unresolved, post
        )
        self.assertIn("B4", unverified.roundtrip_levels)
        self.assertFalse(unverified.validation["rir_collision_gate"])
        self.assertTrue(
            any(
                "RIR rows were not serialized" in loss
                for loss in unverified.projection_losses
            )
        )
        self.assertFalse(unverified.validation["execution_eligible"])

    @native_producer_test
    def test_optional_pinned_native_generator_exact_bundle(self):
        base, _post = _images()
        with tempfile.TemporaryDirectory() as temporary:
            pinned = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, Path(temporary) / "ffcalc-src"
            )
            path = Path(temporary) / "base.json"
            path.write_text(json.dumps(_ffcalc_dump(base)), encoding="utf-8")
            script = (
                "import json,sys\n"
                "from ffcalc.dump import load_dump\n"
                "from ffcalc.generate import plan\n"
                "from ffcalc.simulate import simulate\n"
                "card=load_dump(sys.argv[1])\n"
                "native=plan(card,only=['nvlink_disable'],"
                "overrides={'nvlink_disable':0},column='all')\n"
                "result=simulate(card,native)\n"
                "print(json.dumps({'plan':native,'errors':result['errors'],"
                "'pending':result['pending']},sort_keys=True))\n"
            )
            completed = subprocess.run(
                [sys.executable, "-B", "-c", script, str(path)],
                cwd=pinned,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        native = json.loads(completed.stdout)
        self.assertEqual(native["errors"], [])
        for field in ("burn", "column", "targets", "incomplete"):
            self.assertEqual(native["plan"][field], _ffcalc_plan()[field])
        self.assertEqual(
            set(native["pending"]),
            {
                "disable_gen3_speed_bit1",
                "pcie_magic_gen4_dis",
                "pcie_boot_gen23_dis",
                "pcie_boot_gen3_dis",
            },
        )

    @native_producer_test
    def test_optional_two_native_generators_replay_same_post_eco_image(self):
        if sys.version_info < (3, 10):
            self.skipTest(
                "pinned console generator requires int.bit_count (Python 3.10+)"
            )
        base, post = _post_eco_images()
        with tempfile.TemporaryDirectory() as temporary:
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, Path(temporary) / "ffcalc-src"
            )
            console_source = _pinned_tree(
                self, CONSOLE_SOURCE, CONSOLE_PIN, Path(temporary) / "console-src"
            )
            dump_path = Path(temporary) / "ffcalc-dump.json"
            rows_path = Path(temporary) / "rows.json"
            dump_path.write_text(json.dumps(_ffcalc_dump(base)), encoding="utf-8")
            rows_path.write_text(json.dumps(base), encoding="utf-8")
            ffcalc_script = textwrap.dedent(
                """\
                import json, sys
                from ffcalc.dump import load_dump
                from ffcalc.generate import plan
                from ffcalc.simulate import simulate
                card = load_dump(sys.argv[1])
                result = plan(card, only=['nvlink_disable'],
                              overrides={'nvlink_disable': 0}, column='all')
                sim = simulate(card, result)
                print(json.dumps({'plan': result, 'errors': sim['errors'],
                                  'pending': sim['pending']}))
                """
            )
            ffcalc_run = subprocess.run(
                [sys.executable, "-B", "-c", ffcalc_script, str(dump_path)],
                cwd=ffcalc_source,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(ffcalc_run.returncode, 0, ffcalc_run.stderr)
            native_ffcalc = json.loads(ffcalc_run.stdout)
            self.assertEqual(native_ffcalc["errors"], [])
            self.assertEqual(native_ffcalc["plan"]["incomplete"], [])
            self.assertEqual(
                set(native_ffcalc["pending"]),
                {
                    "disable_gen3_speed_bit1",
                    "pcie_magic_gen4_dis",
                    "pcie_boot_gen23_dis",
                    "pcie_boot_gen3_dis",
                },
            )

            console_run = subprocess.run(
                [sys.executable, "-B", "-c", _native_console_generator_script(),
                 str(rows_path), json.dumps(["nvlink", "sm_speed", "ecc"])],
                cwd=console_source / "host",
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(console_run.returncode, 0, console_run.stderr)
            native_console = json.loads(console_run.stdout)

        ffcalc = ir.parse_ffcalc_plan(
            native_ffcalc["plan"],
            ir.parse_ffcalc_snapshot(_ffcalc_dump(base)),
            post,
        )
        snapshot = console.parse_console_snapshot(native_console["snapshot"])
        other = console.parse_console_plan(native_console["plan"], snapshot, post)
        self.assertIn("B4", ffcalc.roundtrip_levels)
        self.assertIn("B4", other.roundtrip_levels)
        self.assertEqual([ffcalc.post_rows[row] for row in range(512)], post)
        self.assertEqual(list(other.post_rows), post)
        self.assertEqual(native_console["plan"]["features"],
                         ["nvlink", "sm_speed", "ecc"])
        self.assertEqual(native_console["plan"]["iff_records"], [])
        self.assertEqual(native_console["plan"]["iff_patches"], [])
        self.assertEqual(
            [
                (record.row, record.chain, record.block, record.before,
                 record.after)
                for record in ffcalc.records
            ],
            [
                (record["row"], record["chain"], record["block"],
                 record["before"], record["after"])
                for record in native_console["plan"]["records"]
            ],
        )
        self.assertEqual(
            [
                (item.row, item.bit, item.before, item.after, item.name)
                for item in ffcalc.column_writes
            ],
            [
                (item["row"], item["bit"], item["before"], item["after"],
                 item["name"])
                for item in native_console["plan"]["column_records"]
            ],
        )
        self.assertTrue(other.validation["rir_collision_gate"])
        self.assertFalse(other.validation["execution_eligible"])
        self.assertFalse(ffcalc.authorization["execution_eligible"])

    @native_producer_test
    def test_optional_two_native_generators_replay_same_pcie_image(self):
        """The common bit-9/Gen4/boot subset is an exact FF intersection."""
        if sys.version_info < (3, 10):
            self.skipTest(
                "pinned console generator requires int.bit_count (Python 3.10+)"
            )
        base, _ = _post_eco_images()
        # The retained synthetic block-39 record already has bit 1. Add bit 9
        # at the same row so the two generators can be compared on its clear.
        # ffcalc deliberately leaves bit 1 pending in this narrowed plan.
        base[238] = _record(2, 39, 0x0202)
        post = list(base)
        post[241] = _record(2, 39, 0x0002)
        post[242] = _record(2, 47, 0x0000)
        post[243] = _record(2, 49, 0x0000)

        with tempfile.TemporaryDirectory() as temporary:
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, Path(temporary) / "ffcalc-src"
            )
            console_source = _pinned_tree(
                self, CONSOLE_SOURCE, CONSOLE_PIN,
                Path(temporary) / "console-src",
            )
            dump_path = Path(temporary) / "ffcalc-dump.json"
            rows_path = Path(temporary) / "rows.json"
            dump_path.write_text(json.dumps(_ffcalc_dump(base)), encoding="utf-8")
            rows_path.write_text(json.dumps(base), encoding="utf-8")
            ffcalc_script = textwrap.dedent(
                """\
                import json, sys
                from ffcalc.dump import load_dump
                from ffcalc.generate import plan
                from ffcalc.simulate import simulate
                card = load_dump(sys.argv[1])
                keys = ('disable_gen3_speed_bit9', 'pcie_magic_gen4_dis',
                        'pcie_boot_gen23_dis', 'pcie_boot_gen3_dis')
                result = plan(card, only=keys,
                              overrides=dict.fromkeys(keys, 0))
                sim = simulate(card, result)
                both_keys = ('disable_gen3_speed_bit1',) + keys
                both = plan(card, only=both_keys,
                            overrides=dict.fromkeys(both_keys, 0))
                both_sim = simulate(card, both)
                print(json.dumps({'plan': result, 'errors': sim['errors'],
                                  'pending': sim['pending'],
                                  'both_bit_plan': both,
                                  'both_bit_errors': both_sim['errors'],
                                  'both_bit_pending': both_sim['pending']}))
                """
            )
            ffcalc_run = subprocess.run(
                [sys.executable, "-B", "-c", ffcalc_script, str(dump_path)],
                cwd=ffcalc_source,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(ffcalc_run.returncode, 0, ffcalc_run.stderr)
            native_ffcalc = json.loads(ffcalc_run.stdout)
            self.assertEqual(native_ffcalc["errors"], [])
            self.assertEqual(native_ffcalc["pending"],
                             ["disable_gen3_speed_bit1"])
            self.assertEqual(native_ffcalc["plan"]["incomplete"], [])
            self.assertEqual(native_ffcalc["both_bit_errors"], [])
            self.assertEqual(native_ffcalc["both_bit_pending"], [])

            console_run = subprocess.run(
                [sys.executable, "-B", "-c", _native_console_generator_script(),
                 str(rows_path), json.dumps(["pcie"])],
                cwd=console_source / "host",
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(console_run.returncode, 0, console_run.stderr)
            native_console = json.loads(console_run.stdout)

        expected = [
            (241, 2, 39, 0x0202, 0x0002),
            (242, 2, 47, 0x0008, 0x0000),
            (243, 2, 49, 0x00C0, 0x0000),
        ]
        self.assertEqual(
            [(record["row"], record["chain"], record["block"],
              int(record["old"], 16), int(record["new"], 16))
             for record in native_ffcalc["plan"]["burn"]],
            expected,
        )
        self.assertEqual(
            [(record["row"], record["chain"], record["block"],
              record["before"], record["after"])
             for record in native_console["plan"]["records"]],
            expected,
        )
        self.assertEqual(native_console["plan"]["features"], ["pcie"])
        self.assertEqual(native_console["plan"]["gen3_bit"], 9)
        self.assertEqual(native_console["plan"]["iff_records"], [])
        self.assertEqual(native_console["plan"]["column_records"], [])
        # The broader ffcalc selection clears the adjacent bit 1 too; it is
        # therefore a different physical target, not a compatible pcie plan.
        self.assertEqual(native_ffcalc["both_bit_plan"]["burn"][0]["new"],
                         "0x0000")
        self.assertEqual(native_console["plan"]["records"][0]["after"],
                         0x0002)
        with self.assertRaisesRegex(ir.FormatIRError, "row\\(s\\) \\[241\\]"):
            ir.parse_ffcalc_plan(
                native_ffcalc["both_bit_plan"],
                ir.parse_ffcalc_snapshot(_ffcalc_dump(base)),
                post,
            )

        ffcalc = ir.parse_ffcalc_plan(
            native_ffcalc["plan"],
            ir.parse_ffcalc_snapshot(_ffcalc_dump(base)),
            post,
        )
        snapshot = console.parse_console_snapshot(native_console["snapshot"])
        other = console.parse_console_plan(native_console["plan"], snapshot,
                                           post)
        self.assertIn("B4", ffcalc.roundtrip_levels)
        self.assertIn("B4", other.roundtrip_levels)
        self.assertEqual([ffcalc.post_rows[row] for row in range(512)], post)
        self.assertEqual(list(other.post_rows), post)
        self.assertEqual(set(ffcalc.validation["pending_declared_targets"]),
                         {"disable_gen3_speed_bit1"})
        self.assertFalse(ffcalc.validation["declared_target_values_verified"])
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(other.validation["execution_eligible"])

    @native_producer_test
    def test_optional_two_native_generators_replay_same_hbm_image(self):
        """The native HBM plans agree on all four words and 512 physical rows."""
        if sys.version_info < (3, 10):
            self.skipTest(
                "pinned console generator requires int.bit_count (Python 3.10+)"
            )
        base, post, dump = _hbm_fixture()
        keys = ("fbio_disable", "fbpa_disable", "fbp_disable",
                "rop_l2_disable")
        with tempfile.TemporaryDirectory() as temporary:
            ffcalc_source = _pinned_tree(
                self, FFCALC_SOURCE, FFCALC_PIN, Path(temporary) / "ffcalc-src"
            )
            console_source = _pinned_tree(
                self, CONSOLE_SOURCE, CONSOLE_PIN,
                Path(temporary) / "console-src",
            )
            dump_path = Path(temporary) / "ffcalc-dump.json"
            rows_path = Path(temporary) / "rows.json"
            dump_path.write_text(json.dumps(dump), encoding="utf-8")
            rows_path.write_text(json.dumps(base), encoding="utf-8")
            ffcalc_script = textwrap.dedent(
                """\
                import json, sys
                from ffcalc.dump import load_dump
                from ffcalc.generate import plan
                from ffcalc.simulate import simulate
                card = load_dump(sys.argv[1])
                keys = ('fbio_disable', 'fbpa_disable', 'fbp_disable',
                        'rop_l2_disable')
                result = plan(card, only=keys,
                              overrides=dict.fromkeys(keys, 0))
                sim = simulate(card, result)
                print(json.dumps({'plan': result, 'errors': sim['errors'],
                                  'pending': sim['pending']}))
                """
            )
            ffcalc_run = subprocess.run(
                [sys.executable, "-B", "-c", ffcalc_script, str(dump_path)],
                cwd=ffcalc_source,
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(ffcalc_run.returncode, 0, ffcalc_run.stderr)
            native_ffcalc = json.loads(ffcalc_run.stdout)
            self.assertEqual(native_ffcalc["errors"], [])
            self.assertEqual(native_ffcalc["plan"]["incomplete"], [])
            self.assertEqual(
                set(native_ffcalc["pending"]),
                {"disable_gen3_speed_bit1", "pcie_magic_gen4_dis",
                 "pcie_boot_gen23_dis", "pcie_boot_gen3_dis"},
            )

            console_run = subprocess.run(
                [sys.executable, "-B", "-c", _native_console_generator_script(),
                 str(rows_path), json.dumps(["vram"])],
                cwd=console_source / "host",
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(console_run.returncode, 0, console_run.stderr)
            native_console = json.loads(console_run.stdout)

        expected = [
            (241, 1, 5, 0x0018, 0),
            (242, 1, 6, 0x1800, 0),
            (243, 1, 19, 0x8008, 0),
            (244, 1, 20, 0x0001, 0),
        ]
        self.assertEqual(
            [(record["row"], record["chain"], record["block"],
              int(record["old"], 16), int(record["new"], 16))
             for record in native_ffcalc["plan"]["burn"]],
            expected,
        )
        self.assertEqual(
            [(record["row"], record["chain"], record["block"],
              record["before"], record["after"])
             for record in native_console["plan"]["records"]],
            expected,
        )
        self.assertEqual(native_console["plan"]["features"], ["vram"])
        self.assertEqual(native_console["plan"]["targets"],
                         {"fbp": 0, "fbpa": 0, "fbio": 0, "rop": 0})
        self.assertEqual(native_console["plan"]["iff_records"], [])
        self.assertEqual(native_console["plan"]["column_records"], [])
        self.assertEqual(native_ffcalc["plan"]["analysis"]["fb_gib"], 96)
        self.assertEqual(native_ffcalc["plan"]["analysis"]["usable_fbp"], 12)

        ffcalc = ir.parse_ffcalc_plan(
            native_ffcalc["plan"], ir.parse_ffcalc_snapshot(dump), post,
        )
        snapshot = console.parse_console_snapshot(native_console["snapshot"])
        other = console.parse_console_plan(native_console["plan"], snapshot,
                                           post)
        self.assertIn("B4", ffcalc.roundtrip_levels)
        self.assertIn("B4", other.roundtrip_levels)
        self.assertEqual([ffcalc.post_rows[row] for row in range(512)], post)
        self.assertEqual(list(other.post_rows), post)
        for key in keys:
            target = ffcalc.validation["declared_target_values"][key]
            self.assertEqual(target["status"], "MATCH")
            self.assertEqual(target["expected"], "0x0")
            self.assertEqual(target["replayed"], "0x0")
        self.assertTrue(ffcalc.validation["fb_disable_consistent_before"])
        self.assertTrue(ffcalc.validation["fb_disable_consistent_after"])
        self.assertEqual(ffcalc.validation["non_opt_in_collateral_fields"], ())
        self.assertEqual(ffcalc.validation["unbound_record_fields"], ())
        self.assertEqual(
            set(ffcalc.validation["pending_declared_targets"]),
            {"disable_gen3_speed_bit1", "pcie_magic_gen4_dis",
             "pcie_boot_gen23_dis", "pcie_boot_gen3_dis"},
        )
        self.assertEqual(ffcalc.validation["contradicted_declared_targets"], ())
        self.assertFalse(ffcalc.validation["declared_target_values_verified"])
        self.assertEqual(
            ffcalc.projection_losses,
            (
                "logical target field registry was not supplied",
                "ffcalc declared targets remain pending after FF replay: "
                "disable_gen3_speed_bit1, pcie_boot_gen23_dis, "
                "pcie_boot_gen3_dis, pcie_magic_gen4_dis",
            ),
        )
        self.assertEqual(
            other.projection_losses,
            (
                "feature/target semantics are producer claims, "
                "not independently established",
                "runtime plan rebuild and held-window gates are not serialized",
            ),
        )
        self.assertFalse(ffcalc.authorization["execution_eligible"])
        self.assertFalse(other.validation["execution_eligible"])

    @native_producer_test
    def test_optional_xpatrik_native_hbm_is_not_four_word_intersection(self):
        """The retained xPatrik generator omits the ROP/L2 HBM dependency."""
        if not CMPGLITCH_ARCHIVE.is_file():
            self.skipTest("retained original CMPGlitch.zip is unavailable")
        base, _post, _dump = _hbm_fixture()
        with zipfile.ZipFile(CMPGLITCH_ARCHIVE) as archive:
            script = archive.read("CMPGlitch/tools/ff_derive.py")
        if hashlib.sha256(script).hexdigest() != CMPGLITCH_DERIVE_SHA256:
            self.skipTest("CMPGlitch.zip generator bytes differ from pinned artifact")
        chains: dict[str, dict[str, str]] = {}
        for value in base[222:488]:
            if not value:
                continue
            chain = value & 0x3F
            block = (value >> 6) & 0x3FF
            data = (value >> 16) & 0xFFFF
            chains.setdefault(str(chain), {})[str(block)] = f"0x{data:04x}"
        ff_dump = {
            "chains": chains,
            "blank_rows": [row for row in range(222, 488) if base[row] == 0],
        }
        defect_names = [
            "OPT_FBIO_DEFECTIVE", "OPT_FBPA_DEFECTIVE", "OPT_GPC_DEFECTIVE",
            "OPT_FBP_DEFECTIVE",
            *(f"OPT_TPC_GPC{index}_DEFECTIVE" for index in range(8)),
        ]
        defects = {
            "registers": [{"name": name, "value": "0x0"}
                          for name in defect_names],
        }
        with tempfile.TemporaryDirectory() as temporary:
            script_path = Path(temporary) / "ff_derive.py"
            ff_path = Path(temporary) / "ff.json"
            defects_path = Path(temporary) / "defects.json"
            plan_path = Path(temporary) / "plan.json"
            script_path.write_bytes(script)
            ff_path.write_text(json.dumps(ff_dump), encoding="utf-8")
            defects_path.write_text(json.dumps(defects), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-B", str(script_path), "--ff", str(ff_path),
                 "--defects", str(defects_path), "--out", str(plan_path)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            native = json.loads(plan_path.read_text(encoding="utf-8"))
        self.assertTrue(native["verified"])
        self.assertEqual(
            [(record["row"], record["chain"], record["block"],
              int(record["old_data"], 16), int(record["new_data"], 16))
             for record in native["records"]],
            [(226, 1, 5, 0x0018, 0), (227, 1, 6, 0x1800, 0),
             (228, 1, 19, 0x8008, 0x8000)],
        )
        # It also picks earlier blank holes, whereas the other two native
        # producers append strictly after the last occupied FF row (240).
        self.assertEqual(
            [record["word"] for record in native["word_changes"]],
            ["OPT_FBIO_DISABLE", "OPT_FBPA_DISABLE", "OPT_FBP_DISABLE"],
        )
        self.assertEqual(int(chains["1"]["20"], 16), 1)
        self.assertNotEqual(native["records"][-1]["new_data"], "0x0000")

    @native_producer_test
    def test_optional_current_console_column_allowlist_matches(self):
        script = (
            "import json\n"
            "from ga100vfi.console import ga100_ff as native\n"
            "fields=(native.DP_COLUMN,native.COLUMN_FIELDS[0],native.COLUMN_FIELDS[1])\n"
            "print(json.dumps([{'name':f.name,'row':f.row,'burn_bit':f.burn_bit,"
            "'data_bit':f.data_bit,'undo_bit':f.undo_bit} for f in fields]))\n"
        )
        with tempfile.TemporaryDirectory() as temporary:
            pinned = _pinned_tree(
                self, CONSOLE_SOURCE, CONSOLE_PIN, Path(temporary) / "console-src"
            )
            completed = subprocess.run(
                [sys.executable, "-B", "-c", script],
                cwd=pinned / "host",
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        fields = json.loads(completed.stdout)
        self.assertEqual(
            fields,
            [
                {
                    "name": "OPT_SM_SPEED_SELECT_DP_CONTROL",
                    "row": 6,
                    "burn_bit": 27,
                    "data_bit": 26,
                    "undo_bit": 27,
                },
                {
                    "name": "OPT_ECC_EN",
                    "row": 6,
                    "burn_bit": 28,
                    "data_bit": 28,
                    "undo_bit": 29,
                },
                {
                    "name": "OPT_ROW_REMAPPER_EN",
                    "row": 48,
                    "burn_bit": 5,
                    "data_bit": 5,
                    "undo_bit": None,
                },
            ],
        )


if __name__ == "__main__":
    unittest.main()
