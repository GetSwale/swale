from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from collections.abc import Callable

    from opencode_pipelines.core.context import PipelineContext

from opencode_pipelines.core.models.error import ErrorCategory, StepError
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.steps.base import BaseStep

T = TypeVar("T")


@dataclass(frozen=False)
class FnStep(BaseStep[T], Generic[T]):
    """First-class step wrapper for callable functions.

    This class provides a clean way to wrap standalone callable functions
    as pipeline steps, making them first-class citizens in the execution graph.

    Attributes:
        name: Human-readable name for the step
        slug: Machine-readable identifier (required for gating/audit)
        fn: Callable that takes PipelineContext and returns updated context

    Note: FnStep is a leaf node and does not support child_slugs since it
    wraps a single callable, not nested structures.
    """

    name: str
    slug: str
    fn: Callable[[PipelineContext[T]], PipelineContext[T]]
    metadata: object | None = field(default=None)

    def _execute(self, ctx: PipelineContext[T]) -> ExecutionResult[PipelineContext[T]]:
        """Execute the wrapped callable function.

        All exceptions are caught and stored as original_exception for Python runtime access.
        The error is returned via ExecutionResult(success=False) for functional handling.

        Returns:
            ExecutionResult with updated context on success, or Error on failure
        """
        try:
            result = self.fn(ctx)
            return ExecutionResult(success=True, data=result)
        except Exception as e:
            # Catch ALL exceptions and store original exception for Python runtime access
            return ExecutionResult(
                success=False,
                error=StepError(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message="FnStep execution failed",  # Keep message descriptive
                    details={
                        "exception_type": f"{type(e).__module__}.{type(e).__name__}",
                        "exception_message": str(e),
                    },
                    step_slug=self.slug,
                    original_exception=e,  # Store for Python isinstance() checks
                ),
            )

    def contains_slug(self, slug: str) -> bool:
        """FnStep is a leaf node - only its own slug matches.

        Args:
            slug: The slug to search for

        Returns:
            True if slug matches this step's slug
        """
        return self.slug == slug


__all__ = ["FnStep", "T"]
