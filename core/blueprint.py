# This file acts as the Core Domain Model and Utility Library for the pipeline's planning and state management. It defines the "source of truth" for how a pipeline progresses and how plan files should be handled.

from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
import shutil
import re
import os
from datetime import datetime
from typing import Protocol, Iterable, Callable, Optional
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

@dataclass
class PipelineContext:
    runner: CommandRunner
    php_file: Path
    rel_path: str
    rel_noext: str
    plan: Path
    run_dir: Path
    max_strategic_loops: int
    max_tactical_retries: int
    start_at: str | int | None
    force: bool

    analysis_file: Path | None = None

    strategic_loop: int = 0
    tactical_loop: int = 0
    total_loops: int = 0
    test_exit_code: int | None = None


class StepResult:
    def __init__(self, ctx: PipelineContext):
        self.ctx = ctx


class Step(Protocol):
    id: int
    name: str
    slug: str

    def should_run(self, ctx: 'PipelineContext') -> bool: ...

    def run(self, ctx: 'PipelineContext') -> 'StepResult': ...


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
        return True
    return step_slugs.index(step_slug) >= step_slugs.index(start_at)


class SimpleStep:
    def __init__(self, name: str, slug: str, fn: Callable[[PipelineContext], PipelineContext]):
        self.name = name
        self.slug = slug
        self.fn = fn

    def run(self, ctx: PipelineContext) -> StepResult:
        return StepResult(self.fn(ctx))


class StepSequence:
    def __init__(self, start_at: str | None = None):
        self.steps: list[SimpleStep | 'StepSequence'] = []
        self.start_at = start_at
        self.slug = "sequence"

    def add(self, slug: str, name: str, fn: Callable[[PipelineContext], PipelineContext] | 'StepSequence') -> 'StepSequence':
        if isinstance(fn, StepSequence):
            # We don't really need a slug/name for the internal storage if it's a StepSequence,
            # but for consistency we wrap it or just store it.
            # Let's wrap it in a SimpleStep that runs it.
            step_fn = lambda ctx: fn.run(ctx)
            step = SimpleStep(name=name, slug=slug, fn=step_fn)
        else:
            step = SimpleStep(name=name, slug=slug, fn=fn)

        self.steps.append(step)
        return self

    def add_loop(self, slug: str, name: str, fn: Callable[[PipelineContext], PipelineContext] | 'StepSequence', condition: Callable[[PipelineContext], bool], max_retries_attr: str) -> 'StepSequence':
        """Adds a looping step that repeats as long as condition is true and retries < max_retries."""
        def loop_fn(ctx: PipelineContext) -> PipelineContext:
            max_retries = getattr(ctx, max_retries_attr, 0)

            # Reset tactical_loop when entering a tactical loop from outside if we want,
            # but orchestrator usually handles this.

            while condition(ctx):
                current_retry = getattr(ctx, "tactical_loop", 0) # Assuming tactical_loop for now
                if current_retry >= max_retries:
                     print(f"    ⚠️  Max retries ({max_retries}) reached for '{name}'.")
                     break

                if isinstance(fn, StepSequence):
                    ctx = fn.run(ctx)
                else:
                    ctx = fn(ctx)
            return ctx

        step = SimpleStep(name=name, slug=slug, fn=loop_fn)
        self.steps.append(step)
        return self

    def run(self, ctx: PipelineContext) -> PipelineContext:
        # Flatten slugs for gating
        all_slugs = []
        for step in self.steps:
            all_slugs.append(step.slug)

        # If start_at is not in this sequence, but we have a tactical loop,
        # we might need to decide if we should run the tactical loop.
        # Hardcoded check for 'tactical' slug if any of its internal slugs are start_at.
        tactical_slugs = ['implement', 'run_tests', 'validate']
        effective_start_at = self.start_at
        if self.start_at in tactical_slugs and 'tactical' in all_slugs:
            effective_start_at = 'tactical'

        for step in self.steps:
            if gate(effective_start_at, step.slug, all_slugs):
                ctx = step.run(ctx).ctx
        return ctx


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


def enforce_tests_only_diff(rel_path: str, plan: Path, runner: CommandRunner) -> bool:
    """
    Fail if non-test files were modified within the module root.
    Returns True if clean, False if disallowed changes detected.
    """
    if not in_git_repo(runner):
        print("ℹ️  Not a git repo (or git missing) — skipping diff gate.")
        return True

    module_root = _module_root_from_rel(rel_path)
    changed = _git_changed_files(module_root, runner)

    if not changed:
        print(f"ℹ️  No unpermitted file changes detected in module root: {module_root}")
        return True

    bad = []
    for f in changed:
        if f.startswith(".opencode/data/qa/"):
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
        PlanFile(plan).append_activity(f"Orchestrator: Diff Gate failed (non-test files modified: {log_msg})")
        return False

    return True
