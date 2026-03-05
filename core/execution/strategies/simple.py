"""Simple step execution strategy for leaf nodes."""

from __future__ import annotations

from typing import Any

from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from opencode_pipelines.core.executor import PipelineExecutor

from opencode_pipelines.core.steps.simple import SimpleStep
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.execution.base import ExecutionStrategy
from opencode_pipelines.core.exceptions import (
    PipelineStop,
    MaxLoopsExceeded,
    HumanReviewRequired,
    NonTestEditsDetected,
)

T = TypeVar("T")


class SimpleExecutionStrategy(ExecutionStrategy[T], Generic[T]):
    """Execution strategy for SimpleStep instances.

    Handles execution of leaf nodes in the step tree:
    - Records step execution trace
    - Calls step._execute() directly (no delegation needed)
    - Creates checkpoints after key steps for resilience
    - Propagates control-flow exceptions without wrapping

    This is a leaf strategy that does not delegate to visitor.
    """

    def execute(
        self,
        step: BaseStep[T],
        context: PipelineContext[T],
        executor: "PipelineExecutor"
    ) -> PipelineContext[T]:
        """Execute a simple step and return updated context.

        Args:
            step: The SimpleStep instance to execute (type-checked at runtime)
            context: Current pipeline execution context
            executor: PipelineExecutor for trace recording and checkpoints

        Returns:
            Updated PipelineContext after execution completes

        Raises:
            RuntimeError: If step._execute() fails with unexpected exception
            PipelineStop, MaxLoopsExceeded, HumanReviewRequired, NonTestEditsDetected:
                Control-flow exceptions that propagate without wrapping
        """
        # Type-check and cast to SimpleStep for attribute access
        if not isinstance(step, SimpleStep):
            raise TypeError(f"SimpleExecutionStrategy requires SimpleStep, got {type(step)}")

        simple_step: SimpleStep[T] = step  # type: ignore[assignment]
        executor._record_run(simple_step.slug)  # type: ignore[attr-defined]

        try:
            if hasattr(simple_step, "_execute"):
                result = simple_step._execute(context)
            else:
                raise AttributeError(f"Step '{simple_step.slug}' has no _execute method")

            new_ctx = result

            executor._create_checkpoint_after_step(simple_step.slug, new_ctx)  # type: ignore[attr-defined]

            return new_ctx

        except (PipelineStop, MaxLoopsExceeded, HumanReviewRequired, NonTestEditsDetected):
            raise
        except Exception as e:
            raise RuntimeError(f"Step '{simple_step.slug}' failed: {e}") from e