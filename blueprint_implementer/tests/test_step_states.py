"""Unit tests for BlueprintStepStateManager, SubtaskCompletionStatus, and BlueprintStepState."""

from dataclasses import fields
from pathlib import Path

import pytest

from opencode_pipelines.blueprint_implementer.steps.step_states import (
    BlueprintStepState,
    BlueprintStepStateManager,
    SubtaskCompletionStatus,
)


class TestSubtaskCompletionStatus:
    """AC-10.00.B: Tests for SubtaskCompletionStatus enum."""

    def test_enum_values_exist(self) -> None:
        """All required status values must exist."""
        assert "pending" in [e.value for e in SubtaskCompletionStatus]
        assert "in_progress" in [e.value for e in SubtaskCompletionStatus]
        assert "complete" in [e.value for e in SubtaskCompletionStatus]
        assert "failed" in [e.value for e in SubtaskCompletionStatus]
        assert "max_retries_exceeded" in [e.value for e in SubtaskCompletionStatus]

    def test_enum_count(self) -> None:
        """Exactly 5 status values must exist."""
        assert len(list(SubtaskCompletionStatus)) == 5


class TestBlueprintStepState:
    """AC-10.00.B: Tests for BlueprintStepState dataclass."""

    def test_state_initialization_defaults(self) -> None:
        """State initializes with correct defaults."""
        state = BlueprintStepState(step_id="_00")

        assert state.step_id == "_00"
        assert state.status == SubtaskCompletionStatus.PENDING
        assert state.retry_count == 0
        assert state.max_retries == 3

    def test_state_has_required_fields(self) -> None:
        """All required fields must exist on state object."""
        field_names = [f.name for f in fields(BlueprintStepState)]

        required_fields = ["step_id", "status", "retry_count", "max_retries",
                           "audit_entries", "started_at", "completed_at", "retry_strategy"]

        for field in required_fields:
            assert field in field_names, f"Missing required field: {field}"


class TestBlueprintStepStateManager:
    """AC-10.00.A: Tests for BlueprintStepStateManager class."""

    def test_manager_initialization(self) -> None:
        """Manager initializes with target_dir and default retry strategy."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        assert manager.target_dir == Path("/tmp/test")

    def test_get_or_create_new_state(self) -> None:
        """Creating new state returns pending status."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        state = manager.get_or_create("_00")

        assert state.step_id == "_00"
        assert state.status.value == "pending"  # type: ignore[attr-defined]
        # NOTE: StepState defines status as object, but at runtime it's SubtaskCompletionStatus enum

    def test_get_or_create_existing_state(self) -> None:
        """Getting existing state returns same instance."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        state1 = manager.get_or_create("_00")
        state2 = manager.get_or_create("_00")

        assert state1 is state2

    def test_should_resume_empty(self) -> None:
        """Empty manager returns empty list."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        result = manager.should_resume()

        assert result == []

    def test_should_resume_skips_complete(self) -> None:
        """Completed states are skipped in resume list."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        state0 = manager.get_or_create("_00")
        state1 = manager.get_or_create("_01")

        object.__setattr__(state0, "status", SubtaskCompletionStatus.COMPLETE)

        result = manager.should_resume()

        assert "_00" not in result
        assert "_01" in result

    def test_should_resume_max_retries_exceeded(self) -> None:
        """Max retries exceeded stops all execution."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        state0 = manager.get_or_create("_00")
        state1 = manager.get_or_create("_01")

        object.__setattr__(state1, "status", SubtaskCompletionStatus.MAX_RETRIES_EXCEEDED)

        result = manager.should_resume()

        assert result == [], "Should return empty list when any state has max retries exceeded"

    def test_initialize_subtask(self) -> None:
        """initialize_subtask creates state with PENDING status."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))
        blueprint_path = Path("/tmp/test/blueprint.md")

        manager.initialize_subtask("_02", blueprint_path)

        state = manager.get_or_create("_02")
        assert state.status == SubtaskCompletionStatus.PENDING

    def test_get_all_returns_states(self) -> None:
        """get_all returns list of all tracked states."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        manager.get_or_create("_00")
        manager.get_or_create("_01")
        manager.get_or_create("_02")

        states = manager.get_all()

        assert len(states) == 3
        state_ids = [s.step_id for s in states]
        assert "_00" in state_ids
        assert "_01" in state_ids
        assert "_02" in state_ids


class TestRecordGateFailure:
    """AC-10.00.B: Tests for record_gate_failure method."""

    def test_record_gate_failure_increments_retry_count(self) -> None:
        """Retry count increments on gate failure."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        state = manager.get_or_create("_00")
        initial_count = state.retry_count

        state.record_gate_failure("verify_tests_pass", "pytest exit code 2")

        assert state.retry_count == initial_count + 1

    def test_record_gate_failure_updates_status(self) -> None:
        """Status updates to FAILED on gate failure."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        state = manager.get_or_create("_00")

        state.record_gate_failure("verify_tests_pass", "pytest exit code 2")

        assert state.status == SubtaskCompletionStatus.FAILED

    def test_record_gate_failure_adds_audit_entry(self) -> None:
        """Audit entry is added with gate details."""
        manager = BlueprintStepStateManager(target_dir=Path("/tmp/test"))

        state = manager.get_or_create("_00")

        state.record_gate_failure("verify_tests_pass", "pytest exit code 2")

        assert len(state.audit_entries) == 1
        entry = state.audit_entries[0]
        assert entry.event_type == "gate_failure"
        assert entry.details["gate_name"] == "verify_tests_pass"
        assert entry.details["error"] == "pytest exit code 2"