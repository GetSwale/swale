# Simple Step Implementation

"""Domain layer: Simple step wrapper for callable functions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional, Generic, TypeVar

from opencode_pipelines.core.models import PipelineContext
from .base import BaseStep

T = TypeVar("T")


@dataclass(frozen=False)
class StepResult(Generic[T]):
    """Wrapper for step execution results containing the updated context.

    This class encapsulates the result of executing any pipeline step,
    providing a consistent interface for returning the modified state
    after step execution.

    Attributes:
        ctx: The updated PipelineContext after step execution
    """

    __slots__ = ('ctx',)

    def __init__(self, ctx: PipelineContext[T]):
        self.ctx: PipelineContext[T] = ctx


class SimpleStep(BaseStep[T], Generic[T]):
    """A simple step that wraps a callable function.

    SimpleStep is the most basic unit of work in the pipeline system - it wraps
    any callable that takes a PipelineContext and returns an updated one.

    Attributes:
        name: Human-readable name for the step
        slug: Machine-readable identifier
        fn: Callable that executes the step logic, taking PipelineContext -> PipelineContext
        child_slugs: Optional list of nested slugs for gating purposes
    """

    def __init__(
        self,
        name: str,
        slug: str,
        fn: Callable[[PipelineContext[T]], PipelineContext[T]],
        child_slugs: Optional[list[str]] = None
    ):
        super().__init__(name=name, slug=slug)
        self.fn = fn
        self.child_slugs = child_slugs or []

    def _execute(self, ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            PipelineContext: Updated context after execution
        """
        return self.fn(ctx)

    def contains_slug(self, slug: str) -> bool:
        """Check if this step's slug or child slugs match."""
        return self.slug == slug or slug in self.child_slugs
