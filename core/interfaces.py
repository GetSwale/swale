# Interfaces for Pipeline Steps and Orchestrators

from typing import Protocol, List, Any
from pathlib import Path

# Note: PipelineState moved to opencode_pipelines.core.models
# PipelineStepInterface is now superseded by BaseStep in steps/simple.py
# This protocol is kept for backward compatibility with external code
class PipelineStepInterface(Protocol):
    """Legacy interface for pipeline steps (deprecated, use BaseStep instead)."""

    @property
    def slug(self) -> str:
        """Unique identifier for the step."""
        ...

    @property
    def name(self) -> str:
        """Human-readable name for the step."""
        ...

    def should_run(self, context: Any) -> bool:
        """Determine if this step should run in the current context."""
        ...

    def _execute(self, context: Any) -> Any:
        """Internal execution method. Called by executor or standalone runners."""
        ...

class PipelineRegistryInterface(Protocol):
    """Interface for pipeline step registries."""

    def register_step(self, step: PipelineStepInterface) -> None:
        """Register a step with the registry."""
        ...

    def get_step(self, slug: str) -> PipelineStepInterface:
        """Get a step by its slug."""
        ...

    def get_all_steps(self) -> List[PipelineStepInterface]:
        """Get all registered steps."""
        ...

    def get_step_slugs(self) -> List[str]:
        """Get all registered step slugs."""
        ...

class PipelineOrchestratorInterface(Protocol):
    """Interface for pipeline orchestrators."""

    def run_pipeline(self, context: Any) -> None:
        """Run the pipeline with the given context."""
        ...
