#!/usr/bin/env python3
"""
qa_validate.py

Loops over all ClassName.testing-plan.md files in a directory and validates
implemented tests.

Usage:
  python3 qa_validate.py <directory>

Only runs on plans where Implementation status is COMPLETE and Validation
status is not ALL_PASSED. Skips plans where Requires human review is YES.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import TYPE_CHECKING

# Import domain types for status checking
from opencode_pipelines.core.domain_types import ImplementationStatus, ValidationStatus
from opencode_pipelines.core.exceptions import PipelineStop

# NEW imports - ADD THESE:
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.models.metadata import ResultMetadata
from opencode_pipelines.core.plan import PlanFile, snapshot_plan, validate_plan_detailed
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.qa.models import QACtx, QAMetadata

if TYPE_CHECKING:
    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.core.runner import CommandRunner


class ValidateStep(BaseStep[QAMetadata]):
    """Validate step that validates implemented tests."""

    def __init__(self) -> None:
        super().__init__(name="Validate", slug="validate")

    def run(self, context: QACtx) -> ExecutionResult[QACtx]:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            context: The current pipeline context

        Returns:
            Updated context after execution wrapped in ExecutionResult
        """
        return self._execute(context)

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
        QACtx is an alias for PipelineContext[QAMetadata].

        Returns:
            True - validate step always runs unless explicitly gated by parent loop conditions
        """
        # Validate should run when plan is not complete
        return True

    def _execute(self, ctx: QACtx) -> ExecutionResult[QACtx]:
        """Runs the validator agent on a single testing plan with explicit validation checks.

        UPDATED PATTERN: Returns ExecutionResult with explicit validation checks

        Args:
            ctx: The current pipeline context

        Returns:
            ExecutionResult containing updated context or error state
        """
        print("──────────────────────────────────────")
        print("    Step 5: Validating")
        print("──────────────────────────────────────")

        test_ec = ctx.metadata.test_exit_code
        if test_ec is None:
            ec_file = ctx.run_dir / "tests.exitcode"
            # Use EAFY pattern (try-except) instead of LBYL to prevent TOCTOU race conditions
            try:
                test_ec = int(ec_file.read_text().strip())
            except (FileNotFoundError, OSError, ValueError):
                test_ec = 1

        log = ctx.run_dir / "validate.log.md"

        # Parity fixes:
        # 1. Pass test exit code: {context.test_exit_code} in the agent prompt
        # 2. Pass test logs: {ctx.run_dir} in the agent prompt
        # 3. Pass markdown file if it exists
        markdown_path = ctx.run_dir / "evaluate.md"
        if markdown_path.exists():
            prompt = f"your plan is: {ctx.plan}, test exit code: {test_ec}, test logs: {ctx.run_dir}, evaluate.md: {markdown_path}"
        else:
            prompt = f"your plan is: {ctx.plan}, test exit code: {test_ec}, test logs: {ctx.run_dir}"

        # Translate all project root paths to /workspace for the agent
        from opencode_pipelines.core.runner import translate_args

        translated_prompt = translate_args([prompt], ctx.runner.project_root)[0]

        # Disable TTY for agent runs within the pipeline to avoid \r artifacts
        env = os.environ.copy()
        env["OPENCODE_NO_TTY"] = "true"

        # We use run_captured with the direct command to bash oc-run.sh
        # because CommandRunner.run_oc does not yet support log_file correctly
        # with the Popen implementation in run_captured.
        cmd = [
            "bash",
            str(ctx.runner.oc_run_path),
            "run",
            "--agent",
            "qa-validator",
            translated_prompt,
        ]
        ec, _ = ctx.runner.run_captured(cmd, log_file=log, env=env)

        if ec != 0:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message=f"Validator failed with exit code {ec}",
                    details={
                        "exit_code": ec,
                        "plan": str(ctx.plan),
                        "log_path": str(log),
                    },
                ),
                metadata=Metadata.from_dict({"retryable": True}),  # Can retry validator
            )

        # Post-agent programmatic update
        # We update the state via the PlanFile class which is much more robust than apply_patch.
        # The agent is still responsible for updating checkboxes via apply_patch (fine for individual lines),
        # but the orchestrator takes over the critical Pipeline State block.
        plan_content = ctx.plan.read_text(encoding="utf-8")

        # Determine new validation status based on checkboxes in the plan
        has_failed = "- [f]" in plan_content
        has_unimplemented = "- [ ]" in plan_content

        new_status = ValidationStatus.PASSING
        if has_failed:
            new_status = ValidationStatus.FAILING
        elif has_unimplemented:
            new_status = ValidationStatus.NOT_STARTED

        PlanFile(ctx.plan).record_action(
            agent_slug="validator",
            log_message=f"Validator: validation status set to {new_status.value}",
            validation_status=new_status,
        )

        print(f"    ✅  Orchestrator updated plan state to {new_status.value}")

        ok, reasons = validate_plan_detailed(ctx.plan)
        if not ok:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message="Validator corrupted the plan file",
                    details={"plan": str(ctx.plan), "reasons": reasons},
                ),
            )

        snapshot_plan(ctx.plan, ctx.run_dir, "validated")
        return ExecutionResult(success=True, data=ctx)


def run(ctx: QACtx) -> ExecutionResult[QACtx]:
    """Execute validation logic with explicit validation checks.

    UPDATED PATTERN: Returns ExecutionResult

    Args:
        ctx: The current pipeline context

    Returns:
        Updated context after execution wrapped in ExecutionResult
    """
    step = ValidateStep()
    return step._execute(ctx)


def main(runner: CommandRunner | None = None) -> None:
    """
    Main entry point for CLI usage.

    Loops over all ClassName.testing-plan.md files in a directory and validates
    implemented tests.

    Note: In this batch context, test_exit_code and run_dir are not available
    per-plan via the CLI. run() will fall back to reading tests.exitcode
    from the run_dir if provided, but since we don't have a run_dir per plan
    here easily, it uses a default fallback or can be extended.
    Currently, this CLI wrapper is primarily for manual bulk validation.
    """
    import argparse

    from opencode_pipelines.core.models.models import PipelineContext

    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    args = parser.parse_args()

    from opencode_pipelines.core.runner import CommandRunner

    SCRIPT_DIR = Path(__file__).resolve().parent
    _env_root = os.environ.get("QA_PROJECT_ROOT")
    PROJECT_ROOT = (
        Path(_env_root).resolve()
        if _env_root
        else (SCRIPT_DIR / "../../../../../..").resolve()
    )
    OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"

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

    validated = skipped = errors = 0
    exit_code = 0
    needs_attention = []

    for plan in plans:
        pf = PlanFile(plan)
        state = pf.read_state()

        if state.requires_human_review:
            print(f"⛔  Skipping (requires human review): {plan}")
            skipped += 1
            continue

        if state.validation_status == ValidationStatus.PASSING:
            print(f"✅  Skipping (already validated): {plan}")
            skipped += 1
            continue

        if state.implementation_status == ImplementationStatus.COMPLETE:
            print(f"⏳  Skipping (not yet implemented): {plan}")
            skipped += 1
            continue

        print(f"🔍  Validating: {plan}")

        # For batch mode, we create a minimal context.
        # We don't have a specific run_dir, so we'll use the plan's directory
        # as a fallback run_dir for logs if needed, but run() will try to
        # read tests.exitcode from it.
        metadata = QAResultMetadata(
            php_file=Path("unknown.php"),  # Not used by run()
            rel_path="unknown.php",
            rel_noext="unknown",
            strategic_max_loops=0,
        )
        ctx = PipelineContext[QAMetadata](
            runner=runner,
            plan=plan,
            run_dir=plan.parent,
            metadata=metadata,
            start_at=None,
            gating=None,
            force=False,
            data_root=Path(),
        )

        try:
            # Instantiate and run the class
            step = ValidateStep()
            result = step._execute(ctx)
            if not result.success:
                error_msg = (
                    result.error.message if result.error else "Validation failed"
                )
                print(f"    ⚠️  {error_msg}")
                errors += 1
                exit_code = 1
            else:
                validated += 1
                state_after = pf.read_state()
                if state_after.validation_status != ValidationStatus.PASSING:
                    needs_attention.append(
                        f"{plan} ({state_after.validation_status.value if state_after.validation_status else 'UNKNOWN'})"
                    )
        except PipelineStop as e:
            print(f"    ⚠️  {e}")
            errors += 1
            exit_code = 1
        except Exception as e:
            print(f"    ❌  Unexpected error: {e}")
            errors += 1
            exit_code = 1

        print()

    print("─────────────────────────────────")
    print("Done.")
    print(f"  Validated: {validated}")
    print(f"  Skipped:   {skipped}")
    print(f"  Errors:    {errors}")

    if needs_attention or errors > 0:
        print("\n⚠️  Plans requiring attention:")
        for item in needs_attention:
            print(f"  - {item}")

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
