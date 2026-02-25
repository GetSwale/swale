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
from opencode_pipelines.core.plan import (
    PipelineState, PlanFile, Status, ReviewStatus,
    PipelineContext, Step, StepResult, SimpleStep, StepSequence, run_steps,
    PipelineStop, HumanReviewRequired, MaxLoopsExceeded, NonTestEditsDetected, PreflightFailed,
)
from opencode_pipelines.qa.steps.plan import (
    PlanStep, validate_plan_detailed, plan_is_complete, snapshot_plan, restore_plan_from_snapshot
)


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

def in_git_repo(runner: CommandRunner) -> bool:
    """Return True if the project root is inside a git repository."""
    if not shutil.which("git"):
        return False
    ec = runner.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
    )
    return ec == 0


def _module_root_from_rel(rel_path: str) -> str:
    """Extract web/modules/custom/<module> from a relative path, or fall back to dirname."""
    m = re.match(r"(web/modules/custom/[^/]+)/.*", rel_path)
    if m:
        return m.group(1)
    return str(Path(rel_path).parent)


def _git_changed_files(scope: str, runner: CommandRunner) -> list[str]:
    result = runner.run_captured(
        ["git", "ls-files", "--modified", "--others", "--exclude-standard", scope]
    )
    return [f for f in result.stdout.splitlines() if f]


def enforce_tests_only_diff(rel_path: str, plan: Path, runner: CommandRunner) -> bool:
    """
    Fail if non-test files were modified within the module root.
    Returns True if clean, False if disallowed changes detected.
    """
    if not in_git_repo(runner):
        print("ℹ️  Not a git repo (or git missing) — skipping diff gate.")
        return True

    module_root = _module_root_from_rel(rel_path)
    changed = _git_changed_files(module_root, runner)

    if not changed:
        print(f"ℹ️  No unpermitted file changes detected in module root: {module_root}")
        return True

    bad = []
    for f in changed:
        if f.startswith(".opencode/data/qa/"):
            continue
        if f.startswith(".opencode/"):
            continue
        if f in (".gitignore", "composer.json", "composer.lock"):
            continue
        if "/tests/" in f or "/Tests/" in f or f.endswith("Test.php"):
            continue
        bad.append(f)

    if bad:
        print(f"⛔  Diff gate failed: non-test files were modified in {module_root}:")
        for f in bad:
            print(f"  - {f}")
        log_msg = ", ".join(bad)
        PlanFile(plan).append_activity(f"Orchestrator: Diff Gate failed (non-test files modified: {log_msg})")
        return False

    return True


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
        print(f"⛔  CRITICAL ERROR: Target module root ({module_root}) is NOT clean!")
        for f in scoped:
            print(f"  - {f}")
        print("  The Diff Gate WILL fail after implementation if these files remain.")
        print("  Aborting to avoid wasting AI time.")
        print("  Recommendation: Commit or stash these changes before proceeding.\n")
        sys.exit(1)


# ── Subprocess Helpers ────────────────────────────────────────────────────────

def run_cmd(runner: CommandRunner, cmd: list[str], log_file: Path | None = None, **kwargs: Any) -> int:
    """
    Run a command using the provided runner, optionally teeing to a log file.
    """
    if log_file:
        return runner.run_captured(cmd, log_file=log_file, **kwargs).returncode
    return runner.run(cmd, **kwargs)


def run_oc(runner: CommandRunner, agent: str, prompt: str, log_file: Path | None = None) -> int:
    """Run an opencode agent, optionally teeing to a log file."""
    # Since we are running INSIDE ddev, and oc-run.sh uses docker (available via socket),
    # we can run oc-run.sh directly.
    # Translate all project root paths to /workspace for the agent
    translated_prompt = translate_args([prompt], runner.project_root)[0]

    # Disable TTY for agent runs within the pipeline to avoid \r artifacts (stair-stepping)
    env = os.environ.copy()
    env["OPENCODE_NO_TTY"] = "true"

    if log_file:
        return run_cmd(runner, ["bash", str(runner.oc_run_path), "run", "--agent", agent, translated_prompt], log_file=log_file, env=env)

    # When not using run_cmd (which calls run_captured), we need to ensure the runner.run_oc
    # call also respects the NO_TTY environment variable.
    # CommandRunner.run_oc calls sys.executable -m opencode_pipelines.core.runner run ...
    # which eventually calls cmd_run.
    return runner.run_oc(agent, translated_prompt, env=env)


def step_wrapper(ctx: PipelineContext, step: PlanStep) -> StepResult:
    """Wrapper to convert PlanStep into a StepSequence-compatible callable."""
    result = step.run(ctx)
    return result


# ── Pipeline Steps ───────────────────────────────────────────────────────────

def step_preflight(ctx: PipelineContext) -> PipelineContext:
    print("──────────────────────────────────────")
    print("  Step 0: Preflight")
    print("──────────────────────────────────────")
    log = ctx.run_dir / "preflight.log.md"
    ec = run_cmd(
        ctx.runner,
        ["python3", "-u", "-m", "opencode_pipelines.qa.steps.preflight"],
        log_file=log,
    )
    if ec != 0:
        raise PreflightFailed(f"Preflight checks failed with exit code {ec}")
    print()
    return ctx


def step_review(ctx: PipelineContext) -> PipelineContext:
    print("──────────────────────────────────────")
    print("  Step 2: Reviewing")
    print("──────────────────────────────────────")

    pf = PlanFile(ctx.plan)
    state = pf.read_state()
    if state.requires_human_review and ctx.start_at != "review" and not ctx.force:
        raise HumanReviewRequired("Plan flagged for human review — stopping")

    log = ctx.run_dir / "review.log.md"
    run_oc(ctx.runner, "qa-reviewer", f"your file is: {ctx.php_file}, plan is: {ctx.plan}", log_file=log)

    ok, reasons = validate_plan_detailed(ctx.plan)
    if not ok:
        print("⛔  Reviewer corrupted the plan file:")
        for r in reasons:
            print(f"    - {r}")
        raise PipelineStop("Reviewer corrupted the plan file")

    snapshot_plan(ctx.plan, ctx.run_dir, "reviewed")
    print()
    return ctx


def step_implement(ctx: PipelineContext) -> PipelineContext:
    print("    Step 3: Implementing/Fixing")
    prompt = f"your plan is: {ctx.plan}"

    if ctx.tactical_loop > 1:
        test_logs = ""
        for log_name in ("phpunit-unit.log", "phpunit-kernel.log"):
            log_path = ctx.run_dir / log_name
            if log_path.exists():
                test_logs += log_path.read_text(encoding="utf-8")
        prompt += f", fix mode: TRUE, error logs: {test_logs}"

    log = ctx.run_dir / "implement.log.md"
    run_oc(ctx.runner, "qa-implementer", prompt, log_file=log)

    ok, reasons = validate_plan_detailed(ctx.plan)
    if not ok:
        print("    ⛔  Implementer corrupted the plan file:")
        for r in reasons:
            print(f"        - {r}")
        raise PipelineStop("Implementer corrupted the plan file")

    snapshot_plan(ctx.plan, ctx.run_dir, "implemented")

    if not enforce_tests_only_diff(ctx.rel_path, ctx.plan, ctx.runner):
        pf = PlanFile(ctx.plan)
        state = pf.read_state()
        # Note: state is frozen, but PlanFile.write_state handles it?
        # Actually PipelineState is frozen=True now, so we must replace
        state = replace(state, requires_human_review=True)
        pf.write_state(state)
        print("⛔  Non-test edits detected. Marked plan for human review.")
        raise NonTestEditsDetected("Non-test edits detected in module root")

    return ctx


def step_run_tests(ctx: PipelineContext) -> PipelineContext:
    print("    Step 4: Running tests")
    ec = run_cmd(
        ctx.runner,
        ["python3", "-m", "opencode_pipelines.qa.steps.run_tests", str(ctx.php_file), str(ctx.run_dir)],
    )
    return replace(ctx, test_exit_code=ec)


def step_validate(ctx: PipelineContext) -> PipelineContext:
    print("    Step 5: Validating")

    test_ec = ctx.test_exit_code
    if test_ec is None and ctx.start_at == "validate":
         ec_file = ctx.run_dir / "tests.exitcode"
         test_ec = int(ec_file.read_text().strip()) if ec_file.exists() else 1

    log = ctx.run_dir / "validate.log.md"
    run_oc(
        ctx.runner,
        "qa-validator",
        f"your plan is: {ctx.plan}, test exit code: {test_ec}, test logs: {ctx.run_dir}",
        log_file=log,
    )

    ok, reasons = validate_plan_detailed(ctx.plan)
    if not ok:
        print("    ⛔  Validator corrupted the plan file:")
        for r in reasons:
            print(f"        - {r}")
        raise PipelineStop("Validator corrupted the plan file")

    snapshot_plan(ctx.plan, ctx.run_dir, "validated")
    return ctx


# ── Iteration logic ──────────────────────────────────────────────────────────

def strategic_iteration(ctx: PipelineContext) -> PipelineContext:
    ctx = replace(ctx, strategic_loop=ctx.strategic_loop + 1)
    if ctx.strategic_loop > ctx.max_strategic_loops:
        raise MaxLoopsExceeded(f"Max strategic loops ({ctx.max_strategic_loops}) reached")

    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"  Strategic Loop {ctx.strategic_loop} of {ctx.max_strategic_loops}")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    # Read previous plan's activity log for parity
    previous_activity = ""
    if ctx.strategic_loop > 1:
        try:
            pf = PlanFile(ctx.plan)
            state = pf.read_state()
            previous_activity = state.activity or ""
        except Exception:
            previous_activity = ""

    # Add previous activity as a comment at the top of the plan
    if previous_activity:
        PlanFile(ctx.plan).append_activity(f"[Recovering from strategic loop {ctx.strategic_loop - 1}]\n{previous_activity}")

    pipeline = (StepSequence(start_at=ctx.start_at)
        .add("plan", "Plan", lambda ctx: step_wrapper(ctx, PlanStep()))
        .add("review", "Review", step_review))
    ctx = pipeline.run(ctx)

    # Tactical sub-loop
    ctx = replace(ctx, tactical_loop=0)
    while not plan_is_complete(ctx.plan):
        ctx = tactical_iteration(ctx)
        if ctx.tactical_loop >= ctx.max_tactical_retries and not plan_is_complete(ctx.plan):
            print(f"    ⚠️  Max tactical retries ({ctx.max_tactical_retries}) reached. Escalating to strategic loop.")
            break
        # Reset start_at after first tactical iteration to allow normal flow
        if ctx.start_at is not None:
            ctx = replace(ctx, start_at=None)

    return ctx


def tactical_iteration(ctx: PipelineContext) -> PipelineContext:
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

    pipeline = (StepSequence(start_at=ctx.start_at)
        .add("implement", "Implement", step_implement)
        .add("run_tests", "Run Tests", step_run_tests)
        .add("validate", "Validate", step_validate))
    ctx = pipeline.run(ctx)
    return ctx


# ── Main Pipeline ─────────────────────────────────────────────────────────────

def run_pipeline(
    runner: CommandRunner,
    php_file: Path,
    max_strategic_loops: int,
    max_tactical_retries: int,
    start_at: int | None,
    force: bool = False,
) -> None:
    rel_path = str(php_file.relative_to(PROJECT_ROOT))
    rel_noext = rel_path.removesuffix(".php")

    plan_dir = DATA_ROOT / "test-plans"
    plan = plan_dir / f"{rel_noext}.testing-plan.md"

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
        run_dir=run_dir,
        max_strategic_loops=max_strategic_loops,
        max_tactical_retries=max_tactical_retries,
        start_at=start_at,
        force=force,
    )

    print("════════════════════════════════════════")
    print("  QA Pipeline")
    print(f"  File: {ctx.rel_path}")
    print(f"  Plan: {ctx.plan.relative_to(PROJECT_ROOT)}")
    print(f"  Run:  {ctx.run_dir.relative_to(PROJECT_ROOT)}")
    print(f"  Max strategic loops: {ctx.max_strategic_loops}")
    print(f"  Max tactical retries: {ctx.max_tactical_retries}")
    print("════════════════════════════════════════\n")

    # ── Pre-run checks ────────────────────────────────────────────────────────
    check_preexisting_diff(ctx.rel_path, ctx.runner)

    try:
        # ── Step 0: Preflight ─────────────────────────────────────────────────────
        pipeline = (StepSequence(start_at=ctx.start_at)
            .add("preflight", "Preflight", step_preflight))
        ctx = pipeline.run(ctx)

        # ── Strategic loops ───────────────────────────────────────────────────────
        while not plan_is_complete(ctx.plan) or (ctx.start_at is not None and (isinstance(ctx.start_at, str) or ctx.start_at >= 0)):
            ctx = strategic_iteration(ctx)
            # Reset start_at after first strategic iteration
            if ctx.start_at is not None:
                ctx = replace(ctx, start_at=None)

            if plan_is_complete(ctx.plan):
                break

    except PipelineStop as e:
        print(f"\n⛔  Pipeline stopped: {e}")
        sys.exit(1)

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
