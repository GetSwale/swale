"""Tests for retry strategy integration in RunNextSubtaskAgentStep.

Note: Previously called LoopSubtasksStep before refactoring to Step[T] subclass pattern.
"""

from typing import Any


def test_run_next_subtask_agent_step_with_mock_retry_strategy() -> None:
    """AC-12.02.D: Verify retry strategy can be injected via protocol."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.interfaces import RetryStrategyProtocol
    from unittest.mock import MagicMock

    # Create mock retry strategy implementing RetryStrategyProtocol
    mock_strategy = MagicMock(spec=RetryStrategyProtocol)
    mock_strategy.calculate_backoff.return_value = 0

    step = RunNextSubtaskAgentStep(retry_strategy=mock_strategy)

    assert step.step_manager.retry_strategy is mock_strategy


def test_run_next_subtask_agent_step_default_to_default_retry_strategy() -> None:
    """AC-12.02.A: Default retry strategy when none provided."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.utils.retry_strategies import DefaultRetryStrategy

    step = RunNextSubtaskAgentStep()

    assert isinstance(step.step_manager.retry_strategy, DefaultRetryStrategy)


def test_retry_strategy_methods_available() -> None:
    """AC-12.02.D: Verify mock strategy has required protocol methods."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.interfaces import RetryStrategyProtocol
    from unittest.mock import MagicMock

    mock_strategy = MagicMock(spec=RetryStrategyProtocol)
    mock_strategy.calculate_backoff.return_value = 0

    step = RunNextSubtaskAgentStep(retry_strategy=mock_strategy)

    assert hasattr(step.step_manager.retry_strategy, "calculate_backoff")


def test_state_should_retry_method_exists() -> None:
    """AC-12.02.B: Verify state.should_retry() method exists on StepState."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )

    step = RunNextSubtaskAgentStep()

    # Get a state and verify should_retry method exists
    state = step.step_manager.get_or_create("_00")
    assert hasattr(state, "should_retry")


def test_exponential_backoff_pattern() -> None:
    """AC-12.02.C: DefaultRetryStrategy produces exponential backoff."""
    from opencode_pipelines.core.utils.retry_strategies import DefaultRetryStrategy

    strategy = DefaultRetryStrategy()

    delays = [strategy.calculate_backoff(i) for i in range(4)]
    assert delays == [1, 2, 4, 8], f"Expected exponential backoff, got {delays}"


def test_checkpoint_state_format() -> None:
    """AC-12.02.C: Verify checkpoint state includes retry_count."""
    from opencode_pipelines.core.checkpoint import StepStateManager
    from opencode_pipelines.core.utils.retry_strategies import DefaultRetryStrategy

    sm: StepStateManager[Any] = StepStateManager(retry_strategy=DefaultRetryStrategy())

    state = sm.get_or_create("_00")
    state.record_failure("Test error message")

    assert hasattr(state, "retry_count")
    assert state.retry_count == 1
