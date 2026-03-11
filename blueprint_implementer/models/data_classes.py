"""Foundational data classes for blueprint parser.

Implements CanonicalACID, BlueprintAC, TestMapping, ProgressTracker, SignoffSection, SignoffItem, and BlueprintParseResult as specified in
04-blueprint-parser.subtask_00.foundational_data_classes_and_ac_id_normalization.md
"""

from dataclasses import dataclass, field
from pathlib import Path
import re

AC_ID_PATTERN = re.compile(r"^AC-(\d+)[.\-]([A-Z0-9]+)$")


@dataclass(frozen=True)
class CanonicalACID:
    """Normalized AC identifier for consistent comparison.

    SRP: This class focuses solely on AC ID normalization and parsing.
    All supported formats (AC-00.1, AC-0.A, AC-00-A, etc.) are normalized
    to a canonical form with prefix as int and suffix preserved exactly.
    """

    prefix: int
    """First number from AC ID (leading zeros removed)."""

    suffix: str
    """Second part of AC ID (preserved exactly as provided)."""

    def __str__(self) -> str:
        """Return normalized string representation."""
        return f"AC-{self.prefix}.{self.suffix}"

    @classmethod
    def from_string(cls, ac_id_str: str) -> "CanonicalACID":
        """Parse AC ID string into canonical form.

        Supports formats: AC-00.1, AC-0.A, AC-00.A, AC-00-A, etc.
        Raises ValueError if format is invalid.

        Args:
            ac_id_str: String representation of AC ID (e.g., "AC-00.1").

        Returns:
            CanonicalACID instance with normalized prefix and suffix.

        Raises:
            ValueError: If input does not match expected AC ID pattern.
        """
        match = AC_ID_PATTERN.match(ac_id_str.strip())
        if not match:
            raise ValueError(f"Invalid AC ID format: {ac_id_str}")

        prefix = int(match.group(1))
        suffix = match.group(2)

        return cls(prefix=prefix, suffix=suffix)


@dataclass(frozen=False)
class BlueprintAC:
    """Single Acceptance Criterion with parsing state.

    SRP: This class focuses on AC identification and checkbox state only.
    Test file mappings are stored separately in TestMapping dataclass.
    """

    id: CanonicalACID
    """Normalized AC identifier for consistent comparison."""

    description: str
    """Human-readable description from ### header line."""

    marked_complete: bool
    """Current checkbox state in Progress Tracker section.

    True if marked as [x], False if [ ].
    This reflects agent's claimed completion status, not validation result.
    """

    raw_id: str
    """Original AC ID string from blueprint (before normalization)."""

    test_file_path: Path | None = None
    """Optional: Test file path discovered via discover_test_files()."""


@dataclass(frozen=False)
class TestMapping:
    """Test file and function mappings for a BlueprintAC.

    SRP: Separated from BlueprintAC to keep AC class focused on identification/state.
    This allows test associations to be discovered and updated independently during parsing.
    """

    ac_id: CanonicalACID
    """Associated AC identifier."""

    test_file_path: Path | None = None
    """Optional: Test file path if discovered in "Required Test Files" section."""

    test_function_names: list[str] = field(default_factory=list)
    """Optional: List of test function names associated with this AC."""


@dataclass(frozen=False)
class ProgressTracker:
    """Parsed Progress Tracker section from blueprint.

    SRP: Encapsulates all ACs from the Progress Tracker section with their checkbox states.
    Order matches appearance in blueprint markdown.
    """

    items: list[BlueprintAC]
    """List of ACs with their checkbox states.

    Order matches appearance in blueprint markdown.
    Each item's marked_complete reflects [x] vs [ ] state.
    """

    source_section_header: str = "## Progress Tracker"
    """Exact header text from blueprint (for reference)."""


@dataclass(frozen=False)
class SignoffItem:
    """Single sign-off checklist item.

    SRP: Represents one item in the Sign-off Checklist section.
    May optionally reference AC IDs for cascade unchecking logic.
    """

    description: str
    """Human-readable description of validation requirement."""

    marked_complete: bool
    """Current checkbox state in blueprint ([x] vs [ ])."""

    referenced_ac_ids: list[CanonicalACID] = field(default_factory=list)
    """Optional: AC IDs mentioned in this sign-off item's description.

    Used for cascade unchecking logic (see 11-signoff-cascade.md).
    """


@dataclass(frozen=False)
class SignoffSection:
    """Parsed Sign-off Checklist section from blueprint.

    SRP: Encapsulates all items from the Sign-off Checklist section.
    Each item may reference AC IDs for cascade logic.
    """

    items: list[SignoffItem]
    """List of sign-off checklist items with checkbox states."""

    source_section_header: str = "## Sign-off Checklist"
    """Exact header text from blueprint (for reference)."""


@dataclass(frozen=False)
class BlueprintImplementerMetadata:
    """Domain-specific metadata for blueprint implementer pipeline.

    SRP: Encapsulates completion statistics for the orchestration pipeline.
    Used by RunNextSubtaskAgentStep and ReportStep to track implementation progress.

    Attributes:
        total_subtasks: Total number of subtasks discovered in target directory
        completed: Number of successfully completed subtasks
        failures: Number of failed subtasks after max retries exceeded
    """

    total_subtasks: int = 0
    """Total count of ST-* blueprints found."""

    completed: int = 0
    """Count of subtasks that passed all gates."""

    failures: int = 0
    """Count of subtasks that failed after max retries."""
