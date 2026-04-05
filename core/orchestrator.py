# Generic Pipeline Orchestrator

from contextlib import suppress
from pathlib import Path
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol
    from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
    from opencode_pipelines.core.pipeline_registry import PipelineRegistry


class PipelineOrchestrator:
    """Generic pipeline orchestrator that works with registered steps.

    This class is intentionally domain-agnostic and does not depend on any
    specific metadata implementation. Domain-specific orchestrators should
    override create_context() as needed.
    """

    def __init__(
        self,
        registry: "PipelineRegistry[object] | None" = None,
        config: "PipelineConfiguration | None" = None,
        runner: Optional["CommandRunnerProtocol"] = None,
    ) -> None:
        from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
        from opencode_pipelines.core.pipeline_registry import PipelineRegistry

        self.registry = registry or PipelineRegistry()
        self.config = config or PipelineConfiguration("generic", [], {}, {})
        self.runner = runner

    def run_pipeline_with_config(
        self, context: "PipelineContext[object]", config: "PipelineConfiguration"
    ) -> None:
        """Run the pipeline with a specific configuration."""
        self.config = config
        self.run_pipeline(context, config.step_sequence)

    def create_context(
        self,
        php_file: Path | None = None,
        rel_path: str | None = None,
        rel_noext: str | None = None,
        plan: Path | None = None,
        run_dir: Path | None = None,
        metadata: object | None = None,
    ) -> "PipelineContext[object]":
        """Create a generic pipeline context.

        This method is intentionally domain-agnostic and does not depend on any
        specific metadata implementation. Domain-specific fields are stored via
        setattr() when available, allowing flexibility across different pipelines.

        Args:
            php_file: Absolute path to PHP file being processed (stored in metadata)
            rel_path: Relative path string (e.g., 'src/Foo.php') (stored in metadata)
            rel_noext: Relative path without extension (e.g., 'src/Foo') (stored in metadata)
            plan: Path to the markdown plan file
            run_dir: Directory for runtime artifacts and logs
            metadata: Optional custom metadata instance (for testing)

        Returns:
            PipelineContext[T] with generic metadata type parameter
        """
        from opencode_pipelines.core.models import PipelineContext

        assert self.runner is not None, "Runner must be provided to orchestrator"
        assert plan is not None, "plan is required"
        assert run_dir is not None, "run_dir is required"

        # Store PHP file info in metadata if available (domain-specific data)
        # This allows any domain implementation to store these values via setattr()
        if metadata is not None and php_file is not None:
            # Try to set php_file on metadata if it supports it (custom slots)
            with suppress(AttributeError):
                object.__setattr__(metadata, "php_file", php_file)

        from opencode_pipelines.core.context import PipelineContext

        ctx: PipelineContext[object] = PipelineContext[object](
            runner=self.runner,
            plan=plan,
            run_dir=run_dir,
            metadata=metadata,
        )

        return ctx

    def run_pipeline(
        self, context: "PipelineContext[object]", step_slugs: list[str] | None = None
    ) -> None:
        """Run the pipeline with the given context and step sequence."""
        if step_slugs is None:
            # Use all registered steps in order
            step_slugs = self.registry.get_step_slugs()

        for slug in step_slugs:
            step = self.registry.get_step(slug)
            if step and hasattr(step, "should_run") and not step.should_run(context):
                continue
            if step:
                step._execute(context)
