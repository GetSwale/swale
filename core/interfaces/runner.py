"""Command runner protocol for pipeline execution abstraction."""

from collections.abc import Sequence
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Protocol,
    TypedDict,
    TypeVar,
    runtime_checkable,
)

if TYPE_CHECKING:
    from opencode_pipelines.core.interfaces.step import StepStateProtocol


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


@runtime_checkable
class RetryStrategyProtocol(Protocol):
    """Protocol for configurable retry backoff logic.

    Injected into StepStateManager and other components to enable:
    - Configurable retry behavior without code changes
    - Testing with mock strategies (e.g., FixedBackoffStrategy)
    - Domain-specific backoff formulas per pipeline requirements

    Methods:
        calculate_backoff(retry_count): Calculate delay based on attempt number
        should_retry(attempt, max_retries): Determine if another attempt is allowed
    """

    def calculate_backoff(self, retry_count: int) -> int: ...

    def should_retry(self, attempt: int, max_retries: int) -> bool: ...


@runtime_checkable
class AuditEntryProtocol(Protocol):
    """Protocol for audit trail entries.

    Enables domains to define their own audit entry structures
    while following a consistent pattern for event tracking.

    Attributes:
        timestamp: ISO-8601 timestamp of event
        event_type: Type of event (e.g., "status_change", "failure", "retry")
        details: Event-specific structured data dict
    """

    timestamp: str
    event_type: str
    details: dict[str, object]


@runtime_checkable
class StepStateManagerProtocol(Protocol):
    """Protocol for managing multiple step states.

    Enables domains to implement their own step management logic
    while following a consistent interface pattern.

    Methods:
        get_or_create(step_id): Get existing step state or create new one
        get_all(): Get all tracked step states (read-only sequence)
        should_resume(completed_statuses): Determine which steps need re-execution
    """

    def get_or_create(self, step_id: str) -> "StepStateProtocol": ...

    def get_all(self) -> Sequence["StepStateProtocol"]: ...

    def should_resume(
        self, completed_statuses: set[str] | None = None
    ) -> list[str]: ...


T = TypeVar("T", covariant=True)


@runtime_checkable
class GenericStepStateManagerProtocol(Protocol[T]):
    """Generic protocol for managing multiple step states with type-safe return types.

    This is a domain-specific extension that allows subclasses to specify their exact
    StepState subclass, enabling proper covariant return types without type ignore comments.

    Usage in domain implementations:
        class BlueprintStepStateManager(GenericStepStateManagerProtocol[BlueprintStepState]):
            def get_all(self) -> Sequence[BlueprintStepState]: ...
    """

    def get_or_create(self, step_id: str) -> T: ...

    def get_all(self) -> Sequence[T]: ...

    def should_resume(
        self, completed_statuses: set[str] | None = None
    ) -> list[str]: ...


__all__ = [
    "AuditEntryProtocol",
    "CommandArgs",
    "CommandRunnerProtocol",
    "GatingManagerProtocol",
    "GenericStepStateManagerProtocol",
    "RetryStrategyProtocol",
    "StepStateManagerProtocol",
]
