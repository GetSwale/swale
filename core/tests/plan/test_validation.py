# Test file for plan validation utilities

"""Unit tests for plan validation functions: validate_plan_detailed, plan_is_complete, snapshot_plan."""

from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
from typing import TYPE_CHECKING, Any

import pytest

from opencode_pipelines.core.models import (
    ImplementationStatus,
    ValidationStatus,
)

# Add the source directory to the path so we can import our modules
from opencode_pipelines.core.plan import PlanFile
from opencode_pipelines.core.plan.validation import (
    plan_is_complete,
    snapshot_plan,
    validate_plan_detailed,
)

if TYPE_CHECKING:
    from collections.abc import Generator

# opencode_pipelines.core.plan.validation tests


class TestSchema:
    """Custom schema for testing."""

    @property
    def field_mapping(self) -> dict[str, str]:
        return {
            "plan_status": "Plan status",
            "implementation_status": "Implementation status",
            "validation_status": "Validation status",
            "loop_count": "Loop count",
            "last_action": "Last action",
            "requires_human_review": "Requires human review",
        }

    @property
    def required_sections(self) -> list[str]:
        return ["## Pipeline State", "## Summary", "## Activity Log"]


@pytest.fixture
def tmp_dir() -> Generator[Path, Any, None]:
    """Create temporary directory for test files."""
    tmp = Path(tempfile.mkdtemp())
    yield tmp
    shutil.rmtree(tmp)


VALID_PLAN_CONTENT = """# MyClass Testing Plan
## Pipeline State
- Plan status: `DRAFT`
- Implementation status: `NOT_STARTED`
- Validation status: `NOT_STARTED`
- Loop count: 0
- Last action: planner
- Requires human review: `NO`
## Summary
- Total gaps identified: 1
- Source class: MyClass
- [ ] Initial analysis complete
## Activity Log
- 2026-01-01 00:00:00 — Planner: Initial draft generated
---
"""


class TestPlanIsComplete:
    """Tests for plan_is_complete() function."""

    def test_plan_incomplete_initially(self, tmp_dir: Path) -> None:
        """Test that a newly created plan is not complete."""
        plan_path = tmp_dir / "complete.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        assert plan_is_complete(plan_path) is False

    def test_plan_complete_both_passed(self, tmp_dir: Path) -> None:
        """Test that plan is complete when both statuses are ALL_PASSED."""
        plan_path = tmp_dir / "complete.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        state = pf.read_state()

        from dataclasses import replace

        state = replace(
            state,
            implementation_status=ImplementationStatus.COMPLETE,
            validation_status=ValidationStatus.PASSING,
        )
        pf.write_state(state)

        assert plan_is_complete(plan_path) is True

    def test_plan_incomplete_one_not_started(self, tmp_dir: Path) -> None:
        """Test that plan is incomplete when one status is NOT_STARTED."""
        plan_path = tmp_dir / "complete.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        state = pf.read_state()

        from dataclasses import replace

        state = replace(state, validation_status=ValidationStatus.NOT_STARTED)
        pf.write_state(state)

        assert plan_is_complete(plan_path) is False


class TestValidatePlanDetailed:
    """Tests for validate_plan_detailed() function."""

    def test_validate_valid_plan(self, tmp_dir: Path) -> None:
        """Test validation of a properly structured plan."""
        plan_path = tmp_dir / "MyClass.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        ok, failures = validate_plan_detailed(plan_path, schema=TestSchema())

        assert ok is True
        assert len(failures) == 0

    def test_validate_missing_section(self, tmp_dir: Path) -> None:
        """Test validation fails when required sections are missing."""
        plan_path = tmp_dir / "MyClass.testing-plan.md"
        content = VALID_PLAN_CONTENT.replace("## Summary", "## NotSummary")
        plan_path.write_text(content, encoding="utf-8")

        ok, failures = validate_plan_detailed(plan_path, schema=TestSchema())

        assert ok is False
        assert any("Missing required section" in f for f in failures)

    def test_validate_missing_header(self, tmp_dir: Path) -> None:
        """Test validation fails when plan header references wrong class."""
        plan_path = tmp_dir / "MyClass.testing-plan.md"
        content = VALID_PLAN_CONTENT.replace(
            "# MyClass Testing Plan", "# OtherClass Testing Plan"
        )
        content = content.replace(
            "- Source class: MyClass", "- Source class: OtherClass"
        )
        plan_path.write_text(content, encoding="utf-8")

        ok, failures = validate_plan_detailed(plan_path)

        assert ok is False  # Should fail due to class name mismatch
        assert any("MyClass" in f for f in failures)


class TestSnapshotPlan:
    """Tests for snapshot_plan() function."""

    def test_snapshot_creates_file(self, tmp_dir: Path) -> None:
        """Test that snapshot creates a copy of the plan file."""
        plan_path = tmp_dir / "orig.md"
        plan_path.write_text("original content", encoding="utf-8")

        run_dir = tmp_dir / "run"
        run_dir.mkdir()

        snapshot_plan(plan_path, run_dir, "test")

        snapshot = run_dir / "plan-snapshot-test.md"
        assert snapshot.exists()

    def test_snapshot_copies_content(self, tmp_dir: Path) -> None:
        """Test that snapshot contains the same content as original."""
        plan_path = tmp_dir / "orig.md"
        original_content = "test content to copy"
        plan_path.write_text(original_content, encoding="utf-8")

        run_dir = tmp_dir / "run"
        run_dir.mkdir()

        snapshot_plan(plan_path, run_dir, "snapshot-name")

        snapshot = run_dir / "plan-snapshot-snapshot-name.md"
        assert snapshot.read_text(encoding="utf-8") == original_content

    def test_snapshot_creates_run_dir_if_needed(self, tmp_dir: Path) -> None:
        """Test that snapshot creates run directory if it doesn't exist."""
        plan_path = tmp_dir / "orig.md"
        plan_path.write_text("content", encoding="utf-8")

        run_dir = tmp_dir / "new-run-dir"
        # Don't create the directory

        snapshot_plan(plan_path, run_dir, "test")

        assert run_dir.exists()
