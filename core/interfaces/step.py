"""Step execution protocol for structural typing."""

from __future__ import annotations

from typing import (
    TYPE_CHECKING,
    Generic,
    Protocol,
    TypeVar,
    runtime_checkable,
)

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.models.execution_result import ExecutionResult


T = TypeVar("T")


@runtime_checkable
class StepStateProtocol(Protocol):
    """Protocol for step-level state tracking with retry logic.

    This enables:
    - Testing via MagicMock implementing the protocol
    - Type checking without coupling to concrete implementations
    - Swappable domain-specific state classes

    Attributes:
        step_id: Unique identifier for the step (domain-defined format)
            Example: "_00", "_01" for blueprint subtasks, or "fix_missing_return_type" for QA fixes

        status: Current state of the step (domain defines valid values via enum or string)
            Core provides generic StepStatus enum, but domains can use their own

        retry_count: Number of retry attempts made (default 0)

        max_retries: Maximum allowed retries before giving up (default 3)
    """

    step_id: str
    status: object
    retry_count: int
    max_retries: int

    def transition_to(self, new_status: object) -> None: ...

    def record_failure(self, error: str) -> None: ...

    def mark_complete(self) -> None: ...

    def should_retry(self) -> bool: ...


@runtime_checkable
class StepExecutionProtocol(Generic[T], Protocol):
    """Structural typing protocol for step execution.

    This protocol defines the execution contract that all steps must fulfill,
    independent of inheritance from BaseStep ABC. It enables:

    1. Mocking in tests without requiring BaseStep inheritance
    2. Structural typing checks via isinstance(step, StepExecutionProtocol)
    3. Clear documentation of the step execution interface

    Relationship to BaseStep:
    -------------------------
    - BaseStep is an ABC that all steps SHOULD inherit from (inheritance-based)
    - StepExecutionProtocol defines what a step DOES (structural typing)
    - A class can implement both, or just one depending on needs

    Example usage in tests:
        >>> mock_step = MagicMock()
        >>> mock_step._execute = lambda ctx: ExecutionResult(success=True, data=ctx)
        >>> assert isinstance(mock_step, StepExecutionProtocol)  # True!

    Attributes/Methods:
        _execute(ctx): Internal execution method called by executor
        run(ctx): Public wrapper for standalone/CLI usage
        contains_slug(slug): Check if step contains given slug (for gating)
    """

    def _execute(self, ctx: PipelineContext[T]) -> ExecutionResult[PipelineContext[T]]:
        """Internal execution method called by executor.

        This is the core execution contract that all steps must implement.
        The executor calls this method directly - it should never be
        overridden in domain pipelines.

        NEW PATTERN (Functional Results):
            Return ExecutionResult(success=True, data=updated_ctx) on success
            Return ExecutionResult(success=False, error="...") on failure

        Args:
            ctx: Current pipeline context

        Returns:
            ExecutionResult containing updated context or error state
        """
        ...

    def run(self, ctx: PipelineContext[T]) -> ExecutionResult[PipelineContext[T]]:
        """Public entry point for standalone/CLI usage.

        This wraps _execute() and provides a consistent interface for:
        - __main__ scripts
        - CLI tools
        - Manual testing

        Can be overridden for custom pre/post logic, but typically
        just delegates to _execute().

        Args:
            ctx: Current pipeline context

        Returns:
            ExecutionResult from _execute()
        """
        ...

    def contains_slug(self, slug: str) -> bool:
        """Recursively check if this step or any nested steps contain the given slug.

        Used by gating logic to determine if a step can be started via --start-at flag.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this step or any children
        """
        ...


__all__ = ["StepExecutionProtocol", "StepStateProtocol"]

# Note: BaseStep is re-exported from __init__.py for convenience
