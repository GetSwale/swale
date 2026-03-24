# Step execution result types

"""Core data models for pipeline step execution results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=False)
class StepResult(Generic[T]):
    """Result wrapper for step execution outcomes.

    Provides a consistent way to represent both success and failure cases
    from step execution, with typed data on success or error message on failure.

    Attributes:
        success: True if the step completed successfully, False otherwise
        data: The result data (only present when success=True)
        error: Error message (only present when success=False)
    """

    success: bool
    data: T | None = None
    error: str | None = None


class Step(Generic[T]):
    """Abstract base class for pipeline steps.

    This provides a simple step abstraction where execute() returns
    a StepResult containing either the result data or an error message.

    Subclasses must implement the execute() method with their specific logic.

    Attributes:
        name: Human-readable name for the step (optional)
        slug: Machine-readable identifier for gating and tracking (optional)
    """

    def __init__(self, name: str | None = None, slug: str | None = None) -> None:
        """Initialize step with optional metadata.

        Args:
            name: Human-readable name for the step
            slug: Machine-readable identifier for gating purposes
        """
        self.name = name
        self.slug = slug

    @property
    def name(self) -> str | None:
        """Get human-readable name."""
        return getattr(self, "_name", None)

    @name.setter
    def name(self, value: str | None) -> None:
        object.__setattr__(self, "_name", value)

    @property
    def slug(self) -> str | None:
        """Get machine-readable identifier."""
        return getattr(self, "_slug", None)

    @slug.setter
    def slug(self, value: str | None) -> None:
        object.__setattr__(self, "_slug", value)

    def execute(self, *args: object, **kwargs: object) -> StepResult[T]:
        """Execute the step logic.

        This is a stub implementation that returns an error result.
        Subclasses must override this method with their actual implementation.

        Args:
            *args: Positional arguments (typically ctx or other context data)
            **kwargs: Keyword arguments for flexibility in subclass signatures

        Returns:
            StepResult indicating success or failure
        """
        return StepResult(
            success=False,
            data=None,
            error="execute() not implemented",
        )
