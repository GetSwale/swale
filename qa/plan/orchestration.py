# Pipeline Orchestration

"""Domain layer: Base pipeline definition and common orchestration functionality."""

from __future__ import annotations

from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
    from opencode_pipelines.core.pipeline_registry import PipelineRegistry
    from opencode_pipelines.core.steps.base import BaseStep

T = TypeVar("T")


class BasePipeline(Generic[T]):
    """Base class for all pipeline implementations that provides common functionality.

    This class defines the common interface and behavior shared by all pipeline types.
    It provides basic step registration and retrieval capabilities, while concrete
    implementations override run_pipeline() with domain-specific logic.

    Attributes:
        registry: PipelineRegistry instance for step management
        config: PipelineConfiguration instance (internal use only)
        context: Current execution context (set during pipeline runs)
    """

    registry: PipelineRegistry[T]
    config: PipelineConfiguration
    context: PipelineContext[T] | None

    def __init__(
        self,
        registry: PipelineRegistry[T] | None = None,
        config: PipelineConfiguration | None = None,
    ) -> None:
        from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
        from opencode_pipelines.core.pipeline_registry import PipelineRegistry

        self.registry = registry or PipelineRegistry[T]()
        self.config = config or PipelineConfiguration("generic", [], {}, {})
        self.context = None

    def register_step(self, step: BaseStep[T]) -> None:
        """Register a step with the pipeline.

        Args:
            step: The step to register (must have 'slug' attribute)
        """
        self.registry.register_step(step)

    def run_pipeline(self, context: PipelineContext[T]) -> None:
        """Run the pipeline using registered steps.

        This is a generic implementation that can be overridden by specific pipeline types.
        Subclasses must implement this method with their execution logic.

        Args:
            context: The PipelineContext containing execution state

        Raises:
            NotImplementedError: If not overridden in subclass
        """
        # This is a generic implementation that can be overridden by specific pipeline types
        raise NotImplementedError("Subclasses must implement run_pipeline method")

    def get_step(self, slug: str) -> BaseStep[T] | None:
        """Get a registered step by slug.

        Args:
            slug: The unique identifier for the step

        Returns:
            The step if found, None otherwise
        """
        return self.registry.get_step(slug)

    def get_all_steps(self) -> list[BaseStep[T]]:
        """Get all registered steps.

        Returns:
            List of all registered step objects
        """
        return self.registry.get_all_steps()

    def set_config(self, config: PipelineConfiguration) -> None:
        """Set the pipeline configuration.

        Args:
            config: The PipelineConfiguration to use for this pipeline
        """
        self.config = config
