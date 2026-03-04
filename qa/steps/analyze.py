#!/usr/bin/env python3
"""
Analyze.py

Per-method analysis step for the QA pipeline.
Reads a PHP class and produces a ClassName.analysis.md findings document
for consumption by the QA Planner.
"""

from dataclasses import dataclass
from pathlib import Path

from opencode_pipelines.core.runner import CommandRunner, DATA_ROOT, translate_args, PROJECT_ROOT
from opencode_pipelines.qa.models import QAMetadata, QACtx
from opencode_pipelines.core.exceptions import PipelineStop
from opencode_pipelines.core.step_base import BasePipelineStep
from opencode_pipelines.core.gating import create_gating_manager_from_context


def run(ctx: QACtx) -> QACtx:
    """Execute analysis step."""
    step = AnalyzeStep()
    return step._execute(ctx)


def main(runner: CommandRunner | None = None) -> None:
    import argparse
    import sys
    from opencode_pipelines.core.models.models import PipelineContext
    parser = argparse.ArgumentParser()
    parser.add_argument("php_file")
    args = parser.parse_args()

    if runner is None:
        from opencode_pipelines.core.runner import PROJECT_ROOT
        # Resolve OC_RUN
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
        analysis_file=analysis_file
    )

    ctx = PipelineContext[QAMetadata](
        runner=runner,
        plan=Path(""),  # Not used in analysis
        run_dir=DATA_ROOT / "runs" / rel_noext,
        metadata=metadata,
        gating=gating,
        start_at=None,
        force=False,
        data_root=DATA_ROOT
    )

    step = AnalyzeStep()
    step._execute(ctx)


class AnalyzeStep(BasePipelineStep):
    """Analysis step that analyzes PHP classes."""

    def __init__(self):
        super().__init__(slug="analyze", name="Analysis")

    def run(self, context: QACtx) -> QACtx:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            context: The current pipeline context
        """
        return self._execute(context)

    def should_run(self, context: QACtx) -> bool:
        """Determine if this step should run in the current context."""
        return True

    def _execute(self, ctx: QACtx) -> QACtx:
        print("──────────────────────────────────────")
        print("  Step 0: Analysis")
        print("──────────────────────────────────────")

        if not ctx.metadata.analysis_file:
            # Initialize analysis file if not present
            analysis_file = DATA_ROOT / "analysis" / f"{ctx.metadata.rel_noext}.analysis.md"
            analysis_file.parent.mkdir(parents=True, exist_ok=True)
            ctx.metadata.analysis_file = analysis_file

        prompt = f"your file is: {ctx.metadata.php_file}, analysis output path: {ctx.metadata.analysis_file}"

        print("🔍  Running analyzer")
        translated_prompt = translate_args([prompt], ctx.runner.project_root)[0]
        ctx.runner.run_oc("qa-analyzer", translated_prompt)

        if not ctx.metadata.analysis_file.exists():
            msg = f"Analyzer produced no output at {ctx.metadata.analysis_file}"
            raise PipelineStop(msg)

        if ctx.metadata.analysis_file.stat().st_size < 100:
            msg = f"Analyzer output appears empty or truncated: {ctx.metadata.analysis_file}"
            raise PipelineStop(msg)

        print(f"✅  Analysis written: {ctx.metadata.analysis_file.relative_to(ctx.runner.project_root)}")
        print()

        return ctx


if __name__ == "__main__":
    main()
