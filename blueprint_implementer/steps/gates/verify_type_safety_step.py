"""VerifyTypeSafetyStep - Pure validation step for type safety checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety import (
    verify_type_safety,
)
from opencode_pipelines.core.context import PipelineContext
from opencode_pipelines.core.models.step_result import Step, StepResult


class VerifyTypeSafetyStep(Step[None]):
    """Pure validation - no side effects.

    Wraps the verify_type_safety function as a proper Step subclass.
    Returns StepResult with success=True if mypy and ruff pass, False otherwise.
    """

    def execute(self, ctx: PipelineContext[Any]) -> StepResult[None]:
        """Execute type safety verification on current blueprint.

        Args:
            ctx: Pipeline context containing dynamic_fields with current_blueprint_path and target_dir

        Returns:
            StepResult with success=True if types are safe, False otherwise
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

        result = verify_type_safety(blueprint_path_val, target_dir_val)

        if not result.success:
            return StepResult(success=False, error=result.error, data=None)

        return StepResult(success=True, data=None, error=None)
