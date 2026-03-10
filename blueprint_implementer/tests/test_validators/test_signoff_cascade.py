"""Unit tests for signoff_cascade module."""

from dataclasses import MISSING, fields

import pytest

from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
    BlueprintAC,
    CanonicalACID,
    SignoffItem,
    SignoffSection,
)
from opencode_pipelines.blueprint_implementer.validators.signoff_cascade import (
    CascadeChange,
    build_dependency_graph,
    cascade_uncheck_dependent_signoffs,
)


def test_build_dependency_graph_initializes_with_all_acs() -> None:
    """Verify dependency graph is initialized with all ACs."""

    acs = [
        BlueprintAC(
            id=CanonicalACID(0, "1"),
            description="Test AC 1",
            marked_complete=False,
            raw_id="AC-0.1",
        ),
        BlueprintAC(
            id=CanonicalACID(0, "2"),
            description="Test AC 2",
            marked_complete=False,
            raw_id="AC-0.2",
        ),
    ]

    signoff_section = SignoffSection(items=[])

    graph = build_dependency_graph(signoff_section, acs)

    assert CanonicalACID(0, "1") in graph
    assert CanonicalACID(0, "2") in graph
    assert graph[CanonicalACID(0, "1")] == []
    assert graph[CanonicalACID(0, "2")] == []


def test_build_dependency_graph_populates_from_signoff_references() -> None:
    """Verify dependency graph maps sign-offs to referenced ACs."""

    acs = [
        BlueprintAC(
            id=CanonicalACID(0, "1"),
            description="Test AC 1",
            marked_complete=False,
            raw_id="AC-0.1",
        ),
        BlueprintAC(
            id=CanonicalACID(0, "2"),
            description="Test AC 2",
            marked_complete=False,
            raw_id="AC-0.2",
        ),
    ]

    signoff_section = SignoffSection(
        items=[
            SignoffItem(
                description="AC-00.1 verified",
                marked_complete=True,
                referenced_ac_ids=[CanonicalACID(0, "1")],
            ),
            SignoffItem(
                description="AC-00.2 completed",
                marked_complete=True,
                referenced_ac_ids=[CanonicalACID(0, "2")],
            ),
            SignoffItem(
                description="No AC reference",
                marked_complete=True,
                referenced_ac_ids=[],
            ),
        ]
    )

    graph = build_dependency_graph(signoff_section, acs)

    assert len(graph[CanonicalACID(0, "1")]) == 1
    assert len(graph[CanonicalACID(0, "2")]) == 1
    assert len(graph.get(CanonicalACID(0, "3"), [])) == 0

    no_ref_signoff = next(s for s in signoff_section.items if "No AC" in s.description)
    assert no_ref_signoff not in graph[CanonicalACID(0, "1")]
    assert no_ref_signoff not in graph[CanonicalACID(0, "2")]


def test_cascade_uncheck_dependent_signoffs_returns_empty_for_no_failures() -> None:
    """Verify cascade returns empty list when no ACs failed."""

    signoff_section = SignoffSection(
        items=[
            SignoffItem(
                description="AC-00.1 verified",
                marked_complete=True,
                referenced_ac_ids=[CanonicalACID(0, "1")],
            ),
        ]
    )

    changes = cascade_uncheck_dependent_signoffs(signoff_section, [])

    assert changes == []


def test_cascade_uncheck_skips_incomplete_signoffs() -> None:
    """Verify cascade only affects marked-complete sign-offs."""

    signoff_section = SignoffSection(
        items=[
            SignoffItem(
                description="AC-00.1 verified (complete)",
                marked_complete=True,
                referenced_ac_ids=[CanonicalACID(0, "1")],
            ),
            SignoffItem(
                description="AC-00.1 verification pending",
                marked_complete=False,
                referenced_ac_ids=[CanonicalACID(0, "1")],
            ),
        ]
    )

    changes = cascade_uncheck_dependent_signoffs(
        signoff_section, [CanonicalACID(0, "1")]
    )

    assert len(changes) == 1
    assert "verified (complete)" in changes[0].description


def test_cascade_uncheck_dependent_signoffs_with_real_data() -> None:
    """Test full cascade behavior with sample blueprint structure."""

    signoff_section = SignoffSection(
        items=[
            SignoffItem(
                description="AC-00.1 verified — Priority enum has __lt__ and __eq__ methods",
                marked_complete=True,
                referenced_ac_ids=[CanonicalACID(0, "1")],
            ),
            SignoffItem(
                description="AC-00.2 completed — FileEntry dataclass with immutability pattern",
                marked_complete=True,
                referenced_ac_ids=[CanonicalACID(0, "2")],
            ),
            SignoffItem(
                description="AC-00.3 passes — FixResult dataclass has all required fields",
                marked_complete=True,
                referenced_ac_ids=[CanonicalACID(0, "3")],
            ),
        ]
    )

    failed_ac_ids = [CanonicalACID(0, "3")]

    changes = cascade_uncheck_dependent_signoffs(signoff_section, failed_ac_ids)

    assert len(changes) == 1
    assert changes[0].item_type == "signoff"
    assert "AC-00.3 passes" in changes[0].description
    assert changes[0].before == "[x]"
    assert changes[0].after == "[ ]"
    assert "Parent AC AC-0.3 validation failed" in changes[0].reason


def test_cascade_change_dataclass_definition() -> None:
    """Verify CascadeChange has all required fields with correct types."""
    assert hasattr(CascadeChange, "__dataclass_fields__")

    field_names = list(CascadeChange.__dataclass_fields__.keys())
    assert "item_type" in field_names
    assert "description" in field_names
    assert "before" in field_names
    assert "after" in field_names
    assert "reason" in field_names

    item_type_field = next(f for f in fields(CascadeChange) if f.name == "item_type")
    description_field = next(
        f for f in fields(CascadeChange) if f.name == "description"
    )

    assert item_type_field.default == "signoff"
    assert description_field.default is MISSING


def test_cascade_change_instantiation_with_all_fields() -> None:
    """Verify CascadeChange can be instantiated with all fields."""
    change = CascadeChange(
        item_type="signoff",
        description="AC-00.3 passes — FixResult dataclass has all required fields",
        before="[x]",
        after="[ ]",
        reason="Parent AC-00.3 validation failed",
    )

    assert change.item_type == "signoff"
    assert (
        change.description
        == "AC-00.3 passes — FixResult dataclass has all required fields"
    )
    assert change.before == "[x]"
    assert change.after == "[ ]"
    assert change.reason == "Parent AC-00.3 validation failed"


def test_cascade_change_default_item_type() -> None:
    """Verify item_type field has correct default value."""
    change = CascadeChange(
        description="Test sign-off",
        before="[x]",
        after="[ ]",
        reason="Parent AC failed",
    )

    assert change.item_type == "signoff"
