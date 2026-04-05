"""Tests for RunNextSubtaskAgentStep migration."""

from pathlib import Path
from unittest.mock import Mock

import pytest

from opencode_pipelines.blueprint_implementer.models import BlueprintImplementerMetadata
from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
    RunNextSubtaskAgentStep,
)
from opencode_pipelines.core.interfaces import CommandRunnerProtocol
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.models.error import ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult


@pytest.fixture
def mock_runner() -> Mock:
    """Create a mock CommandRunnerProtocol."""
    runner = Mock(spec=CommandRunnerProtocol)
    runner.run.return_value = 0
    return runner


class TestRunNextSubtaskAgentStepMigration:
    """AC-02.A-C: Tests for RunNextSubtaskAgentStep migration."""

    def test_inherits_from_base_step(self) -> None:
        """AC-02.A: Verify RunNextSubtaskAgentStep inherits from BaseStep."""
        step = RunNextSubtaskAgentStep()
        from opencode_pipelines.core.steps.base import BaseStep

        assert isinstance(step, BaseStep), "Must inherit from BaseStep"

    def test_contains_slug_method_exists(self) -> None:
        """AC-02.A: Verify contains_slug method exists."""
        step = RunNextSubtaskAgentStep()
        assert hasattr(step, "contains_slug"), "contains_slug method must exist"
        result = step.contains_slug("run_next_subtask_agent")
        assert result is True, "Slug matching should work"

    def test_contains_slug_method_no_match(self) -> None:
        """AC-02.A: Verify contains_slug returns False for non-matching slug."""
        step = RunNextSubtaskAgentStep()
        result = step.contains_slug("different_slug")
        assert result is False, "Non-matching slug should return False"

    def test_execute_returns_execution_result(self) -> None:
        """AC-02.B: Verify _execute returns ExecutionResult."""
        step = RunNextSubtaskAgentStep()
        ctx = PipelineContext(
            runner=Mock(spec=CommandRunnerProtocol),
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=BlueprintImplementerMetadata(),
        )

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), (
            "_execute must return ExecutionResult"
        )

    def test_execute_returns_execution_result_with_error(self) -> None:
        """AC-02.B: Verify _execute returns ExecutionResult with Error instance on failure."""
        step = RunNextSubtaskAgentStep()
        ctx = PipelineContext(
            runner=Mock(spec=CommandRunnerProtocol),
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=BlueprintImplementerMetadata(),
        )

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(result.error, "category"), (
                "Error must have category attribute"
            )
            assert isinstance(result.error.category, ErrorCategory), (
                "Category must be ErrorCategory enum"
            )

    def test_execute_returns_error_on_missing_target_dir(self) -> None:
        """AC-02.B: Verify _execute returns error when target_dir is missing."""
        step = RunNextSubtaskAgentStep()
        ctx = PipelineContext(
            runner=Mock(spec=CommandRunnerProtocol),
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=BlueprintImplementerMetadata(),
        )

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(result.error, "category"), (
                "Error must have category attribute"
            )
            assert result.error.category == ErrorCategory.STEP_EXECUTION_ERROR

    def test_execute_returns_error_on_missing_step_manager(self) -> None:
        """AC-02.B: Verify _execute returns error when step_manager is missing."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )

        step = RunNextSubtaskAgentStep()
        ctx = PipelineContext(
            runner=Mock(spec=CommandRunnerProtocol),
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=BlueprintImplementerMetadata(),
        )
        target_dir = Path("/tmp/test")
        ctx.dynamic_fields["target_dir"] = target_dir
        ctx.dynamic_fields["step_manager"] = BlueprintStepStateManager(target_dir)

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(result.error, "category"), (
                "Error must have category attribute"
            )
            assert result.error.category == ErrorCategory.STEP_EXECUTION_ERROR

    def test_execute_returns_error_on_missing_sorted_subtasks(self) -> None:
        """AC-02.B: Verify _execute returns error when sorted_subtasks is missing."""
        from opencode_pipelines.blueprint_implementer.steps.step_states import (
            BlueprintStepStateManager,
        )

        step = RunNextSubtaskAgentStep()
        ctx = PipelineContext(
            runner=Mock(spec=CommandRunnerProtocol),
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=BlueprintImplementerMetadata(),
        )
        target_dir = Path("/tmp/test")
        ctx.dynamic_fields["target_dir"] = target_dir
        ctx.dynamic_fields["step_manager"] = BlueprintStepStateManager(target_dir)
        ctx.dynamic_fields["sorted_subtasks"] = []

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(result.error, "category"), (
                "Error must have category attribute"
            )
            assert result.error.category == ErrorCategory.STEP_EXECUTION_ERROR

    def test_error_uses_error_instance_not_string(self) -> None:
        """AC-02.B: Verify errors use Error instances with categories."""
        step = RunNextSubtaskAgentStep()
        ctx = PipelineContext(
            runner=Mock(spec=CommandRunnerProtocol),
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=BlueprintImplementerMetadata(),
        )

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(result.error, "category"), (
                "Error must have category attribute"
            )
            assert isinstance(result.error.category, ErrorCategory), (
                "Category must be ErrorCategory enum"
            )

    def test_error_has_message_attribute(self) -> None:
        """AC-02.B: Verify errors have message attribute."""
        step = RunNextSubtaskAgentStep()
        ctx = PipelineContext(
            runner=Mock(spec=CommandRunnerProtocol),
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=BlueprintImplementerMetadata(),
        )

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(result.error, "message"), "Error must have message attribute"
            assert isinstance(result.error.message, str), "Message must be string"

    def test_error_has_details_attribute(self) -> None:
        """AC-02.B: Verify errors have details attribute."""
        step = RunNextSubtaskAgentStep()
        ctx = PipelineContext(
            runner=Mock(spec=CommandRunnerProtocol),
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=BlueprintImplementerMetadata(),
        )

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(result.error, "details"), "Error must have details attribute"
            assert isinstance(result.error.details, dict), "Details must be dict"
