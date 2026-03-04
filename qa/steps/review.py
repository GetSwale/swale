#!/usr/bin/env python3
"""
qa_review.py

Loops over all ClassName.testing-plan.md files in a directory and reviews them.

Usage:
  python3 qa_review.py <directory> [--force]

Behavior:
  - Runs qa-reviewer agent on every *.testing-plan.md found
  - Skips plans where Requires human review is YES
  - Skips plans where Plan status is already REVIEW_COMPLETE unless --force
"""

import os
import sys
import argparse
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT") or str(SCRIPT_DIR / "../../../../../..")
PROJECT_ROOT = Path(_env_root).resolve()
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


from opencode_pipelines.core.models.models import ReviewStatus
from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.qa.models import QAMetadata, QACtx
from opencode_pipelines.core.plan import PlanFile, validate_plan_detailed, snapshot_plan
from opencode_pipelines.core.exceptions import HumanReviewRequired, PipelineStop
from opencode_pipelines.core.step_base import BasePipelineStep


class ReviewStep(BasePipelineStep):
    """Review step that reviews testing plans."""

    def __init__(self):
        super().__init__(slug="review", name="Review")

    def run(self, context: QACtx) -> QACtx:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            context: The current pipeline context
        """
        return self._execute(context)

    def should_run(self, context: QACtx) -> bool:
        """Determine if this step should run in the current context."""
        return True

    def _execute(self, context: QACtx) -> QACtx:
        """Execute review logic (standalone)."""
        print("──────────────────────────────────────")
        print("    Step 2: Reviewing")
        print("──────────────────────────────────────")
        pf = PlanFile(context.plan)
        state = pf.read_state()

        # Check if human review is required
        if state.requires_human_review and context.start_at != "review":
            raise HumanReviewRequired(context.plan, "Plan requires human review")

        # Check if plan is already reviewed unless force is set
        if state.plan_status == ReviewStatus.REVIEW_COMPLETE and not context.force and context.start_at != "review":
            raise PipelineStop(context.plan, "Plan already reviewed, use --force to re-review")

        ec = context.runner.run_oc("qa-reviewer", f"your file is: {context.plan}, plan is: {context.plan}")
        if ec != 0:
            raise PipelineStop("Reviewer failed")
        is_valid, failures = validate_plan_detailed(context.plan)
        if not is_valid:
            raise PipelineStop(f"Plan validation failed: {failures}")
        snapshot_plan(context.plan, context.run_dir, "reviewed")

        # Programmatically update the Pipeline State after the reviewer finishes
        PlanFile(context.plan).record_action(
            agent_slug="reviewer",
            log_message="Reviewer: review complete — plan marked REVIEW_COMPLETE",
            plan_status=ReviewStatus.REVIEW_COMPLETE
        )

        print(f"    ✅  Orchestrator updated plan state for {context.plan.name}")
        return context


def run(ctx: QACtx) -> QACtx:
    """Execute review logic (standalone)."""
    step = ReviewStep()
    return step._execute(ctx)


def main(runner: CommandRunner | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    parser.add_argument("--force", action="store_true")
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

    reviewed = 0
    errors = 0

    for plan in plans:
        metadata = QAMetadata(
            php_file=Path("unknown.php"),
            rel_path=str(plan).replace(".testing-plan.md", ".php"),
            rel_noext=str(plan).replace(".testing-plan.md", ""),
            strategic_max_loops=1,
        )
        ctx = PipelineContext[QAMetadata](
            runner=runner,
            plan=plan,
            run_dir=Path(args.directory),
            metadata=metadata,
            start_at=None,
            gating=None,
            force=args.force,
            data_root=PROJECT_ROOT
        )

        try:
            step = ReviewStep()
            step._execute(ctx)
            reviewed += 1
        except HumanReviewRequired:
            print(f"⛔  Skipping (requires human review): {ctx.plan}")
        except PipelineStop:
            print(f"    ⚠️  Pipeline stopped for {ctx.plan}")
            errors += 1

        print()

    print("─────────────────────────────────")
    print("Done.")
    print(f"  Reviewed: {reviewed}")
    print(f"  Errors:   {errors}")

if __name__ == "__main__":
    main()
