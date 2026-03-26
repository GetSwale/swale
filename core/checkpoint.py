"""Checkpoint infrastructure for pipeline state persistence and rehydration."""

from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import json
from pathlib import Path
from typing import Generic, Optional, TypeVar, cast

from opencode_pipelines.core.domain_types import (
    ImplementationStatus,
    PlanStatus,
    ValidationStatus,
)
from opencode_pipelines.core.interfaces import (
    RetryStrategyProtocol,
    StepStateManagerProtocol,
)
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.models.metadata import ResultMetadata
from opencode_pipelines.core.utils.retry_strategies import DefaultRetryStrategy


@dataclass(frozen=False)
class AuditEntry:
    """Concrete implementation of AuditEntryProtocol for audit trail entries.

    Attributes:
        timestamp: ISO-8601 formatted timestamp (auto-generated if not provided)
        event_type: Type of event (e.g., "status_change", "failure", "retry")
        details: Event-specific structured data dict with arbitrary key-value pairs
    """

    timestamp: str = ""
    event_type: str = ""
    details: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.timestamp:
            object.__setattr__(self, "timestamp", datetime.now().isoformat())

    def to_dict(self) -> dict[str, object]:
        """Convert audit entry to dictionary for JSON serialization.

        Returns:
            Dictionary containing all serializable fields with keys:
                - timestamp: ISO-8601 formatted string
                - event_type: Event type identifier
                - details: Event-specific structured data dict
        """
        return {
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "details": self.details,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "AuditEntry":
        """Create AuditEntry from dictionary (JSON deserialization).

        Args:
            data: Dictionary containing serialized audit entry with keys:
                - timestamp: ISO-8601 formatted string
                - event_type: Event type identifier
                - details: Event-specific structured data dict

        Returns:
            AuditEntry instance with all fields populated from the dictionary.
            Falls back to auto-generated values if any field is missing.
        """
        _details = data.get("details")
        _details_dict: dict[str, object] = (
            {} if not isinstance(_details, dict) else _details
        )
        return cls(
            timestamp=str(data.get("timestamp", "")),
            event_type=str(data.get("event_type", "")),
            details=_details_dict,
        )


class StepStatus(Enum):
    """Domain-neutral step status values.

    These are the generic status values used by all pipelines.
    Domains can extend this enum if they need additional statuses,
    or use their own enums that map to these core values.

    Values:
        PENDING: Step has not been attempted yet

        IN_PROGRESS: Step is currently being executed (agent running or gate validating)

        COMPLETE: All checks passed successfully

        FAILED: Check failed but retries remaining (retry_count < max_retries)

        MAX_RETRIES_EXCEEDED: Max retries exceeded — pipeline will stop with exit code 1
    """

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"
    FAILED = "failed"
    MAX_RETRIES_EXCEEDED = "max_retries_exceeded"


@dataclass(frozen=False)
class StepState:
    """Abstract base class for step-level state tracking with retry logic.

    This provides the foundation for domain-specific checkpoint tracking.
    Domains extend this with their own status enums and audit logic.

    Integration Pattern:
        Store instances in StateCheckpoint.dynamic_fields["step_states"] dict
        keyed by step_id for automatic persistence via middleware hooks.

    Attributes:
        step_id: Unique identifier for the step (domain-defined format)
            Example: "_00" for blueprint subtasks, "fix_missing_return_type" for QA fixes

        status: Current state (domain defines valid values via enum or string)
            Core provides generic StepStatus enum, but domains can use their own

        retry_count: Number of retry attempts made (default 0)

        max_retries: Maximum allowed retries before giving up (default 3)

        audit_entries: List of AuditEntry objects for event tracking

        started_at: ISO-8601 timestamp when step execution began (auto-populated)

        completed_at: ISO-8601 timestamp when step completed (any status) (auto-populated)
    """

    step_id: str
    status: object = StepStatus.PENDING
    retry_count: int = 0
    max_retries: int = 3
    audit_entries: list[AuditEntry] = field(default_factory=list)
    started_at: str | None = None
    completed_at: str | None = None

    def __post_init__(self) -> None:
        """Initialize timestamps when status changes to in_progress."""
        from contextlib import suppress

        current_status = self.status
        if isinstance(current_status, str):
            with suppress(ValueError):
                current_status = StepStatus(current_status)

        if current_status == StepStatus.IN_PROGRESS and not self.started_at:
            object.__setattr__(
                self, "started_at", datetime.now(timezone.utc).isoformat()
            )

    def transition_to(self, new_status: object) -> None:
        """Transition to a new status, recording the change in audit trail.

        Args:
            new_status: The new status (StepStatus enum or string value for backward compatibility)
        """
        old_status = self.status

        # Convert string to enum if needed for backward compatibility
        if isinstance(new_status, str):
            try:
                new_status_enum: StepStatus = StepStatus(new_status)
            except ValueError as err:
                raise ValueError(
                    f"Invalid status value: {new_status}. Valid values: {[s.value for s in StepStatus]}"
                ) from err
        else:
            # After checking isinstance(str), the only remaining option is StepStatus
            assert isinstance(new_status, StepStatus)
            new_status_enum = new_status

        if new_status_enum == StepStatus.IN_PROGRESS and not self.started_at:
            object.__setattr__(
                self, "started_at", datetime.now(timezone.utc).isoformat()
            )

        if new_status_enum in (StepStatus.COMPLETE, StepStatus.MAX_RETRIES_EXCEEDED):
            object.__setattr__(
                self, "completed_at", datetime.now(timezone.utc).isoformat()
            )

        object.__setattr__(self, "status", new_status_enum)

        if isinstance(old_status, StepStatus):
            old_status_str = old_status.value
        else:
            old_status_str = str(old_status)

        self.audit_entries.append(
            AuditEntry(
                event_type="status_change",
                details={
                    "old_status": old_status_str,
                    "new_status": new_status_enum.value,
                },
            )
        )

    def record_failure(self, error: str) -> None:
        """Record a failure and increment retry count."""
        self.retry_count += 1

        object.__setattr__(self, "status", StepStatus.FAILED)

        self.audit_entries.append(
            AuditEntry(
                event_type="failure",
                details={
                    "error": error,
                    "retry_count": self.retry_count,
                },
            )
        )

    def mark_complete(self) -> None:
        """Mark the step as complete and record timestamp."""
        self.transition_to(StepStatus.COMPLETE)

    def should_retry(self) -> bool:
        """Determine if another retry attempt should be made.

        Returns:
            True if retry_count < max_retries and status is FAILED, False otherwise
        """
        # Handle both enum and string status for backward compatibility
        current_status = self.status
        if isinstance(current_status, str):
            try:
                current_status = StepStatus(current_status)
            except ValueError:
                return False
        return (
            self.retry_count < self.max_retries and current_status == StepStatus.FAILED
        )

    def to_dict(self) -> dict[str, object]:
        """Convert step state to dictionary for JSON serialization.

        Returns:
            Dictionary containing all serializable fields with keys:
                - step_id: Unique identifier string
                - status: Status value as string (enum.value for JSON compatibility)
                - retry_count: Number of retry attempts
                - max_retries: Maximum allowed retries
                - audit_entries: List of serialized audit entries
                - started_at: ISO timestamp or null
                - completed_at: ISO timestamp or null
        """
        return {
            "step_id": self.step_id,
            "status": self.status.value
            if isinstance(self.status, StepStatus)
            else str(self.status),
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "audit_entries": [
                {
                    "timestamp": entry.timestamp,
                    "event_type": entry.event_type,
                    "details": entry.details,
                }
                for entry in self.audit_entries
            ],
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "StepState":
        """Create StepState from dictionary (JSON deserialization).

        Args:
            data: Dictionary containing serialized step state with keys:
                - step_id: Unique identifier string
                - status: Status value as string
                - retry_count: Number of retry attempts
                - max_retries: Maximum allowed retries
                - audit_entries: List of serialized audit entries
                - started_at: ISO timestamp or null
                - completed_at: ISO timestamp or null

        Returns:
            StepState instance with all fields populated from the dictionary.
            Status is converted to StepStatus enum for type safety.
        """
        # Parse status as enum if it's a valid value, otherwise keep as string (backward compat)
        status_value = data.get("status", "pending")
        try:
            status_enum = StepStatus(status_value)
        except ValueError:
            # Fallback to PENDING for invalid values (backward compatibility)
            status_enum = StepStatus.PENDING

        _audit_entries_raw = data.get("audit_entries", [])
        if isinstance(_audit_entries_raw, list):
            audit_entries = []
            for entry in _audit_entries_raw:
                if isinstance(entry, dict):
                    _entry_details = entry.get("details", {})
                    entry_details: dict[str, object] = (
                        _entry_details if isinstance(_entry_details, dict) else {}
                    )
                    audit_entries.append(
                        AuditEntry(
                            timestamp=str(entry.get("timestamp", "")),
                            event_type=str(entry.get("event_type", "")),
                            details=entry_details,
                        )
                    )
        else:
            audit_entries = []

        _retry_count_raw = data.get("retry_count", 0)
        retry_count = (
            int(_retry_count_raw) if isinstance(_retry_count_raw, (int, float)) else 0
        )
        _max_retries_raw = data.get("max_retries", 3)
        max_retries = (
            int(_max_retries_raw) if isinstance(_max_retries_raw, (int, float)) else 3
        )

        return cls(
            step_id=str(data["step_id"]),
            status=status_enum,
            retry_count=retry_count,
            max_retries=max_retries,
            audit_entries=audit_entries,
            started_at=str(data.get("started_at")) if data.get("started_at") else None,
            completed_at=str(data.get("completed_at"))
            if data.get("completed_at")
            else None,
        )


# Generic type variable for domain-specific StepStateManager implementations
T = TypeVar("T", bound=StepState)

# Type variable for generic context functions - unbound because functions only
# access attributes dynamically via dir()/getattr() and work with any object
# that has *_iteration attributes (not specifically PipelineContext)
CtxVar = TypeVar("CtxVar")


@dataclass(frozen=False)
class StepStateManager(StepStateManagerProtocol, Generic[T]):
    """Generic base class for managing multiple step states with type-safe returns. T defaults to StepState but can be overridden by domain subclasses."""

    """Base implementation of StepStateManagerProtocol for managing multiple step states.

    This provides orchestration logic for tracking sequential steps, including:
    - Creating/retrieving step states by ID
    - Maintaining ordered list of all tracked states
    - Determining which steps need re-execution based on retry state

    Attributes:
        _states: Internal dict mapping step_id to StepState instances
        _order: List preserving insertion order of step_ids for deterministic iteration
        retry_strategy: Strategy for calculating backoff delays (default: DefaultRetryStrategy)
    """

    _states: dict[str, T] = field(default_factory=dict)
    _order: list[str] = field(default_factory=list)
    retry_strategy: RetryStrategyProtocol | None = None

    def __post_init__(self) -> None:
        if self.retry_strategy is None:
            object.__setattr__(self, "retry_strategy", DefaultRetryStrategy())

    def _get_state(self, step_id: str) -> T:
        """Get existing state or raise KeyError."""
        return self._states[step_id]

    def get_or_create(self, step_id: str) -> T:
        """Get existing step state or create new one.

        Args:
            step_id: Unique identifier for the step

        Returns:
            StepState instance (existing or newly created with default values)
        """
        if step_id not in self._states:
            state: T = StepState(step_id=step_id)  # type: ignore[assignment]
            object.__setattr__(self, "_states", {**self._states, step_id: state})
            self._order.append(step_id)

        return self._states[step_id]

    def get_all(self) -> Sequence[T]:
        """Get all tracked step states.

        Returns:
            Read-only sequence of all StepState instances in tracking order (insertion order preserved)
        """
        return [self._states[step_id] for step_id in self._order]

    def should_resume(self, completed_statuses: set[str] | None = None) -> list[str]:
        """Determine which steps need to be re-executed.

        Args:
            completed_statuses: Set of status values considered "complete" (default: {"complete"})

        Returns:
            List of step_ids that should be re-run based on their current state

        Algorithm:
            1. Filter out steps with completed status
            2. If any step has max_retries_exceeded, return empty list (hard stop)
            3. Return all PENDING or FAILED steps where should_retry() is True
        """
        if completed_statuses is None:
            completed_statuses = {"complete"}

        # Convert string statuses to enum for comparison
        def status_matches_enum(status: object) -> bool:
            """Check if status matches any of the completed_statuses strings."""
            if isinstance(status, StepStatus):
                return status.value in completed_statuses
            return str(status) in completed_statuses

        # Check for hard stops (max retries exceeded on any step)
        for state in self._states.values():
            if (
                status_matches_enum(state.status)
                and "max_retries_exceeded" in completed_statuses
            ):
                return []  # Hard stop - no further retries allowed
            if (
                isinstance(state.status, StepStatus)
                and state.status == StepStatus.FAILED
                and state.retry_count >= state.max_retries
            ):
                return []  # Hard stop - no further retries allowed

        # Collect steps that need re-execution
        to_resume: list[str] = []

        for step_id, state in self._states.items():
            # Skip completed steps (but NOT max_retries_exceeded when explicitly included)
            if status_matches_enum(state.status):
                continue

            # Include PENDING or FAILED steps where should_retry() is True
            if isinstance(state.status, StepStatus):
                if (
                    state.status in (StepStatus.PENDING, StepStatus.FAILED)
                    and state.should_retry()
                ):
                    to_resume.append(step_id)
                elif state.status == StepStatus.PENDING:
                    # Pending steps need execution even without retries
                    to_resume.append(step_id)
                elif state.status == StepStatus.IN_PROGRESS:
                    # In-progress steps also need re-execution (e.g., interrupted run)
                    to_resume.append(step_id)
            else:
                # Fallback for string status values (backward compatibility)
                if isinstance(state.status, str) and (
                    (state.status in ("pending", "failed") and state.should_retry())
                    or state.status == "pending"
                    or state.status == "in_progress"
                ):
                    to_resume.append(step_id)

        return to_resume

    def to_dict(self) -> dict[str, object]:
        """Convert manager state to dictionary for JSON serialization.

        Returns:
            Dictionary containing serialized step states and insertion order with keys:
                - step_states: Dict mapping step_id to StepState.to_dict() output
                - _order: List preserving insertion order of step_ids
        """
        return {
            "step_states": {
                step_id: state.to_dict() for step_id, state in self._states.items()
            },
            "_order": list(self._order),
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "StepStateManager[StepState]":
        """Create StepStateManager from dictionary (JSON deserialization).

        Args:
            data: Dictionary containing serialized step manager with keys:
                - step_states: Dict mapping step_id to StepState.to_dict() output
                - _order: List preserving insertion order of step_ids

        Returns:
            StepStateManager instance with all step states restored and order preserved
        """
        manager: StepStateManager[StepState] = StepStateManager()
        # Base class used for deserialization since T is domain-specific

        # Restore step states from dictionary
        _step_states_raw = data.get("step_states", {})
        if isinstance(_step_states_raw, dict):
            for step_id, state_data in _step_states_raw.items():
                if isinstance(state_data, dict):
                    StepStateManager.__setattr__(
                        manager,
                        "_states",
                        {
                            **StepStateManager.__getattribute__(manager, "_states"),
                            step_id: StepState.from_dict(state_data),
                        },
                    )

        # Restore insertion order
        _order_raw = data.get("_order", [])
        if isinstance(_order_raw, list):
            StepStateManager.__setattr__(manager, "_order", list(_order_raw))

        return manager

    def fail_step(
        self, step_id: str, error: str, max_retries: int
    ) -> ExecutionResult[None]:
        """Record a failure with retry support at manager level.

        Args:
            step_id: The step identifier
            error: Error message
            max_retries: Maximum number of retries allowed (0 = no retries)

        Returns:
            ExecutionResult(success=False, error=Error instance, metadata={"attempts": ...})
            if retry is allowed OR if max retries exceeded

        Raises:
            MaxRetriesExceeded: NEVER RAISED - converted to ExecutionResult per Phase 0!
        """
        from opencode_pipelines.core.models.error import Error, ErrorCategory

        state = self._get_state(step_id)

        # Check if retries are allowed (explicit check of max_retries parameter)
        # For new states (not yet FAILED), only check max_retries parameter
        is_new_state = state.status == StepStatus.PENDING or not isinstance(
            state.status, StepStatus
        )

        if max_retries == 0:
            # MAX RETRIES EXCEEDED - return ExecutionResult, DO NOT RAISE EXCEPTION!
            state.status = StepStatus.MAX_RETRIES_EXCEEDED

            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.MAX_RETRIES_EXCEEDED,
                    message=f"Step {step_id} cannot be retried (max_retries={max_retries})",
                    details={
                        "attempts": state.retry_count,
                        "state_status": str(state.status),
                    },
                ),
                metadata=ResultMetadata(_data={"attempts": state.retry_count}),
            )

        # For new states, we allow the first attempt (no prior failures)
        if is_new_state:
            # First failure - record it and allow retry
            state.record_failure(error)

            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message=f"Step {step_id} failed (attempt 1): {error}",
                    details={"attempts": 1},
                ),
                metadata=ResultMetadata(_data={"attempts": 1}),
            )

        # For existing FAILED states, check should_retry()
        if not state.should_retry():
            # MAX RETRIES EXCEEDED - return ExecutionResult, DO NOT RAISE EXCEPTION!
            state.status = StepStatus.MAX_RETRIES_EXCEEDED

            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.MAX_RETRIES_EXCEEDED,
                    message=f"Step {step_id} cannot be retried (max_retries={max_retries})",
                    details={
                        "attempts": state.retry_count,
                        "state_status": str(state.status),
                    },
                ),
                metadata=ResultMetadata(_data={"attempts": state.retry_count}),
            )

        # Retry allowed - record failure and return ExecutionResult for retry logic
        state.record_failure(error)  # Call existing StepState method at line 200

        return ExecutionResult(
            success=False,
            error=Error(
                category=ErrorCategory.STEP_EXECUTION_ERROR,
                message=f"Step {step_id} failed (attempt {state.retry_count}): {error}",
                details={"attempts": state.retry_count},
            ),
            metadata=ResultMetadata(_data={"attempts": state.retry_count}),
        )


@dataclass(frozen=False)
class CheckpointMetadata:
    """Metadata about a checkpoint for debugging and versioning.

    Attributes:
        created_at: ISO format timestamp of when checkpoint was created
        checkpoint_version: Schema version number (for backward compatibility)
        step_slug: Slug of the step that triggered this checkpoint
        pipeline_run_id: Optional run identifier for tracking multiple runs
    """

    created_at: str = ""
    checkpoint_version: int = 1
    step_slug: str | None = None
    pipeline_run_id: str | None = None

    def __post_init__(self) -> None:
        if not self.created_at:
            object.__setattr__(self, "created_at", datetime.now().isoformat())


@dataclass(frozen=False)
class StateCheckpoint:
    """A snapshot of PipelineContext state at a specific point in time.

    This class provides serialization/deserialization capabilities for saving and restoring pipeline execution state. It enables:

    - Resuming pipelines from arbitrary points using start_at
    - Preserving computed values (test_exit_code, plan_status) across runs
    - Debugging by examining checkpoint history
    - Supporting arbitrary custom loop types via dynamic field storage

    Design Principles:
    - Exclude non-serializable objects (runner, Path objects converted to strings)
    - Preserve all executable state for rehydration
    - Include metadata for debugging and versioning
    - Generic loop tracking: no hardcoded strategic/tactical fields
    - Dynamic field storage: arbitrary {slug}_iteration values stored in dict

    Loop Tracking Pattern:
    ----------------------
    All loop iteration counters are now generic and dynamically named.
    For a loop with slug "my-custom-action", the checkpoint stores:
      dynamic_fields["my_custom_action_iteration"] = 3

    Multiple Independent Loops:
    ---------------------------
    Each unique loop slug maintains its own independent counter in dynamic_fields.
    This preserves the original design intent where strategic and tactical loops
    were tracked separately - they represent different conceptual levels that may
    have different iteration counts at any given time.

    Example (QA Pipeline):
      - strategic_iteration: 2 iterations (outer planning cycle)
      - tactical_iteration: 5 iterations (inner implement-fix-test cycles)

    With generic slugs, this becomes:
      dynamic_fields = {
        "strategic_iteration": 2,
        "tactical_iteration": 5
      }

    Loop Limits Configuration:
    --------------------------
    Strategic and tactical loop MAX limits are configured via CLI parameters
    (--strategic-max-loops, --tactical-max-loops) that flow through the
    orchestration chain. These values are NOT stored in checkpoints because they
    are configuration, not runtime state.

    This enables future pipelines to define their own loop types without schema changes. A snapshot of PipelineContext state at a specific point in time."""

    # Core context fields that should be persisted (Path objects converted to strings)
    php_file: str = ""  # Convert Path to string
    rel_path: str = ""
    rel_noext: str = ""
    plan: str = ""  # Convert Path to string
    run_dir: str = ""  # Convert Path to string

    # Loop counters and state (generic, supports arbitrary loop types)
    total_loops: int = 0

    # Computed values from step execution
    test_exit_code: int | None = None
    plan_status: PlanStatus = PlanStatus.DRAFT
    implementation_status: ImplementationStatus = ImplementationStatus.NOT_STARTED
    validation_status: ValidationStatus = ValidationStatus.NOT_STARTED

    # Configuration (CLI-configurable overrides, not stored in checkpoint)
    start_at: str | int | None = None
    force: bool = False

    # Dynamic fields storage for arbitrary loop slugs and iteration counters
    dynamic_fields: "dict[str, object]" = field(default_factory=dict)

    # Optional fields that may be None (converted from Path to string if needed)
    data_root: str | None = None
    analysis_file: str | None = None
    ignored_paths: list[str] = field(default_factory=list)

    # Metadata for debugging and versioning
    metadata: CheckpointMetadata = field(default_factory=CheckpointMetadata)

    def to_dict(self) -> dict[str, object]:
        """Convert checkpoint to dictionary for JSON serialization.

        This converts all context fields to serializable format, converting Path objects to strings and excluding non-serializable attributes like the runner object. Loop limits (max_*_loops) are intentionally excluded as they're CLI configuration parameters that flow through orchestration chain on each run."""
        return {
            "metadata": asdict(self.metadata),
            "context": {
                "php_file": self.php_file,
                "rel_path": self.rel_path,
                "rel_noext": self.rel_noext,
                "plan": self.plan,
                "run_dir": self.run_dir,
                "total_loops": self.total_loops,
                "dynamic_fields": self.dynamic_fields,  # Stores all {slug}_iteration values
                "test_exit_code": self.test_exit_code,
                "plan_status": self.plan_status,
                "implementation_status": self.implementation_status,
                "validation_status": self.validation_status,
                # Note: max_loops is NOT serialized - it's a CLI config parameter
                "start_at": self.start_at,
                "force": self.force,
                "data_root": self.data_root,
                "analysis_file": self.analysis_file,
                "ignored_paths": self.ignored_paths,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "StateCheckpoint":
        """Create checkpoint from dictionary (JSON deserialization).

        This handles both nested format with metadata/context keys and flat format for backward compatibility."""
        # Cast to allow dictionary operations on deserialized JSON data
        ctx_data = cast(
            "dict[str, object]", data.get("context", data)
        )  # Handle both formats

        if isinstance(ctx_data.get("metadata"), dict):
            metadata_data = ctx_data["metadata"]
        else:
            metadata_data = {}

        total_loops_raw = ctx_data.get("total_loops")
        test_exit_code_raw = ctx_data.get("test_exit_code")

        return cls(
            php_file=str(ctx_data.get("php_file", "")),
            rel_path=str(ctx_data.get("rel_path", "")),
            rel_noext=str(ctx_data.get("rel_noext", "")),
            plan=str(ctx_data.get("plan", "")),
            run_dir=str(ctx_data.get("run_dir", "")),
            total_loops=int(total_loops_raw) if isinstance(total_loops_raw, int) else 0,
            dynamic_fields=cast(
                "dict[str, object]", ctx_data.get("dynamic_fields", {})
            ),
            test_exit_code=int(test_exit_code_raw)
            if isinstance(test_exit_code_raw, int)
            else None,
            plan_status=PlanStatus(ctx_data.get("plan_status", PlanStatus.DRAFT)),
            implementation_status=ImplementationStatus(
                ctx_data.get("implementation_status", ImplementationStatus.NOT_STARTED)
            ),
            validation_status=ValidationStatus(
                ctx_data.get("validation_status", ValidationStatus.NOT_STARTED)
            ),
            # Note: max_loops is NOT loaded from checkpoint - it's a CLI config parameter
            start_at=cast("str | int | None", ctx_data.get("start_at")),
            force=bool(ctx_data.get("force", False)),
            data_root=str(ctx_data.get("data_root"))
            if ctx_data.get("data_root")
            else None,
            analysis_file=str(ctx_data.get("analysis_file"))
            if ctx_data.get("analysis_file")
            else None,
            ignored_paths=cast("list[str]", ctx_data.get("ignored_paths", [])),
            metadata=(
                CheckpointMetadata(**metadata_data)
                if isinstance(metadata_data, dict)
                else CheckpointMetadata()
            ),
        )

    def save(self, run_dir: Path) -> Path:
        """Save checkpoint to JSON file in run directory.

        This method automatically extracts loop counters from dynamic_fields and stores them for rehydration. The dynamic_fields dict preserves all per-loop iteration counts independently."""
        if isinstance(run_dir, str):
            run_dir = Path(run_dir)

        run_dir.mkdir(parents=True, exist_ok=True)

        # Generate unique filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        checkpoint_file = run_dir / f"checkpoint_{timestamp}.json"

        json_data = json.dumps(self.to_dict(), indent=2, default=str)
        checkpoint_file.write_text(json_data, encoding="utf-8")

        # Also maintain a "latest" symlink for easy access
        latest_link = run_dir / "checkpoint_latest.json"
        try:
            if latest_link.is_symlink() or latest_link.exists():
                latest_link.unlink(missing_ok=True)
            latest_link.symlink_to(checkpoint_file.name)
        except OSError:
            # Silently fail symlink creation if it's not supported (e.g., Windows without dev mode, permission denied)
            pass

        return checkpoint_file

    @classmethod
    def load_latest(cls, run_dir: Path) -> Optional["StateCheckpoint"]:
        """Load the most recent checkpoint from run directory.

        This method tries to use a symlink first (checkpoint_latest.json), then falls back to finding the latest file by timestamp in filename."""
        if isinstance(run_dir, str):
            run_dir = Path(run_dir)

        # Ensure run_dir exists
        if not run_dir.exists():
            return None

        # Try to load via "latest" symlink
        latest_link = run_dir / "checkpoint_latest.json"

        try:
            if latest_link.is_symlink():
                target_path = latest_link.resolve()
                if target_path.exists():
                    return cls.load(target_path)
            elif latest_link.exists():
                # Regular file (e.g., if symlinks aren't supported)
                return cls.load(latest_link)
        except (OSError, ValueError):
            pass  # Symlink broken, fall through

        # Fallback: find most recent checkpoint by filename timestamp
        if run_dir.exists():
            checkpoints = list(run_dir.glob("checkpoint_*.json"))
            if checkpoints:
                # Filter out the 'latest' one if it's there but we failed above
                checkpoints = [
                    c for c in checkpoints if c.name != "checkpoint_latest.json"
                ]
                if checkpoints:
                    latest = sorted(checkpoints)[-1]
                    return cls.load(latest)

        return None

    @classmethod
    def load(cls, path: Path) -> "StateCheckpoint":
        """Load checkpoint from specific file.

        Args:
            path: Absolute or relative path to JSON checkpoint file

        Returns:
            StateCheckpoint instance with all fields populated

        Raises:
            FileNotFoundError: If checkpoint file doesn't exist"""
        if isinstance(path, str):
            path = Path(path)

        # Use EAFY pattern (try-except) instead of LBYL (if exists) to prevent TOCTOU race conditions
        try:
            json_data = path.read_text(encoding="utf-8")
            data = json.loads(json_data)
            return cls.from_dict(data)
        except FileNotFoundError as e:
            raise FileNotFoundError(f"Checkpoint not found at {path}") from e

    def __repr__(self) -> str:
        """Human-readable representation for debugging."""
        loop_info = (
            ", ".join(f"{k}={v}" for k, v in self.dynamic_fields.items())
            if self.dynamic_fields
            else "no loops"
        )
        return (
            f"StateCheckpoint(step={self.metadata.step_slug}, total_loops={self.total_loops}, "
            f"test_exit_code={self.test_exit_code}, dynamic_fields={{ {loop_info} }})"
        )


def should_create_checkpoint(step_slug: str) -> bool:
    """Determine if a checkpoint should be created after this step.

    This allows selective checkpointing for performance optimization - only save state after meaningful steps that change execution behavior."""
    key_steps = {"run_tests", "validate", "evaluate", "plan"}

    return step_slug in key_steps


def extract_loop_counters_from_context(ctx: CtxVar) -> dict[str, int]:
    """Extract all loop iteration counters from a PipelineContext.

    This utility function identifies and extracts dynamically created loop counter attributes (pattern: *_iteration suffix). Used during checkpoint creation to capture per-loop state."""
    loop_counters = {}

    for attr_name in dir(ctx):
        if attr_name.startswith("_") or attr_name in ("total_loops", "test_exit_code"):
            continue

        # Match pattern {slug}_iteration where slug is any identifier
        if attr_name.endswith("_iteration"):
            try:
                value = getattr(ctx, attr_name)
                if isinstance(value, int):
                    loop_counters[attr_name] = value
            except (AttributeError, TypeError):
                pass

    return loop_counters


def apply_loop_counters_to_context(ctx: CtxVar, counters: dict[str, int]) -> None:
    """Apply loop iteration counters to a PipelineContext.

    This is the inverse of extract_loop_counters_from_context - used during rehydration to restore loop state from checkpoint."""
    for attr_name, value in counters.items():
        object.__setattr__(ctx, attr_name, value)


def filter_non_serializable(
    obj: object,
) -> dict[str, object] | list[object] | str | int | float | bool | None:
    """Recursively convert non-serializable objects to JSON-compatible format.

    This handles Path objects by converting them to strings and recursively processes nested structures."""
    if isinstance(obj, (Path,)):
        return str(obj)

    if hasattr(obj, "__dict__"):
        return {k: filter_non_serializable(v) for k, v in obj.__dict__.items()}

    if isinstance(obj, list):
        return [filter_non_serializable(item) for item in obj]
    if isinstance(obj, dict):
        return {k: filter_non_serializable(v) for k, v in obj.items()}
    return obj  # type: ignore[return-value]  # SUPPRESS: obj is object type from function parameter — mandatory for handling arbitrary objects
