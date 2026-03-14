#!/usr/bin/env python3
"""
qa_preflight.py

Verifies prerequisites for the QA pipeline without starting services.
- Requires: docker, ddev
- Requires: ddev project is running (will NOT start it)

Usage:
  python3 qa_preflight.py
"""

import json
import os
from pathlib import Path
import shutil
import sys

from opencode_pipelines.core.exceptions import PreflightFailed
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.qa.models import QACtx, QAMetadata


class PreflightStep(BaseStep[QAMetadata]):
    """Preflight step that verifies prerequisites for the QA pipeline."""

    def __init__(self) -> None:
        super().__init__(name="Preflight", slug="preflight")

    def run(self, ctx: QACtx) -> QACtx:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context

        Returns:
            The updated context from ExecutionResult
        """
        result = self._execute(ctx)
        if result.success:
            assert result.data is not None
            return result.data
        raise PreflightFailed(
            result.error.message if result.error else "Preflight check failed"
        )

    def should_run(self, ctx: QACtx) -> bool:
        """Determine if this step should run in the current context."""
        # Preflight should always run
        return True

    def contains_slug(self, slug: str) -> bool:
        """Check if this step or any child steps contain the given slug.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this step or any children
        """
        return self.slug == slug

    def _execute(self, ctx: QACtx) -> ExecutionResult[QACtx]:
        """Execute the preflight checks with EAFY filesystem operations.

        Args:
            ctx: The current pipeline context

        Returns:
            ExecutionResult containing updated context or error state
        """
        # Check if PHP file exists using EAFY pattern (try-except) instead of LBYL (.exists())
        php_file = ctx.metadata.php_file
        if php_file is None:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message="PHP file not specified in metadata",
                ),
            )
        try:
            _ = php_file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message=f"PHP file not found: {php_file}",
                ),
            )
        # docker
        if not shutil.which("docker"):
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message="docker is not installed or not on PATH",
                ),
            )

        # ddev
        if not shutil.which("ddev"):
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message="ddev is not installed or not on PATH",
                ),
            )

        # ddev running?
        status = "running"
        if os.environ.get("IS_DDEV_PROJECT") != "true" and not os.environ.get(
            "DDEV_PROJECT"
        ):
            _exit_code, stdout = ctx.runner.run_captured(
                ["ddev", "status", "--json-output"]
            )
            try:
                status = json.loads(stdout).get("raw", {}).get("status", "")
            except (json.JSONDecodeError, AttributeError):
                status = ""

        if status != "running":
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message="ddev project is not running. Start it first (e.g. 'ddev start'), then rerun.",
                ),
            )

        # phpunit presence inside container
        ec, stdout = ctx.runner.run_ddev(["exec", "test", "-x", "vendor/bin/phpunit"])
        if ec != 0:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message="vendor/bin/phpunit not found or not executable inside ddev container",
                ),
            )

        return ExecutionResult(success=True, data=ctx)


def run(ctx: QACtx) -> QACtx:
    """Execute preflight checks (standalone helper).

    Args:
        ctx: The current pipeline context

    Returns:
        Updated context after execution
    """
    step = PreflightStep()
    result = step._execute(ctx)
    if result.success:
        assert result.data is not None
        return result.data
    raise PreflightFailed(result.error.message if result.error else "Preflight check failed")


def main(runner: CommandRunner | None = None) -> None:
    if runner is None:
        # Fallback for standalone execution if needed, but discouraged
        project_root = Path(os.environ.get("QA_PROJECT_ROOT", ".")).resolve()
        oc_run_path = project_root / ".opencode/bin/oc-run.sh"
        runner = CommandRunner(project_root, oc_run_path)

    from opencode_pipelines.core.models.models import PipelineContext

    # Build a minimal ctx if needed
    metadata = QAMetadata(
        php_file=Path(),
        rel_path="test",
        rel_noext="test",
        strategic_max_loops=1,
    )
    ctx = PipelineContext[QAMetadata](
        runner=runner,
        plan=Path(),
        run_dir=Path(),
        metadata=metadata,
        start_at=None,
        gating=None,
        force=True,
        data_root=Path(),
    )

    try:
        # Instantiate and run the class
        step = PreflightStep()
        result = step._execute(ctx)
        if not result.success:
            raise PreflightFailed(result.error.message if result.error else "Preflight check failed")
    except PreflightFailed as e:
        print(f"Preflight failed: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
