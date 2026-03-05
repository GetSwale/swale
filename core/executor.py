"""Pipeline execution engine using Strategy Pattern for step execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, TypeVar, Generic, Any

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
from opencode_pipelines.core.execution.base import get_strategy_registry, StrategyRegistry

T = TypeVar("T")


@dataclass
class ExecutionTrace:
    """Records execution history for debugging and observability."""

    steps_run: list[str] = field(default_factory=list)
    steps_skipped: list[str] = field(default_factory=list)


class PipelineExecutor(Generic[T]):
    """Centralized execution engine using Strategy Pattern.

    This executor delegates step execution to registered strategies based on step type,
    while maintaining control over gating initialization and exception handling.

    Usage:
        executor = PipelineExecutor(trace_enabled=True)
        result = executor.execute(blueprint, context)
    """

    def __init__(self, trace_enabled: bool = False) -> None:
        self._trace_enabled = trace_enabled
        self._trace: ExecutionTrace | None = ExecutionTrace() if trace_enabled else None
        self._registry: StrategyRegistry[object] = get_strategy_registry()

    def _sanitize_slug(self, slug: str) -> str:
        """Convert hyphens in slug to underscores for Python attribute compatibility.

        Args:
            slug: The original slug string (may contain hyphens)

        Returns:
            Sanitized slug with hyphens replaced by underscores
        """
        return slug.replace("-", "_")

    def _get_iteration_value(self, ctx: PipelineContext[T], iteration_attr: str) -> int:
        """Get iteration value from context, supporting both dynamic_fields and direct attributes.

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

    def execute(self, blueprint: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute a blueprint (step or sequence) with the given context.

        Args:
            blueprint: A StepSequence or SimpleStep to execute
            ctx: The pipeline context

        Returns:
            Updated context after execution completes
        """
        if ctx.gating is None:
            from opencode_pipelines.core.gating import create_gating_manager_from_context
            ctx = ctx.replace(gating=create_gating_manager_from_context(ctx.start_at))

        try:
            return self._visit(blueprint, ctx)
        except Exception as e:
            if isinstance(e, (PipelineStop, MaxLoopsExceeded, HumanReviewRequired, NonTestEditsDetected)):
                raise

            if hasattr(blueprint, 'slug'):
                slug = blueprint.slug
            else:
                slug = "unknown"

            raise RuntimeError(f"Step '{slug}' failed: {e}") from e

    def _visit(self, step: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Dispatch to appropriate strategy based on step type.

        Uses StrategyRegistry for type-safe dispatch to execution strategies.
        Handles slug validation and should_run gating before delegation.

        Args:
            step: The step to visit
            ctx: Current pipeline context

        Returns:
            Updated PipelineContext after step execution
        """
        if not hasattr(step, "slug"):
            if callable(step):
                result: PipelineContext[T] = step(ctx)
                return result
            raise ValueError(f"Visited object {type(step)} has no 'slug' attribute")

        if hasattr(step, "should_run") and type(step).__name__ != "LoopSequence" and not isinstance(step, LoopSequence):
            if not step.should_run(ctx):
                self._record_skip(step.slug)
                return ctx

        strategy = self._registry.get(type(step))
        if strategy is None:
            raise ValueError(f"No execution strategy registered for {type(step).__name__}")

        # StrategyRegistry uses invariant object type parameter; at runtime returns correct T type
        return strategy.execute(step, ctx, self)  # type: ignore[arg-type, return-value]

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
                return step.contains_slug(slug)
            except (AttributeError, TypeError):
                pass

        if hasattr(step, "child_slugs"):
            child_slugs = getattr(step, "child_slugs", [])
            if slug in child_slugs:
                return True

        if isinstance(step, StepSequence):
            for child in getattr(step, "steps", []):
                if hasattr(child, "slug") and child.slug == slug:
                    return True

                if self._contains_slug(child, slug):
                    return True

        return False

    def _visit_simple(self, step: SimpleStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Execute a SimpleStep (kept for backward compatibility)."""
        self._record_run(step.slug)

        try:
            if hasattr(step, "_execute"):
                result = step._execute(ctx)
            else:
                raise AttributeError(f"Step '{step.slug}' has no _execute method")

            new_ctx = result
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
        """Create checkpoint after key steps for pipeline resilience."""
        from pathlib import Path

        if hasattr(ctx_or_result, "runner"):
            ctx = ctx_or_result
        else:
            ctx = getattr(ctx_or_result, "metadata", ctx_or_result)

        try:
            from opencode_pipelines.core.checkpoint import (
                StateCheckpoint,
                should_create_checkpoint,
                extract_loop_counters_from_context
            )

            if not should_create_checkpoint(step_slug):
                return

            loop_counters = extract_loop_counters_from_context(ctx)

            test_exit_code = None
            plan_status = "DRAFT"
            implementation_status = "NOT_STARTED"
            validation_status = "NOT_STARTED"
            analysis_file = ""

            if hasattr(ctx, "metadata") and ctx.metadata is not None:
                test_exit_code = getattr(ctx.metadata, "test_exit_code", None)
                plan_status = str(getattr(ctx.metadata, "plan_status", "DRAFT"))
                implementation_status = str(getattr(
                    ctx.metadata,
                    "implementation_status",
                    "NOT_STARTED"
                ))
                validation_status = str(getattr(
                    ctx.metadata,
                    "validation_status",
                    "NOT_STARTED"
                ))
                analysis_file = str(getattr(ctx.metadata, "analysis_file", ""))

            if test_exit_code is None:
                test_exit_code = getattr(ctx, "test_exit_code", None)
            if plan_status == "DRAFT":
                plan_status = str(getattr(ctx, "plan_status", "DRAFT"))
            if implementation_status == "NOT_STARTED":
                implementation_status = str(getattr(
                    ctx,
                    "implementation_status",
                    "NOT_STARTED"
                ))
            if validation_status == "NOT_STARTED":
                validation_status = str(getattr(
                    ctx,
                    "validation_status",
                    "NOT_STARTED"
                ))
            if not analysis_file:
                analysis_file = str(getattr(ctx, "analysis_file", ""))

            checkpoint = StateCheckpoint(
                php_file=str(getattr(ctx, "php_file", "")),
                rel_path=getattr(ctx, "rel_path", ""),
                rel_noext=getattr(ctx, "rel_noext", ""),
                plan=str(getattr(ctx, "plan", "")),
                run_dir=str(getattr(ctx, "run_dir", "")),
                total_loops=getattr(ctx, "total_loops", 0),
                dynamic_fields=loop_counters,
                test_exit_code=test_exit_code,
                plan_status=plan_status,
                implementation_status=implementation_status,
                validation_status=validation_status,
                start_at=getattr(ctx, "start_at", None),
                force=getattr(ctx, "force", False),
                data_root=str(getattr(ctx, "data_root", "")) if getattr(ctx, "data_root", None) else None,
                analysis_file=analysis_file,
                ignored_paths=getattr(ctx, "ignored_paths", [])
            )

            checkpoint.metadata.step_slug = step_slug

            run_dir_val = getattr(ctx, "run_dir", None)
            if run_dir_val:
                run_dir_path = Path(run_dir_val)
                run_dir_path.mkdir(parents=True, exist_ok=True)
                checkpoint.save(run_dir_path)

        except Exception as e:
            import traceback
            print(f"  ⚠️  Checkpoint save failed for step '{step_slug}': {e}")
            print(f"     Traceback: {traceback.format_exc()}")

    def _visit_generic(self, step: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Generic visitor fallback for custom step types."""
        self._record_run(step.slug)

        if isinstance(step, (LoopSequence, StepSequence)):
            return self._visit(step, ctx)

        if hasattr(step, "_execute"):
            return step._execute(ctx)

        raise ValueError(f"Step '{step.slug}' has no _execute method")

    def _record_run(self, slug: str) -> None:
        """Record that a step was executed."""
        if self._trace_enabled and self._trace is not None:
            self._trace.steps_run.append(slug)

    def _record_skip(self, slug: str) -> None:
        """Record that a step was skipped."""
        if self._trace_enabled and self._trace is not None:
            self._trace.steps_skipped.append(slug)


def run_pipeline(blueprint: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
    """Convenience function for running a pipeline with the executor.

    Args:
        blueprint: A StepSequence or SimpleStep to execute
        ctx: The pipeline context

    Returns:
        Updated context after execution completes
    """
    executor: PipelineExecutor[Any] = PipelineExecutor()
    return executor.execute(blueprint, ctx)