from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import re
from datetime import datetime

class Status(str, Enum):
    NOT_STARTED = 'NOT_STARTED'
    IN_PROGRESS = 'IN_PROGRESS'
    COMPLETE = 'COMPLETE'
    ALL_PASSED = 'ALL_PASSED'

class ReviewStatus(str, Enum):
    DRAFT = 'DRAFT'
    REVIEW_COMPLETE = 'REVIEW_COMPLETE'

@dataclass
class PipelineState:
    plan_status: ReviewStatus = ReviewStatus.DRAFT
    implementation_status: Status = Status.NOT_STARTED
    validation_status: Status = Status.NOT_STARTED
    loop_count: int = 0
    last_action: str = ''
    requires_human_review: bool = False

    # LIBRARY UPGRADE: replace @dataclass with pydantic.BaseModel
    # Gets: validation, JSON export, schema docs, Field() constraints
    # from pydantic import BaseModel, Field
    # class PipelineState(BaseModel):
    #     plan_status: ReviewStatus = ReviewStatus.DRAFT
    #     ...

class PlanFile:
    def __init__(self, path: Path):
        self.path = path

    def read_state(self) -> PipelineState:
        """Parses the markdown file to extract PipelineState."""
        if not self.path.exists():
            return PipelineState()

        content = self.path.read_text(encoding="utf-8")
        state = PipelineState()

        def extract(key: str) -> str:
            for line in content.splitlines():
                if key in line and ":" in line:
                    _, _, value = line.partition(":")
                    return value.strip().strip("`").strip("*").strip()
            return ""

        plan_status_str = extract("Plan status")
        if plan_status_str:
            try:
                state.plan_status = ReviewStatus(plan_status_str)
            except ValueError:
                pass

        impl_status_str = extract("Implementation status")
        if impl_status_str:
            try:
                state.implementation_status = Status(impl_status_str)
            except ValueError:
                pass

        val_status_str = extract("Validation status")
        if val_status_str:
            try:
                state.validation_status = Status(val_status_str)
            except ValueError:
                pass

        loop_count_str = extract("Loop count")
        if loop_count_str.isdigit():
            state.loop_count = int(loop_count_str)

        state.last_action = extract("Last action")

        human_review_str = extract("Requires human review")
        state.requires_human_review = (human_review_str.upper() == "YES")

        return state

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

    def append_activity(self, message: str) -> None:
        """Appends a timestamped entry to the Activity Log."""
        if not self.path.exists():
            return
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"- {ts} — {message}"
        text = self.path.read_text(encoding="utf-8")
        if "## Activity Log" in text:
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
