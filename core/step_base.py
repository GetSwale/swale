# Generic Pipeline Step Base Class

from abc import ABC, abstractmethod
from typing import Any
from dataclasses import dataclass

class BasePipelineStep(ABC):
    """Base class for pipeline steps that provides common functionality."""

    def __init__(self, slug: str, name: str) -> None:
        self.slug = slug
        self.name = name

    @abstractmethod
    def should_run(self, context: Any) -> bool:
        """Determine if this step should run in the current context."""
        pass

    @abstractmethod
    def _execute(self, context: Any) -> Any:
        """Internal execution method. Called by executor or standalone runners."""
        pass
