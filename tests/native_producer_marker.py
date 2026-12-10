# SPDX-FileCopyrightText: 2026 Fabiano Anemone <fabiano.anemone@gmail.com>
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Mark and independently discover tests that rerun pinned native producers.

New source-native generator/archive tests must use ``@native_producer_test``.
Fixture-only and other optional tests intentionally do not use this marker.
"""

from __future__ import annotations

import ast
import importlib
import unittest
from pathlib import Path

_MARKER = "__xray_source_native_producer_test__"


def native_producer_test(function):
    """Tag a unittest method for the zero-skip native provenance gate."""
    setattr(function, _MARKER, True)
    return function


def discover_native_producer_tests() -> tuple[str, ...]:
    """Find marked methods in test modules without consulting gate TEST_NAMES."""
    found = []
    for path in sorted(Path(__file__).parent.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        has_marker = any(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any(
                isinstance(decorator, ast.Name)
                and decorator.id == "native_producer_test"
                for decorator in node.decorator_list
            )
            for node in ast.walk(tree)
        )
        if not has_marker:
            continue
        module = importlib.import_module(f"tests.{path.stem}")
        for value in vars(module).values():
            if not (
                isinstance(value, type)
                and issubclass(value, unittest.TestCase)
                and value.__module__ == module.__name__
            ):
                continue
            for name, method in vars(value).items():
                if getattr(method, _MARKER, False):
                    if not name.startswith("test_"):
                        raise ValueError(f"Native producer marker on non-test: {name}")
                    found.append(f"{module.__name__}.{value.__qualname__}.{name}")
    return tuple(sorted(found))
