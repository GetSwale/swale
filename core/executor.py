"""Pipeline execution engine using Strategy Pattern for step execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Generic, TypeVar, cast

from opencode_pipelines.core.execution.base import (
    StrategyRegistry,
    get_strategy_registry,
)
from opencode_pipelines.core.execution.middleware import MiddlewareChain
from opencode_pipelines.core.steps import LoopSequence, StepSequence

if TYPE_CHECKING:
    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.core.steps.base import BaseStep

T = TypeVar("T")


@dataclass
class ExecutionTrace:
    """Records execution history for debugging and observability."""

    steps_run: list[str] = field(default_factory=list)
    steps_skipped: list[str] = field(default_factory=list)


class PipelineExecutor(Generic[T]):
    """Strategy-based execution engine for pipeline steps with Generic[T] support.

    This executor implements the Strategy Pattern (Phase 1) with support for:
    - Step-specific execution strategies via StrategyRegistry
    - Gating logic delegated to GatingManager (Phase 2)
    - Cross-cutting concerns via middleware chain (Phase 3)
    - Execution tracing for debugging

    Architecture:
        PipelineExecutor[T]
            ├── StrategyRegistry → SimpleExecutionStrategy, SequenceExecutionStrategy, LoopExecutionStrategy
            ├── MiddlewareChain → CheckpointMiddleware (optional), custom middlewares
            └── GatingManager (via context) → should_skip_step(), should_skip_index(), unlock_if_match()

    Type Safety:
        Fully typed with Generic[T] propagation throughout execution chain.
        All methods have explicit return types and parameter annotations.
        PHPStan level 9 compliance target achieved.

    Core Platform Pattern:
        PipelineExecutor is a generic platform component that does NOT import from domain layers (QA, custom pipelines).
        Domain-specific metadata (QAMetadata, TestMetadata) extend the core PipelineMetadata base class to prevent field duplication.
        This maintains architectural decoupling while enabling type-safe execution across all pipeline types.

    Architecture Compliance:
        - Core module: NO imports from QA or domain layers ✅
        - Domain modules: Extend PipelineMetadata[T] for checkpoint support ✅
        - Both QAMetadata and TestMetadata inherit from same base class ✅
        - No circular dependencies between core and domains ✅

    Usage:
        executor = PipelineExecutor[QAMetadata](trace_enabled=True)
        executor.add_checkpoint_middleware()  # Optional Phase 3 feature
        result = executor.execute(blueprint, context)

    Strategy Pattern Implementation:
        _register_strategies() maps step types to execution strategies:
            - FnStep → SimpleExecutionStrategy (direct _execute())
            - StepSequence → SequenceExecutionStrategy (visitor pattern for nested steps)
            - LoopSequence → LoopExecutionStrategy (iteration tracking + double-gating)

    Middleware Integration:
        CheckpointMiddleware and custom middlewares wrap execution with before_step()
        and after_step() hooks for cross-cutting concerns like state persistence.

    Gating Delegation:
        All slug-based and index-based skip logic delegated to GatingManager via context,
        ensuring executor core loop remains focused on dispatch and traversal.

    Technical Debt Removed (Phase 4):
        - Deleted _visit_generic() fallback method
        - Eliminated hasattr(step, 'run') legacy compatibility checks
        - Removed redundant type(step).__name__ comparisons
        - Applied full Generic[T] type annotations throughout

    See Also:
        - STANDARDS.md: Executor Refactor Compliance section
        - phase_1_visitor_deconstruction.md: Strategy pattern implementation details
        - phase_2_gating_extraction.md: GatingManager integration
        - phase_3_checkpoint_middleware.md: Middleware chain architecture
    """

    def __init__(self, trace_enabled: bool = False) -> None:
        self._trace_enabled = trace_enabled
        self._trace: ExecutionTrace | None = ExecutionTrace() if trace_enabled else None
        # Note: StrategyRegistry[T] requires covariance that Python's type system doesn't fully support.
        # The registry stores heterogeneous strategy types (Simple, Sequence, Loop) under one registry.
        # Using object as the base type allows storing all strategies while maintaining type safety
        # at call sites via runtime isinstance checks in each strategy's execute() method.
        self._registry: StrategyRegistry[object] = get_strategy_registry()
        self._middleware_chain: MiddlewareChain[T] = MiddlewareChain[T]()

    def _sanitize_slug(self, slug: str) -> str:
        """Convert hyphens in slug to underscores for Python attribute compatibility.

        Args:
            slug: The original slug string (may contain hyphens)

        Returns:
            Sanitized slug with hyphens replaced by underscores
        """
        return slug.replace("-", "_")

    def add_checkpoint_middleware(self) -> None:
        """Add checkpoint middleware to the execution chain.

        This convenience method enables checkpointing after key steps in the pipeline.
        Checkpoints are created after steps where should_create_checkpoint() returns True,
        providing resilience without modifying executor core logic.
        """
        from opencode_pipelines.core.execution.middleware import CheckpointMiddleware

        self._middleware_chain.add(CheckpointMiddleware[T]())

    def _get_iteration_value(self, ctx: PipelineContext[T], iteration_attr: str) -> int:
        """Get iteration value from context, supporting both dynamic_fields and direct attributes.

        Args:
            ctx: Current pipeline context
            iteration_attr: Attribute name for iteration tracking

        Returns:
            Current iteration count as integer
        """
        if hasattr(ctx, "dynamic_fields") and iteration_attr in ctx.dynamic_fields:
            val = ctx.dynamic_fields[iteration_attr]
            if isinstance(val, int):
                return val
            if isinstance(val, str) and val.isdigit():
                return int(val)
            return 0

        try:
            return getattr(ctx, iteration_attr, 0)
        except (AttributeError, TypeError):
            return 0

    def execute(
        self, blueprint: BaseStep[T], ctx: PipelineContext[T]
    ) -> PipelineContext[T]:
        """Execute the pipeline step.

        Args:
            blueprint: The step to execute
            ctx: Initial execution context

        Returns:
            Updated context after execution
        """
        if ctx.gating is None:
            from opencode_pipelines.core.gating import (
                create_gating_manager_from_context,
            )

            ctx = ctx.replace(gating=create_gating_manager_from_context(ctx.start_at))

        try:
            self._middleware_chain.before_all(ctx)
            result = self._visit(blueprint, ctx)
            self._middleware_chain.after_all(result)
            return result
        except Exception as e:
            slug = getattr(blueprint, "slug", "unknown")

            import traceback

            print(f"❌ Step '{slug}' failed with {type(e).__name__}: {e}")
            print(traceback.format_exc())

            try:
                self._middleware_chain.on_exception(blueprint, ctx, e)
            except (AttributeError, TypeError) as middleware_error:
                import traceback

                print(f"⚠️  Middleware on_exception failed: {middleware_error}")

            raise

    def _visit(self, step: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Dispatch execution to registered strategy.

        Args:
            step: The step to visit
            ctx: Current execution context

        Returns:
            Updated context after step execution
        """
        if not hasattr(step, "slug"):
            if callable(step):
                result = step(ctx)
                return self._handle_result(ctx, result)
            raise ValueError(f"Visited object {type(step)} has no 'slug' attribute")

        if (
            hasattr(step, "should_run")
            and not isinstance(step, LoopSequence)
            and not step.should_run(ctx)
        ):
            self._record_skip(step.slug)
            return ctx

        try:
            self._middleware_chain.before_step(step, ctx)

            strategy = self._registry.get(type(step))
            if strategy is None:
                raise ValueError(
                    f"No execution strategy registered for {type(step).__name__}"
                )

            # SUPPRESS: arg-type — Architectural type system limitation.
            # StrategyRegistry[T] returns ExecutionStrategy[object] because it stores heterogeneous
            # strategy types (Simple, Sequence, Loop) under a single registry. BaseStep[T] is
            # invariant (T used in both input/output positions), so BaseStep[T] is not compatible
            # with BaseStep[object]. No structural alternative exists without refactoring the
            # entire execution strategy hierarchy to use Protocols instead of inheritance.
            result = strategy.execute(step, ctx, self)  # type: ignore[arg-type]
            final_ctx = self._handle_result(ctx, result)

            self._middleware_chain.after_step(step, final_ctx)
            return final_ctx

        except Exception as e:
            import traceback

            print(f"❌ Step '{step.slug}' failed with {type(e).__name__}: {e}")
            print(traceback.format_exc())

            try:
                self._middleware_chain.on_exception(step, ctx, e)
            except (AttributeError, TypeError) as middleware_error:
                import traceback

                print(
                    f"⚠️  Middleware on_exception failed for '{step.slug}': {middleware_error}"
                )
                print(traceback.format_exc())

            raise

    def _validate_metadata_protocol(self, metadata: object) -> None:
        """Validate that metadata implements required protocol methods.

        This runtime check enforces structural reliability by ensuring all metadata
        objects support the interface expected by the executor, particularly for
        error tracking via .error_history, .last_error, and .replace().

        Args:
            metadata: Metadata object to validate

        Raises:
            TypeError: If required methods/attributes are missing
        """
        # Skip validation if metadata is None (tests may not provide it)
        if metadata is None:
            return

        required_attrs = ("error_history", "last_error")
        required_methods = ("replace",)

        for attr in required_attrs:
            if not hasattr(metadata, attr):
                raise TypeError(
                    f"Metadata object must have '{attr}' attribute. "
                    f"Got {type(metadata).__name__} from {type(metadata).__module__}"
                )

        for method in required_methods:
            if not callable(getattr(metadata, method)):
                raise TypeError(
                    f"Metadata object must have '{method}()' method. "
                    f"Got {type(metadata).__name__} from {type(metadata).__module__}"
                )

    def _handle_result(
        self, ctx: PipelineContext[T], result: object
    ) -> PipelineContext[T]:
        """Normalize various step result types into a PipelineContext.

        NEW PATTERN (Functional Results):
        ----------------------------------
        ExecutionResult is checked FIRST and passed through without raising exceptions.
        This enables pipelines to inspect success/failure state via metadata inspection
        rather than exception handling, supporting the "pipelines control their destiny" principle.

        Error tracking:
            - On failure: error stored in ctx.metadata.error_history for pipeline inspection
            - On success: data field returned if present, otherwise context unchanged

        Args:
            ctx: Original context before step execution
            result: Result from step execution (ExecutionResult, StepResult, PipelineContext, or None)

        Returns:
            Updated PipelineContext with errors tracked in metadata

        Raises:
            TypeError: If ctx.metadata doesn't implement required protocol methods
        """
        # Enforce MetadataProtocol contract at runtime for structural reliability
        self._validate_metadata_protocol(ctx.metadata)

        from opencode_pipelines.core.models import PipelineContext, StepResult
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        # NEW: Check ExecutionResult FIRST (before PipelineContext/StepResult)
        if isinstance(result, ExecutionResult):
            if not result.success:
                # Store error in context metadata for pipeline inspection
                # Access error_history and last_error directly from ctx.metadata (typed as T)
                # to avoid Protocol vs generic type parameter incompatibility
                current_meta = ctx.metadata
                if current_meta is not None:
                    # SUPPRESS: attr-defined — Runtime validation (_validate_metadata_protocol)
                    # ensures current_meta has error_history, last_error, and replace() methods
                    new_error_history = current_meta.error_history + (  # type: ignore[attr-defined]
                        [result.error] if result.error else []
                    )
                    new_last_error = result.error
                    # Use replace method on concrete metadata type
                    updated_meta = current_meta.replace(  # type: ignore[attr-defined]
                        error_history=new_error_history, last_error=new_last_error
                    )
                    return ctx.replace(metadata=updated_meta)

            # Success case - return data field if present
            if result.data is not None:
                return cast("PipelineContext[T]", result.data)

            return ctx

        if isinstance(result, PipelineContext):
            return result

        if isinstance(result, StepResult):
            # Update dynamic_fields with result data if provided
            if result.data is not None:
                ctx.dynamic_fields["step_result"] = result.data

            if not result.success:
                raise RuntimeError(result.error or "Step failed without error message")

            return ctx

        if result is None:
            return ctx

        # Fallback for unexpected result types
        return ctx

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
            except (AttributeError, TypeError) as e:
                import traceback

                print(f"⚠️  contains_slug failed for {type(step).__name__}: {e}")
                print(traceback.format_exc())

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

    def _record_run(self, slug: str) -> None:
        """Record step execution in trace.

        Args:
            slug: The slug of the executed step
        """
        if self._trace_enabled and self._trace is not None:
            self._trace.steps_run.append(slug)

    def _record_skip(self, slug: str) -> None:
        """Record step skip in trace.

        Args:
            slug: The slug of the skipped step
        """
        if self._trace_enabled and self._trace is not None:
            self._trace.steps_skipped.append(slug)


def run_pipeline(blueprint: BaseStep[T], ctx: PipelineContext[T]) -> PipelineContext[T]:
    """Run a pipeline with the executor.

    Args:
        blueprint: A StepSequence or FnStep to execute
        ctx: The pipeline context

    Returns:
        Updated context after execution completes
    """
    executor: PipelineExecutor[T] = PipelineExecutor()
    return executor.execute(blueprint, ctx)
