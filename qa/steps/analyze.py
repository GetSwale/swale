#!/usr/bin/env python3
"""
Analyze.py

Per-method analysis step for the QA pipeline.
Reads a PHP class and produces a ClassName.analysis.md findings document
for consumption by the QA Planner.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

# NEW imports - ADD THESE:
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.runner import (
    DATA_ROOT,
    PROJECT_ROOT,
    CommandRunner,
    translate_args,
)
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.qa.models import QACtx, QAMetadata


def run(ctx: QACtx) -> ExecutionResult[QACtx]:
    """Execute analysis step.

    Args:
        ctx: The current pipeline context

    Returns:
        Updated context after execution wrapped in ExecutionResult
    """
    step = AnalyzeStep()
    return step._execute(ctx)


def main(runner: CommandRunner | None = None) -> None:
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.execution.gating import (
        create_gating_manager_from_context,
    )

    parser = argparse.ArgumentParser()
    parser.add_argument("php_file")
    args = parser.parse_args()

    if runner is None:
        OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    php_file = Path(args.php_file).resolve()
    if not php_file.exists():
        print(f"Error: file {php_file} does not exist")
        sys.exit(1)

    try:
        rel = php_file.relative_to(runner.project_root)
        rel_str = str(rel)
    except ValueError:
        rel_str = str(php_file).lstrip("/")

    rel_noext = rel_str.removesuffix(".php")
    analysis_file = DATA_ROOT / "analysis" / f"{rel_noext}.analysis.md"
    analysis_file.parent.mkdir(parents=True, exist_ok=True)

    gating = create_gating_manager_from_context(None)

    metadata = QAMetadata(
        php_file=php_file,
        rel_path=rel_str,
        rel_noext=rel_noext,
        analysis_file=analysis_file,
    )

    ctx = PipelineContext[QAMetadata](
        runner=runner,
        plan=Path(),
        run_dir=DATA_ROOT / "runs" / rel_noext,
        metadata=metadata,
        gating=gating,
        start_at=None,
        force=False,
        data_root=DATA_ROOT,
    )

    step = AnalyzeStep()
    result = step._execute(ctx)
    if not result.success:
        error_msg = result.error.message if result.error else "Analysis failed"
        print(f"❌ Analysis failed: {error_msg}")
        sys.exit(1)


class AnalyzeStep(BaseStep[QAMetadata]):
    """Analysis step that analyzes PHP classes."""

    def __init__(self) -> None:
        super().__init__(name="Analysis", slug="analyze")

    def run(self, ctx: QACtx) -> ExecutionResult[QACtx]:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            Updated context after execution wrapped in ExecutionResult
        """
        return self._execute(ctx)

    def should_run(self, ctx: QACtx) -> bool:
        """Determine if this step should run in the current context."""
        return True

    def contains_slug(self, slug: str) -> bool:
        """Check if this step or any child steps contain the given slug.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this step or any children
        """
        return self.slug == slug

    def _execute(self, ctx: QACtx) -> ExecutionResult[QACtx]:
        """Execute step logic with explicit validation checks.

        UPDATED PATTERN: Returns ExecutionResult with explicit validation checks

        Args:
            ctx: The current pipeline context

        Returns:
            ExecutionResult containing updated context or error state
        """
        print("──────────────────────────────────────")
        print("  Step 0: Analysis")
        print("──────────────────────────────────────")

        if not ctx.metadata.analysis_file:
            # Initialize analysis file if not present
            analysis_file = (
                DATA_ROOT / "analysis" / f"{ctx.metadata.rel_noext}.analysis.md"
            )
            analysis_file.parent.mkdir(parents=True, exist_ok=True)
            ctx.metadata.analysis_file = analysis_file

        prompt = f"your file is: {ctx.metadata.php_file}, analysis output path: {ctx.metadata.analysis_file}"

        print("🔍  Running analyzer")
        translated_prompt = translate_args([prompt], ctx.runner.project_root)[0]
        ctx.runner.run_oc("qa-analyzer", translated_prompt)

        if not ctx.metadata.analysis_file.exists():
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message=f"Analyzer produced no output at {ctx.metadata.analysis_file}",
                    details={"analysis_file": str(ctx.metadata.analysis_file)},
                ),
            )

        if ctx.metadata.analysis_file.stat().st_size < 100:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message=f"Analyzer output appears empty or truncated: {ctx.metadata.analysis_file}",
                    details={"analysis_file": str(ctx.metadata.analysis_file)},
                ),
            )

        print(
            f"✅  Analysis written: {ctx.metadata.analysis_file.relative_to(ctx.runner.project_root)}"
        )
        print()

        return ExecutionResult(success=True, data=ctx)


if __name__ == "__main__":
    main()
