"""Loop sequence execution strategy with iteration tracking."""

from __future__ import annotations

from typing import TYPE_CHECKING, Generic, TypeVar

from opencode_pipelines.core.execution.base import ExecutionStrategy
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence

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
        executor: PipelineExecutor[T],
    ) -> PipelineContext[T]:
        """Execute a loop sequence with iteration tracking.

        Args:
            step: The LoopSequence to execute (type-checked at runtime)
            context: Current pipeline execution context
            executor: PipelineExecutor for delegation

        Returns:
            Updated PipelineContext after all iterations complete

        Note:
            Exceptions from inner steps are now captured in ExecutionResult objects
            rather than being re-raised. The functional error handling pattern is used.
        """
        if not isinstance(step, LoopSequence):
            raise TypeError(
                f"LoopExecutionStrategy requires LoopSequence, got {type(step)}"
            )

        loop_step: LoopSequence[T] = step

        # Ensure gating is initialized
        try:
            if context.gating is None or (
                context.start_at is not None
                and getattr(context.gating, "target", None) != context.start_at
            ):
                from opencode_pipelines.core.gating import (
                    create_gating_manager_from_context,
                )

                context = context.replace(
                    gating=create_gating_manager_from_context(context.start_at)
                )
        except (AttributeError, TypeError):
            pass

        # Determine max_loops from various sources
        gating = context.gating
        safe_slug = executor._sanitize_slug(loop_step.slug)

        if gating is not None and hasattr(gating, "get_max_loops"):
            try:
                gating_class_name = gating.__class__.__name__
                if gating_class_name != "GatingManager":
                    max_loops = gating.get_max_loops(loop_step.slug)
                else:
                    if (
                        hasattr(context, "dynamic_fields")
                        and f"max_{safe_slug}_loops" in context.dynamic_fields
                    ):
                        max_loops = context.dynamic_fields[f"max_{safe_slug}_loops"]
                    else:
                        max_loops = getattr(
                            context,
                            f"max_{safe_slug}_loops",
                            loop_step.max_loops
                            if loop_step.max_loops is not None
                            else 1,
                        )
            except (AttributeError, TypeError):
                max_loops = (
                    loop_step.max_loops if loop_step.max_loops is not None else 1
                )
        else:
            if (
                hasattr(context, "dynamic_fields")
                and f"max_{safe_slug}_loops" in context.dynamic_fields
            ):
                max_loops = context.dynamic_fields[f"max_{safe_slug}_loops"]
            else:
                max_loops = getattr(
                    context,
                    f"max_{safe_slug}_loops",
                    loop_step.max_loops if loop_step.max_loops is not None else 1,
                )

        print("\n  ────────────────────────────────────")
        print(f"    {loop_step.name} (max: {max_loops})")
        print("  ────────────────────────────────────")

        iteration_attr = f"{safe_slug}_iteration"

        # Reset iteration counter for fresh entry into this loop
        context.dynamic_fields[iteration_attr] = 0

        # Main loop execution
        while True:
            current_iteration = self._get_iteration_value(context, iteration_attr)

            if current_iteration >= max_loops:
                print(
                    f"\n    Max loops reached ({max_loops}). Exiting '{loop_step.name}'."
                )
                break

            is_start_target = False
            try:
                is_start_target = context.start_at is not None and (
                    loop_step.slug == context.start_at
                    or self._contains_slug(loop_step, str(context.start_at))
                )
            except (AttributeError, TypeError):
                pass

            if not is_start_target and loop_step.condition is not None:
                try:
                    if not loop_step.condition(context):
                        break
                except Exception:
                    break

            logical_iteration = current_iteration + 1

            try:
                if context.start_at is None and context.gating is not None:
                    gating_reset = getattr(context.gating, "reset", None)
                    if gating_reset:
                        gating_reset()
            except (AttributeError, TypeError):
                pass

            print(f"\n    ▶ Iteration {logical_iteration}/{max_loops}")

            context = context.replace(total_loops=context.total_loops + 1)
            context.dynamic_fields[iteration_attr] = logical_iteration

            try:
                if isinstance(loop_step.steps, list):
                    from opencode_pipelines.core.execution.strategies.sequence import (
                        SequenceExecutionStrategy,
                    )

                    seq_strategy: SequenceExecutionStrategy[T] = (
                        SequenceExecutionStrategy()
                    )
                    context = seq_strategy.execute(loop_step.steps, context, executor)  # type: ignore[arg-type]
                else:
                    context = executor._visit(loop_step.steps, context)
            except Exception as e:
                print(f"    ⚠️  {type(e).__name__}: {e}")
                raise

            try:
                if context.gating and getattr(context.gating, "is_unlocked", False):
                    if context.start_at is not None:
                        context = context.replace(start_at=None)
            except (AttributeError, TypeError):
                pass

            current_iteration = self._get_iteration_value(context, iteration_attr)
            context.dynamic_fields[iteration_attr] = current_iteration

            try:
                if hasattr(context, "__dict__"):
                    context.__dict__[iteration_attr] = current_iteration
            except (AttributeError, TypeError):
                pass

            try:
                if loop_step.condition is not None and not loop_step.condition(context):
                    break
            except Exception:
                break

        return context

    def _get_iteration_value(self, ctx: PipelineContext[T], iteration_attr: str) -> int:
        """Get iteration value from context.

        Args:
            ctx: Current pipeline context
            iteration_attr: Attribute name for iteration tracking

        Returns:
            Current iteration count as integer
        """
        if hasattr(ctx, "dynamic_fields") and iteration_attr in ctx.dynamic_fields:
            try:
                return int(ctx.dynamic_fields[iteration_attr])
            except (ValueError, TypeError):
                pass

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

        try:
            if hasattr(step, "contains_slug"):
                return step.contains_slug(slug)
        except Exception:
            pass

        if hasattr(step, "child_slugs"):
            child_slugs = getattr(step, "child_slugs", [])
            if slug in child_slugs:
                return True

        if isinstance(step, (LoopSequence, StepSequence)):
            for child in getattr(step, "steps", []):
                try:
                    if hasattr(child, "slug") and child.slug == slug:
                        return True

                    if self._contains_slug(child, slug):
                        return True
                except Exception:
                    pass

        return False
