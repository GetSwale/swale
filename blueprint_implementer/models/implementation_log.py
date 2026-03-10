"""Extended artifact record for IMPLEMENTATION-LOG entries."""

from dataclasses import dataclass, field

from opencode_pipelines.core.models.artifact_record import ArtifactRecord


@dataclass(frozen=False)
class ImplementationArtifactRecord(ArtifactRecord):
    """Extended artifact record for IMPLEMENTATION-LOG entries.

    SRP: Extends core ArtifactRecord with implementation-tracking fields.
    Core ArtifactRecord remains generic and reusable across pipelines.

    Attributes:
        timestamp: ISO-8601 timestamp when record was created (Gate 4 validation time).
        subtask_slug: Subtask identifier (e.g., "ST-03.subtask_00").
        files_created: List of file paths created by agent implementation.
        files_modified: List of file paths modified by agent implementation.
        classes_added: List of class/dataclass/enum names added to codebase.
        methods_added: List of method/function names added to codebase.
        tests_added: List of test functions added, with file path and function name.

    Example:
        >>> record = ImplementationArtifactRecord(
        ...     artifact_id="test",
        ...     artifact_type="test_file",
        ...     timestamp="2026-03-07T14:30:00Z",
        ...     subtask_slug="ST-03.subtask_00",
        ...     files_created=["file.py"],
        ... )
    """

    timestamp: str = ""
    """ISO-8601 timestamp when record was created (Gate 4 validation time)."""

    subtask_slug: str = ""
    """Subtask identifier (e.g., "ST-03.subtask_00")."""

    files_created: list[str] = field(default_factory=list)
    """List of file paths created by agent implementation."""

    files_modified: list[str] = field(default_factory=list)
    """List of file paths modified by agent implementation."""

    classes_added: list[str] = field(default_factory=list)
    """List of class/dataclass/enum names added to codebase."""

    methods_added: list[str] = field(default_factory=list)
    """List of method/function names added to codebase."""

    tests_added: list[dict[str, str]] = field(default_factory=list)
    """List of test functions added, with file path and function name.

    Example:
        [
            {"file": "test_models.py", "function": "test_priority_high_less_than_medium"},
            ...
        ]
    """
