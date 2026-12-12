# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build and run the offline CIB1 admission ASan/UBSan harness explicitly.

Usage: python3 -B tests/run_cib1_host_admission_sanitizers.py

This command only uses temporary fixture files from the native Python producer.
It has no device, kernel-module, or OTP dependency and is outside the default
test suite because OpenSSL development headers and a sanitizer compiler are
required.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / "kernel"
sys.path.insert(0, str(ROOT))

from tests.test_cib1_host_admission import Cib1HostAdmissionTests  # noqa: E402
from tests.test_cold_intent_v3 import intent_fixture  # noqa: E402
from tests.test_native_plan_v2 import (  # noqa: E402
    ff_plan,
    fpf_plan,
    iff_empty_plan,
    iff_prefix_plan,
    iff_retarget_plan,
)


def _pkg_config(flag: str) -> list[str]:
    completed = subprocess.run(
        ["pkg-config", flag, "libcrypto"],
        check=True,
        capture_output=True,
        text=True,
    )
    return shlex.split(completed.stdout)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="xray-cib1-host-asan-") as temporary:
        binary = Path(temporary) / "cib1_host_admission_asan"
        compiler = shlex.split(os.environ.get("CC", "cc"))
        subprocess.run(
            [
                *compiler,
                "-std=c11",
                "-O1",
                "-g",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                "-fno-omit-frame-pointer",
                "-fsanitize=address,undefined",
                "-fno-sanitize-recover=all",
                "-DXRAY_CIB1_HOST_TEST",
                "-DXRAY_CIB1_TRUST_HOST_TEST",
                "-DXRAY_TRUST_DOCS_HOST_TEST",
                *_pkg_config("--cflags"),
                *(
                    str(KERNEL / name)
                    for name in (
                        "170hx_xray_cib1.c",
                        "170hx_xray_trust_docs.c",
                        "170hx_xray_cib1_trust.c",
                        "170hx_xray_trust_rotation_host.c",
                        "170hx_xray_cib1_host_admission.c",
                    )
                ),
                str(ROOT / "tests/cib1_host_admission_sanitizer.c"),
                *_pkg_config("--libs"),
                "-o",
                str(binary),
            ],
            check=True,
        )
        case = Cib1HostAdmissionTests()
        case.setUp()
        environment = os.environ.copy()
        if sys.platform == "darwin":
            environment["ASAN_OPTIONS"] = "detect_leaks=0"
        for factory in (
            ff_plan,
            fpf_plan,
            iff_prefix_plan,
            iff_retarget_plan,
            iff_empty_plan,
        ):
            specimen = case.fixture(source=intent_fixture(factory()))
            directory = Path(temporary) / factory.__name__
            directory.mkdir()
            paths = tuple(
                directory / name
                for name in (
                    "binary",
                    "root",
                    "keyset",
                    "approval-first",
                    "approval-second",
                )
            )
            payloads = (specimen[0], specimen[1], specimen[2], *specimen[3])
            if len(payloads) != len(paths):
                raise ValueError("unexpected CIB1 sanitizer fixture shape")
            for index, path in enumerate(paths):
                path.write_bytes(payloads[index])
            subprocess.run(
                [str(binary), *(str(path) for path in paths)],
                check=True,
                env=environment,
            )
            print(f"{factory.__name__}: ASan/UBSan pass", flush=True)


if __name__ == "__main__":
    main()
