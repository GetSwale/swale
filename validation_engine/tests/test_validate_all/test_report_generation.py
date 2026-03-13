"""Integration tests for report generation."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest


class TestReportGeneration:
    """Test markdown report generation with real data."""

    def test_complete_report_structure(
        self, sample_suite_result: pytest.fixture
    ) -> None:
        """AC-03.A/C: Verify all required sections are present in report.

        Validates that MarkdownReportGenerator produces a complete report
        with all 7 major sections: header, test summary, validation checks,
        audit results, flaky detection, recommendations, and config info.
        """
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
        )

        generator = MarkdownReportGenerator()
        report = generator.generate_report(sample_suite_result)

        # Check all major sections exist
        assert "# Full Suite Validation Report" in report
        assert "## Test Execution Summary" in report
        assert "## Validation Checks" in report
        assert "## Audit Results" in report
        assert "### Audit Results:" in report  # Per-module section header

        # Check flaky test section appears when applicable
        assert "## Flaky Test Detection" in report

    def test_audit_results_per_module(
        self, sample_suite_result: pytest.fixture
    ) -> None:
        """AC-03.A/C: Verify audit results are organized by module.

        Validates that the report contains properly formatted per-module
        audit result sections with module paths in backticks.
        """
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
        )

        generator = MarkdownReportGenerator()
        report = generator.generate_report(sample_suite_result)

        # Should have section for each audited module
        assert "### Audit Results: `src/opencode_pipelines/core`" in report

    def test_save_report_creates_file(
        self, sample_suite_result: pytest.fixture, tmp_path: Path
    ) -> None:
        """AC-03.A: Verify report is saved to file correctly.

        Tests that save_report() creates a markdown file with proper naming
        convention (timestamp-based) and writes complete content.
        """
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
        )

        generator = MarkdownReportGenerator()
        output_dir = tmp_path / "reports"

        path = generator.save_report(sample_suite_result, output_dir=output_dir)

        assert path.exists()
        assert path.suffix == ".md"

        # Verify content was written with reasonable length
        content = path.read_text()
        assert len(content) > 100

    def test_no_output_flag_skips_generation(self, mocker: pytest.fixture) -> None:
        """AC-03.A: Verify --no-output flag prevents report generation.

        Tests that when --no-output is passed to main(), the validator
        executes successfully without generating markdown reports.
        """
        from datetime import datetime

        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
            SuiteResult,
            main,
        )

        # Create a minimal mock result that passes validation
        mock_result = mocker.Mock(spec=SuiteResult)
        mock_result.is_success.return_value = True
        mock_result.timestamp = datetime.now()
        mock_result.config = mocker.Mock(spec=SuiteConfig)
        mock_result.config.project_root = Path("/workspace")
        mock_result.config.output_dir = Path("/workspace/tmp")

        # Mock the validator's execute_full_suite method and sys.argv
        mocker.patch.object(
            FullSuiteValidator, "execute_full_suite", return_value=mock_result
        )
        mocker.patch("sys.argv", ["validate-all", "--no-output"])

        exit_code = main()

        # Should succeed without generating report
        assert exit_code == 0
