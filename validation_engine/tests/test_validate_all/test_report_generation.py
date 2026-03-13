"""Tests for MarkdownReportGenerator."""

from datetime import datetime
import tempfile
from pathlib import Path
from unittest.mock import Mock, MagicMock

import pytest


class TestAC01A_ReportStructure:
    """Test AC-01.A: MarkdownReportGenerator class with generate_report() method."""

    def test_generates_complete_report_structure(self) -> None:
        """MarkdownReportGenerator produces complete markdown with 7 sections."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            TestStatus,
            Severity,
            ExitPolicy,
            ValidationResult,
            ModuleTestResult,
            ViolationInfo,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy="all",
            severity_threshold="low",
            audit_all_modules=True,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.timestamp = datetime.now()
        mock_result.config = config
        mock_result.test_results = []
        mock_result.race_safety = None
        mock_result.test_isolation = None
        mock_result.mypy_acceptance = None
        mock_result.test_quality = None
        mock_result.audit_results = {}
        mock_result.flaky_modules = []

        generator = MarkdownReportGenerator()
        report = generator.generate_report(mock_result)

        assert "# Full Suite Validation Report" in report
        assert "## Test Execution Summary" in report
        assert "## Validation Checks" in report
        assert "## Audit Results" in report
        assert "## Flaky Test Detection" not in report  # Should be empty when no flaky modules
        assert "## Recommendations" not in report  # Should be empty when all passed
        assert "## Execution Configuration" in report

    def test_report_sections_joined_with_double_newlines(self) -> None:
        """Report sections are joined with double newlines for proper markdown formatting."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
        )

        generator = MarkdownReportGenerator()

        import inspect

        source = inspect.getsource(generator.generate_report)
        assert '"\\n\\n".join(' in source or "'\\n\\n'.join(" in source


class TestAC01B_HeaderAndSummary:
    """Test AC-01.B: Header and test execution summary sections."""

    def test_header_contains_timestamp_and_status(self) -> None:
        """_generate_header produces timestamp, project root, status icon."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            SuiteConfig,
            ExitPolicy,
            Severity,
        )

        config = SuiteConfig(
            project_root=Path("/workspace"),
            output_dir=Path("./reports"),
            exit_policy="all",
            severity_threshold="low",
            audit_all_modules=True,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.timestamp = datetime(2026, 3, 13, 15, 30, 45)
        mock_result.config = config
        mock_result.is_success = Mock(return_value=True)

        generator = MarkdownReportGenerator()
        header = generator._generate_header(mock_result)

        assert "# Full Suite Validation Report" in header
        assert "2026-03-13 15:30:45" in header
        assert "/workspace" in header
        assert "✅ ALL PASSED" in header

    def test_header_config_table_present(self) -> None:
        """Header includes configuration table with exit policy, severity threshold."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            SuiteConfig,
            ExitPolicy,
            Severity,
        )

        config = SuiteConfig(
            project_root=Path("/workspace"),
            output_dir=Path("./reports"),
            exit_policy="fail_fast",
            severity_threshold="high",
            audit_all_modules=False,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.timestamp = datetime.now()
        mock_result.config = config

        generator = MarkdownReportGenerator()
        header = generator._generate_header(mock_result)

        assert "| Exit Policy | `fail_fast` |" in header
        assert "| Severity Threshold | `high` |" in header
        assert "| Audit All Modules | `False` |" in header

    def test_test_summary_table_format(self) -> None:
        """_generate_test_summary creates table with per-module results and totals."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            TestStatus,
            ModuleTestResult,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.test_results = [
            ModuleTestResult(
                module_name="test_core.py", test_dir=Path("."), tests_passed=10, tests_failed=0, status=TestStatus.PASS
            ),
            ModuleTestResult(
                module_name="test_qa.py", test_dir=Path("."), tests_passed=5, tests_failed=2, status=TestStatus.FAIL
            ),
        ]

        generator = MarkdownReportGenerator()
        summary = generator._generate_test_summary(mock_result)

        assert "| Status | Module | Passed | Failed | Result |" in summary
        assert "test_core.py" in summary
        assert "test_qa.py" in summary
        assert "| **Total** | - | 15 | 2 | - |" in summary


class TestAC01C_ValidationAndAudit:
    """Test AC-01.C: Validation checks and per-module audit results."""

    def test_validation_checks_table_with_icons(self) -> None:
        """_generate_validation_results creates table with status icons for each validator."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            ValidationResult,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.race_safety = ValidationResult(
            validator_name="race_safety", passed=True, total_issues=0, issues=[]
        )
        mock_result.test_isolation = ValidationResult(
            validator_name="test_isolation", passed=False, total_issues=3, issues=[]
        )
        mock_result.mypy_acceptance = MagicMock(passed=True)

        generator = MarkdownReportGenerator()
        validation_section = generator._generate_validation_results(mock_result)

        assert "## Validation Checks" in validation_section
        assert "| ✅ | Race Condition Detection | `0` LBYL patterns |" in validation_section
        assert "| ⚠️ | Fixture Isolation | `3` violations |" in validation_section

    def test_audit_results_per_module(self) -> None:
        """_generate_audit_results generates per-module sections with severity grouping."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            Severity,
            ViolationInfo,
        )

        mock_result = MagicMock(spec=SuiteResult)

        critical_violation = ViolationInfo(
            severity=Severity.CRITICAL,
            violation_type="AC-A1",
            message="Missing type annotation",
            file_path=Path("src/module.py"),
            line_number=42,
        )

        mock_result.audit_results = {
            "src/opencode_pipelines/core": [critical_violation],
            "src/opencode_pipelines/qa": [],  # No violations
        }

        generator = MarkdownReportGenerator()
        audit_section = generator._generate_audit_results(mock_result)

        assert "### Audit Results: `src/opencode_pipelines/core`" in audit_section
        assert "### Audit Results: `src/opencode_pipelines/qa`" in audit_section
        assert "🔴 CRITICAL Severity" in audit_section

    def test_audit_violations_limited_to_10_per_severity(self) -> None:
        """Audit results limit violations to first 10 per severity level."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            Severity,
            ViolationInfo,
        )

        mock_result = MagicMock(spec=SuiteResult)

        # Create more than 10 violations of same severity
        violations = []
        for i in range(15):
            v = ViolationInfo(
                severity=Severity.MEDIUM,
                violation_type=f"AC-M{i}",
                message=f"Medium violation {i}",
                file_path=None,
                line_number=None,
            )
            violations.append(v)

        mock_result.audit_results = {"src/module": violations}

        generator = MarkdownReportGenerator()
        audit_section = generator._generate_audit_results(mock_result)

        # Should show 10 items plus "...and more" note
        assert "🟡 MEDIUM Severity" in audit_section
        assert "...and 5 more medium violations" in audit_section


class TestAC01D_ConditionalSections:
    """Test AC-01.D: Conditional sections for flaky tests, recommendations."""

    def test_flaky_tests_section_conditional(self) -> None:
        """_generate_flaky_tests returns empty string when no flaky modules."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.flaky_modules = []

        generator = MarkdownReportGenerator()
        result = generator._generate_flaky_tests(mock_result)

        assert result == ""

    def test_flaky_tests_section_with_modules(self) -> None:
        """_generate_flaky_tests creates table when flaky modules exist."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.flaky_modules = ["src/opencode_pipelines/core/tests/test_core.py"]

        generator = MarkdownReportGenerator()
        result = generator._generate_flaky_tests(mock_result)

        assert "## Flaky Test Detection" in result
        assert "| `src/opencode_pipelines/core/tests/test_core.py` | FLAKY |" in result

    def test_recommendations_section_conditional(self) -> None:
        """_generate_recommendations returns empty string when all checks passed."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.is_success = Mock(return_value=True)

        generator = MarkdownReportGenerator()
        result = generator._generate_recommendations(mock_result)

        assert result == ""

    def test_recommendations_for_failed_validators(self) -> None:
        """_generate_recommendations includes validation issue recommendations."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            ValidationResult,
            TestStatus,
            ModuleTestResult,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.is_success = Mock(return_value=False)
        mock_result.race_safety = ValidationResult(
            validator_name="race_safety", passed=False, total_issues=5, issues=[]
        )
        mock_result.test_results = []
        mock_result.audit_results = {}

        generator = MarkdownReportGenerator()
        result = generator._generate_recommendations(mock_result)

        assert "## Recommendations" in result
        assert "**Race Condition**" in result or "Race condition" in result.lower()

    def test_config_info_includes_skipped_checks(self) -> None:
        """_generate_config_info lists skipped checks when any are disabled."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            SuiteConfig,
            ExitPolicy,
            Severity,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy="all",
            severity_threshold="low",
            audit_all_modules=True,
            skip_race_safety=True,
            skip_audit=True,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.config = config

        generator = MarkdownReportGenerator()
        result = generator._generate_config_info(mock_result)

        assert "## Execution Configuration" in result
        assert "Skipped Checks" in result
        assert "- Race Condition Detection" in result
        assert "- Spec Compliance Audit" in result


class TestAC01E_SaveReport:
    """Test AC-01.E: save_report() method to persist reports."""

    def test_save_report_creates_file(self) -> None:
        """save_report creates markdown file and returns Path object."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            SuiteConfig,
            ExitPolicy,
            Severity,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy="all",
            severity_threshold="low",
            audit_all_modules=True,
        )

        mock_result = MagicMock(spec=SuiteResult)
        mock_result.timestamp = datetime(2026, 3, 13, 15, 30, 45)
        mock_result.config = config
        mock_result.test_results = []
        mock_result.race_safety = None
        mock_result.test_isolation = None
        mock_result.mypy_acceptance = None
        mock_result.test_quality = None
        mock_result.audit_results = {}
        mock_result.flaky_modules = []

        with tempfile.TemporaryDirectory() as tmpdir:
            generator = MarkdownReportGenerator()
            saved_path = generator.save_report(mock_result, output_dir=Path(tmpdir))

            assert saved_path.exists()
            assert saved_path.suffix == ".md"
            assert "full_suite_report_20260313_153045.md" in str(saved_path)

    def test_save_report_creates_output_directory(self) -> None:
        """save_report creates output directory if it doesn't exist."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            SuiteConfig,
        )

        generator = MarkdownReportGenerator()

        with tempfile.TemporaryDirectory() as tmpdir:
            nested_dir = Path(tmpdir) / "nested" / "reports"

            # Directory doesn't exist yet
            assert not nested_dir.exists()

            mock_result = MagicMock(spec=SuiteResult)
            config = SuiteConfig(
                project_root=Path("."),
                output_dir=nested_dir,
                exit_policy="all",
                severity_threshold="low",
                audit_all_modules=True,
            )
            mock_result.config = config
            mock_result.timestamp = datetime.now()
            mock_result.test_results = []
            mock_result.race_safety = None
            mock_result.test_isolation = None
            mock_result.mypy_acceptance = None
            mock_result.test_quality = None
            mock_result.audit_results = {}
            mock_result.flaky_modules = []

            saved_path = generator.save_report(mock_result, output_dir=nested_dir.parent)

            # Output directory should be created (nested_dir.parent in this case)
            assert nested_dir.parent.exists()

    def test_save_report_defaults_to_config_output_dir(self) -> None:
        """save_report uses result.config.output_dir when no output_dir argument provided."""
        from opencode_pipelines.validation_engine.validate_all import (
            MarkdownReportGenerator,
            SuiteResult,
            SuiteConfig,
        )

        generator = MarkdownReportGenerator()

        with tempfile.TemporaryDirectory() as tmpdir:
            config_output_dir = Path(tmpdir) / "config_reports"

            mock_result = MagicMock(spec=SuiteResult)
            config = SuiteConfig(
                project_root=Path("."),
                output_dir=config_output_dir,
                exit_policy="all",
                severity_threshold="low",
                audit_all_modules=True,
            )
            mock_result.config = config
            mock_result.timestamp = datetime.now()
            mock_result.test_results = []
            mock_result.race_safety = None
            mock_result.test_isolation = None
            mock_result.mypy_acceptance = None
            mock_result.test_quality = None
            mock_result.audit_results = {}
            mock_result.flaky_modules = []

            # Don't pass output_dir argument
            saved_path = generator.save_report(mock_result)

            assert str(saved_path).startswith(str(config_output_dir))