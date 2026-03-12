"""Discover all ST-* blueprint files in target directory."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from opencode_pipelines.core.models import Step, StepResult


class DiscoverBlueprints(Step[Any]):
    """Discover all ST-* blueprint files in target directory.

    This step finds all blueprint.md files within ST-* subdirectories
    of the target directory specified in ctx.dynamic_fields["target_dir"].

    Attributes:
        name: Human-readable name for the step
        slug: Machine-readable identifier for gating purposes
    """

    def __init__(self, name: str | None = None, slug: str | None = None) -> None:
        """Initialize DiscoverBlueprints step.

        Args:
            name: Optional human-readable name
            slug: Optional machine-readable identifier
        """
        super().__init__(
            name=name or "DiscoverBlueprints", slug=slug or "discover_blueprints"
        )

    def execute(self, ctx: object) -> StepResult[list[Path]]:
        """Execute the discovery logic.

        Args:
            ctx: Pipeline context containing dynamic_fields with target_dir

        Returns:
            StepResult with list of blueprint paths on success, or error message
        """
        # Use dynamic_fields instead of direct ctx attribute access (parent spec Section 2.4)
        from opencode_pipelines.core.models import PipelineContext

        typed_ctx = ctx if isinstance(ctx, PipelineContext) else None
        if not typed_ctx:
            return StepResult(
                success=False,
                error="ctx must be a PipelineContext",
                data=None,
            )

        target_dir_val = typed_ctx.dynamic_fields.get("target_dir")
        if not target_dir_val:
            return StepResult(
                success=False,
                error="target_dir required in dynamic_fields",
                data=None,
            )

        # Convert to Path if it's a string
        target_dir: Path = (
            Path(target_dir_val)
            if isinstance(target_dir_val, (str, Path))
            else Path(str(target_dir_val))
        )

        if not target_dir.exists():
            return StepResult(
                success=False,
                error=f"Error: Target directory {target_dir} does not exist",
                data=None,
            )

        if not target_dir.is_dir():
            return StepResult(
                success=False,
                error=f"Error: Target directory {target_dir} is not a directory",
                data=None,
            )

        blueprints: list[Path] = list(target_dir.glob("ST-*/blueprint.md"))

        if not blueprints:
            return StepResult(
                success=False,
                error=f"Error: No ST-* blueprints found in target directory {target_dir}",
                data=None,
            )

        # Update metadata with total subtasks if possible
        if hasattr(typed_ctx, "metadata") and hasattr(
            typed_ctx.metadata, "total_subtasks"
        ):
            typed_ctx.metadata.total_subtasks = len(blueprints)

        # Initialize step manager with discovered blueprints
        if "step_manager" not in typed_ctx.dynamic_fields:
            from opencode_pipelines.blueprint_implementer.steps.step_states import (
                BlueprintStepStateManager,
            )

            step_manager = BlueprintStepStateManager(target_dir=target_dir)

            for blueprint_path in blueprints:
                prefix = self._extract_prefix(blueprint_path)
                if prefix:
                    step_manager.initialize_subtask(prefix, blueprint_path)

            typed_ctx.dynamic_fields["step_manager"] = step_manager

        # Store in dynamic_fields for subsequent steps
        typed_ctx.dynamic_fields["blueprint_files"] = blueprints

        return StepResult(success=True, data=blueprints)

    def _extract_prefix(self, blueprint_path: Path) -> str | None:
        """Extract subtask prefix from blueprint path.

        Args:
            blueprint_path: Path to a ST-*/blueprint.md file

        Returns:
            Prefix string (e.g., "_01", "_02") or None if pattern doesn't match
        """
        parent = blueprint_path.parent
        dir_name = parent.name

        if dir_name.startswith("ST-"):
            number_part = dir_name[3:]
            return f"_{number_part.zfill(2)}"

        return None
