# Base Step Implementation

"""Domain layer: Abstract step definitions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.models.execution_result import ExecutionResult

T = TypeVar("T")


class BaseStep(ABC, Generic[T]):
    """Abstract base class for all pipeline step types.

    This formalizes what a 'step' is in the pipeline system, providing a unified
    inheritance hierarchy that replaces the current mix of protocols and inline wrappers.

    All concrete step implementations must inherit from this class and implement
    the abstract methods: _execute() and contains_slug().

    NEW PATTERN (Functional Results):
    ----------------------------------
    The _execute() method returns ExecutionResult[PipelineContext[T]] instead of
    raising exceptions for normal error flow. This enables:

    1. Explicit failure states that can be inspected without try/except
    2. Cleaner retry logic via ExecutionResult.should_retry property
    3. Language-agnostic serialization (Phase 6) - JSON serialization works naturally
    4. Consistent pattern across all primitives (Retry, Catch, Branch, etc.)

    When to use exceptions:
    -----------------------
    Exceptions should only be raised for truly unexpected errors:
    - Programming bugs (assertion failures)
    - Resource exhaustion (OutOfMemoryError)
    - System-level failures (OSError for disk full)

    For domain-specific failures (validation failed, agent timeout, etc.),
    return ExecutionResult(success=False, error=StepError(...)) instead.

    Attributes:
        name: Human-readable name for the step
        slug: Machine-readable identifier used for gating and tracking
    """

    __slots__ = ("name", "slug")

    name: str
    slug: str
    metadata: object | None = None

    def __init__(self, name: str, slug: str) -> None:
        self.name = name
        self.slug = slug

    @abstractmethod
    def _execute(self, ctx: PipelineContext[T]) -> ExecutionResult[PipelineContext[T]]:
        """Execute step and return functional result.

        NEW PATTERN (replaces exception-based):
        - Return ExecutionResult(success=True, data=updated_ctx) on success
        - Return ExecutionResult(success=False, error=StepError(...)) on failure

        OPTIONAL: Steps can still raise exceptions for fatal errors,
        but functional results are preferred for retryable failures.

        Args:
            ctx: The current pipeline context

        Returns:
            ExecutionResult containing updated context or error state
        """
        pass

    @abstractmethod
    def contains_slug(self, slug: str) -> bool:
        """Recursively check if this step or any nested steps contain the given slug.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this step or any nested steps
        """
        pass

    def should_run(self, ctx: PipelineContext[T]) -> bool:
        """Determine if this step should run in the current context.

        This is an optional override for step-level gating logic. Defaults to True.
        Override in subclasses to add custom conditions.

        Args:
            ctx: The current pipeline context

        Returns:
            True if the step should execute, False otherwise
        """
        return True
