"""Sequence step execution strategy with gating support."""

from __future__ import annotations

from typing import TYPE_CHECKING, Generic, TypeVar, Union

from opencode_pipelines.core.steps.composite import StepSequence
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.execution.base import ExecutionStrategy
from opencode_pipelines.core.gating import generate_step_token, GatingState

if TYPE_CHECKING:
    from opencode_pipelines.core.executor import PipelineExecutor

T = TypeVar("T")


class SequenceExecutionStrategy(ExecutionStrategy[T], Generic[T]):
    """Execution strategy for StepSequence instances.

    Handles execution of composite nodes with full gating support:
    - GatingManager-based slug/index gating (primary path)
    - Legacy start_at gating fallback
    - No-gating direct execution
    - Delegates nested steps via visitor._visit() for recursive structures

    This strategy supports both StepSequence objects and plain lists of BaseStep.
    """

    def execute(
        self,
        step: BaseStep[T],
        context: PipelineContext[T],
        executor: "PipelineExecutor[T]"
    ) -> PipelineContext[T]:
        """Execute a sequence of steps with gating logic.

        Args:
            step: StepSequence or list of BaseStep instances to execute (type-checked at runtime)
            context: Current pipeline execution context
            executor: Executor for delegation and tracing

        Returns:
            Updated PipelineContext after all steps complete

        Raises:
            ValueError: If step is neither StepSequence nor list
        """
        # Type-check and handle both StepSequence and plain lists
        if isinstance(step, StepSequence):
            sequence_obj: Union[StepSequence[T], list[BaseStep[T]]] = step
        elif isinstance(step, list):
            sequence_obj = step
        else:
            raise TypeError(f"SequenceExecutionStrategy requires StepSequence or list, got {type(step)}")

        # Extract steps from sequence or use directly if already a list
        if isinstance(sequence_obj, StepSequence):
            steps: list[BaseStep[T]] = sequence_obj.steps
        elif isinstance(sequence_obj, list):
            steps = sequence_obj
        else:
            raise ValueError(f"Expected StepSequence or list of steps, got {type(sequence_obj)}")

        # Initialize gating from context start_at if needed
        if context.gating is None or (context.start_at is not None and getattr(context.gating, 'target', None) != context.start_at):
            from opencode_pipelines.core.gating import create_gating_manager_from_context

            try:
                context = context.replace(
                    gating=create_gating_manager_from_context(context.start_at)
                )
            except (AttributeError, TypeError):
                pass

        # Use GatingManager if available
        if context.gating is not None:
            return self._execute_slug_gated_for_steps(steps, context, executor)

        # Legacy start_at gating fallback
        if context.start_at is not None:
            if isinstance(context.start_at, int):
                return self._execute_index_gated_for_steps(steps, context, executor)
            else:
                return self._execute_slug_gated_legacy_for_steps(steps, context, executor)

        # No gating - execute all steps normally
        for step_item in steps:
            ctx = executor._visit(step_item, context)
            context = ctx

        return context

    def _execute_slug_gated_for_steps(
        self,
        steps: list[BaseStep[T]],
        ctx: PipelineContext[T],
        executor: "PipelineExecutor[T]"
    ) -> PipelineContext[T]:
        """Execute starting from a specific slug using GatingManager.

        Args:
            steps: List of steps to execute
            ctx: Context with gating manager initialized
            executor: Executor for delegation and tracing
        """
        gating = ctx.gating

        if gating is None:
            return self._execute_slug_gated_legacy_for_steps(steps, ctx, executor)

        # Resolve negative index for comparison (if target is an int)
        resolved_target_index: int | None = None
        
        try:
            if isinstance(gating.target, int):
                total_steps = len(steps)
                if gating.target < 0:
                    resolved_idx = total_steps + gating.target
                    if resolved_idx <= 0:
                        resolved_target_index = 0
                    elif resolved_idx >= total_steps:
                        resolved_target_index = total_steps
                    else:
                        resolved_target_index = resolved_idx
                else:
                    resolved_target_index = gating.target
        except (AttributeError, TypeError):
            pass

        for i, step_item in enumerate(steps):
            step_contains_target = False
            
            try:
                if isinstance(gating.target, str):
                    step_contains_target = self._contains_slug(step_item, gating.target)
            except (AttributeError, TypeError):
                pass

            is_target_index = resolved_target_index is not None and i == resolved_target_index
            
            should_skip = False
            try:
                should_skip = (
                    gating.should_skip_step(step_item.slug)
                    and not step_contains_target
                    and not is_target_index
                )
            except (AttributeError, TypeError):
                pass

            if should_skip:
                executor._record_skip(step_item.slug)
                continue

            token = generate_step_token(step_item.slug, f"sequence-{id(steps)}")

            try:
                if step_contains_target or is_target_index:
                    gating.unlock_if_match(step_item.slug, token.unique_id)

                    if is_target_index:
                        object.__setattr__(gating, "state", GatingState.UNLOCKED)

                    if step_item.slug == gating.target and ctx.start_at is not None:
                        ctx = ctx.replace(start_at=None)
            except (AttributeError, TypeError):
                pass

            ctx = executor._visit(step_item, ctx)

            try:
                if gating.unlock_if_match(step_item.slug, token.unique_id) or is_target_index:
                    if ctx.start_at is not None:
                        ctx = ctx.replace(start_at=None)
            except (AttributeError, TypeError):
                pass

        return ctx

    def _execute_index_gated_for_steps(
        self,
        steps: list[BaseStep[T]],
        ctx: PipelineContext[T],
        executor: "PipelineExecutor[T]"
    ) -> PipelineContext[T]:
        """Execute starting from a specific index.

        Args:
            steps: List of steps to execute
            ctx: Context with start_at as integer index
            executor: Executor for delegation and tracing
        """
        start_idx = ctx.start_at

        if not isinstance(start_idx, int):
            return self._execute_slug_gated_for_steps(steps, ctx, executor)

        total_steps = len(steps)
        if start_idx < 0:
            resolved_idx = total_steps + start_idx
            if resolved_idx <= 0:
                start_idx = 0
            elif resolved_idx >= total_steps:
                start_idx = total_steps - 1
            else:
                start_idx = resolved_idx

        for i, step_item in enumerate(steps):
            if i < start_idx:
                executor._record_skip(step_item.slug)
                continue
            
            ctx = executor._visit(step_item, ctx)

        return ctx

    def _execute_slug_gated_legacy_for_steps(
        self,
        steps: list[BaseStep[T]],
        ctx: PipelineContext[T],
        executor: "PipelineExecutor[T]"
    ) -> PipelineContext[T]:
        """Legacy slug-based gating without GatingManager.

        Args:
            steps: List of steps to execute
            ctx: Context with start_at as target slug
            executor: Executor for delegation and tracing
        """
        target_slug = ctx.start_at

        if not isinstance(target_slug, str):
            return self._execute_index_gated_for_steps(steps, ctx, executor)

        has_started = False

        for step_item in steps:
            if not has_started:
                match_exact = step_item.slug == target_slug
                match_contains = self._contains_slug(step_item, target_slug)

                if match_exact or match_contains:
                    has_started = True
                else:
                    executor._record_skip(step_item.slug)
                    continue

            ctx = executor._visit(step_item, ctx)

            try:
                if (
                    has_started
                    and target_slug is not None
                    and step_item.slug != target_slug
                    and self._contains_slug(step_item, target_slug)
                ):
                    ctx = ctx.replace(start_at=None)
                    break

                elif (
                    has_started
                    and target_slug is not None
                    and step_item.slug == target_slug
                    and ctx.start_at == target_slug
                ):
                    ctx = ctx.replace(start_at=None)
            except (AttributeError, TypeError):
                pass

        return ctx

    def _contains_slug(self, step: BaseStep[T], slug: str) -> bool:
        """Check if a step contains the given slug.

        Args:
            step: The step to check
            slug: Target slug to search for

        Returns:
            True if slug is found in step or its children
        """
        try:
            if hasattr(step, "contains_slug"):
                return step.contains_slug(slug)
        except Exception:
            pass

        if isinstance(step, StepSequence):
            for child in getattr(step, "steps", []):
                if self._contains_slug(child, slug):
                    return True

        return False