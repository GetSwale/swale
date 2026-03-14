# Generic Pipeline Registry

from typing import TYPE_CHECKING, Generic, Optional, TypeVar

if TYPE_CHECKING:
    from opencode_pipelines.core.steps.base import BaseStep

T = TypeVar("T", covariant=True)


class PipelineRegistry(Generic[T]):
    """Registry for pipeline steps that allows dynamic registration and retrieval."""

    _steps: dict[str, "BaseStep[T]"]

    def __init__(self) -> None:
        self._steps = {}

    def register_step(self, step: "BaseStep[T]") -> None:
        """Register a step with the registry.

        Args:
            step: Step object with 'slug' attribute

        Raises:
            ValueError: If step doesn't have a 'slug' attribute
        """
        if not hasattr(step, "slug"):
            raise ValueError("Step must have a 'slug' attribute")
        self._steps[step.slug] = step

    def get_step(self, slug: str) -> Optional["BaseStep[T]"]:
        """Get a step by its slug.

        Args:
            slug: The unique identifier for the step

        Returns:
            The step if found, None otherwise
        """
        return self._steps.get(slug)

    def get_all_steps(self) -> list["BaseStep[T]"]:
        """Get all registered steps.

        Returns:
            List of all registered step objects
        """
        return list(self._steps.values())

    def get_step_slugs(self) -> list[str]:
        """Get all registered step slugs.

        Returns:
            List of slug strings for all registered steps
        """
        return list(self._steps.keys())

    def unregister_step(self, slug: str) -> None:
        """Remove a step from the registry.

        Args:
            slug: The slug of the step to remove
        """
        if slug in self._steps:
            del self._steps[slug]

    def clear(self) -> None:
        """Clear all registered steps."""
        self._steps.clear()
