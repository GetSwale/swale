# Checkpoint Data Models

"""Domain layer: Data models for checkpoint persistence and state tracking."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
import json
from pathlib import Path
from typing import cast

from opencode_pipelines.core.domain_types import (
    ImplementationStatus,
    PlanStatus,
    ValidationStatus,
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
    dynamic_fields: dict[str, object] = field(default_factory=dict)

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
    def from_dict(cls: type[StateCheckpoint], data: dict[str, object]) -> StateCheckpoint:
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
    def load_latest(cls, run_dir: Path) -> StateCheckpoint | None:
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
    def load(cls, path: Path) -> StateCheckpoint:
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


__all__ = [
    "CheckpointMetadata",
    "StateCheckpoint",
]
