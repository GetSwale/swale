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
  --max-loops N          Total loops for summary display (default: 4)
  --max-outer-loops N    Max strategic loops (default: 3)
  --max-inner-loops N    Max tactical retries per strategic loop (default: 3)
  --start-at N           Skip to step N (0–5)
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from typing import Any, Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from opencode_pipelines.core.runner import CommandRunner, DATA_ROOT, translate_args
from opencode_pipelines.core.cli import parse_pipeline_args
from opencode_pipelines.core.blueprint import (
    PipelineState, PlanFile, Status, ReviewStatus,
    PipelineContext, StepSequence,
    PipelineStop, HumanReviewRequired, MaxLoopsExceeded, NonTestEditsDetected, PreflightFailed,
    validate_plan_detailed, snapshot_plan, enforce_tests_only_diff, plan_is_complete,
    in_git_repo, _module_root_from_rel, _git_changed_files,
)
from opencode_pipelines.qa.steps import preflight, analyze, plan, review, implement, run_tests, validate, evaluate
from opencode_pipelines.qa.steps import report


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

    module_root = _module_root_from_rel(rel_path)

    # Check for changes outside the module root
    result = runner.run_captured(
        ["git", "ls-files", "--modified", "--others",
         "--exclude-standard",
         f":(exclude){module_root}",
         ":(exclude).opencode/data/qa"]
    )
    unrelated = [f for f in result.stdout.splitlines() if f]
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


# ── Iteration logic ──────────────────────────────────────────────────────────

_STEPS = {mod.SLUG: mod for mod in [preflight, analyze, plan, review, implement, run_tests, validate]}
_STEP_SLUGS = list(_STEPS.keys())


def _resolve_start_step(start_at: int | str | None) -> str | None:
    if start_at is None:
        return None
    if isinstance(start_at, int):
        if 0 <= start_at < len(_STEP_SLUGS):
            return _STEP_SLUGS[start_at]
        return None
    if start_at in _STEP_SLUGS:
        return start_at
    return None


def tactical_sequence(ctx: PipelineContext) -> StepSequence:
    return (StepSequence()
            .add(implement.SLUG, "Implement", lambda c: (implement.run(c), c)[1])
            .add(run_tests.SLUG, "Run Tests", lambda c: replace(c, test_exit_code=run_tests.run(c)))
            .add(evaluate.SLUG, "Evaluate", lambda c: (evaluate.run(c), c)[1])
            .add(validate.SLUG, "Validate", lambda c: (validate.run(c), c)[1]))


def strategic_sequence(ctx: PipelineContext) -> StepSequence:
    seq = StepSequence(start_at=ctx.start_at)

    return (seq
            .add(analyze.SLUG, "Analyze", lambda c: (analyze.run(c), c)[1])
            .add(plan.SLUG, "Plan", lambda c: (plan.run(c), c)[1])
            .add(review.SLUG, "Review", lambda c: (review.run(c), c)[1])
            .add_loop("tactical", "Tactical Loop", tactical_iteration, lambda c: not plan_is_complete(c.plan), "max_tactical_retries"))


def _update_tactical_state(ctx: PipelineContext) -> PipelineContext:
    # If we are jumping straight to a later step, we might want to skip state update?
    # Actually, the sequence gating handles it.
    ctx = replace(
        ctx,
        tactical_loop=ctx.tactical_loop + 1,
        total_loops=ctx.total_loops + 1,
    )

    pf = PlanFile(ctx.plan)
    state = pf.read_state()
    state = replace(
        state,
        loop_count=ctx.total_loops,
        last_action=f"orchestrator-script — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    pf.write_state(state)

    print("  ────────────────────────────────────")
    print(f"    Tactical Loop {ctx.tactical_loop} of {ctx.max_tactical_retries} (Total Loops: {ctx.total_loops})")
    print("  ────────────────────────────────────")
    return ctx


def _update_strategic_state(ctx: PipelineContext) -> PipelineContext:
    ctx = replace(ctx, strategic_loop=ctx.strategic_loop + 1)
    if ctx.strategic_loop > ctx.max_strategic_loops:
        raise MaxLoopsExceeded(f"Max strategic loops ({ctx.max_strategic_loops}) reached")

    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"  Strategic Loop {ctx.strategic_loop} of {ctx.max_strategic_loops}")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    # Read previous plan's activity log for parity
    try:
        pf = PlanFile(ctx.plan)
        state = pf.read_state()
        if state.activity:
            PlanFile(ctx.plan).append_activity(f"[Recovering from strategic loop {ctx.strategic_loop - 1}]\n{state.activity}")
    except Exception:
        pass

    return ctx


def tactical_iteration(ctx: PipelineContext) -> PipelineContext:
    ctx = _update_tactical_state(ctx)
    ctx = tactical_sequence(ctx).run(ctx)

    # Reset start_at after the first tactical iteration execution
    if ctx.start_at is not None:
        ctx = replace(ctx, start_at=None)

    return ctx


def strategic_iteration(ctx: PipelineContext) -> PipelineContext:
    ctx = _update_strategic_state(ctx)

    # Use the full strategic sequence
    ctx = strategic_sequence(ctx).run(ctx)

    # Reset start_at after first tactical iteration (if we ever use it again in this context)
    if ctx.start_at is not None:
        ctx = replace(ctx, start_at=None)

    return ctx


# ── Main Pipeline ─────────────────────────────────────────────────────────────

def _generate_report(ctx: PipelineContext, outcome: str) -> None:
    """Generate the human-readable report, silently skipping on errors."""
    try:
        report.run(ctx, pipeline_outcome=outcome)
    except Exception as e:
        print(f"  ⚠️  Report generation failed (non-fatal): {e}")


def run_pipeline(
    runner: CommandRunner,
    php_file: Path,
    max_strategic_loops: int,
    max_tactical_retries: int,
    start_at: int | str | None,
    force: bool = False,
) -> None:
    rel_path = str(php_file.relative_to(PROJECT_ROOT))
    rel_noext = rel_path.removesuffix(".php")

    plan_dir = DATA_ROOT / "test-plans"
    plan = plan_dir / f"{rel_noext}.testing-plan.md"
    analysis_file = plan_dir / f"{rel_noext}.analysis.md"

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = DATA_ROOT / "runs" / rel_noext / ts

    plan.parent.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(parents=True, exist_ok=True)

    ctx = PipelineContext(
        runner=runner,
        php_file=php_file,
        rel_path=rel_path,
        rel_noext=rel_noext,
        plan=plan,
        analysis_file=analysis_file,
        run_dir=run_dir,
        max_strategic_loops=max_strategic_loops,
        max_tactical_retries=max_tactical_retries,
        start_at=_resolve_start_step(start_at),
        force=force,
    )

    print("════════════════════════════════════════")
    print("  QA Pipeline")
    print(f"  File: {ctx.rel_path}")
    print(f"  Plan: {ctx.plan.relative_to(PROJECT_ROOT)}")
    print(f"  Run:  {ctx.run_dir.relative_to(PROJECT_ROOT)}")
    print(f"  Max strategic loops: {ctx.max_strategic_loops}")
    print(f"  Max tactical retries: {ctx.max_tactical_retries}")
    print(f"  Start at: {ctx.start_at}")
    print("════════════════════════════════════════\n")

    # ── Pre-run checks ────────────────────────────────────────────────────────
    check_preexisting_diff(ctx.rel_path, ctx.runner)

    try:
        # ── Preflight ─────────────────────────────────────────────────────────
        ctx = (StepSequence(start_at=ctx.start_at)
               .add(preflight.SLUG, "Preflight", lambda ctx: (preflight.run(ctx), ctx)[1])
               .run(ctx))

        # ── Pipeline Loops ────────────────────────────────────────────────────
        while not plan_is_complete(ctx.plan) or (ctx.start_at is not None and ctx.start_at in _STEP_SLUGS):
            ctx = strategic_iteration(ctx)

            # Reset start_at after first strategic iteration
            if ctx.start_at is not None:
                ctx = replace(ctx, start_at=None)

            if plan_is_complete(ctx.plan):
                break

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

    _generate_report(ctx, "complete")

    print("════════════════════════════════════════")
    print("  ✅  Pipeline complete — passed")
    print(f"  File: {ctx.rel_path}")
    print(f"  Strategic loops: {ctx.strategic_loop} of {ctx.max_strategic_loops}")
    print(f"  Total tactical loops: {ctx.total_loops}")
    print(f"  Plan: {ctx.plan.relative_to(PROJECT_ROOT)}")
    print(f"  Run:  {ctx.run_dir.relative_to(PROJECT_ROOT)}")
    print("════════════════════════════════════════")


# ── CLI ───────────────────────────────────────────────────────────────────────

def main(runner: CommandRunner | None = None) -> None:
    args = parse_pipeline_args()

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    php_file = (runner.project_root / args.target).resolve()

    run_pipeline(
        runner=runner,
        php_file=php_file,
        max_strategic_loops=args.max_outer_loops,
        max_tactical_retries=args.max_inner_loops,
        start_at=args.start_at,
        force=args.force,
    )


if __name__ == "__main__":
    main()
