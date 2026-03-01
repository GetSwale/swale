# QA Pipeline Implementation

from typing import Any, Optional
from opencode_pipelines.core.blueprint import BasePipeline, PipelineContext
from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
from opencode_pipelines.core.orchestrator import PipelineOrchestrator
from opencode_pipelines.qa.steps import preflight, analyze, plan, review, implement, run_tests, validate, evaluate


class QAPipeline(BasePipeline):
    """QA-specific pipeline implementation that extends the base pipeline."""
    
    def __init__(self, registry: Optional[PipelineRegistry] = None, config: Optional[PipelineConfiguration] = None):
        super().__init__(registry, config)
        
        # Initialize with default QA steps
        self._initialize_default_steps()
    
    def _initialize_default_steps(self):
        """Initialize default QA steps."""
        # Register default QA steps
        self.register_step(preflight)
        self.register_step(analyze)
        self.register_step(plan)
        self.register_step(review)
        self.register_step(implement)
        self.register_step(run_tests)
        self.register_step(validate)
        self.register_step(evaluate)
    
    def run_pipeline(self, context: PipelineContext) -> None:
        """Run the QA pipeline using the orchestrator."""
        # Use the orchestrator to run the pipeline with the registered steps
        orchestrator = PipelineOrchestrator(self.registry, self.config)
        orchestrator.run_pipeline(context)
    
    def run_pipeline_with_config(self, context: PipelineContext, config: PipelineConfiguration) -> None:
        """Run the pipeline with a specific configuration."""
        orchestrator = PipelineOrchestrator(self.registry, config)
        orchestrator.run_pipeline_with_config(context, config)
    
    def get_step_sequence(self) -> list[str]:
        """Get the default step sequence for QA pipeline."""
        return [
            preflight.SLUG,
            analyze.SLUG,
            plan.SLUG,
            review.SLUG,
            implement.SLUG,
            run_tests.SLUG,
            validate.SLUG,
            evaluate.SLUG
        ]