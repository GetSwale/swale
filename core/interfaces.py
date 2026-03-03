"""Core protocols for pipeline type safety."""

from typing import Protocol, runtime_checkable
from pathlib import Path


@runtime_checkable
class CommandRunnerProtocol(Protocol):
    """Protocol for command execution abstraction.

    Defines the interface that any command runner must implement.
    Used for structural typing and mock-friendly testing.
    """

    def run(self, cmd: list[str], **kwargs) -> int: ...
    def run_captured(self, cmd: list[str], **kwargs) -> tuple[int, str]: ...
    def run_oc(self, agent: str, prompt: str) -> int: ...


@runtime_checkable
class GatingManagerProtocol(Protocol):
    """Protocol for gating state management.

    Defines the interface for controlling step execution based on
    start_at conditions and gating state.
    """

    target: str | int | None

    @property
    def is_locked(self) -> bool: ...
    @property
    def is_unlocked(self) -> bool: ...

    def should_skip_step(self, step_slug: str) -> bool: ...
    def unlock_if_match(
        self, 
        step_slug: str, 
        unique_token: str | None = None
    ) -> bool: ...


@runtime_checkable
class PlanManagerProtocol(Protocol):
    """Protocol for plan file operations.

    Defines the interface for reading/writing pipeline state
    from plan files.
    """

    def read_state(self) -> object: ...
    def write_state(self, state: object) -> None: ...
    def append_activity(self, activity: str) -> None: ...