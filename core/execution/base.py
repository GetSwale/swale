"""Execution strategy interface and registry for step execution."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from opencode_pipelines.core.executor import PipelineExecutor
    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.core.steps.base import BaseStep


T = TypeVar("T")


class ExecutionStrategy(ABC, Generic[T]):
    """Abstract base class for step execution strategies.

    Strategies encapsulate the execution logic for different step types,
    following the Strategy Pattern to decouple execution behavior from
    the executor dispatcher.

    Each strategy handles a specific BaseStep subclass:
    - SimpleExecutionStrategy: Handles SimpleStep (leaf nodes)
    - SequenceExecutionStrategy: Handles StepSequence (composite nodes)
    - LoopExecutionStrategy: Handles LoopSequence (iterative structures)

    Strategies use mixed delegation pattern:
    - Leaf strategies call step._execute() directly
    - Composite strategies delegate nested steps via visitor._visit()
    """

    @abstractmethod
    def execute(
        self,
        step: BaseStep[T],
        context: PipelineContext[T],
        executor: PipelineExecutor[T],
    ) -> PipelineContext[T]:
        """Execute a step and return updated context.

        Args:
            step: The BaseStep instance to execute
            context: Current pipeline execution context
            executor: PipelineExecutor for delegation

        Returns:
            Updated PipelineContext after execution completes

        Raises:
            Exception: Any exception raised during step execution
        """
        pass


class StrategyRegistry(Generic[T]):
    """Registry for mapping step types to their execution strategies.

    Provides type-safe dispatch of steps to appropriate execution strategies.
    Thread-safe registration and lookup operations.

    Example:
        registry = StrategyRegistry()
        registry.register(SimpleStep, SimpleExecutionStrategy())
        strategy = registry.get(type(some_step))
    """

    def __init__(self) -> None:
        """Initialize empty strategy registry."""
        self._strategies: dict[type, ExecutionStrategy[T]] = {}

    def register(self, step_type: type, strategy: ExecutionStrategy[T]) -> None:
        """Register an execution strategy for a specific step type.

        Args:
            step_type: The concrete BaseStep subclass type (e.g., SimpleStep)
            strategy: The ExecutionStrategy implementation for this type
        """
        self._strategies[step_type] = strategy

    def get(self, step_type: type) -> ExecutionStrategy[T] | None:
        """Retrieve execution strategy for a step type.

        Args:
            step_type: The concrete BaseStep subclass type to look up

        Returns:
            Registered ExecutionStrategy or None if not found
        """
        return self._strategies.get(step_type)

    def get_or_raise(self, step_type: type) -> ExecutionStrategy[T]:
        """Retrieve strategy or raise ValueError if not registered.

        Args:
            step_type: The concrete BaseStep subclass type to look up

        Returns:
            Registered ExecutionStrategy

        Raises:
            ValueError: If no strategy is registered for the given type
        """
        strategy = self._strategies.get(step_type)
        if strategy is None:
            raise ValueError(
                f"No execution strategy registered for {step_type.__name__}"
            )
        return strategy


def get_strategy_registry() -> StrategyRegistry[object]:
    """Factory function to create and populate a fully configured registry.

    Note: Returns StrategyRegistry[object] because the registry stores heterogeneous
    strategy types (Simple, Sequence, Loop) that cannot be uniformly parameterized
    with a single T at construction time. Callers must use type: ignore comments
    when assigning to StrategyRegistry[T] fields.

    Returns:
        StrategyRegistry with all standard strategies registered:
        - SimpleStep → SimpleExecutionStrategy
        - StepSequence → SequenceExecutionStrategy
        - LoopSequence → LoopExecutionStrategy
    """
    from opencode_pipelines.core.execution.strategies.loop import LoopExecutionStrategy
    from opencode_pipelines.core.execution.strategies.sequence import (
        SequenceExecutionStrategy,
    )
    from opencode_pipelines.core.execution.strategies.simple import (
        SimpleExecutionStrategy,
    )
    from opencode_pipelines.core.steps import LoopSequence, SimpleStep, StepSequence

    registry: StrategyRegistry[object] = StrategyRegistry()
    registry.register(SimpleStep, SimpleExecutionStrategy())
    registry.register(StepSequence, SequenceExecutionStrategy())
    registry.register(LoopSequence, LoopExecutionStrategy())

    return registry
