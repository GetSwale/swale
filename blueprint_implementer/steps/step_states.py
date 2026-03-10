"""Domain-specific types for blueprint subtask state management."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from opencode_pipelines.core.checkpoint import (
    AuditEntry,
    StepState,
    StepStateManager,
)
from opencode_pipelines.core.interfaces import RetryStrategyProtocol
from opencode_pipelines.core.utils.retry_strategies import DefaultRetryStrategy


class SubtaskCompletionStatus(Enum):
    """Blueprint subtask completion status values.

    These map directly to core StepStatus enum values, allowing domains
    to use their own enums while maintaining compatibility with core logic.

    Values:
        PENDING: Subtask has not been attempted yet

        IN_PROGRESS: Subtask is currently being executed (agent running or gate validating)

        COMPLETE: All gates passed successfully

        FAILED: Gate failed but retries remaining (retry_count < max_retries)

        MAX_RETRIES_EXCEEDED: Max retries exceeded — pipeline will stop with exit code 1

    Note: These values match core StepStatus enum, so domains can use either.
          This enum is provided for domain clarity and explicit documentation.
    """

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"
    FAILED = "failed"
    MAX_RETRIES_EXCEEDED = "max_retries_exceeded"


@dataclass(frozen=False)
class BlueprintStepState(StepState):
    """Domain-specific step state for blueprint subtasks.

    Extends core StepState base class with domain-specific:
    - Status enum (SubtaskCompletionStatus)
    - Prefix-based step_id format (_00, _01, etc.)
    - Domain-specific audit entry types

    Integration Pattern:
        Store instances in StateCheckpoint.dynamic_fields["step_states"] dict
        keyed by subtask prefix for automatic persistence via middleware hooks.

        Example:
            dynamic_fields = {
                "step_states": {
                    "_00": BlueprintStepState(step_id="_00"),
                    "_01": BlueprintStepState(step_id="_01"),
                }
            }
    """

    status: SubtaskCompletionStatus | None = None  # type: ignore[assignment]
    retry_strategy: RetryStrategyProtocol | None = None

    def __post_init__(self) -> None:
        """Initialize retry strategy and default status if not provided."""
        if self.status is None:
            object.__setattr__(self, "status", SubtaskCompletionStatus.PENDING)
        if self.retry_strategy is None:
            object.__setattr__(self, "retry_strategy", DefaultRetryStrategy())

    def transition_to(self, new_status: str | SubtaskCompletionStatus) -> None:
        """Transition to a new status with domain-specific audit logging.

        Args:
            new_status: The new completion status (SubtaskCompletionStatus enum or string value)

        Side Effects:
            - Updates self.status to new_status
            - Records timestamp if transitioning to "in_progress" or "complete"
            - Appends AuditEntry for the transition with domain-specific details

        Example:
            state = BlueprintStepState(step_id="_00")
            state.transition_to(SubtaskCompletionStatus.IN_PROGRESS)
            # Records audit entry with subtask context
        """
        if isinstance(new_status, SubtaskCompletionStatus):
            new_status_value = new_status.value
        else:
            new_status_value = new_status

        old_status = self.status

        super().transition_to(new_status_value)

        object.__setattr__(self, "status", SubtaskCompletionStatus(new_status_value))

        self.audit_entries.append(
            AuditEntry(
                event_type="subtask_transition",
                details={
                    "old_status": old_status.value
                    if isinstance(old_status, SubtaskCompletionStatus)
                    else str(old_status),
                    "new_status": new_status_value,
                    "step_id": self.step_id,
                },
            )
        )

    def record_gate_failure(self, gate_name: str, error: str) -> None:
        """Record a specific gate failure with domain context.

        Args:
            gate_name: Name of the failed gate (e.g., "verify_tests_pass")
            error: Error message describing the failure

        Side Effects:
            - Increments self.retry_count
            - Records AuditEntry with gate-specific details
            - Updates status to FAILED if not already in failed state

        Example:
            state = BlueprintStepState(step_id="_00")
            state.record_gate_failure("verify_tests_pass", "pytest exit code 2")
            # retry_count = 1, audit entry recorded with gate context
        """
        self.retry_count += 1

        object.__setattr__(self, "status", SubtaskCompletionStatus.FAILED)

        self.audit_entries.append(
            AuditEntry(
                event_type="gate_failure",
                details={
                    "gate_name": gate_name,
                    "error": error,
                    "retry_count": self.retry_count,
                },
            )
        )

    def record_gate_passed(self, gate_name: str) -> None:
        """Record a specific gate passing with domain context.

        Args:
            gate_name: Name of the passed gate (e.g., "verify_tests_pass")

        Side Effects:
            - Appends AuditEntry with gate success details

        Example:
            state = BlueprintStepState(step_id="_01")
            state.record_gate_passed("verify_tests_pass")
            # Audit entry recorded for gate success
        """
        self.audit_entries.append(
            AuditEntry(
                event_type="gate_passed",
                details={
                    "gate_name": gate_name,
                    "step_id": self.step_id,
                },
            )
        )

    def to_dict(self) -> dict[str, object]:
        """Convert blueprint step state to dictionary for JSON serialization.

        Returns:
            Dictionary containing all serializable fields including domain-specific data

        Example:
            {
                "step_id": "_00",
                "status": "complete",
                "retry_count": 1,
                "max_retries": 3,
                "audit_entries": [...],
                "started_at": "2026-03-07T10:05:00Z",
                "completed_at": "2026-03-07T10:20:00Z"
            }
        """
        parent_dict = super().to_dict()

        return {
            **parent_dict,
            "status": self.status.value
            if isinstance(self.status, SubtaskCompletionStatus)
            else self.status,
            "retry_strategy_type": type(self.retry_strategy).__name__
            if self.retry_strategy
            else None,
        }


class BlueprintStepStateManager(StepStateManager):
    """Manager for tracking multiple blueprint subtask states.

    Extends core StepStateManager base class with:
    - Target directory integration for file-based operations
    - Subtask prefix-based step_id format (_00, _01, etc.)
    - Domain-specific resume logic

    Integration Pattern:
        Store manager instance in StateCheckpoint.dynamic_fields["step_manager"]
        keyed by domain-specific identifier (e.g., "blueprint_subtasks").

        Example:
            dynamic_fields = {
                "step_manager": BlueprintStepStateManager(
                    target_dir=Path("/workspace/project"),
                    retry_strategy=DefaultRetryStrategy()
                )
            }
    """

    def __init__(
        self,
        target_dir: Path,
        retry_strategy: RetryStrategyProtocol | None = None,
    ) -> None:
        """Initialize blueprint step state manager with domain-specific configuration.

        Args:
            target_dir: Directory where blueprint subtask files live
                Example: "/workspace/project" containing ST-*/blueprint.md files

            retry_strategy: Optional strategy for calculating backoff delays
                If not provided, uses DefaultRetryStrategy()
        """
        super().__init__(retry_strategy=retry_strategy)
        self.target_dir = target_dir

    def get_or_create(  # type: ignore[override]
        self, step_id: str, retry_strategy: RetryStrategyProtocol | None = None
    ) -> BlueprintStepState:
        """Get existing subtask state or create new one.

        Args:
            step_id: Subtask prefix (e.g., "_00", "_01"). Matches blueprint filename pattern.
                Example: "03-loop-strategy-retry-queue.subtask_00.retry_queue_core_data_structures.md"
                         → step_id = "_00"

            retry_strategy: Optional strategy for this specific state. If not provided,
                uses the manager's retry_strategy. This allows per-state customization
                while maintaining inheritance from manager by default.

        Returns:
            BlueprintStepState instance (existing or newly created with default values)

        Example:
            manager = BlueprintStepStateManager(target_dir=Path("/workspace/project"))
            state = manager.get_or_create("_00")
            # Creates new state for subtask _00, inherits manager's retry_strategy
            
            from opencode_pipelines.core.utils.retry_strategies import FixedBackoffStrategy
            state2 = manager.get_or_create("_01", retry_strategy=FixedBackoffStrategy())
            # State _01 uses FixedBackoffStrategy instead of manager's strategy
        """
        if step_id not in self._states:
            effective_strategy = (
                retry_strategy
                if retry_strategy is not None
                else self.retry_strategy
            )
            
            object.__setattr__(
                self,
                "_states",
                {
                    **self._states,
                    step_id: BlueprintStepState(
                        step_id=step_id, retry_strategy=effective_strategy
                    ),
                },
            )

        return self._states[step_id]  # type: ignore[return-value]

    def should_resume(self, completed_statuses: set[str] | None = None) -> list[str]:
        """Determine which subtask prefixes need to be re-executed.

        Args:
            completed_statuses: Set of status values considered "complete" (default: {"complete"})

        Returns:
            List of prefix strings that should be re-run based on their current state

        Algorithm:
            1. Filter out completed subtasks (status == COMPLETE)
            2. If any subtask has max_retries_exceeded, return empty list (hard stop)
            3. Return all PENDING or FAILED prefixes where should_retry() is True

        Example Scenarios:

                Scenario A: Fresh start (no checkpoint)
                    manager._states = {}
                    Result: [] (nothing to resume, will create new states from blueprint files)

                Scenario B: Partial completion (_00 complete, _01 failed)
                    manager._states = {
                        "_00": BlueprintStepState(step_id="_00", status="complete"),
                        "_01": BlueprintStepState(step_id="_01", status="failed", retry_count=1),
                    }
                    Result: ["_01"] (only _01 needs re-execution)

                Scenario C: Max retries exceeded (_02 failed all retries)
                    manager._states = {
                        "_00": BlueprintStepState(step_id="_00", status="complete"),
                        "_01": BlueprintStepState(step_id="_01", status="complete"),
                        "_02": BlueprintStepState(step_id="_02", status="max_retries_exceeded"),
                    }
                    Result: [] (hard stop, pipeline should exit with error code 1)
        """
        # Check for max_retries_exceeded first (hard stop)
        for state in self._states.values():
            if state.status == "max_retries_exceeded":
                return []

        # Use parent implementation (already handles resume logic correctly)
        return super().should_resume(completed_statuses=completed_statuses)

    def initialize_subtask(
        self,
        prefix: str,
        blueprint_path: Path,
    ) -> None:
        """Initialize a new subtask with status files and history tracking.

        Creates per-subtask status.json/.md and history.json/.md files in target directory.

        Args:
            prefix: Subtask prefix (e.g., "_00")
            blueprint_path: Path to the blueprint file for this subtask

        Side Effects:
            - Updates internal state with PENDING status
            - Creates status.md and status.json files via MarkdownParserUtility.save_bidirectional()
            - Creates history.md and history.json files via MarkdownParserUtility.save_bidirectional()
            
        Integration Pattern:
            Uses MarkdownParserUtility for bidirectional sync between JSON data structures
            and human-readable markdown format. Files are created in target_dir with
            prefix-based naming (e.g., "_00-status.md", "_00-history.md").
        """
        from opencode_pipelines.core.utils.markdown_utils import MarkdownParserUtility

        state = self.get_or_create(prefix)
        state.transition_to(SubtaskCompletionStatus.PENDING)

        # Create status dict with domain-specific fields
        status_dict: dict[str, object] = {
            "prefix": prefix,
            "status": SubtaskCompletionStatus.PENDING.value,
            "retry_count": 0,
            "max_retries": state.max_retries,
            "last_error": None,
            "started_at": None,
            "completed_at": None,
            "blueprint_path": str(blueprint_path),
        }

        # Create status files (bidirectional: markdown + JSON)
        status_md_path = self.target_dir / f"{prefix}-status.md"
        MarkdownParserUtility.save_bidirectional(
            md_path=status_md_path, json_data=status_dict
        )

        # Create history dict for tracking state transitions
        history_dict: dict[str, object] = {
            "prefix": prefix,
            "transitions": [
                {
                    "timestamp": None,
                    "from_status": None,
                    "to_status": SubtaskCompletionStatus.PENDING.value,
                    "event_type": "initialization",
                }
            ],
        }

        # Create history files (bidirectional: markdown + JSON)
        history_md_path = self.target_dir / f"{prefix}-history.md"
        MarkdownParserUtility.save_bidirectional(
            md_path=history_md_path, json_data=history_dict
        )

    def get_all(self) -> list[BlueprintStepState]:  # type: ignore[override]
        """Get all tracked subtask states.

        Returns:
            List of BlueprintStepState instances in prefix order

        Example:
            manager = BlueprintStepStateManager(target_dir=Path("/workspace/project"))
            manager.get_or_create("_00")
            manager.get_or_create("_01")

            states = manager.get_all()  # [BlueprintStepState("_00"), ...]
        """
        return list(self._states.values())  # type: ignore[arg-type]


__all__ = ["BlueprintStepState", "BlueprintStepStateManager", "SubtaskCompletionStatus"]
