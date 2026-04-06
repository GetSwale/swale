"""Type-erased execution protocol for framework boundaries.

This module defines the SupportsExecution Protocol that enables type-erased
execution boundaries while preserving full type safety internally.

ARCHITECTURAL RATIONALE
-----------------------
The framework has a type system conflict:
- StrategyRegistry stores heterogeneous strategies (Simple, Sequence, Loop)
- Each ExecutionStrategy[T] expects BaseStep[T] with matching type parameter
- Python's invariant TypeVar semantics prevent BaseStep[T] from being compatible
  with BaseStep[object] when T appears in both input and output positions

SOLUTION: Type Erasure at Boundaries
------------------------------------
- Boundary layer (type-erased): Accepts BaseStep[object], validates at runtime
- Internal layer (concrete): Calls step._execute(ctx) with preserved types
- User-facing API remains fully typed (BaseStep[T], PipelineContext[T])

This pattern eliminates # type: ignore comments in core framework code while
maintaining type safety for pipeline authors.

See: /workspace/tasks/todo/11-type-erasure-execution-boundaries.md
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, TypeVar, cast, runtime_checkable

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.steps.base import BaseStep


# Unbound TypeVar for utility functions using structural duck typing
CtxVar = TypeVar("CtxVar")
StepVar = TypeVar("StepVar")


@runtime_checkable
class SupportsExecution(Protocol):
    """Runtime-checkable Protocol for type-erased execution boundary.

    This Protocol defines the execution interface that all executors must implement.
    It uses type-erased signatures (BaseStep[object], PipelineContext[object]) to
    allow heterogeneous strategy storage while maintaining runtime safety.

    Architecture:
        - Boundary: Framework code uses SupportsExecution for type-erased calls
        - Internal: Concrete PipelineExecutor[T] preserves Generic[T] for type safety
        - User-facing: Pipeline authors use PipelineExecutor[T] with full type safety

    Example:
        executor: SupportsExecution = PipelineExecutor[QAMetadata]()
        # Type checker accepts this because SupportsExecution uses object bounds
        result = executor.execute(step, context)

    Compliance:
        - Core framework: ZERO # type: ignore comments
        - Runtime validation: Catches metadata type mismatches with descriptive errors
        - Backward compatible: User-facing API unchanged
    """

    def execute(
        self,
        step: BaseStep[object],
        ctx: PipelineContext[object],
    ) -> PipelineContext[object]:
        """Execute a step with type-erased signature.

        This is the type-erased boundary method. The concrete implementation
        (PipelineExecutor[T]) preserves Generic[T] internally but exposes
        this Protocol signature for type-checking compatibility.

        Args:
            step: The step to execute (type-erased for heterogeneous storage)
            ctx: Current execution context (type-erased for heterogeneous storage)

        Returns:
            Updated context after execution

        Runtime Validation:
            Before execution, this method calls validate_metadata_compatibility()
            to ensure the step's metadata type matches the context's metadata type.
            This catches type mismatches that mypy cannot detect at compile time.

        Raises:
            TypeError: If metadata types are incompatible (e.g., step expects
                QAMetadata but context has TestMetadata)
        """
        ...


def get_type_name(t: type) -> str:
    """Get a human-readable type name for error messages.

    Handles generic types, typing module types, and builtins gracefully.

    Args:
        t: The type to format

    Returns:
        Human-readable type name suitable for error messages
    """
    # Handle generic types (e.g., dict[str, int])
    if hasattr(t, "__name__"):
        return str(t.__name__)

    # Handle typing module types
    if hasattr(t, "_name"):
        return str(t._name)

    # Fallback to string representation
    return str(t)


def extract_metadata_type_from_step(step: BaseStep[object]) -> type | None:
    """Extract the metadata type T from BaseStep[T] via __orig_bases__.

    This utility function uses Python's typing internals to extract the
    concrete type parameter from a generic step instance.

    Args:
        step: A BaseStep instance (potentially typed as BaseStep[object])

    Returns:
        The extracted type parameter T, or None if extraction fails

    Example:
        step = FnStep[QAMetadata](...)
        metadata_type = extract_metadata_type_from_step(step)
        # Returns: QAMetadata
    """
    try:
        # Check __orig_bases__ for generic type information
        if hasattr(step, "__orig_bases__"):
            orig_bases = step.__orig_bases__
            for base in orig_bases:
                # Look for BaseStep[T] pattern
                if hasattr(base, "__origin__") and hasattr(base, "__args__"):
                    from opencode_pipelines.core.steps.base import BaseStep
                    from opencode_pipelines.core.steps.fn import FnStep

                    # Check if this is a BaseStep specialization (including subclasses like FnStep)
                    origin = base.__origin__
                    is_base_step = (
                        origin is BaseStep
                        or (
                            hasattr(origin, "__name__")
                            and origin.__name__ == "BaseStep"
                        )
                        or origin is FnStep
                        or (hasattr(origin, "__name__") and origin.__name__ == "FnStep")
                    )
                    if is_base_step:
                        args = base.__args__
                        if args and len(args) >= 1:
                            return cast("type | None", args[0])

        # Fallback: check class __orig_bases__
        step_class = type(step)
        if hasattr(step_class, "__orig_bases__"):
            for base in step_class.__orig_bases__:
                if hasattr(base, "__args__"):
                    args = base.__args__
                    if args and len(args) >= 1:
                        return cast("type | None", args[0])

        return None
    except (AttributeError, TypeError, IndexError):
        return None


def extract_metadata_type_from_context(
    ctx: PipelineContext[object],
) -> type | None:
    """Extract the metadata type T from PipelineContext[T] via __orig_bases__.

    This utility function uses Python's typing internals to extract the
    concrete type parameter from a generic context instance.

    Args:
        ctx: A PipelineContext instance (potentially typed as PipelineContext[object])

    Returns:
        The extracted type parameter T, or None if extraction fails

    Example:
        ctx = PipelineContext[QAMetadata](...)
        metadata_type = extract_metadata_type_from_context(ctx)
        # Returns: QAMetadata
    """
    try:
        # Check __orig_bases__ for generic type information
        if hasattr(ctx, "__orig_bases__"):
            orig_bases = ctx.__orig_bases__
            for base in orig_bases:
                # Look for PipelineContext[T] pattern
                if hasattr(base, "__origin__") and hasattr(base, "__args__"):
                    from opencode_pipelines.core.context import PipelineContext

                    # Check if this is a PipelineContext specialization
                    origin = base.__origin__
                    if origin is PipelineContext or (
                        hasattr(origin, "__name__")
                        and origin.__name__ == "PipelineContext"
                    ):
                        args = base.__args__
                        if args and len(args) >= 1:
                            return cast("type | None", args[0])

        # Fallback: check class __orig_bases__
        ctx_class = type(ctx)
        if hasattr(ctx_class, "__orig_bases__"):
            for base in ctx_class.__orig_bases__:
                if hasattr(base, "__args__"):
                    args = base.__args__
                    if args and len(args) >= 1:
                        return cast("type | None", args[0])

        return None
    except (AttributeError, TypeError, IndexError):
        return None


def validate_metadata_compatibility(
    step: BaseStep[object],
    ctx: PipelineContext[object],
) -> None:
    """Validate that step and context have compatible metadata types.

    This runtime validation is essential for type-erased execution boundaries.
    It catches metadata type mismatches that mypy cannot detect due to
    type erasure (BaseStep[object] vs BaseStep[T]).

    Args:
        step: The step to execute (type-erased)
        ctx: The execution context (type-erased)

    Raises:
        TypeError: If metadata types are incompatible with descriptive message

    Error Message Format:
        "Step '{step_slug}' expects {step_metadata_type} but context has {ctx_metadata_type}"

    Example:
        # This would raise TypeError:
        step = FnStep[QAMetadata](...)
        ctx = PipelineContext[TestMetadata](...)
        validate_metadata_compatibility(step, ctx)
        # TypeError: Step 'analyze' expects QAMetadata but context has TestMetadata
    """
    step_meta_type = extract_metadata_type_from_step(step)
    ctx_meta_type = extract_metadata_type_from_context(ctx)

    # If we can't extract types, skip validation (runtime flexibility)
    if step_meta_type is None or ctx_meta_type is None:
        return

    # Ensure both extracted types are actual classes before using issubclass
    # This handles cases where type extraction returns non-class types
    if not isinstance(step_meta_type, type) or not isinstance(ctx_meta_type, type):
        return

    # Type-erased steps (BaseStep[object]) accept any metadata type
    # This is the key compatibility rule for execution boundaries
    if step_meta_type is object:
        return

    # Check if types are compatible (exact match or subclass relationship)
    # Context metadata must be same type or subclass of what step expects
    if step_meta_type is not ctx_meta_type and not issubclass(
        ctx_meta_type, step_meta_type
    ):
        step_slug = getattr(step, "slug", "unknown")
        step_type_name = get_type_name(step_meta_type)
        ctx_type_name = get_type_name(ctx_meta_type)

        raise TypeError(
            f"Step '{step_slug}' expects {step_type_name} but context has {ctx_type_name}"
        )
