# This file acts as the Core Domain Model and Utility Library for the pipeline's planning and state management. It defines the "source of truth" for how a pipeline progresses and how plan files should be handled.

from dataclasses import dataclass, replace, field
from abc import ABC, abstractmethod
from enum import Enum
from pathlib import Path
import shutil
import re
import os
from datetime import datetime
from typing import Dict, Protocol, Iterable, Callable, Optional, Union, Any
from .runner import CommandRunner
from .step_base import BasePipelineStep
from .pipeline_registry import PipelineRegistry
from .interfaces import PipelineRegistryInterface, PipelineStepInterface
import sys

class Status(str, Enum):
    NOT_STARTED = 'NOT_STARTED'
    IN_PROGRESS = 'IN_PROGRESS'
    COMPLETE = 'COMPLETE'
    ALL_PASSED = 'ALL_PASSED'
    FAILURES_REMAIN = 'FAILURES_REMAIN'
    NOT_IMPLEMENTED_REMAIN = 'NOT_IMPLEMENTED_REMAIN'

class ReviewStatus(str, Enum):
    DRAFT = 'DRAFT'
    REVIEW_COMPLETE = 'REVIEW_COMPLETE'

class PipelineStop(Exception):
    """Base exception for pipeline termination."""
    pass

class HumanReviewRequired(PipelineStop):
    """Raised when a plan or state requires manual intervention."""
    pass

class MaxLoopsExceeded(PipelineStop):
    """Raised when the maximum number of loops is reached."""
    pass

class NonTestEditsDetected(PipelineStop):
    """Raised when unauthorized file changes are detected."""
    pass

class PreflightFailed(PipelineStop):
    """Raised when preflight checks fail."""
    pass

@dataclass(frozen=True)
class PipelineState:
    plan_status: ReviewStatus = ReviewStatus.DRAFT
    implementation_status: Status = Status.NOT_STARTED
    validation_status: Status = Status.NOT_STARTED
    loop_count: int = 0
    last_action: str = ''
    requires_human_review: bool = False
    activity: str = ''

@dataclass(frozen=False)
class PipelineContext:
    runner: CommandRunner
    php_file: Path
    rel_path: str
    rel_noext: str
    plan: Path
    run_dir: Path
    start_at: str | int | None
    force: bool

    # Computed state (persisted in checkpoints)
    total_loops: int = 0
    test_exit_code: Optional[int] = None

    # Status tracking fields (for checkpoint persistence)
    plan_status: str = "DRAFT"
    implementation_status: str = "NOT_STARTED"
    validation_status: str = "NOT_STARTED"

    # Dynamic field storage for arbitrary loop slugs and iteration counters
    dynamic_fields: dict = field(default_factory=dict)

    # Configuration (CLI-configurable, not persisted in checkpoints)
    data_root: Optional[Path] = None
    strategic_max_loops: int = 2
    tactical_max_loops: int = 3

    analysis_file: Optional[Path] = None
    ignored_paths: list[str] = field(default_factory=list)

    # Optional log file overrides for testing/debugging
    unit_log_override: Optional[Path] = None
    kernel_log_override: Optional[Path] = None

    # Gating manager (replaces manual start_at clearing)
    gating: Optional[Any] = None

    def __post_init__(self):
        if self.ignored_paths is None:
            object.__setattr__(self, 'ignored_paths', [])

        # Rehydrate state from checkpoint if run_dir exists and start_at is set
        # This MUST happen before gating initialization so that rehydrated state
        # can influence what steps are considered "already run"
        if self.run_dir and self.start_at is not None:
            checkpoint_data = self._rehydrate_from_checkpoint_file()
            if checkpoint_data:
                self._rehydrate_from_checkpoint(checkpoint_data)

        # Initialize gating manager from start_at
        if self.gating is None and self.start_at is not None:
            from opencode_pipelines.core.gating import create_gating_manager_from_context
            object.__setattr__(self, 'gating', create_gating_manager_from_context(self.start_at))

    def _rehydrate_from_checkpoint(self, checkpoint_data: Dict[str, Any]) -> None:
        """Restore state from a loaded checkpoint.

This method merges checkpoint data back into the context after initialization when start_at is specified."""
        ctx_dict = checkpoint_data.get("context", checkpoint_data)

        # Restore core fields (convert strings back to Path where needed)
        if 'php_file' in ctx_dict:
            object.__setattr__(self, 'php_file', Path(ctx_dict['php_file']))

        if 'plan' in ctx_dict:
            object.__setattr__(self, 'plan', Path(ctx_dict['plan']))

        # Restore computed state values
        object.__setattr__(self, 'total_loops', ctx_dict.get('total_loops', 0))

        # Restore loop counters by setting them as attributes on this object
        dynamic_fields = ctx_dict.get('dynamic_fields', {})
        for attr_name, value in dynamic_fields.items():
            object.__setattr__(self, attr_name, value)

        # Restore status tracking fields
        if 'test_exit_code' in ctx_dict and ctx_dict['test_exit_code'] is not None:
            object.__setattr__(self, 'test_exit_code', int(ctx_dict['test_exit_code']))

        for field_name in ['plan_status', 'implementation_status', 'validation_status']:
            if field_name in ctx_dict and isinstance(ctx_dict[field_name], str):
                object.__setattr__(self, field_name, ctx_dict[field_name])

    def _rehydrate_from_checkpoint_file(self) -> Optional[Dict[str, Any]]:
        """Load checkpoint file and return deserialized data.

Returns the raw JSON structure for manual merging into context."""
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

            print(f"  ℹ️ Rehydrating from checkpoint: {checkpoint_file.metadata.created_at}")
            print(f"      Total loops: {checkpoint_file.total_loops}, Test exit code: {checkpoint_file.test_exit_code}")
            if loop_status:
                print(f"      Loop counters: [{loop_status}]")

            return checkpoint_file.to_dict()

        except Exception as e:
            print(f"  ⚠️ Checkpoint rehydration failed (non-fatal): {e}")
            import traceback
            traceback.print_exc()
            return None


# Add helper imports at module level for _rehydrate_from_checkpoint to work
from opencode_pipelines.core.checkpoint import StateCheckpoint, extract_loop_counters_from_context  # noqa: E402


class StepResult:
    """Wrapper for step execution results containing the updated context."""

    __slots__ = ('ctx',)

    def __init__(self, ctx: PipelineContext):
        self.ctx: PipelineContext = ctx


class BaseStep(ABC):
    """Abstract base class for all pipeline step types.

    This formalizes what a 'step' is in the pipeline system, providing a unified
    inheritance hierarchy that replaces the current mix of protocols and inline wrappers.
    """

    __slots__ = ('name', 'slug')

    name: str
    slug: str

    def __init__(self, name: str, slug: str):
        self.name = name
        self.slug = slug

    @abstractmethod
    def _execute(self, ctx: PipelineContext) -> StepResult:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            StepResult: Wrapper containing the updated context after execution
        """
        pass

    @abstractmethod
    def contains_slug(self, slug: str) -> bool:
        """Recursively check if this step or any nested steps contain the given slug.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this step or any nested steps
        """
        pass

    def should_run(self, ctx: PipelineContext) -> bool:
        """Determine if this step should run in the current context.

        This is an optional override for step-level gating logic. Defaults to True.
        Override in subclasses to add custom conditions.

        Args:
            ctx: The current pipeline context

        Returns:
            True if the step should execute, False otherwise
        """
        return True


def gate(start_at: Optional[str], step_slug: str, step_slugs: list[str]) -> bool:
    """Returns True if the step should run given the starting point."""
    if start_at is None:
        return True
    if isinstance(start_at, int):
        # Treat as index
        if start_at < 0:
            return True
        try:
            current_index = step_slugs.index(step_slug)
            return current_index >= start_at
        except ValueError:
            return True
    if start_at not in step_slugs:
        # If the start_at is not in this sequence, it might be in a subsequent sequence
        # or it might have already passed.
        # But for this sequence, if it's not here, we shouldn't just run everything.
        return False
    return step_slugs.index(step_slug) >= step_slugs.index(start_at)


@dataclass(frozen=False)
class LoopIterationContext:
    """Local context for loop iterations that reduces global state pollution.

    This class encapsulates iteration-specific state so that steps inside
    loops don't need to modify the global PipelineContext for loop tracking.

    Attributes:
        iteration_count: Current iteration number (1-indexed)
        is_retry: True if this is a retry iteration (iteration > 1)
        max_retries: Maximum allowed retries for this loop
    """

    iteration_count: int = 0
    is_retry: bool = False
    max_retries: int = 0

    def increment(self) -> 'LoopIterationContext':
        """Return a new context with incremented iteration count.

        Returns:
            New LoopIterationContext instance with iteration_count + 1
        """
        return LoopIterationContext(
            iteration_count=self.iteration_count + 1,
            is_retry=self.iteration_count >= 1,
            max_retries=self.max_retries
        )


@dataclass(frozen=False)
class SimpleStep(BaseStep):
    """A simple step that wraps a callable function.

    This provides backward compatibility with the old Step API while using
    the new BaseStep inheritance hierarchy.

    Attributes:
        name: Human-readable name for the step
        slug: Machine-readable identifier
        fn: Callable that executes the step logic
        child_slugs: Optional list of nested slugs for gating
    """

    fn: Callable[[PipelineContext], PipelineContext]
    child_slugs: list[str] = field(default_factory=list)

    def __init__(
        self,
        name: str,
        slug: str,
        fn: Callable[[PipelineContext], PipelineContext],
        child_slugs: Optional[list[str]] = None
    ):
        super().__init__(name=name, slug=slug)
        self.fn = fn
        self.child_slugs = child_slugs or []

    def _execute(self, ctx: PipelineContext) -> StepResult:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            StepResult containing the updated context
        """
        new_ctx = self.fn(ctx)
        return StepResult(new_ctx)

    def contains_slug(self, slug: str) -> bool:
        """Check if this step's slug or child slugs match."""
        return self.slug == slug or slug in self.child_slugs


@dataclass(frozen=False)
class CompositeStep(BaseStep):
    """Abstract base class for steps that contain other steps.

    Implements the composite pattern, allowing sequences and loops to be
    treated uniformly with simple steps.
    """

    def __init__(self, name: str = "CompositeStep", slug: str = "composite"):
        super().__init__(name=name, slug=slug)
        self.steps: list[BaseStep] = []

    # Note: Concrete implementations define their own add() signatures
    # This is intentionally left unimplemented as an abstract marker

    def contains_slug(self, slug: str) -> bool:
        """Recursively check all child steps for the slug."""
        return any(step.contains_slug(slug) for step in self.steps)


@dataclass(frozen=False)
class LoopSequence(CompositeStep):
    """A loop that repeats a sequence of steps based on a condition.

    This class formalizes the loop pattern that was previously implemented
    via manual while-loops in QAPipeline. By making loops first-class citizens
    in the blueprint, we enable:

    - Consistent gating behavior across all loop types
    - Better testability of loop logic
    - Clear separation between loop definition and execution

    Attributes:
        name: Human-readable name for the loop (e.g., "Tactical Loop")
        slug: Machine-readable identifier for gating purposes (required)
        max_loops: Maximum iterations allowed (default: 1, runs once unless >1)
        condition: Callable that determines if loop should continue early
        description: Optional metadata for debugging/logging
    """

    name: str
    slug: str
    max_loops: int = 1
    condition: Callable[[PipelineContext], bool] | None = None
    description: Optional[str] = None

    def __post_init__(self):
        """Ensure max_loops has minimum value of 1."""
        if self.max_loops is None or self.max_loops < 1:
            object.__setattr__(self, 'max_loops', 1)

    def __init__(
        self,
        name: str,
        slug: str,
        max_loops: int = 1,
        condition: Callable[[PipelineContext], bool] | None = None,
        steps: Optional[Union['StepSequence', list['BaseStep']]] = None,
        description: Optional[str] = None
    ):
        super().__init__(name=name, slug=slug)
        self.name = name
        self.slug = slug
        self.max_loops = max_loops if max_loops is not None else 1
        self.condition = condition
        self.description = description

        # Add initial steps if provided
        if steps is not None:
            if isinstance(steps, StepSequence):
                for step in steps.steps:
                    self.add(step)
            elif isinstance(steps, list):
                for step in steps:
                    self.add(step)

    def should_run(self, ctx: PipelineContext) -> bool:
        """Determine if this loop should execute based on current state.

        Uses dynamic attribute pattern to check iteration count against max_loops.
        """
        safe_slug = self.slug.replace('-', '_')
        iteration_attr = f"{safe_slug}_iteration"
        max_attr = f"max_{safe_slug}_loops"

        # Get current iteration (0 if not set)
        current_iteration = getattr(ctx, iteration_attr, 0)

        # Get configured max (use loop's max_loops as default if not in context)
        configured_max = getattr(ctx, max_attr, self.max_loops)

        return current_iteration < configured_max

    def add(self, step: BaseStep) -> 'LoopSequence':
        """Add a step to this loop's sequence."""
        self.steps.append(step)
        return self

    def contains_slug(self, slug: str) -> bool:
        """Recursively check if this loop or any nested steps contain the slug."""
        # Check if loop's own slug matches first
        if self.slug == slug:
            return True
        # Then recursively check inner sequence and all its children
        for step in self.steps:
            if hasattr(step, 'contains_slug'):
                try:
                    if step.contains_slug(slug):
                        return True
                except Exception:
                    pass
        return False

    def _execute(self, ctx: PipelineContext) -> StepResult:
        """Internal execution method. Called by executor or standalone runners.

        DEPRECATED: This method is kept for backward compatibility but should not be used directly.
        Use PipelineExecutor.execute() instead which properly handles loop iteration logic.

        Args:
            ctx: The current pipeline context

        Returns:
            StepResult containing updated context after all iterations complete
        """
        from opencode_pipelines.core.executor import PipelineExecutor

        executor = PipelineExecutor()
        result_ctx = executor.execute(self, ctx)
        return StepResult(result_ctx)


# Backward compatibility wrapper classes for StepSequence.add() method
class _SequenceStepWrapper(BaseStep):
    """Wrapper for nested sequences (backward compatible with old API)."""

    def __init__(self, name: str, slug: str, seq: 'StepSequence', child_slugs: Optional[list[str]] = None):
        super().__init__(name=name, slug=slug)
        self.seq = seq
        self.child_slugs = child_slugs or []

    def _execute(self, ctx: PipelineContext) -> StepResult:
        return self.seq._execute(ctx)

    def contains_slug(self, slug: str) -> bool:
        """Check if this wrapper's slug or child slugs match, or search in nested sequence."""
        if self.slug == slug or slug in self.child_slugs:
            return True
        return self.seq.contains_slug(slug)


def _create_sequence_wrapper(name: str, slug: str, seq: 'StepSequence', child_slugs: Optional[list[str]] = None) -> BaseStep:
    """Create a wrapped sequence for backward compatibility."""
    return _SequenceStepWrapper(name=name, slug=slug, seq=seq, child_slugs=child_slugs)


class StepSequence(CompositeStep):
    """A sequence of steps to be run in order. Pure data container (no execution logic)."""

    def __init__(self, start_at: Optional[str | int] = None):
        super().__init__(name="StepSequence", slug="sequence")
        self.start_at = start_at
        self.steps: list[BaseStep] = []

    # Backward compatibility: old add() signature for existing code
    def add(self, slug: str, name: str, fn: Union[Callable[[PipelineContext], PipelineContext], 'StepSequence'], child_slugs: Optional[list[str]] = None) -> 'StepSequence':
        """Add a step to the sequence (backward compatible with old API).

        Args:
            slug: The slug identifier for this step
            name: Human-readable name
            fn: Either a callable or nested StepSequence
            child_slugs: Optional list of child slugs for gating

        Returns:
            self for method chaining
        """
        if isinstance(fn, StepSequence):
            # Wrap nested sequence with metadata
            wrapped = _create_sequence_wrapper(name, slug, fn, child_slugs)
            self.steps.append(wrapped)
        else:
            step = SimpleStep(name=name, slug=slug, fn=fn, child_slugs=child_slugs or [])
            self.steps.append(step)

        return self

    # New clean API for programmatic construction
    def add_step(self, name: str, slug: str, fn: Callable[[PipelineContext], PipelineContext]) -> 'StepSequence':
        """Convenience method to add a SimpleStep."""
        step = SimpleStep(name=name, slug=slug, fn=fn)
        self.steps.append(step)
        return self

    def add_sequence(self, sequence: 'StepSequence') -> 'StepSequence':
        """Convenience method to nest another sequence."""
        self.steps.append(sequence)
        return self

    def contains_slug(self, slug: str) -> bool:
        for step in self.steps:
             if step.contains_slug(slug):
                 return True
        return False

    def _execute(self, ctx: PipelineContext) -> StepResult:
        """Internal execution method. Called by executor or standalone runners.

        DEPRECATED: This method will be removed in a future refactor when all
        callers are migrated to use PipelineExecutor.execute().
        Keep for backward compatibility with __main__ test runners.
        """
        effective_start_at = self.start_at
        if effective_start_at is None and ctx.start_at is not None:
             effective_start_at = ctx.start_at

        has_started = (effective_start_at is None)

        # Special case: if effective_start_at is an index
        if isinstance(effective_start_at, int):
            for i, step in enumerate(self.steps):
                if i >= effective_start_at:
                    result = step._execute(ctx)
                    ctx = result.ctx
            return StepResult(ctx)

        for step in self.steps:
            # Skip steps until we reach start_at
            if not has_started:
                if effective_start_at is not None and step.slug == effective_start_at:
                    has_started = True
                elif effective_start_at is not None and step.contains_slug(effective_start_at):
                    # It's inside this step (which is probably a nested sequence or loop)
                    result = step._execute(ctx)
                    ctx = result.ctx
                    has_started = True
                    continue
                else:
                    # Skip this step
                    continue

            # If we reach here, we are either at or after the start_at step
            result = step._execute(ctx)
            ctx = result.ctx

            # Clear start_at if it matches effective_start_at (exact match reached)
            if effective_start_at is not None and ctx.start_at == effective_start_at:
                ctx = replace(ctx, start_at=None)

            # Also clear if nested execution already cleared it
            elif effective_start_at is not None and ctx.start_at is None:
                # Nested execution handled it - this is fine
                pass

        return StepResult(ctx)


class PlanFile:
    def __init__(self, path: Path):
        self.path = path

    def read_state(self) -> PipelineState:
        """Parses the markdown file to extract PipelineState."""
        if not self.path.exists():
            return PipelineState()

        content = self.path.read_text(encoding="utf-8")

        def extract(key: str) -> str:
            for line in content.splitlines():
                # Flexible match: key might be preceded by list markers and whitespace
                # e.g. "  - Implementation status: `COMPLETE`"
                if key in line and ":" in line:
                    _, _, value = line.partition(":")
                    # Strip markdown formatting and surrounding whitespace
                    # We strip characters individually from both ends
                    val = value.strip().strip("`").strip("*").strip("_").strip("~").strip()
                    # Grab first word to ignore trailing comments or punctuation
                    word = val.split()[0] if val else ""
                    # If the word itself still has trailing markdown markers (like ` or *)
                    # we strip them again.
                    word = word.strip("`").strip("*").strip("_").strip("~")
                    return word
            return ""

        plan_status = ReviewStatus.DRAFT
        plan_status_str = extract("Plan status")
        if plan_status_str:
            try:
                plan_status = ReviewStatus(plan_status_str)
            except ValueError:
                pass

        implementation_status = Status.NOT_STARTED
        impl_status_str = extract("Implementation status")
        if impl_status_str:
            try:
                implementation_status = Status(impl_status_str)
            except ValueError:
                pass

        validation_status = Status.NOT_STARTED
        val_status_str = extract("Validation status")
        if val_status_str:
            try:
                validation_status = Status(val_status_str)
            except ValueError:
                pass

        loop_count = 0
        loop_count_str = extract("Loop count")
        if loop_count_str.isdigit():
            loop_count = int(loop_count_str)

        last_action = extract("Last action")

        human_review_str = extract("Requires human review")
        requires_human_review = (human_review_str.upper() == "YES")

        activity = self.read_activity()

        return PipelineState(
            plan_status=plan_status,
            implementation_status=implementation_status,
            validation_status=validation_status,
            loop_count=loop_count,
            last_action=last_action,
            requires_human_review=requires_human_review,
            activity=activity
        )

    def write_state(self, state: PipelineState) -> None:
        """Updates the markdown file with the given PipelineState."""
        if not self.path.exists():
            # If it doesn't exist, we might want to create a template,
            # but for now let's mirror existing behavior which expects it to exist
            # or be created by the planner.
            return

        content = self.path.read_text(encoding="utf-8")
        lines = content.splitlines(keepends=True)
        updated_lines = []

        mapping = {
            "Plan status": f"`{state.plan_status.value}`",
            "Implementation status": f"`{state.implementation_status.value}`",
            "Validation status": f"`{state.validation_status.value}`",
            "Loop count": str(state.loop_count),
            "Last action": state.last_action,
            "Requires human review": "`YES`" if state.requires_human_review else "`NO`"
        }

        for line in lines:
            found = False
            for key, value in mapping.items():
                if key in line and ":" in line:
                    prefix, _, _ = line.partition(":")
                    updated_lines.append(f"{prefix}: {value}\n")
                    found = True
                    break
            if not found:
                updated_lines.append(line)

        self.path.write_text("".join(updated_lines), encoding="utf-8")

    def read_activity(self) -> str:
        """Extracts the Activity Log section for context."""
        if not self.path.exists():
            return ""
        text = self.path.read_text(encoding="utf-8")
        in_log = False
        log_lines = []
        for line in text.splitlines():
            if "## Activity Log" in line:
                in_log = True
                continue
            if in_log:
                if line.strip() == "---":
                    break
                log_lines.append(line)
        return "\n".join(log_lines).strip()

    def append_activity(self, message: str) -> None:
        """Appends a timestamped entry to the Activity Log."""
        if not self.path.exists():
            return
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"- {ts} — {message}"
        text = self.path.read_text(encoding="utf-8")
        if "## Activity Log" in text:
            # Ensure we insert it after the header and potentially before existing entries
            # To match the logic in step_plan (if it expects newest first), but standard append_activity
            # in plan.py was doing:
            # text = text.replace("## Activity Log", f"## Activity Log\n{entry}", 1)
            # which inserts it at the TOP of the activity log section.
            text = text.replace(
                "## Activity Log",
                f"## Activity Log\n{entry}",
                1,
            )
            self.path.write_text(text, encoding="utf-8")

    def record_action(self, agent_slug: str, log_message: str, **state_overrides: any) -> None:
        """
        Robustly records an orchestrator action.
        Updates 'Last action', 'Loop count' (if provided), and appends to 'Activity Log'.
        """
        state = self.read_state()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Update last_action automatically
        updates = {
            "last_action": f"{agent_slug}-orchestrator — {ts}",
            **state_overrides
        }
        state = replace(state, **updates)

        self.write_state(state)
        self.append_activity(log_message)

    def validate(self) -> bool:
        """Return True if the plan file exists, has >=10 lines, and contains '## Pipeline State'."""
        if not self.path.exists():
            return False
        text = self.path.read_text(encoding="utf-8")
        if len(text.splitlines()) < 10:
            return False
        if "## Pipeline State" not in text:
            return False
        return True


def validate_plan_detailed(plan: Path) -> tuple[bool, list[str]]:
    """
    Validate a testing plan file for structural and semantic correctness.
    Returns (is_valid, list_of_failure_reasons).

    Checks performed:
      - File existence and minimum length
      - Required sections present
      - Pipeline State fields populated
      - At least one checklist item (not a blank template)
      - Summary gap count present
      - No planner refusal / conversational filler text
      - Plan references its own source class name
    """
    failures = []

    if not plan.exists():
        return False, ["Plan file does not exist"]

    text = plan.read_text(encoding="utf-8")
    lines = text.splitlines()

    # Minimum length
    if len(lines) < 10:
        failures.append(f"Plan too short: {len(lines)} lines (minimum 10)")

    # Required sections
    for section in ("## Pipeline State", "## Summary", "## Activity Log"):
        if section not in text:
            failures.append(f"Missing required section: '{section}'")

    # Pipeline State fields are populated
    for pattern in (
        r"Plan status:\s*`\w+`",
        r"Implementation status:\s*`\w+`",
        r"Validation status:\s*`\w+`",
        r"Loop count:\s*\d+",
        r"Last action:\s*`?\w+`?",
    ):
        if not re.search(pattern, text):
            failures.append(f"Pipeline State missing or malformed field matching: {pattern}")

    # Must have at least one checklist item — catches blank templates
    if not re.search(r"- \[[ xs]\]", text):
        failures.append("No checklist items found — plan appears to be an unfilled template")

    # Summary gap count must be present
    summary_match = re.search(r"Total gaps identified:\s*(\d+)", text)
    if not summary_match:
        failures.append("Summary is missing 'Total gaps identified' count")
    elif int(summary_match.group(1)) == 0:
        has_existing_tests = (
            re.search(r"- \[[x]\]", text, re.IGNORECASE) is not None
            or re.search(r"### Existing Tests\s*\n(?!.*None identified)", text) is not None
        )
        if not has_existing_tests:
            failures.append(
                "Summary reports 0 gaps and no existing tests were identified — "
                "verify the planner did not skip analysis"
            )

    # Detect planner refusals / conversational filler text written into the plan file
    refusal_patterns = [
        r"(?i)i cannot assist",
        r"(?i)i(?:'m| am) sorry",
        r"(?i)here is (?:the|your) plan",
        r"(?i)would you like me to",
        r"(?i)as an ai",
    ]
    for pattern in refusal_patterns:
        if re.search(pattern, text):
            failures.append(
                f"Plan contains conversational or refusal text matching pattern: {pattern}"
            )

    # Plan must reference its own source class name
    # If this is a snapshot (e.g., plan-snapshot-planned.md), the stem is not the class name.
    # Snapshots are always stored in a directory named after the class (no extension).
    class_stem = plan.stem.replace(".testing-plan", "")
    is_snapshot = class_stem.startswith("plan-snapshot-")

    if is_snapshot:
        # For snapshots, we check the parent directory name as the class name
        # snapshots are at <DATA_ROOT>/runs/<class_noext>/<timestamp>/plan-snapshot-<label>.md
        # so plan.parent.parent.name should be the class name.
        # But in some tests, it might be different.
        class_name = plan.parent.parent.name
        # If class_name is 'runs' or empty or looks like a temp dir, we might be in a different structure
        is_temp_dir = "pytest" in class_name or "tmp" in class_name
        if class_name and class_name != "runs" and not is_temp_dir and class_name not in text:
             failures.append(
                f"Snapshot does not appear to reference its source class '{class_name}' (from parent dir)"
            )
    elif class_stem and class_stem not in text:
        failures.append(
            f"Plan does not appear to reference its source class '{class_stem}'"
        )

    return len(failures) == 0, failures


def plan_is_complete(plan: Path) -> bool:
    """
    Check if the plan has reached ALL_PASSED state.
    Returns True if the plan status is ALL_PASSED.
    """
    try:
        pf = PlanFile(plan)
        state = pf.read_state()
        return (state.implementation_status == Status.ALL_PASSED and
                state.validation_status == Status.ALL_PASSED)
    except Exception:
        return False


def snapshot_plan(plan: Path, run_dir: Path, label: str) -> None:
    if not plan.exists():
        return
    snapshot = run_dir / f"plan-snapshot-{label}.md"
    shutil.copy2(plan, snapshot)


class BasePipeline:
    """Base class for all pipeline implementations that provides common functionality."""

    def __init__(self, registry: PipelineRegistryInterface = None, config: 'PipelineConfiguration' = None):
        from .pipeline_configuration import PipelineConfiguration
        self.registry = registry or PipelineRegistry()
        self.config = config or PipelineConfiguration("generic", [], {}, {})
        self.context = None

    def register_step(self, step: PipelineStepInterface) -> None:
        """Register a step with the pipeline."""
        self.registry.register_step(step)

    def run_pipeline(self, context: 'PipelineContext') -> None:
        """Run the pipeline using registered steps."""
        # This is a generic implementation that can be overridden by specific pipeline types
        raise NotImplementedError("Subclasses must implement run_pipeline method")

    def get_step(self, slug: str) -> Optional[PipelineStepInterface]:
        """Get a registered step by slug."""
        return self.registry.get_step(slug)

    def get_all_steps(self) -> list[PipelineStepInterface]:
        """Get all registered steps."""
        return self.registry.get_all_steps()

    def set_config(self, config: 'PipelineConfiguration') -> None:
        """Set the pipeline configuration."""
        self.config = config


# ── Git / Diff Helpers ────────────────────────────────────────────────────────

def in_git_repo(runner: CommandRunner) -> bool:
    """Return True if the project root is inside a git repository."""
    if not shutil.which("git"):
        return False
    ec = runner.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
    )
    return ec == 0


def _module_root_from_rel(rel_path: str) -> str:
    """Extract web/modules/custom/<module> from a relative path, or fall back to dirname."""
    m = re.match(r"(web/modules/custom/[^/]+)/.*", rel_path)
    if m:
        return m.group(1)
    return str(Path(rel_path).parent)


def _git_changed_files(scope: str, runner: CommandRunner) -> list[str]:
    result = runner.run_captured(
        ["git", "ls-files", "--modified", "--others", "--exclude-standard", scope]
    )
    return [f for f in result.stdout.splitlines() if f]


def enforce_tests_only_diff(ctx: PipelineContext) -> bool:
    """
    Fail if non-test files were modified within the module root.
    Returns True if clean, False if disallowed changes detected.
    """
    if not in_git_repo(ctx.runner):
        print("ℹ️  Not a git repo (or git missing) — skipping diff gate.")
        return True

    module_root = _module_root_from_rel(ctx.rel_path)
    changed = _git_changed_files(module_root, ctx.runner)

    if not changed:
        print(f"ℹ️  No unpermitted file changes detected in module root: {module_root}")
        return True

    bad = []
    for f in changed:
        # Ignore paths specifically ignored by this pipeline context
        is_ignored = False
        for ignored_path in ctx.ignored_paths:
            if f.startswith(ignored_path):
                is_ignored = True
                break
        if is_ignored:
            continue

        if f.startswith(".opencode/"):
            continue
        if f in (".gitignore", "composer.json", "composer.lock"):
            continue
        if "/tests/" in f or "/Tests/" in f or f.endswith("Test.php"):
            continue
        bad.append(f)

    if bad:
        print(f"⛔  Diff gate failed: non-test files were modified in {module_root}:")
        for f in bad:
            print(f"  - {f}")
        log_msg = ", ".join(bad)
        PlanFile(ctx.plan).append_activity(f"Orchestrator: Diff Gate failed (non-test files modified: {log_msg})")
        return False

    return True
