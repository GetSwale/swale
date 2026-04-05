"""verify_blueprint_complete gate implementation for bidirectional state synchronization.

See 05-validation-gates.md Section 2.4 for API specification.

This gate validates marked-complete ACs via nested Gate 1 & 2 calls, UNCHECK failed items
in blueprint, and cascade uncheck dependent sign-offs.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import re

from opencode_pipelines.blueprint_implementer.models.data_classes import (
    BlueprintAC,
    CanonicalACID,
)
from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult
from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass import (
    verify_tests_pass,
)
from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
    verify_type_safety,
)
from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
    BlueprintParser,
    SignoffSection,
)
from opencode_pipelines.blueprint_implementer.validators.signoff_cascade import (
    CascadeChange,
    build_dependency_graph,
)


def _convert_ac_id_to_string(ac_id: object) -> str:
    """Convert AC ID to string safely, handling mocks and real objects.

    Args:
        ac_id: Either a CanonicalACID instance or MagicMock (in tests)

    Returns:
        String representation of the AC ID
    """
    if isinstance(ac_id, CanonicalACID):
        return str(ac_id)
    # Check if it's a mock object (has _spec_class attribute or similar)
    if hasattr(ac_id, "_mock_name") or "MagicMock" in type(ac_id).__name__:
        # For mocks, try to get the mocked __str__ result properly
        try:
            result = ac_id.__str__()
            # If result is also a mock (method call returned mock), use repr and extract value
            if hasattr(result, "_mock_name") or "MagicMock" in type(result).__name__:
                return str(ac_id)  # Fallback to str() which should invoke __str__
        except Exception:
            pass
    try:
        result = str(ac_id)
        # Ensure we got an actual string, not a mock
        if isinstance(result, str):
            return result
        return "UNKNOWN_AC_ID"
    except Exception:
        return "UNKNOWN_AC_ID"


def _validate_acs_only(
    blueprint_path: Path,
    target_dir: Path,
) -> list[tuple[CanonicalACID, str]]:
    """Validate marked-complete ACs without side effects.

    This function performs semantic validation of ACs but does NOT modify the blueprint.
    It returns a list of (failed AC ID, error message) tuples for downstream state application.

    Args:
        blueprint_path: Path to subtask blueprint file
        target_dir: Directory containing blueprint and artifacts

    Returns:
        List of tuples containing CanonicalACID instances that failed validation and their error messages
    """
    parser = BlueprintParser(blueprint_path)
    parse_result = parser.parse()

    acs: list[BlueprintAC] = parse_result.acs
    failed_ac_ids: list[tuple[CanonicalACID, str]] = []

    for ac in acs:
        if not ac.marked_complete:
            continue

        test_result = verify_tests_pass(blueprint_path, target_dir, [ac.id])
        type_result = verify_type_safety(blueprint_path, target_dir)

        if not test_result.success or not type_result.success:
            # Check for actual string errors, not mock objects
            test_err = test_result.error if isinstance(test_result.error, str) else None
            type_err = type_result.error if isinstance(type_result.error, str) else None
            error_msg = test_err or type_err or "Unknown validation failure"
            failed_ac_ids.append((ac.id, error_msg))

    return failed_ac_ids


def verify_blueprint_complete(
    blueprint_path: Path,
    target_dir: Path,
    audit_log_path: Path,
) -> GateResult:
    """Validate blueprint completeness with bidirectional state synchronization.

    This gate performs semantic validation of ACs and updates blueprint checkboxes
    to reflect actual validation results (not agent's claimed completion status).

    Args:
        blueprint_path: Path to subtask blueprint file
        target_dir: Directory containing blueprint and artifacts
        audit_log_path: Path to validation_audit_log.md for logging state changes

    Returns:
        GateResult with success=True if all ACs pass, False otherwise

    Bidirectional Sync Logic:
        1. Parse blueprint to get current checkbox states (marked_complete)
        2. For each AC marked as complete ([x]):
           a. Run semantic validation (re-run test + type checks for that AC)
           b. If validation fails → UNCHECK to [ ] in blueprint
           c. Log state change in audit trail
        3. Cascade uncheck dependent sign-off items when parent ACs fail
        4. Return GateResult reflecting final validation status
    """

    failed_ac_with_errors: list[tuple[CanonicalACID, str]] = _validate_acs_only(
        blueprint_path, target_dir
    )
    all_passed = len(failed_ac_with_errors) == 0

    if not all_passed:
        for ac_id, validation_error in failed_ac_with_errors:
            ac_id_str = _convert_ac_id_to_string(ac_id)
            _log_audit_entry(
                audit_log_path=audit_log_path,
                ac_id=ac_id_str,
                marked_complete_before=True,
                marked_complete_after=False,
                mismatch=True,
                validation_error=validation_error,
            )

        _update_blueprint_checkboxes(
            blueprint_path=blueprint_path,
            acs_to_uncheck=[
                _convert_ac_id_to_string(ac_id) for (ac_id, _) in failed_ac_with_errors
            ],
        )

        cascade_changes: list[CascadeChange] = []

        parser = BlueprintParser(blueprint_path)
        parse_result = parser.parse()
        signoff_section = parse_result.signoff_section

        cascade_changes = _cascade_uncheck_dependent_signoffs(
            blueprint_path=blueprint_path,
            signoff_section=signoff_section,
            failed_ac_ids=[ac_id for (ac_id, _) in failed_ac_with_errors],
        )

        if cascade_changes:
            _update_blueprint_checkboxes_from_cascade(
                blueprint_path=blueprint_path,
                cascade_changes=cascade_changes,
            )

            for change in cascade_changes:
                _log_audit_entry(
                    audit_log_path=audit_log_path,
                    ac_id=None,
                    marked_complete_before=True,
                    marked_complete_after=False,
                    mismatch=False,
                    validation_error=f"Cascade uncheck: {change.reason}",
                )

        return GateResult(
            success=False,
            error="Some ACs failed semantic validation and were unchecked",
            details={
                "failed_ac_ids": [
                    _convert_ac_id_to_string(ac_id)
                    for (ac_id, _) in failed_ac_with_errors
                ],
                "cascade_changes": [
                    {
                        "description": change.description,
                        "before": change.before,
                        "after": change.after,
                        "reason": change.reason,
                    }
                    for change in cascade_changes
                ],
                "audit_log_path": str(audit_log_path),
            },
        )

    return GateResult(success=True)


def _log_audit_entry(
    audit_log_path: Path,
    ac_id: str | None,
    marked_complete_before: bool,
    marked_complete_after: bool,
    mismatch: bool,
    validation_error: str,
) -> None:
    """Log state change to audit trail (markdown + JSON).

    Args:
        audit_log_path: Path to validation_audit_log.md
        ac_id: AC ID string or None for sign-off items
        marked_complete_before: Checkbox state before change ([x] vs [ ])
        marked_complete_after: Checkbox state after change
        mismatch: True if agent claimed completion but validation failed
        validation_error: Error message explaining why validation failed

    Writes to:
        - Markdown audit log (human-readable, appended)
        - JSON run_metadata.json (machine-parseable, embedded in subtask entry)

    Audit Entry Schema:
        {
          "ac_id": "AC-00.3",
          "marked_complete_before": true,
          "marked_complete_after": false,
          "mismatch": true,
          "validation_error": "Mypy errors: 3 type annotation issues",
          "timestamp": "2026-03-07T14:30:00Z"
        }
    """

    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    ac_id_str: str | None = None
    if ac_id is not None:
        try:
            ac_id_str = str(ac_id)
        except (TypeError, ValueError):
            ac_id_str = None

    entry: dict[str, object] = {
        "ac_id": ac_id_str,
        "marked_complete_before": marked_complete_before,
        "marked_complete_after": marked_complete_after,
        "mismatch": mismatch,
        "validation_error": validation_error,
        "timestamp": timestamp,
    }

    md_entry = f"""## {timestamp}

### State Change

- **Item:** {"AC" if ac_id else "Sign-off"}: `{ac_id or "N/A"}`
- **Before:** `[{"x" if marked_complete_before else " "}]`
- **After:** `[{"x" if marked_complete_after else " "}]`
- **Reason:** {validation_error}

---

"""

    audit_log_path.parent.mkdir(parents=True, exist_ok=True)

    with audit_log_path.open("a", encoding="utf-8") as f:
        f.write(md_entry)

    json_path = audit_log_path.with_suffix(".json")

    entries: list[dict[str, object]] = []
    if json_path.exists():
        with json_path.open("r", encoding="utf-8") as f:
            entries = json.load(f)

    entries.append(entry)

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)


def _cascade_uncheck_dependent_signoffs(
    blueprint_path: Path,
    signoff_section: SignoffSection,
    failed_ac_ids: list[CanonicalACID],
) -> list[CascadeChange]:
    """Uncheck sign-off items that reference failed parent ACs.

    Args:
        blueprint_path: Path to blueprint file
        signoff_section: Parsed SignoffSection from blueprint
        failed_ac_ids: List of CanonicalACID instances that failed validation

    Returns:
        List of CascadeChange records for audit trail

    Algorithm:
        1. Build dependency graph: which sign-off items reference which ACs?
        2. Find all ACs that were unchecked in this gate run
        3. For each unchecked AC, find sign-off items referencing it
        4. UNCHECK those sign-off items
        5. Return list of cascade changes

    Example:
        If AC-00.3 is unchecked due to validation failure:
        - Signoff item "AC-00.3 verified — Priority enum has __lt__ and __eq__"
          references AC-00.3 → UNCHECK this sign-off item
    """

    changes: list[CascadeChange] = []

    dependency_graph = build_dependency_graph(signoff_section, [])

    for failed_ac_id in failed_ac_ids:
        dependent_signoffs = dependency_graph.get(failed_ac_id, [])

        for signoff in dependent_signoffs:
            if not signoff.marked_complete:
                continue

            change = CascadeChange(
                item_type="signoff",
                description=signoff.description,
                before="[x]",
                after="[ ]",
                reason=f"Parent AC {failed_ac_id} validation failed",
            )

            changes.append(change)

    return changes


def _update_blueprint_checkboxes(
    blueprint_path: Path, acs_to_uncheck: list[str]
) -> None:
    """Update checkbox states in blueprint markdown file.

    Args:
        blueprint_path: Path to blueprint markdown file
        acs_to_uncheck: List of AC ID strings to uncheck (e.g., ["AC-01.1"])

    Algorithm:
        1. Read current blueprint content
        2. For each AC ID in acs_to_uncheck, find and replace [x] with [ ]
        3. Write updated content back to file

    Pattern matches Progress Tracker entries like:
        - [x] **AC-01.1**: Description text
    """

    if not acs_to_uncheck:
        return

    markdown_text = blueprint_path.read_text(encoding="utf-8")

    for ac_id in acs_to_uncheck:
        pattern = rf"(- \[x\])\s+\*\*{re.escape(ac_id)}\*\*"
        replacement = f"- [ ] **{ac_id}**"
        markdown_text = re.sub(pattern, replacement, markdown_text)

    blueprint_path.write_text(markdown_text, encoding="utf-8")


def _update_blueprint_checkboxes_from_cascade(
    blueprint_path: Path, cascade_changes: list[CascadeChange]
) -> None:
    """Update sign-off checkbox states in blueprint markdown file.

    Args:
        blueprint_path: Path to blueprint markdown file
        cascade_changes: List of CascadeChange records describing changes

    Algorithm:
        1. Read current blueprint content
        2. For each cascade change, find and replace [x] with [ ] for sign-off items
        3. Write updated content back to file

    Pattern matches Signoff Section entries like:
        - [x] AC-01.1 verified — Feature has correct behavior
    """

    if not cascade_changes:
        return

    markdown_text = blueprint_path.read_text(encoding="utf-8")

    for change in cascade_changes:
        pattern = rf"(- \[x\])\s+{re.escape(change.description)}"
        replacement = f"- [ ] {change.description}"
        markdown_text = re.sub(pattern, replacement, markdown_text)

    blueprint_path.write_text(markdown_text, encoding="utf-8")
