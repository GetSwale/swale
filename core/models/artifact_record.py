"""Generic artifact metadata structure, reusable across all pipelines."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=False)
class ArtifactRecord:
    """Generic artifact metadata structure, reusable across all pipelines.

    This is the canonical definition. blueprint_implementer can subclass
    if it needs AC-specific fields (see BlueprintArtifactRecord).

    Attributes:
        artifact_id: Unique identifier for the artifact
        artifact_type: Category of artifact (e.g., "test_file", "utility_class")
        source_subtask: Optional subtask that created this artifact
        file_path: Optional path to the artifact file
        validation_status: Current validation state (PASS/FAIL/PENDING)
        validated_at: ISO timestamp when validation passed
        dependencies: List of other artifact IDs this one depends on
        description: Human-readable summary
    """

    artifact_id: str
    artifact_type: str
    source_subtask: str | None = None
    file_path: str | None = None
    validation_status: str = "PENDING"  # PASS, FAIL, or PENDING
    validated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    dependencies: list[str] = field(default_factory=list)
    description: str = ""

    def to_dict(self) -> dict[str, object]:
        """Convert record to dictionary for JSON serialization.

        Returns:
            Dictionary with all artifact fields, Path objects converted to strings
        """
        return {
            "artifact_id": self.artifact_id,
            "artifact_type": self.artifact_type,
            "source_subtask": self.source_subtask or "",
            "file_path": self.file_path or "",
            "validation_status": self.validation_status,
            "validated_at": self.validated_at,
            "dependencies": list(self.dependencies),  # Copy to prevent mutation
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "ArtifactRecord":
        """Create record from dictionary (JSON deserialization).

        Args:
            data: Dictionary containing artifact fields

        Returns:
            ArtifactRecord instance with values from dictionary

        Notes:
            Uses sensible defaults for missing fields to ensure robustness
        """
        deps_data = data.get("dependencies", [])
        if isinstance(deps_data, list):
            dependencies_list: list[str] = [str(d) for d in deps_data]
        else:
            dependencies_list = []

        source_subtask_val = data.get("source_subtask")
        file_path_val = data.get("file_path")
        
        return cls(
            artifact_id=str(data.get("artifact_id", "")),
            artifact_type=str(data.get("artifact_type", "")),
            source_subtask=str(source_subtask_val) if source_subtask_val else None,
            file_path=str(file_path_val) if file_path_val else None,
            validation_status=str(data.get("validation_status", "PENDING")),
            validated_at=str(
                data.get("validated_at", datetime.now().isoformat())
            ),
            dependencies=dependencies_list,
            description=str(data.get("description", "")),
        )

    # Immutability pattern - return new instance with modified field
    def with_validation_status(self, status: str) -> "ArtifactRecord":
        """Return new record with updated validation status.

        Args:
            status: New validation status (PASS/FAIL/PENDING)

        Returns:
            New ArtifactRecord instance with updated status
        """
        return ArtifactRecord(
            artifact_id=self.artifact_id,
            artifact_type=self.artifact_type,
            source_subtask=self.source_subtask,
            file_path=self.file_path,
            validation_status=status,
            validated_at=self.validated_at,
            dependencies=list(self.dependencies),
            description=self.description,
        )

    def with_dependencies(self, deps: list[str]) -> "ArtifactRecord":
        """Return new record with updated dependencies.

        Args:
            deps: New list of dependency artifact IDs

        Returns:
            New ArtifactRecord instance with updated dependencies
        """
        return ArtifactRecord(
            artifact_id=self.artifact_id,
            artifact_type=self.artifact_type,
            source_subtask=self.source_subtask,
            file_path=self.file_path,
            validation_status=self.validation_status,
            validated_at=self.validated_at,
            dependencies=list(deps),
            description=self.description,
        )