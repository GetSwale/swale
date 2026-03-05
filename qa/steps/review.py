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

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT") or str(SCRIPT_DIR / "../../../../../..")
PROJECT_ROOT = Path(_env_root).resolve()
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


from opencode_pipelines.core.domain_types import PlanStatus
from opencode_pipelines.core.exceptions import HumanReviewRequired, PipelineStop
from opencode_pipelines.core.plan import PlanFile, snapshot_plan, validate_plan_detailed
from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.qa.models import QACtx, QAMetadata


class ReviewStep(BaseStep[QAMetadata]):
    """Review step that reviews testing plans."""

    def __init__(self) -> None:
        super().__init__(name="Review", slug="review")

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
        """Execute review logic (standalone)."""
        print("──────────────────────────────────────")
        print("    Step 2: Reviewing")
        print("──────────────────────────────────────")
        pf = PlanFile(ctx.plan)
        state = pf.read_state()

        # Check if human review is required
        if state.requires_human_review and ctx.start_at != "review":
            raise HumanReviewRequired(ctx.plan, "Plan requires human review")

        # Check if plan is already reviewed unless force is set
        if (
            state.plan_status == PlanStatus.REVIEW_COMPLETE
            and not ctx.force
            and ctx.start_at != "review"
        ):
            raise PipelineStop(
                ctx.plan, "Plan already reviewed, use --force to re-review"
            )

        ec = ctx.runner.run_oc(
            "qa-reviewer", f"your file is: {ctx.plan}, plan is: {ctx.plan}"
        )
        if ec != 0:
            raise PipelineStop("Reviewer failed")
        is_valid, failures = validate_plan_detailed(ctx.plan)
        if not is_valid:
            raise PipelineStop(f"Plan validation failed: {failures}")
        snapshot_plan(ctx.plan, ctx.run_dir, "reviewed")

        # Programmatically update the Pipeline State after the reviewer finishes
        PlanFile(ctx.plan).record_action(
            agent_slug="reviewer",
            log_message="Reviewer: review complete — plan marked REVIEW_COMPLETE",
            plan_status=PlanStatus.REVIEW_COMPLETE,
        )

        print(f"    ✅  Orchestrator updated plan state for {ctx.plan.name}")
        return ctx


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
            data_root=PROJECT_ROOT,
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
