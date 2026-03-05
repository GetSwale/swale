"""Execution module - Strategy Pattern implementation for step execution."""

from opencode_pipelines.core.execution.base import (
    ExecutionStrategy,
    StrategyRegistry,
    get_strategy_registry,
)
from opencode_pipelines.core.execution.strategies.loop import LoopExecutionStrategy
from opencode_pipelines.core.execution.strategies.sequence import (
    SequenceExecutionStrategy,
)
from opencode_pipelines.core.execution.strategies.simple import SimpleExecutionStrategy

__all__ = [
    "ExecutionStrategy",
    "LoopExecutionStrategy",
    "SequenceExecutionStrategy",
    "SimpleExecutionStrategy",
    "StrategyRegistry",
    "get_strategy_registry",
]
