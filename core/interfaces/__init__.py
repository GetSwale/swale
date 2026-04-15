"""Core protocols and interfaces for pipeline type safety."""

from swale.core.interfaces.loop import LoopStrategyProtocol
from swale.core.interfaces.runner import (
    AuditEntryProtocol,
    CommandArgs,
    CommandRunnerProtocol,
    GatingManagerProtocol,
    GenericStepStateManagerProtocol,
    RetryStrategyProtocol,
    StepStateManagerProtocol,
)
from swale.core.interfaces.serialization import DictConvertibleProtocol
from swale.core.interfaces.step import (
    StepExecutionProtocol,
    StepStateProtocol,
)
from swale.core.steps.base import BaseStep

__all__ = [
    "AuditEntryProtocol",
    "BaseStep",  # For backward compatibility
    "CommandArgs",
    "CommandRunnerProtocol",
    "DictConvertibleProtocol",
    "GatingManagerProtocol",
    "GenericStepStateManagerProtocol",
    "LoopStrategyProtocol",
    "RetryStrategyProtocol",
    "StepExecutionProtocol",
    "StepStateManagerProtocol",
    "StepStateProtocol",
]
