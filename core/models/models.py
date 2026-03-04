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
    plan: Path
    run_dir: Path
    start_at: Optional[str | int]
    force: bool
    gating: "GatingManagerProtocol | None"
    total_loops: int
    dynamic_fields: dict[str, Any]
    data_root: Optional[Path]
    ignored_paths: list[str]
    metadata: T

    __slots__ = (
        'runner', 'plan', 'run_dir', 'start_at', 'force', 'gating',
        'total_loops', 'dynamic_fields', 'data_root', 'ignored_paths', 'metadata'
    )

    def __init__(
        self,
        runner: "CommandRunnerProtocol",
        plan: Path,
        run_dir: Path,
        metadata: T = None,  # type: ignore
        start_at: Optional[str | int] = None,
        force: bool = False,
        gating: "GatingManagerProtocol | None" = None,
        **kwargs: Any
    ) -> None:
        """Initialize pipeline execution context with explicit dependencies.

        Args:
            runner: CommandRunnerProtocol instance for executing commands
            plan: Path to the markdown plan file
            run_dir: Directory for runtime artifacts and logs
            metadata: Domain-specific metadata container (e.g., QAMetadata)
            start_at: Optional start point - either step slug or index
            force: If True, ignore gating and execute all steps
            gating: GatingManagerProtocol instance (required if start_at set)
            **kwargs: Additional context attributes passed to dynamic_fields

        Raises:
            ValueError: If start_at is specified but gating manager not provided
        """
        self.runner = runner
        self.plan = plan
        self.run_dir = run_dir
        self.start_at = start_at
        self.force = force
        self.gating = gating
        self.metadata = metadata

        # Computed state (persisted in checkpoints)
        self.total_loops = kwargs.get('total_loops', 0)
        self.dynamic_fields = kwargs.get('dynamic_fields', {})

        # Configuration (CLI-configurable, not persisted in checkpoints)
        self.data_root = kwargs.get('data_root')
        self.ignored_paths = kwargs.get('ignored_paths', [])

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
        when start_at is specified. Domain-specific rehydration is delegated to metadata.

        Args:
            checkpoint_data: Dictionary containing saved state from previous execution

        Side Effects:
            Updates self.total_loops, self.dynamic_fields, and calls 
            metadata.rehydrate_from_dict() if available
            
        Design Principle:
            Core should not know about domain-specific fields like php_file, rel_path, etc.
            All such logic is delegated to the metadata object's rehydration hook.

        Example:
            >>> ctx = PipelineContext(runner=None, plan=Path("plan.md"), run_dir=Path("./run"))
            >>> checkpoint_data = {"context": {"total_loops": 5}}
            >>> ctx._rehydrate_from_checkpoint(checkpoint_data)
            >>> assert ctx.total_loops == 5
        """
        # Extract context data (handle both nested and flat structures)
        ctx_dict = checkpoint_data.get("context", checkpoint_data)

        # Restore core computed state values (agnostic fields only)
        self.total_loops = ctx_dict.get('total_loops', 0)
        self.dynamic_fields = ctx_dict.get('dynamic_fields', {})

        # Delegate domain-specific rehydration to metadata if it supports the hook
        # This enables domain-agnostic core while allowing flexible domain implementations
        if self.metadata is not None and hasattr(self.metadata, 'rehydrate_from_dict'):
            try:
                self.metadata.rehydrate_from_dict(ctx_dict)
            except Exception as e:
                # Log but don't fail - rehydration should be best-effort
                print(f"  ⚠️ Metadata rehydration failed: {e}")

    def to_dict(self) -> dict[str, Any]:
        """Convert context to dictionary for persistence.

        Only serializes core fields; domain-specific data is handled by metadata.to_dict().

        Returns:
            Dictionary containing all serializable state
        """
        return {
            "plan": str(self.plan),
            "run_dir": str(self.run_dir),
            "start_at": self.start_at,
            "force": self.force,
            "total_loops": self.total_loops,
            "dynamic_fields": self.dynamic_fields,
            "data_root": str(self.data_root) if self.data_root else None,
            "ignored_paths": self.ignored_paths,
            "metadata": self.metadata.to_dict() if hasattr(self.metadata, 'to_dict') else self.metadata
        }

    def replace(self, **kwargs: Any) -> "PipelineContext[T]":
        """Return a new instance with the specified fields updated.

        This mimics dataclasses.replace() for our non-dataclass slotted object.
        Only accepts fields defined in __slots__.

        Args:
            **kwargs: Fields to update (must be in __slots__)

        Returns:
            New PipelineContext instance with updated values
        """
        # Get current fields from slots
        all_fields: dict[str, Any] = {}
        for key in self.__slots__:
            if hasattr(self, key):
                all_fields[key] = getattr(self, key)

        # Overlay updates from kwargs (filter to only allowed slots)
        valid_keys = set(self.__slots__)
        for key, value in kwargs.items():
            if key in valid_keys:
                all_fields[key] = value

        return PipelineContext(**all_fields)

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

        DEPRECATED: This method has been moved to QA domain layer for domain-specific logic.
        
        The core layer should not parse markdown plan files or understand QA-specific
        status transitions (DRAFT, REVIEW_COMPLETE, NOT_STARTED, etc.).
        
        To update statuses in the QA pipeline, call:
            from opencode_pipelines.qa.pipeline import QAPipeline
            pipeline = QAPipeline()
            pipeline._update_plan_statuses(ctx)
        
        Raises:
            NotImplementedError: Always raised to prevent misuse of this method.
        """
        raise NotImplementedError(
            "Status tracking has been moved to the QA domain layer. "
            "Use QAPipeline._update_plan_statuses() instead."
        )


    @staticmethod
    def with_gating(
        runner: "CommandRunnerProtocol",
        plan: Path,
        run_dir: Path,
        metadata: T = None,  # type: ignore
        start_at: Optional[str | int] = None,
        force: bool = False,
        **kwargs: Any
    ) -> "PipelineContext[T]":
        """Factory method that creates PipelineContext with auto-generated gating.

        Args:
            runner: Command runner instance
            plan: Path to plan file
            run_dir: Directory for runtime artifacts
            metadata: Domain-specific metadata container
            start_at: Optional start point (slug or index)
            force: Force execution flag
            **kwargs: Additional context attributes including dynamic_fields

        Returns:
            PipelineContext with gating manager created from start_at
        """
        from opencode_pipelines.core.gating import create_gating_manager_from_context

        gating = create_gating_manager_from_context(start_at) if start_at else None

        return PipelineContext(
            runner=runner,
            plan=plan,
            run_dir=run_dir,
            metadata=metadata,
            start_at=start_at,
            force=force,
            gating=gating,
            **kwargs
        )
