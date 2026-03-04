"""Core protocols for pipeline type safety."""

from typing import Protocol, runtime_checkable, Optional, Any
from pathlib import Path


@runtime_checkable
class CommandRunnerProtocol(Protocol):
    """Protocol for command execution abstraction.

    Defines the interface that any command runner must implement.
    Used for structural typing and mock-friendly testing.
    """

    @property
    def project_root(self) -> Path: ...

    def run(self, cmd: list[str], **kwargs: Any) -> int: ...
    def run_captured(self, cmd: list[str], **kwargs: Any) -> tuple[int, str]: ...
    def run_oc(self, agent: str, prompt: str) -> int: ...
    def run_ddev(self, cmd: list[str], **kwargs: Any) -> tuple[int, str]: ...


@runtime_checkable
class GatingManagerProtocol(Protocol):
    """Protocol for gating state management.

    Defines the interface for controlling step execution based on
    start_at conditions and gating state.
    """

    @property
    def is_locked(self) -> bool: ...

    @property
    def is_unlocked(self) -> bool: ...

    def should_skip_step(self, step_slug: str) -> bool: ...

    def unlock_if_match(
        self,
        step_slug: str,
        unique_token: Optional[str] = None
    ) -> bool: ...

    @property
    def target(self) -> Optional[str | int]: ...

    def get_max_loops(self, step_slug: str) -> int: ...
