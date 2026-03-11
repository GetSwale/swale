# Plan File Management

"""Domain layer: Plan file I/O operations and state management."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from opencode_pipelines.core.plan.schema import StateSchema


# Import PipelineState at module level to avoid circular dependency issues
from opencode_pipelines.core.models import (
    ImplementationStatus,
    PlanStatus,
    ValidationStatus,
)
from opencode_pipelines.core.models.models import PipelineState


class PlanFile:
    """Manages reading and writing pipeline state from markdown plan files.

    This class provides I/O operations for the markdown-based plan format.
    It handles parsing of the "## Pipeline State" section, updating status
    fields, and managing the activity log based on a StateSchema.

    Attributes:
        path: Path to the markdown plan file
        schema: Schema defining how to map markdown fields to state
    """

    def __init__(self, path: Path, schema: StateSchema | None = None) -> None:
        from opencode_pipelines.core.plan.schema import DefaultSchema

        self.path = path
        self.schema = schema or DefaultSchema()

    def read_state(self) -> PipelineState:
        """Parses the markdown file to extract PipelineState.

        Reads the "## Pipeline State" section and extracts all status fields,
        loop counters, and activity information using the configured schema.
        Returns default state if file doesn't exist or is malformed.

        Returns:
            PipelineState with values extracted from plan file
        """
        if not self.path.exists():
            from opencode_pipelines.core.models import (
                ImplementationStatus,
                PlanStatus,
                ValidationStatus,
            )

            return PipelineState(
                plan_status=PlanStatus.DRAFT,
                implementation_status=ImplementationStatus.NOT_STARTED,
                validation_status=ValidationStatus.NOT_STARTED,
            )

        content = self.path.read_text(encoding="utf-8")

        def extract(key: str) -> str:
            for line in content.splitlines():
                # Flexible match: key might be preceded by list markers and whitespace
                # e.g. "  - Implementation status: `COMPLETE`"
                if key in line and ":" in line:
                    _, _, value = line.partition(":")
                    # Strip markdown formatting and surrounding whitespace
                    val = (
                        value.strip()
                        .strip("`")
                        .strip("*")
                        .strip("_")
                        .strip("~")
                        .strip()
                    )
                    # Grab first word to ignore trailing comments or punctuation
                    word = val.split()[0] if val else ""
                    # If the word itself still has trailing markdown markers (like ` or *)
                    # we strip them again.
                    return word.strip("`").strip("*").strip("_").strip("~")
            return ""

        mapping = self.schema.field_mapping

        # Build state dict dynamically from schema mapping
        state_kwargs: dict[str, object] = {}

        from opencode_pipelines.core.models import (
            ImplementationStatus,
            PipelineState,
            PlanStatus,
            ValidationStatus,
        )

        # Plan status
        plan_status: PlanStatus = PlanStatus.DRAFT
        plan_status_str = extract(mapping.get("plan_status", "Plan status"))
        if plan_status_str:
            try:
                plan_status = PlanStatus(plan_status_str)
            except ValueError:
                pass

        # Implementation status
        impl_status_str = extract(
            mapping.get("implementation_status", "Implementation status")
        )
        implementation_status: ImplementationStatus = (
            ImplementationStatus(impl_status_str)
            if impl_status_str
            else ImplementationStatus.NOT_STARTED
        )

        # Validation status
        val_status_str = extract(mapping.get("validation_status", "Validation status"))
        validation_status: ValidationStatus = (
            ValidationStatus(val_status_str)
            if val_status_str
            else ValidationStatus.NOT_STARTED
        )

        # Loop count
        loop_count: int = 0
        loop_count_str = extract(mapping.get("loop_count", "Loop count"))
        if loop_count_str.isdigit():
            loop_count = int(loop_count_str)

        # Last action
        last_action: str = extract(mapping.get("last_action", "Last action"))

        # Requires human review
        human_review_str = extract(
            mapping.get("requires_human_review", "Requires human review")
        )
        requires_human_review: bool = human_review_str.upper() == "YES"

        # Activity log (always read, not part of field_mapping)
        activity_val = self.read_activity()

        # Build PipelineState with explicit keyword arguments
        return PipelineState(
            plan_status=plan_status,
            implementation_status=implementation_status,
            validation_status=validation_status,
            loop_count=loop_count,
            last_action=last_action,
            requires_human_review=requires_human_review,
            activity=activity_val,
        )

    def write_state(self, state: PipelineState) -> None:
        """Updates the markdown file with the given PipelineState.

        Updates the "## Pipeline State" section in-place without modifying
        other sections of the file. Does nothing if file doesn't exist.

        Args:
            state: The PipelineState to write to the plan file
        """
        if not self.path.exists():
            # If it doesn't exist, we might want to create a template,
            # but for now let's mirror existing behavior which expects it to exist
            # or be created by the planner.
            return

        content = self.path.read_text(encoding="utf-8")
        lines = content.splitlines(keepends=True)
        updated_lines = []

        mapping = self.schema.field_mapping

        def get_val(v):  # type: ignore[no-untyped-def]
            if hasattr(v, "value"):
                return str(v.value)
            return str(v)

        # Reverse mapping: internal attribute -> markdown label
        # We need to know which markdown labels to look for and update.
        write_mapping = {
            mapping.get(
                "plan_status", "Plan status"
            ): f"`{get_val(state.plan_status)}`",
            mapping.get(
                "implementation_status", "Implementation status"
            ): f"`{get_val(state.implementation_status)}`",
            mapping.get(
                "validation_status", "Validation status"
            ): f"`{get_val(state.validation_status)}`",
            mapping.get("loop_count", "Loop count"): get_val(state.loop_count),
            mapping.get("last_action", "Last action"): get_val(state.last_action),
            mapping.get("requires_human_review", "Requires human review"): "`YES`"
            if state.requires_human_review
            else "`NO`",
        }

        for line in lines:
            found = False
            for key, value in write_mapping.items():
                if key in line and ":" in line:
                    prefix, _, _ = line.partition(":")
                    # Preserve indentation and list markers if present
                    updated_lines.append(f"{prefix}: {value}\n")
                    found = True
                    break
            if not found:
                updated_lines.append(line)

        self.path.write_text("".join(updated_lines), encoding="utf-8")

    def read_activity(self) -> str:
        """Extracts the Activity Log section for context.

        Returns all content between "## Activity Log" header and the next
        separator line (---). Returns empty string if file doesn't exist.

        Returns:
            String containing activity log entries
        """
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ""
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
        """Appends a timestamped entry to the Activity Log.

        Inserts the new entry at the top of the activity section, immediately
        after the "## Activity Log" header. Does nothing if file doesn't exist.

        Args:
            message: The activity message to append with timestamp
        """
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"- {ts} — {message}"
        if "## Activity Log" in text:
            # Ensure we insert it after the header and potentially before existing entries
            text = text.replace(
                "## Activity Log",
                f"## Activity Log\n{entry}",
                1,
            )
            self.path.write_text(text, encoding="utf-8")

    def record_action(
        self, agent_slug: str, log_message: str, **state_overrides: dict[str, object]
    ) -> None:
        """Robustly records an orchestrator action.

        Updates 'Last action', optionally updates other state fields via overrides,
        and appends to the activity log with timestamp.

        Args:
            agent_slug: The slug identifier of the agent performing the action
            log_message: Human-readable description of the action taken
            **state_overrides: Additional state fields to update (e.g., loop_count)
        """
        state = self.read_state()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Update metadata fields if present in schema
        mapping = self.schema.field_mapping
        updates: dict[str, str] = {}

        if "last_action" in mapping:
            updates["last_action"] = f"{agent_slug}-orchestrator — {ts}"

        state = replace(state, **updates)

        self.write_state(state)
        self.append_activity(log_message)

    def validate(self) -> bool:
        """Return True if the plan file exists and has basic structure.

        Checks that the file exists, has at least 10 lines, and contains
        the required "## Pipeline State" section header.

        Returns:
            True if plan has minimum valid structure, False otherwise
        """
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return False
        if len(text.splitlines()) < 10:
            return False
        return "## Pipeline State" in text
