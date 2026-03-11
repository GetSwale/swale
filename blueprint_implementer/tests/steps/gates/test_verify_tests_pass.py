"""Tests for verify_tests_pass gate."""

from pathlib import Path
from unittest.mock import MagicMock, patch


def test_verify_tests_pass_no_test_files() -> None:
    """AC-05.01.A: Verify returns failure when no test files discovered."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.BlueprintParser"
    ) as mock_parser_class:
        mock_result = MagicMock()
        mock_result.acs = []
        mock_parser_class.return_value.parse.return_value = mock_result

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass import (
            verify_tests_pass,
        )

        result = verify_tests_pass(
            blueprint_path=Path("/fake/path.md"),
            target_dir=Path("/fake/dir"),
            ac_ids=[],
        )

        assert result.success is False
        assert "No test files discovered" in str(result.error)


def test_verify_tests_pass_pytest_failure() -> None:
    """AC-05.01.A: Verify returns failure when pytest fails."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.subprocess.run"
    ) as mock_run:
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stdout = "FAILED test_something.py::test_failing - AssertionError"
        mock_result.stderr = ""

        mock_run.return_value = mock_result

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.BlueprintParser"
        ) as mock_parser_class:
            mock_ac = MagicMock()
            mock_ac.id = "AC-01.1"
            mock_test_file = Path("/fake/test.py")

            # Patch Path.exists ONLY for this test to avoid leaking mocks
            with patch.object(Path, "exists", return_value=True):
                mock_ac.test_file_path = mock_test_file

                mock_result = MagicMock()
                mock_result.acs = [mock_ac]
                mock_parser_class.return_value.parse.return_value = mock_result

                from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass import (
                    verify_tests_pass,
                )

                result = verify_tests_pass(
                    blueprint_path=Path("/fake/path.md"),
                    target_dir=Path("/fake/dir"),
                    ac_ids=[],
                )

                assert result.success is False


def test_verify_tests_pass_pytest_success() -> None:
    """AC-05.01.A: Verify returns success when all tests pass."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.subprocess.run"
    ) as mock_run:
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = "1 passed in 0.1s"
        mock_result.stderr = ""

        mock_run.return_value = mock_result

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.BlueprintParser"
        ) as mock_parser_class:
            mock_ac = MagicMock()
            mock_ac.id = "AC-01.1"
            mock_test_file = Path("/fake/test.py")

            with patch.object(Path, "exists", return_value=True):
                mock_ac.test_file_path = mock_test_file

                mock_result = MagicMock()
                mock_result.acs = [mock_ac]
                mock_parser_class.return_value.parse.return_value = mock_result

                from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass import (
                    verify_tests_pass,
                )

                result = verify_tests_pass(
                    blueprint_path=Path("/fake/path.md"),
                    target_dir=Path("/fake/dir"),
                    ac_ids=[],
                )

                assert result.success is True


def test_verify_tests_pass_timeout() -> None:
    """AC-05.01.A: Verify handles subprocess timeout correctly."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.subprocess.run"
    ) as mock_run:
        import subprocess

        mock_run.side_effect = subprocess.TimeoutExpired(cmd=["pytest"], timeout=5)

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.BlueprintParser"
        ) as mock_parser_class:
            mock_ac = MagicMock()
            mock_ac.id = "AC-01.1"
            mock_test_file = Path("/fake/test.py")

            with patch.object(Path, "exists", return_value=True):
                mock_ac.test_file_path = mock_test_file

                mock_result = MagicMock()
                mock_result.acs = [mock_ac]
                mock_parser_class.return_value.parse.return_value = mock_result

                from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass import (
                    verify_tests_pass,
                )

                result = verify_tests_pass(
                    blueprint_path=Path("/fake/path.md"),
                    target_dir=Path("/fake/dir"),
                    ac_ids=[],
                )

                assert result.success is False


def test_run_pytest_on_file_timeout() -> None:
    """Test _run_pytest_on_file helper handles TimeoutExpired."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.subprocess.run"
    ) as mock_run:
        import subprocess

        mock_run.side_effect = subprocess.TimeoutExpired(cmd=["pytest"], timeout=5)

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass import (
            _run_pytest_on_file,
        )

        result = _run_pytest_on_file(Path("/fake/test.py"), timeout_seconds=300)

        assert result.passed == 0
        assert result.exit_code == -1


def test_run_pytest_on_file_timeout_details() -> None:
    """Test _run_pytest_on_file helper includes timeout message in error details."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass.subprocess.run"
    ) as mock_run:
        import subprocess

        mock_run.side_effect = subprocess.TimeoutExpired(cmd=["pytest"], timeout=5)

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass import (
            _run_pytest_on_file,
        )

        result = _run_pytest_on_file(Path("/fake/test.py"), timeout_seconds=300)

        assert "timed out" in str(result.error_details).lower()
