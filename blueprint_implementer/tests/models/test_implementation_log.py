"""Tests for ImplementationArtifactRecord model."""

from opencode_pipelines.blueprint_implementer.models.implementation_log import (
    ImplementationArtifactRecord,
)


def test_implementation_artifact_record_extends_core_artifact_record() -> None:
    """AC-04.A: ImplementationArtifactRecord extends core ArtifactRecord."""
    from opencode_pipelines.core.models.artifact_record import ArtifactRecord

    assert issubclass(ImplementationArtifactRecord, ArtifactRecord)


def test_implementation_artifact_record_has_required_fields() -> None:
    """AC-04.A: ImplementationArtifactRecord has timestamp, subtask_slug fields."""
    record = ImplementationArtifactRecord(
        artifact_id="test",
        artifact_type="test_file",
        timestamp="2026-03-07T14:30:00Z",
        subtask_slug="ST-03.subtask_00",
    )

    assert record.timestamp == "2026-03-07T14:30:00Z"
    assert record.subtask_slug == "ST-03.subtask_00"


def test_implementation_artifact_record_default_lists() -> None:
    """AC-04.A: ImplementationArtifactRecord initializes empty lists correctly."""
    record = ImplementationArtifactRecord(
        artifact_id="test",
        artifact_type="test_file",
        timestamp="2026-03-07T14:30:00Z",
        subtask_slug="ST-03.subtask_00",
    )

    assert record.files_created == []
    assert record.files_modified == []
    assert record.classes_added == []
    assert record.methods_added == []
    assert record.tests_added == []


def test_implementation_artifact_record_with_all_fields() -> None:
    """AC-04.A: ImplementationArtifactRecord accepts all fields including lists."""
    record = ImplementationArtifactRecord(
        artifact_id="test",
        artifact_type="test_file",
        timestamp="2026-03-07T14:30:00Z",
        subtask_slug="ST-03.subtask_00",
        files_created=["file1.py", "file2.py"],
        files_modified=["file3.py"],
        classes_added=["TestClass"],
        methods_added=["test_method"],
        tests_added=[{"file": "test_file.py", "function": "test_example"}],
    )

    assert record.files_created == ["file1.py", "file2.py"]
    assert record.files_modified == ["file3.py"]
    assert record.classes_added == ["TestClass"]
    assert record.methods_added == ["test_method"]
    assert len(record.tests_added) == 1
    assert record.tests_added[0]["function"] == "test_example"


def test_implementation_artifact_record_can_be_modified() -> None:
    """AC-04.A: ImplementationArtifactRecord is mutable (frozen=False)."""
    record = ImplementationArtifactRecord(
        artifact_id="test",
        artifact_type="test_file",
        timestamp="2026-03-07T14:30:00Z",
        subtask_slug="ST-03.subtask_00",
    )

    record.files_created.append("new_file.py")
    assert "new_file.py" in record.files_created
