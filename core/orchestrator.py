# Generic Pipeline Orchestrator

from typing import Any, List, Optional


class PipelineOrchestrator:
    """Generic pipeline orchestrator that works with registered steps."""
    
    def __init__(
        self, 
        registry: Optional[Any] = None, 
        config: Optional[Any] = None
    ):
        from opencode_pipelines.core.pipeline_registry import PipelineRegistry
        from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
        
        self.registry = registry or PipelineRegistry()
        self.config = config or PipelineConfiguration("generic", [], {}, {})
    
    def run_pipeline(self, context: Any, step_slugs: Optional[List[str]] = None) -> None:
        """Run the pipeline with the given context and step sequence."""
        if step_slugs is None:
            # Use all registered steps in order
            step_slugs = self.registry.get_step_slugs()
        
        for slug in step_slugs:
            step = self.registry.get_step(slug)
            if step and hasattr(step, 'should_run') and step.should_run(context):
                if hasattr(step, 'run'):
                    step.run(context)
    
    def run_pipeline_with_config(self, context: Any, config: Any) -> None:
        """Run the pipeline with a specific configuration."""
        self.config = config
        self.run_pipeline(context, config.step_sequence)