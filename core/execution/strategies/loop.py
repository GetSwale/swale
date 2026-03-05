"""Loop sequence execution strategy with iteration tracking."""

from __future__ import annotations

from typing import TYPE_CHECKING, Generic, TypeVar

from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.execution.base import ExecutionStrategy
from opencode_pipelines.core.exceptions import PipelineStop

if TYPE_CHECKING:
    from opencode_pipelines.core.executor import PipelineExecutor

T = TypeVar("T")


class LoopExecutionStrategy(ExecutionStrategy[T], Generic[T]):
    """Execution strategy for LoopSequence instances.

    Handles iterative execution with double-gating semantics:
    1. Operational Constraint: exit if current_iteration >= max_loops
    2. Business Logic: exit if loop.condition(ctx) returns False

    Features:
    - Independent iteration tracking per loop (nested loops supported)
    - GatingManager integration for loop limits
    - Iteration counter reset on fresh entry
    - Delegates inner sequence via visitor._visit() or direct gating methods
    """

    def execute(
        self,
        step: BaseStep[T],
        context: PipelineContext[T],
        executor: "PipelineExecutor"  # type: ignore[valid-type]
    ) -> PipelineContext[T]:
        """Execute a loop sequence with iteration tracking.

        Args:
            step: The LoopSequence to execute (type-checked at runtime)
            context: Current pipeline execution context
            executor: PipelineExecutor for delegation

        Returns:
            Updated PipelineContext after all iterations complete

        Raises:
            PipelineStop: If raised by steps inside the loop (e.g., HumanReviewRequired)
        """
        # Type-check and cast to LoopSequence for attribute access
        if not isinstance(step, LoopSequence):
            raise TypeError(f"LoopExecutionStrategy requires LoopSequence, got {type(step)}")

        loop_step: LoopSequence[T] = step  # type: ignore[assignment]
        # Ensure gating is initialized
        if context.gating is None or (context.start_at is not None and context.gating.target != context.start_at):  # type: ignore[attr-defined]
            from opencode_pipelines.core.gating import create_gating_manager_from_context

            try:
                context = context.replace(
                    gating=create_gating_manager_from_context(context.start_at)
                )
            except (AttributeError, TypeError):
                pass

        # Determine max_loops from various sources
        gating = context.gating
        safe_slug = executor._sanitize_slug(loop_step.slug)  # type: ignore[attr-defined]

        if gating is not None and hasattr(gating, "get_max_loops"):
            from opencode_pipelines.core.gating import GatingManager

            gating_class_name = gating.__class__.__name__
            if gating_class_name != "GatingManager":
                max_loops = gating.get_max_loops(loop_step.slug)
            else:
                if hasattr(context, "dynamic_fields") and f"max_{safe_slug}_loops" in context.dynamic_fields:
                    max_loops = context.dynamic_fields[f"max_{safe_slug}_loops"]
                else:
                    max_loops = getattr(
                        context, f"max_{safe_slug}_loops", loop_step.max_loops if loop_step.max_loops is not None else 1
                    )
        else:
            if hasattr(context, "dynamic_fields") and f"max_{safe_slug}_loops" in context.dynamic_fields:
                max_loops = context.dynamic_fields[f"max_{safe_slug}_loops"]
            else:
                max_loops = getattr(
                    context, f"max_{safe_slug}_loops", loop_step.max_loops if loop_step.max_loops is not None else 1
                )

        print(f"\n  ────────────────────────────────────")
        print(f"    {loop_step.name} (max: {max_loops})")
        print(f"  ────────────────────────────────────")

        iteration_attr = f"{safe_slug}_iteration"

        # Reset iteration counter for fresh entry into this loop
        context.dynamic_fields[iteration_attr] = 0

        # Main loop execution
        while True:
            current_iteration = self._get_iteration_value(context, iteration_attr)

            if current_iteration >= max_loops:
                print(f"\n    Max loops reached ({max_loops}). Exiting '{loop_step.name}'.")
                break

            is_start_target = (
                context.start_at is not None
                and (loop_step.slug == context.start_at or self._contains_slug(loop_step, str(context.start_at)))  # type: ignore[arg-type]
            )
            if not is_start_target and loop_step.condition is not None and not loop_step.condition(context):
                break

            logical_iteration = current_iteration + 1

            if context.start_at is None and context.gating is not None:
                gating_reset = getattr(context.gating, "reset", None)
                if gating_reset:
                    gating_reset()

            print(f"\n    ▶ Iteration {logical_iteration}/{max_loops}")

            context = context.replace(total_loops=context.total_loops + 1)
            context.dynamic_fields[iteration_attr] = logical_iteration

            try:
                if isinstance(loop_step.steps, list):
                    from opencode_pipelines.core.execution.strategies.sequence import SequenceExecutionStrategy

                    seq_strategy: SequenceExecutionStrategy = SequenceExecutionStrategy()
                    context = seq_strategy.execute(loop_step.steps, context, executor)  # type: ignore[arg-type]
                else:
                    context = executor._visit(loop_step.steps, context)  # type: ignore[attr-defined]

                if context.gating and context.gating.is_unlocked and context.start_at is not None:
                    context = context.replace(start_at=None)

                current_iteration = self._get_iteration_value(context, iteration_attr)
                context.dynamic_fields[iteration_attr] = current_iteration
                try:
                    context.__dict__[iteration_attr] = current_iteration
                except (AttributeError, TypeError):
                    try:
                        if type(context).__name__ != "PipelineContext":
                            object.__setattr__(context, iteration_attr, current_iteration)
                    except (AttributeError, TypeError):
                        pass

            except PipelineStop as e:
                print(f"    ⚠️  {type(e).__name__}: {e}")
                raise

            if loop_step.condition is not None and not loop_step.condition(context):
                break

        return context

    def _get_iteration_value(
        self,
        ctx: PipelineContext[T],
        iteration_attr: str
    ) -> int:
        """Get iteration value from context.

        Args:
            ctx: Current pipeline context
            iteration_attr: Attribute name for iteration tracking

        Returns:
            Current iteration count as integer
        """
        if hasattr(ctx, "dynamic_fields") and iteration_attr in ctx.dynamic_fields:
            return int(ctx.dynamic_fields[iteration_attr])

        try:
            return getattr(ctx, iteration_attr, 0)
        except (AttributeError, TypeError):
            return 0

    def _contains_slug(self, step: BaseStep[T], slug: str) -> bool:
        """Check if a step contains the given slug (for nested sequences).

        Args:
            step: The step to check
            slug: Target slug to search for

        Returns:
            True if slug is found in step or its children
        """
        if slug is None:
            return False

        if hasattr(step, "contains_slug"):
            try:
                return step.contains_slug(slug)  # type: ignore[attr-defined]
            except Exception:
                pass

        if hasattr(step, "child_slugs"):
            child_slugs = getattr(step, "child_slugs", [])
            if slug in child_slugs:
                return True

        if isinstance(step, (LoopSequence, StepSequence)):  # type: ignore[name-defined]
            for child in getattr(step, "steps", []):
                if hasattr(child, "slug") and child.slug == slug:
                    return True

                if self._contains_slug(child, slug):
                    return True

        return False