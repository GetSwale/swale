# Generic Pipeline Step Base Class

from abc import ABC, abstractmethod
from typing import TypedDict


class Context(TypedDict):
    """Pipeline execution context."""

    pass


class BasePipelineStep(ABC):
    """Base class for pipeline steps that provides common functionality."""

    def __init__(self, slug: str, name: str) -> None:
        self.slug = slug
        self.name = name

    @abstractmethod
    def should_run(self, context: Context) -> bool:
        """Determine if this step should run in the current context."""
        pass

    @abstractmethod
    def _execute(self, context: Context) -> Context:
        """Internal execution method. Called by executor or standalone runners."""
        pass
