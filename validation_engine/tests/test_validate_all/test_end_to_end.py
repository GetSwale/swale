"""End-to-end tests with real pytest execution (slow)."""

from pathlib import Path

import pytest


@pytest.mark.slow
class TestEndToEndRealExecution:
    """Test with actual pytest runs (use sparingly in CI).

    These tests execute real pytest subprocesses via PytestOrchestrator.
    They are marked as slow to avoid blocking default test runs.
    """

    def test_real_pytest_execution(self, temp_project: Path) -> None:
        """AC-01.B/E: Run actual pytest on temporary project."""
        from opencode_pipelines.validation_engine.validate_all import (
            ModuleTestResult,
            PytestOrchestrator,
        )

        orchestrator = PytestOrchestrator(temp_project)

        test_dirs = orchestrator.discover_test_directories()
        assert len(test_dirs) > 0

        results: list[ModuleTestResult] = []
        for test_dir in test_dirs:
            result = orchestrator.run_pytest_on_directory(test_dir)
            results.append(result)

        assert len(results) > 0

        for result in results:
            assert result.output is not None
            assert len(result.output) > 0
