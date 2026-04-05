"""Tests for verify_type_safety gate."""

from pathlib import Path
from unittest.mock import MagicMock, patch


def test_verify_type_safety_no_implementation_files() -> None:
    """AC-05.01.B: Verify returns failure when no implementation files discovered."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.BlueprintParser"
    ) as mock_parser_class:
        mock_result = MagicMock()
        mock_result.acs = []
        mock_parser_class.return_value.parse.return_value = mock_result

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
            verify_type_safety,
        )

        result = verify_type_safety(
            blueprint_path=Path("/fake/path.md"),
            target_dir=Path("/fake/dir"),
        )

        assert result.success is False
        assert "No implementation files discovered" in str(result.error)


def test_verify_type_safety_short_circuit_on_mypy_failure_with_files() -> None:
    """AC-05.01.B, AC-05.01.C: Verify ruff NOT called when mypy fails (with impl files)."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.MypyErrorTracker"
    ) as mock_tracker_class:
        mock_instance = MagicMock()
        # Return exit code 1 and output that parse_errors will find errors in
        mock_instance.run_mypy.return_value = (
            1,
            "example.py:5: error: Unused import  [import]",
        )
        mock_error = MagicMock()
        mock_error.file = "example.py"
        mock_error.line = 5
        mock_error.message = "Unused import  [import]"
        mock_instance.parse_errors.return_value = [mock_error]
        mock_tracker_class.return_value = mock_instance

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
        ) as mock_run:
            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.BlueprintParser"
            ) as mock_parser_class:
                mock_ac = MagicMock()
                mock_ac.required_file = "/fake/impl.py"
                mock_result = MagicMock()
                mock_result.acs = [mock_ac]
                mock_parser_class.return_value.parse.return_value = mock_result

                from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
                    verify_type_safety,
                )

                result = verify_type_safety(
                    blueprint_path=Path("/fake/path.md"),
                    target_dir=Path("/fake/dir"),
                )

                assert result.success is False
                mock_run.assert_not_called()


def test_verify_type_safety_short_circuit_on_ruff_check_failure() -> None:
    """AC-05.01.B, AC-05.01.C: Verify ruff format NOT called when ruff check fails."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.MypyErrorTracker"
    ) as mock_tracker_class:
        mock_instance = MagicMock()
        mock_instance.run_mypy.return_value = (0, "")
        mock_instance.parse_errors.return_value = []
        mock_tracker_class.return_value = mock_instance

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
        ) as mock_run:
            check_result = MagicMock()
            check_result.returncode = 1
            check_result.stdout = "error.py:10: E501 line too long"
            check_result.stderr = ""

            mock_run.return_value = check_result

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.BlueprintParser"
            ) as mock_parser_class:
                mock_ac = MagicMock()
                mock_ac.required_file = "/fake/impl.py"
                mock_result = MagicMock()
                mock_result.acs = [mock_ac]
                mock_parser_class.return_value.parse.return_value = mock_result

                from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
                    verify_type_safety,
                )

                result = verify_type_safety(
                    blueprint_path=Path("/fake/path.md"),
                    target_dir=Path("/fake/dir"),
                )

                assert result.success is False
                calls = [call[0][0] for call in mock_run.call_args_list]
                format_called = any("format" in str(call) for call in calls)
                assert not format_called


def test_verify_type_safety_all_pass() -> None:
    """AC-05.01.B: Verify returns success when mypy, ruff check, and format all pass."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.MypyErrorTracker"
    ) as mock_tracker_class:
        mock_instance = MagicMock()
        mock_instance.run_mypy.return_value = (0, "")
        mock_instance.parse_errors.return_value = []
        mock_tracker_class.return_value = mock_instance

        with patch(
            "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
        ) as mock_run:
            check_result = MagicMock()
            check_result.returncode = 0
            check_result.stdout = ""
            check_result.stderr = ""

            format_result = MagicMock()
            format_result.returncode = 0
            format_result.stdout = "All files well formatted"
            format_result.stderr = ""

            mock_run.side_effect = [check_result, format_result]

            with patch(
                "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.BlueprintParser"
            ) as mock_parser_class:
                mock_ac = MagicMock()
                mock_ac.required_file = "/fake/impl.py"
                mock_result = MagicMock()
                mock_result.acs = [mock_ac]
                mock_parser_class.return_value.parse.return_value = mock_result

                from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
                    verify_type_safety,
                )

                result = verify_type_safety(
                    blueprint_path=Path("/fake/path.md"),
                    target_dir=Path("/fake/dir"),
                )

                assert result.success is True


def test_discover_implementation_files() -> None:
    """Test _discover_implementation_files helper extracts files from ACs."""
    mock_ac = MagicMock()
    mock_ac.required_file = "/fake/impl.py"

    mock_result = MagicMock()
    mock_result.acs = [mock_ac]

    from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
        _discover_implementation_files,
    )

    files = _discover_implementation_files(mock_result, Path("/fake/dir"))

    assert len(files) == 1
    assert str(files[0]) == "/fake/impl.py"


def test_run_ruff_check_success() -> None:
    """Test _run_ruff_check helper returns correct tuple when ruff passes."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
    ) as mock_run:
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = ""
        mock_result.stderr = ""

        mock_run.return_value = mock_result

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
            _run_ruff_check,
        )

        result_tuple = _run_ruff_check(Path("/fake/dir"), [Path("/fake/impl.py")])
        ruff_result = result_tuple[0]
        violations = result_tuple[1]

        assert ruff_result.exit_code == 0
        assert len(violations) == 0


def test_run_ruff_check_failure() -> None:
    """Test _run_ruff_check helper returns correct tuple when ruff fails."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
    ) as mock_run:
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stdout = "error.py:10: E501 line too long"
        mock_result.stderr = ""

        mock_run.return_value = mock_result

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
            _run_ruff_check,
        )

        result_tuple = _run_ruff_check(Path("/fake/dir"), [Path("/fake/impl.py")])
        ruff_result = result_tuple[0]
        violations = result_tuple[1]

        assert ruff_result.exit_code == 1
        assert len(violations) > 0


def test_run_ruff_format_success() -> None:
    """Test _run_ruff_format helper returns correct tuple when formatting passes."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
    ) as mock_run:
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = ""
        mock_result.stderr = ""

        mock_run.return_value = mock_result

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
            _run_ruff_format,
        )

        result_tuple = _run_ruff_format(Path("/fake/dir"), [Path("/fake/impl.py")])
        ruff_result = result_tuple[0]
        violations = result_tuple[1]

        assert ruff_result.exit_code == 0
        assert len(violations) == 0


def test_run_ruff_format_failure() -> None:
    """Test _run_ruff_format helper returns correct tuple when formatting fails."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
    ) as mock_run:
        mock_result = MagicMock()
        mock_result.returncode = 1
        # Ruff format output includes diff markers
        mock_result.stdout = (
            "--- example.py\n+++ example.py\n@@ -1 +1 @@\n-old line\n+new line\n"
        )
        mock_result.stderr = ""

        mock_run.return_value = mock_result

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
            _run_ruff_format,
        )

        result_tuple = _run_ruff_format(Path("/fake/dir"), [Path("/fake/impl.py")])
        ruff_result = result_tuple[0]
        violations = result_tuple[1]

        assert ruff_result.exit_code == 1


def test_run_ruff_format_failure_violations() -> None:
    """Test _run_ruff_format helper returns violations when formatting fails."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
    ) as mock_run:
        mock_result = MagicMock()
        mock_result.returncode = 1
        # Ruff format output includes diff markers
        mock_result.stdout = "--- example.py\n+++ example.py\ndiff --git a/example.py b/example.py\n@@ -1 +1 @@\n-old line\n+new line\n"
        mock_result.stderr = ""

        mock_run.return_value = mock_result

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
            _run_ruff_format,
        )

        result_tuple = _run_ruff_format(Path("/fake/dir"), [Path("/fake/impl.py")])
        ruff_result = result_tuple[0]
        violations = result_tuple[1]

        assert len(violations) > 0


def test_run_ruff_check_timeout() -> None:
    """Test _run_ruff_check handles TimeoutExpired."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
    ) as mock_run:
        import subprocess

        mock_run.side_effect = subprocess.TimeoutExpired(
            cmd=["ruff", "check"], timeout=300
        )

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
            _run_ruff_check,
        )

        result_tuple = _run_ruff_check(Path("/fake/dir"), [Path("/fake/impl.py")])
        ruff_result = result_tuple[0]

        assert ruff_result.exit_code == -1


def test_run_ruff_format_timeout() -> None:
    """Test _run_ruff_format handles TimeoutExpired."""
    with patch(
        "opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety.subprocess.run"
    ) as mock_run:
        import subprocess

        mock_run.side_effect = subprocess.TimeoutExpired(
            cmd=["ruff", "format"], timeout=300
        )

        from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
            _run_ruff_format,
        )

        result_tuple = _run_ruff_format(Path("/fake/dir"), [Path("/fake/impl.py")])
        ruff_result = result_tuple[0]

        assert ruff_result.exit_code == -1
