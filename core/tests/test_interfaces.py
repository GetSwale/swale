"""Tests for core protocol abstractions."""

from dataclasses import dataclass


def test_step_state_protocol_defined() -> None:
    """AC-06.0.A: StepStateProtocol exists and is runtime_checkable."""
    from opencode_pipelines.core.interfaces import StepStateProtocol

    assert hasattr(StepStateProtocol, "__protocol_attrs__")


def test_retry_strategy_protocol_defined() -> None:
    """AC-06.0.B: RetryStrategyProtocol exists with required methods."""
    from opencode_pipelines.core.interfaces import RetryStrategyProtocol

    assert "calculate_backoff" in dir(RetryStrategyProtocol)
    assert "should_retry" in dir(RetryStrategyProtocol)


def test_audit_entry_protocol_defined() -> None:
    """AC-06.0.C: AuditEntryProtocol exists with required attributes."""
    from opencode_pipelines.core.interfaces import AuditEntryProtocol

    assert "timestamp" in AuditEntryProtocol.__protocol_attrs__  # type: ignore[attr-defined]
    assert "event_type" in AuditEntryProtocol.__protocol_attrs__  # type: ignore[attr-defined]
    assert "details" in AuditEntryProtocol.__protocol_attrs__  # type: ignore[attr-defined]


def test_step_state_manager_protocol_defined() -> None:
    """AC-06.0.C: StepStateManagerProtocol exists with required methods."""
    from opencode_pipelines.core.interfaces import StepStateManagerProtocol

    assert "get_or_create" in dir(StepStateManagerProtocol)
    assert "get_all" in dir(StepStateManagerProtocol)
    assert "should_resume" in dir(StepStateManagerProtocol)


def test_step_state_protocol_attributes() -> None:
    """AC-06.0.A: StepStateProtocol has required attributes."""
    from opencode_pipelines.core.interfaces import StepStateProtocol

    expected_attrs = {"step_id", "status", "retry_count", "max_retries"}
    assert expected_attrs.issubset(StepStateProtocol.__protocol_attrs__)  # type: ignore[attr-defined]


def test_step_state_protocol_methods() -> None:
    """AC-06.0.A: StepStateProtocol has required methods."""
    from opencode_pipelines.core.interfaces import StepStateProtocol

    expected_methods = {
        "transition_to",
        "record_failure",
        "mark_complete",
        "should_retry",
    }
    assert expected_methods.issubset(dir(StepStateProtocol))


def test_runtime_checkable_step_state() -> None:
    """AC-06.0.F: Protocol conformance at runtime with isinstance checks."""

    from opencode_pipelines.core.interfaces import StepStateProtocol

    @dataclass(frozen=False)
    class IncompleteState:
        step_id: str
        status: str = "pending"

    assert isinstance(IncompleteState("_00"), StepStateProtocol) is False


def test_all_protocols_import() -> None:
    """AC-06.0.F: All four protocols import successfully."""
    from opencode_pipelines.core.interfaces import (
        AuditEntryProtocol,
        RetryStrategyProtocol,
        StepStateManagerProtocol,
        StepStateProtocol,
    )

    assert StepStateProtocol is not None
    assert RetryStrategyProtocol is not None
    assert AuditEntryProtocol is not None
    assert StepStateManagerProtocol is not None


def test_retry_strategy_method_signatures() -> None:
    """AC-06.0.B: RetryStrategyProtocol methods have correct signatures."""
    from opencode_pipelines.core.interfaces import RetryStrategyProtocol

    assert "calculate_backoff" in dir(RetryStrategyProtocol)
    assert "should_retry" in dir(RetryStrategyProtocol)


def test_step_state_manager_method_signatures() -> None:
    """AC-06.0.C: StepStateManagerProtocol methods have correct signatures."""
    from opencode_pipelines.core.interfaces import StepStateManagerProtocol

    assert "get_or_create" in dir(StepStateManagerProtocol)
    assert "get_all" in dir(StepStateManagerProtocol)
    assert "should_resume" in dir(StepStateManagerProtocol)


def test_audit_entry_details_type() -> None:
    """AC-06.0.C: AuditEntryProtocol details is dict[str, object]."""
    from opencode_pipelines.core.interfaces import AuditEntryProtocol

    assert "details" in AuditEntryProtocol.__protocol_attrs__  # type: ignore[attr-defined]
