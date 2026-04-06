"""Core protocols and interfaces for pipeline type safety."""

from opencode_pipelines.core.interfaces.loop import LoopStrategyProtocol
from opencode_pipelines.core.interfaces.runner import (
    AuditEntryProtocol,
    CommandArgs,
    CommandRunnerProtocol,
    GatingManagerProtocol,
    GenericStepStateManagerProtocol,
    RetryStrategyProtocol,
    StepStateManagerProtocol,
)
from opencode_pipelines.core.interfaces.serialization import DictConvertibleProtocol
from opencode_pipelines.core.interfaces.step import (
    StepExecutionProtocol,
    StepStateProtocol,
)
from opencode_pipelines.core.steps.base import BaseStep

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
