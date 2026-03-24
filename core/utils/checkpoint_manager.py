"""Checkpoint management for type annotation loop rollback support."""

from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path

from opencode_pipelines.core.checkpoint import StepState, StepStateManager


@dataclass(frozen=False)
class CheckpointManager:
    """Manages run_metadata.json persistence using StepStateManager.

    This class is updated to use the new core StepStateManager pattern
    while maintaining the same public API for backward compatibility.

    Migration Benefits:
        1. Shared logic: Both old CheckpointManager and new BlueprintStepStateManager
           use same base class, reducing code duplication
        2. Backward compatibility: Existing code using CheckpointManager continues to work
        3. Domain extension: Blueprint pipeline extends StepStateManager with domain-specific logic
        4. Testing: Protocols enable mocking in unit tests

    Internal Implementation:
        - _step_manager: StepStateManager instance handles state tracking
        - Public API methods delegate to _step_manager.get_or_create()
        - Status transitions use StepState.mark_complete(), record_failure()

    See Also:
        - `09-blueprint-step-state-manager-spec.md`: Full pattern documentation
        - `BlueprintStepStateManager`: Domain-specific extension example

    Backward Compatibility:
        All existing callers of CheckpointManager continue to work without modification.
        Method signatures, return types, and behavior remain unchanged.
    """

    run_id: str
    _step_manager: StepStateManager[StepState] = field(
        default_factory=lambda: StepStateManager[StepState]()
    )

    def __post_init__(self) -> None:
        """Initialize checkpoint directory structure."""
        self.checkpoint_dir = (
            Path(".opencode/pipelines/runs") / self.run_id / "checkpoints"
        )
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)

    def get_file_status(self, file_path: str) -> object:
        """Get status of a specific file (backward-compatible method).

        Args:
            file_path: Path to the file whose status is being queried

        Returns:
            Status from underlying StepState instance (StepStatus enum or string)
        """
        state = self._step_manager.get_or_create(file_path)
        return state.status

    def record_fix_attempt(
        self,
        file_path: str,
        success: bool,
        error: str | None = None,
    ) -> None:
        """Record a fix attempt for a file (backward-compatible method).

        Args:
            file_path: Path to the file being fixed
            success: Whether the fix was successful
            error: Optional error message if fix failed

        Side Effects:
            - Creates new state if file_path not yet tracked
            - Marks state as complete on success, records failure on error
        """
        state = self._step_manager.get_or_create(file_path)

        if success:
            state.mark_complete()
        else:
            state.record_failure(error or "Unknown error")

    def save_file_checkpoint(
        self,
        file_path: Path,
        error_class: str,
        status: str,
        details: dict[str, str | int | bool | None] | None = None,
    ) -> None:
        """Save checkpoint after each error class fix attempt.

        Args:
            file_path: Path to the file being processed
            error_class: Type of error being fixed (e.g., 'missing_return_type')
            status: Current status ('success', 'failed', 'rollback_needed')
            details: Optional additional metadata (timestamp, error_count, etc.)
        """
        checkpoint_file = self.checkpoint_dir / f"{file_path.stem}_{error_class}.json"

        rollback_status = "rollback_needed" if status == "rollback_needed" else False

        checkpoint_details: dict[str, str | int | bool | None] = {
            "status": status,
            "timestamp": datetime.now().isoformat(),
            "run_id": self.run_id,
            "file": str(file_path),
            "error_class": error_class,
            "rollback_needed": rollback_status,
        }

        if details:
            checkpoint_details.update(details)

        checkpoint_file.write_text(json.dumps(checkpoint_details, indent=2))

    def restore_file_checkpoint(
        self, file_path: Path, error_class: str
    ) -> dict[str, str | int | bool | None] | None:
        """Restore checkpoint for a specific file/error_class combination.

        Args:
            file_path: Path to the file whose checkpoint should be restored
            error_class: Type of error to restore checkpoint for

        Returns:
            Checkpoint details dict if found, None otherwise
        """
        checkpoint_file = self.checkpoint_dir / f"{file_path.stem}_{error_class}.json"

        # Use EAFY pattern (try-except) instead of LBYL (if exists) to prevent TOCTOU race conditions
        try:
            content = checkpoint_file.read_text()
        except FileNotFoundError:
            return None

        result: dict[str, str | int | bool | None] = json.loads(content)
        return result

    def save_phase_checkpoint(self, phase: str, run_id: str) -> None:
        """Save phase-level checkpoint for full rollback if needed."""
        checkpoint_file = self.checkpoint_dir / f"phase_{phase}.json"

        checkpoint_details: dict[str, str | int] = {
            "phase": phase,
            "timestamp": datetime.now().isoformat(),
            "run_id": run_id,
        }

        checkpoint_file.write_text(json.dumps(checkpoint_details, indent=2))


def save_checkpoint(
    run_id: str,
    file_path: Path,
    error_class: str,
    status: str,
    details: dict[str, str | int | bool | None] | None = None,
) -> None:
    """Save checkpoint after each error class fix attempt.

    Convenience wrapper around CheckpointManager for use in loop logic.

    Args:
        run_id: Current pipeline run identifier
        file_path: Path to the file being processed
        error_class: Type of error being fixed
        status: Current status ('success', 'failed', 'rollback_needed')
        details: Optional additional metadata
    """
    checkpoint_manager = CheckpointManager(run_id=run_id)

    rollback_status = "rollback_needed" if status == "rollback_needed" else False

    checkpoint_details: dict[str, str | int | bool | None] = {
        "status": status,
        "timestamp": datetime.now().isoformat(),
        "rollback_needed": rollback_status,
    }

    if details:
        checkpoint_details.update(details)

    checkpoint_manager.save_file_checkpoint(
        file_path=file_path,
        error_class=error_class,
        status=status,
        details=checkpoint_details,
    )


def should_rollback(
    file_path: Path, error_class: str, run_id: str | None = None
) -> bool:
    """Check if rollback needed based on checkpoint status.

    Args:
        file_path: Path to the file being processed
        error_class: Type of error that was attempted
        run_id: Current pipeline run identifier (defaults to "default_run")

    Returns:
        True if checkpoint indicates rollback_needed, False otherwise
    """
    effective_run_id = run_id if run_id is not None else "default_run"

    checkpoint_manager = CheckpointManager(run_id=effective_run_id)
    checkpoint = checkpoint_manager.restore_file_checkpoint(
        file_path=file_path, error_class=error_class
    )

    if checkpoint is None:
        return True

    return bool(checkpoint.get("rollback_needed", False))
