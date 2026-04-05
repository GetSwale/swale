"""Execution strategy interface and registry for step execution."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.executor import PipelineExecutor
    from opencode_pipelines.core.steps.base import BaseStep


class ExecutionStrategy(ABC):
    """Abstract base class for step execution strategies.

    Strategies encapsulate the execution logic for different step types,
    following the Strategy Pattern to decouple execution behavior from
    the executor dispatcher.

    Each strategy handles a specific BaseStep subclass:
    - SimpleExecutionStrategy: Handles FnStep (leaf nodes)
    - SequenceExecutionStrategy: Handles StepSequence (composite nodes)
    - LoopExecutionStrategy: Handles LoopSequence (iterative structures)

    Strategies use mixed delegation pattern:
    - Leaf strategies call step._execute() directly
    - Composite strategies delegate nested steps via visitor._visit()
    """

    @abstractmethod
    def execute(
        self,
        step: BaseStep[object],
        context: PipelineContext[object],
        executor: PipelineExecutor,
    ) -> PipelineContext[object]:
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


class StrategyRegistry:
    """Registry for mapping step types to their execution strategies.

    Provides type-safe dispatch of steps to appropriate execution strategies.
    Thread-safe registration and lookup operations.

    Note: Uses type-erased signatures to support heterogeneous strategy storage
    (Simple, Sequence, Loop strategies).

    Example:
        registry = StrategyRegistry()
        registry.register(FnStep, SimpleExecutionStrategy())
        strategy = registry.get(type(some_step))
    """

    def __init__(self) -> None:
        """Initialize empty strategy registry."""
        self._strategies: dict[type, ExecutionStrategy] = {}

    def register(self, step_type: type, strategy: ExecutionStrategy) -> None:
        """Register an execution strategy for a specific step type.

        Args:
            step_type: The concrete BaseStep subclass type (e.g., FnStep)
            strategy: The ExecutionStrategy implementation for this type
        """
        self._strategies[step_type] = strategy

    def get(self, step_type: type) -> ExecutionStrategy | None:
        """Retrieve execution strategy for a step type.

        Args:
            step_type: The concrete BaseStep subclass type to look up

        Returns:
            Registered ExecutionStrategy or None if not found
        """
        return self._strategies.get(step_type)

    def get_or_raise(self, step_type: type) -> ExecutionStrategy:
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


def get_strategy_registry() -> StrategyRegistry:
    """Factory function to create and populate a fully configured registry.

    Returns:
        StrategyRegistry with all standard strategies registered:
        - FnStep → SimpleExecutionStrategy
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
    from opencode_pipelines.core.steps import FnStep, LoopSequence, StepSequence

    registry = StrategyRegistry()
    registry.register(FnStep, SimpleExecutionStrategy())
    registry.register(StepSequence, SequenceExecutionStrategy())
    registry.register(LoopSequence, LoopExecutionStrategy())

    return registry
