"""Generate final markdown report of all subtask statuses."""

from __future__ import annotations

import pathlib as pl
from typing import TypeVar

from opencode_pipelines.blueprint_implementer.models import (
    BlueprintImplementerMetadata,
)
from opencode_pipelines.core.context import PipelineContext
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.steps.base import BaseStep

Path = pl.Path
T = TypeVar("T")


BlueprintImplementerCtx = PipelineContext[BlueprintImplementerMetadata]


class ReportStep(BaseStep[BlueprintImplementerMetadata]):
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

    def _execute(
        self, ctx: BlueprintImplementerCtx
    ) -> ExecutionResult[BlueprintImplementerCtx]:
        """Execute the report generation logic.

        Args:
            ctx: Pipeline context containing metadata with completion stats and
                dynamic_fields with target_dir

        Returns:
            ExecutionResult with updated context on success, or error
        """
        from typing import cast

        metadata = ctx.metadata

        target_dir_val = (
            ctx.dynamic_fields.get("target_dir") if ctx.dynamic_fields else None
        )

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

        return ExecutionResult(success=True, data=ctx)

    def contains_slug(self, slug: str) -> bool:
        """Check if this step's slug matches."""
        return self.slug == slug
