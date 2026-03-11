"""Discover all ST-* blueprint files in target directory."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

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
            if isinstance(target_dir_val, str)
            else cast("Path", target_dir_val)
        )

        blueprints: list[Path] = list(target_dir.glob("ST-*/blueprint.md"))

        if not blueprints:
            return StepResult(
                success=False,
                error="No blueprint files found",
                data=None,
            )

        return StepResult(success=True, data=blueprints)
