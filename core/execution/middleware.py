"""Execution middleware for cross-cutting concerns like checkpointing."""

from abc import ABC
from pathlib import Path
from typing import Generic, TypeVar

from opencode_pipelines.core.context import PipelineContext
from opencode_pipelines.core.models.checkpoint_data import StateCheckpoint
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.utils.checkpoint_utils import (
    extract_loop_counters_from_context,
    should_create_checkpoint,
)

T = TypeVar("T")


class ExecutionMiddleware(ABC, Generic[T]):
    """Abstract base class for execution middleware.

    Middleware hooks allow cross-cutting concerns to be injected into the
    execution pipeline without modifying core executor logic. This follows
    the Open-Closed Principle by allowing new middleware types without
    changing existing code.
    """

    def before_step(self, step: BaseStep[T] | None, ctx: PipelineContext[T]) -> None:
        """Hook called before a step is executed.

        Args:
            step: The step about to be executed, or None for before_all hooks
            ctx: Current pipeline context

        Note:
            Default implementation does nothing. Override for custom behavior.
        """
        pass

    def after_step(self, step: BaseStep[T] | None, ctx: PipelineContext[T]) -> None:
        """Hook called after a step completes (successfully or with exception).

        Args:
            step: The step that was executed, or None for after_all hooks
            ctx: Updated pipeline context

        Note:
            Default implementation does nothing. Override for custom behavior.

        Exception Safety:
            This method should not raise exceptions as it would break execution flow.
            All errors should be caught and logged internally.
        """
        pass

    def on_exception(
        self, step: BaseStep[T] | None, ctx: PipelineContext[T], exception: Exception
    ) -> None:
        """Hook called when a step raises an exception.

        Args:
            step: The step that raised the exception, or None for global exceptions
            ctx: Context at time of exception
            exception: The caught exception

        Note:
            Default implementation does nothing. Override for custom behavior.
        """
        pass


class MiddlewareChain(Generic[T]):
    """Chain of middleware executors.

    Manages execution order and error handling for multiple middleware instances.
    Follows Chain of Responsibility pattern where each middleware is independent
    and interchangeable.
    """

    def __init__(self, middlewares: list[ExecutionMiddleware[T]] | None = None) -> None:
        """Initialize middleware chain.

        Args:
            middlewares: Optional list of middleware instances to include in chain
        """
        self._middlewares: list[ExecutionMiddleware[T]] = middlewares or []

    def add(self, middleware: ExecutionMiddleware[T]) -> "MiddlewareChain[T]":
        """Add middleware to the chain.

        Args:
            middleware: Middleware instance to add

        Returns:
            self for method chaining
        """
        self._middlewares.append(middleware)
        return self

    def before_all(self, ctx: PipelineContext[T]) -> None:
        """Call before_step on all middlewares in order.

        Args:
            ctx: Current pipeline context

        Exception Safety:
            Catches and logs errors from individual middlewares to prevent
            one middleware failure from affecting others.
        """
        for mw in self._middlewares:
            try:
                mw.before_step(None, ctx)
            except Exception as e:
                import traceback

                print(f"⚠️  Middleware before_step failed: {e}")
                print(traceback.format_exc())

    def after_all(self, ctx: PipelineContext[T]) -> None:
        """Call after_step on all middlewares in reverse order.

        Args:
            ctx: Updated pipeline context

        Exception Safety:
            Catches and logs errors from individual middlewares to prevent
            one middleware failure from affecting others.
        """
        for mw in reversed(self._middlewares):
            try:
                mw.after_step(None, ctx)
            except Exception as e:
                import traceback

                print(f"⚠️  Middleware after_step failed: {e}")
                print(traceback.format_exc())

    def before_step(self, step: BaseStep[T], ctx: PipelineContext[T]) -> None:
        """Call before_step on all middlewares for a specific step.

        Args:
            step: The step about to be executed
            ctx: Current pipeline context

        Exception Safety:
            Catches and logs errors from individual middlewares.
        """
        for mw in self._middlewares:
            try:
                mw.before_step(step, ctx)
            except Exception as e:
                import traceback

                print(f"⚠️  Before-step middleware failed for '{step.slug}': {e}")
                print(traceback.format_exc())

    def after_step(self, step: BaseStep[T], ctx: PipelineContext[T]) -> None:
        """Call after_step on all middlewares for a specific step.

        Args:
            step: The executed step
            ctx: Updated pipeline context

        Exception Safety:
            Catches and logs errors from individual middlewares.
        """
        for mw in self._middlewares:
            try:
                mw.after_step(step, ctx)
            except Exception as e:
                import traceback

                print(f"⚠️  After-step middleware failed for '{step.slug}': {e}")
                print(traceback.format_exc())

    def on_exception(
        self, step: BaseStep[T], ctx: PipelineContext[T], exception: Exception
    ) -> None:
        """Call on_exception on all middlewares when a step fails.

        Args:
            step: The step that raised the exception
            ctx: Context at time of exception
            exception: The caught exception

        Exception Safety:
            Catches and logs errors from individual middlewares to prevent
            middleware failures from masking original exceptions.
        """
        for mw in self._middlewares:
            try:
                mw.on_exception(step, ctx, exception)
            except (AttributeError, TypeError) as middleware_error:
                import traceback

                print(
                    f"⚠️  Middleware '{type(mw).__name__}' on_exception failed: {middleware_error}"
                )
                print(traceback.format_exc())
            except Exception as middleware_error:
                import traceback

                print(
                    f"⚠️  Middleware '{type(mw).__name__}' raised unexpected error: {middleware_error}"
                )
                print(traceback.format_exc())


class CheckpointMiddleware(ExecutionMiddleware[T]):
    """Middleware for creating resume checkpoints after checkpointable steps.

    This middleware creates resume checkpoints (StateCheckpoint files) for steps
    where should_create_checkpoint() returns True. Distinct from audit entries,
    which are handled by StepState automatically.

    Terminology:
        - Resume checkpoints: StateCheckpoint files for execution resumption
        - Audit entries: StepState.audit_entries for observability (handled by StepState)

    See [02.07.20 Checkpoint Boundaries] for checkpoint terminology.
    """

    def __init__(self) -> None:
        """Initialize resume checkpoint middleware."""
        pass

    def before_step(self, step: BaseStep[T] | None, ctx: PipelineContext[T]) -> None:
        """Sync plan status from checkpoint before step execution.

        Args:
            step: The step about to be executed (or None for before_all)
            ctx: Current pipeline context

        Implementation Details:
            - Reads StateCheckpoint from run directory
            - Updates context metadata with latest plan statuses
            - Enables state synchronization at middleware layer instead of pipeline layer
        """
        if step is None:
            return

        try:
            from dataclasses import replace

            from opencode_pipelines.core.models import StateCheckpoint

            run_dir_raw = getattr(ctx, "run_dir", None)
            if not run_dir_raw:
                return

            run_dir_path = Path(run_dir_raw)
            checkpoint = StateCheckpoint.load_latest(run_dir_path)

            if checkpoint is None:
                return

            current_metadata = getattr(ctx, "metadata", None)
            if current_metadata is None:
                return

            new_metadata = replace(
                current_metadata,
                plan_status=checkpoint.plan_status,
                implementation_status=checkpoint.implementation_status,
                validation_status=checkpoint.validation_status,
            )

            object.__setattr__(ctx, "metadata", new_metadata)

        except Exception as e:
            import traceback

            print(
                f"⚠️  Status sync failed for step '{step.slug if step else 'all'}': {e}"
            )
            print(f"     Traceback: {traceback.format_exc()}")

    def after_step(self, step: BaseStep[T] | None, ctx: PipelineContext[T]) -> None:
        """Create resume checkpoint after step execution if applicable.

        Args:
            step: The executed step (used for slug-based checkpoint filtering)
            ctx: Updated pipeline context

        Implementation Details:
            - Only creates resume checkpoints for steps where should_create_checkpoint() returns True
            - Extracts loop counters and metadata from context
            - Handles errors gracefully without breaking execution flow

        Note:
            This creates resume checkpoints only. Audit entries are handled by StepState automatically.

        Exception Safety:
            Catches all exceptions during checkpoint save and logs warnings
            without raising, matching existing non-fatal behavior.
        """
        if step is None:
            return

        try:
            # Check if this step requires checkpointing
            if not should_create_checkpoint(step.slug):
                return

            # Extract loop counters (from executor.py lines 680-682)
            loop_counters = extract_loop_counters_from_context(ctx)

            from opencode_pipelines.core.domain_types import (
                ImplementationStatus,
                PlanStatus,
                ValidationStatus,
            )

            # Extract domain-specific fields from metadata container (lines 691-703)
            test_exit_code: int | None = None
            plan_status = PlanStatus.DRAFT
            implementation_status = ImplementationStatus.NOT_STARTED
            validation_status = ValidationStatus.NOT_STARTED
            analysis_file = ""

            if hasattr(ctx, "metadata") and ctx.metadata is not None:
                # New pattern: extract from metadata container
                test_exit_code_raw = getattr(ctx.metadata, "test_exit_code", None)
                test_exit_code = (
                    int(test_exit_code_raw) if test_exit_code_raw is not None else None
                )
                plan_status = getattr(ctx.metadata, "plan_status", PlanStatus.DRAFT)
                implementation_status = getattr(
                    ctx.metadata,
                    "implementation_status",
                    ImplementationStatus.NOT_STARTED,
                )
                validation_status = getattr(
                    ctx.metadata, "validation_status", ValidationStatus.NOT_STARTED
                )
                analysis_file = str(getattr(ctx.metadata, "analysis_file", ""))

            # Fallback to direct context attributes (lines 706-718)
            if test_exit_code is None:
                test_exit_code_raw = getattr(ctx, "test_exit_code", None)
                test_exit_code = (
                    int(test_exit_code_raw) if test_exit_code_raw is not None else None
                )
            if plan_status == PlanStatus.DRAFT:
                plan_status = getattr(ctx, "plan_status", PlanStatus.DRAFT)
            if implementation_status == ImplementationStatus.NOT_STARTED:
                implementation_status = getattr(
                    ctx, "implementation_status", ImplementationStatus.NOT_STARTED
                )
            if validation_status == ValidationStatus.NOT_STARTED:
                validation_status = getattr(
                    ctx, "validation_status", ValidationStatus.NOT_STARTED
                )
            if not analysis_file:
                analysis_file = str(getattr(ctx, "analysis_file", ""))

            # Create checkpoint (lines 721-735)
            run_dir_raw = getattr(ctx, "run_dir", "")
            # Convert dict[str, int] to dict[str, object] for type compatibility
            dynamic_fields: dict[str, object] = dict(loop_counters)
            checkpoint = StateCheckpoint(
                php_file=str(getattr(ctx, "php_file", "")),
                rel_path=getattr(ctx, "rel_path", ""),
                rel_noext=getattr(ctx, "rel_noext", ""),
                plan=str(getattr(ctx, "plan", "")),
                run_dir=str(run_dir_raw) if run_dir_raw else "",
                total_loops=getattr(ctx, "total_loops", 0),
                dynamic_fields=dynamic_fields,
                test_exit_code=test_exit_code,
                plan_status=plan_status,
                implementation_status=implementation_status,
                validation_status=validation_status,
                start_at=getattr(ctx, "start_at", None),
                force=getattr(ctx, "force", False),
                data_root=str(getattr(ctx, "data_root", ""))
                if getattr(ctx, "data_root", None)
                else None,
                analysis_file=analysis_file,
                ignored_paths=getattr(ctx, "ignored_paths", []),
            )

            checkpoint.metadata.step_slug = step.slug

            # Save checkpoint (lines 745-749)
            run_dir_val = getattr(ctx, "run_dir", None)
            if run_dir_val:
                run_dir_path = Path(run_dir_val)
                run_dir_path.mkdir(parents=True, exist_ok=True)
                checkpoint.save(run_dir_path)

        except Exception as e:
            # Log checkpoint creation failures but don't break execution (lines 754-758)
            import traceback

            print(f"⚠️  Checkpoint save failed for step '{step.slug}': {e}")
            print(f"     Traceback: {traceback.format_exc()}")
