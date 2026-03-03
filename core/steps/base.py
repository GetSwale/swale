# Base Step Implementation

"""Domain layer: Abstract step definitions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from opencode_pipelines.core.models import PipelineContext


class BaseStep(ABC):
    """Abstract base class for all pipeline step types.

    This formalizes what a 'step' is in the pipeline system, providing a unified
    inheritance hierarchy that replaces the current mix of protocols and inline wrappers.

    All concrete step implementations must inherit from this class and implement
    the abstract methods: _execute() and contains_slug().

    Attributes:
        name: Human-readable name for the step
        slug: Machine-readable identifier used for gating and tracking
    """

    __slots__ = ('name', 'slug')

    name: str
    slug: str

    def __init__(self, name: str, slug: str):
        self.name = name
        self.slug = slug

    @abstractmethod
    def _execute(self, ctx: PipelineContext) -> 'StepResult':
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            StepResult: Wrapper containing the updated context after execution
        """
        pass

    @abstractmethod
    def contains_slug(self, slug: str) -> bool:
        """Recursively check if this step or any nested steps contain the given slug.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this step or any nested steps
        """
        pass

    def should_run(self, ctx: PipelineContext) -> bool:
        """Determine if this step should run in the current context.

        This is an optional override for step-level gating logic. Defaults to True.
        Override in subclasses to add custom conditions.

        Args:
            ctx: The current pipeline context

        Returns:
            True if the step should execute, False otherwise
        """
        return True