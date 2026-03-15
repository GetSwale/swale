from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Generic, TypeVar

from opencode_pipelines.core.models.metadata import ResultMetadata

if TYPE_CHECKING:
    from opencode_pipelines.core.models.error import Error

T = TypeVar("T")


@dataclass(frozen=True)
class ExecutionResult(Generic[T]):
    """Functional result type for step execution.

    This type replaces exception-based error handling with functional results,
    enabling:
    - Explicit failure states that can be inspected without try/except
    - Language-agnostic serialization (Phase 6 language bridge)
    - Cleaner retry logic via ExecutionResult.should_retry property

    Thread-Safety Notes:
    --------------------
    This class is frozen (immutable) to ensure thread-safety during
    concurrent pipeline execution. To create modified copies, use
    dataclasses.replace():

        from dataclasses import replace as dc_replace
        result = dc_replace(result, success=False, error=error)

    This prevents race conditions when multiple threads access the same
    ExecutionResult object during checkpointing or logging operations.

    Attributes:
        success: True if step completed successfully, False otherwise
        data: The result data (PipelineContext[T] for steps, or domain-specific data)
        error: Optional Error instance (base class), can be StepError or other domain types
        metadata: Type-safe ResultMetadata container for additional context

    Future expansion fields (add as needed via refactor):
        - warnings: list[str]  # Non-fatal issues that don't affect success
        - attempts: int        # Number of attempts made
        - timestamp: datetime  # When result was created
    """

    success: bool
    data: T | None = None
    error: Error | None = None
    metadata: ResultMetadata = field(default_factory=ResultMetadata)

    @property
    def should_retry(self) -> bool:
        """Determine if step should be retried based on result.

        Checks metadata["retryable"] flag (defaults to False).

        Returns:
            True if the failure is retryable, False otherwise
        """
        if not self.success:
            retryable = self.metadata.get("retryable", False)
            return bool(retryable)
        return False


__all__ = ["ExecutionResult", "T"]
