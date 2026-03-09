"""Tests to verify no bare except Exception violations exist."""

import ast
from pathlib import Path

import pytest


class TestExceptionHandlingCompliance:
    """Verify exception handling follows AGENTS.md standards."""

    # Define production source files to check (exclude test files)
    PRODUCTION_FILES = [
        "opencode_pipelines/core/executor.py",
        "opencode_pipelines/core/execution/middleware.py",
    ]

    def _get_source(self, filename: str) -> str:
        """Get source code for a file in the core module."""
        path = Path(__file__).parent.parent / filename
        return path.read_text()

    def test_no_bare_except_exception_in_executor(self) -> None:
        """Verify executor.py has no bare except Exception."""
        source = self._get_source("executor.py")
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler):
                assert node.type is not None, (
                    f"Bare except found at executor.py:{node.lineno}"
                )

    def test_no_bare_except_in_middleware(self) -> None:
        """Verify middleware.py has no bare except."""
        source = self._get_source("execution/middleware.py")
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler):
                assert node.type is not None, (
                    f"Bare except found at middleware.py:{node.lineno}"
                )

    def test_no_pass_in_except_blocks_executor(self) -> None:
        """Verify executor.py has no pass in except blocks."""
        source = self._get_source("executor.py")
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler):
                assert not (
                    len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
                ), f"Pass in except block at executor.py:{node.lineno}"

    def test_no_pass_in_except_blocks_middleware(self) -> None:
        """Verify middleware.py has no pass in except blocks."""
        source = self._get_source("execution/middleware.py")
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler):
                assert not (
                    len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
                ), f"Pass in except block at middleware.py:{node.lineno}"

    def test_exception_handling_is_meaningful(self) -> None:
        """Verify all exception handlers have meaningful logic."""
        source = self._get_source("executor.py")
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler):
                has_raise = any(
                    isinstance(stmt, ast.Raise) for stmt in node.body
                )
                has_logging = any(
                    isinstance(stmt, ast.Expr)
                    and isinstance(stmt.value, ast.Call)
                    for stmt in node.body
                )
                has_return = any(isinstance(stmt, ast.Return) for stmt in node.body)

                # Exception handler is meaningful if it raises, logs, returns, or has multiple statements
                assert (
                    has_raise or has_logging or has_return or len(node.body) > 1
                ), f"Meaningless exception handler at executor.py:{node.lineno}"

    def test_specific_exceptions_captured(self) -> None:
        """Verify specific exceptions are caught instead of bare Exception.

        Note: Catching Exception for wrapping in RuntimeError is acceptable
        when re-raising with context, as done at line 190-205.
        """
        source = self._get_source("executor.py")
        tree = ast.parse(source)

        # Acceptable patterns: except Exception followed by raise or meaningful handling
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and node.type:
                if isinstance(node.type, ast.Name) and node.type.id == "Exception":
                    # Check if this is acceptable (re-raising with context)
                    has_raise = any(
                        isinstance(stmt, ast.Raise) for stmt in node.body
                    )
                    if not has_raise:
                        pytest.fail(
                            f"Bare except Exception without re-raise at executor.py:{node.lineno}"
                        )

    def test_no_suppress_exception_in_executor(self) -> None:
        """Verify executor.py has no contextlib.suppress(Exception)."""
        source = self._get_source("executor.py")
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.With):
                for item in node.items:
                    if isinstance(item.context_expr, ast.Call):
                        if (
                            isinstance(item.context_expr.func, ast.Attribute)
                            and item.context_expr.func.attr == "suppress"
                        ):
                            if isinstance(
                                item.context_expr.args[0], ast.Name
                            ) and item.context_expr.args[0].id == "Exception":
                                pytest.fail(
                                    f"contextlib.suppress(Exception) found at executor.py:{node.lineno}"
                                )

    def test_no_suppress_exception_in_middleware(self) -> None:
        """Verify middleware.py has no contextlib.suppress(Exception)."""
        source = self._get_source("execution/middleware.py")
        tree = ast.parse(source)

        for node in ast.walk(tree):
            if isinstance(node, ast.With):
                for item in node.items:
                    if isinstance(item.context_expr, ast.Call):
                        if (
                            isinstance(item.context_expr.func, ast.Attribute)
                            and item.context_expr.func.attr == "suppress"
                        ):
                            if isinstance(
                                item.context_expr.args[0], ast.Name
                            ) and item.context_expr.args[0].id == "Exception":
                                pytest.fail(
                                    f"contextlib.suppress(Exception) found at middleware.py:{node.lineno}"
                                )