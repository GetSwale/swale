"""Sort subtasks by dependencies using topological sort."""

from __future__ import annotations

import pathlib as pl
from typing import TypeVar

from opencode_pipelines.core.models import ExecutionResult
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.steps.base import BaseStep

Path = pl.Path
T = TypeVar("T")


def extract_subtask_prefix(filename: str) -> str:
    """Extract subtask prefix (e.g., '_00', '_01') from filename.

    This helper function parses filenames in the format:
    ST-NN-name.subtask_XX.something.md

    Args:
        filename: The filename to parse

    Returns:
        The subtask prefix (e.g., "_00") or empty string if not a subtask file
    """
    parts = filename.split(".")
    if len(parts) >= 2 and parts[0].startswith("ST-"):
        # Extract the part after "subtask_" to get just the number with underscore
        subtask_part = parts[1]
        if subtask_part.startswith("subtask_"):
            return "_" + subtask_part.split("_", 1)[1]
        return ""
    return ""


class SortByDependencies(BaseStep[T]):
    """Topological sort subtasks by _NN prefix order.

    This step discovers all subtask files within blueprint directories,
    excluding AC-* and blueprint.md files, then sorts them by their
    subtask prefix (_00, _01, etc.).

    Attributes:
        name: Human-readable name for the step
        slug: Machine-readable identifier for gating purposes
    """

    def __init__(self, name: str | None = None, slug: str | None = None) -> None:
        """Initialize SortByDependencies step.

        Args:
            name: Optional human-readable name
            slug: Optional machine-readable identifier
        """
        super().__init__(
            name=name or "SortByDependencies", slug=slug or "sort_dependencies"
        )

    def _execute(  # type: ignore[override]
        self, ctx: T
    ) -> ExecutionResult[list[tuple[str, Path]]]:
        """Execute the sorting logic.

        Args:
            ctx: Pipeline context containing dynamic_fields with blueprint_files

        Returns:
            ExecutionResult with sorted list of (prefix, subtask_path) tuples on success,
            or error
        """
        from opencode_pipelines.core.context import PipelineContext

        typed_ctx = ctx if isinstance(ctx, PipelineContext) else None

        # Use blueprints from argument if provided, otherwise from context
        blueprints: list[Path] | None = None
        if typed_ctx:
            blueprints = typed_ctx.dynamic_fields.get("blueprint_files")  # type: ignore[assignment]

        if not blueprints:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message="blueprints required in ctx.dynamic_fields['blueprint_files']",
                    details={"field": "blueprint_files"},
                ),
                data=None,
            )

        sorted_subtasks: list[tuple[str, Path]] = []

        for bp_path in blueprints:
            parent_dir = bp_path.parent

            for subtask_file in parent_dir.glob("*.md"):
                # Exclude AC-* files and blueprint.md (parent spec lines 243-244)
                if (
                    subtask_file.name.startswith("AC-")
                    or subtask_file.name == "blueprint.md"
                ):
                    continue

                subtask_prefix = extract_subtask_prefix(subtask_file.name)
                # Only include valid subtask files
                if subtask_prefix:
                    sorted_subtasks.append((subtask_prefix, subtask_file))

        # Sort by prefix string order (_00, _01, etc.) which is lexicographically correct
        sorted_subtasks.sort(key=lambda x: x[0])

        if typed_ctx:
            typed_ctx.dynamic_fields["sorted_subtasks"] = sorted_subtasks

        return ExecutionResult(success=True, data=sorted_subtasks)

    def contains_slug(self, slug: str) -> bool:
        """Check if this step's slug matches."""
        return self.slug == slug
