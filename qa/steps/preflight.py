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
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from opencode_pipelines.qa.models import QAMetadata, QACtx
from opencode_pipelines.core.exceptions import PreflightFailed
from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.core.steps.base import BaseStep

if TYPE_CHECKING:
    from typing import Any


class PreflightStep(BaseStep[QAMetadata]):
    """Preflight step that verifies prerequisites for the QA pipeline."""

    def __init__(self) -> None:
        super().__init__(name="Preflight", slug="preflight")

    def run(self, ctx: QACtx) -> QACtx:
        """Internal execution method. Called by executor or standalone runners.

        Args:
            ctx: The current pipeline context
        """
        return self._execute(ctx)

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

    def _execute(self, ctx: QACtx) -> QACtx:
        """Execute the preflight checks.

        Returns:
            Updated context (possibly modified by child steps)
        """
        # Check if PHP file exists
        if not ctx.metadata.php_file or not ctx.metadata.php_file.exists():
            raise FileNotFoundError(
                f"PHP file not found: {ctx.metadata.php_file}"
            )
        # docker
        if not shutil.which("docker"):
            raise PreflightFailed("docker is not installed or not on PATH")

        # ddev
        if not shutil.which("ddev"):
            raise PreflightFailed("ddev is not installed or not on PATH")

        # ddev running?
        # Use runner to execute ddev status
        # If we are ALREADY inside a ddev container, ddev status might fail or be unavailable.
        # We check for DDEV_PROJECT environment variable as a proxy for 'running inside ddev'.
        if os.environ.get("IS_DDEV_PROJECT") == "true" or os.environ.get("DDEV_PROJECT"):
            print(f"✅  Detected execution inside DDEV container.")
            status = "running"
        else:
            exit_code, stdout = ctx.runner.run_captured(
                ["ddev", "status", "--json-output"]
            )
            try:
                status = json.loads(stdout).get("raw", {}).get("status", "")
            except (json.JSONDecodeError, AttributeError):
                status = ""

        if status != "running":
            raise PreflightFailed("ddev project is not running. Start it first (e.g. 'ddev start'), then rerun.")

        # phpunit presence inside container
        # Use runner to execute ddev exec
        ec, stdout = ctx.runner.run_ddev(["exec", "test", "-x", "vendor/bin/phpunit"])
        if ec != 0:
            raise PreflightFailed("vendor/bin/phpunit not found or not executable inside ddev container")

        return ctx


def run(ctx: QACtx) -> QACtx:
    """Execute preflight checks (standalone helper).

    Args:
        ctx: The current pipeline context

    Returns:
        Updated context after execution
    """
    step = PreflightStep()
    return step._execute(ctx)


def main(runner: CommandRunner | None = None) -> None:
    if runner is None:
        # Fallback for standalone execution if needed, but discouraged
        project_root = Path(os.environ.get("QA_PROJECT_ROOT", ".")).resolve()
        oc_run_path = project_root / ".opencode/bin/oc-run.sh"
        runner = CommandRunner(project_root, oc_run_path)

    from opencode_pipelines.core.models.models import PipelineContext

    # Build a minimal ctx if needed
    metadata = QAMetadata(
        php_file=Path("."),
        rel_path="test",
        rel_noext="test",
        strategic_max_loops=1,
    )
    ctx = PipelineContext[QAMetadata](
        runner=runner,
        plan=Path("."),
        run_dir=Path("."),
        metadata=metadata,
        start_at=None,
        gating=None,
        force=True,
        data_root=Path(".")
    )

    try:
        # Instantiate and run the class
        step = PreflightStep()
        step._execute(ctx)
    except PreflightFailed as e:
        print(f"Preflight failed: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
