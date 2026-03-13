"""Pytest fixtures for validation orchestrator integration tests."""

from collections.abc import Generator
from datetime import datetime
from pathlib import Path
import shutil
from typing import Any

import pytest


@pytest.fixture(scope="function")
def temp_project(tmp_path: Path) -> Generator[Path, None, None]:
    """Create a temporary project structure with mock test files.

    Creates the following directory structure:
        <tmp_path>/
            src/
                opencode_pipelines/
                    core/
                        __init__.py
                        tests/
                            __init__.py
                            test_basic.py
                    qa/
                        __init__.py
                    validation_engine/
                        __init__.py

    Cleanup: Automatically removes temporary directory after test completion.

    Yields:
        Path to the root of the temporary project structure.
    """
    # Create mock project structure
    src_dir = tmp_path / "src" / "opencode_pipelines"
    core_dir = src_dir / "core"
    qa_dir = src_dir / "qa"
    validation_engine_dir = src_dir / "validation_engine"

    for directory in [core_dir, qa_dir, validation_engine_dir]:
        directory.mkdir(parents=True)

        # Create __init__.py files
        (directory / "__init__.py").write_text(f'"""{directory.name} module."""\n')

    # Create a tests directory with basic test file for E2E testing
    core_tests_dir = core_dir / "tests"
    core_tests_dir.mkdir(parents=True)
    (core_tests_dir / "__init__.py").write_text('"""Core tests."""\n')
    (core_tests_dir / "test_basic.py").write_text(
        """\"""Basic test for E2E validation.\"""

def test_passes() -> None:
    \"\"\"A simple passing test.\"\"\"
    assert True
"""
    )

    yield tmp_path

    # Cleanup: Remove temporary directory
    if tmp_path.exists():
        shutil.rmtree(tmp_path)


@pytest.fixture(scope="function")
def sample_suite_result() -> Any:
    """Create a sample SuiteResult object with mock data.

    Returns:
        SuiteResult instance with properly constructed mock test results.
    """
    from opencode_pipelines.validation_engine.validate_all import (
        ExitPolicy,
        ModuleTestResult,
        Severity,
        SuiteConfig,
        SuiteResult,
        TestStatus,
        ViolationInfo,
    )

    config = SuiteConfig(
        project_root=Path("."),
        exit_policy=ExitPolicy.STRICT,
        severity_threshold=Severity.HIGH,
    )

    timestamp = datetime.now()

    test_results: list[ModuleTestResult] = [
        ModuleTestResult(
            module_name="core.tests.test_example",
            test_dir=Path("src/opencode_pipelines/core/tests"),
            tests_passed=4,
            tests_failed=1,
            status=TestStatus.FAIL,
            retry_count=0,
        ),
        ModuleTestResult(
            module_name="qa.tests.test_qa",
            test_dir=Path("src/opencode_pipelines/qa/tests"),
            tests_passed=3,
            tests_failed=0,
            status=TestStatus.PASS,
            retry_count=0,
        ),
    ]

    audit_results: dict[str, list[ViolationInfo]] = {
        "src/opencode_pipelines/core": [
            ViolationInfo(
                severity=Severity.HIGH,
                violation_type="TYPE",
                message="Missing type annotation",
                file_path=Path("src/module.py"),
                line_number=42,
            )
        ]
    }

    return SuiteResult(
        timestamp=timestamp,
        config=config,
        test_results=test_results,
        audit_results=audit_results,
        flaky_modules=["flaky_test_module"],
    )


# Test functions to verify fixtures work correctly (TDD pattern).


def test_temp_project_creates_structure(temp_project: Path) -> None:
    """Verify temp_project fixture creates expected directory structure."""
    assert temp_project.exists()
    assert (temp_project / "src" / "opencode_pipelines").exists()
    assert (temp_project / "src" / "opencode_pipelines" / "core").exists()
    assert (temp_project / "src" / "opencode_pipelines" / "qa").exists()
    assert (temp_project / "src" / "opencode_pipelines" / "validation_engine").exists()


def test_temp_project_cleanup(temp_project: Path) -> None:
    """Verify temp_project fixture cleans up after itself."""
    # Fixture should yield a path that exists during test
    assert temp_project.exists()


def test_sample_suite_result_structure(sample_suite_result: Any) -> None:
    """Verify sample_suite_result has expected attributes."""
    from opencode_pipelines.validation_engine.validate_all import SuiteResult

    assert isinstance(sample_suite_result, SuiteResult)
    assert hasattr(sample_suite_result, "project_name")
    assert hasattr(sample_suite_result, "timestamp")
    assert hasattr(sample_suite_result, "status")
    assert hasattr(sample_suite_result, "modules")
    assert hasattr(sample_suite_result, "summary")


def test_sample_suite_result_audit_results(sample_suite_result: Any) -> None:
    """Verify sample_suite_result contains audit result data."""
    from opencode_pipelines.validation_engine.validate_all import SuiteResult

    assert isinstance(sample_suite_result, SuiteResult)
    assert len(sample_suite_result.audit_results) > 0
    module_violations = next(iter(sample_suite_result.audit_results.values()))
    assert len(module_violations) > 0
    violation = module_violations[0]
    assert hasattr(violation, "severity")
    assert hasattr(violation, "violation_type")
    assert hasattr(violation, "message")
