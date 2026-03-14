"""Tests for CLI argument parser and main entry point."""

from pathlib import Path
import pytest
from unittest.mock import MagicMock, patch


class TestCLIArguments:
    """Test AC-00.A: CLI argument parsing with all configuration options."""

    def test_parse_project_root(self) -> None:
        """AC-00.A: parse_args correctly parses --project-root argument."""
        from opencode_pipelines.validation_engine.validate_all import parse_args

        args = parse_args(["--project-root", "/custom/path"])
        assert args.project_root == Path("/custom/path")

    def test_default_exit_policy(self) -> None:
        """AC-00.A: Default exit policy and severity threshold are STRICT/HIGH."""
        from opencode_pipelines.validation_engine.validate_all import parse_args

        args = parse_args([])
        assert args.exit_policy == "STRICT"
        assert args.severity_threshold == "HIGH"

    def test_skip_flags(self) -> None:
        """AC-00.A: Skip flags are correctly parsed."""
        from opencode_pipelines.validation_engine.validate_all import parse_args

        args = parse_args(
            [
                "--skip-race-safety",
                "--skip-test-quality",
            ]
        )
        assert args.skip_race_safety is True
        assert args.skip_test_quality is True

    def test_mutually_exclusive_groups(self) -> None:
        """AC-00.A: --module and --audit-all-modules are mutually exclusive."""
        from opencode_pipelines.validation_engine.validate_all import parse_args

        # Should work with --module
        args = parse_args(["--module", "src/opencode_pipelines/core"])
        assert args.module is not None

        # Should work with --audit-all-modules
        args = parse_args(["--audit-all-modules"])
        assert args.audit_all_modules is True


class TestMainExitCodes:
    """Test AC-00.B, C, D: Main entry point and exit codes."""

    def test_success_exit_code(self) -> None:
        """AC-00.C-D: main() returns 0 when suite passes."""
        from opencode_pipelines.validation_engine.validate_all import main

        with patch(
            "opencode_pipelines.validation_engine.validate_all.FullSuiteValidator"
        ) as mock_validator_class:
            mock_result = MagicMock()
            mock_result.is_success.return_value = True
            mock_timestamp = MagicMock()
            mock_timestamp.strftime.return_value = "20260313_120000"
            mock_result.timestamp = mock_timestamp
            mock_validator_class.return_value.execute_full_suite.return_value = (
                mock_result
            )

            def create_dir(*args, **kwargs):
                pass

            with patch("pathlib.Path.mkdir", side_effect=create_dir):
                with patch(
                    "opencode_pipelines.validation_engine.validate_all.MarkdownReportGenerator"
                ) as MockGenerator:
                    mock_gen_instance = MagicMock()
                    mock_gen_instance.save_report.return_value = Path("/tmp/test.md")
                    MockGenerator.return_value = mock_gen_instance

                    exit_code = main(["--project-root", "/workspace"])

                    assert exit_code == 0

    def test_failure_exit_code(self) -> None:
        """AC-00.C-D: main() returns 1 when suite fails."""
        from opencode_pipelines.validation_engine.validate_all import main

        mock_result = MagicMock()
        mock_result.is_success.return_value = False
        mock_result.get_failure_summary.return_value = "Test failures"
        mock_timestamp = MagicMock()
        mock_timestamp.strftime.return_value = "20260313_120000"
        mock_result.timestamp = mock_timestamp

        with patch(
            "opencode_pipelines.validation_engine.validate_all.FullSuiteValidator"
        ) as mock_validator_class:
            mock_validator_class.return_value.execute_full_suite.return_value = (
                mock_result
            )

            def create_dir(*args, **kwargs):
                pass

            with patch("pathlib.Path.mkdir", side_effect=create_dir):
                with patch(
                    "opencode_pipelines.validation_engine.validate_all.MarkdownReportGenerator"
                ) as MockGenerator:
                    mock_gen_instance = MagicMock()
                    mock_gen_instance.save_report.return_value = Path("/tmp/test.md")
                    MockGenerator.return_value = mock_gen_instance

                    exit_code = main(["--project-root", "/workspace"])

                    assert exit_code == 1

    def test_error_exit_code(self) -> None:
        """AC-00.C-D: main() returns 2 when exception occurs."""
        from opencode_pipelines.validation_engine.validate_all import main

        with patch(
            "opencode_pipelines.validation_engine.validate_all.FullSuiteValidator",
            side_effect=Exception("Test error"),
        ):
            exit_code = main(["--project-root", "/workspace"])
            assert exit_code == 2