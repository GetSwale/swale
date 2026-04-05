"""Simple step execution strategy for leaf nodes."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.executor import PipelineExecutor
    from opencode_pipelines.core.steps.base import BaseStep

from opencode_pipelines.core.execution.base import ExecutionStrategy
from opencode_pipelines.core.steps.fn import FnStep


class SimpleExecutionStrategy(ExecutionStrategy):
    """Execution strategy for FnStep instances.

    Handles execution of leaf nodes in the step tree:
    - Records step execution trace
    - Calls step._execute() directly (no delegation needed)
    - Creates checkpoints after key steps for resilience
    - Propagates control-flow exceptions without wrapping

    This is a leaf strategy that does not delegate to visitor.
    """

    def execute(
        self,
        step: BaseStep[object],
        context: PipelineContext[object],
        executor: PipelineExecutor,
    ) -> PipelineContext[object]:
        """Execute a simple step and return result.

        Args:
            step: The FnStep instance to execute (type-checked at runtime)
            context: Current pipeline execution context
            executor: PipelineExecutor for trace recording and checkpoints

        Returns:
            ExecutionResult with updated context on success, or raises RuntimeError on unexpected failure

        Note:
            Exceptions from FnStep are now captured in ExecutionResult objects
            rather than being re-raised. The functional error handling pattern is used.
            The executor's _handle_result() will process the ExecutionResult.
        """
        if not isinstance(step, FnStep):
            raise TypeError(
                f"SimpleExecutionStrategy requires FnStep, got {type(step)}"
            )

        fn_step: FnStep[object] = step

        executor._record_run(fn_step.slug)

        try:
            if hasattr(fn_step, "_execute"):
                result = fn_step._execute(context)
            else:
                raise AttributeError(f"Step '{fn_step.slug}' has no _execute method")

            return cast("PipelineContext[object]", result)

        except Exception as e:
            # Exceptions are now captured in ExecutionResult by FnStep, so this shouldn't happen
            # If it does, wrap for debugging
            raise RuntimeError(f"Step '{fn_step.slug}' failed unexpectedly: {e}") from e
