# Generic Pipeline Registry

from typing import List, Dict, Optional
from .interfaces import PipelineStepInterface

class PipelineRegistry:
    """Registry for pipeline steps that allows dynamic registration and retrieval."""
    
    def __init__(self):
        self._steps: Dict[str, PipelineStepInterface] = {}
    
    def register_step(self, step: PipelineStepInterface) -> None:
        """Register a step with the registry."""
        if not hasattr(step, 'slug'):
            raise ValueError("Step must have a 'slug' attribute")
        self._steps[step.slug] = step
    
    def get_step(self, slug: str) -> Optional[PipelineStepInterface]:
        """Get a step by its slug."""
        return self._steps.get(slug)
    
    def get_all_steps(self) -> List[PipelineStepInterface]:
        """Get all registered steps."""
        return list(self._steps.values())
    
    def get_step_slugs(self) -> List[str]:
        """Get all registered step slugs."""
        return list(self._steps.keys())
    
    def unregister_step(self, slug: str) -> None:
        """Remove a step from the registry."""
        if slug in self._steps:
            del self._steps[slug]
    
    def clear(self) -> None:
        """Clear all registered steps."""
        self._steps.clear()