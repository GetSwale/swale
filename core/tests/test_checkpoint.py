"""Tests for StepState base class with StepStatus enum."""

from typing import cast

from opencode_pipelines.core.checkpoint import StepStatus


def test_stepstate_import_succeeds() -> None:
    """AC-02.A: Verify StepState can be imported from checkpoint module."""
    from opencode_pipelines.core.checkpoint import StepState

    assert StepState is not None


def test_stepstate_creation_with_defaults() -> None:
    """AC-02.A: Verify StepState creates with correct default values using enum."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_00")
    
    assert state.step_id == "_00"
    assert state.status == StepStatus.PENDING
    assert state.retry_count == 0
    assert state.max_retries == 3
    assert len(state.audit_entries) == 0
    assert state.started_at is None
    assert state.completed_at is None


def test_stepstate_transition_to_records_audit_entry() -> None:
    """AC-02.B: Verify transition_to records audit entries using enum."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_00")
    initial_count = len(state.audit_entries)

    state.transition_to(StepStatus.IN_PROGRESS)

    assert len(state.audit_entries) == initial_count + 1
    assert state.audit_entries[-1].event_type == "status_change"
    assert state.status == StepStatus.IN_PROGRESS


def test_stepstate_transition_to_sets_started_at() -> None:
    """AC-02.A: Verify transition_to to in_progress sets started_at timestamp."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_01", status=StepStatus.PENDING)
    assert state.started_at is None

    state.transition_to(StepStatus.IN_PROGRESS)
    assert state.started_at is not None
    assert "T" in state.started_at


def test_stepstate_transition_to_sets_completed_at() -> None:
    """AC-02.A: Verify transition_to to complete sets completed_at timestamp."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_02", status=StepStatus.IN_PROGRESS)
    assert state.completed_at is None

    state.transition_to(StepStatus.COMPLETE)
    assert state.completed_at is not None
    assert "T" in state.completed_at


def test_stepstate_record_failure_increments_retry_count() -> None:
    """AC-02.B: Verify record_failure increments retry_count correctly."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_03")
    state.record_failure("test error")
    
    assert state.retry_count == 1
    assert state.status == StepStatus.FAILED


def test_stepstate_record_failure_records_audit_entry() -> None:
    """AC-02.B: Verify record_failure records audit entry with error details."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_04")
    initial_count = len(state.audit_entries)

    state.record_failure("connection timeout")

    assert len(state.audit_entries) == initial_count + 1
    assert state.audit_entries[-1].event_type == "failure"
    assert state.audit_entries[-1].details["error"] == "connection timeout"
    assert state.audit_entries[-1].details["retry_count"] == 1


def test_stepstate_should_retry_returns_true_when_retries_remaining() -> None:
    """AC-02.E: Verify should_retry returns True when retries remaining."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_05", retry_count=2, max_retries=3)
    state.status = StepStatus.FAILED
    
    result = state.should_retry()
    assert result == True


def test_stepstate_should_retry_returns_false_when_max_retries_exceeded() -> None:
    """AC-02.E: Verify should_retry returns False when max retries exceeded."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_06", retry_count=3, max_retries=3)
    state.status = StepStatus.FAILED
    
    result = state.should_retry()
    assert result == False


def test_stepstate_should_retry_returns_false_when_not_failed() -> None:
    """AC-02.E: Verify should_retry returns False when status is not failed."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_07", retry_count=1, max_retries=3)
    state.status = StepStatus.PENDING
    
    result = state.should_retry()
    assert result == False


def test_stepstate_mark_complete_calls_transition_to() -> None:
    """AC-02.B: Verify mark_complete transitions to complete status."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_08")
    state.mark_complete()
    
    assert state.status == StepStatus.COMPLETE


def test_stepstate_to_dict_serializes_all_fields() -> None:
    """AC-02.C: Verify to_dict serializes all fields correctly."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_09", retry_count=1, max_retries=3)
    state.transition_to(StepStatus.IN_PROGRESS)
    state.record_failure("test error")
    
    result = state.to_dict()
    
    assert isinstance(result, dict)
    assert result["step_id"] == "_09"
    assert result["status"] == "failed"
    assert result["retry_count"] == 2
    assert result["max_retries"] == 3
    audit_entries = cast(list[dict[str, object]], result["audit_entries"])
    assert len(audit_entries) == 2
    assert result["started_at"] is not None


def test_stepstate_from_dict_deserializes_correctly() -> None:
    """AC-02.C: Verify from_dict deserializes correctly."""
    from opencode_pipelines.core.checkpoint import StepState

    data = {
        "step_id": "_10",
        "status": "failed",
        "retry_count": 2,
        "max_retries": 5,
        "audit_entries": [
            {
                "timestamp": "2024-01-15T10:30:00",
                "event_type": "status_change",
                "details": {"old_status": "pending", "new_status": "in_progress"},
            }
        ],
        "started_at": "2024-01-15T10:00:00",
        "completed_at": None,
    }
    
    state = StepState.from_dict(data)
    
    assert state.step_id == "_10"
    assert state.status == StepStatus.FAILED
    assert state.retry_count == 2
    assert state.max_retries == 5
    assert len(state.audit_entries) == 1
    assert state.started_at == "2024-01-15T10:00:00"
    assert state.completed_at is None


def test_stepstate_to_dict_from_dict_round_trip() -> None:
    """AC-02.C: Verify to_dict/from_dict round-trip preserves all fields."""
    from opencode_pipelines.core.checkpoint import StepState

    original = StepState(step_id="_11", retry_count=1, max_retries=3)
    original.transition_to(StepStatus.IN_PROGRESS)
    original.record_failure("test error")
    
    serialized = original.to_dict()
    restored = StepState.from_dict(serialized)
    
    assert restored.step_id == "_11"
    assert restored.retry_count == 2
    assert restored.status == StepStatus.FAILED
    assert len(restored.audit_entries) == 2


def test_stepstate_protocol_conformance() -> None:
    """AC-02.D: Verify StepState implements StepStateProtocol."""
    from opencode_pipelines.core.checkpoint import StepState
    from opencode_pipelines.core.interfaces import StepStateProtocol

    state = StepState(step_id="_12")
    
    assert isinstance(state, StepStateProtocol)


def test_stepstate_all_protocol_methods_exist() -> None:
    """AC-02.D: Verify all protocol methods exist and are callable."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_13")
    
    assert hasattr(state, "transition_to") and callable(state.transition_to)
    assert hasattr(state, "record_failure") and callable(state.record_failure)
    assert hasattr(state, "mark_complete") and callable(state.mark_complete)
    assert hasattr(state, "should_retry") and callable(state.should_retry)


def test_stepstate_required_attributes_exist() -> None:
    """AC-02.D: Verify all required attributes exist with correct values."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_14", status=StepStatus.PENDING, retry_count=1, max_retries=3)
    
    assert hasattr(state, "step_id") and state.step_id == "_14"
    assert hasattr(state, "status") and state.status == StepStatus.PENDING
    assert hasattr(state, "retry_count") and state.retry_count == 1
    assert hasattr(state, "max_retries") and state.max_retries == 3


def test_stepstate_backward_compat_string_transition() -> None:
    """Verify backward compatibility - string status values still work."""
    from opencode_pipelines.core.checkpoint import StepState

    state = StepState(step_id="_15")
    
    # String transition should convert to enum
    state.transition_to("complete")
    
    assert isinstance(state.status, StepStatus)
    assert state.status == StepStatus.COMPLETE


def test_stepstatus_enum_values_correct() -> None:
    """Verify all StepStatus enum values are correct."""
    assert StepStatus.PENDING.value == "pending"
    assert StepStatus.IN_PROGRESS.value == "in_progress"
    assert StepStatus.COMPLETE.value == "complete"
    assert StepStatus.FAILED.value == "failed"
    assert StepStatus.MAX_RETRIES_EXCEEDED.value == "max_retries_exceeded"


def test_stepstatus_enum_iteration() -> None:
    """Verify StepStatus enum can be iterated."""
    statuses = list(StepStatus)
    assert len(statuses) == 5
    
    expected_values = ["pending", "in_progress", "complete", "failed", "max_retries_exceeded"]
    actual_values = [s.value for s in statuses]
    
    assert actual_values == expected_values


def test_stepstatus_enum_comparison_with_strings() -> None:
    """Verify enum values can be compared with strings via .value."""
    assert StepStatus.PENDING.value == "pending"
    assert StepStatus.COMPLETE.value == "complete"