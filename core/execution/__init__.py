"""Execution module - Strategy Pattern implementation for step execution."""

from swale.core.execution.base import (
    ExecutionStrategy,
    StrategyRegistry,
    get_strategy_registry,
)
from swale.core.execution.gating import (
    GatingManager,
    GatingState,
    StepExecutionToken,
)
from swale.core.execution.strategies.loop import LoopExecutionStrategy
from swale.core.execution.strategies.sequence import (
    SequenceExecutionStrategy,
)
from swale.core.execution.strategies.simple import SimpleExecutionStrategy

__all__ = [
    "ExecutionStrategy",
    "GatingManager",
    "GatingState",
    "LoopExecutionStrategy",
    "SequenceExecutionStrategy",
    "SimpleExecutionStrategy",
    "StepExecutionToken",
    "StrategyRegistry",
    "get_strategy_registry",
]
