# Generic Pipeline Orchestrator

from typing import Any, List, Optional, TYPE_CHECKING
from pathlib import Path

if TYPE_CHECKING:
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol
    from opencode_pipelines.core.models.models import PipelineContext
    from opencode_pipelines.qa.models import QAMetadata


class PipelineOrchestrator:
    """Generic pipeline orchestrator that works with registered steps."""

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
        **kwargs: Any
    ) -> "PipelineContext[QAMetadata]":
        """Create a QA-specific pipeline context with initialized metadata.

        This method centralizes context creation for all QA pipeline invocations,
        ensuring consistent initialization of domain fields in QAMetadata.

        Args:
            php_file: Absolute path to PHP file being processed
            rel_path: Relative path string (e.g., 'src/Foo.php')
            rel_noext: Relative path without extension (e.g., 'src/Foo')
            plan: Path to the markdown plan file
            run_dir: Directory for runtime artifacts and logs
            **kwargs: Additional configuration passed to QAMetadata

        Returns:
            PipelineContext[QAMetadata] with all domain fields properly initialized
        """
        from opencode_pipelines.qa.models import QAMetadata
        from opencode_pipelines.core.models.models import PipelineContext

        # Create metadata container first
        metadata = QAMetadata(
            php_file=php_file,
            rel_path=rel_path,
            rel_noext=rel_noext,
            **kwargs  # Allows overriding defaults like strategic_max_loops
        )

        # Create context with metadata as generic parameter
        assert self.runner is not None, "Runner must be provided to orchestrator"
        ctx = PipelineContext[QAMetadata](
            runner=self.runner,
            plan=plan,
            run_dir=run_dir,
            metadata=metadata,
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
