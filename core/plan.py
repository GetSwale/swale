# This file acts as the Core Domain Model and Utility Library for the pipeline's planning and state management. It defines the "source of truth" for how a pipeline progresses and how plan files should be handled.

from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path
import shutil
import re
import os
from datetime import datetime
from typing import Protocol, Iterable, Callable
from .runner import CommandRunner

class Status(str, Enum):
    NOT_STARTED = 'NOT_STARTED'
    IN_PROGRESS = 'IN_PROGRESS'
    COMPLETE = 'COMPLETE'
    ALL_PASSED = 'ALL_PASSED'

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
    start_at: int | str | None
    force: bool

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

    def should_run(self, ctx: PipelineContext) -> bool: ...

    def run(self, ctx: PipelineContext) -> StepResult: ...

def gate(start_at: int | str | None, step_id: int, step_slug: str) -> bool:
    if start_at is None:
        return True
    if isinstance(start_at, int):
        return start_at <= step_id
    return False # Semantic gating will be handled by the sequence mapping

class SimpleStep:
    def __init__(self, id: int, name: str, slug: str, fn: Callable[[PipelineContext], PipelineContext]):
        self.id = id
        self.name = name
        self.slug = slug
        self.fn = fn

    def should_run(self, ctx: PipelineContext) -> bool:
        return gate(ctx.start_at, self.id, self.slug)

    def run(self, ctx: PipelineContext) -> StepResult:
        return StepResult(self.fn(ctx))

class StepSequence:
    def __init__(self, start_at: int | str | None = None):
        self.steps: list[SimpleStep] = []
        self.start_at = start_at
        self._counter = 0
        self._slug_map: dict[str, int] = {}

    def add(self, slug: str, name: str, fn: Callable[[PipelineContext], PipelineContext]) -> 'StepSequence':
        step_id = self._counter
        step = SimpleStep(id=step_id, name=name, slug=slug, fn=fn)
        self.steps.append(step)
        self._slug_map[slug] = step_id
        self._counter += 1
        return self

    def run(self, ctx: PipelineContext) -> PipelineContext:
        effective_start_at = self.start_at
        if isinstance(self.start_at, str):
            effective_start_at = self._slug_map.get(self.start_at, 0)

        ctx = replace(ctx, start_at=effective_start_at)
        return run_steps(ctx, self.steps)

def run_steps(ctx: PipelineContext, steps: Iterable[Step]) -> PipelineContext:
    for step in steps:
        if step.should_run(ctx):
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
                if key in line and ":" in line:
                    _, _, value = line.partition(":")
                    return value.strip().strip("`").strip("*").strip()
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

        return PipelineState(
            plan_status=plan_status,
            implementation_status=implementation_status,
            validation_status=validation_status,
            loop_count=loop_count,
            last_action=last_action,
            requires_human_review=requires_human_review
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


