"""Pipeline execution engine that decouples gating logic from blueprint classes."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, TypeVar, Generic, Union, Any
import sys
import os

# Add source directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

if TYPE_CHECKING:
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol

from opencode_pipelines.core.steps import (
    SimpleStep, StepSequence, LoopSequence
)
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.exceptions import (
    PipelineStop, MaxLoopsExceeded, HumanReviewRequired, NonTestEditsDetected
)
from opencode_pipelines.core.gating import generate_step_token

T = TypeVar("T")


@dataclass
class ExecutionTrace:
    """Records execution history for debugging and observability."""

    steps_run: list[str] = field(default_factory=list)
    steps_skipped: list[str] = field(default_factory=list)


class PipelineExecutor(Generic[T]):
    """Centralized execution engine that decouples gating/skipping logic from blueprint classes.

    This executor handles all step execution with proper support for:
    - Index-based start_at (skip N steps by index)
    - Slug-based start_at (skip until matching slug found)
    - Nested sequence gating
    - Exception handling and wrapping
    - Execution tracing for debugging

    Usage:
        executor = PipelineExecutor(trace_enabled=True)
        result = executor.execute(blueprint, context)
    """

    def __init__(self, trace_enabled: bool = False) -> None:
        self._trace_enabled = trace_enabled
        self._trace: ExecutionTrace | None = ExecutionTrace() if trace_enabled else None

    def _sanitize_slug(self, slug: str) -> str:
        """Convert hyphens in slug to underscores for Python attribute compatibility.

        This ensures loop slugs like 'custom-loop' become valid Python attributes
        like 'custom_loop'. Used consistently throughout the executor for slug handling.

        Args:
            slug: The original slug string (may contain hyphens)

        Returns:
            Sanitized slug with hyphens replaced by underscores
        """
        return slug.replace("-", "_")

    def _get_iteration_value(self, ctx: PipelineContext[T], iteration_attr: str) -> int:
        """Get iteration value from context, supporting both dynamic_fields and direct attributes."""
        # Check dynamic_fields first
        if hasattr(ctx, "dynamic_fields") and iteration_attr in ctx.dynamic_fields:
            return int(ctx.dynamic_fields[iteration_attr])

        # Fallback to direct attribute (for mocks or legacy objects)
        try:
            return getattr(ctx, iteration_attr, 0)
        except (AttributeError, TypeError):
            return 0

    def execute(self, blueprint: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute a blueprint (step or sequence) with the given context.

        Args:
            blueprint: A StepSequence or SimpleStep to execute
            ctx: The pipeline context

        Returns:
            Updated context after execution completes
        """
        # Ensure gating is initialized from context start_at if not already present
        if ctx.gating is None:
            from opencode_pipelines.core.gating import create_gating_manager_from_context
            ctx = ctx.replace(gating=create_gating_manager_from_context(ctx.start_at))

        try:
            return self._visit(blueprint, ctx)
        except Exception as e:
            # Only wrap unexpected exceptions; let control-flow exceptions propagate
            if isinstance(e, (PipelineStop, MaxLoopsExceeded, HumanReviewRequired, NonTestEditsDetected)):
                raise

            # Wrap all other exceptions with context about which step failed
            if hasattr(blueprint, 'slug'):
                slug = blueprint.slug
            else:
                slug = "unknown"

            import traceback
            # traceback.print_exc()

            raise RuntimeError(f"Step '{slug}' failed: {e}") from e

    def _visit(self, step: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Dispatch to appropriate visitor method based on step type."""
        # Ensure step has required attributes or handle gracefully
        if not hasattr(step, 'slug'):
             # If it's just a callable, wrap it in a SimpleStep or just run it?
             # For now, let's assume all steps should be BaseStep subclasses
             # but provide a fallback if possible.
             if callable(step):
                  result: PipelineContext[T] = step(ctx)
                  return result
             raise ValueError(f"Visited object {type(step)} has no 'slug' attribute")

        # Check if this specific step should run (step-level gating)
        if hasattr(step, 'should_run') and type(step).__name__ != 'LoopSequence' and not isinstance(step, LoopSequence):
            if not step.should_run(ctx):
                self._record_skip(step.slug)
                return ctx
        # If it doesn't have should_run, assume it should run

        # Handle different types explicitly to avoid recursion
        # Check by concrete class name to be extra safe against multiple inheritance or stale imports
        type_name = type(step).__name__

        if isinstance(step, LoopSequence):
            return self._visit_loop(step, ctx)

        elif isinstance(step, StepSequence):
            return self._visit_sequence(step, ctx)

        elif isinstance(step, SimpleStep):
            return self._visit_simple(step, ctx)

        else:
            # Fallback for custom step types
            return self._visit_generic(step, ctx)

    def _visit_sequence(self, sequence: Union[StepSequence[T], list[BaseStep[T]]], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Visit a StepSequence with gating logic.

        Accepts either a StepSequence object or a plain list of BaseStep objects
        (for LoopSequence compatibility).
        """
        # Extract steps list from sequence or use directly if already a list
        if isinstance(sequence, StepSequence):
            steps: list[BaseStep[T]] = sequence.steps
        elif isinstance(sequence, list):
            steps = sequence
        else:
             raise ValueError(f"Expected StepSequence or list of steps, got {type(sequence)}")

        # Check for changes in context that might require re-initializing gating
        if ctx.gating is None or (ctx.start_at is not None and ctx.gating.target != ctx.start_at):
            from opencode_pipelines.core.gating import create_gating_manager_from_context
            try:
                ctx = ctx.replace(gating=create_gating_manager_from_context(ctx.start_at))
            except (AttributeError, TypeError):
                # Fallback for mock contexts that don't support replace/gating slot
                pass

        # Use GatingManager if available in context
        if ctx.gating is not None:
            return self._execute_slug_gated_for_steps(steps, ctx)

        # Check if we have start_at gating configured
        if ctx.start_at is not None:
            if isinstance(ctx.start_at, int):
                return self._execute_index_gated_for_steps(steps, ctx)
            else:
                return self._execute_slug_gated_legacy_for_steps(steps, ctx)

        # No gating - execute all steps normally
        for step in steps:
            ctx = self._visit(step, ctx)

        return ctx

    def _execute_index_gated_for_steps(self, steps: list[BaseStep[T]], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute starting from a specific index (for plain lists)."""
        start_idx = ctx.start_at

        if not isinstance(start_idx, int):
            # This should not happen if called correctly, but we guard against it
            return self._execute_slug_gated_for_steps(steps, ctx)

        # Convert negative indices to positive (e.g., -1 means last step)
        total_steps = len(steps)
        if start_idx < 0:
            resolved_idx = total_steps + start_idx
            # Clamp to valid range [0, total_steps]
            if resolved_idx <= 0:
                resolved_idx = 0
            elif resolved_idx >= total_steps:
                resolved_idx = total_steps
        else:
            resolved_idx = start_idx

        # Skip steps before the start index
        for i, step in enumerate(steps):
            if i < resolved_idx:
                self._record_skip(step.slug)
                continue

            ctx = self._visit(step, ctx)

        return ctx

    def _execute_slug_gated_for_steps(self, steps: list[BaseStep[T]], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute starting from a specific slug using GatingManager (for plain lists)."""

        # Use GatingManager instead of local has_started flag
        gating = ctx.gating

        if gating is None:
            # Fallback to legacy behavior if gating not initialized
            return self._execute_slug_gated_legacy_for_steps(steps, ctx)

        # Resolve negative index for comparison (if target is an int)
        resolved_target_index: int | None = None
        if isinstance(gating.target, int):
            total_steps = len(steps)
            if gating.target < 0:
                resolved_idx = total_steps + gating.target
                # Clamp to valid range [0, total_steps]
                if resolved_idx <= 0:
                    resolved_target_index = 0
                elif resolved_idx >= total_steps:
                    resolved_target_index = total_steps
                else:
                    resolved_target_index = resolved_idx
            else:
                resolved_target_index = gating.target

        for i, step in enumerate(steps):
            # Check if this specific step should run (delegated to GatingManager)
            # For wrapped sequences, also check if they contain the target slug
            step_contains_target = self._contains_slug(step, gating.target) if isinstance(gating.target, str) else False

            # Special case for index-based gating with resolved negative indices
            is_target_index = (resolved_target_index is not None and i == resolved_target_index)
            should_skip = gating.should_skip_step(step.slug) and not step_contains_target and not is_target_index

            if should_skip:
                self._record_skip(step.slug)
                continue

            # Check for early unlock before visiting (for nested structures that contain target)
            token = generate_step_token(step.slug, f"sequence-{id(steps)}")
            # For sequences that contain the target OR index target, we MUST unlock before visiting
            if step_contains_target or is_target_index:
                gating.unlock_if_match(step.slug, token.unique_id)
                # For index gating, we manually unlock if match
                if is_target_index:
                    from opencode_pipelines.core.gating import GatingState
                    object.__setattr__(gating, 'state', GatingState.UNLOCKED)

                # Ensure start_at is cleared for backward compatibility if it matches exact slug
                if step.slug == gating.target and ctx.start_at is not None:
                    ctx = ctx.replace(start_at=None)

            ctx = self._visit(step, ctx)

            # Check for unlock after step execution (for simple steps that match target)
            if gating.unlock_if_match(step.slug, token.unique_id) or is_target_index:
                # Clear start_at once gating is unlocked
                if ctx.start_at is not None:
                    ctx = ctx.replace(start_at=None)

        return ctx

    def _execute_slug_gated_legacy_for_steps(self, steps: list[BaseStep[T]], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Legacy slug-based gating without GatingManager (fallback for plain lists)."""
        target_slug = ctx.start_at

        # Guard: only proceed with slug gating if target is actually a string
        if not isinstance(target_slug, str):
            return self._execute_index_gated_for_steps(steps, ctx)

        has_started = False

        for step in steps:
            # Check if this step matches the start_at slug
            if not has_started:
                match_exact = step.slug == target_slug
                match_contains = self._contains_slug(step, target_slug)

                if match_exact or match_contains:
                    has_started = True

                else:
                    self._record_skip(step.slug)
                    continue

            ctx = self._visit(step, ctx)

            # Special case: if we matched via contains_slug (not exact match),
            # clear start_at and break to skip remaining steps in this sequence
            if has_started and target_slug is not None and step.slug != target_slug and self._contains_slug(step, target_slug):
                from dataclasses import replace
                ctx = ctx.replace(start_at=None)
                break

            # If we just started and this was an exact match, clear start_at immediately
            elif has_started and target_slug is not None and step.slug == target_slug and ctx.start_at == target_slug:
                from dataclasses import replace
                ctx = ctx.replace(start_at=None)

            # Check if start_at was cleared by nested execution (for non-exact matches)
            elif has_started and target_slug is not None and ctx.start_at is None:
                # Nested execution cleared it - this is good, continue normally
                pass

            elif has_started and target_slug is not None and ctx.start_at == target_slug:
                # We executed a step but start_at wasn't cleared
                # This indicates the slug was matched but state wasn't properly managed
                # Force clear it to prevent repeated triggering
                from dataclasses import replace
                ctx = ctx.replace(start_at=None)

        return ctx

    def _execute_slug_gated(self, sequence: StepSequence[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute starting from a specific slug using GatingManager."""

        # Use GatingManager instead of local has_started flag
        gating = ctx.gating

        if gating is None:
            # Fallback to legacy behavior if gating not initialized
            return self._execute_slug_gated_legacy(sequence, ctx)

        for i, step in enumerate(sequence.steps):
            # Check if this specific step should run (delegated to GatingManager)
            # For wrapped sequences, also check if they contain the target slug
            step_contains_target = self._contains_slug(step, gating.target) if isinstance(gating.target, str) else False

            # Special case for index-based gating
            is_target_index = (isinstance(gating.target, int) and i == gating.target)
            should_skip = gating.should_skip_step(step.slug) and not step_contains_target and not is_target_index

            if should_skip:
                self._record_skip(step.slug)
                continue

            # Check for early unlock before visiting (for nested structures that contain target)
            token = generate_step_token(step.slug, f"sequence-{id(sequence)}")
            # For sequences that contain the target OR index target, we MUST unlock before visiting
            if step_contains_target or is_target_index:
                gating.unlock_if_match(step.slug, token.unique_id)
                # For index gating, we manually unlock if match
                if is_target_index:
                    from opencode_pipelines.core.gating import GatingState
                    object.__setattr__(gating, 'state', GatingState.UNLOCKED)

            ctx = self._visit(step, ctx)

            # Check for unlock after step execution (for simple steps that match target)
            if gating.unlock_if_match(step.slug, token.unique_id) or is_target_index:
                # Clear start_at once gating is unlocked
                if ctx.start_at is not None:
                    ctx = ctx.replace(start_at=None)

        return ctx

    def _execute_slug_gated_legacy(self, sequence: StepSequence[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Legacy slug-based gating without GatingManager (fallback)."""
        target_slug = ctx.start_at

        # Guard: only proceed with slug gating if target is actually a string
        if not isinstance(target_slug, str):
            return self._execute_index_gated(sequence, ctx)

        has_started = False

        for step in sequence.steps:
            # Check if this step matches the start_at slug
            if not has_started:
                match_exact = step.slug == target_slug
                match_contains = self._contains_slug(step, target_slug)

                if match_exact or match_contains:
                    has_started = True

                else:
                    self._record_skip(step.slug)
                    continue

            ctx = self._visit(step, ctx)

            # Special case: if we matched via contains_slug (not exact match),
            # clear start_at and break to skip remaining steps in this sequence
            if has_started and target_slug is not None and step.slug != target_slug and self._contains_slug(step, target_slug):
                from dataclasses import replace
                ctx = ctx.replace(start_at=None)
                break

            # If we just started and this was an exact match, clear start_at immediately
            elif has_started and target_slug is not None and step.slug == target_slug and ctx.start_at == target_slug:
                from dataclasses import replace
                ctx = ctx.replace(start_at=None)

            # Check if start_at was cleared by nested execution (for non-exact matches)
            elif has_started and target_slug is not None and ctx.start_at is None:
                # Nested execution cleared it - this is good, continue normally
                pass

            elif has_started and target_slug is not None and ctx.start_at == target_slug:
                # We executed a step but start_at wasn't cleared
                # This indicates the slug was matched but state wasn't properly managed
                # Force clear it to prevent repeated triggering
                from dataclasses import replace
                ctx = ctx.replace(start_at=None)

        return ctx

    def _execute_index_gated(self, sequence: StepSequence[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute starting from a specific index."""
        start_idx = ctx.start_at

        if not isinstance(start_idx, int):
            raise ValueError(f"Expected integer for start_at, got {type(ctx.start_at)}")

        # Convert negative indices to positive (e.g., -1 means last step)
        total_steps = len(sequence.steps)
        if start_idx < 0:
            resolved_idx = total_steps + start_idx
            # Clamp to valid range [0, total_steps]
            if resolved_idx <= 0:
                resolved_idx = 0
            elif resolved_idx >= total_steps:
                resolved_idx = total_steps
        else:
            resolved_idx = start_idx

        # Skip steps before the start index
        for i, step in enumerate(sequence.steps):
            if i < resolved_idx:
                self._record_skip(step.slug)
                continue

            ctx = self._visit(step, ctx)

        return ctx

    def _visit_loop(self, loop: LoopSequence[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute a loop sequence with proper gating and iteration tracking.

        Standard Semantics (Double-Gating):
        -----------------------------------
        This method implements the double-gated exit logic:
        1. Exit via Operational Constraint: if current_iteration >= max_loops
        2. Exit via Business Logic: if loop.condition(ctx) returns False

        Nested loops are explicitly supported by resetting their iteration count
        on entry, allowing independent state tracking.

        Args:
            loop: The LoopSequence step definition
            ctx: The current pipeline context

        Returns:
            Updated context after all iterations complete

        Raises:
            PipelineStop: If raised by steps inside the loop (e.g., HumanReviewRequired)
        """
        # Ensure gating is initialized
        if ctx.gating is None or (ctx.start_at is not None and ctx.gating.target != ctx.start_at):
            from opencode_pipelines.core.gating import create_gating_manager_from_context
            try:
                ctx = ctx.replace(gating=create_gating_manager_from_context(ctx.start_at))
            except (AttributeError, TypeError):
                pass

        # Use GatingManager for loop limits if available
        gating = ctx.gating
        safe_slug = self._sanitize_slug(loop.slug)
        if gating is not None and hasattr(gating, 'get_max_loops'):
            from opencode_pipelines.core.gating import GatingManager
            # Only use gating.get_max_loops if it's not the base GatingManager (which defaults to 1)
            # OR if it's the QA-specific QAGatingManager from orchestrate_file.py
            gating_class_name = gating.__class__.__name__
            if gating_class_name != 'GatingManager':
                max_loops = gating.get_max_loops(loop.slug)
            else:
                # Use loop definition or context attributes
                if hasattr(ctx, "dynamic_fields") and f"max_{safe_slug}_loops" in ctx.dynamic_fields:
                    max_loops = ctx.dynamic_fields[f"max_{safe_slug}_loops"]
                else:
                    max_loops = getattr(ctx, f"max_{safe_slug}_loops", loop.max_loops if loop.max_loops is not None else 1)
        else:
            # Fallback to loop definition or context attributes (backward compatibility)
            # Check dynamic_fields first
            if hasattr(ctx, "dynamic_fields") and f"max_{safe_slug}_loops" in ctx.dynamic_fields:
                max_loops = ctx.dynamic_fields[f"max_{safe_slug}_loops"]
            else:
                max_loops = getattr(ctx, f"max_{safe_slug}_loops", loop.max_loops if loop.max_loops is not None else 1)

        print(f"\n  ────────────────────────────────────")
        print(f"    {loop.name} (max: {max_loops})")
        print(f"  ────────────────────────────────────")

        iteration_attr = f"{safe_slug}_iteration"

        # RESET ITERATION COUNTER for fresh entry into this loop
        # Use dynamic_fields for iteration tracking to avoid polluting context
        ctx.dynamic_fields[iteration_attr] = 0

        # Main loop execution
        while True:
            # 1. Check current iteration vs max_loops
            current_iteration = self._get_iteration_value(ctx, iteration_attr)

            if current_iteration >= max_loops:
                print(f"\n    Max loops reached ({max_loops}). Exiting '{loop.name}'.")
                break

            # Check logical condition BEFORE iteration execution
            # Special case for start_at: always run at least once if we're jumping in
            is_start_target = ctx.start_at is not None and (loop.slug == ctx.start_at or self._contains_slug(loop, str(ctx.start_at)))
            if not is_start_target and loop.condition is not None and not loop.condition(ctx):
                break

            # Increment iteration for current run (becomes 1-indexed in context)
            logical_iteration = current_iteration + 1

            # Prepare context for iteration
            # Ensure we reset gating for each iteration if we're not using start_at
            if ctx.start_at is None and ctx.gating is not None:
                gating_reset = getattr(ctx.gating, 'reset', None)
                if gating_reset:
                    gating_reset()

            print(f"\n    ▶ Iteration {logical_iteration}/{max_loops}")

            # Increment global counter BEFORE successful iteration
            ctx = ctx.replace(total_loops=ctx.total_loops + 1)

            # Ensure logical_iteration is set on the NEW ctx after replace()
            ctx.dynamic_fields[iteration_attr] = logical_iteration

            # Execute inner steps as a sequence
            try:
                # Execute inner steps as a sequence
                # For LoopSequence, we want to run the sequence of steps
                if isinstance(loop.steps, list):
                    ctx = self._execute_slug_gated_for_steps(loop.steps, ctx)
                else:
                    ctx = self._visit(loop.steps, ctx)

                # Clear start_at once gating is unlocked
                if ctx.gating and ctx.gating.is_unlocked and ctx.start_at is not None:
                    ctx = ctx.replace(start_at=None)

                # Ensure dynamic iteration attribute is preserved on ctx
                # and also update current_iteration for the while loop check
                # NOTE: We use getattr here to handle both dynamic_fields and direct attributes
                # which ensures we see updates made by steps inside the loop.
                current_iteration = self._get_iteration_value(ctx, iteration_attr)
                ctx.dynamic_fields[iteration_attr] = current_iteration
                try:
                    # If it's a mock or has a __dict__, setting it here helps tests
                    ctx.__dict__[iteration_attr] = current_iteration
                except (AttributeError, TypeError):
                    # Slotted object (like PipelineContext)
                    try:
                        if type(ctx).__name__ != 'PipelineContext':
                            object.__setattr__(ctx, iteration_attr, current_iteration)
                    except (AttributeError, TypeError):
                        pass

            except PipelineStop as e:
                # Handle pipeline stop exceptions (e.g., HumanReviewRequired)
                print(f"    ⚠️  {type(e).__name__}: {e}")
                raise

            # Check logical condition AFTER iteration execution
            if loop.condition is not None and not loop.condition(ctx):
                break

        return ctx

    def _contains_slug(self, step: BaseStep[T], slug: str) -> bool:
        """Check if a step contains the given slug (for nested sequences)."""
        if slug is None:
            return False

        if hasattr(step, 'contains_slug'):
            try:
                return step.contains_slug(slug)
            except Exception:
                pass

        # Check child_slugs attribute if present (used in some test mocks/wrappers)
        if hasattr(step, 'child_slugs'):
            child_slugs = getattr(step, 'child_slugs', [])
            if slug in child_slugs:
                return True

        # Fallback: check if it's a StepSequence with matching child slugs
        if isinstance(step, StepSequence):
            for child in getattr(step, 'steps', []):
                if hasattr(child, 'slug') and child.slug == slug:
                    return True

                # Recursively check nested sequences
                if self._contains_slug(child, slug):
                    return True

        return False


    def _visit_simple(self, step: SimpleStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute a SimpleStep.

Creates checkpoints after key steps (run_tests, validate, evaluate) for pipeline resilience and rehydration support."""
        self._record_run(step.slug)

        try:
            # Check for _execute method
            if hasattr(step, '_execute'):
                result = step._execute(ctx)
            else:
                raise AttributeError(f"Step '{step.slug}' has no _execute method")

            new_ctx = result

            # Create checkpoint after key steps for resilience
            self._create_checkpoint_after_step(step.slug, new_ctx)

            return new_ctx

        except (PipelineStop, MaxLoopsExceeded, HumanReviewRequired, NonTestEditsDetected):
            raise
        except Exception as e:
            raise RuntimeError(f"Step '{step.slug}' failed: {e}") from e


    def _create_checkpoint_after_step(
        self,
        step_slug: str,
        ctx_or_result: PipelineContext[T] | BaseStep[T]
    ) -> None:
        """Create checkpoint after key steps for pipeline resilience.

        This method creates checkpoints only after meaningful state-changing operations to optimize performance while preserving execution state for rehydration scenarios."""
        from pathlib import Path

        # Unwrap context if StepResult passed or BaseStep
        # PipelineContext has 'runner' attribute; metadata objects don't
        if hasattr(ctx_or_result, 'runner'):
            ctx = ctx_or_result
        else:
            ctx = getattr(ctx_or_result, 'metadata', ctx_or_result)

        try:
            # Import here to avoid circular dependency issues
            from opencode_pipelines.core.checkpoint import (
                StateCheckpoint,
                should_create_checkpoint,
                extract_loop_counters_from_context
            )

            if not should_create_checkpoint(step_slug):
                return

            loop_counters = extract_loop_counters_from_context(ctx)

            # Get domain-specific fields from metadata container (for TypedContext patterns)
            test_exit_code = None
            plan_status = 'DRAFT'
            implementation_status = 'NOT_STARTED'
            validation_status = 'NOT_STARTED'
            analysis_file = ''

            if hasattr(ctx, 'metadata') and ctx.metadata is not None:
                # Try to get from metadata first (new pattern)
                test_exit_code = getattr(ctx.metadata, 'test_exit_code', None)
                plan_status = str(getattr(ctx.metadata, 'plan_status', 'DRAFT'))
                implementation_status = str(getattr(
                    ctx.metadata,
                    'implementation_status',
                    'NOT_STARTED'
                ))
                validation_status = str(getattr(
                    ctx.metadata,
                    'validation_status',
                    'NOT_STARTED'
                ))
                analysis_file = str(getattr(ctx.metadata, 'analysis_file', ''))

            # Fallback to direct context attributes for backward compatibility
            if test_exit_code is None:
                test_exit_code = getattr(ctx, 'test_exit_code', None)
            if plan_status == 'DRAFT':
                plan_status = str(getattr(ctx, 'plan_status', 'DRAFT'))
            if implementation_status == 'NOT_STARTED':
                implementation_status = str(getattr(
                    ctx,
                    'implementation_status',
                    'NOT_STARTED'
                ))
            if validation_status == 'NOT_STARTED':
                validation_status = str(getattr(
                    ctx,
                    'validation_status',
                    'NOT_STARTED'
                ))
            if not analysis_file:
                analysis_file = str(getattr(ctx, 'analysis_file', ''))

            checkpoint = StateCheckpoint(
                php_file=str(getattr(ctx, 'php_file', '')),
                rel_path=getattr(ctx, 'rel_path', ''),
                rel_noext=getattr(ctx, 'rel_noext', ''),
                plan=str(getattr(ctx, 'plan', '')),
                run_dir=str(getattr(ctx, 'run_dir', '')),
                total_loops=getattr(ctx, 'total_loops', 0),
                dynamic_fields=loop_counters,
                test_exit_code=test_exit_code,
                plan_status=plan_status,
                implementation_status=implementation_status,
                validation_status=validation_status,
                start_at=getattr(ctx, 'start_at', None),
                force=getattr(ctx, 'force', False),
                data_root=str(getattr(ctx, 'data_root', '')) if getattr(ctx, 'data_root', None) else None,
                analysis_file=analysis_file,
                ignored_paths=getattr(ctx, 'ignored_paths', [])
            )

            checkpoint.metadata.step_slug = step_slug

            run_dir_val = getattr(ctx, 'run_dir', None)
            if run_dir_val:
                run_dir_path = Path(run_dir_val)
                run_dir_path.mkdir(parents=True, exist_ok=True)
                saved_path = checkpoint.save(run_dir_path)

        except Exception as e:
            # Log checkpoint creation failures but don't break pipeline execution
            import traceback
            print(f"  ⚠️  Checkpoint save failed for step '{step_slug}': {e}")
            print(f"     Traceback: {traceback.format_exc()}")

    def _visit_generic(self, step: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        self._record_run(step.slug)

        if isinstance(step, (LoopSequence, StepSequence)):
             return self._visit(step, ctx)

        if hasattr(step, '_execute'):
            return step._execute(ctx)

        else:
            raise ValueError(f"Step '{step.slug}' has no _execute method")

    def _record_run(self, slug: str) -> None:
        """Record that a step was executed."""
        if self._trace_enabled and self._trace is not None:
            self._trace.steps_run.append(slug)

    def _record_skip(self, slug: str) -> None:
        """Record that a step was skipped."""
        if self._trace_enabled and self._trace is not None:
            self._trace.steps_skipped.append(slug)

    def _log_warning(self, message: str) -> None:
        """Log a warning message for debugging."""
        print(f"⚠️  Warning: {message}")


def run_pipeline(blueprint: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
    """Convenience function for running a pipeline with the executor.

    This provides backward compatibility for code that used to call .run() directly.

    Args:
        blueprint: A StepSequence or SimpleStep to execute
        ctx: The pipeline context

    Returns:
        Updated context after execution completes
    """
    executor: PipelineExecutor[Any] = PipelineExecutor()
    return executor.execute(blueprint, ctx)
