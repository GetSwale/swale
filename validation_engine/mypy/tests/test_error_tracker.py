#!/usr/bin/env python3
"""TDD unit tests for MyPy error tracker."""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


class TestMypyErrorTracker:
    """Unit tests for mypy.error_tracker parsing logic."""

    def test_parses_mypy_error_format(self, tmp_path: Path) -> None:
        """AC-03.A.1: Parses MyPy error output format correctly."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        sample_output = "src/opencode_pipelines/core/mypy_error_tracker.py:23:5: error: missing return type"

        errors = tracker.parse_errors(sample_output)

        assert len(errors) == 1
        assert errors[0].line == 23
        assert errors[0].type == "missing-return-type"

    def test_detects_assignment_error(self, tmp_path: Path) -> None:
        """AC-03.A.2: Detects assignment errors from message content."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        sample_output = "file.py:45:12: error: cannot be assigned to parameter"

        errors = tracker.parse_errors(sample_output)

        assert len(errors) == 1
        assert errors[0].type == "assignment-error"

    def test_detects_attribute_error(self, tmp_path: Path) -> None:
        """AC-03.A.3: Detects attribute errors from message content."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        sample_output = "file.py:67:8: error: has no attribute"

        errors = tracker.parse_errors(sample_output)

        assert len(errors) == 1
        assert errors[0].type == "attribute-error"

    def test_empty_output(self, tmp_path: Path) -> None:
        """AC-03.A.8: Handles empty MyPy output gracefully."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        errors = tracker.parse_errors("")

        assert len(errors) == 0

    def test_parse_multiline_error_message(self, tmp_path: Path) -> None:
        """Test parsing of multiline error messages."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        sample_output = """file.py:10:5: error: Argument 1 has type "int" | None [argument-type]
    Expected type but got something else"""
        errors = tracker.parse_errors(sample_output)
        assert len(errors) == 1
        assert "Expected type" in errors[0].message

    def test_parse_error_with_note(self, tmp_path: Path) -> None:
        """Test parsing when note follows error."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        sample_output = """file.py:10:5: error: missing return type [missing-return-type]
file.py:20:3: note: By default the bodies of functions are not checked"""
        errors = tracker.parse_errors(sample_output)
        assert len(errors) == 1

    def test_parse_unknown_error_type(self, tmp_path: Path) -> None:
        """Test parsing error without bracketed type."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        sample_output = "file.py:10:5: error: some unknown error message"
        errors = tracker.parse_errors(sample_output)
        assert len(errors) == 1
        assert errors[0].type == "unknown"

    def test_mypy_error_tracker_init(self, tmp_path: Path) -> None:
        """Test MypyErrorTracker initialization with custom path."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker(project_root="/custom/path")
        assert str(tracker.project_root) == "/custom/path"

    @patch("subprocess.run")
    def test_run_mypy_in_ddev(self, mock_run: MagicMock, tmp_path: Path) -> None:
        """Test run_mypy in DDEV environment."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        with patch.dict(os.environ, {"IS_DDEV_PROJECT": "true"}):
            tracker = MypyErrorTracker(project_root="/var/www/html")
            mock_run.return_value = MagicMock(
                returncode=1, stdout="error output", stderr=""
            )
            exit_code, output = tracker.run_mypy(strict_mode=True)
            assert exit_code == 1
            assert "error output" in output

    @patch("subprocess.run")
    def test_run_mypy_not_in_ddev(self, mock_run: MagicMock, tmp_path: Path) -> None:
        """Test run_mypy outside DDEV environment."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        with patch.dict(os.environ, {"IS_DDEV_PROJECT": "false"}, clear=False):
            tracker = MypyErrorTracker(project_root="/var/www/html")
            mock_run.return_value = MagicMock(returncode=0, stdout="success", stderr="")
            exit_code, _output = tracker.run_mypy(strict_mode=True)
            assert exit_code == 0

    @patch(
        "opencode_pipelines.validation_engine.mypy.error_tracker.MypyErrorTracker.run_mypy"
    )
    def test_generate_report(self, mock_run_mypy: MagicMock, tmp_path: Path) -> None:
        """Test generate_report creates markdown output."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        mock_run_mypy.return_value = (
            1,
            "test.py:10:5: error: missing return type [missing-return-type]",
        )
        report = tracker.generate_report()
        assert "# MyPy Error Report" in report
        assert "**Status:** FAIL" in report

    @patch(
        "opencode_pipelines.validation_engine.mypy.error_tracker.MypyErrorTracker.run_mypy"
    )
    def test_generate_report_passes(
        self, mock_run_mypy: MagicMock, tmp_path: Path
    ) -> None:
        """Test generate_report when MyPy passes."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        mock_run_mypy.return_value = (0, "")
        report = tracker.generate_report()
        assert "**Status:** PASS" in report

    @patch(
        "opencode_pipelines.validation_engine.mypy.error_tracker.MypyErrorTracker.run_mypy"
    )
    def test_generate_report_saves_to_file(
        self, mock_run_mypy: MagicMock, tmp_path: Path
    ) -> None:
        """Test generate_report saves to file when output_file specified."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker(project_root=str(tmp_path))
        mock_run_mypy.return_value = (
            1,
            "test.py:10:5: error: missing return type [missing-return-type]",
        )
        output_file = str(tmp_path / "report.md")
        tracker.generate_report(output_file=output_file)
        assert Path(output_file).exists()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
