# Test file for PlanFile I/O operations

"""Unit tests for PlanFile class - markdown plan reading and writing."""

from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
from typing import TYPE_CHECKING, Any

import pytest

from opencode_pipelines.core.models import (
    ImplementationStatus,
    PlanStatus,
    ValidationStatus,
)

# Add the source directory to the path so we can import our modules
from opencode_pipelines.core.plan import PlanFile

if TYPE_CHECKING:
    from collections.abc import Generator


@pytest.fixture
def tmp_dir() -> Generator[Path, Any, None]:
    """Create temporary directory for test files."""
    tmp = Path(tempfile.mkdtemp())
    yield tmp
    shutil.rmtree(tmp)


VALID_PLAN_CONTENT = """# Testing Plan
## Pipeline State
- Plan status: `DRAFT`
- Implementation status: `NOT_STARTED`
- Validation status: `NOT_STARTED`
- Loop count: 0
- Last action: planner
- Requires human review: `NO`
## Summary
- Total gaps identified: 1
## Activity Log
- 2026-01-01 00:00:00 — Planner: Initial draft generated
---
"""


class TestPlanFileReadState:
    """Tests for PlanFile.read_state() method."""

    def test_read_valid_state(self, tmp_dir: Path) -> None:
        """Test reading state from valid plan file."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        state = pf.read_state()

        assert state.plan_status == PlanStatus.DRAFT
        assert state.implementation_status == ImplementationStatus.NOT_STARTED
        assert state.validation_status == ValidationStatus.NOT_STARTED
        assert state.loop_count == 0
        assert state.last_action == "planner"
        assert state.requires_human_review is False

    def test_read_state_robustness(self, tmp_dir: Path) -> None:
        """Test that read_state handles common markdown formatting issues."""
        content = """# Testing Plan
## Pipeline State
  - Plan status: `REVIEW_COMPLETE`  <!-- Leading whitespace -->
- Implementation status: COMPLETE   <!-- Missing backticks -->
 - Validation status: **PASSING** <!-- Asterisks instead of backticks -->
- Loop count: 2 (strategic loop)     <!-- Trailing junk -->
- Last action: review-agent — 2026-02-25
- Requires human review: YES***      <!-- Extra trailing markers -->
## Summary
- Total gaps identified: 1
## Activity Log
- 2026-01-01 00:00:00 — Planner: Initial draft generated
---
"""
        plan_path = tmp_dir / "robust.testing-plan.md"
        plan_path.write_text(content, encoding="utf-8")

        pf = PlanFile(plan_path)
        state = pf.read_state()

        assert state.plan_status == PlanStatus.REVIEW_COMPLETE
        assert state.implementation_status == ImplementationStatus.COMPLETE
        assert state.validation_status == ValidationStatus.PASSING
        assert state.loop_count == 2
        assert state.last_action == "review-agent"
        assert state.requires_human_review is True


class TestPlanFileWriteState:
    """Tests for PlanFile.write_state() method."""

    def test_write_and_read_state(self, tmp_dir: Path) -> None:
        """Test writing state and reading it back."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        state = pf.read_state()

        from dataclasses import replace

        state = replace(
            state,
            plan_status=PlanStatus.REVIEW_COMPLETE,
            loop_count=5,
            requires_human_review=True,
        )

        pf.write_state(state)
        new_state = pf.read_state()

        assert new_state.plan_status == PlanStatus.REVIEW_COMPLETE
        assert new_state.loop_count == 5
        assert new_state.requires_human_review is True

    def test_write_updates_physical_content(self, tmp_dir: Path) -> None:
        """Test that write_state updates the actual file content."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        state = pf.read_state()

        from dataclasses import replace

        state = replace(state, plan_status=PlanStatus.REVIEW_COMPLETE)
        pf.write_state(state)

        content = plan_path.read_text(encoding="utf-8")
        assert "- Plan status: `REVIEW_COMPLETE`" in content


class TestPlanFileActivityLog:
    """Tests for PlanFile activity log operations."""

    def test_append_activity(self, tmp_dir: Path) -> None:
        """Test appending activity entries to the log."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        pf.append_activity("Test message")

        content = plan_path.read_text(encoding="utf-8")
        assert "Test message" in content
        assert "## Activity Log" in content

    def test_append_activity_position(self, tmp_dir: Path) -> None:
        """Test that new activity entries appear at the top of the section."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        pf.append_activity("First message")
        pf.append_activity("Second message")

        content = plan_path.read_text(encoding="utf-8")
        lines = content.splitlines()

        msg1_idx = next(i for i, line in enumerate(lines) if "First message" in line)
        msg2_idx = next(i for i, line in enumerate(lines) if "Second message" in line)

        assert msg2_idx < msg1_idx, "Newest entry should appear above oldest"

    def test_read_activity(self, tmp_dir: Path) -> None:
        """Test reading activity log content."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        log = pf.read_activity()

        assert "Planner: Initial draft generated" in log
        assert "---" not in log

    def test_read_activity_nonexistent_file(self, tmp_path: Path) -> None:
        """Test reading activity from nonexistent file returns empty string."""
        pf = PlanFile(tmp_path / "does_not_exist.md")
        assert pf.read_activity() == ""


class TestPlanFileValidation:
    """Tests for PlanFile.validate() method."""

    def test_validate_valid_plan(self, tmp_dir: Path) -> None:
        """Test validation of a valid plan file."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")

        pf = PlanFile(plan_path)
        assert pf.validate() is True

    def test_validate_too_short(self, tmp_dir: Path) -> None:
        """Test validation rejects files that are too short."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text("Short", encoding="utf-8")

        pf = PlanFile(plan_path)
        assert pf.validate() is False

    def test_validate_missing_header(self, tmp_dir: Path) -> None:
        """Test validation rejects files missing required header."""
        plan_path = tmp_dir / "test.testing-plan.md"
        plan_path.write_text("Line\n" * 15, encoding="utf-8")

        pf = PlanFile(plan_path)
        assert pf.validate() is False
