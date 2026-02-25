#!/usr/bin/env python3
"""
qa_implement.py

Loops over all ClassName.testing-plan.md files in a directory and implements tests.

Usage:
  python3 qa_implement.py <directory>

Only runs on plans where Implementation status is NOT_STARTED or IN_PROGRESS.
Skips plans where Implementation status is COMPLETE or Requires human review is YES.
"""

import os
import sys
import argparse
from pathlib import Path
from dataclasses import replace

# Resolve OC_RUN
SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")
PROJECT_ROOT = Path(_env_root).resolve() if _env_root else (SCRIPT_DIR / "../../../../../..").resolve()
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"

from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.core.blueprint import (
    PipelineContext, PlanFile, Status, PipelineStop, NonTestEditsDetected,
    validate_plan_detailed,
    snapshot_plan,
    enforce_tests_only_diff,
)


SLUG = "implement"


def run(ctx: PipelineContext) -> None:
    """Execute implementation logic (standalone)."""
    print("  ────────────────────────────────────")
    print("    Step 3: Implementing/Fixing")
    print("  ────────────────────────────────────")

    prompt = f"your plan is: {ctx.plan}"

    # Parity fix: the steps file never passes error logs to the agent in fix mode.
    # The orchestrator does this when ctx.tactical_loop > 1.
    if ctx.tactical_loop > 1:
        test_logs = ""
        for log_name in ("phpunit-unit.log", "phpunit-kernel.log"):
            log_path = ctx.run_dir / log_name
            if log_path.exists():
                test_logs += log_path.read_text(encoding="utf-8")
        prompt += f", fix mode: TRUE, error logs: {test_logs}"

    # Log implementation run
    log = ctx.run_dir / "implement.log.md"

    # run_oc logic (translated_prompt + oc-run.sh call)
    from opencode_pipelines.core.runner import translate_args
    translated_prompt = translate_args([prompt], ctx.runner.project_root)[0]

    # Run the agent
    env = os.environ.copy()
    env["OPENCODE_NO_TTY"] = "true"
    ec = ctx.runner.run(
        ["bash", str(OC_RUN), "run", "--agent", "qa-implementer", translated_prompt],
        log_file=log,
        env=env
    )

    if ec != 0:
        raise PipelineStop(f"Implementer failed with exit code {ec}")

    # Post-agent validation
    ok, reasons = validate_plan_detailed(ctx.plan)
    if not ok:
        print("    ⛔  Implementer corrupted the plan file:")
        for r in reasons:
            print(f"        - {r}")
        raise PipelineStop("Implementer corrupted the plan file")

    # Success snapshot
    snapshot_plan(ctx.plan, ctx.run_dir, "implemented")

    # Programmatically update the Pipeline State after the implementer finishes
    # Determine implementation status based on whether all gaps are attempted
    plan_content = ctx.plan.read_text(encoding="utf-8")
    has_not_started = "- [ ]" in plan_content

    new_status = Status.COMPLETE
    if has_not_started:
        new_status = Status.IN_PROGRESS

    PlanFile(ctx.plan).record_action(
        agent_slug="implementer",
        log_message=f"Implementer: implementation status set to {new_status.value}",
        implementation_status=new_status
    )

    print(f"    ✅  Orchestrator updated plan state to {new_status.value}")

    # Diff gate enforcement
    if not enforce_tests_only_diff(ctx.rel_path, ctx.plan, ctx.runner):
        PlanFile(ctx.plan).record_action(
            agent_slug="implementer",
            log_message="Orchestrator: Non-test edits detected. Marked plan for human review.",
            requires_human_review=True
        )
        print("⛔  Non-test edits detected. Marked plan for human review.")
        raise NonTestEditsDetected("Non-test edits detected in module root")


def main(runner: CommandRunner | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    args = parser.parse_args()

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    directory = Path(args.directory)
    if not directory.is_dir():
        print(f"Error: '{directory}' is not a directory")
        sys.exit(1)

    plans = sorted(directory.rglob("*.testing-plan.md"))
    if not plans:
        print(f"No testing plan files found in '{directory}'")
        sys.exit(0)

    print(f"Found {len(plans)} plan(s) in '{directory}'\n")

    implemented = skipped = errors = 0
    exit_code = 0

    for plan in plans:
        pf = PlanFile(plan)
        state = pf.read_state()

        if state.requires_human_review:
            print(f"⛔  Skipping (requires human review): {plan}")
            skipped += 1
            continue

        if state.implementation_status == Status.COMPLETE:
            print(f"✅  Skipping (already complete): {plan}")
            skipped += 1
            continue

        # Setup context for run()
        # In batch context, tactical_loop defaults to 0 (no fix mode)
        # We need to construct a reasonable context for the standalone run()
        rel_path = str(plan).replace(".testing-plan.md", ".php")
        rel_noext = str(plan).replace(".testing-plan.md", "")

        ctx = PipelineContext(
            runner=runner,
            php_file=PROJECT_ROOT / rel_path,
            rel_path=rel_path,
            rel_noext=rel_noext,
            plan=plan,
            run_dir=plan.parent, # Assuming run_dir is the same as plan dir in batch mode
            max_strategic_loops=1,
            max_tactical_retries=3,
            start_at=None,
            force=False,
            tactical_loop=0
        )

        print(f"🔨  Implementing: {plan}")
        try:
            run(ctx)
            implemented += 1
        except (PipelineStop, NonTestEditsDetected) as e:
            print(f"    ⚠️  Implementation failed for {plan}: {e}")
            errors += 1
            exit_code = 1
        except Exception as e:
            print(f"    ❌  Unexpected error for {plan}: {e}")
            errors += 1
            exit_code = 1

        print()

    print("─────────────────────────────────")
    print("Done.")
    print(f"  Implemented: {implemented}")
    print(f"  Skipped:     {skipped}")
    print(f"  Errors:      {errors}")

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
