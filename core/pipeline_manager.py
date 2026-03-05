# Pipeline Manager for Dynamic Pipeline Registration

from typing import TYPE_CHECKING

from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration

if TYPE_CHECKING:
    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.core.plan import BasePipeline


class PipelineManager:
    """Manages multiple pipeline types and their configurations."""

    def __init__(self) -> None:
        self.pipelines: dict[str, type] = {}
        self.configurations: dict[str, PipelineConfiguration] = {}

    def register_pipeline(
        self,
        name: str,
        pipeline_class: type,
        config: PipelineConfiguration | None = None,
    ) -> None:
        """Register a new pipeline type."""
        self.pipelines[name] = pipeline_class
        if config:
            self.configurations[name] = config

    def get_pipeline(self, name: str) -> type | None:
        """Get a registered pipeline class."""
        return self.pipelines.get(name)

    def get_configuration(self, name: str) -> PipelineConfiguration | None:
        """Get configuration for a pipeline."""
        return self.configurations.get(name)

    def create_pipeline(
        self, name: str, **kwargs: object
    ) -> "BasePipeline[PipelineContext[object]]":
        """Create an instance of a registered pipeline."""
        pipeline_class = self.get_pipeline(name)
        if not pipeline_class:
            raise ValueError(f"Pipeline '{name}' not registered")

        # Create pipeline with any provided configuration
        config = self.get_configuration(name)
        if config:
            kwargs["config"] = config

        result: BasePipeline[PipelineContext[object]] = pipeline_class(**kwargs)
        return result

    def list_pipelines(self) -> list[str]:
        """List all registered pipeline names."""
        return list(self.pipelines.keys())
