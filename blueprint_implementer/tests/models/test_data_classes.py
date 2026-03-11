"""Test suite for foundational data classes.

TDD: Red phase - failing tests before implementation.
Tests cover all ACs from 04-blueprint-parser.subtask_00.foundational_data_classes_and_ac_id_normalization.md
"""

from pathlib import Path

import pytest


class TestCanonicalACID:
    """AC-00.A: Tests for CanonicalACID class with normalization logic."""

    def test_canonical_ac_id_numeric_suffix_normalization(self) -> None:
        """AC-00.A: AC-00.1 → CanonicalACID(prefix=0, suffix='1')."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
        )

        ac_id = CanonicalACID.from_string("AC-00.1")
        assert ac_id.prefix == 0
        assert ac_id.suffix == "1"
        assert str(ac_id) == "AC-0.1"

    def test_canonical_ac_id_letter_suffix_parsing(self) -> None:
        """AC-00.A: AC-00.A → CanonicalACID(prefix=0, suffix='A')."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
        )

        ac_id = CanonicalACID.from_string("AC-00.A")
        assert ac_id.prefix == 0
        assert ac_id.suffix == "A"

    def test_canonical_ac_id_mixed_suffix_parsing(self) -> None:
        """AC-00.A: AC-03.B → CanonicalACID(prefix=3, suffix='B')."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
        )

        ac_id = CanonicalACID.from_string("AC-03.B")
        assert ac_id.prefix == 3
        assert ac_id.suffix == "B"

    def test_canonical_ac_id_dash_separator(self) -> None:
        """AC-00.A: AC-00-A → CanonicalACID(prefix=0, suffix='A')."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
        )

        ac_id = CanonicalACID.from_string("AC-00-A")
        assert ac_id.prefix == 0
        assert ac_id.suffix == "A"
        assert str(ac_id) == "AC-0.A"

    def test_canonical_ac_id_invalid_format_raises(self) -> None:
        """AC-00.A: Invalid AC ID format raises ValueError."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
        )

        with pytest.raises(ValueError):
            CanonicalACID.from_string("INVALID-ID")

    def test_canonical_ac_id_missing_prefix_raises(self) -> None:
        """AC-00.A: Missing prefix raises ValueError."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
        )

        with pytest.raises(ValueError):
            CanonicalACID.from_string("AC-.1")

    def test_canonical_ac_id_immutable(self) -> None:
        """AC-00.A: CanonicalACID is frozen (immutable)."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
        )

        ac_id = CanonicalACID.from_string("AC-00.1")
        # Test that prefix attribute cannot be modified (frozen dataclass)
        with pytest.raises(AttributeError):
            setattr(ac_id, "prefix", 5)


class TestBlueprintAC:
    """AC-00.B: Tests for BlueprintAC dataclass."""

    def test_blueprint_ac_creation(self) -> None:
        """AC-00.B: Create BlueprintAC with all required fields."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            BlueprintAC,
            CanonicalACID,
        )

        ac_id = CanonicalACID(prefix=0, suffix="1")
        blueprint_ac = BlueprintAC(
            id=ac_id,
            description="Test AC description",
            marked_complete=False,
            raw_id="AC-00.1",
        )

        assert blueprint_ac.id == ac_id
        assert blueprint_ac.description == "Test AC description"
        assert blueprint_ac.marked_complete is False
        assert blueprint_ac.raw_id == "AC-00.1"

    def test_blueprint_ac_mutable(self) -> None:
        """AC-00.B: BlueprintAC is mutable (frozen=False)."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            BlueprintAC,
            CanonicalACID,
        )

        ac_id = CanonicalACID(prefix=0, suffix="1")
        blueprint_ac = BlueprintAC(
            id=ac_id,
            description="Test AC",
            marked_complete=False,
            raw_id="AC-00.1",
        )

        blueprint_ac.marked_complete = True
        assert blueprint_ac.marked_complete is True


class TestTestMapping:
    """AC-00.C: Tests for TestMapping dataclass."""

    def test_test_mapping_default_values(self) -> None:
        """AC-00.C: TestMapping has correct default values."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
            TestMapping,
        )

        ac_id = CanonicalACID(prefix=0, suffix="1")
        mapping = TestMapping(ac_id=ac_id)

        assert mapping.ac_id == ac_id
        assert mapping.test_file_path is None
        assert mapping.test_function_names == []

    def test_test_mapping_with_values(self) -> None:
        """AC-00.C: TestMapping can be created with all values."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
            TestMapping,
        )

        ac_id = CanonicalACID(prefix=0, suffix="1")
        mapping = TestMapping(
            ac_id=ac_id,
            test_file_path=Path("tests/test_example.py"),
            test_function_names=["test_example_1", "test_example_2"],
        )

        assert mapping.ac_id == ac_id
        assert mapping.test_file_path == Path("tests/test_example.py")
        assert mapping.test_function_names == ["test_example_1", "test_example_2"]


class TestProgressTracker:
    """AC-00.D: Tests for ProgressTracker dataclass."""

    def test_progress_tracker_creation(self) -> None:
        """AC-00.D: Create ProgressTracker with list of BlueprintAC items."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            BlueprintAC,
            CanonicalACID,
            ProgressTracker,
        )

        ac_id1 = CanonicalACID(prefix=0, suffix="1")
        ac_id2 = CanonicalACID(prefix=1, suffix="A")

        blueprint_acs = [
            BlueprintAC(
                id=ac_id1,
                description="First AC",
                marked_complete=False,
                raw_id="AC-0.1",
            ),
            BlueprintAC(
                id=ac_id2,
                description="Second AC",
                marked_complete=True,
                raw_id="AC-1.A",
            ),
        ]

        tracker = ProgressTracker(items=blueprint_acs)

        assert len(tracker.items) == 2
        assert tracker.source_section_header == "## Progress Tracker"
        assert tracker.items[0].id.prefix == 0
        assert tracker.items[1].marked_complete is True


class TestSignoffSection:
    """AC-00.D: Tests for SignoffSection dataclass."""

    def test_signoff_section_creation(self) -> None:
        """AC-00.D: Create SignoffSection with list of SignoffItem."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
            SignoffItem,
            SignoffSection,
        )

        item1 = SignoffItem(
            description="Code review completed",
            marked_complete=True,
            referenced_ac_ids=[CanonicalACID(prefix=0, suffix="1")],
        )

        item2 = SignoffItem(
            description="Documentation updated",
            marked_complete=False,
            referenced_ac_ids=[],
        )

        section = SignoffSection(items=[item1, item2])

        assert len(section.items) == 2
        assert section.source_section_header == "## Sign-off Checklist"
        assert section.items[0].marked_complete is True
        assert section.items[1].marked_complete is False


class TestSignoffItem:
    """AC-00.D: Tests for SignoffItem dataclass."""

    def test_signoff_item_creation(self) -> None:
        """AC-00.D: Create SignoffItem with all fields."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            CanonicalACID,
            SignoffItem,
        )

        item = SignoffItem(
            description="Security review",
            marked_complete=False,
            referenced_ac_ids=[CanonicalACID(prefix=2, suffix="B")],
        )

        assert item.description == "Security review"
        assert item.marked_complete is False
        assert len(item.referenced_ac_ids) == 1
        assert item.referenced_ac_ids[0].prefix == 2


class TestBlueprintParseResult:
    """Tests for BlueprintParseResult dataclass (mentioned in Objective)."""

    def test_blueprint_parse_result_creation(self) -> None:
        """Create BlueprintParseResult with all required fields."""
        from opencode_pipelines.blueprint_implementer.models.data_classes import (
            BlueprintAC,
            CanonicalACID,
            ProgressTracker,
            SignoffSection,
        )
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParseResult,
        )

        ac_id = CanonicalACID(prefix=0, suffix="1")
        blueprint_acs = [
            BlueprintAC(
                id=ac_id, description="Test", marked_complete=False, raw_id="AC-0.1"
            )
        ]

        progress_tracker = ProgressTracker(items=blueprint_acs)

        signoff_section = SignoffSection(items=[])

        result = BlueprintParseResult(
            blueprint_path=Path("test.md"),
            acs=blueprint_acs,
            progress_tracker=progress_tracker,
            signoff_section=signoff_section,
        )

        assert len(result.acs) == 1
        assert result.blueprint_path.name == "test.md"
        assert result.progress_tracker is not None
        assert result.signoff_section is not None
