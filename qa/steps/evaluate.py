#!/usr/bin/env python3

from __future__ import annotations

import contextlib
from dataclasses import asdict, dataclass
from datetime import datetime
import json
from pathlib import Path
import sys
from typing import Any

from opencode_pipelines.core.execution.gating import create_gating_manager_from_context
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.qa.models import QACtx, QAMetadata


@dataclass
class ResultRecord:
    """Individual test entry with state and parse status."""

    name: str
    state: str
    category: str
    file_path: str | None
    module: str | None
    assertion_count: int
    message: str | None
    line: int | None
    details: str | None
    status: str


def parse_json_result(  # type: ignore[explicit-any]
    json_data: dict[str, Any],
    category: str = "Unit",
) -> tuple[int, int, int, list[ResultRecord]]:
    """Parse PHPUnit JSON result data into our ResultRecord format.

    Supports the dywm JsonResultPrinterExtension format (counts + separate status arrays)
    and legacy formats with 'line' key or 'test_class'/'test_method'.

    Args:
        json_data: Parsed JSON from phpunit-json-result-printer or custom extension
        category: Test category ("Unit" or "Kernel")

    Returns:
        Tuple of (tests, assertions, total_failures, results)
    """
    # Support legacy summary format
    if "summary" in json_data:
        counts = json_data.get("summary", {})
    else:
        counts = json_data.get("counts", {})

    tests = counts.get("tests", 0)
    assertions = counts.get("assertions", 0)
    total_failures = (
        counts.get("failed", 0)
        + counts.get("errored", 0)
        + counts.get("skipped", 0)
        + counts.get("incomplete", 0)
        + counts.get("risky", 0)
    )

    # Collect all tests from separate status arrays (new format) or legacy 'tests' array
    all_tests = []
    for status_key in ["failed", "errors", "skipped", "incomplete", "risky"]:
        all_tests.extend(json_data.get(status_key, []))

    # Also check legacy 'tests' key
    if "tests" in json_data:
        all_tests.extend(json_data["tests"])

    results = []

    for test in all_tests:
        class_name = test.get("class_name") or test.get("test_class", "")
        method_name = test.get("method_name") or test.get("test_method", "")

        # Build full test name (matching Drupal's format)
        class_part = class_name.split("::")[0] if "::" in class_name else class_name

        full_name = f"{class_part}::{method_name}" if method_name else class_name

        # Extract line number (supports both 'line_number' and legacy 'line')
        line: int | None = None
        line_value = test.get("line_number") or test.get("line")
        if line_value is not None:
            with contextlib.suppress(ValueError, TypeError):
                line = int(line_value)

        # Determine state based on which array the test came from
        state = "ERROR"  # Default for failed/errors
        if any(test in json_data.get("skipped", []) for _ in [1]):
            state = "SKIPPED"
        elif any(test in json_data.get("incomplete", []) for _ in [1]):
            state = "INCOMPLETE"
        elif any(test in json_data.get("risky", []) for _ in [1]):
            state = "RISKY"

        # Build message from test data (supports multiple field names)
        message = ""
        if test.get("failure_reason"):
            message = test["failure_reason"]
        elif test.get("message"):
            message = test["message"]

        # Handle comparison failures if present (supports both key formats)
        comparison_failures = test.get("comparison_failures", []) or []
        for cf in comparison_failures:
            expected = cf.get("expected_value") or cf.get("expected", "")
            actual = cf.get("actual_value") or cf.get("actual", "")
            diff = cf.get("diff", "")
            message += f"\nExpected: {expected}\nActual: {actual}\nDiff:\n{diff}"

        # Build details from exception info
        details_lines = []
        if "exception_class" in test:
            details_lines.append(f"{test['exception_class']}: {message}")

        results.append(
            ResultRecord(
                name=full_name,
                state=state,
                category=category,
                file_path=None,  # Will be filled by extract_filename_from_test_name
                module=extract_module_from_test_name(full_name),
                assertion_count=0,
                message=message if message else None,
                line=line,
                details="\n".join(details_lines) if details_lines else None,
                status="FAILED"
                if state in ("ERROR", "SKIPPED", "INCOMPLETE")
                else "OK",
            )
        )

    return tests, assertions, total_failures, results


def parse_unit_log(log_path: Path) -> tuple[int, int, int, list[ResultRecord]]:
    """Parse phpunit-results.json for unit tests."""
    try:
        json_data = json.loads(log_path.read_text(encoding="utf-8"))
        return parse_json_result(json_data, "Unit")
    except (FileNotFoundError, json.JSONDecodeError):
        return 0, 0, 0, []


def parse_kernel_log(log_path: Path) -> tuple[int, int, int, list[ResultRecord]]:
    """Parse phpunit-results.json for kernel tests."""
    try:
        json_data = json.loads(log_path.read_text(encoding="utf-8"))
        return parse_json_result(json_data, "Kernel")
    except (FileNotFoundError, json.JSONDecodeError):
        return 0, 0, 0, []


def extract_module_from_test_name(test_name: str) -> str | None:
    """Extract module name from test class name."""
    import re

    match = re.search(r"Tests\\([^\\]+)\\", test_name)
    return match.group(1).strip() if match else None


def extract_filename_from_test_name(test_name: str) -> str | None:
    """Extract filename from test class name."""
    # Remove test method name (e.g., "::testAdd")
    class_name = test_name.split("::")[0] if "::" in test_name else test_name

    # Split by backslash: ['Drupal', 'Tests', 'module', 'Unit', 'Service', 'AdderTest']
    parts = class_name.split("\\")
    # We want: Service\AdderTest (skip first 4 parts)
    if len(parts) >= 6:
        return "\\".join(parts[4:])
    return None


def serialize_results(results: list[ResultRecord], exit_code: int) -> dict[str, object]:
    """Convert results to JSON-serializable dictionary."""
    class_name = "Unknown"
    if results:
        first_result = results[0]
        full_name = first_result.name.split("::")[0]

        # Extract just the class name without namespace
        parts = full_name.split("\\")
        if len(parts) >= 6:
            class_name = "\\".join(parts[4:])
        elif len(parts) >= 4:
            # For kernel tests or simpler structure
            class_name = "\\".join(parts[2:])

    run_directory = Path.cwd()
    return {
        "class_name": class_name,
        "run_directory": str(run_directory),
        "test_type": "Mixed",
        "exit_code": exit_code,
        "timestamp": datetime.now().isoformat(),
        "results": [asdict(result) for result in results],
    }


def _to_test_result(record: ResultRecord) -> dict[str, object]:
    """Convert ResultRecord to TestResult-compatible dictionary.

    Args:
        record: The ResultRecord to convert

    Returns:
        Dictionary with keys matching TestResult TypedDict
    """
    return {
        "name": record.name,
        "state": record.state,
        "category": record.category,
        "module": record.module,
        "assertion_count": record.assertion_count,
        "status": record.status,
        "message": record.message,
        "line": record.line,
    }


class EvaluateStep(BaseStep[QAMetadata]):
    """Step to evaluate the current state and identify improvements."""

    def __init__(self) -> None:
        super().__init__(name="Evaluate", slug="evaluate")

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
        """Determine if this step should run in the current context."""
        return True

    def _execute(
        self, ctx: PipelineContext[QAMetadata]
    ) -> ExecutionResult[PipelineContext[QAMetadata]]:
        """Parse PHPUnit JSON results and generate normalized output with explicit validation checks.

        UPDATED PATTERN: Returns ExecutionResult with explicit validation checks

        Args:
            context: QACtx containing runner, metadata, run_dir, etc.

        Returns:
            ExecutionResult containing updated context or error state
        """
        print("────────────────────────────────────────")
        print("     Evaluating Test Output")
        print("────────────────────────────────────────")

        run_dir = ctx.run_dir
        runner = ctx.runner
        php_file = Path(ctx.metadata.php_file) if ctx.metadata.php_file else Path.cwd()
        project_root = runner.project_root

        module_root = _module_root_from_php(php_file, project_root)
        if not module_root:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_VALIDATION_ERROR,
                    message=f"Could not infer module root from {php_file}",
                    details={"php_file": str(php_file)},
                ),
            )

        run_dir.mkdir(parents=True, exist_ok=True)

        # Look for JSON result file (new format) or fall back to text logs (legacy)
        json_log_path = (
            ctx.metadata.unit_log_override
            if ctx.metadata.unit_log_override
            else (run_dir / "phpunit-results.json")
        )

        exit_code_path = run_dir / "tests.exitcode"
        exit_code = -1
        # Use EAFY pattern (try-except) instead of LBYL to prevent TOCTOU race conditions
        try:
            exit_code = int(exit_code_path.read_text().strip())
        except (FileNotFoundError, OSError, ValueError):
            print(f"Warning: Could not read exit_code from {exit_code_path}")
            exit_code = -1

        total_tests = 0
        total_assertions = 0
        total_errors = 0
        all_results: list[ResultRecord] = []

        # Parse JSON results from phpunit-json-result-printer extension (new format)
        if json_log_path.exists():
            print(f"  Parsing Unit JSON log: {json_log_path}")
            try:
                tests, assertions, errors, results = parse_unit_log(json_log_path)
                total_tests += tests
                total_assertions += assertions
                total_errors += errors
                all_results.extend(results)
            except Exception as e:
                print(f"  Warning: Failed to parse unit JSON log: {e}")

        # For kernel tests, look for separate JSON output file
        kernel_json_path = run_dir / "phpunit-kernel-results.json"
        if kernel_json_path.exists():
            print(f"  Parsing Kernel JSON log: {kernel_json_path}")
            try:
                tests, assertions, errors, results = parse_kernel_log(kernel_json_path)
                total_tests += tests
                total_assertions += assertions
                total_errors += errors
                all_results.extend(results)
            except Exception as e:
                print(f"  Warning: Failed to parse kernel JSON log: {e}")

        print(
            f"  Tests: {total_tests}, Assertions: {total_assertions}, Errors: {total_errors}"
        )

        json_output = serialize_results(all_results, exit_code)
        json_path = run_dir / "evaluate.json"
        json_path.write_text(json.dumps(json_output, indent=2), encoding="utf-8")

        # Also generate markdown version for validator
        from opencode_pipelines.core.utils.markdown_utils import (
            MarkdownParserUtility,
            TestResult,
        )

        def cast_to_test_result(results: list[dict[str, object]]) -> list[TestResult]:
            return results  # type: ignore[return-value]

        _results = [_to_test_result(result) for result in all_results]
        markdown_output = MarkdownParserUtility.serialize_results_to_markdown_bullets(
            cast_to_test_result(_results), exit_code
        )
        markdown_path = run_dir / "evaluate.md"
        markdown_path.write_text(markdown_output, encoding="utf-8")

        # Generate separate Unit markdown if unit tests exist
        unit_results = [r for r in all_results if r.category == "Unit"]
        if unit_results:

            def cast_to_test_result(
                results: list[dict[str, object]],
            ) -> list[TestResult]:
                return results  # type: ignore[return-value]

            _unit_results = [_to_test_result(r) for r in unit_results]
            unit_markdown = MarkdownParserUtility.serialize_results_to_markdown_bullets(
                cast_to_test_result(_unit_results), exit_code
            )
            (run_dir / "evaluate-unit.md").write_text(unit_markdown, encoding="utf-8")

        # Generate separate Kernel markdown if kernel tests exist
        kernel_results = [r for r in all_results if r.category == "Kernel"]
        if kernel_results:

            def cast_to_test_result(
                results: list[dict[str, object]],
            ) -> list[TestResult]:
                return results  # type: ignore[return-value]

            _kernel_results = [_to_test_result(r) for r in kernel_results]
            kernel_markdown = (
                MarkdownParserUtility.serialize_results_to_markdown_bullets(
                    cast_to_test_result(_kernel_results), exit_code
                )
            )
            (run_dir / "evaluate-kernel.md").write_text(
                kernel_markdown, encoding="utf-8"
            )

        print(f"  Output: {json_path}")
        print(f"  Markdown: {markdown_path}")

        return ExecutionResult(success=True, data=ctx)


def _module_root_from_php(php_file: Path, project_root: Path) -> str | None:
    """Extract module root from PHP file path."""
    import re

    if php_file.is_absolute():
        rel_path = str(php_file.relative_to(project_root))
    else:
        rel_path = str(php_file)

    m = re.search(r"(web/modules/custom/[^/]+)/.*", rel_path)
    return m.group(1) if m else None


if __name__ == "__main__":
    from opencode_pipelines.core.context import PipelineContext
    from opencode_pipelines.core.runner import CommandRunner

    if len(sys.argv) < 3:
        print("Usage: python3 evaluate.py <project_root> <run_dir>")
        sys.exit(1)

    project_root = Path(sys.argv[1])
    run_dir = Path(sys.argv[2])

    runner = CommandRunner(
        project_root,
        Path(__file__).parent
        / "orchestrate_file.py"
        / ".."
        / ".."
        / "bin"
        / "oc-run.sh",
    )
    php_file = (
        run_dir.parent.parent
        / "web"
        / "modules"
        / "custom"
        / "qa_pipe_test"
        / "src"
        / "Service"
        / "Adder.php"
    )

    gating = create_gating_manager_from_context(None)

    metadata = QAMetadata(
        php_file=php_file,
        rel_path=str(php_file),
        rel_noext=str(php_file.with_suffix("")),
        strategic_max_loops=1,
    )

    ctx = PipelineContext[QAMetadata](
        runner=runner,
        plan=run_dir / "plan.md",
        run_dir=run_dir,
        metadata=metadata,
        gating=gating,
        start_at=None,
        force=False,
        data_root=Path(),
    )

    # Instantiate and run the class
    step = EvaluateStep()
    result = step._execute(ctx)
    if not result.success:
        error_msg = result.error.message if result.error else "Evaluation failed"
        print(f"❌ Evaluation failed: {error_msg}")
        sys.exit(1)
    sys.exit(0)
