"""Tests for StepStateManager implementation."""


def test_step_state_manager_get_or_create() -> None:
    """AC-06.2.A: StepStateManager.get_or_create creates new state if not exists."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    state1 = manager.get_or_create("_00")
    assert state1.step_id == "_00"
    assert state1.status == "pending"

    # Get same state again
    state2 = manager.get_or_create("_00")
    assert state1 is state2  # Same instance


def test_step_state_manager_get_all() -> None:
    """AC-06.2.A: StepStateManager.get_all returns all states in insertion order."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    manager.get_or_create("_00")
    manager.get_or_create("_01")
    manager.get_or_create("_02")

    states = manager.get_all()
    assert len(states) == 3
    assert states[0].step_id == "_00"
    assert states[1].step_id == "_01"
    assert states[2].step_id == "_02"


def test_step_state_manager_should_resume_empty() -> None:
    """AC-06.2.B: should_resume returns empty list when all steps complete."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    manager.get_or_create("_00").mark_complete()
    assert manager.should_resume() == []


def test_step_state_manager_should_resume_failed_with_retries() -> None:
    """AC-06.2.B: should_resume includes failed steps with retries remaining."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    state = manager.get_or_create("_00")
    state.status = "failed"
    state.retry_count = 1
    state.max_retries = 3

    assert "_00" in manager.should_resume()


def test_step_state_manager_should_resume_hard_stop() -> None:
    """AC-06.2.B: should_resume returns empty list on max retries exceeded (hard stop)."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    state = manager.get_or_create("_00")
    state.status = "failed"
    state.retry_count = 3
    state.max_retries = 3

    assert manager.should_resume() == []  # Hard stop!


def test_step_state_manager_should_resume_pending() -> None:
    """AC-06.2.B: should_resume includes pending steps."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    state = manager.get_or_create("_00")
    state.status = "pending"

    assert "_00" in manager.should_resume()


def test_step_state_manager_protocol_conformance() -> None:
    """AC-06.2.C: StepStateManager conforms to StepStateManagerProtocol."""
    from opencode_pipelines.core.checkpoint import StepStateManager
    from opencode_pipelines.core.interfaces import StepStateManagerProtocol

    manager = StepStateManager()
    assert isinstance(manager, StepStateManagerProtocol) is True


def test_blueprint_step_state_manager_subclass_conformance() -> None:
    """AC-06.2.C: Subclasses of StepStateManager also pass isinstance checks."""
    from opencode_pipelines.core.checkpoint import StepStateManager
    from opencode_pipelines.core.interfaces import StepStateManagerProtocol

    class BlueprintStepStateManager(StepStateManager):
        """Domain-specific step manager for blueprint subtasks."""

        pass

    blueprint_manager = BlueprintStepStateManager()
    assert isinstance(blueprint_manager, StepStateManagerProtocol) is True


def test_step_state_manager_should_resume_multiple_steps_one_exhausted() -> None:
    """AC-06.2.D: Multiple steps, one exhausted → hard stop for all."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    manager.get_or_create("_00").mark_complete()
    state = manager.get_or_create("_01")
    state.status = "failed"
    state.retry_count = 3
    state.max_retries = 3
    assert manager.should_resume() == []  # Hard stop due to _01!


def test_step_state_manager_should_resume_with_custom_completed_statuses() -> None:
    """AC-06.2.D: Custom completed_statuses parameter."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()

    # Create a failed step with retries remaining
    state = manager.get_or_create("_00")
    state.status = "failed"
    state.retry_count = 1
    state.max_retries = 3

    # With default completed_statuses, failed step should be included
    assert "_00" in manager.should_resume()

    # When we mark "failed" as complete (domain-specific), it should NOT be included
    assert "_00" not in manager.should_resume(completed_statuses={"failed"})


def test_step_state_manager_get_or_create_preserves_state() -> None:
    """StepStateManager.get_or_create preserves state on subsequent calls."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    state1 = manager.get_or_create("_00")
    state1.status = "failed"
    state1.retry_count = 2

    # Get same state again - should preserve all state
    state2 = manager.get_or_create("_00")
    assert state2.step_id == "_00"
    assert state2.status == "failed"
    assert state2.retry_count == 2


def test_step_state_manager_should_resume_pending_with_retries() -> None:
    """should_resume includes pending steps regardless of retry count."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    state = manager.get_or_create("_00")
    state.status = "pending"
    # Pending step should be included even with 0 retries

    assert "_00" in manager.should_resume()


def test_step_state_manager_should_resume_in_progress_with_retries() -> None:
    """should_resume includes in_progress steps (AC-03.E Scenario D)."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    state = manager.get_or_create("_00")
    state.status = "in_progress"
    # In progress step should be included for re-execution

    assert "_00" in manager.should_resume()


def test_step_state_manager_order_preserved_across_operations() -> None:
    """StepStateManager maintains insertion order across multiple operations."""
    from opencode_pipelines.core.checkpoint import StepStateManager

    manager = StepStateManager()
    # Create states in specific order
    manager.get_or_create("step_a")
    manager.get_or_create("step_b")
    manager.get_or_create("step_c")

    # Verify order is preserved
    all_states = manager.get_all()
    assert len(all_states) == 3
    assert all_states[0].step_id == "step_a"
    assert all_states[1].step_id == "step_b"
    assert all_states[2].step_id == "step_c"


def test_step_state_manager_retry_strategy_default() -> None:
    """AC-07.3.A: StepStateManager defaults to DefaultRetryStrategy when not provided."""
    from opencode_pipelines.core.checkpoint import StepStateManager
    from opencode_pipelines.core.utils.retry_strategies import (
        DefaultRetryStrategy,
    )

    manager = StepStateManager()
    assert manager.retry_strategy is not None
    assert isinstance(manager.retry_strategy, DefaultRetryStrategy)


def test_step_state_manager_retry_strategy_custom() -> None:
    """AC-07.3.B: StepStateManager accepts custom RetryStrategyProtocol implementation."""
    from opencode_pipelines.core.checkpoint import StepStateManager
    from opencode_pipelines.core.utils.retry_strategies import (
        FixedBackoffStrategy,
        NoRetryStrategy,
    )

    # Test with FixedBackoffStrategy
    fixed_strategy = FixedBackoffStrategy(fixed_delay=10)
    manager_fixed = StepStateManager(retry_strategy=fixed_strategy)
    assert manager_fixed.retry_strategy is not None
    assert isinstance(manager_fixed.retry_strategy, FixedBackoffStrategy)
    assert manager_fixed.retry_strategy.calculate_backoff(0) == 10

    # Test with NoRetryStrategy
    no_retry = NoRetryStrategy()
    manager_no_retry = StepStateManager(retry_strategy=no_retry)
    assert manager_no_retry.retry_strategy is not None
    assert isinstance(manager_no_retry.retry_strategy, NoRetryStrategy)
    assert manager_no_retry.retry_strategy.should_retry(0, 3) is False


def test_step_state_manager_retry_strategy_injected_to_states() -> None:
    """StepStateManager's retry_strategy should be available for state operations."""
    from opencode_pipelines.core.checkpoint import StepStateManager
    from opencode_pipelines.core.utils.retry_strategies import FixedBackoffStrategy

    manager = StepStateManager(retry_strategy=FixedBackoffStrategy(15))
    _ = manager.get_or_create("_00")

    # State should be able to use the injected strategy if needed
    assert manager.retry_strategy is not None
    assert isinstance(manager.retry_strategy, FixedBackoffStrategy)
    assert manager.retry_strategy.calculate_backoff(2) == 15
