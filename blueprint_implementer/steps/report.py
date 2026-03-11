"""Generate final markdown report of all subtask statuses."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from opencode_pipelines.blueprint_implementer.models import (
        BlueprintImplementerMetadata,
    )

from opencode_pipelines.core.models import Step, StepResult


class ReportStep(Step[Any]):
    """Generate final markdown report of all subtask statuses.

    This step creates a summary report showing the completion status
    of all blueprint subtasks with statistics.

    Attributes:
        name: Human-readable name for the step
        slug: Machine-readable identifier for gating purposes
    """

    def __init__(self, name: str | None = None, slug: str | None = None) -> None:
        """Initialize ReportStep.

        Args:
            name: Optional human-readable name
            slug: Optional machine-readable identifier
        """
        super().__init__(name=name or "Report", slug=slug or "report")

    def execute(
        self, ctx: object, metadata: BlueprintImplementerMetadata
    ) -> StepResult[str]:
        """Execute the report generation logic.

        Args:
            ctx: Pipeline context containing dynamic_fields with target_dir
            metadata: BlueprintImplementerMetadata with completion statistics

        Returns:
            StepResult with generated markdown report on success, or error message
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
        from typing import cast

        report_lines: list[str] = [
            "# Blueprint Implementer Report",
            "",
            f"**Target Directory:** {target_dir_val}",
            f"**Completed:** {metadata.completed}/{metadata.total_subtasks}",
            f"**Failures:** {metadata.failures}",
            "",
            "## Subtask Summary",
            "",
        ]

        report_path: Path = (
            cast("Path", target_dir_val) / "blueprint-implementer-report.md"
            if target_dir_val
            else Path("report.md")
        )
        report_content = "\n".join(report_lines)
        report_path.write_text(report_content, encoding="utf-8")

        return StepResult(success=True, data=report_content)
