"""Unit tests for error_handler module (AC-05.1, AC-05.2, AC-05.4)."""

from contextlib import suppress
from pathlib import Path

from opencode_pipelines.core.utils.error_handler import (
    IssueEntry,
    UnsolvableIssuesReport,
    handle_exceeded_retry_limit,
)


class TestIssueEntryDataclass:
    """Test cases for IssueEntry dataclass structure (AC-05.1)."""

    def test_issue_entry_required_fields(self) -> None:
        """Verify IssueEntry has required fields with correct values."""
        entry = IssueEntry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file.py",
        )

        assert entry.category == "retry_exhausted"
        assert entry.priority == "low"
        assert entry.file == "/path/to/file.py"

    def test_issue_entry_optional_fields_defaults(self) -> None:
        """Verify IssueEntry optional fields have correct defaults."""
        entry = IssueEntry(
            category="type_error",
            priority="high",
            file="/path/to/another.py",
        )

        assert entry.line is None
        assert entry.description == ""
        assert entry.reason == ""
        assert entry.fix_strategy == ""
        assert entry.future_mode is None
        assert entry.escalation_path is None

    def test_issue_entry_all_fields(self) -> None:
        """Verify IssueEntry accepts all optional fields."""
        entry = IssueEntry(
            category="type_error",
            priority="high",
            file="/path/to/file.py",
            line=42,
            description="Type annotation failed",
            reason="Circular dependency detected",
            fix_strategy="manual_review",
            future_mode="ai_assisted_fix",
            escalation_path="team_lead_review",
        )

        assert entry.line == 42
        assert entry.description == "Type annotation failed"
        assert entry.reason == "Circular dependency detected"
        assert entry.fix_strategy == "manual_review"
        assert entry.future_mode == "ai_assisted_fix"
        assert entry.escalation_path == "team_lead_review"


class TestUnsolvableIssuesReport:
    """Test cases for UnsolvableIssuesReport class (AC-05.1)."""

    def test_report_initialization(self) -> None:
        """Verify report initializes with empty entries list."""
        report = UnsolvableIssuesReport()

        assert isinstance(report.entries, list)
        assert len(report.entries) == 0

    def test_add_entry_single(self) -> None:
        """Verify add_entry adds single entry to list."""
        report = UnsolvableIssuesReport()

        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file.py",
        )

        assert len(report.entries) == 1

    def test_add_entry_with_all_fields(self) -> None:
        """Verify add_entry stores all fields correctly."""
        report = UnsolvableIssuesReport()

        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file.py",
            line=42,
            description="Test description",
            reason="Test reason",
            fix_strategy="conservative_review",
            future_mode=None,
            escalation_path=None,
        )

        entry = report.entries[0]
        assert isinstance(entry, IssueEntry)
        assert entry.category == "retry_exhausted"
        assert entry.priority == "low"
        assert entry.file == "/path/to/file.py"
        assert entry.line == 42
        assert entry.description == "Test description"
        assert entry.reason == "Test reason"
        assert entry.fix_strategy == "conservative_review"

    def test_add_entry_multiple(self) -> None:
        """Verify add_entry can be called multiple times."""
        report = UnsolvableIssuesReport()

        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file1.py",
        )
        report.add_entry(
            category="type_error",
            priority="high",
            file="/path/to/file2.py",
        )

        assert len(report.entries) == 2
        assert report.entries[0].category == "retry_exhausted"
        assert report.entries[1].category == "type_error"


class TestWriteToFile:
    """Test cases for write_to_file method (AC-05.4)."""

    def test_write_to_file_creates_markdown(self, tmp_path: Path) -> None:
        """Verify write_to_file creates markdown file."""
        report = UnsolvableIssuesReport()
        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file.py",
        )

        output_path = tmp_path / "test_report.md"
        report.write_to_file(str(output_path))

        assert output_path.exists(), "Output markdown file not created"

    def test_write_to_file_header(self, tmp_path: Path) -> None:
        """Verify write_to_file includes correct header."""
        report = UnsolvableIssuesReport()
        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file.py",
        )

        output_path = tmp_path / "test_report.md"
        report.write_to_file(str(output_path))

        content = output_path.read_text()
        assert "# Unsolvable Issues Report" in content, "Missing header"

    def test_write_to_file_timestamp(self, tmp_path: Path) -> None:
        """Verify write_to_file includes timestamp."""
        report = UnsolvableIssuesReport()
        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file.py",
        )

        output_path = tmp_path / "test_report.md"
        report.write_to_file(str(output_path))

        content = output_path.read_text()
        assert "Generated:" in content, "Missing timestamp"

    def test_write_to_file_entry_count(self, tmp_path: Path) -> None:
        """Verify write_to_file includes entry count."""
        report = UnsolvableIssuesReport()
        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file.py",
        )

        output_path = tmp_path / "test_report.md"
        report.write_to_file(str(output_path))

        content = output_path.read_text()
        assert "**Total Entries:** 1" in content, "Missing entry count"

    def test_write_to_file_all_fields(self, tmp_path: Path) -> None:
        """Verify write_to_file includes all required fields."""
        report = UnsolvableIssuesReport()
        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file.py",
            line=42,
            description="Test entry for validation",
            reason="Fix attempts introduced regressions",
            fix_strategy="conservative_review",
        )

        output_path = tmp_path / "test_report.md"
        report.write_to_file(str(output_path))

        content = output_path.read_text()

        required_fields: list[str] = [
            "# Unsolvable Issues Report",
            "Generated:",
            "**Total Entries:** 1",
            "**Category:** retry_exhausted",
            "**Priority:** low",
            "**File**: `/path/to/file.py`",
            "**Line**: 42",
            "**Description**: Test entry for validation",
            "**Reason**: Fix attempts introduced regressions",
            "**Fix Strategy**: conservative_review",
        ]

        for field in required_fields:
            assert field in content, f"Missing required field: {field}"


class TestHandleExceededRetryLimit:
    """Test cases for handle_exceeded_retry_limit function (AC-05.2)."""

    def test_handle_exceeded_retry_limit_creates_report(self, tmp_path: Path) -> None:
        """Verify function creates UNSOLVABLE_ISSUES.md report."""
        # Clean up any existing file in temp path first
        existing = tmp_path / "UNSOLVABLE_ISSUES.md"
        with suppress(OSError):
            existing.unlink(missing_ok=True)

        test_file = Path("/path/to/file.py")
        handle_exceeded_retry_limit(test_file, output_dir=str(tmp_path))

        report_path = tmp_path / "UNSOLVABLE_ISSUES.md"
        assert report_path.exists(), "UNSOVLABLE_ISSUES.md not created"

    def test_handle_exceeded_retry_limit_uses_retry_exhausted_category(
        self, tmp_path: Path
    ) -> None:
        """Verify function uses retry_exhausted category."""
        test_file = Path("/path/to/file.py")
        handle_exceeded_retry_limit(test_file, output_dir=str(tmp_path))

        report_path = tmp_path / "UNSOLVABLE_ISSUES.md"
        content = report_path.read_text()

        assert "**Category:** retry_exhausted" in content, (
            f"Missing retry_exhausted category. Content: {content}"
        )

    def test_handle_exceeded_retry_limit_uses_low_priority(
        self, tmp_path: Path
    ) -> None:
        """Verify function uses low priority."""
        test_file = Path("/path/to/file.py")
        handle_exceeded_retry_limit(test_file, output_dir=str(tmp_path))

        report_path = tmp_path / "UNSOLVABLE_ISSUES.md"
        content = report_path.read_text()

        assert "**Priority:** low" in content, (
            f"Missing low priority. Content: {content}"
        )

    def test_handle_exceeded_retry_limit_uses_conservative_review(
        self, tmp_path: Path
    ) -> None:
        """Verify function uses conservative_review fix strategy."""
        test_file = Path("/path/to/file.py")
        handle_exceeded_retry_limit(test_file, output_dir=str(tmp_path))

        report_path = tmp_path / "UNSOLVABLE_ISSUES.md"
        content = report_path.read_text()

        assert "**Fix Strategy**: conservative_review" in content, (
            f"Missing fix strategy. Content: {content}"
        )


class TestIntegration:
    """Integration tests for error handling workflow."""

    def test_full_workflow(self, tmp_path: Path) -> None:
        """Verify complete error handling workflow from entry to report."""
        # Step 1: Create report and add entries manually
        report = UnsolvableIssuesReport()
        report.add_entry(
            category="retry_exhausted",
            priority="low",
            file="/path/to/file1.py",
            description="File exceeded max retry limit (3)",
            reason="Fix attempts introduced regressions or discovered unresolvable dependencies",
            fix_strategy="conservative_review",
        )

        # Step 2: Use handle_exceeded_retry_limit function
        test_file = Path("/path/to/file2.py")
        handle_exceeded_retry_limit(test_file, output_dir=str(tmp_path))

        # Verify both reports exist
        manual_report_path = tmp_path / "manual_report.md"
        report.write_to_file(str(manual_report_path))

        assert manual_report_path.exists()
        assert (tmp_path / "UNSOLVABLE_ISSUES.md").exists()

    def test_empty_report_write(self, tmp_path: Path) -> None:
        """Verify write_to_file works with empty entries list."""
        report = UnsolvableIssuesReport()

        output_path = tmp_path / "empty_report.md"
        report.write_to_file(str(output_path))

        assert output_path.exists()
        content = output_path.read_text()

        assert "# Unsolvable Issues Report" in content
        assert "**Total Entries:** 0" in content
