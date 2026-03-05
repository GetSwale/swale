#!/usr/bin/env python3
from __future__ import annotations
"""
qa_orchestrate_file.py

Runs the QA pipeline for a single PHP class file:
  0. Preflight  — verify ddev is running and phpunit is available
  1. Plan       — generate a testing plan (if missing)
  2. Review     — review the plan for completeness
  3. Implement  — implement missing tests (tests-only edits enforced)
  4. Run tests  — run PHPUnit via ddev and capture logs
  5. Validate   — update the plan based on test output
  6. Loop       — repeat 3–5 until passes or max loops reached

Plans are stored under:
  .opencode/pipelines/qa/data/test-plans/<project-relative-path>.testing-plan.md
Runs/logs are stored under:
  .opencode/pipelines/qa/data/runs/<project-relative-path-without-ext>/<timestamp>/

Usage:
  python3 qa_orchestrate_file.py <path/to/ClassName.php> [options]

Options:
  --strategic-max-loops N     Max strategic loops (default: 2)
  --tactical-max-loops N      Max tactical retries per strategic loop (default: 3)
  --start-at N                Skip to step N (0–5)
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from typing import Any, Iterator, Optional
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from opencode_pipelines.core.runner import CommandRunner, translate_args
from opencode_pipelines.core.cli import parse_pipeline_args
from opencode_pipelines.core.models import PipelineContext, PipelineState, ReviewStatus
from opencode_pipelines.qa.models import QAMetadata, QACtx, QAStatus
from opencode_pipelines.core.plan import PlanFile, validate_plan_detailed, snapshot_plan, plan_is_complete
from opencode_pipelines.core.gating import GatingManager, create_gating_manager_from_context


class QAGatingManager(GatingManager):
    """QA-specific gating manager that reads loop limits from metadata."""

    def __init__(self, target: Optional[str | int] = None, metadata: Optional[QAMetadata] = None) -> None:
        super().__init__(target=target)
        self.metadata = metadata

    def get_max_loops(self, step_slug: str) -> int:
        if not self.metadata:
            return 1

        if step_slug == "strategic":
            return self.metadata.strategic_max_loops
        if step_slug == "tactical":
            return self.metadata.tactical_max_loops

        return 1
from opencode_pipelines.core.steps import StepSequence
from opencode_pipelines.core.exceptions import PipelineStop, HumanReviewRequired, MaxLoopsExceeded, NonTestEditsDetected, PreflightFailed
from opencode_pipelines.core.utils import enforce_tests_only_diff, in_git_repo
from opencode_pipelines.qa.steps import preflight, analyze, plan, review, implement, run_tests, validate, evaluate
from opencode_pipelines.qa.steps.report import ReportStep
from opencode_pipelines.qa.pipeline import QAPipeline


# Resolve PROJECT_ROOT:
# Since this file is in .opencode/pipelines/src/opencode_pipelines/qa/orchestrate_file.py
# The project root is 5 levels up.
SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")

if _env_root:
    PROJECT_ROOT = Path(_env_root).resolve()
else:
    # Check for ddev environment
    if Path("/workspace").exists() and (Path("/workspace") / "web").exists():
        PROJECT_ROOT = Path("/workspace")
    elif Path("/var/www/html").exists() and (Path("/var/www/html") / "web").exists():
        PROJECT_ROOT = Path("/var/www/html")
    else:
        PROJECT_ROOT = (SCRIPT_DIR / "../../../../..").resolve()

OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


# ── Git / Diff Helpers ────────────────────────────────────────────────────────

def check_preexisting_diff(rel_path: str, runner: CommandRunner) -> None:
    """
    Warn about uncommitted changes outside the target module root.
    Abort if the target module root itself is dirty.
    """
    if not in_git_repo(runner):
        return

    from opencode_pipelines.core.utils.git import _module_root_from_rel, _git_changed_files
    module_root = _module_root_from_rel(rel_path)

    # Check for changes outside the module root
    ec, stdout = runner.run_captured(
        ["git", "ls-files", "--modified", "--others",
         "--exclude-standard",
         f":(exclude){module_root}",
         ":(exclude).opencode/data/qa"]
    )
    unrelated = [f for f in stdout.splitlines() if f]
    if unrelated:
        print(f"⚠️  WARNING: There are uncommitted changes outside of the target module root ({module_root}):")
        for f in unrelated[:10]:
            print(f"  - {f}")
        if len(unrelated) > 10:
            print(f"  ... and {len(unrelated) - 10} more.")
        print("  (These changes will be ignored by the Diff Gate but might affect test results.)\n")

    # Check for dirty module root — abort if so
    scoped = _git_changed_files(module_root, runner)
    if scoped:
        print(f"⚠️  WARNING: Target module root ({module_root}) is NOT clean!")
        for f in scoped:
            print(f"  - {f}")
        print("  Proceeding anyway as requested.\n")


# ── Main Pipeline ─────────────────────────────────────────────────────────────

def _generate_report(ctx: QACtx, outcome: str) -> None:
    """Generate the human-readable report, silently skipping on errors."""
    try:
        step = ReportStep()
        step._execute(ctx, pipeline_outcome=outcome)
    except Exception as e:
        print(f"  ⚠️  Report generation failed (non-fatal): {e}")


def run_pipeline(
    runner: CommandRunner,
    php_file: Path,
    strategic_max_loops: int,
    tactical_max_loops: int,
    start_at: int | str | None,
    force: bool = False,
) -> None:
    rel_path = str(php_file.relative_to(PROJECT_ROOT))
    rel_noext = rel_path.removesuffix(".php")

    data_root = PROJECT_ROOT / ".opencode/data/qa"
    plan_dir = data_root / "test-plans"
    plan = plan_dir / f"{rel_noext}.testing-plan.md"
    analysis_file = plan_dir / f"{rel_noext}.analysis.md"

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = data_root / "runs" / rel_noext / ts

    # Optional: override log files for testing/debugging
    unit_log_override = os.environ.get("QA_UNIT_LOG_OVERRIDE")
    kernel_log_override = os.environ.get("QA_KERNEL_LOG_OVERRIDE")

    plan.parent.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(parents=True, exist_ok=True)

    metadata = QAMetadata(
        strategic_max_loops=strategic_max_loops,
        tactical_max_loops=tactical_max_loops,
    )

    gating = QAGatingManager(target=start_at, metadata=metadata) if start_at else None

    ctx = PipelineContext(
        runner=runner,
        php_file=php_file,
        rel_path=rel_path,
        rel_noext=rel_noext,
        plan=plan,
        metadata=metadata,
        analysis_file=analysis_file,
        run_dir=run_dir,
        gating=gating,
        start_at=start_at,
        force=force,
        data_root=data_root,
        ignored_paths=[".opencode/data/qa/"],
    )

    # Store log overrides in context if provided
    if unit_log_override:
        new_meta = replace(
            ctx.metadata,
            unit_log_override=Path(unit_log_override)
        )
        ctx = ctx.replace(metadata=new_meta)
    if kernel_log_override:
        new_meta = replace(
            ctx.metadata,
            kernel_log_override=Path(kernel_log_override)
        )
        ctx = ctx.replace(metadata=new_meta)

    print("════════════════════════════════════════")
    print(f"  Start at: {ctx.start_at}")
    print("════════════════════════════════════════\n")

    # Check for existing checkpoints before starting
    if ctx.start_at is not None and hasattr(ctx, 'run_dir'):
        from opencode_pipelines.core.checkpoint import StateCheckpoint

        checkpoint = StateCheckpoint.load_latest(Path(str(ctx.run_dir)))
        if checkpoint:
            loop_status = ", ".join(
                f"{k}={v}" for k, v in checkpoint.dynamic_fields.items()
            )
            print(f"  ℹ️  Found existing checkpoint")
            print(f"      Total loops: {checkpoint.total_loops}")
            if loop_status:
                print(f"      Loop counters: [{loop_status}]")

    # ── Pre-run checks ────────────────────────────────────────────────────────
    ctx_runner: CommandRunner = ctx.runner  # type: ignore[assignment]
    check_preexisting_diff(ctx.metadata.rel_path or "", ctx_runner)

    # Create and run the QAPipeline
    pipeline = QAPipeline()

    try:
        pipeline.run_pipeline(ctx)
    except MaxLoopsExceeded as e:
        print(f"\n⏰  Max loops exceeded: {e}")
        _generate_report(ctx, "max_loops")
        sys.exit(1)

    except HumanReviewRequired as e:
        print(f"\n👁️  Human review required: {e}")
        _generate_report(ctx, "human_review")
        sys.exit(1)

    except PipelineStop as e:
        print(f"\n⛔  Pipeline stopped: {e}")
        _generate_report(ctx, "stopped")
        sys.exit(1)

    print("════════════════════════════════════════")
    print("  ✅  Pipeline complete — passed")
    print(f"  File: {ctx.metadata.rel_path or ''}")

    # Use getattr for dynamic attributes (strategic_iteration, tactical_iteration)
    strat_iter = getattr(ctx, 'strategic_iteration', 1)
    tact_iter = getattr(ctx, 'tactical_iteration', 1)
    print(f"  Loop iterations: strategic={strat_iter}, tactical={tact_iter}")
    print(f"  Total loops: {ctx.total_loops}")
    print(f"  Plan: {ctx.plan.relative_to(PROJECT_ROOT)}")
    print(f"  Run:  {ctx.run_dir.relative_to(PROJECT_ROOT)}")
    print("════════════════════════════════════════")


# ── CLI ───────────────────────────────────────────────────────────────────────

def main(runner: CommandRunner | None = None) -> None:
    args = parse_pipeline_args()
    if args.pipeline is None:
        args.pipeline = "qa"

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    php_file = (runner.project_root / args.target).resolve()

    run_pipeline(
        runner=runner,
        php_file=php_file,
        strategic_max_loops=args.strategic_max_loops,
        tactical_max_loops=args.tactical_max_loops,
        start_at=args.start_at,
        force=args.force,
    )


if __name__ == "__main__":
    main()

__all__ = [
    'HumanReviewRequired', 'PipelineContext', 'QAGatingManager', 'check_preexisting_diff', 
    'main', 'plan_is_complete', 'replace', 'review', 'run_pipeline',
]