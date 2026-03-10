"""Core protocols for pipeline type safety."""

from enum import Enum
from pathlib import Path
from typing import Any, Generic, Protocol, Sequence, TypeVar, TypedDict, runtime_checkable

# Generic type variable for domain-specific step state subclasses in protocols
from typing import TypeVar, ParamSpec

# Covariant type variable for domain-specific step state subclasses
t_co = TypeVar("t_co", bound="StepStateProtocol", covariant=True)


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
class StepStateProtocol(Protocol):
    """Protocol for step-level state tracking with retry logic.

    This enables:
    - Testing via MagicMock implementing the protocol
    - Type checking without coupling to concrete implementations
    - Swappable domain-specific state classes

    Attributes:
        step_id: Unique identifier for the step (domain-defined format)
            Example: "_00", "_01" for blueprint subtasks, or "fix_missing_return_type" for QA fixes

        status: Current state of the step (domain defines valid values via enum or string)
            Core provides generic StepStatus enum, but domains can use their own

        retry_count: Number of retry attempts made (default 0)

        max_retries: Maximum allowed retries before giving up (default 3)
    """

    step_id: str
    status: object
    retry_count: int
    max_retries: int

    def transition_to(self, new_status: object) -> None: ...

    def record_failure(self, error: str) -> None: ...

    def mark_complete(self) -> None: ...

    def should_retry(self) -> bool: ...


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

    def get_or_create(self, step_id: str) -> StepStateProtocol: ...

    def get_all(self) -> Sequence[StepStateProtocol]: ...

    def should_resume(
        self, completed_statuses: set[str] | None = None
    ) -> list[str]: ...


@runtime_checkable
class GenericStepStateManagerProtocol(Protocol[t_co]):
    """Generic protocol for managing multiple step states with type-safe return types.

    This is a domain-specific extension that allows subclasses to specify their exact
    StepState subclass, enabling proper covariant return types without type ignore comments.
    
    Usage in domain implementations:
        class BlueprintStepStateManager(GenericStepStateManagerProtocol[BlueprintStepState]):
            def get_all(self) -> Sequence[BlueprintStepState]: ...
    """

    def get_or_create(self, step_id: str) -> t_co: ...

    def get_all(self) -> Sequence[t_co]: ...

    def should_resume(
        self, completed_statuses: set[str] | None = None
    ) -> list[str]: ...
