#!/usr/bin/env python3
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
from datetime import datetime
from pathlib import Path
from opencode_pipelines.core.runner import CommandRunner


# ── Path Resolution ───────────────────────────────────────────────────────────

SCRIPT_DIR = Path(__file__).resolve().parent
# Allow tests (and CI) to override the project root via environment variable.
# In production this resolves to the actual project root 4 levels above this script.
_env_root = os.environ.get("QA_PROJECT_ROOT")
PROJECT_ROOT = Path(_env_root).resolve() if _env_root else (SCRIPT_DIR / "../../../..").resolve()
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


# ── Plan File Helpers ─────────────────────────────────────────────────────────

def plan_field(key: str, plan: Path) -> str:
    """
    Extract a value from a plan file line matching the given key.
    Handles both backtick-wrapped (`VALUE`) and plain values.
    Mirrors the awk logic in the bash original.
    """
    if not plan.exists():
        return ""
    for line in plan.read_text(encoding="utf-8").splitlines():
        if key in line and ":" in line:
            _, _, value = line.partition(":")
            value = value.strip().strip("`").strip("*").strip()
            return value
    return ""


def set_plan_field(key: str, value: str, plan: Path) -> None:
    """
    Update a field value in a plan file in-place.
    Preserves backtick style if the existing line uses it.
    """
    if not plan.exists():
        return
    text = plan.read_text(encoding="utf-8")
    if key not in text:
        return

    lines = text.splitlines(keepends=True)
    updated = []
    for line in lines:
        if key in line and ":" in line:
            if "`" in line:
                # Replace backtick-wrapped value: ... key...: `OLD` -> ... key...: `NEW`
                line = re.sub(r"(`)[^`]*(`)", f"`{value}`", line, count=1)
            else:
                # Plain value: key...: OLD -> key...: NEW
                prefix, _, _ = line.partition(":")
                line = f"{prefix}: {value}\n"
        updated.append(line)
    plan.write_text("".join(updated), encoding="utf-8")


def validate_plan(plan: Path) -> bool:
    """Return True if the plan file exists, has >=10 lines, and contains '## Pipeline State'."""
    if not plan.exists():
        return False
    text = plan.read_text(encoding="utf-8")
    if len(text.splitlines()) < 10:
        return False
    if "## Pipeline State" not in text:
        return False
    return True


def plan_is_complete(plan: Path) -> bool:
    """Return True if the plan is done (ALL_PASSED or requires human review)."""
    human_review = plan_field("Requires human review", plan)
    if human_review == "YES":
        return True
    return plan_field("Validation status", plan) == "ALL_PASSED"


def snapshot_plan(plan: Path, run_dir: Path, label: str) -> None:
    """Copy the plan file to run_dir as a labelled snapshot."""
    if plan.exists():
        shutil.copy2(plan, run_dir / f"plan-snapshot-{label}.md")


def restore_plan_from_snapshot(plan: Path, rel_noext: str) -> bool:
    """
    Attempt to restore the plan from the most recent valid snapshot.
    Returns True if restoration succeeded.
    """
    print("🔍  Attempting to restore plan from the most recent valid snapshot...")
    runs_dir = PROJECT_ROOT / ".opencode/pipelines/qa/data/runs" / rel_noext
    if not runs_dir.is_dir():
        print("ℹ️  No previous runs found for restoration.")
        return False

    label_priority = ["validated", "implemented", "reviewed", "planned"]
    for run in sorted(runs_dir.iterdir(), reverse=True):
        if not run.is_dir():
            continue
        for label in label_priority:
            snapshot = run / f"plan-snapshot-{label}.md"
            if snapshot.exists() and validate_plan(snapshot):
                print(f"✅  Restored plan from: {snapshot.relative_to(PROJECT_ROOT)}")
                shutil.copy2(snapshot, plan)
                return True

    print("❌  No valid snapshots found.")
    return False


def append_activity_log(plan: Path, message: str) -> None:
    """Append a timestamped entry to the Activity Log section of the plan."""
    if not plan.exists():
        return
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"- {ts} — {message}"
    text = plan.read_text(encoding="utf-8")
    if "## Activity Log" in text:
        text = text.replace(
            "## Activity Log",
            f"## Activity Log\n{entry}",
            1,
        )
        plan.write_text(text, encoding="utf-8")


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
    result = subprocess.run(
        ["git", "-C", str(runner.project_root), "ls-files", "--modified", "--others",
         "--exclude-standard", scope],
        capture_output=True, text=True,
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
        if f.startswith(".opencode/pipelines/qa/data/"):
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
        append_activity_log(plan, f"Orchestrator: Diff Gate failed (non-test files modified: {log_msg})")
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
    result = subprocess.run(
        ["git", "-C", str(runner.project_root), "ls-files", "--modified", "--others",
         "--exclude-standard",
         f":(exclude){module_root}",
         ":(exclude).opencode/pipelines/qa/data"],
        capture_output=True, text=True,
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

def run_cmd(runner: CommandRunner, cmd: list[str], log_file: Path | None = None) -> int:
    """
    Run a command using the provided runner, optionally teeing to a log file.
    """
    if log_file:
        # We reuse the runner's project_root and cwd logic but with teeing
        with open(log_file, "a", encoding="utf-8") as fh:
            with subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=runner.project_root,
            ) as proc:
                if proc.stdout:
                    for line in proc.stdout:
                        print(line, end="")
                        fh.write(line)
                proc.wait()
                return proc.returncode
    return runner.run(cmd)


def run_oc(runner: CommandRunner, agent: str, prompt: str, log_file: Path | None = None) -> int:
    """Run an opencode agent, optionally teeing to a log file."""
    if log_file:
        return run_cmd(runner, ["bash", str(runner.oc_run_path), "run", "--agent", agent, prompt], log_file=log_file)
    return runner.run_oc(agent, prompt)


# ── Pipeline Steps ────────────────────────────────────────────────────────────

def step_preflight(runner: CommandRunner, run_dir: Path) -> None:
    print("──────────────────────────────────────")
    print("  Step 0: Preflight")
    print("──────────────────────────────────────")
    log = run_dir / "preflight.log.md"
    ec = run_cmd(
        runner,
        ["python3", "-m", "opencode_pipelines.qa.steps.preflight"],
        log_file=log,
    )
    if ec != 0:
        sys.exit(ec)
    print()


def step_plan(
    runner: CommandRunner,
    php_file: Path,
    plan: Path,
    run_dir: Path,
    rel_noext: str,
    activity_log: str = "",
) -> None:
    print("──────────────────────────────────────")
    print("  Step 1: Planning")
    print("──────────────────────────────────────")

    if plan.exists() and not validate_plan(plan):
        print("⚠️  Existing plan file is invalid or corrupted.")
        if not restore_plan_from_snapshot(plan, rel_noext):
            print("ℹ️  Starting fresh plan.")

    prompt = f"your file is: {php_file}, plan output path: {plan}"
    if activity_log:
        prompt += f", previous activity log: {activity_log}"

    print("📋  Running planner")
    log = run_dir / "plan.log.md"
    run_oc(runner, "qa-planner", prompt, log_file=log)

    if not validate_plan(plan):
        print("⛔  Invalid plan generated by planner. Aborting.")
        sys.exit(1)

    snapshot_plan(plan, run_dir, "planned")
    print()


def step_review(runner: CommandRunner, php_file: Path, plan: Path, run_dir: Path, start_at: int | None) -> None:
    print("──────────────────────────────────────")
    print("  Step 2: Reviewing")
    print("──────────────────────────────────────")

    human_review = plan_field("Requires human review", plan)
    if human_review == "YES" and start_at != 2:
        print("⛔  Plan flagged for human review — stopping")
        sys.exit(1)

    log = run_dir / "review.log.md"
    run_oc(runner, "qa-reviewer", f"your file is: {php_file}, plan is: {plan}", log_file=log)

    if not validate_plan(plan):
        print("⛔  Reviewer corrupted the plan file. Aborting.")
        sys.exit(1)

    snapshot_plan(plan, run_dir, "reviewed")
    print()


def step_implement(runner: CommandRunner, plan: Path, run_dir: Path, tactical_retry: int) -> None:
    print("    Step 3: Implementing/Fixing")
    prompt = f"your plan is: {plan}"

    if tactical_retry > 1:
        test_logs = ""
        for log_name in ("phpunit-unit.log", "phpunit-kernel.log"):
            log_path = run_dir / log_name
            if log_path.exists():
                test_logs += log_path.read_text(encoding="utf-8")
        prompt += f", fix mode: TRUE, error logs: {test_logs}"

    log = run_dir / "implement.log.md"
    run_oc(runner, "qa-implementer", prompt, log_file=log)

    if not validate_plan(plan):
        print("    ⛔  Implementer corrupted the plan file. Aborting.")
        sys.exit(1)

    snapshot_plan(plan, run_dir, "implemented")


def step_run_tests(runner: CommandRunner, php_file: Path, run_dir: Path) -> int:
    print("    Step 4: Running tests")
    ec = run_cmd(
        runner,
        ["python3", "-m", "opencode_pipelines.qa.steps.run_tests", str(php_file), str(run_dir)],
    )
    return ec


def step_validate(runner: CommandRunner, plan: Path, run_dir: Path, test_ec: int) -> None:
    print("    Step 5: Validating")
    log = run_dir / "validate.log.md"
    run_oc(
        runner,
        "qa-validator",
        f"your plan is: {plan}, test exit code: {test_ec}, test logs: {run_dir}",
        log_file=log,
    )

    if not validate_plan(plan):
        print("    ⛔  Validator corrupted the plan file. Aborting.")
        sys.exit(1)

    snapshot_plan(plan, run_dir, "validated")


# ── Main Pipeline ─────────────────────────────────────────────────────────────

def run_pipeline(
    runner: CommandRunner,
    php_file: Path,
    max_strategic_loops: int,
    max_tactical_retries: int,
    start_at: int | None,
) -> None:
    rel_path = str(php_file.relative_to(PROJECT_ROOT))
    rel_noext = rel_path.removesuffix(".php")

    plan_dir = PROJECT_ROOT / ".opencode/pipelines/qa/data/test-plans"
    plan = plan_dir / f"{rel_noext}.testing-plan.md"

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = PROJECT_ROOT / ".opencode/pipelines/qa/data/runs" / rel_noext / ts

    plan.parent.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(parents=True, exist_ok=True)

    print("════════════════════════════════════════")
    print("  QA Pipeline")
    print(f"  File: {rel_path}")
    print(f"  Plan: {plan.relative_to(PROJECT_ROOT)}")
    print(f"  Run:  {run_dir.relative_to(PROJECT_ROOT)}")
    print(f"  Max strategic loops: {max_strategic_loops}")
    print(f"  Max tactical retries: {max_tactical_retries}")
    print("════════════════════════════════════════\n")

    # ── Pre-run checks ────────────────────────────────────────────────────────
    check_preexisting_diff(rel_path, runner)

    # ── Step 0: Preflight ─────────────────────────────────────────────────────
    if start_at is None or start_at == 0:
        step_preflight(runner, run_dir)

    # ── Step 1 + 2 (initial, before the strategic loop) ──────────────────────
    if start_at is None or start_at <= 1:
        step_plan(runner, php_file, plan, run_dir, rel_noext)

    if start_at is None or start_at <= 2:
        step_review(runner, php_file, plan, run_dir, start_at)

    # ── Strategic + Tactical loops ────────────────────────────────────────────
    loop_count = 0
    strategic_loop_count = 0
    _start_at = start_at  # mutable copy to reset after first iteration

    while not plan_is_complete(plan) or (_start_at is not None and _start_at >= 1):
        strategic_loop_count += 1

        if strategic_loop_count > max_strategic_loops:
            print(f"⛔  Max strategic loops ({max_strategic_loops}) reached. Stopping.")
            sys.exit(1)

        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print(f"  Strategic Loop {strategic_loop_count} of {max_strategic_loops}")
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

        # Strategic re-plan
        if _start_at is None or _start_at <= 1:
            activity_log = ""
            if strategic_loop_count > 1:
                # Extract Activity Log section for context
                text = plan.read_text(encoding="utf-8")
                in_log = False
                log_lines = []
                for line in text.splitlines():
                    if "## Activity Log" in line:
                        in_log = True
                        continue
                    if in_log:
                        if line.strip() == "---":
                            break
                        log_lines.append(line)
                activity_log = "\n".join(log_lines).strip()

            step_plan(runner, php_file, plan, run_dir, rel_noext, activity_log=activity_log)

        # Strategic re-review
        if _start_at is None or _start_at <= 2:
            step_review(runner, php_file, plan, run_dir, _start_at)
            if plan_field("Requires human review", plan) == "YES":
                print("⛔  Plan flagged for human review — stopping")
                sys.exit(1)

        # ── Tactical sub-loop ─────────────────────────────────────────────────
        tactical_retry_count = 0

        while not plan_is_complete(plan) or (_start_at is not None and _start_at >= 3):
            tactical_retry_count += 1
            loop_count += 1
            set_plan_field("Loop count", str(loop_count), plan)
            set_plan_field(
                "Last action",
                f"orchestrator-script — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                plan,
            )

            print("  ────────────────────────────────────")
            print(f"    Tactical Loop {tactical_retry_count} of {max_tactical_retries} (Total Loops: {loop_count})")
            print("  ────────────────────────────────────")

            if tactical_retry_count > max_tactical_retries:
                print(f"    ⚠️  Max tactical retries ({max_tactical_retries}) reached. Escalating to strategic loop.")
                loop_count -= 1
                set_plan_field("Loop count", str(loop_count), plan)
                break

            # Step 3
            if _start_at is None or _start_at <= 3:
                step_implement(runner, plan, run_dir, tactical_retry_count)
                if not enforce_tests_only_diff(rel_path, plan, runner):
                    set_plan_field("Requires human review", "YES", plan)
                    print("⛔  Non-test edits detected. Marked plan for human review.")
                    sys.exit(1)

            # Step 4
            if _start_at is None or _start_at <= 4:
                test_ec = step_run_tests(runner, php_file, run_dir)
            else:
                ec_file = run_dir / "tests.exitcode"
                test_ec = int(ec_file.read_text().strip()) if ec_file.exists() else 1

            # Step 5
            if _start_at is None or _start_at <= 5:
                step_validate(runner, plan, run_dir, test_ec)

            human_review = plan_field("Requires human review", plan)
            val_status = plan_field("Validation status", plan)

            if human_review == "YES":
                print("⛔  Plan flagged for human review — stopping tactical loop")
                break

            if val_status == "ALL_PASSED":
                print("✨  Tactical success!")
                break

            _start_at = None  # reset after first use

        _start_at = None  # reset after first strategic iteration

        if plan_is_complete(plan):
            break

    print("════════════════════════════════════════")
    print("  ✅  Pipeline complete — passed")
    print(f"  File: {rel_path}")
    print(f"  Strategic loops: {strategic_loop_count} of {max_strategic_loops}")
    print(f"  Total tactical loops: {loop_count}")
    print(f"  Plan: {plan.relative_to(PROJECT_ROOT)}")
    print(f"  Run:  {run_dir.relative_to(PROJECT_ROOT)}")
    print("════════════════════════════════════════")


# ── CLI ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="QA pipeline for a single PHP class file."
    )
    parser.add_argument("file", help="Path to the PHP class file")
    parser.add_argument("--max-loops", type=int, default=4,
                        help="Total loops for summary display (default: 4)")
    parser.add_argument("--max-outer-loops", type=int, default=3,
                        help="Max strategic loops (default: 3)")
    parser.add_argument("--max-inner-loops", type=int, default=3,
                        help="Max tactical retries per strategic loop (default: 3)")
    parser.add_argument("--start-at", type=int, default=None,
                        help="Skip to step N (0–5)")
    args = parser.parse_args()

    php_file = (PROJECT_ROOT / args.file).resolve()

    if not php_file.exists():
        print(f"Error: '{php_file}' is not a file", file=sys.stderr)
        sys.exit(1)

    if php_file.suffix != ".php":
        print(f"Error: '{php_file}' is not a PHP file", file=sys.stderr)
        sys.exit(1)

    runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    run_pipeline(
        runner=runner,
        php_file=php_file,
        max_strategic_loops=args.max_outer_loops,
        max_tactical_retries=args.max_inner_loops,
        start_at=args.start_at,
    )


if __name__ == "__main__":
    main()
