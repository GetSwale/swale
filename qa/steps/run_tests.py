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

import json as json_module
import os
from pathlib import Path
import sys

# NEW imports - ADD THESE:
from opencode_pipelines.core.exceptions import PipelineStop
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.models.metadata import ResultMetadata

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

from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.qa.models import QACtx, QAMetadata


class RunTestsStep(BaseStep[QAMetadata]):
    """Run tests step that executes PHPUnit tests."""

    def __init__(self) -> None:
        super().__init__(name="Run Tests", slug="run_tests")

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
            f"Run tests failed: {result.error.message}"
            if result.error
            else "Run tests failed"
        )

    def contains_slug(self, slug: str) -> bool:
        """Check if this step contains the given slug.

        Args:
            slug: The slug to search for

        Returns:
            True if this step's slug matches
        """
        return self.slug == slug

    def should_run(self, ctx: QACtx) -> bool:
        """Determine if this step should run in the current context."""
        return True

    def _execute(self, ctx: QACtx) -> ExecutionResult[QACtx]:
        """Execute test running logic with explicit validation checks.

        Args:
            ctx: The current pipeline context

        Returns:
            ExecutionResult containing updated context or error state
        """
        php_file = ctx.metadata.php_file
        run_dir = ctx.run_dir
        runner = ctx.runner

        print("──────────────────────────────────────")
        print("  ...Running tests")
        print("──────────────────────────────────────")
        module_root = _module_root_from_rel(str(php_file))
        if not module_root:
            print(f"Error: Could not infer module root from {php_file}")
            ctx.metadata.test_exit_code = 1
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message=f"Could not infer module root from {php_file}",
                ),
            )

        # Ensure we use the full path for existence checks.
        # runner.project_root might be a string or Path.
        root_path = Path(runner.project_root)
        module_root_path = Path(module_root)
        unit_dir = (root_path / module_root_path / "tests/src/Unit").resolve()
        kernel_dir = (root_path / module_root_path / "tests/src/Kernel").resolve()

        # Check if directories exist using Path.exists()
        has_unit = False
        try:
            has_unit = unit_dir.exists() and unit_dir.is_dir()
        except OSError:
            pass

        has_kernel = False
        try:
            has_kernel = kernel_dir.exists() and kernel_dir.is_dir()
        except OSError:
            pass

        run_dir.mkdir(parents=True, exist_ok=True)

        total_ec = 0

        if has_unit:
            print(f"Running Unit tests in {unit_dir}...")
            log_file = run_dir / "phpunit-unit.log"
            json_file = run_dir / "phpunit-results.json"
            rel_unit_dir = os.path.relpath(unit_dir, root_path)

            # Run PHPUnit and capture JSON from stdout (extension writes to both file and stdout)
            ec, stdout = runner.run_ddev(
                [
                    "exec",
                    "vendor/bin/phpunit",
                    "-c",
                    "/var/www/html/phpunit.xml.dist",
                    "--display-all-issues",
                    rel_unit_dir,
                ],
                log_file=log_file,
            )

            if ec != 0:
                total_ec = 1

            # Extract JSON from stdout (extension outputs JSON at the end)
            try:
                # Find JSON output in stdout - extension writes it as a separate block
                json_match = None
                for line in reversed(stdout.split("\n")):
                    if line.strip().startswith("{"):
                        try:
                            json_data = json_module.loads(line)
                            if "counts" in json_data or "summary" in json_data:
                                json_match = json_data
                                break
                        except (json_module.JSONDecodeError, ValueError):
                            continue

                if json_match:
                    json_file.write_text(json_module.dumps(json_match, indent=2))
                    print(f"  ✓ JSON results written to {json_file}")
                else:
                    # Fallback: try reading from config file output (relative to module root)
                    fallback_json_path = unit_dir / "phpunit-results.json"
                    if fallback_json_path.exists():
                        json_data = json_module.loads(fallback_json_path.read_text())
                        json_file.write_text(json_module.dumps(json_data, indent=2))
                        print(f"  ✓ JSON results written to {json_file}")
                    else:
                        json_file.write_text(
                            '{"counts":{"tests":0,"failed":0,"assertions":0},"failed":[]}'
                        )
            except Exception as e:
                print(f"Warning: Could not parse PHPUnit JSON output: {e}")
                json_file.write_text('{"counts":{"tests":0,"failed":0,"assertions":0},"failed":[],"error":"Could not parse test results"}')
        else:
            print(f"No Unit tests found at {unit_dir}")

        if has_kernel:
            print(f"Running Kernel tests in {kernel_dir}...")
            log_file = run_dir / "phpunit-kernel.log"
            # Use separate JSON file for kernel tests to avoid overwriting unit test results
            json_file = run_dir / "phpunit-kernel-results.json"
            rel_kernel_dir = os.path.relpath(kernel_dir, root_path)

            # Build the command. Use run_captured to get output and run_ddev for logging.
            cmd = [
                "exec",
                "env",
                "SIMPLETEST_DB=mysql://db:db@db/db",
                "SIMPLETEST_BASE_URL=http://web",
                "vendor/bin/phpunit",
                "-c",
                "/var/www/html/phpunit.xml.dist",
                "--display-all-issues",
                rel_kernel_dir,
            ]

            # Run with logging and capture output for JSON parsing
            ec, stdout = runner.run_ddev(cmd, log_file=log_file)

            if ec != 0:
                total_ec = 1

            # Extract JSON from stdout (extension writes to both file and stdout)
            try:
                json_match = None
                for line in reversed(stdout.split("\n")):
                    if line.strip().startswith("{"):
                        try:
                            json_data = json_module.loads(line)
                            if "counts" in json_data or "summary" in json_data:
                                json_match = json_data
                                break
                        except (json_module.JSONDecodeError, ValueError):
                            continue

                if json_match:
                    json_file.write_text(json_module.dumps(json_match, indent=2))
                    print(f"  ✓ Kernel JSON results written to {json_file}")
                else:
                    # Fallback: try reading from config file output (relative to kernel dir)
                    fallback_json_path = kernel_dir / "phpunit-results.json"
                    if fallback_json_path.exists():
                        json_data = json_module.loads(fallback_json_path.read_text())
                        json_file.write_text(json_module.dumps(json_data, indent=2))
                        print(f"  ✓ Kernel JSON results written to {json_file}")
                    else:
                        json_file.write_text(
                            '{"counts":{"tests":0,"failed":0,"assertions":0},"failed":[]}'
                        )
            except Exception as e:
                print(f"Warning: Could not parse PHPUnit JSON output: {e}")
                json_file.write_text('{"counts":{"tests":0,"failed":0,"assertions":0},"failed":[],"error":"Could not parse test results"}')

        (run_dir / "tests.exitcode").write_text(str(total_ec))
        ctx.metadata.test_exit_code = total_ec

        if total_ec == 0:
            return ExecutionResult(success=True, data=ctx)
        else:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message=f"Tests failed with exit code {total_ec}",
                ),
                metadata=ResultMetadata(_data={"retryable": True}),
            )


def run(ctx: QACtx) -> QACtx:
    """Execute run tests logic (standalone).

    Args:
        ctx: The current pipeline context

    Returns:
        Updated context after execution
    """
    step = RunTestsStep()
    result = step._execute(ctx)
    if result.success:
        assert result.data is not None
        return result.data
    raise PipelineStop(
        f"Run tests failed: {result.error.message}"
        if result.error
        else "Run tests failed"
    )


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
    from opencode_pipelines.core.models.models import PipelineContext
    from opencode_pipelines.core.runner import CommandRunner

    if len(sys.argv) < 3:
        print("Usage: python3 run_tests.py <php_file> <run_dir>")
        sys.exit(1)

    php_file = Path(sys.argv[1])
    run_dir = Path(sys.argv[2])
    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    metadata = QAResultMetadata(
        php_file=php_file,
        rel_path=str(php_file),
        rel_noext=str(php_file.with_suffix("")),
        strategic_max_loops=1,
    )

    ctx = PipelineContext[QAMetadata](
        runner=runner,
        plan=run_dir / "plan.md",  # Dummy plan path for CLI usage
        run_dir=run_dir,
        metadata=metadata,
        start_at=None,
        gating=None,
        force=False,
        data_root=run_dir.parent,
    )

    ctx_result = run(ctx)

    sys.exit(ctx_result.metadata.test_exit_code)


def _module_root_from_rel(rel_path: str) -> str | None:
    import re

    # Handle absolute paths by looking for the web/modules/custom part
    m = re.search(r"(web/modules/custom/[^/]+)/.*", rel_path)
    if m:
        return m.group(1)
    return None


if __name__ == "__main__":
    main()
