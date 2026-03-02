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
from opencode_pipelines.core.blueprint import PipelineContext, PipelineStop
from opencode_pipelines.core.step_base import BasePipelineStep

SLUG = "analyze"


def run(ctx: PipelineContext) -> None:
    """Execute analysis step."""
    step = AnalyzeStep()
    step.run(ctx)


class AnalyzeStep(BasePipelineStep):
    """Analysis step that analyzes PHP classes."""

    def __init__(self):
        super().__init__(slug=SLUG, name="Analysis")

    def should_run(self, context: PipelineContext) -> bool:
        """Determine if this step should run in the current context."""
        return True

    def run(self, ctx: PipelineContext) -> None:
        print("──────────────────────────────────────")
        print("  Step 0: Analysis")
        print("──────────────────────────────────────")

        prompt = f"your file is: {ctx.php_file}, analysis output path: {ctx.analysis_file}"

        print("🔍  Running analyzer")
        translated_prompt = translate_args([prompt], ctx.runner.project_root)[0]
        ctx.runner.run_oc("qa-analyzer", translated_prompt)

        if not ctx.analysis_file.exists():
            msg = f"Analyzer produced no output at {ctx.analysis_file}"
            raise PipelineStop(msg)

        if ctx.analysis_file.stat().st_size < 100:
            msg = f"Analyzer output appears empty or truncated: {ctx.analysis_file}"
            raise PipelineStop(msg)

        print(f"✅  Analysis written: {ctx.analysis_file.relative_to(ctx.runner.project_root)}")
        print()
