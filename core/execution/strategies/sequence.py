"""Sequence step execution strategy with gating support."""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

from opencode_pipelines.core.execution.base import ExecutionStrategy
from opencode_pipelines.core.execution.gating import (
    create_gating_manager_from_context,
    generate_step_token,
)
from opencode_pipelines.core.steps.composite import StepSequence

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.executor import PipelineExecutor
    from opencode_pipelines.core.steps.base import BaseStep


class SequenceExecutionStrategy(ExecutionStrategy):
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
        step: BaseStep[object],
        context: PipelineContext[object],
        executor: PipelineExecutor,
    ) -> PipelineContext[object]:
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
            sequence_obj: StepSequence | list[BaseStep[object]] = step
        elif isinstance(step, list):
            sequence_obj = step
        else:
            raise TypeError(
                f"SequenceExecutionStrategy requires StepSequence or list, got {type(step)}"
            )

        # Extract steps from sequence or use directly if already a list
        if isinstance(sequence_obj, StepSequence):
            steps: list[BaseStep[object]] = sequence_obj.steps
        elif isinstance(sequence_obj, list):
            steps = sequence_obj
        else:
            raise ValueError(
                f"Expected StepSequence or list of steps, got {type(sequence_obj)}"
            )

        # Initialize gating from context start_at if needed
        if context.gating is None or (
            context.start_at is not None
            and getattr(context.gating, "target", None) != context.start_at
        ):
            with contextlib.suppress(AttributeError, TypeError):
                context = context.replace(
                    gating=create_gating_manager_from_context(context.start_at)
                )

        # Use GatingManager if available (primary path with index support)
        if context.gating is not None:
            return self._execute_with_gating_manager(steps, context, executor)

        # Legacy start_at gating fallback
        if context.start_at is not None:
            if isinstance(context.start_at, int):
                return self._execute_index_gated_for_steps(steps, context, executor)
            return self._execute_slug_gated_legacy_for_steps(steps, context, executor)

        # No gating - execute all steps normally
        for step_item in steps:
            ctx = executor._visit(step_item, context)
            context = ctx

        return context

    def _execute_with_gating_manager(
        self,
        steps: list[BaseStep[object]],
        ctx: PipelineContext[object],
        executor: PipelineExecutor,
    ) -> PipelineContext[object]:
        """Execute using GatingManager for slug and index-based gating.

        Args:
            steps: List of steps to execute
            ctx: Context with gating manager initialized
            executor: Executor for delegation and tracing
        """
        gating = ctx.gating

        if gating is None:
            return self._execute_slug_gated_legacy_for_steps(steps, ctx, executor)

        total_steps = len(steps)

        for i, step_item in enumerate(steps):
            token = generate_step_token(step_item.slug, f"sequence-{id(steps)}")

            # Check if we should skip based on GatingManager
            should_skip_by_slug = gating.should_skip_step(step_item.slug)
            should_skip_by_index = gating.should_skip_index(i, total_steps)

            # Determine if this step is the target (should not be skipped)
            is_target_step: bool = False

            # For slug-based targeting
            if isinstance(gating.target, str):
                is_target_step = self._contains_slug(step_item, gating.target)

            # For index-based targeting
            elif isinstance(gating.target, int):
                resolved_target_index = gating._resolve_negative_index(
                    gating.target, total_steps
                )
                is_target_step = i == resolved_target_index

            # Skip if gated and not the target step
            if (should_skip_by_slug or should_skip_by_index) and not is_target_step:
                executor._record_skip(step_item.slug)
                continue

            # Unlock gating when we reach the target
            unlocked = gating.unlock_if_match_with_index(
                slug=step_item.slug,
                unique_id=token.unique_id,
                current_index=i,
                total_steps=total_steps,
            )

            # Clear start_at after unlocking via index match or slug match
            if unlocked:
                ctx = ctx.replace(start_at=None)

            ctx = executor._visit(step_item, ctx)

        return ctx

    def _execute_index_gated_for_steps(
        self,
        steps: list[BaseStep[object]],
        ctx: PipelineContext[object],
        executor: PipelineExecutor,
    ) -> PipelineContext[object]:
        """Execute starting from a specific index.

        Args:
            steps: List of steps to execute
            ctx: Context with start_at as integer index
            executor: Executor for delegation and tracing
        """
        start_idx = ctx.start_at

        if not isinstance(start_idx, int):
            return self._execute_slug_gated_legacy_for_steps(steps, ctx, executor)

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
        steps: list[BaseStep[object]],
        ctx: PipelineContext[object],
        executor: PipelineExecutor,
    ) -> PipelineContext[object]:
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

                if (
                    has_started
                    and target_slug is not None
                    and step_item.slug == target_slug
                    and ctx.start_at == target_slug
                ):
                    ctx = ctx.replace(start_at=None)
            except (AttributeError, TypeError):
                pass

        return ctx

    def _contains_slug(self, step: BaseStep[object], slug: str) -> bool:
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
