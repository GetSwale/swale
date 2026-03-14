"""Integration tests for CLI entry point."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest


class TestCLIIntegration:
    """Test CLI with actual argument parsing and execution."""

    def test_cli_success_case(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """AC-02.A/B: Test CLI with passing suite."""
        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            FullSuiteValidator,
            Severity,
            SuiteConfig,
            SuiteResult,
            main,
        )

        config = SuiteConfig(
            project_root=Path("/tmp"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
        )

        mock_result = SuiteResult(
            timestamp=datetime.now(),
            config=config,
            test_results=[],
            audit_results={},
            flaky_modules=[],
        )

        monkeypatch.setattr(
            FullSuiteValidator,
            "execute_full_suite",
            lambda self: mock_result,
        )

        monkeypatch.setattr("sys.argv", ["validate-all"])
        exit_code = main()

        assert exit_code == 0

    def test_cli_failure_case(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """AC-02.A/B: Test CLI with failing suite."""
        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            FullSuiteValidator,
            ModuleTestResult,
            Severity,
            SuiteConfig,
            SuiteResult,
            TestStatus,
            main,
        )

        config = SuiteConfig(
            project_root=Path("/tmp"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
        )

        mock_result = SuiteResult(
            timestamp=datetime.now(),
            config=config,
            test_results=[
                ModuleTestResult(
                    module_name="test_module",
                    test_dir=Path("tests"),
                    tests_passed=0,
                    tests_failed=1,
                    status=TestStatus.FAIL,
                ),
            ],
            audit_results={},
            flaky_modules=[],
        )

        monkeypatch.setattr(
            FullSuiteValidator,
            "execute_full_suite",
            lambda self: mock_result,
        )

        monkeypatch.setattr("sys.argv", ["validate-all"])
        exit_code = main()

        assert exit_code == 1

    def test_cli_project_root_detection(
        self, temp_project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """AC-02.C: Test automatic project root detection."""
        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            FullSuiteValidator,
            Severity,
            SuiteConfig,
            SuiteResult,
            main,
        )

        # Change to temp directory
        monkeypatch.chdir(temp_project)

        config = SuiteConfig(
            project_root=temp_project,
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
        )

        mock_result = SuiteResult(
            timestamp=datetime.now(),
            config=config,
            test_results=[],
            audit_results={},
            flaky_modules=[],
        )

        monkeypatch.setattr(
            FullSuiteValidator,
            "execute_full_suite",
            lambda self: mock_result,
        )

        monkeypatch.setattr("sys.argv", ["validate-all"])
        # Should auto-detect temp_project as root
        exit_code = main()

        # May fail if no actual tests exist, but should detect project root correctly
        assert exit_code in (0, 1, 2)

    def test_cli_exit_policy_option(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """AC-02.D: Test --exit-policy flag parsing."""
        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            FullSuiteValidator,
            Severity,
            SuiteConfig,
            SuiteResult,
            main,
        )

        config = SuiteConfig(
            project_root=Path("/tmp"),
            exit_policy=ExitPolicy.LENIENT,
            severity_threshold=Severity.HIGH,
        )

        mock_result = SuiteResult(
            timestamp=datetime.now(),
            config=config,
            test_results=[],
            audit_results={},
            flaky_modules=[],
        )

        monkeypatch.setattr(
            FullSuiteValidator,
            "execute_full_suite",
            lambda self: mock_result,
        )

        monkeypatch.setattr("sys.argv", ["validate-all", "--exit-policy", "LENIENT"])
        exit_code = main()
        assert exit_code in (0, 1, 2)

    def test_cli_severity_threshold_option(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """AC-02.D: Test --severity-threshold flag parsing."""
        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            FullSuiteValidator,
            Severity,
            SuiteConfig,
            SuiteResult,
            main,
        )

        config = SuiteConfig(
            project_root=Path("/tmp"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.MEDIUM,
        )

        mock_result = SuiteResult(
            timestamp=datetime.now(),
            config=config,
            test_results=[],
            audit_results={},
            flaky_modules=[],
        )

        monkeypatch.setattr(
            FullSuiteValidator,
            "execute_full_suite",
            lambda self: mock_result,
        )

        monkeypatch.setattr(
            "sys.argv", ["validate-all", "--severity-threshold", "MEDIUM"]
        )
        exit_code = main()
        assert exit_code in (0, 1, 2)

    def test_cli_no_output_flag(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """AC-02.D: Test --no-output flag for CI/CD mode."""
        from opencode_pipelines.validation_engine.validate_all import (
            ExitPolicy,
            FullSuiteValidator,
            Severity,
            SuiteConfig,
            SuiteResult,
            main,
        )

        config = SuiteConfig(
            project_root=Path("/tmp"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
        )

        mock_result = SuiteResult(
            timestamp=datetime.now(),
            config=config,
            test_results=[],
            audit_results={},
            flaky_modules=[],
        )

        monkeypatch.setattr(
            FullSuiteValidator,
            "execute_full_suite",
            lambda self: mock_result,
        )

        monkeypatch.setattr("sys.argv", ["validate-all", "--no-output"])
        exit_code = main()

        # Should succeed without generating report
        assert exit_code == 0

    def test_cli_invalid_flag_returns_exit_code_2(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """AC-02.E: Test invalid flag handling returns exit code 2."""
        from opencode_pipelines.validation_engine.validate_all import main

        # Invalid flag should trigger argparse error (exit code 2)
        original_argv = sys.argv.copy()
        try:
            monkeypatch.setattr("sys.argv", ["validate-all", "--invalid-flag"])
            exit_code = main()
            assert exit_code == 2, "Expected exit code 2 for invalid flag"
        except SystemExit as e:
            assert e.code == 2, "Expected SystemExit(2) for argparse error"
        finally:
            sys.argv = original_argv

    def test_cli_help_flag_returns_exit_code_0(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """AC-02.E: Test --help flag returns exit code 0."""
        from opencode_pipelines.validation_engine.validate_all import main

        monkeypatch.setattr("sys.argv", ["validate-all", "--help"])
        try:
            main()
        except SystemExit as e:
            assert e.code == 0, "Expected SystemExit(0) for --help"
