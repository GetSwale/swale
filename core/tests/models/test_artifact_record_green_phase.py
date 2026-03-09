"""RED Phase Tests for ArtifactRecord - These should FAIL initially in TDD cycle."""

import pytest
from datetime import datetime


class TestArtifactRecord:
    """RED tests that define expected behavior before implementation.

    RED PHASE: All tests below SHOULD FAIL because ArtifactRecord doesn't exist yet.
    This defines what the implementation MUST support.
    """

    def test_basic_creation(self) -> None:
        """RED: Verify ArtifactRecord can be instantiated with required fields."""
        # Import will fail initially - this is EXPECTED in RED phase
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        record = ArtifactRecord(
            artifact_id="test-001",
            artifact_type="test_file",
            source_subtask="ST-03.subtask_00",
            file_path="src/test.py",
            validation_status="PASS"
        )

        assert record.artifact_id == "test-001"
        assert record.validation_status == "PASS"

    def test_default_validated_at(self) -> None:
        """RED: Verify validated_at defaults to current timestamp."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        before = datetime.now()
        record = ArtifactRecord(
            artifact_id="test-002",
            artifact_type="utility_class"
        )
        after = datetime.now()

        assert before <= datetime.fromisoformat(record.validated_at) <= after

    def test_default_dependencies_empty_list(self) -> None:
        """RED: Verify dependencies defaults to empty list."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        record = ArtifactRecord(
            artifact_id="test-003",
            artifact_type="api_endpoint"
        )

        assert record.dependencies == []

    def test_to_dict_serialization(self) -> None:
        """RED: Verify to_dict() produces serializable dictionary."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        record = ArtifactRecord(
            artifact_id="test-004",
            artifact_type="database_schema",
            dependencies=["dep-1", "dep-2"],
            description="Test schema"
        )

        data = record.to_dict()

        assert isinstance(data, dict)
        assert "artifact_id" in data
        assert "dependencies" in data
        assert data["artifact_id"] == "test-004"

    def test_from_dict_deserialization(self) -> None:
        """RED: Verify from_dict() reconstructs ArtifactRecord correctly."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        data = {
            "artifact_id": "test-005",
            "artifact_type": "config_file",
            "source_subtask": "ST-04.subtask_01",
            "file_path": "config.yaml",
            "validation_status": "PENDING",
            "validated_at": "2026-03-09T10:00:00Z",
            "dependencies": [],
            "description": "Config file"
        }

        record = ArtifactRecord.from_dict(data)

        assert record.artifact_id == "test-005"
        assert record.file_path == "config.yaml"
        assert record.source_subtask == "ST-04.subtask_01"

    def test_from_dict_uses_defaults_for_missing_fields(self) -> None:
        """GREEN: Verify from_dict() uses sensible defaults for missing fields."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        minimal_data = {
            "artifact_id": "test-006",
            "artifact_type": "documentation"
        }

        record = ArtifactRecord.from_dict(minimal_data)

        assert record.source_subtask is None  # Optional field defaults to None
        assert record.validation_status == "PENDING"  # Default status

    def test_validation_status_enforcement(self) -> None:
        """RED: Verify validation_status accepts only valid values."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        for status in ["PASS", "FAIL", "PENDING"]:
            record = ArtifactRecord(
                artifact_id=f"test-{status}",
                artifact_type="test",
                validation_status=status
            )
            assert record.validation_status == status

    def test_immutability_via_with_methods(self) -> None:
        """RED: Verify replacement methods return new instances (immutability pattern)."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        record1 = ArtifactRecord(
            artifact_id="test-007",
            artifact_type="class"
        )

        # Create modified copy using with_* method - test will fail until implemented
        record2 = record1.with_validation_status("FAIL")

        assert record1 is not record2  # Must be different instances
        assert record1.validation_status == "PENDING"
        assert record2.validation_status == "FAIL"

    def test_with_dependencies_method(self) -> None:
        """RED: Verify with_dependencies returns new instance."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        record1 = ArtifactRecord(
            artifact_id="test-008",
            artifact_type="class"
        )

        record2 = record1.with_dependencies(["dep-a", "dep-b"])

        assert record1 is not record2
        assert record1.dependencies == []
        assert record2.dependencies == ["dep-a", "dep-b"]

    def test_to_dict_copies_dependencies(self) -> None:
        """RED: Verify to_dict() returns copy of dependencies list."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        original_deps = ["dep-1"]
        record = ArtifactRecord(
            artifact_id="test-009",
            artifact_type="class",
            dependencies=original_deps
        )

        data = record.to_dict()
        data["dependencies"].append("dep-2")  # Mutate returned dict

        assert "dep-2" not in record.dependencies  # Original unchanged

    def test_empty_description_default(self) -> None:
        """RED: Verify description defaults to empty string."""
        from opencode_pipelines.core.models.artifact_record import ArtifactRecord
        
        record = ArtifactRecord(
            artifact_id="test-010",
            artifact_type="class"
        )

        assert record.description == ""


# RED PHASE NOTES:
# ==================
# Run these tests BEFORE implementation - they SHOULD ALL FAIL initially.
# This confirms the tests are actually testing something new.
# 
# Command to run RED phase:
# ddev exec python3 -m pytest core/tests/models/test_artifact_record.py::TestArtifactRecord -v --tb=short
# 
# Expected result: All tests fail with ImportError (module doesn't exist yet) or AttributeError