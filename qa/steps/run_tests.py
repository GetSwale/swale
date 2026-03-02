#!/usr/bin/env python3
from __future__ import annotations
"""
run_tests.py

Runs the full Python unit test suite.

Usage:
  python3 run_tests.py       # all tests
  python3 run_tests.py -v    # verbose

LIBRARY UPGRADE NOTE: Replace with pytest once available:
  pip install pytest
  pytest tests/ -v
  pytest tests/ -v --cov=src/opencode_pipelines
"""

import os
import sys
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Legacy locations (standalone scripts — imported by current unit tests)
# (Deprioritised once fully migrated to src layout)
sys.path.insert(0, str(ROOT / "qa/scripts"))
sys.path.insert(0, str(ROOT / "qa/scripts/steps"))
sys.path.insert(0, str((ROOT / "../bin").resolve()))  # oc_run.py

# New package location (Phase 2 — also resolvable via pip install -e .)
sys.path.insert(0, str(ROOT / "src"))
# Allow tests to resolve .conftest and other local test modules
sys.path.insert(0, str(ROOT / "tests"))

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from opencode_pipelines.core.runner import CommandRunner

from opencode_pipelines.core.blueprint import PipelineContext
from opencode_pipelines.core.step_base import BasePipelineStep

SLUG = "run_tests"


class RunTestsStep(BasePipelineStep):
    """Run tests step that executes PHPUnit tests."""

    def __init__(self):
        super().__init__(slug=SLUG, name="Run Tests")

    def should_run(self, context: PipelineContext) -> bool:
        """Determine if this step should run in the current context."""
        return True

    def run(self, context: PipelineContext) -> int:
        php_file = context.php_file
        run_dir = context.run_dir
        runner = context.runner

        print("──────────────────────────────────────")
        print("  ...Running tests")
        print("──────────────────────────────────────")
        module_root = _module_root_from_rel(str(php_file))
        if not module_root:
            print(f"Error: Could not infer module root from {php_file}")
            return 1

        # Ensure we use the full path for existence checks.
        # runner.project_root might be a string or Path.
        root_path = Path(runner.project_root)
        unit_dir = root_path / module_root / "tests/src/Unit"
        kernel_dir = root_path / module_root / "tests/src/Kernel"

        run_dir.mkdir(parents=True, exist_ok=True)

        total_ec = 0

        if unit_dir.exists():
            print(f"Running Unit tests in {unit_dir}...")
            log_file = run_dir / "phpunit-unit.log"
            # phpunit should run relative to project root in ddev
            # unit_dir here is absolute (if in test) or relative to project root (if production)
            # We should ensure it's relative to project root for the ddev command
            rel_unit_dir = os.path.relpath(unit_dir, root_path)
            ec = runner.run_ddev(["exec", "vendor/bin/phpunit", "-c", "web/core/phpunit.xml.dist", "--display-all-issues", rel_unit_dir], log_file=log_file)
            if ec != 0:
                total_ec = 1
        else:
            print(f"No Unit tests found at {unit_dir}")

        if kernel_dir.exists():
            print(f"Running Kernel tests in {kernel_dir}...")
            log_file = run_dir / "phpunit-kernel.log"
            rel_kernel_dir = os.path.relpath(kernel_dir, root_path)

            # Build the command. Note that runner.run_ddev handles 'exec' and env propagation.
            # We use 'env' command inside the container to set variables for phpunit.
            cmd = [
                "exec",
                "env",
                "SIMPLETEST_DB=mysql://db:db@db/db",
                "SIMPLETEST_BASE_URL=http://web",
                "vendor/bin/phpunit", "-c", "web/core/phpunit.xml.dist", "--display-all-issues", rel_kernel_dir
            ]
            ec = runner.run_ddev(cmd, log_file=log_file)
            if ec != 0:
                total_ec = 1

        (run_dir / "tests.exitcode").write_text(str(total_ec))
        context.test_exit_code = total_ec
        return total_ec


def run(ctx: PipelineContext) -> int:
    """Execute run tests logic (standalone)."""
    step = RunTestsStep()
    return step.run(ctx)


SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")
if _env_root:
    PROJECT_ROOT = Path(_env_root).resolve()
else:
    if Path("/workspace").exists() and (Path("/workspace") / "web").exists():
        PROJECT_ROOT = Path("/workspace")
    elif Path("/var/www/html").exists() and (Path("/var/www/html") / "web").exists():
        PROJECT_ROOT = Path("/var/www/html")
    else:
        PROJECT_ROOT = (SCRIPT_DIR / "../../../../").resolve()
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


def main(runner: CommandRunner | None = None) -> None:
    from opencode_pipelines.core.runner import CommandRunner

    if len(sys.argv) < 3:
        print("Usage: python3 run_tests.py <php_file> <run_dir>")
        sys.exit(1)

    php_file = Path(sys.argv[1])
    run_dir = Path(sys.argv[2])
    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    ctx = PipelineContext(
        runner=runner,
        php_file=php_file,
        rel_path=str(php_file),
        rel_noext=str(php_file.with_suffix('')),
        plan=run_dir / "plan.md", # Dummy plan path for CLI usage
        run_dir=run_dir,
        max_strategic_loops=1,
        max_tactical_retries=1,
        start_at=None,
        force=False,
        data_root=run_dir.parent
    )

    ec = run(ctx)

    sys.exit(ec)


def _module_root_from_rel(rel_path: str) -> str | None:
    import re
    # Handle absolute paths by looking for the web/modules/custom part
    m = re.search(r"(web/modules/custom/[^/]+)/.*", rel_path)
    if m:
        return m.group(1)
    return None


if __name__ == "__main__":
    main()
