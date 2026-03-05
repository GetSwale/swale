"""Core protocols for pipeline type safety."""

from pathlib import Path
from typing import Protocol, TypedDict, runtime_checkable


class CommandArgs(TypedDict, total=False):
    """Optional command arguments."""

    timeout: int
    env: dict[str, str]


@runtime_checkable
class CommandRunnerProtocol(Protocol):
    """Protocol for command execution abstraction.

    Defines the interface that any command runner must implement.
    Used for structural typing and mock-friendly testing.
    """

    @property
    def project_root(self) -> Path: ...

    @property
    def oc_run_path(self) -> Path: ...

    def run(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> int: ...

    def run_captured(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> tuple[int, str]: ...

    def run_oc(
        self,
        agent: str,
        prompt: str,
        pipeline_name: str | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> int: ...

    def run_ddev(
        self,
        cmd: list[str],
        log_file: Path | None = None,
        cwd: Path | str | None = None,
        env: dict[str, str] | None = None,
        capture_output: bool = False,
        text: bool = False,
        timeout: int | None = None,
    ) -> tuple[int, str]: ...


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

    def should_skip_index(self, index: int, total_steps: int) -> bool: ...

    def _resolve_negative_index(self, index: int, total_steps: int) -> int: ...

    def unlock_if_match(
        self, step_slug: str, unique_token: str | None = None
    ) -> bool: ...

    def unlock_if_match_with_index(
        self, slug: str, unique_id: str | None, current_index: int, total_steps: int
    ) -> bool: ...

    def get_max_loops(self, step_slug: str) -> int: ...

    def reset(self) -> None: ...

    def get_status(self) -> dict[str, object]: ...
