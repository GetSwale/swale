"""Loop sequence execution strategy with iteration tracking."""

from __future__ import annotations

from contextlib import suppress
from typing import TYPE_CHECKING

from opencode_pipelines.core.execution.base import ExecutionStrategy
from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.executor import PipelineExecutor
    from opencode_pipelines.core.steps.base import BaseStep


class LoopExecutionStrategy(ExecutionStrategy):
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
        step: BaseStep[object],
        context: PipelineContext[object],
        executor: PipelineExecutor,
    ) -> PipelineContext[object]:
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

        loop_step: LoopSequence = step

        # Ensure gating is initialized
        if context.gating is None or (
            context.start_at is not None
            and getattr(context.gating, "target", None) != context.start_at
        ):
            with suppress(AttributeError, TypeError):
                from opencode_pipelines.core.execution.gating import (
                    create_gating_manager_from_context,
                )

                context = context.replace(
                    gating=create_gating_manager_from_context(context.start_at)
                )

        # Determine max_loops from various sources
        gating = context.gating
        safe_slug = executor._sanitize_slug(loop_step.slug)

        # Initialize max_loops with default value
        max_loops: int = loop_step.max_loops if loop_step.max_loops is not None else 1

        if gating is not None and hasattr(gating, "get_max_loops"):
            try:
                gating_class_name = gating.__class__.__name__
                if gating_class_name != "GatingManager":
                    _gating_max = gating.get_max_loops(loop_step.slug)
                    if isinstance(_gating_max, int):
                        max_loops = _gating_max
                else:
                    if (
                        hasattr(context, "dynamic_fields")
                        and f"max_{safe_slug}_loops" in context.dynamic_fields
                    ):
                        _max_loops_val = context.dynamic_fields[
                            f"max_{safe_slug}_loops"
                        ]
                        if isinstance(_max_loops_val, int):
                            max_loops = _max_loops_val
                        elif (
                            isinstance(_max_loops_val, str) and _max_loops_val.isdigit()
                        ):
                            max_loops = int(_max_loops_val)
                    else:
                        _ctx_max = getattr(context, f"max_{safe_slug}_loops", None)
                        if isinstance(_ctx_max, int):
                            max_loops = _ctx_max
            except (AttributeError, TypeError):
                pass  # Keep default max_loops
        else:
            if (
                hasattr(context, "dynamic_fields")
                and f"max_{safe_slug}_loops" in context.dynamic_fields
            ):
                _max_loops_val = context.dynamic_fields[f"max_{safe_slug}_loops"]
                if isinstance(_max_loops_val, int):
                    max_loops = _max_loops_val
                elif isinstance(_max_loops_val, str) and _max_loops_val.isdigit():
                    max_loops = int(_max_loops_val)
            else:
                _ctx_max = getattr(context, f"max_{safe_slug}_loops", None)
                if isinstance(_ctx_max, int):
                    max_loops = _ctx_max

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
            with suppress(AttributeError, TypeError):
                is_start_target = context.start_at is not None and (
                    loop_step.slug == context.start_at
                    or self._contains_slug(loop_step, str(context.start_at))
                )

            if not is_start_target and loop_step.condition is not None:
                with suppress(Exception):
                    if not loop_step.condition(context):
                        break

            logical_iteration = current_iteration + 1

            with suppress(AttributeError, TypeError):
                if context.start_at is None and context.gating is not None:
                    gating_reset = getattr(context.gating, "reset", None)
                    if gating_reset:
                        gating_reset()

            print(f"\n    ▶ Iteration {logical_iteration}/{max_loops}")

            context = context.replace(total_loops=context.total_loops + 1)
            context.dynamic_fields[iteration_attr] = logical_iteration

            try:
                if isinstance(loop_step.steps, list):
                    from opencode_pipelines.core.execution.strategies.sequence import (
                        SequenceExecutionStrategy,
                    )
                    from opencode_pipelines.core.steps.composite import StepSequence

                    # Wrap list in StepSequence for type compatibility
                    wrapped_seq = StepSequence()
                    for s in loop_step.steps:
                        wrapped_seq.add_step(s)
                    seq_strategy: SequenceExecutionStrategy = (
                        SequenceExecutionStrategy()
                    )
                    context = seq_strategy.execute(wrapped_seq, context, executor)
                else:
                    context = executor._visit(loop_step.steps, context)
            except Exception as e:
                print(f"    ⚠️  {type(e).__name__}: {e}")
                raise

            with suppress(AttributeError, TypeError):
                if (
                    context.gating
                    and getattr(context.gating, "is_unlocked", False)
                    and context.start_at is not None
                ):
                    context = context.replace(start_at=None)

            current_iteration = self._get_iteration_value(context, iteration_attr)
            context.dynamic_fields[iteration_attr] = current_iteration

            with suppress(AttributeError, TypeError):
                if hasattr(context, "__dict__"):
                    context.__dict__[iteration_attr] = current_iteration

            with suppress(Exception):
                if loop_step.condition is not None and not loop_step.condition(context):
                    break

        return context

    def _get_iteration_value(
        self, ctx: PipelineContext[object], iteration_attr: str
    ) -> int:
        """Get iteration value from context.

        Args:
            ctx: Current pipeline context
            iteration_attr: Attribute name for iteration tracking

        Returns:
            Current iteration count as integer
        """
        if hasattr(ctx, "dynamic_fields") and iteration_attr in ctx.dynamic_fields:
            _iter_val = ctx.dynamic_fields[iteration_attr]
            if isinstance(_iter_val, int):
                return _iter_val
            if isinstance(_iter_val, str) and _iter_val.isdigit():
                return int(_iter_val)

        with suppress(AttributeError, TypeError):
            _attr_val = getattr(ctx, iteration_attr, 0)
            if isinstance(_attr_val, int):
                return _attr_val
        return 0

    def _contains_slug(self, step: BaseStep[object], slug: str) -> bool:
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
