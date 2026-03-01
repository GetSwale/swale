# Generic Pipeline Orchestrator

from typing import Any, List, Optional
from .interfaces import PipelineRegistryInterface, PipelineStepInterface
from .pipeline_registry import PipelineRegistry
from .pipeline_configuration import PipelineConfiguration

class PipelineOrchestrator:
    """Generic pipeline orchestrator that works with registered steps."""
    
    def __init__(self, registry: Optional[PipelineRegistryInterface] = None, config: Optional[PipelineConfiguration] = None):
        self.registry = registry or PipelineRegistry()
        self.config = config or PipelineConfiguration("generic", [], {}, {})
    
    def run_pipeline(self, context: Any, step_slugs: Optional[List[str]] = None) -> None:
        """Run the pipeline with the given context and step sequence."""
        if step_slugs is None:
            # Use all registered steps in order
            step_slugs = self.registry.get_step_slugs()
        
        for slug in step_slugs:
            step = self.registry.get_step(slug)
            if step and step.should_run(context):
                step.run(context)
    
    def run_pipeline_with_config(self, context: Any, config: PipelineConfiguration) -> None:
        """Run the pipeline with a specific configuration."""
        self.config = config
        self.run_pipeline(context, config.step_sequence)