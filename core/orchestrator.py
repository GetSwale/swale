# Generic Pipeline Orchestrator

from typing import Any, List, Optional, TYPE_CHECKING, TypeVar, Generic
from pathlib import Path

if TYPE_CHECKING:
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol
    from opencode_pipelines.core.models.models import PipelineContext

T = TypeVar("T")


class PipelineOrchestrator(Generic[T]):
    """Generic pipeline orchestrator that works with registered steps.

    This class is intentionally domain-agnostic and does not depend on any
    specific metadata implementation (QAMetadata, TestMetadata, etc.).
    Domain-specific orchestrators should override create_context() as needed.
    """

    def __init__(
        self,
        registry: Optional[Any] = None,
        config: Optional[Any] = None,
        runner: Optional["CommandRunnerProtocol"] = None
    ) -> None:
        from opencode_pipelines.core.pipeline_registry import PipelineRegistry
        from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration

        self.registry = registry or PipelineRegistry()
        self.config = config or PipelineConfiguration("generic", [], {}, {})
        self.runner = runner

    def create_context(
        self,
        php_file: Path,
        rel_path: str,
        rel_noext: str,
        plan: Path,
        run_dir: Path,
        metadata: T | None = None,
        **kwargs: Any
    ) -> "PipelineContext[T]":
        """Create a generic pipeline context.

        This method is intentionally domain-agnostic and does not depend on any
        specific metadata implementation (QAMetadata, TestMetadata, etc.).
        
        Args:
            php_file: Absolute path to PHP file being processed
            rel_path: Relative path string (e.g., 'src/Foo.php')
            rel_noext: Relative path without extension (e.g., 'src/Foo')
            plan: Path to the markdown plan file
            run_dir: Directory for runtime artifacts and logs
            metadata: Optional custom metadata instance (for testing)
            **kwargs: Additional configuration passed to PipelineContext

        Returns:
            PipelineContext[T] with generic metadata type parameter
        """
        from opencode_pipelines.core.models.models import PipelineContext

        assert self.runner is not None, "Runner must be provided to orchestrator"
        
        # Create default metadata if not provided - caller should override for testing
        ctx = PipelineContext[T](
            runner=self.runner,
            php_file=php_file,
            rel_path=rel_path,
            rel_noext=rel_noext,
            plan=plan,
            run_dir=run_dir,
            metadata=metadata,  # type: ignore[arg-type]
            **kwargs
        )

        return ctx

    def run_pipeline(self, context: Any, step_slugs: Optional[List[str]] = None) -> None:
        """Run the pipeline with the given context and step sequence."""
        if step_slugs is None:
            # Use all registered steps in order
            step_slugs = self.registry.get_step_slugs()

        for slug in step_slugs:
            step = self.registry.get_step(slug)
            if step and hasattr(step, 'should_run') and not step.should_run(context):
                continue
            if step:
                step._execute(context)  # Phase 1: All steps use _execute()

    def run_pipeline_with_config(self, context: Any, config: Any) -> None:
        """Run the pipeline with a specific configuration."""
        self.config = config
        self.run_pipeline(context, config.step_sequence)
