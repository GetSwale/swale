"""Discover all ST-* blueprint files in target directory."""

from __future__ import annotations

from pathlib import Path

from opencode_pipelines.blueprint_implementer.models import BlueprintImplementerMetadata
from opencode_pipelines.core.context import PipelineContext
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.steps.base import BaseStep

BlueprintImplementerCtx = PipelineContext[BlueprintImplementerMetadata]


class DiscoverBlueprints(BaseStep[BlueprintImplementerMetadata]):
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
            name=name or "Discover Blueprints", slug=slug or "discover_blueprints"
        )

    def _execute(
        self, ctx: BlueprintImplementerCtx
    ) -> ExecutionResult[BlueprintImplementerCtx]:
        """Execute the discovery logic.

        Args:
            ctx: Pipeline context containing dynamic_fields with target_dir

        Returns:
            ExecutionResult with list of blueprint paths on success, or error state
        """
        from opencode_pipelines.core.models.error import Error, ErrorCategory

        # Use dynamic_fields instead of direct ctx attribute access (parent spec Section 2.4)
        typed_ctx = ctx if isinstance(ctx, PipelineContext) else None
        if not typed_ctx:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.PIPELINE_VALIDATION_ERROR,
                    message="ctx must be a PipelineContext",
                    details={"type": "validation_error"},
                ),
            )

        target_dir_val = typed_ctx.dynamic_fields.get("target_dir")
        if not target_dir_val:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message="target_dir required in dynamic_fields",
                    details={"field": "target_dir"},
                ),
            )

        # Convert to Path if it's a string
        target_dir: Path = (
            Path(target_dir_val)
            if isinstance(target_dir_val, (str, Path))
            else Path(str(target_dir_val))
        )

        try:
            blueprints: list[Path] = list(target_dir.glob("ST-*/blueprint.md"))
        except PermissionError as e:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.SYSTEM_ERROR,
                    message=f"Permission denied accessing target directory {target_dir}",
                    details={"path": str(target_dir), "error_message": str(e)},
                ),
            )
        except (FileNotFoundError, NotADirectoryError) as e:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.SYSTEM_ERROR,
                    message=f"Target directory {target_dir} is invalid",
                    details={"path": str(target_dir), "error_type": type(e).__name__},
                ),
            )

        if not blueprints:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.SYSTEM_ERROR,
                    message=f"No ST-* blueprints found in target directory {target_dir}",
                    details={"path": str(target_dir)},
                ),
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
        updated_ctx = typed_ctx.replace(
            dynamic_fields={**typed_ctx.dynamic_fields, "blueprint_files": blueprints}
        )

        return ExecutionResult(success=True, data=updated_ctx)

    def contains_slug(self, slug: str) -> bool:
        """Check if this step's slug matches."""
        return self.slug == slug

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
