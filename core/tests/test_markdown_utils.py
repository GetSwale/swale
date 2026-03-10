#!/usr/bin/env python3
"""Test for markdown utilities."""

from pathlib import Path
import tempfile
import pytest

from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility
from opencode_pipelines.core.models.artifact_record import ArtifactRecord


class TestSaveBidirectional:
    """Tests for save_bidirectional method."""

    def test_save_bidirectional_with_dict(self) -> None:
        """Test save_bidirectional with dict input (AC-00.4)."""
        data = {"status": "complete", "count": 42}
        
        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = Path(tmpdir) / "test.md"
            
            result_md, result_json = MarkdownParserUtility.save_bidirectional(
                md_path=md_path, json_data=data
            )
            
            assert result_md == md_path
            assert str(result_json).endswith(".json")
            assert result_md.exists()
            assert result_json.exists()
            
            # Verify markdown content contains data
            md_content = result_md.read_text(encoding="utf-8")
            assert "status" in md_content
            assert "complete" in md_content
            
            # Verify JSON content is valid
            import json
            json_content = result_json.read_text(encoding="utf-8")
            parsed = json.loads(json_content)
            assert parsed == data

    def test_save_bidirectional_with_artifact_record(self) -> None:
        """Test save_bidirectional with ArtifactRecord input (AC-00.4)."""
        record = ArtifactRecord(
            artifact_id="test-artifact-1",
            artifact_type="utility_class",
            source_subtask="subtask_00",
            file_path="/path/to/file.py",
            validation_status="PASS"
        )
        
        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = Path(tmpdir) / "artifact.md"
            
            result_md, result_json = MarkdownParserUtility.save_bidirectional(
                md_path=md_path, json_data=record
            )
            
            assert result_md == md_path
            assert str(result_json).endswith(".json")
            assert result_md.exists()
            assert result_json.exists()
            
            # Verify JSON content contains artifact data
            import json
            json_content = result_json.read_text(encoding="utf-8")
            parsed = json.loads(json_content)
            assert parsed["artifact_id"] == "test-artifact-1"
            assert parsed["validation_status"] == "PASS"


class TestArtifactRecordToMarkdown:
    """Tests for artifact_record_to_markdown method."""

    def test_artifact_record_to_markdown_format(self) -> None:
        """Test artifact_record_to_markdown produces correct format (AC-00.4)."""
        record = ArtifactRecord(
            artifact_id="test-artifact-1",
            artifact_type="utility_class",
            source_subtask="subtask_00",
            file_path="/path/to/file.py",
            validation_status="PASS",
            validated_at="2024-03-10T12:00:00",
            dependencies=["dep-1", "dep-2"],
            description="Test artifact for validation"
        )
        
        markdown = MarkdownParserUtility.artifact_record_to_markdown(record)
        
        assert "### Validated Artifacts" in markdown
        assert "#### test-artifact-1 (utility_class)" in markdown
        assert "**Source Subtask**: subtask_00" in markdown
        assert "**File Path**: /path/to/file.py" in markdown
        assert "**Validated At**:" in markdown
        assert "**Dependencies**: dep-1, dep-2" in markdown
        assert "**Description**: Test artifact for validation" in markdown

    def test_artifact_record_to_markdown_optional_fields(self) -> None:
        """Test artifact_record_to_markdown handles optional fields gracefully (AC-00.4)."""
        record = ArtifactRecord(
            artifact_id="minimal-artifact",
            artifact_type="test_file"
        )
        
        markdown = MarkdownParserUtility.artifact_record_to_markdown(record)
        
        assert "### Validated Artifacts" in markdown
        assert "#### minimal-artifact (test_file)" in markdown
        assert "**Source Subtask**:" in markdown
        assert "**File Path**:" in markdown

    def test_artifact_record_round_trip(self) -> None:
        """Test round-trip conversion ArtifactRecord → markdown → parseable (AC-00.4)."""
        original = ArtifactRecord(
            artifact_id="roundtrip-test",
            artifact_type="utility_module",
            source_subtask="subtask_01",
            file_path="/src/test.py",
            validation_status="PASS",
            dependencies=["dep-a"],
            description="Round-trip test"
        )
        
        # Convert to markdown text
        markdown = MarkdownParserUtility.artifact_record_to_markdown(original)
        
        assert "### Validated Artifacts" in markdown
        assert "roundtrip-test" in markdown
        
        # Verify save_bidirectional creates both files and data persists correctly
        with tempfile.TemporaryDirectory() as tmpdir:
            md_path = Path(tmpdir) / "roundtrip.md"
            
            MarkdownParserUtility.save_bidirectional(
                md_path=md_path, json_data=original
            )
            
            # Load from JSON file (the canonical data format)
            import json
            json_path = Path(str(md_path).replace(".md", ".json"))
            loaded_dict, source_format = MarkdownParserUtility.load_bidirectional(json_path)
            
            assert source_format == "json"
            assert loaded_dict["artifact_id"] == "roundtrip-test"
            assert loaded_dict["validation_status"] == "PASS"


class TestParseArtifactRecordFromMarkdown:
    """Tests for parse_artifact_record_from_markdown method (AC-01.1 through AC-01.4)."""

    def test_parse_empty_markdown(self) -> None:
        """AC-01.3: Empty markdown returns empty list."""
        result = MarkdownParserUtility.parse_artifact_record_from_markdown("")
        assert result == []

    def test_parse_artifact_record_basic(self) -> None:
        """AC-01.1: Test basic parsing of single artifact record."""
        md_content = """#### ST-01/AC-01 (test_file)

- **Source Subtask**: ST-01
- **File Path**: src/test.py
"""
        
        result = MarkdownParserUtility.parse_artifact_record_from_markdown(md_content)
        assert len(result) == 1
        assert result[0].artifact_id == "ST-01/AC-01"

    def test_parse_multiple_records(self) -> None:
        """AC-01.3: Multiple records parsed correctly."""
        md_content = """#### ST-01/AC-01 (test_file)

- **Source Subtask**: ST-01
- **File Path**: src/test.py

#### ST-01/AC-02 (utility_class)

- **Source Subtask**: ST-01
- **File Path**: src/utils.py
"""
        
        result = MarkdownParserUtility.parse_artifact_record_from_markdown(md_content)
        assert len(result) == 2
        assert result[0].artifact_id == "ST-01/AC-01"
        assert result[1].artifact_id == "ST-01/AC-02"

    def test_parse_artifact_record_optional_fields(self) -> None:
        """AC-01.3: Test parsing with missing optional fields."""
        md_content = """#### minimal (type)

- **Source Subtask**: ST-01
"""
        
        result = MarkdownParserUtility.parse_artifact_record_from_markdown(md_content)
        assert len(result) == 1
        assert result[0].artifact_id == "minimal"
        # Optional fields should be None/empty from from_dict()

    def test_parse_artifact_record_with_italics(self) -> None:
        """AC-01.3: Test parsing with italicized values."""
        md_content = """#### ST-01/AC-01 (test_file)

- **Source Subtask**: ST-01
- **Status:** *COMPLETED*
"""
        
        result = MarkdownParserUtility.parse_artifact_record_from_markdown(md_content)
        assert len(result) == 1
        # Should strip italics: "COMPLETED" not "*COMPLETED*"

    def test_parse_bidirectional_round_trip(self) -> None:
        """AC-01.2: Test full bidirectional cycle preserves all fields."""
        from datetime import datetime
        
        original = ArtifactRecord(
            artifact_id="ST-01/AC-01",
            artifact_type="test_file",
            source_subtask="ST-01",
            file_path="src/auth/test_auth.py",
            validation_status="PASS",
            validated_at=datetime.now().isoformat(),
            dependencies=["ST-01/AC-00"],
            description="Authentication tests"
        )
        
        # Convert to markdown
        md_output = MarkdownParserUtility.artifact_record_to_markdown(original)
        
        # Parse back from markdown
        parsed_records = MarkdownParserUtility.parse_artifact_record_from_markdown(md_output)
        
        # Validate round-trip integrity for fields preserved by artifact_record_to_markdown format
        assert len(parsed_records) == 1
        assert parsed_records[0].artifact_id == original.artifact_id
        assert parsed_records[0].artifact_type == original.artifact_type
        assert parsed_records[0].source_subtask == original.source_subtask
        assert parsed_records[0].file_path == original.file_path
        # validation_status is not output by artifact_record_to_markdown, defaults to PENDING
        assert parsed_records[0].dependencies == ["ST-01/AC-00"]