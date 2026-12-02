#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adversarial tests for the hermetic public-release admission gate."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import xray_public_release as release


ARCH_PATH = "third_party/archbench_cuda13_5_v0_2_0"
ARCH_URL = "https://github.com/anoane/archbench.git"


def git(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments],
        cwd=str(root),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PublicReleaseFixture:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.source = base / "arch-source"
        self.root = base / "public"
        self.submodule = self.root / ARCH_PATH
        self._create_archbench()
        self._create_parent()

    def _create_archbench(self) -> None:
        self.source.mkdir()
        git(self.source, "init", "-q")
        git(self.source, "config", "user.email", "fixture@example.invalid")
        git(self.source, "config", "user.name", "XRAY fixture")
        (self.source / "LICENSE").write_text("AGPL fixture\n", encoding="utf-8")
        bench = self.source / "bench"
        bench.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        bench.chmod(0o755)
        git(self.source, "add", "--all")
        git(self.source, "commit", "-q", "-m", "fixture")
        self.arch_commit = git(self.source, "rev-parse", "HEAD")
        self.arch_tree = git(self.source, "rev-parse", "HEAD^{tree}")

    def _create_parent(self) -> None:
        self.root.mkdir()
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "fixture@example.invalid")
        git(self.root, "config", "user.name", "XRAY fixture")
        git(self.root, "remote", "add", "origin", release.PARENT_URL)
        git(
            self.root,
            "-c",
            "protocol.file.allow=always",
            "submodule",
            "add",
            "-q",
            str(self.source),
            ARCH_PATH,
        )
        git(
            self.root,
            "config",
            "-f",
            ".gitmodules",
            'submodule.%s.url' % ARCH_PATH,
            ARCH_URL,
        )
        git(self.submodule, "remote", "set-url", "origin", ARCH_URL)

        (self.root / "docs").mkdir()
        (self.root / "R&D").mkdir()
        (self.root / ".gitignore").write_text(
            "__pycache__/\n*.pyc\n", encoding="utf-8"
        )
        (self.root / "README.md").write_text("# Public fixture\n", encoding="utf-8")
        (self.root / "RELEASE_HASHES.md").write_text("release fixture\n", encoding="utf-8")
        (self.root / "R&D" / "README.md").write_text(
            "# Public R&D fixture\n", encoding="utf-8"
        )
        self.refresh_rd_manifest()
        self.refresh_arch_manifest_and_lock()
        (self.root / release.ROOT_MANIFEST).write_text("placeholder\n", encoding="ascii")
        git(self.root, "add", "--all")
        self.refresh_root_manifest()
        git(self.root, "add", "--all")
        git(self.root, "commit", "-q", "-m", "public fixture")

    def refresh_arch_manifest_and_lock(self) -> None:
        entries: list[tuple[str, str, str]] = []
        for relative in git(self.submodule, "ls-files").splitlines():
            target = self.submodule / relative
            mode = "100755" if target.stat().st_mode & 0o111 else "100644"
            entries.append((relative, mode, sha256(target)))
        manifest = self.root / "docs" / "ARCHBENCH_TRACKED_SHA256SUMS"
        manifest.write_text(
            "\n".join(
                "%s %s  %s" % (mode, digest, relative)
                for relative, mode, digest in sorted(entries)
            )
            + "\n",
            encoding="ascii",
        )
        lock = {
            "schema": "170hx-xray-archbench-source-lock-v2",
            "name": "ArchBench",
            "version": "0.2.0",
            "path": ARCH_PATH,
            "url": ARCH_URL,
            "commit": self.arch_commit,
            "tree": self.arch_tree,
            "license_expression": "AGPL-3.0-or-later",
            "expected_tracked_files": len(entries),
            "tracked_manifest": "docs/ARCHBENCH_TRACKED_SHA256SUMS",
            "tracked_manifest_sha256": sha256(manifest),
            "validation": {
                "host_tests": "fixture",
                "independent_alu_transitions": 1,
                "cuda_disabled_ctest": "fixture",
            },
        }
        (self.root / release.LOCK_RELATIVE).write_text(
            json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    def refresh_rd_manifest(self) -> None:
        rd = self.root / "R&D"
        lines = []
        for target in sorted(rd.rglob("*.md")):
            lines.append("%s  %s" % (sha256(target), target.relative_to(rd).as_posix()))
        (rd / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="ascii")

    def refresh_root_manifest(self) -> None:
        indexed = git(self.root, "ls-files").splitlines()
        lines = []
        for relative in sorted(indexed):
            if relative in release.ROOT_MANIFEST_EXCLUSIONS or relative == ARCH_PATH:
                continue
            target = self.root / relative
            if target.is_file():
                lines.append("%s  %s" % (sha256(target), relative))
        (self.root / release.ROOT_MANIFEST).write_text(
            "\n".join(lines) + "\n", encoding="ascii"
        )

    def commit_parent(self, message: str) -> None:
        git(self.root, "add", "--all")
        git(self.root, "commit", "-q", "-m", message)


class PublicReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="xray-public-release-")
        self.fixture = PublicReleaseFixture(Path(self.temporary.name))

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def assert_release_error(self, fragment: str) -> None:
        with self.assertRaises(release.PublicReleaseError) as captured:
            release.verify_public_release(self.fixture.root)
        self.assertIn(fragment, str(captured.exception))

    def test_valid_fixture_passes_and_check_is_read_only(self):
        before = git(self.fixture.root, "status", "--porcelain=v1")
        report = release.verify_public_release(self.fixture.root)
        after = git(self.fixture.root, "status", "--porcelain=v1")
        self.assertEqual(before, after)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["authority"]["release_check_only"])
        self.assertFalse(report["authority"]["hardware_access"])
        self.assertEqual(report["archbench"]["tracked_files"], 2)
        self.assertEqual(report["rd_markdown_entries"], 1)

    def test_missing_submodule_fails_closed_and_restore_recovers_it(self):
        git(
            self.fixture.root,
            "submodule",
            "deinit",
            "-q",
            "-f",
            "--",
            ARCH_PATH,
        )
        self.assert_release_error("not initialized")
        report = release.restore_archbench(self.fixture.root)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["archbench"]["commit"], self.fixture.arch_commit)

    def test_wrong_submodule_url_is_rejected(self):
        git(self.fixture.submodule, "remote", "set-url", "origin", "https://example.invalid/wrong")
        self.assert_release_error("origin URL differs")

    def test_wrong_gitmodules_url_is_rejected_before_restore(self):
        git(
            self.fixture.root,
            "config",
            "-f",
            ".gitmodules",
            'submodule.%s.url' % ARCH_PATH,
            "https://example.invalid/wrong",
        )
        self.assert_release_error("submodule URL differs")

    def test_parent_path_must_remain_a_mode_160000_gitlink(self):
        blob = git(self.fixture.root, "hash-object", "-w", "README.md")
        git(
            self.fixture.root,
            "update-index",
            "--add",
            "--cacheinfo",
            "100644,%s,%s" % (blob, ARCH_PATH),
        )
        self.assert_release_error("not a mode-160000 gitlink")

    def test_dirty_submodule_is_rejected_even_when_file_is_ignored(self):
        (self.fixture.submodule / "__pycache__").mkdir()
        (self.fixture.submodule / "__pycache__" / "ignored.pyc").write_bytes(b"cache")
        (self.fixture.submodule / ".gitignore").write_text(
            "__pycache__/\n", encoding="utf-8"
        )
        # The new .gitignore is itself untracked, so this also proves that the
        # check never treats an ignored payload as an acceptable release input.
        self.assert_release_error("ArchBench submodule is not clean")

    def test_wrong_submodule_head_is_rejected(self):
        git(self.fixture.submodule, "config", "user.email", "fixture@example.invalid")
        git(self.fixture.submodule, "config", "user.name", "XRAY fixture")
        (self.fixture.submodule / "new.txt").write_text("new\n", encoding="utf-8")
        git(self.fixture.submodule, "add", "new.txt")
        git(self.fixture.submodule, "commit", "-q", "-m", "wrong head")
        self.assert_release_error("HEAD differs")

    def test_archbench_manifest_hash_and_mode_are_independently_checked(self):
        manifest = self.fixture.root / "docs" / "ARCHBENCH_TRACKED_SHA256SUMS"
        lines = manifest.read_text(encoding="ascii").splitlines()
        fields = lines[0].split(" ", 2)
        fields[0] = "100755" if fields[0] == "100644" else "100644"
        lines[0] = " ".join(fields)
        manifest.write_text("\n".join(lines) + "\n", encoding="ascii")
        lock_path = self.fixture.root / release.LOCK_RELATIVE
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        lock["tracked_manifest_sha256"] = sha256(manifest)
        lock_path.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        git(self.fixture.root, "add", "--all")
        self.fixture.refresh_root_manifest()
        self.fixture.commit_parent("wrong ArchBench manifest mode")
        self.assert_release_error("index mode mismatch")

    def test_root_manifest_tamper_is_rejected(self):
        (self.fixture.root / "README.md").write_text("tampered\n", encoding="utf-8")
        self.fixture.commit_parent("tamper without manifest update")
        self.assert_release_error("manifest digest mismatch")

    def test_rd_manifest_tamper_is_rejected(self):
        (self.fixture.root / "R&D" / "README.md").write_text("tampered\n", encoding="utf-8")
        git(self.fixture.root, "add", "--all")
        self.fixture.refresh_root_manifest()
        self.fixture.commit_parent("R&D tamper without nested update")
        self.assert_release_error("R&D checksum mismatch")

    def test_parent_cache_is_rejected_even_when_gitignored(self):
        cache = self.fixture.root / "__pycache__"
        cache.mkdir()
        (cache / "fixture.pyc").write_bytes(b"cache")
        self.assert_release_error("parent public tree is not clean")

    def test_parent_mode_is_checked_even_when_git_ignores_filemode(self):
        git(self.fixture.root, "config", "core.filemode", "false")
        readme = self.fixture.root / "README.md"
        readme.chmod(readme.stat().st_mode | 0o100)
        self.assert_release_error("parent executable mode mismatch")

    def test_public_boundary_rejects_private_provenance_token(self):
        token = "".join(("integ", "dev", "_", "gpu", "_drv"))
        (self.fixture.root / "README.md").write_text(token + "\n", encoding="utf-8")
        git(self.fixture.root, "add", "--all")
        self.fixture.refresh_root_manifest()
        self.fixture.commit_parent("forbidden provenance fixture")
        self.assert_release_error("public provenance/secret boundary")

    def test_lock_file_symlink_is_never_followed_before_cleanliness_check(self):
        lock_path = self.fixture.root / release.LOCK_RELATIVE
        external = self.fixture.base / "external-lock.json"
        external.write_bytes(lock_path.read_bytes())
        lock_path.unlink()
        lock_path.symlink_to(external)
        self.assert_release_error("cannot securely open release file")

    def test_symlinked_lock_parent_directory_is_never_traversed(self):
        docs = self.fixture.root / "docs"
        moved = self.fixture.base / "moved-docs"
        docs.rename(moved)
        docs.symlink_to(moved, target_is_directory=True)
        self.assert_release_error("cannot securely open release file")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO fixture requires POSIX")
    def test_special_file_open_never_blocks_before_type_validation(self):
        fifo = self.fixture.root / "release-input.fifo"
        os.mkfifo(fifo)
        with self.assertRaisesRegex(
            release.PublicReleaseError, "not a regular file"
        ):
            release._open_regular_beneath(
                self.fixture.root, fifo.relative_to(self.fixture.root).as_posix()
            )

    def test_archbench_text_is_inside_public_secret_boundary(self):
        token = "".join(("github", "_pat_", "A" * 24))
        git(self.fixture.submodule, "config", "user.email", "fixture@example.invalid")
        git(self.fixture.submodule, "config", "user.name", "XRAY fixture")
        (self.fixture.submodule / "credential.txt").write_text(
            token + "\n", encoding="utf-8"
        )
        git(self.fixture.submodule, "add", "credential.txt")
        git(self.fixture.submodule, "commit", "-q", "-m", "secret fixture")
        self.fixture.arch_commit = git(self.fixture.submodule, "rev-parse", "HEAD")
        self.fixture.arch_tree = git(
            self.fixture.submodule, "rev-parse", "HEAD^{tree}"
        )
        git(self.fixture.root, "add", ARCH_PATH)
        self.fixture.refresh_arch_manifest_and_lock()
        git(self.fixture.root, "add", "--all")
        self.fixture.refresh_root_manifest()
        self.fixture.commit_parent("ArchBench boundary fixture")
        self.assert_release_error("public provenance/secret boundary")

    def test_cli_check_returns_machine_readable_report(self):
        project = Path(__file__).resolve().parents[1]
        launcher = Path(self.temporary.name) / "launcher"
        (launcher / "tools").mkdir(parents=True)
        shutil.copy2(project / "xray_public_release.py", launcher)
        shutil.copy2(
            project / "tools" / "170hx_public_release.py", launcher / "tools"
        )
        script = launcher / "tools" / "170hx_public_release.py"
        environment = dict(os.environ)
        environment.pop("PYTHONDONTWRITEBYTECODE", None)
        completed = subprocess.run(
            [sys.executable, os.fspath(script), "check", "--root", os.fspath(self.fixture.root)],
            check=True,
            capture_output=True,
            text=True,
            env=environment,
        )
        result = json.loads(completed.stdout)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(completed.stderr, "")
        self.assertFalse(any(launcher.rglob("__pycache__")))


if __name__ == "__main__":
    unittest.main()
