# Generic Pipeline Step Base Class

from abc import ABC, abstractmethod
from typing import Any
from dataclasses import dataclass

class BasePipelineStep(ABC):
    """Base class for pipeline steps that provides common functionality."""
    
    def __init__(self, slug: str, name: str):
        self.slug = slug
        self.name = name
    
    @abstractmethod
    def should_run(self, context: Any) -> bool:
        """Determine if this step should run in the current context."""
        pass
    
    @abstractmethod
    def run(self, context: Any) -> Any:
        """Execute the step logic."""
        pass