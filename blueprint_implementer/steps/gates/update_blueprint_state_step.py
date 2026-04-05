"""UpdateBlueprintStateStep - State application step for blueprint checkbox updates."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Sequence

    from opencode_pipelines.blueprint_implementer.validators.signoff_cascade import (
        CascadeChange,
    )

from opencode_pipelines.blueprint_implementer.models.data_classes import CanonicalACID
from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
    _cascade_uncheck_dependent_signoffs,
    _log_audit_entry,
    _update_blueprint_checkboxes,
)
from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
    BlueprintParser,
)
from opencode_pipelines.core.context import PipelineContext
from opencode_pipelines.core.models.step_result import Step, StepResult


class UpdateBlueprintStateStep(Step[None]):
    """Applies unchecked changes from ValidateACsStep result.

    This step takes the list of failed AC IDs and applies state changes to the blueprint:
    - Unchecks failed AC checkboxes
    - Cascades uncheck to dependent sign-off items
    - Logs all changes to audit trail
    """

    def execute(self, ctx: PipelineContext[Any]) -> StepResult[None]:
        """Apply state changes based on validation results.

        Args:
            ctx: Pipeline context containing dynamic_fields with current_blueprint_path, target_dir, failed_ac_ids, and audit_log_path

        Returns:
            StepResult with success=True if state applied successfully, False otherwise
        """
        blueprint_path_val = ctx.dynamic_fields.get("current_blueprint_path")
        if not isinstance(blueprint_path_val, Path):
            return StepResult(
                success=False,
                error="current_blueprint_path required in dynamic_fields",
                data=None,
            )

        target_dir_val = ctx.dynamic_fields.get("target_dir")
        if not isinstance(target_dir_val, Path):
            return StepResult(
                success=False,
                error="target_dir required in dynamic_fields",
                data=None,
            )

        failed_ac_ids_val = ctx.dynamic_fields.get("failed_ac_ids")
        if not isinstance(failed_ac_ids_val, list):
            return StepResult(
                success=False,
                error="failed_ac_ids required in dynamic_fields",
                data=None,
            )

        audit_log_path_val = ctx.dynamic_fields.get("audit_log_path")
        if not isinstance(audit_log_path_val, Path):
            # Create default audit log path
            audit_log_path_val = blueprint_path_val.parent / "validation_audit_log.md"

        failed_ac_ids: list[CanonicalACID] = [
            CanonicalACID.from_string(id_str) for id_str in failed_ac_ids_val
        ]

        if not failed_ac_ids:
            return StepResult(success=True, data=None, error=None)

        # Update blueprint checkboxes for failed ACs
        _update_blueprint_checkboxes(
            blueprint_path=blueprint_path_val,
            acs_to_uncheck=[str(ac_id) for ac_id in failed_ac_ids],
        )

        # Cascade uncheck dependent sign-offs
        parser = BlueprintParser(blueprint_path_val)
        parse_result = parser.parse()
        signoff_section = parse_result.signoff_section

        cascade_changes = _cascade_uncheck_dependent_signoffs(
            blueprint_path=blueprint_path_val,
            signoff_section=signoff_section,
            failed_ac_ids=failed_ac_ids,
        )

        if cascade_changes:
            self._update_checkboxes_from_cascade(blueprint_path_val, cascade_changes)

            for change in cascade_changes:
                _log_audit_entry(
                    audit_log_path=audit_log_path_val,
                    ac_id=None,
                    marked_complete_before=True,
                    marked_complete_after=False,
                    mismatch=False,
                    validation_error=f"Cascade uncheck: {change.reason}",
                )

        return StepResult(success=True, data=None, error=None)

    def _update_checkboxes_from_cascade(
        self, blueprint_path: Path, cascade_changes: Sequence[CascadeChange]
    ) -> None:
        """Update sign-off checkbox states in blueprint markdown file.

        Args:
            blueprint_path: Path to blueprint markdown file
            cascade_changes: List of CascadeChange records describing changes
        """
        import re

        if not cascade_changes:
            return

        markdown_text = blueprint_path.read_text(encoding="utf-8")

        for change in cascade_changes:
            pattern = rf"(- \[x\])\s+{re.escape(change.description)}"
            replacement = f"- [ ] {change.description}"
            markdown_text = re.sub(pattern, replacement, markdown_text)

        blueprint_path.write_text(markdown_text, encoding="utf-8")
