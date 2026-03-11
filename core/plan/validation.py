# Plan Validation Functions

"""Domain layer: Plan file structural and semantic validation utilities."""

from __future__ import annotations

import re
import shutil
from typing import TYPE_CHECKING

from opencode_pipelines.core.plan.schema import DefaultSchema, StateSchema

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def validate_plan_detailed(
    plan: Path,
    schema: StateSchema | None = None,
    extra_validators: list[Callable[[Path, str], tuple[bool, list[str]]]] | None = None,
) -> tuple[bool, list[str]]:
    """Validate a pipeline plan file for structural and semantic correctness.

    Performs base validation checks common to all pipelines, plus
    schema-specific checks and any registered extra validators.

    Base checks:
      - File existence and minimum length
      - Required sections present (from schema)
      - Pipeline State fields populated with valid values
      - At least one checklist item (not a blank template)
      - No planner refusal / conversational filler text
      - Plan references its own source class name

    Args:
        plan: Path to the markdown plan file
        schema: Schema defining required sections and fields
        extra_validators: List of additional validation functions to run

    Returns:
        Tuple of (is_valid, list_of_failure_reasons)
    """
    failures = []
    schema = schema or DefaultSchema()

    if not plan.exists():
        return False, ["Plan file does not exist"]

    try:
        text = plan.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False, ["Plan file does not exist"]
    lines = text.splitlines()

    # Minimum length
    if len(lines) < 10:
        failures.append(f"Plan too short: {len(lines)} lines (minimum 10)")

    # Required sections from schema
    for section in schema.required_sections:
        if section not in text:
            failures.append(f"Missing required section: '{section}'")

    # Pipeline State fields are populated (using schema labels)
    mapping = schema.field_mapping
    patterns = [
        rf"{mapping.get('plan_status', 'Plan status')}:\s*`\w+`",
        rf"{mapping.get('implementation_status', 'Implementation status')}:\s*`\w+`",
        rf"{mapping.get('validation_status', 'Validation status')}:\s*`\w+`",
        rf"{mapping.get('loop_count', 'Loop count')}:\s*\d+",
        rf"{mapping.get('last_action', 'Last action')}:\s*`?\w+`?",
    ]
    for pattern in patterns:
        if not re.search(pattern, text):
            failures.append(
                f"Pipeline State missing or malformed field matching: {pattern}"
            )

    # Must have at least one checklist item — catches blank templates
    if not re.search(r"- \[[ xs]\]", text):
        failures.append(
            "No checklist items found — plan appears to be an unfilled template"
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
    class_stem = plan.stem.replace(".testing-plan", "")
    is_snapshot = class_stem.startswith("plan-snapshot-")

    if is_snapshot:
        class_name = plan.parent.parent.name
        is_temp_dir = "pytest" in class_name or "tmp" in class_name
        if (
            class_name
            and class_name != "runs"
            and not is_temp_dir
            and class_name not in text
        ):
            failures.append(
                f"Snapshot does not appear to reference its source class '{class_name}' (from parent dir)"
            )
    elif class_stem and class_stem not in text:
        failures.append(
            f"Plan does not appear to reference its source class '{class_stem}'"
        )

    # Run extra validators
    if extra_validators:
        for validator in extra_validators:
            success, extra_failures = validator(plan, text)
            if not success:
                failures.extend(extra_failures)

    return len(failures) == 0, failures


def plan_is_complete(plan: Path) -> bool:
    """Check if the plan has reached a terminal 'COMPLETE' state.

    Generic implementation that checks if both implementation and validation
    statuses match the terminal 'COMPLETE' state from core.

    Note: Domain-specific completion logic (like 'ALL_PASSED') should be
    handled in the domain layer or via custom validators.

    Args:
        plan: Path to the markdown plan file

    Returns:
        True if plan is complete for both statuses, False otherwise
    """
    from opencode_pipelines.core.plan.file import PlanFile

    try:
        pf = PlanFile(plan)
        state = pf.read_state()
        # Check both the specific QA terminal state and generic COMPLETE
        # (This remains somewhat coupled but allows for migration)
        terminal_states = {"COMPLETE", "ALL_PASSED", "PASSING"}
        return (
            state.implementation_status in terminal_states
            and state.validation_status in terminal_states
        )
    except Exception:
        return False


def snapshot_plan(plan: Path, run_dir: Path, label: str) -> None:
    """Create a snapshot copy of the plan file in the run directory.

    Useful for preserving plan state at specific points during execution.
    Snapshots are named plan-snapshot-{label}.md and stored in run_dir.

    Args:
        plan: Path to the source plan file
        run_dir: Directory where snapshot should be saved
        label: Label for the snapshot filename (e.g., "planned", "validated")
    """
    if not plan.exists():
        return

    run_dir.mkdir(parents=True, exist_ok=True)

    snapshot = run_dir / f"plan-snapshot-{label}.md"
    try:
        shutil.copy2(plan, snapshot)
    except FileNotFoundError:
        # File might have been deleted between exists() check and copy
        pass
