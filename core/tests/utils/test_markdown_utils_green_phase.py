"""GREEN Phase Tests for MarkdownParserUtility - All tests should PASS after implementation."""

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from opencode_pipelines.core.utils.markdown_utils import TestResult


class TestMarkdownParserUtility:
    """GREEN tests that verify MarkdownParserUtility implementation.

    GREEN PHASE: All tests SHOULD PASS because implementation exists and is correct.
    These tests validate the behavior defined in RED phase requirements.
    """

    def test_serialize_results_to_markdown_bullets_with_empty_results(self) -> None:
        """GREEN: Verify empty results produces appropriate output."""
        from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility

        result = MarkdownParserUtility.serialize_results_to_markdown_bullets(
            results=[], exit_code=0
        )

        assert "# Test Results Summary" in result
        assert "**Exit Code:** 0" in result
        assert "No test results found" in result

    def test_serialize_results_to_markdown_bullets_with_single_result(self) -> None:
        """GREEN: Verify single test result formatted correctly."""
        from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility

        results: list[TestResult] = [
            {
                "name": "test_example",
                "state": "PASSED",
                "category": "unit",
                "module": "src/module.py",
                "assertion_count": 5,
                "status": "passed",
                "message": None,
                "line": 42,
            }
        ]

        result = MarkdownParserUtility.serialize_results_to_markdown_bullets(
            results=results, exit_code=0
        )

        assert "**Test**: test_example" in result
        assert "State: PASSED" in result
        assert "Assertions: 5" in result

    def test_serialize_results_to_markdown_table_format(self) -> None:
        """GREEN: Verify table format includes proper headers."""
        from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility

        results: list[TestResult] = [
            {
                "name": "test_example",
                "state": "FAILED",
                "category": "integration",
                "module": None,
                "assertion_count": 3,
                "status": "failed",
                "message": None,
                "line": None,
            }
        ]

        result = MarkdownParserUtility.serialize_results_to_markdown_table(
            results=results, exit_code=2
        )

        assert (
            "| Test Name | State | Category | Module | Assertions | Status |" in result
        )

    def test_save_bidirectional_creates_both_files(self) -> None:
        """GREEN: Verify save_bidirectional creates both .md and .json files."""
        import tempfile

        from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility

        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = Path(tmpdir) / "test.md"

            json_data: dict[str, object] = {
                "key": "value",
                "nested": {"inner": 123},
            }

            _md_result, json_result = MarkdownParserUtility.save_bidirectional(
                md_path=md_path, json_data=json_data
            )

            assert md_path.exists()
            assert json_result.exists()
            assert str(json_result) == f"{tmpdir}/test.json"

    def test_load_bidirectional_from_json(self) -> None:
        """GREEN: Verify load_bidirectional correctly loads JSON format."""
        import tempfile

        from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "test.json"

            # First save JSON file
            json_data: dict[str, object] = {"status": "complete", "count": 42}
            MarkdownParserUtility.save_bidirectional(
                md_path=Path(tmpdir) / "test.md", json_data=json_data
            )

            # Load from JSON path
            data, source = MarkdownParserUtility.load_bidirectional(json_path)

            assert source == "json"
            assert data["status"] == "complete"

    def test_load_bidirectional_missing_file_returns_empty(self) -> None:
        """GREEN: Verify missing file returns empty dict and unknown format."""
        import tempfile

        from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility

        with tempfile.TemporaryDirectory() as tmpdir:
            missing_path = Path(tmpdir) / "nonexistent.md"

            data, source = MarkdownParserUtility.load_bidirectional(missing_path)

            assert data == {}
            assert source == "unknown"


# GREEN PHASE NOTES:
# ==================
# Run these tests AFTER implementation - they SHOULD ALL PASS.
# This confirms the implementation meets RED phase requirements.
#
# Command to run GREEN phase:
# ddev exec python3 -m pytest core/tests/utils/test_markdown_utils_green_phase.py::TestMarkdownParserUtility -v --tb=short
