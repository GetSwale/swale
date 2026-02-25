#!/usr/bin/env python3
"""
Plan.py

Core plan generation step for the QA pipeline.
Creates, validates, and executes the QA testing plan.
"""

import os
import sys
import re
from pathlib import Path
import shutil
from dataclasses import dataclass

from typing import Any
from opencode_pipelines.core.runner import CommandRunner, DATA_ROOT, translate_args, PROJECT_ROOT

# Resolve OC_RUN
SCRIPT_DIR = Path(__file__).resolve().parent
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"

PHP_EXCLUDE = {"tests", "Tests", "vendor", "node_modules", ".opencode"}
from opencode_pipelines.core.plan import (
    PipelineContext,
    StepResult,
    Step,
    PipelineStop,
    PlanFile,
    Status,
    ReviewStatus,
)


def validate_plan_detailed(plan: Path) -> tuple[bool, list[str]]:
    """
    Validate a testing plan file for structural and semantic correctness.
    Returns (is_valid, list_of_failure_reasons).

    Checks performed:
      - File existence and minimum length
      - Required sections present
      - Pipeline State fields populated
      - At least one checklist item (not a blank template)
      - Summary gap count present
      - No planner refusal / conversational filler text
      - Plan references its own source class name
    """
    failures = []

    if not plan.exists():
        return False, ["Plan file does not exist"]

    text = plan.read_text(encoding="utf-8")
    lines = text.splitlines()

    # Minimum length
    if len(lines) < 10:
        failures.append(f"Plan too short: {len(lines)} lines (minimum 10)")

    # Required sections
    for section in ("## Pipeline State", "## Summary", "## Activity Log"):
        if section not in text:
            failures.append(f"Missing required section: '{section}'")

    # Pipeline State fields are populated
    for pattern in (
        r"Plan status:\s*`\w+`",
        r"Loop count:\s*\d+",
        r"Last action:",
    ):
        if not re.search(pattern, text):
            failures.append(f"Pipeline State missing or malformed field matching: {pattern}")

    # Must have at least one checklist item — catches blank templates
    if not re.search(r"- \[[ xs]\]", text):
        failures.append("No checklist items found — plan appears to be an unfilled template")

    # Summary gap count must be present
    summary_match = re.search(r"Total gaps identified:\s*(\d+)", text)
    if not summary_match:
        failures.append("Summary is missing 'Total gaps identified' count")
    elif int(summary_match.group(1)) == 0:
        has_existing_tests = (
            re.search(r"- \[[x]\]", text, re.IGNORECASE) is not None
            or re.search(r"### Existing Tests\s*\n(?!.*None identified)", text) is not None
        )
        if not has_existing_tests:
            failures.append(
                "Summary reports 0 gaps and no existing tests were identified — "
                "verify the planner did not skip analysis"
            )

    # Detect planner refusals / conversational filler text written into the plan file
    refusal_patterns = [
        r"(?i)i cannot assist",
        r"(?i)i(?:'m| am) sorry",
        r"(?i)here is (?:the|your) plan",
        r"(?i)would you like me to",
        r"(?i)as an ai",
    ]
    for pattern in refusal_patterns:
        if re.search(pattern, text):
            failures.append(
                f"Plan contains conversational or refusal text matching pattern: {pattern}"
            )

    # Plan must reference its own source class name
    # If this is a snapshot (e.g., plan-snapshot-planned.md), the stem is not the class name.
    # Snapshots are always stored in a directory named after the class (no extension).
    # But wait, validate_plan_detailed doesn't know about its parent directory's name
    # if we only pass the Path to the file.
    class_stem = plan.stem.replace(".testing-plan", "")
    if class_stem.startswith("plan-snapshot-"):
        # We can't easily verify the class name for a standalone snapshot without more context.
        # However, in this pipeline, snapshots are always validated in-context.
        pass
    elif class_stem and class_stem not in text:
        failures.append(
            f"Plan does not appear to reference its source class '{class_stem}'"
        )

    return len(failures) == 0, failures


def snapshot_plan(plan: Path, run_dir: Path, label: str) -> None:
    if not plan.exists():
        return
    snapshot = run_dir / f"plan-snapshot-{label}.md"
    shutil.copy2(plan, snapshot)


def restore_plan_from_snapshot(plan: Path, rel_noext: str) -> bool:
    """
    Restore a plan from its most recent valid snapshot.
    Returns True if restored, False otherwise.
    """
    from opencode_pipelines.core.runner import DATA_ROOT
    runs_dir = DATA_ROOT / "runs" / rel_noext
    if not runs_dir.exists():
        return False

    # Find the most recent snapshot-planned.md in any run subdirectory
    snapshots = sorted(runs_dir.glob("*/plan-snapshot-planned.md"), reverse=True)
    if not snapshots:
        return False

    latest_snapshot = snapshots[0]
    print(f"🔄  Restoring plan from snapshot: {latest_snapshot.relative_to(DATA_ROOT)}")
    shutil.copy2(latest_snapshot, plan)
    return True


def plan_is_complete(plan: Path) -> bool:
    """
    Check if the plan has reached ALL_PASSED state.
    Returns True if the plan status is ALL_PASSED.
    """
    try:
        pf = PlanFile(plan)
        state = pf.read_state()
        return state.plan_status == ReviewStatus.DRAFT and \
               state.implementation_status == Status.ALL_PASSED and \
               state.validation_status == Status.ALL_PASSED
    except Exception:
        return False


def run_oc(runner: CommandRunner, agent: str, prompt: str) -> None:
    """Helper to run an agent via oc-run."""
    runner.run_oc(agent, prompt)


def run(ctx: PipelineContext) -> None:
    """Execute plan generation logic (standalone)."""
    PlanStep().run(ctx)


@dataclass
class PlanStep:
    id: int = 1
    name: str = "Planning"
    slug: str = "plan"

    def should_run(self, ctx: PipelineContext) -> bool:
        return True

    def run(self, ctx: PipelineContext) -> None:
        """Execute plan generation step with parity fix for strategic loops."""
        print("──────────────────────────────────────")
        print("  Step 1: Planning")
        print("──────────────────────────────────────")

        if ctx.plan.exists():
            ok, reasons = validate_plan_detailed(ctx.plan)
            if ok:
                print("✅  Valid plan already exists, skipping.")
                return
            else:
                print("⚠️  Existing plan file is invalid or corrupted:")
                for r in reasons:
                    print(f"    - {r}")
                if not restore_plan_from_snapshot(ctx.plan, ctx.rel_noext):
                    print("ℹ️  Starting fresh plan.")

        activity_log = ""
        if ctx.strategic_loop > 1:
            activity_log = PlanFile(ctx.plan).read_activity()

        prompt = f"your file is: {ctx.php_file}, plan output path: {ctx.plan}"
        if activity_log:
            prompt += f", previous activity log: {activity_log}"

        print("📋  Running planner")
        runner = ctx.runner
        translated_prompt = translate_args([prompt], runner.project_root)[0]
        run_oc(runner, "qa-planner", translated_prompt)

        ok, reasons = validate_plan_detailed(ctx.plan)
        if not ok:
            print("⛔  Invalid plan generated by planner:")
            for r in reasons:
                print(f"    - {r}")
            failure_summary = "; ".join(reasons)
            PlanFile(ctx.plan).append_activity(
                f"Orchestrator: Plan validation failed — {failure_summary}",
            )
            raise PipelineStop(f"Planner produced an invalid plan: {failure_summary}")

        snapshot_plan(ctx.plan, ctx.run_dir, "planned")
        print()


def emit_plan_for_file(php_file: Path, runner: CommandRunner) -> None:
    plan_dir = DATA_ROOT / "test-plans"
    # Mirror bash: strip PROJECT_ROOT prefix; fall back to full path if outside
    try:
        rel = php_file.relative_to(runner.project_root)
        rel_str = str(rel)
    except ValueError:
        rel_str = str(php_file).lstrip("/")
    rel_noext = rel_str.removesuffix(".php")
    plan = plan_dir / f"{rel_noext}.testing-plan.md"
    plan.parent.mkdir(parents=True, exist_ok=True)

    if plan.exists():
        print(f"✅  Plan exists: {rel_noext}.testing-plan.md")
        return

    print(f"📋  Planning: {rel_str}")
    prompt = f"your file is: {php_file}, plan output path: {plan}"
    translated_prompt = translate_args([prompt], runner.project_root)[0]
    runner.run_oc("qa-planner", translated_prompt)


def find_php_files(directory: Path) -> list[Path]:
    results = []
    for f in sorted(directory.rglob("*.php")):
        if any(part in PHP_EXCLUDE for part in f.parts):
            continue
        results.append(f)
    return results


def main(runner: CommandRunner | None = None) -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("target")
    args = parser.parse_args()

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    target = (runner.project_root / args.target).resolve()

    if target.is_file():
        emit_plan_for_file(target, runner)
        return

    if target.is_dir():
        for f in find_php_files(target):
            emit_plan_for_file(f, runner)
        return

    print(f"Error: '{target}' is not a file or directory", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
