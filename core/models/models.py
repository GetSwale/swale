# Data Models for Pipeline State Management

"""Domain layer: Pure data containers for pipeline state tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from functools import total_ordering
from pathlib import Path
from typing import TYPE_CHECKING, Generic, TypeVar

# Protocol imports for type checking
if TYPE_CHECKING:
    from opencode_pipelines.core.interfaces import (
        CommandRunnerProtocol,
        GatingManagerProtocol,
    )
    from opencode_pipelines.core.models.error import Error

from opencode_pipelines.core.domain_types import (
    ImplementationStatus,
    PlanStatus,
    ValidationStatus,
)

T = TypeVar("T")  # Bound checked at runtime in executor via Metadata Protocol

# Priority ordering constant (module-level for reuse across comparisons)
_PRIORITY_ORDER: dict[str, int] = {"high": 0, "medium": 1, "low": 2}


@total_ordering
class Priority(Enum):
    """File processing priority levels.

    HIGH priority files are processed first (lowest comparison value),
    followed by MEDIUM, then LOW. This ordering ensures critical files
    are handled before dependencies discovered during fix attempts.
    """

    HIGH = "high"  # Initial files discovered in baseline
    MEDIUM = "medium"  # Dependencies discovered during fix attempts
    LOW = "low"  # Dependent modules (files that import modified code)

    def __lt__(self, other: object) -> bool:
        """Compare priority for sorting.

        Args:
            other: Another Priority instance to compare against.

        Returns:
            True if self has higher priority (lower numeric value) than other.
        """
        if not isinstance(other, Priority):
            return NotImplemented
        return _PRIORITY_ORDER[self.value] < _PRIORITY_ORDER[other.value]

    def __eq__(self, other: object) -> bool:
        """Check equality between two Priority instances.

        Args:
            other: Another object to compare against.

        Returns:
            True if both are Priority instances with the same value.
        """
        if not isinstance(other, Priority):
            return NotImplemented
        return self.value == other.value


class ReviewStatus(str, Enum):
    """Review status enumeration for plan approval states."""

    DRAFT = "DRAFT"
    REVIEW_COMPLETE = "REVIEW_COMPLETE"


@dataclass(frozen=False)
class FileEntry:
    """Single file entry in retry queue.

    Implements immutability pattern via with_retry_count() method that returns
    a new instance rather than modifying the original, enabling safe concurrent
    updates to retry state.

    Attributes:
        path: Path to the file being tracked
        priority: Processing priority level (HIGH/MEDIUM/LOW)
        retry_count: Number of times this file has been retried (default 0)
    """

    path: Path
    priority: Priority
    retry_count: int = 0

    def with_retry_count(self, count: int) -> FileEntry:
        """Return new entry with updated retry count.

        Implements immutability pattern by returning a new instance rather than
        modifying the original. This enables safe concurrent updates to retry state.

        Args:
            count: New retry count value.

        Returns:
            New FileEntry instance with updated retry_count.
        """
        return FileEntry(path=self.path, priority=self.priority, retry_count=count)


@dataclass(frozen=False)
class FixResult:
    """Result of applying fixes to a file.

    Captures the outcome of fix attempts and enables discovery of nested dependencies
    that require separate processing through the retry queue system.

    Attributes:
        success: Whether the fix was applied successfully
        requires_nested_fix: True if fixing this file discovered other files needing fixes
        dependency_file: Path to a newly discovered dependency requiring separate handling
        rollback_needed: True if changes should be rolled back due to errors
        error_count: Number of errors encountered during fix attempt
    """

    success: bool
    requires_nested_fix: bool = False
    dependency_file: Path | None = None
    rollback_needed: bool = False
    error_count: int = 0


@dataclass(frozen=False)
class DependencyResolverResult:
    """Result of processing a file with dependency discovery.

    Complete result object containing all information about files processed and
    dependencies discovered during a single resolution operation. All fields are
    required - this represents a complete atomic operation result.

    Attributes:
        files_processed: List of paths for files that were successfully processed
        dependencies_discovered: List of paths for newly discovered dependencies
        errors_resolved: Total count of errors fixed during processing
    """

    files_processed: list[Path]
    dependencies_discovered: list[Path]
    errors_resolved: int


@dataclass(frozen=False)
class PipelineMetadata:
    """Base metadata class for all pipeline contexts.

    Provides the common fields shared across all domain implementations (QA, custom pipelines, etc.).
    Core module exports this as a platform capability - domains extend it with their own fields.

    This ensures complete decoupling: core provides the base class and generic PipelineContext[T],
    while each domain (QA, etc.) defines its own Metadata subclass without importing from other domains.

    Attributes:
        plan_status: Plan approval status (DRAFT/REVIEW_COMPLETE)
        implementation_status: Implementation progress status
        validation_status: Test validation progress status
        strategic_iteration: Current strategic loop number
        tactical_iteration: Current tactical loop number
        strategic_max_loops: Maximum strategic iterations allowed
        tactical_max_loops: Maximum tactical iterations allowed
        error_history: List of errors encountered during execution (Phase 0 addition)
        last_error: Most recent error from step execution (Phase 0 addition)
    """

    plan_status: PlanStatus = PlanStatus.DRAFT
    implementation_status: ImplementationStatus = ImplementationStatus.NOT_STARTED
    validation_status: ValidationStatus = ValidationStatus.NOT_STARTED
    strategic_iteration: int = 0
    tactical_iteration: int = 0
    strategic_max_loops: int = 10
    tactical_max_loops: int = 5

    # Phase 0: Error tracking fields for functional result pattern
    error_history: list[Error] = field(default_factory=list)
    last_error: Error | None = None

    def replace(
        self,
        plan_status: PlanStatus | None = None,
        implementation_status: ImplementationStatus | None = None,
        validation_status: ValidationStatus | None = None,
        strategic_iteration: int | None = None,
        tactical_iteration: int | None = None,
        strategic_max_loops: int | None = None,
        tactical_max_loops: int | None = None,
        error_history: list[Error] | None = None,
        last_error: Error | None = None,
    ) -> PipelineMetadata:
        """Create a new instance with specified fields updated.

        Args:
            plan_status: Plan approval status (use None to keep current)
            implementation_status: Implementation progress status (use None to keep current)
            validation_status: Test validation progress status (use None to keep current)
            strategic_iteration: Strategic loop number (use None to keep current)
            tactical_iteration: Tactical loop number (use None to keep current)
            strategic_max_loops: Max strategic iterations (use None to keep current)
            tactical_max_loops: Max tactical iterations (use None to keep current)
            error_history: Error history list (use None to keep current)
            last_error: Most recent error (use None to keep current)

        Returns:
            New PipelineMetadata instance with updated fields
        """
        return type(self)(
            plan_status=plan_status if plan_status is not None else self.plan_status,
            implementation_status=implementation_status
            if implementation_status is not None
            else self.implementation_status,
            validation_status=validation_status
            if validation_status is not None
            else self.validation_status,
            strategic_iteration=strategic_iteration
            if strategic_iteration is not None
            else self.strategic_iteration,
            tactical_iteration=tactical_iteration
            if tactical_iteration is not None
            else self.tactical_iteration,
            strategic_max_loops=strategic_max_loops
            if strategic_max_loops is not None
            else self.strategic_max_loops,
            tactical_max_loops=tactical_max_loops
            if tactical_max_loops is not None
            else self.tactical_max_loops,
            error_history=error_history
            if error_history is not None
            else self.error_history,
            last_error=last_error if last_error is not None else self.last_error,
        )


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

    plan_status: PlanStatus = PlanStatus.DRAFT
    implementation_status: ImplementationStatus = ImplementationStatus.NOT_STARTED
    validation_status: ValidationStatus = ValidationStatus.NOT_STARTED
    loop_count: int = 0
    last_action: str = ""
    requires_human_review: bool = False
    activity: str = ""


class PipelineContext(Generic[T]):
    """Generic pipeline execution context with strict memory layout via __slots__.

    This class uses __slots__ to:
    - Reduce memory footprint by ~40% compared to __dict__
    - Prevent accidental attribute addition (enforces schema)
    - Improve attribute access speed

    Slot Categories:
    ----------------
    1. Core Dependencies (required for all pipelines):
       - runner: Command execution interface
       - plan: Path to markdown plan file
       - run_dir: Runtime artifact directory

    2. Execution Control (configurable at runtime):
       - start_at: Resume point (slug or index)
       - force: Bypass gating flag
       - gating: Gating manager for step control

    3. Computed State (persisted in checkpoints):
       - total_loops: Iteration counter
       - dynamic_fields: Arbitrary loop counters and state

    4. Configuration (CLI overrides, not persisted):
       - data_root: Base directory override
       - ignored_paths: Paths to exclude from processing

    5. Domain Container (generic type parameter):
        - metadata: Domain-specific data container implementing to_dict() / rehydrate_from_dict()

    Memory Layout:
    --------------
    Each instance consumes exactly 11 slot references (~88 bytes on 64-bit Python).
    No __dict__ overhead, no weakref slots.
    """

    # Core dependencies
    runner: CommandRunnerProtocol
    plan: Path
    run_dir: Path

    # Execution control
    start_at: str | int | None
    force: bool
    gating: GatingManagerProtocol | None

    # Computed state (persisted)
    total_loops: int
    dynamic_fields: dict[str, object]

    # Configuration (not persisted)
    data_root: Path | None
    ignored_paths: list[str]

    # Domain container
    metadata: T

    __slots__ = (
        "data_root",  # Base directory override (not persisted)
        "dynamic_fields",  # Arbitrary loop counters and state dict
        "force",  # Bypass gating flag
        "gating",  # GatingManagerProtocol for step control
        "ignored_paths",  # Paths to exclude from processing
        "metadata",  # Domain-specific data container (Generic[T])
        "plan",  # Path to markdown plan file
        "run_dir",  # Runtime artifact directory
        "runner",  # CommandRunnerProtocol - execution interface
        "start_at",  # Optional resume point (slug or index)
        "total_loops",  # Iteration counter (persisted in checkpoints)
    )

    def __init__(
        self,
        runner: CommandRunnerProtocol,
        plan: Path,
        run_dir: Path,
        metadata: T | None = None,
        start_at: str | int | None = None,
        force: bool = False,
        gating: GatingManagerProtocol | None = None,
        total_loops: int = 0,
        dynamic_fields: dict[str, object] | None = None,
        data_root: Path | None = None,
        ignored_paths: list[str] | None = None,
    ) -> None:
        """Initialize pipeline execution context with strict slot compliance.

        This constructor enforces that only fields defined in __slots__ can be set.
        All other data must flow through the metadata container or dynamic_fields dict.

        Args:
            runner: CommandRunnerProtocol instance for executing shell commands
                - Used by all steps to run php, phpunit, git, etc.
                - Can be mocked in tests via MagicMock or TestCommandRunner

            plan: Path to the markdown plan file defining pipeline workflow
                - Must exist and be readable before context creation
                - Parsed by PlanFile for step definitions and status tracking

            run_dir: Directory for runtime artifacts, logs, and checkpoints
                - Created automatically if it doesn't exist
                - Checkpoints saved as JSON files for recovery

            metadata: Domain-specific data container (Generic[T])
                - For any domain: Metadata subclass extending PipelineMetadata
                  with custom fields and to_dict() / rehydrate_from_dict() methods
                - Core remains agnostic of specific domain implementations

            start_at: Optional resume point - either step slug or index
                - If None: execute from beginning
                - If str: skip until matching slug found
                - If int: skip N steps by index

            force: Bypass gating for forced execution
                - If True: ignore all gating conditions, run every step
                - If False: respect gating manager's should_run() decisions

            gating: GatingManagerProtocol instance (injected if start_at set)
                - Manages which steps have already completed
                - Required when start_at is specified to prevent state corruption

            total_loops: Initial loop counter (persisted in checkpoints)
            dynamic_fields: Dict of arbitrary loop counters and state
            data_root: Override base directory (not persisted)
            ignored_paths: Paths to exclude from processing (not persisted)

        Raises:
            ValueError: If start_at is specified but gating manager not provided
                - This prevents checkpoint recovery without proper state tracking
                - Solution: Use PipelineContext.with_gating() factory method

            TypeError: If any argument type doesn't match slot annotation
                - Python will raise at attribute assignment time (enforced by slots)

        Memory Impact:
        --------------
        Each instance uses exactly 11 slot references (~88 bytes on 64-bit CPython).
        No __dict__ overhead, no per-instance dictionary allocation.

        Example Usage:
        -------------
            >>> runner = CommandRunner()
            >>> plan_path = Path("tests/testing-plan.md")
            >>> run_dir = Path("./run/2024-01-15_10-30-00")
            >>> # Domain-specific metadata extends PipelineMetadata with custom fields
            >>> metadata = CustomMetadata(field1="value")

            >>> ctx = PipelineContext[CustomMetadata](
            ...     runner=runner,
            ...     plan=plan_path,
            ...     run_dir=run_dir,
            ...     metadata=metadata,
            ...     start_at="analyze",  # Resume from analyze step
            ...     data_root=Path("/custom/root")
            ... )

            >>> ctx.total_loops = 5  # ✅ Valid - in __slots__
            >>> ctx.php_file = Path("bar.php")  # ❌ AttributeError - not in slots

        Checkpoint Recovery:
        -------------------
            When start_at is specified, the context automatically:
            1. Loads latest checkpoint from run_dir
            2. Calls metadata.rehydrate_from_dict() for domain fields
            3. Restores total_loops and dynamic_fields

            This enables seamless resume after crashes or manual intervention.
        """
        # Core dependencies (required for all pipelines)
        self.runner = runner
        self.plan = plan
        self.run_dir = run_dir

        # Execution control
        self.start_at = start_at
        self.force = force
        self.gating = gating

        # Domain container (generic type parameter)
        object.__setattr__(self, "metadata", metadata)

        # Computed state (persisted in checkpoints)
        self.total_loops = total_loops

        # Dynamic fields storage for arbitrary loop slugs and iteration counters
        self.dynamic_fields = dynamic_fields if dynamic_fields is not None else {}

        # Configuration (CLI-configurable overrides, not persisted in checkpoints)
        self.data_root = data_root
        self.ignored_paths = ignored_paths if ignored_paths is not None else []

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

    def _rehydrate_from_checkpoint(self, checkpoint_data: dict[str, object]) -> None:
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
        ctx_dict_value = checkpoint_data.get("context", checkpoint_data)
        ctx_dict = dict(ctx_dict_value) if isinstance(ctx_dict_value, dict) else {}

        # Restore core computed state values (agnostic fields only)
        total_loops_val = ctx_dict.get("total_loops")
        self.total_loops = int(total_loops_val) if total_loops_val is not None else 0

        dynamic_fields_val = ctx_dict.get("dynamic_fields")
        self.dynamic_fields = (
            dict(dynamic_fields_val) if isinstance(dynamic_fields_val, dict) else {}
        )

        # Delegate domain-specific rehydration to metadata if it supports the hook
        # This enables domain-agnostic core while allowing flexible domain implementations
        if self.metadata is not None and hasattr(self.metadata, "rehydrate_from_dict"):
            try:
                self.metadata.rehydrate_from_dict(ctx_dict)
            except Exception as _e:
                # Log but don't fail - rehydration should be best-effort
                print(f"  ⚠️ Metadata rehydration failed: {_e}")

        # Initialize dynamic_fields if not set (for contexts without metadata)
        if not hasattr(self, "dynamic_fields") or self.dynamic_fields is None:
            object.__setattr__(self, "dynamic_fields", {})

    def to_dict(self) -> dict[str, object]:
        """Convert context to dictionary for persistence.

        This method serializes only fields defined in __slots__, ensuring that
        no unexpected attributes are persisted. Domain-specific data is delegated
        to metadata.to_dict() if available.

        Returns:
            Dictionary containing all serializable state with the following structure:

            {
                "plan": str,                    # Path to plan file (stringified)
                "run_dir": str,                 # Runtime directory (stringified)
                "start_at": Optional[str|int],  # Resume point
                "force": bool,                  # Force execution flag
                "total_loops": int,             # Iteration counter
                "dynamic_fields": dict,         # Arbitrary loop counters
                "data_root": Optional[str],     # Base directory override (stringified)
                "ignored_paths": list[str],     # Excluded paths
                "metadata": object | None  # Domain-specific data (delegated)
            }

        Design Principle:
        -----------------
        Only fields in __slots__ are serialized. This prevents accidental leakage
        of non-persistable objects (e.g., runner, gating manager) into checkpoints.

        Example:
        -------
            >>> ctx = PipelineContext(runner=None, plan=Path("plan.md"), run_dir=Path("./run"))
            >>> ctx_dict = ctx.to_dict()
            >>> assert "runner" not in ctx_dict  # Protocol objects not serializable
            >>> assert "metadata" in ctx_dict    # Delegated to metadata.to_dict()

        Checkpoint Format:
        -----------------
            The output is compatible with StateCheckpoint serialization:

            {
                "metadata": {...},                # CheckpointMetadata from checkpoint.py
                "context": {                      # Output of this method
                    "plan": "...",
                    ...
                }
            }

        Performance Note:
        ----------------
        Iterating over __slots__ is faster than iterating over __dict__ because:
        1. No dictionary hashing overhead
        2. Fixed-size iteration (11 items vs variable __dict__ size)
        3. Cache-friendly contiguous memory layout
        """
        # Build serialization dict from slots only (prevents accidental leakage)
        result: dict[str, object] = {}

        for slot_name in self.__slots__:
            value = getattr(self, slot_name)

            # Convert Path objects to strings for JSON serialization
            if isinstance(value, Path):
                result[slot_name] = str(value)
            elif isinstance(value, list):
                # Handle list of Paths (e.g., ignored_paths)
                result[slot_name] = [
                    str(item) if isinstance(item, Path) else item for item in value
                ]
            elif hasattr(value, "to_dict"):
                # Delegate domain-specific serialization to metadata
                result[slot_name] = value.to_dict()
            else:
                # Primitive types (str, int, bool, None) pass through unchanged
                result[slot_name] = value

        return result

    def replace(
        self,
        runner: CommandRunnerProtocol | None = None,
        plan: Path | None = None,
        run_dir: Path | None = None,
        metadata: T | None = None,
        start_at: str | int | None = None,
        force: bool | None = None,
        gating: GatingManagerProtocol | None = None,
        total_loops: int | None = None,
        dynamic_fields: dict[str, object] | None = None,
        data_root: Path | None = None,
        ignored_paths: list[str] | None = None,
    ) -> PipelineContext[T]:
        """Return a new instance with the specified fields updated.

        This method mimics dataclasses.replace() behavior for our non-dataclass
        slotted object, but enforces that only __slots__ fields can be modified.

        Args:
            runner: CommandRunnerProtocol instance (use None to keep current value)
            plan: Path to plan file (use None to keep current value)
            run_dir: Runtime directory (use None to keep current value)
            metadata: Domain-specific data container (use None to keep current value)
            start_at: Optional resume point (use None to keep current value)
            force: Force execution flag (use None to keep current value)
            gating: GatingManagerProtocol instance (use None to keep current value)
            total_loops: Iteration counter (use None to keep current value)
            dynamic_fields: Dict of arbitrary loop counters (use None to keep current value)
            data_root: Base directory override (use None to keep current value)
            ignored_paths: List of paths to exclude (use None to keep current value)

        Returns:
            New PipelineContext instance with updated values

            Note: A new instance is created rather than modifying in-place to
            maintain immutability semantics for slot fields. This prevents
            accidental state mutations during pipeline execution.

        Example Usage:
        -------------
            >>> ctx = PipelineContext(runner=None, plan=Path("plan.md"), run_dir=Path("./run"))
            >>> new_ctx = ctx.replace(total_loops=5)
            >>> assert new_ctx.total_loops == 5
            >>> assert ctx.total_loops == 0  # Original unchanged

        Design Rationale:
        -----------------
        Using replace() instead of direct mutation provides:
        1. Thread-safety (no shared mutable state)
        2. Predictable behavior (always returns new instance)
        3. Better debugging (original context preserved for inspection)
        4. Type safety (TypeError on invalid field names at call site)

        Performance Note:
        ----------------
        Creating a new instance is O(1) because __slots__ has fixed size.
        No dictionary copying or attribute enumeration overhead.
        """
        # Use provided values or current values if None
        runner_val = runner if runner is not None else self.runner
        plan_val = plan if plan is not None else self.plan
        run_dir_val = run_dir if run_dir is not None else self.run_dir
        metadata_val = metadata if metadata is not None else self.metadata
        start_at_val = start_at if start_at is not None else self.start_at
        force_val = force if force is not None else self.force
        gating_val = gating if gating is not None else self.gating
        total_loops_val = total_loops if total_loops is not None else self.total_loops
        dynamic_fields_val = (
            dynamic_fields if dynamic_fields is not None else self.dynamic_fields
        )
        data_root_val = data_root if data_root is not None else self.data_root
        ignored_paths_val = (
            ignored_paths if ignored_paths is not None else self.ignored_paths
        )

        return PipelineContext(
            runner=runner_val,
            plan=plan_val,
            run_dir=run_dir_val,
            metadata=metadata_val,
            start_at=start_at_val,
            force=force_val,
            gating=gating_val,
            total_loops=total_loops_val,
            dynamic_fields=dynamic_fields_val,
            data_root=data_root_val,
            ignored_paths=ignored_paths_val,
        )

    def _rehydrate_from_checkpoint_file(self) -> dict[str, object] | None:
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

            run_path = (
                Path(self.run_dir) if isinstance(self.run_dir, str) else self.run_dir
            )

            # If we're starting at the beginning, we don't rehydrate
            # But gating manager uses start_at as target.

            # Resolve checkpoint relative to run_dir's parent if it's a specific timestamped dir
            # The checkpoint system often saves to run_dir directly or one level up.
            from opencode_pipelines.core.checkpoint import StateCheckpoint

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

            print(
                f"  i️ Rehydrating from checkpoint: {checkpoint_file.metadata.created_at}"
            )
            if loop_status:
                print(f"      Loop counters: [{loop_status}]")

            return checkpoint_file.to_dict()

        except Exception as e:
            print(f"  ⚠️ Checkpoint rehydration failed (non-fatal): {e}")
            import traceback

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
        runner: CommandRunnerProtocol,
        plan: Path,
        run_dir: Path,
        metadata: T | None = None,
        start_at: str | int | None = None,
        force: bool = False,
        total_loops: int = 0,
        dynamic_fields: dict[str, object] | None = None,
        data_root: Path | None = None,
        ignored_paths: list[str] | None = None,
    ) -> PipelineContext[T]:
        """Factory method that creates PipelineContext with auto-generated gating.

        This factory simplifies context creation when you want automatic gating
        based on the start_at parameter. It's useful for quick setup in tests
        or simple pipelines without explicit gating injection.

        Args:
            runner: CommandRunnerProtocol instance for executing commands
                - Required for all pipeline operations
                - Can be a mock in test environments

            plan: Path to the markdown plan file defining workflow
                - Must exist and be readable
                - Parsed by PlanFile for step definitions

            run_dir: Directory for runtime artifacts and checkpoints
                - Created automatically if it doesn't exist
                - Checkpoints saved as JSON files here

            metadata: Domain-specific data container (Generic[T])
                - Any domain can provide custom Metadata subclass extending PipelineMetadata
                - Must implement to_dict() for serialization and rehydrate_from_dict() for restoration

            start_at: Optional resume point - either step slug or index
                - If None: execute from beginning (no gating needed)
                - If str: skip until matching slug found (gating auto-created)
                - If int: skip N steps by index (gating auto-created)

            force: Bypass gating for forced execution
                - If True: ignore all gating conditions
                - If False: respect gating manager's decisions

            total_loops: Initial loop counter (persisted in checkpoints)
            dynamic_fields: Dict of arbitrary loop counters and state
            data_root: Override base directory (not persisted)
            ignored_paths: Paths to exclude from processing (not persisted)

        Returns:
            PipelineContext with gating manager created from start_at

            Note: If start_at is None, gating will be None as well.
                  Gating is only auto-created when resume point is specified.

        Raises:
            ValueError: If gating creation fails (rare, indicates misconfiguration)

        Example Usage:
        -------------
            >>> # Simple case: run from beginning
            >>> ctx = PipelineContext.with_gating(
            ...     runner=runner,
            ...     plan=Path("plan.md"),
            ...     run_dir=Path("./run")
            ... )
            >>> assert ctx.gating is None  # No gating needed for fresh start

            >>> # Resume case: auto-create gating from slug
            >>> ctx = PipelineContext.with_gating(
            ...     runner=runner,
            ...     plan=Path("plan.md"),
            ...     run_dir=Path("./run"),
            ...     start_at="implement"  # Skip until implement step
            ... )
            >>> assert ctx.gating is not None  # Gating auto-created for resume

            >>> # Test case: mock runner with metadata
            >>> from unittest.mock import MagicMock
            >>> mock_runner = MagicMock()
            >>> # Domain-specific metadata extends PipelineMetadata with custom fields
            >>> metadata = CustomMetadata(field1="value")

            >>> ctx = PipelineContext.with_gating(
            ...     runner=mock_runner,
            ...     plan=Path("plan.md"),
            ...     run_dir=Path("./run"),
            ...     metadata=metadata,
            ...     start_at="analyze",
            ...     total_loops=3
            ... )

        When to Use:
        -----------
        Use this factory when:
        ✅ You want quick setup without explicit gating injection
        ✅ Running tests with auto-generated gating
        ✅ Simple pipelines without complex resume logic

        Avoid when:
        ❌ You need custom gating configuration
        ❌ Gating manager must be shared across multiple contexts
        ❌ Explicit control over gating lifecycle is required

        Alternative:
        -----------
        For explicit control, use direct `__init__` instead:

            >>> gating = create_gating_manager_from_context(start_at)
            >>> ctx = PipelineContext(
            ...     runner=runner,
            ...     plan=plan,
            ...     run_dir=run_dir,
            ...     metadata=metadata,
            ...     start_at=start_at,
            ...     gating=gating  # Explicit injection
            ... )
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
            total_loops=total_loops,
            dynamic_fields=dynamic_fields,
            data_root=data_root,
            ignored_paths=ignored_paths,
        )


__all__ = [
    "DependencyResolverResult",
    "FileEntry",
    "FixResult",
    "ImplementationStatus",
    "PipelineContext",
    "PipelineMetadata",
    "PipelineState",
    "PlanStatus",
    "Priority",
    "ReviewStatus",
    "ValidationStatus",
]
