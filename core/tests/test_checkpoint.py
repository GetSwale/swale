"""Tests for StepState base class with StepStatus enum."""

from opencode_pipelines.core.checkpoint import (
    StepState,
    StepStateManager,
    StepStatus,
)


class TestFailStep:
    """AC-00.A-B: Tests for fail_step() method."""

    def test_fail_step_method_exists(self) -> None:
        """AC-00.A: Verify fail_step() method exists on StepStateManager."""
        manager: StepStateManager[StepState] = StepStateManager(retry_strategy=None)
        assert hasattr(manager, "fail_step"), "fail_step method must exist"

    def test_max_retries_required_parameter(self) -> None:
        """AC-00.B: Verify max_retries is required (no default)."""
        import inspect

        sig = inspect.signature(StepStateManager.fail_step)
        params = list(sig.parameters.keys())
        assert "max_retries" in params, "max_retries parameter must exist"
        assert sig.parameters["max_retries"].default == inspect.Parameter.empty, (
            "max_retries must have no default value"
        )

    def test_fail_step_max_retries_exceeded_category(self) -> None:
        """AC-00.B: Verify MAX_RETRIES_EXCEEDED category when max_retries=0."""
        from opencode_pipelines.core.models.error import ErrorCategory
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        manager: StepStateManager[StepState] = StepStateManager(retry_strategy=None)
        state = StepState(step_id="test")
        manager._states["test"] = state

        result = manager.fail_step("test", "error", max_retries=0)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        assert result.success is False, "Success must be False"
        assert result.error is not None, "Error must be present"
        assert result.error.category == ErrorCategory.MAX_RETRIES_EXCEEDED, (
            f"Expected MAX_RETRIES_EXCEEDED, got {result.error.category}"
        )

    def test_fail_step_execution_error_category(self) -> None:
        """AC-00.B: Verify STEP_EXECUTION_ERROR category when retry allowed."""
        from opencode_pipelines.core.models.error import ErrorCategory
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        manager: StepStateManager[StepState] = StepStateManager(retry_strategy=None)
        state = StepState(
            step_id="test", status=StepStatus.FAILED, retry_count=1, max_retries=3
        )
        manager._states["test"] = state

        result = manager.fail_step("test", "error", max_retries=3)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        assert result.success is False, "Success must be False"
        assert result.error is not None, "Error must be present"
        assert result.error.category == ErrorCategory.STEP_EXECUTION_ERROR, (
            f"Expected STEP_EXECUTION_ERROR, got {result.error.category}"
        )
        manager._states["test"] = state

        result = manager.fail_step("test", "error", max_retries=3)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        assert result.success is False, "Success must be False"
        assert result.error is not None, "Error must be present"
        assert result.error.category == ErrorCategory.STEP_EXECUTION_ERROR, (
            f"Expected STEP_EXECUTION_ERROR, got {result.error.category}"
        )
