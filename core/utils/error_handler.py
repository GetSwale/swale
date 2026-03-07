"""Error handling and retry exhaustion reporting for type annotation loop."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=False)
class IssueEntry:
    """Single entry in unsolvable issues report."""

    category: str
    priority: str  # "high", "medium", "low"
    file: str
    line: int | None = None
    description: str = ""
    reason: str = ""
    fix_strategy: str = ""
    future_mode: str | None = None
    escalation_path: str | None = None


class UnsolvableIssuesReport:
    """Tracks and reports unsolvable issues from type annotation loop."""

    def __init__(self) -> None:
        self.entries: list[IssueEntry] = []

    def add_entry(
        self,
        category: str,
        priority: str,
        file: str,
        line: int | None = None,
        description: str = "",
        reason: str = "",
        fix_strategy: str = "",
        future_mode: str | None = None,
        escalation_path: str | None = None,
    ) -> None:
        """Add an unsolvable issue entry.

        Args:
            category: Issue category (e.g., "retry_exhausted", "type_error")
            priority: Priority level ("high", "medium", "low")
            file: File path where issue occurred
            line: Optional line number if applicable
            description: Brief description of the issue
            reason: Detailed explanation of why fix failed
            fix_strategy: Suggested manual fix strategy
            future_mode: Future automation mode that could handle this
            escalation_path: Human review escalation path
        """
        entry = IssueEntry(
            category=category,
            priority=priority,
            file=file,
            line=line,
            description=description,
            reason=reason,
            fix_strategy=fix_strategy,
            future_mode=future_mode,
            escalation_path=escalation_path,
        )
        self.entries.append(entry)

    def write_to_file(self, output_path: str = "UNSOLVABLE_ISSUES.md") -> None:
        """Write report to markdown file.

        Args:
            output_path: Path to output markdown file (default: UNSOLVABLE_ISSUES.md)
        """
        lines: list[str] = []
        lines.append("# Unsolvable Issues Report")
        lines.append("")
        lines.append(f"Generated: {datetime.now().isoformat()}")
        lines.append("")
        lines.append(f"**Total Entries:** {len(self.entries)}")
        lines.append("")

        for i, entry in enumerate(self.entries, 1):
            lines.append(f"## Entry #{i}")
            lines.append("")
            lines.append(f"- **Category:** {entry.category}")
            lines.append(f"- **Priority:** {entry.priority}")
            lines.append(f"- **File**: `{entry.file}`")

            if entry.line:
                lines.append(f"- **Line**: {entry.line}")

            if entry.description:
                lines.append(f"- **Description**: {entry.description}")

            if entry.reason:
                lines.append(f"- **Reason**: {entry.reason}")

            if entry.fix_strategy:
                lines.append(f"- **Fix Strategy**: {entry.fix_strategy}")

            if entry.future_mode:
                lines.append(f"- **Future Mode:** {entry.future_mode}")

            if entry.escalation_path:
                lines.append(f"- **Escalation Path:** {entry.escalation_path}")

            lines.append("")

        Path(output_path).write_text("\n".join(lines))


def handle_exceeded_retry_limit(file_path: Path, output_dir: str | None = None) -> None:
    """Log files that exceeded max retry limit.

    Creates or appends to UNSOLVABLE_ISSUES.md report with categorized entry.

    Args:
        file_path: Path to file that exceeded max retries
        output_dir: Optional directory for output file (default: current working directory)
    """
    unsolvable_report = UnsolvableIssuesReport()

    unsolvable_report.add_entry(
        category="retry_exhausted",
        priority="low",
        file=str(file_path),
        line=None,
        description=f"File {file_path.name} exceeded max retry limit (3)",
        reason="Fix attempts introduced regressions or discovered unresolvable dependencies",
        fix_strategy="conservative_review",
        future_mode=None,
        escalation_path=None,
    )

    if output_dir:
        output_path = str(Path(output_dir) / "UNSOLVABLE_ISSUES.md")
    else:
        output_path = "UNSOLVABLE_ISSUES.md"

    unsolvable_report.write_to_file(output_path)
