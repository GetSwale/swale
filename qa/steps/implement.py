#!/usr/bin/env python3
"""
qa_implement.py

Loops over all ClassName.testing-plan.md files in a directory and implements tests.

Usage:
  python3 qa_implement.py <directory>

Only runs on plans where Implementation status is NOT_STARTED or IN_PROGRESS.
Skips plans where Implementation status is COMPLETE or Requires human review is YES.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

# Resolve OC_RUN
SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")
PROJECT_ROOT = (
    Path(_env_root).resolve()
    if _env_root
    else (SCRIPT_DIR / "../../../../../..").resolve()
)
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"

# Import domain types for status checking
from opencode_pipelines.core.domain_types import ImplementationStatus
from opencode_pipelines.core.exceptions import NonTestEditsDetected, PipelineStop
from opencode_pipelines.core.gating import create_gating_manager_from_context
from opencode_pipelines.core.plan import PlanFile, snapshot_plan, validate_plan_detailed
from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.utils import enforce_tests_only_diff
from opencode_pipelines.qa.models import QACtx, QAMetadata


class ImplementStep(BaseStep[QAMetadata]):
    """Implementation step that implements tests based on plans."""

    def __init__(self) -> None:
        super().__init__(name="Implement", slug="implement")

    def run(self, ctx: QACtx) -> QACtx:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            Updated context after execution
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

    def _execute(self, ctx: QACtx) -> QACtx:
        """Execute implementation logic (standalone)."""
        print("  ────────────────────────────────────")
        print("    Step 3: Implementing/Fixing")
        print("  ────────────────────────────────────")

        prompt = f"your plan is: {ctx.plan}"

        # Parity fix: the steps file never passes error logs to the agent in fix mode.
        # The orchestrator does this when tactical iteration > 1.
        tact_iter = ctx.metadata.tactical_iteration
        if tact_iter > 1:
            test_logs = ""
            for log_name in ("phpunit-unit.log", "phpunit-kernel.log"):
                log_path = ctx.run_dir / log_name
                # Use EAFY pattern (try-except) instead of LBYL to prevent TOCTOU race conditions
                try:
                    test_logs += log_path.read_text(encoding="utf-8")
                except FileNotFoundError:
                    pass  # Log file doesn't exist yet, skip it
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
            [
                "bash",
                str(OC_RUN),
                "run",
                "--agent",
                "qa-implementer",
                translated_prompt,
            ],
            log_file=log,
            env=env,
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

        new_status = ImplementationStatus.COMPLETE
        if has_not_started:
            new_status = ImplementationStatus.IN_PROGRESS

        PlanFile(ctx.plan).record_action(
            agent_slug="implementer",
            log_message=f"Implementer: implementation status set to {new_status.value}",
            implementation_status=new_status,
        )

        print(f"    ✅  Orchestrator updated plan state to {new_status.value}")

        # Diff gate enforcement
        if not enforce_tests_only_diff(ctx):
            PlanFile(ctx.plan).record_action(
                agent_slug="implementer",
                log_message="Orchestrator: Non-test edits detected. Marked plan for human review.",
                requires_human_review=True,
            )
            print("⛔  Non-test edits detected. Marked plan for human review.")
            raise NonTestEditsDetected("Non-test edits detected in module root")

        return ctx


def run(ctx: QACtx) -> QACtx:
    """Execute implementation logic (standalone)."""
    step = ImplementStep()
    return step._execute(ctx)


def main(runner: CommandRunner | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    args = parser.parse_args()

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    from opencode_pipelines.core.models.models import PipelineContext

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

        if state.implementation_status == ImplementationStatus.COMPLETE:
            print(f"✅  Skipping (already complete): {plan}")
            skipped += 1
            continue

        print(f"🔨  Implementing: {plan}")

        gating = create_gating_manager_from_context(None)

        metadata = QAMetadata(
            php_file=Path("unknown.php"),
            rel_path="unknown.php",
            rel_noext="unknown",
            strategic_max_loops=0,
        )

        ctx = PipelineContext[QAMetadata](
            runner=runner,
            plan=plan,
            run_dir=plan.parent,
            metadata=metadata,
            gating=gating,
            start_at=None,
            force=False,
            data_root=Path(),
        )

        try:
            step = ImplementStep()
            step._execute(ctx)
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
