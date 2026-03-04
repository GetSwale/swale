# Data Models for Pipeline State Management

"""Domain layer: Pure data containers for pipeline state tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional, Generic, TypeVar

T = TypeVar("T")

if TYPE_CHECKING:
    from opencode_pipelines.core.interfaces import (
        CommandRunnerProtocol,
        GatingManagerProtocol,
    )
    from opencode_pipelines.core.types import PlanStatus, ImplementationStatus, ValidationStatus


class Status(str, Enum):
    """Status enumeration for pipeline component states.

    Used to track the completion status of implementation and validation phases.
    """
    NOT_STARTED = 'NOT_STARTED'
    IN_PROGRESS = 'IN_PROGRESS'
    COMPLETE = 'COMPLETE'
    ALL_PASSED = 'ALL_PASSED'
    FAILURES_REMAIN = 'FAILURES_REMAIN'
    NOT_IMPLEMENTED_REMAIN = 'NOT_IMPLEMENTED_REMAIN'


class ReviewStatus(str, Enum):
    """Review status enumeration for plan approval states."""
    DRAFT = 'DRAFT'
    REVIEW_COMPLETE = 'REVIEW_COMPLETE'


@dataclass(frozen=True)
class PipelineState:
    """Immutable snapshot of pipeline state at a given point in time.

    This dataclass represents the persisted state of a pipeline execution,
    including plan approval status, implementation progress, and validation results.

    Attributes:
        plan_status: Current review/approval status of the plan file
        implementation_status: Progress status of code implementation
        validation_status: Progress status of test validation
        loop_count: Number of iteration loops completed
        last_action: Description of the most recent action taken
        requires_human_review: Flag indicating manual intervention needed
        activity: Activity log or description string
    """
    plan_status: ReviewStatus = ReviewStatus.DRAFT
    implementation_status: Status = Status.NOT_STARTED
    validation_status: Status = Status.NOT_STARTED
    loop_count: int = 0
    last_action: str = ''
    requires_human_review: bool = False
    activity: str = ''


class PipelineContext(Generic[T]):
    runner: "CommandRunnerProtocol"
    php_file: Path
    rel_path: str
    rel_noext: str
    plan: Path
    run_dir: Path
    start_at: Optional[str | int]
    force: bool
    gating: "GatingManagerProtocol | None"
    total_loops: int
    test_exit_code: Optional[int]
    dynamic_fields: dict[str, Any]
    data_root: Optional[Path]
    analysis_file: Optional[Path]
    ignored_paths: list[str]
    unit_log_override: Optional[Path]
    kernel_log_override: Optional[Path]
    metadata: T

    __slots__ = (
        'runner', 'php_file', 'rel_path', 'rel_noext', 'plan', 'run_dir',
        'start_at', 'force', 'gating', 'total_loops', 'test_exit_code',
        'dynamic_fields', 'data_root', 'analysis_file', 'ignored_paths',
        'unit_log_override', 'kernel_log_override', 'metadata'
    )

    def __init__(
        self,
        runner: "CommandRunnerProtocol",
        php_file: Path,
        rel_path: str,
        rel_noext: str,
        plan: Path,
        run_dir: Path,
        metadata: T = None,  # type: ignore
        start_at: Optional[str | int] = None,
        force: bool = False,
        gating: "GatingManagerProtocol | None" = None,
        **kwargs: Any
    ):
        """Initialize pipeline execution context with explicit dependencies.

        Args:
            runner: CommandRunnerProtocol instance for executing commands
            php_file: Path to the PHP file being processed
            rel_path: Relative path string (e.g., 'src/Foo.php')
            rel_noext: Relative path without extension (e.g., 'src/Foo')
            plan: Path to the markdown plan file
            run_dir: Directory for runtime artifacts and logs
            start_at: Optional start point - either step slug or index
            force: If True, ignore gating and execute all steps
            gating: GatingManagerProtocol instance (required if start_at set)
            **kwargs: Additional context attributes passed to steps

        Raises:
            ValueError: If start_at is specified but gating manager not provided
        """
        self.runner = runner
        self.php_file = php_file
        self.rel_path = rel_path
        self.rel_noext = rel_noext
        self.plan = plan
        self.run_dir = run_dir
        self.start_at = start_at
        self.force = force
        self.gating = gating
        self.metadata = metadata

        # Computed state (persisted in checkpoints)
        self.total_loops = kwargs.get('total_loops', 0)
        self.test_exit_code = kwargs.get('test_exit_code')
        self.dynamic_fields = kwargs.get('dynamic_fields', {})

        # Configuration (CLI-configurable, not persisted in checkpoints)
        self.data_root = kwargs.get('data_root')
        self.analysis_file = kwargs.get('analysis_file')
        self.ignored_paths = kwargs.get('ignored_paths', [])
        self.unit_log_override = kwargs.get('unit_log_override')
        self.kernel_log_override = kwargs.get('kernel_log_override')

        # Store all other kwargs as attributes (for backward compatibility)
        for key, value in kwargs.items():
            # In case of slots restriction, use dynamic_fields as fallback
            self.dynamic_fields[key] = value

        # Rehydrate state from checkpoint if run_dir exists and start_at is set
        if self.run_dir and self.start_at is not None:
            checkpoint_data = self._rehydrate_from_checkpoint_file()
            if checkpoint_data:
                self._rehydrate_from_checkpoint(checkpoint_data)

        # Validate that start_at requires explicit gating injection
        if self.start_at is not None and self.gating is None:
            raise ValueError(
                "start_at specified but gating manager not provided. "
                "Either provide gating explicitly or set start_at=None."
            )

    def _rehydrate_from_checkpoint(self, checkpoint_data: Dict[str, Any]) -> None:
        """Restore state from a loaded checkpoint.

        This method merges checkpoint data back into the context after initialization
        when start_at is specified. It handles path reconstruction and type conversion.

        Args:
            checkpoint_data: Dictionary containing saved state from previous execution
        """
        ctx_dict = checkpoint_data.get("context", checkpoint_data)

        # Restore core fields (convert strings back to Path where needed)
        if 'php_file' in ctx_dict:
            self.php_file = Path(ctx_dict['php_file'])

        if 'plan' in ctx_dict:
            self.plan = Path(ctx_dict['plan'])

        # Restore computed state values
        self.total_loops = ctx_dict.get('total_loops', 0)
        self.dynamic_fields = ctx_dict.get('dynamic_fields', {})

        # Restore status tracking fields
        if 'test_exit_code' in ctx_dict and ctx_dict['test_exit_code'] is not None:
            self.test_exit_code = int(ctx_dict['test_exit_code'])

        # Merge dynamic fields into context attributes (backward compatibility)
        for key, value in self.dynamic_fields.items():
             # In case of slots restriction, use dynamic_fields (already updated above)
             # but we also want to set them as attributes if they are in slots
             if key in self.__slots__ and key not in ('dynamic_fields', 'php_file', 'plan'):
                 try:
                     object.__setattr__(self, key, value)
                 except (AttributeError, TypeError):
                     pass
             elif hasattr(self, '__dict__'):
                 setattr(self, key, value)

    def to_dict(self) -> dict[str, Any]:
        """Convert context to dictionary for persistence."""
        return {
            "php_file": str(self.php_file),
            "rel_path": self.rel_path,
            "rel_noext": self.rel_noext,
            "plan": str(self.plan),
            "run_dir": str(self.run_dir),
            "start_at": self.start_at,
            "force": self.force,
            "total_loops": self.total_loops,
            "test_exit_code": self.test_exit_code,
            "dynamic_fields": self.dynamic_fields,
            "data_root": str(self.data_root) if self.data_root else None,
            "analysis_file": str(self.analysis_file) if self.analysis_file else None,
            "ignored_paths": self.ignored_paths,
            "metadata": self.metadata.to_dict() if hasattr(self.metadata, 'to_dict') else self.metadata
        }

    def replace(self, **kwargs: Any) -> PipelineContext[T]:
        """Return a new instance with the specified fields updated.

        This mimics dataclasses.replace() for our non-dataclass slotted object.
        """
        # Get current fields from slots
        all_fields: dict[str, Any] = {}
        for key in self.__slots__:
            if hasattr(self, key):
                all_fields[key] = getattr(self, key)

        # Overlay updates from kwargs
        all_fields.update(kwargs)

        # Merge dynamic_fields correctly
        # If dynamic_fields is in kwargs, it overrides.
        # Otherwise it's already in all_fields.

        # type ignore because we are passing all fields by name
        return PipelineContext(**all_fields)  # type: ignore

    def _rehydrate_from_checkpoint_file(self) -> Optional[Dict[str, Any]]:
        """Load checkpoint file and return deserialized data.

        Returns the raw JSON structure for manual merging into context.
        Handles graceful failure if checkpoint doesn't exist or is corrupted.

        Returns:
            Dict containing checkpoint data, or None if no valid checkpoint found
        """
        try:
            if not self.run_dir:
                return None

            # check if start_at is iterable (like a list of slugs)
            if not isinstance(self.start_at, (str, int)) and self.start_at is not None:
                 return None

            run_path = Path(self.run_dir) if isinstance(self.run_dir, str) else self.run_dir

            # If we're starting at the beginning, we don't rehydrate
            # But gating manager uses start_at as target.

            # Resolve checkpoint relative to run_dir's parent if it's a specific timestamped dir
            # The checkpoint system often saves to run_dir directly or one level up.
            from opencode_pipelines.core.checkpoint import StateCheckpoint  # noqa: E402

            # Try run_dir first, then parent if run_dir ends with a timestamp
            checkpoint_file = StateCheckpoint.load_latest(run_path)
            if not checkpoint_file:
                 # Check parent directory in case run_dir is a new timestamped dir
                checkpoint_file = StateCheckpoint.load_latest(run_path.parent)

            if not checkpoint_file:
                return None

            loop_status = ", ".join(
                f"{k}={v}" for k, v in checkpoint_file.dynamic_fields.items()
            )

            print(f"  ℹ️ Rehydrating from checkpoint: {checkpoint_file.metadata.created_at}")  # noqa: T201
            print(f"      Total loops: {checkpoint_file.total_loops}, Test exit code: {checkpoint_file.test_exit_code}")  # noqa: T201
            if loop_status:
                print(f"      Loop counters: [{loop_status}]")  # noqa: T201

            return checkpoint_file.to_dict()

        except Exception as e:
            print(f"  ⚠️ Checkpoint rehydration failed (non-fatal): {e}")  # noqa: T201
            import traceback  # noqa: F401
            traceback.print_exc()
            return None

    def update_statuses(self) -> None:
        """Update all status fields from plan file.

        Note: In the new generic architecture, this should be moved to a domain-specific
        orchestrator or a QAPipelineContext subclass.
        """
        pass


    @staticmethod
    def with_gating(
        runner: "CommandRunnerProtocol",
        php_file: Path,
        rel_path: str,
        rel_noext: str,
        plan: Path,
        run_dir: Path,
        metadata: T = None,  # type: ignore
        start_at: Optional[str | int] = None,
        force: bool = False,
        **kwargs: Any
    ) -> "PipelineContext[T]":
        """Factory method that creates PipelineContext with auto-generated gating.

        Use this method when you want the convenience of automatic gating creation.
        For explicit control over dependencies, use __init__ directly.

        Args:
            runner: Command runner instance
            php_file: Path to PHP file being processed
            rel_path: Relative path string
            rel_noext: Relative path without extension
            plan: Path to plan file
            run_dir: Directory for runtime artifacts
            metadata: Domain-specific metadata
            start_at: Optional start point (slug or index)
            force: Force execution flag
            **kwargs: Additional context attributes

        Returns:
            PipelineContext with gating manager created from start_at
        """
        from opencode_pipelines.core.gating import create_gating_manager_from_context

        gating = create_gating_manager_from_context(start_at) if start_at else None

        return PipelineContext(
            runner=runner,
            php_file=php_file,
            rel_path=rel_path,
            rel_noext=rel_noext,
            plan=plan,
            run_dir=run_dir,
            metadata=metadata,
            start_at=start_at,
            force=force,
            gating=gating,
            **kwargs
        )
