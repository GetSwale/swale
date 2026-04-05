"""ValidateACsStep - Pure validation step for AC completeness checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from opencode_pipelines.blueprint_implementer.models.data_classes import CanonicalACID
from opencode_pipelines.blueprint_implementer.steps.gates.verify_blueprint_complete import (
    _validate_acs_only,
)
from opencode_pipelines.core.context import PipelineContext
from opencode_pipelines.core.models.step_result import Step, StepResult


class ValidateACsStep(Step[list[CanonicalACID]]):
    """Pure validation that returns list of failed AC IDs.

    This step validates marked-complete ACs but does NOT modify the blueprint.
    Returns list of failed AC IDs for downstream state application.
    """

    def execute(self, ctx: PipelineContext[Any]) -> StepResult[list[CanonicalACID]]:
        """Validate ACs without side effects.

        Args:
            ctx: Pipeline context containing dynamic_fields with current_blueprint_path and target_dir

        Returns:
            StepResult with list of failed AC IDs on success, or error message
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

        failed_ac_ids: list[CanonicalACID] = _validate_acs_only(
            blueprint_path_val, target_dir_val
        )

        return StepResult(success=True, data=failed_ac_ids, error=None)
