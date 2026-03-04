# Composite Step Implementations

"""Domain layer: Composite pattern implementations for step sequences and loops."""

from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Union, Generic, TypeVar

from opencode_pipelines.core.models import PipelineContext
from .simple import SimpleStep
from .base import BaseStep

T = TypeVar("T")


@dataclass(frozen=False)
class LoopIterationContext:
    """Local context for loop iterations that reduces global state pollution.

    This class encapsulates iteration-specific state so that steps inside
    loops don't need to modify the global PipelineContext for loop tracking.

    By keeping iteration state local, we avoid polluting the main context
    with temporary variables and make loop behavior more predictable.

    Attributes:
        iteration_count: Current iteration number (1-indexed)
        is_retry: True if this is a retry iteration (iteration > 1)
        max_retries: Maximum allowed retries for this loop
    """

    iteration_count: int = 0
    is_retry: bool = False
    max_retries: int = 0

    def increment(self) -> 'LoopIterationContext':
        """Return a new context with incremented iteration count.

        Returns:
            New LoopIterationContext instance with iteration_count + 1
        """
        return LoopIterationContext(
            iteration_count=self.iteration_count + 1,
            is_retry=self.iteration_count >= 1,
            max_retries=self.max_retries
        )


@dataclass(frozen=False)
class CompositeStep(BaseStep[T], Generic[T]):
    """Abstract base class for steps that contain other steps.

    Implements the composite pattern, allowing sequences and loops to be
    treated uniformly with simple steps. This enables nested structures
    where complex workflows can be built from simpler components.

    Concrete implementations must define their own add() method signature
    appropriate for their use case (e.g., LoopSequence.add() vs StepSequence.add()).

    Attributes:
        name: Human-readable name for the composite step
        slug: Machine-readable identifier used for gating and tracking
        steps: List of child steps contained within this composite
    """

    def __init__(self, name: str = "CompositeStep", slug: str = "composite") -> None:
        super().__init__(name=name, slug=slug)
        self.steps: list[BaseStep[T]] = []

    @abstractmethod
    def add(self, step: BaseStep[T]) -> CompositeStep[T]:
        """Add a child step to this composite.

        Must be implemented by subclasses with appropriate return type for chaining.
        """
        ...

    def contains_slug(self, slug: str) -> bool:
        """Recursively check all child steps for the slug."""
        return any(step.contains_slug(slug) for step in self.steps)


@dataclass(frozen=False)
class LoopSequence(CompositeStep[T], Generic[T]):
    """A loop that repeats a sequence of steps based on a condition.

    This class formalizes the loop pattern that was previously implemented
    via manual while-loops in QAPipeline. By making loops first-class citizens
    in the blueprint, we enable:

    - Consistent gating behavior across all loop types
    - Better testability of loop logic
    - Clear separation between loop definition and execution

    LoopSequence implements the composite pattern, allowing it to be nested
    within other sequences or used as a leaf node in step hierarchies.

    Standard Semantics (Double-Gating):
    -----------------------------------
    Loops exit if EITHER the condition is False OR max_loops is reached.
    - `condition`: Defines "When should this loop continue?" (Business Logic).
    - `max_loops`: Defines "What is the absolute maximum allowed attempts?" (Operational Constraint).

    Default behavior is max_loops=1, which ensures safety by default.

    Attributes:
        name: Human-readable name for the loop (e.g., "Tactical Loop")
        slug: Machine-readable identifier for gating purposes (required)
        max_loops: Maximum iterations allowed (default: 1, runs once unless >1)
        condition: Optional callable that determines if loop should continue early
        description: Optional metadata for debugging/logging
    """

    name: str
    slug: str
    max_loops: int = 1
    condition: Callable[[PipelineContext[T]], bool] | None = None
    description: Optional[str] = None

    def __post_init__(self) -> None:
        """Ensure max_loops has minimum value of 1."""
        if self.max_loops is None or self.max_loops < 1:
            object.__setattr__(self, 'max_loops', 1)

    def __init__(
        self,
        name: str | None = None,
        slug: str | None = None,
        max_loops: int | None = None,
        condition: Callable[[PipelineContext[T]], bool] | None = None,
        steps: Optional[Union['StepSequence[T]', list[BaseStep[T]]]] = None,
        description: Optional[str] = None,
        # Backward compatibility aliases
        check_condition: Callable[[PipelineContext[T]], bool] | None = None,
        sequence: Optional[Union['StepSequence[T]', list[BaseStep[T]]]] = None,
        max_iterations: int | None = None
    ) -> None:
        # Use dataclass defaults if not provided
        actual_name = name if name is not None else ""
        actual_slug = slug if slug is not None else "loop"

        super().__init__(name=actual_name, slug=actual_slug)

        object.__setattr__(self, 'name', actual_name)
        object.__setattr__(self, 'slug', actual_slug)

        # Support both new and old parameter names
        # Default to 1 if none provided
        self.max_loops = max_iterations if max_iterations is not None else (max_loops if max_loops is not None else 1)
        self.condition = check_condition if check_condition is not None else condition
        self.description = description
        self.steps: list[BaseStep[T]] = []

        # Add initial steps from either 'steps' or 'sequence' parameter
        init_steps = sequence if sequence is not None else steps
        if init_steps is not None:
            if isinstance(init_steps, StepSequence):
                for step in init_steps.steps:
                    self.add(step)
            elif isinstance(init_steps, list):
                for step in init_steps:
                    self.add(step)

    def should_run(self, ctx: PipelineContext[T]) -> bool:
        """Determine if this loop should execute based on current state.

        Uses dynamic attribute pattern to check iteration count against max_loops.

        Args:
            ctx: The current pipeline context

        Returns:
            True if the loop should continue iterating, False otherwise
        """
        safe_slug = self.slug.replace('-', '_')
        iteration_attr = f"{safe_slug}_iteration"
        max_attr = f"max_{safe_slug}_loops"

        # Support both dynamic_fields and direct attributes
        current_iteration = 0
        if hasattr(ctx, 'dynamic_fields') and iteration_attr in ctx.dynamic_fields:
            current_iteration = ctx.dynamic_fields[iteration_attr]
        else:
            current_iteration = getattr(ctx, iteration_attr, 0)

        # Get configured max (use loop's max_loops as default if not in context)
        configured_max = getattr(ctx, max_attr, self.max_loops)

        return current_iteration < configured_max

    def add(self, step: BaseStep[T]) -> LoopSequence[T]:
        """Add a step to this loop's sequence.

        Args:
            step: The BaseStep to add

        Returns:
            self for method chaining
        """
        self.steps.append(step)
        return self

    def contains_slug(self, slug: str) -> bool:
        """Recursively check if this loop or any nested steps contain the slug.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this loop or any child step
        """
        # Check if loop's own slug matches first
        if self.slug == slug:
            return True
        # Then recursively check inner sequence and all its children
        for step in self.steps:
            if hasattr(step, 'contains_slug'):
                try:
                    if step.contains_slug(slug):
                        return True
                except Exception:
                    pass
        return False

    def _execute(self, ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            PipelineContext: Updated context after all iterations complete
        """
        # If we have a PipelineExecutor, use it to handle gating and visiting
        try:
            from opencode_pipelines.core.executor import PipelineExecutor
            executor: PipelineExecutor[Any] = PipelineExecutor()
            return executor._visit_loop(self, ctx)
        except (ImportError, Exception):
            # Fallback for standalone execution
            safe_slug = self.slug.replace('-', '_')
            iteration_attr = f"{safe_slug}_iteration"

            # Initialize iteration count in context if not present
            if not hasattr(ctx, iteration_attr):
                ctx.dynamic_fields[iteration_attr] = 0

            # Run loop iterations
            while self.should_run(ctx):
                # Check custom termination condition if provided
                if self.condition and not self.condition(ctx):
                    break

                # Increment global counter BEFORE iteration
                ctx = ctx.replace(total_loops=ctx.total_loops + 1)

                # Execute child steps in sequence
                for step in self.steps:
                    ctx = step._execute(ctx)

                # Increment iteration count
                ctx.dynamic_fields[iteration_attr] = self._get_iteration_value(ctx, iteration_attr) + 1

            return ctx

    def _get_iteration_value(self, ctx: PipelineContext[T], iteration_attr: str) -> int:
        if hasattr(ctx, "dynamic_fields") and iteration_attr in ctx.dynamic_fields:
            value = ctx.dynamic_fields[iteration_attr]
            return int(value) if isinstance(value, (int, float)) else 0
        return getattr(ctx, iteration_attr, 0)


class StepSequence(CompositeStep[T], Generic[T]):
    """A sequence of steps to be run in order. Pure data container (no execution logic).

    StepSequence implements the composite pattern, allowing it to contain both
    simple steps and nested sequences. It provides two APIs:

    1. Legacy API (add()): Accepts slug, name, fn or nested StepSequence for backward compatibility
    2. Modern API (add_step(), add_sequence()): Type-safe method chaining

    Attributes:
        start_at: Optional starting point for gating (slug string or index int)
        steps: List of BaseStep instances in execution order
    """

    def __init__(self, start_at: Optional[Union[str, int]] = None) -> None:
        super().__init__(name="StepSequence", slug="sequence")
        self.start_at = start_at
        self.steps: list[BaseStep[T]] = []

    # New clean API for programmatic construction
    def add_step(
        self,
        name: str,
        slug: str,
        fn: Callable[..., Any],  # Flexible type to support QACtx alias and lambda functions
        child_slugs: Optional[list[str]] = None
    ) -> StepSequence[T]:
        """Add a SimpleStep to the sequence.

        Args:
            name: Human-readable name for the step
            slug: Machine-readable identifier
            fn: The callable function to execute
            child_slugs: Optional list of nested slugs for gating

        Returns:
            self for method chaining
        """
        step = SimpleStep(name=name, slug=slug, fn=fn, child_slugs=child_slugs or [])
        self.steps.append(step)
        return self

    def add_sequence(self, sequence: StepSequence[T]) -> StepSequence[T]:
        """Add a nested StepSequence to this sequence.

        Args:
            sequence: The StepSequence to nest

        Returns:
            self for method chaining
        """
        self.steps.append(sequence)
        return self

    # Backward compatibility: old add() signature for existing code
    def add(
        self,
        slug_or_step: Union[str, BaseStep[T]],
        name: Optional[str] = None,
        fn: Optional[Union[Callable[[PipelineContext[T]], PipelineContext[T]], StepSequence[T]]] = None,
        child_slugs: Optional[list[str]] = None
    ) -> StepSequence[T]:
        """Add a step to the sequence (supports both new and old API).

        Args:
            slug_or_step: The slug identifier or a BaseStep instance
            name: Human-readable name (if using old API)
            fn: Either a callable or nested StepSequence (if using old API)
            child_slugs: Optional list of child slugs for gating

        Returns:
            self for method chaining
        """
        # New API: add(step)
        if isinstance(slug_or_step, BaseStep):
            self.steps.append(slug_or_step)
            return self

        # Old API: add(slug, name, fn, child_slugs=None)
        slug = slug_or_step
        if fn is None:
             raise ValueError("fn must be provided when using the legacy add(slug, name, fn) API")

        if isinstance(fn, StepSequence):
            # For backward compatibility, we can wrap it if needed,
            # but StepSequence is now a BaseStep itself.
            # We just need to ensure the slug and name are applied if they differ.
            # In Blueprint 1.7, we prefer just adding the sequence.
            fn.name = name or fn.name
            fn.slug = slug or fn.slug
            if child_slugs:
                # We need a way to support child_slugs for StepSequence
                # For now, let's just use a SimpleStep wrapper if child_slugs provided
                step = SimpleStep(name=name or fn.name, slug=slug or fn.slug, fn=lambda c: fn._execute(c), child_slugs=child_slugs)
                self.steps.append(step)
            else:
                self.steps.append(fn)
        else:
            # Assume it's a callable
            step = SimpleStep(name=name or slug, slug=slug, fn=fn, child_slugs=child_slugs or [])
            self.steps.append(step)

        return self

    def _execute(self, ctx: PipelineContext[T]) -> PipelineContext[T]:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            PipelineContext: Updated context after all steps in sequence execute
        """
        # If we have a PipelineExecutor, use it to handle gating and visiting
        # This is the preferred way to execute sequences.
        try:
            from opencode_pipelines.core.executor import PipelineExecutor

            executor: PipelineExecutor[object] = PipelineExecutor()
            return executor._visit_sequence(self, ctx)  # type: ignore[arg-type, return-value]
        except (ImportError, Exception):
            # Fallback for standalone execution without executor
            for step in self.steps:
                ctx = step._execute(ctx)
            return ctx

    def contains_slug(self, slug: str) -> bool:
        """Recursively check if this sequence or any nested steps contain the slug.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this sequence or any child step
        """
        return any(step.contains_slug(slug) for step in self.steps)

