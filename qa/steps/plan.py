#!/usr/bin/env python3
"""
Plan.py

Core plan generation step for the QA pipeline.
Creates, validates, and executes the QA testing plan.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import shutil
import sys

# NEW imports - ADD THESE:
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult

from opencode_pipelines.core.runner import (
    DATA_ROOT,
    PROJECT_ROOT,
    CommandRunner,
    translate_args,
)
from opencode_pipelines.core.steps.base import BaseStep

# Import domain types for status checking
from opencode_pipelines.qa.models import QACtx, QAMetadata

# Resolve OC_RUN
SCRIPT_DIR = Path(__file__).resolve().parent
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"

PHP_EXCLUDE = {"tests", "Tests", "vendor", "node_modules", ".opencode"}
from typing import TYPE_CHECKING

from opencode_pipelines.core.exceptions import PipelineStop
from opencode_pipelines.core.plan import (
    PlanFile,
    plan_is_complete,
    snapshot_plan,
    validate_plan_detailed,
)
from opencode_pipelines.qa.plan_validator import QASchema, validate_qa_plan_features

if TYPE_CHECKING:
    from opencode_pipelines.core.models import PipelineContext


def restore_plan_from_snapshot(plan: Path, rel_noext: str) -> bool:
    """
    Restore a plan from its most recent valid snapshot.
    Returns True if restored, False otherwise.
    """
    # Import inside to avoid circular deps if they existed, though core.blueprint is low level.
    from opencode_pipelines.core.plan import validate_plan_detailed
    from opencode_pipelines.core.runner import DATA_ROOT

    runs_dir = DATA_ROOT / "runs" / rel_noext
    if not runs_dir.exists():
        return False

    # Find the most recent snapshot-planned.md in any run subdirectory
    snapshots = sorted(runs_dir.glob("*/plan-snapshot-planned.md"), reverse=True)
    for snapshot in snapshots:
        ok, reasons = validate_plan_detailed(
            snapshot, schema=QASchema(), extra_validators=[validate_qa_plan_features]
        )

        if ok:
            print(
                f"🔄  Restoring plan from snapshot: {snapshot.relative_to(DATA_ROOT)}"
            )
            shutil.copy2(snapshot, plan)
            return True
        print(f"⚠️  Snapshot {snapshot.name} is invalid, skipping")
        for reason in reasons:
            print(f"    - {reason}")

    return False


def run_oc(runner: CommandRunner, agent: str, prompt: str) -> None:
    """Helper to run an agent via oc-run."""
    runner.run_oc(agent, prompt)


class PlanStep(BaseStep[QAMetadata]):
    """Plan generation step that creates testing plans."""

    def __init__(self) -> None:
        super().__init__(name="Planning", slug="plan")

    def run(self, context: QACtx) -> QACtx:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            context: The current pipeline context

        Returns:
            The updated context from ExecutionResult
        """
        result = self._execute(context)
        if result.success:
            assert result.data is not None
            return result.data
        raise PipelineStop(
            f"Plan step failed: {result.error.message}"
            if result.error
            else "Plan step failed"
        )

    def contains_slug(self, slug: str) -> bool:
        """Check if this step contains the given slug.

        Args:
            slug: The slug to search for

        Returns:
            True if this step's slug matches
        """
        return self.slug == slug

    def should_run(self, ctx: PipelineContext[QAMetadata]) -> bool:
        """Determine if this step should run in the current context.

        Override of BaseStep.should_run with explicit type annotation to match base class signature.

        Returns:
            True - plan step always runs unless explicitly gated by parent loop conditions
        """
        return True

    def _execute(
        self, ctx: PipelineContext[QAMetadata]
    ) -> ExecutionResult[PipelineContext[QAMetadata]]:
        """Execute plan generation logic with explicit validation checks.

        Args:
            ctx: The current pipeline context

        Returns:
            ExecutionResult containing updated context or error state
        """
        print("──────────────────────────────────────")
        print("  Step 1: Planning")
        print("──────────────────────────────────────")

        try:
            _ = ctx.plan.read_text(encoding="utf-8")
        except FileNotFoundError:
            pass
        else:
            ok, reasons = validate_plan_detailed(
                ctx.plan,
                schema=QASchema(),
                extra_validators=[validate_qa_plan_features],
            )
            if ok:
                if ctx.start_at == self.slug:
                    print("📋  Forcing re-plan because start_at == 'plan'")
                else:
                    print("✅  Valid plan already exists, skipping.")
                    return ExecutionResult(success=True, data=ctx)
            else:
                print("⚠️  Existing plan file is invalid or corrupted:")
                for r in reasons:
                    print(f"    - {r}")
                rel_noext = ctx.metadata.rel_noext
                if rel_noext is None:
                    raise ValueError("rel_noext cannot be None")
                if not restore_plan_from_snapshot(ctx.plan, rel_noext):
                    print("i️  Starting fresh plan.")

        strat_iter = ctx.metadata.strategic_iteration
        if strat_iter > 1:
            activity_log = PlanFile(ctx.plan, schema=QASchema()).read_activity()
        else:
            activity_log = ""

        analysis_arg = (
            f", analysis: {ctx.metadata.analysis_file}"
            if ctx.metadata.analysis_file and ctx.metadata.analysis_file.exists()
            else ""
        )
        prompt = (
            f"your file is: {ctx.metadata.php_file}{analysis_arg}, plan output path: {ctx.plan}. "
            f"CRITICAL: The plan MUST contain the following sections: '## Pipeline State', '## Summary', and '## Activity Log'. "
            f"The '## Summary' section MUST include '- Total gaps identified: N' where N is the count of gaps."
        )
        if activity_log:
            prompt += f", previous activity log: {activity_log}"

        print("📋  Running planner")
        runner: CommandRunner = ctx.runner  # type: ignore[assignment]
        translated_prompt = translate_args([prompt], runner.project_root)[0]

        max_retries = 3
        for attempt in range(1, max_retries + 1):
            run_oc(runner, "qa-planner", translated_prompt)
            ok, reasons = validate_plan_detailed(
                ctx.plan,
                schema=QASchema(),
                extra_validators=[validate_qa_plan_features],
            )
            if ok:
                break

            print(f"⚠️  Plan validation failed (attempt {attempt}/{max_retries}):")
            for r in reasons:
                print(f"    - {r}")

            if attempt < max_retries:
                print("🔄  Retrying plan generation...")
                # Optional: Append a hint to the prompt for the retry
                retry_prompt = (
                    translated_prompt
                    + f"\n\nIMPORTANT: Your previous output was invalid for the following reasons: {'; '.join(reasons)}. Please fix the structure."
                )
                translated_prompt = retry_prompt
            else:
                failure_summary = "; ".join(reasons)
                PlanFile(ctx.plan, schema=QASchema()).append_activity(
                    f"Orchestrator: Plan validation failed after {max_retries} attempts — {failure_summary}",
                )
                raise PipelineStop(
                    f"Planner produced an invalid plan after {max_retries} attempts: {failure_summary}"
                )

        snapshot_plan(ctx.plan, ctx.run_dir, "planned")

        # Programmatically update the Pipeline State after the planner finishes
        # Extract number of gaps for the activity log
        plan_content = ctx.plan.read_text(encoding="utf-8")
        total_gaps = (
            plan_content.count("- [ ]")
            + plan_content.count("- [x]")
            + plan_content.count("- [s]")
        )

        action_msg = f"Planner: Initial draft generated with {total_gaps} gaps"
        if strat_iter > 1:
            action_msg = (
                f"Planner: Strategic re-evaluation complete. Loop {strat_iter}."
            )

        PlanFile(ctx.plan, schema=QASchema()).record_action(
            agent_slug="planner", log_message=action_msg, loop_count=strat_iter
        )

        print(f"    ✅  Orchestrator updated plan state for {ctx.plan.name}")
        print()
        return ExecutionResult(success=True, data=ctx)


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

    # Use EAFY pattern (try-except) instead of LBYL to prevent TOCTOU race conditions
    try:
        _ = plan.read_text()  # Check if file exists by attempting to read it
        print(f"✅  Plan exists: {rel_noext}.testing-plan.md")
        return
    except FileNotFoundError:
        pass

    print(f"📋  Planning: {rel_str}")
    prompt = (
        f"your file is: {php_file}, plan output path: {plan}. "
        f"CRITICAL: The plan MUST contain the following sections: '## Pipeline State', '## Summary', and '## Activity Log'. "
        f"The '## Summary' section MUST include '- Total gaps identified: N' where N is the count of gaps."
    )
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

    from opencode_pipelines.core.models.models import PipelineContext

    parser = argparse.ArgumentParser()
    parser.add_argument("target")
    args = parser.parse_args()

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    target = (runner.project_root / args.target).resolve()

    if target.is_file():
        php_files = [target]
    elif target.is_dir():
        php_files = find_php_files(target)
    else:
        print(f"Error: '{target}' is not a file or directory", file=sys.stderr)
        sys.exit(1)

    if not php_files:
        print(f"No PHP files found for target '{target}'")
        sys.exit(0)

    for php_file in php_files:
        try:
            rel = php_file.relative_to(runner.project_root)
            rel_str = str(rel)
        except ValueError:
            rel_str = str(php_file).lstrip("/")

        rel_noext = rel_str.removesuffix(".php")
        plan_dir = DATA_ROOT / "test-plans"
        plan_path = plan_dir / f"{rel_noext}.testing-plan.md"
        plan_path.parent.mkdir(parents=True, exist_ok=True)

        # Use EAFY pattern (try-except) instead of LBYL to prevent TOCTOU race conditions
        try:
            _ = plan_path.read_text()  # Check if file exists by attempting to read it
            print(f"✅  Plan exists: {rel_noext}.testing-plan.md")
            continue
        except FileNotFoundError:
            pass

        print(f"📋  Planning: {rel_str}")

        metadata = QAMetadata(
            php_file=php_file,
            rel_path=rel_str,
            rel_noext=rel_noext,
            strategic_max_loops=1,
        )

        ctx = PipelineContext[QAMetadata](
            runner=runner,
            plan=plan_path,
            run_dir=DATA_ROOT
            / "runs"
            / rel_noext
            / datetime.now().strftime("%Y%m%d_%H%M%S"),
            metadata=metadata,
            start_at=None,
            gating=None,
            force=False,
            data_root=DATA_ROOT,
        )
        ctx.run_dir.mkdir(parents=True, exist_ok=True)

        try:
            step = PlanStep()
            step._execute(ctx)
        except Exception as e:
            print(f"    ❌  Error planning {rel_str}: {e}")


if __name__ == "__main__":
    main()

__all__ = ["PlanStep", "plan_is_complete", "restore_plan_from_snapshot"]
