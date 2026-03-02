#!/usr/bin/env python3
from __future__ import annotations

import re
import json
import sys
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, List, Any

from opencode_pipelines.core.blueprint import PipelineContext
from opencode_pipelines.core.step_base import BasePipelineStep

__all__ = [
    "TestResult",
    "extract_summary_info",
    "parse_failure_entry",
    "parse_log",
    "parse_unit_log",
    "parse_kernel_log",
    "extract_module_from_test_name",
    "extract_filename_from_test_name",
    "serialize_results",
    "_module_root_from_php",
]

SLUG = "evaluate"


@dataclass
class TestResult:
    """Individual test entry with state and parse status."""
    name: str
    state: str
    category: str
    file_path: Optional[str]
    module: Optional[str]
    assertion_count: int
    message: Optional[str]
    line: Optional[int]
    details: Optional[str]
    status: str


def extract_summary_info(log_text: str) -> Tuple[int, int, int]:
    """Extract test count, assertion count, and error count from PHPUnit log."""
    summary_pattern = r"Tests:\s*(\d+).*?Assertions:\s*(\d+).*?(?:Errors:|Failures:)\s*(\d+)"

    match = re.search(summary_pattern, log_text, re.IGNORECASE | re.DOTALL)
    if match:
        try:
            tests = int(match.group(1))
            assertions = int(match.group(2))
            errors = int(match.group(3))
            return tests, assertions, errors
        except (ValueError, IndexError):
            raise ValueError(f"Failed to parse summary from log")

    raise ValueError("Unable to find PHPUnit summary section in log")


def parse_failure_entry(log_text: str, test_idx: int, test_name: str) -> Optional[TestResult]:
    """Parse a single test failure or error entry from PHPUnit log."""
    lines = log_text.splitlines()
    result = None

    for i, line in enumerate(lines):
        if line.startswith(f"{test_idx})") and test_name in line:
            match = re.search(r"^\d+\)\s+([^\s:]+::test\w+)", line)
            if not match or match.group(1) != test_name:
                continue
                
            module = extract_module_from_test_name(test_name)
            file_path = extract_filename_from_test_name(test_name)
            
            result = TestResult(
                name=test_name,
                state="ERROR",
                category="Unit",
                file_path=file_path,
                module=module,
                assertion_count=0,
                message=None,
                line=None,
                details=None,
                status="OK"
            )

            # Extract error message (usually the line before the stack trace)
            if i + 1 < len(lines):
                error_line = lines[i + 1].strip()
                if error_line and not error_line.startswith("at ") and not error_line.startswith("at ("):
                    result.message = error_line

            # Extract line number from next lines
            for j in range(i + 2, min(i + 10, len(lines))):
                if lines[j].startswith("/var/www/html"):
                    try:
                        line_match = re.search(r"line\s+(\d+)", lines[j])
                        if line_match:
                            result.line = int(line_match.group(1))
                            break
                    except (ValueError, IndexError):
                        continue

            # Extract stack trace details
            details_lines = []
            for j in range(i + 1, min(i + 20, len(lines))):
                trace_line = lines[j].strip()
                if trace_line.startswith("at "):
                    details_lines.append(trace_line)
                elif details_lines:
                    details_lines.append(trace_line)
            result.details = "\n".join(details_lines) if details_lines else None

            break

    return result


def parse_log(log_path: Path, category: str = "Unit") -> Tuple[int, int, int, List[TestResult]]:
    """Parse PHPUnit log and return summary info and results.
    
    Args:
        log_path: Path to the log file
        category: Test category ("Unit" or "Kernel")
    
    Returns:
        Tuple of (tests, assertions, errors, results)
    """
    try:
        log_text = log_path.read_text(encoding="utf-8")
    except (FileNotFoundError, IOError):
        return 0, 0, 0, []

    tests, assertions, errors = extract_summary_info(log_text)
    results = []

    if errors > 0:
        # Split log into sections: before and after "There were X tests:"
        before_tests_section = log_text.split("There were")[0]
        
        # Only parse errors from the section before test list
        test_pattern = r"(\d+)\)\s+([^\s:]+::test\w+)"
        
        test_matches = re.finditer(test_pattern, before_tests_section)
        for match in test_matches:
            test_name = match.group(2)
            if result := parse_failure_entry(log_text, len(results) + 1, test_name):
                result.category = category
                results.append(result)

    return tests, assertions, errors, results


def parse_unit_log(log_path: Path) -> Tuple[int, int, int, List[TestResult]]:
    """Parse phpunit-unit.log and return summary info and results."""
    return parse_log(log_path, "Unit")


def parse_kernel_log(log_path: Path) -> Tuple[int, int, int, List[TestResult]]:
    """Parse phpunit-kernel.log and return summary info and results."""
    return parse_log(log_path, "Kernel")


def extract_module_from_test_name(test_name: str) -> Optional[str]:
    """Extract module name from test class name."""
    match = re.search(r"Tests\\([^\\]+)\\", test_name)
    return match.group(1).strip() if match else None


def extract_filename_from_test_name(test_name: str) -> Optional[str]:
    """Extract filename from test class name."""
    # Remove test method name (e.g., "::testAdd")
    if "::" in test_name:
        class_name = test_name.split("::")[0]
    else:
        class_name = test_name

    # Split by backslash: ['Drupal', 'Tests', 'module', 'Unit', 'Service', 'AdderTest']
    parts = class_name.split("\\")
    # We want: Service\AdderTest (skip first 4 parts)
    if len(parts) >= 6:
        return "\\".join(parts[4:])
    return None
def serialize_results(results: List[TestResult], exit_code: int) -> dict:
    """Convert results to JSON-serializable dictionary."""
    class_name = "Unknown"
    if results:
        first_result = results[0]
        full_name = first_result.name.split("::")[0]

        # Extract just the class name without namespace: Service\AdderTest from Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest
        # Skip 'Drupal', 'Tests', module name, and 'Unit'
        parts = full_name.split("\\")
        if len(parts) >= 6:
            class_name = "\\".join(parts[4:])
        elif len(parts) >= 4:
            # For kernel tests or simpler structure
            class_name = "\\".join(parts[2:])

    run_directory = Path.cwd()
    json_output = {
        "class_name": class_name,
        "run_directory": str(run_directory),
        "test_type": "Mixed",
        "exit_code": exit_code,
        "timestamp": datetime.now().isoformat(),
        "results": [asdict(result) for result in results]
    }

    return json_output


def serialize_results_to_markdown(results: List[TestResult], exit_code: int) -> str:
    """Convert results to markdown format for validator agent."""
    markdown_lines = [
        "# Test Results Summary",
        "",
        f"**Exit Code:** {exit_code}",
        f"**Timestamp:** {datetime.now().isoformat()}",
        "",
        "## Test Results",
        ""
    ]
    
    if not results:
        markdown_lines.append("No test results found.")
        return "\n".join(markdown_lines)
    
    # Add a table for results
    markdown_lines.extend([
        "| Test Name | State | Category | Module | Assertions | Status |",
        "|-----------|-------|----------|--------|------------|--------|"
    ])
    
    for result in results:
        markdown_lines.append(
            f"| {result.name} | {result.state} | {result.category} | {result.module or 'N/A'} | {result.assertion_count} | {result.status} |"
        )
    
    return "\n".join(markdown_lines)


class EvaluateStep(BasePipelineStep):
    """Evaluate step that parses PHPUnit logs and generates normalized results."""

    def __init__(self):
        super().__init__(slug=SLUG, name="Evaluate")

    def should_run(self, context: PipelineContext) -> bool:
        """Determine if this step should run in the current context."""
        # Evaluate should run when tests have been run
        return True

    def run(self, context: PipelineContext) -> Path:
        """Parse PHPUnit logs and generate normalized JSON results.

        Args:
            context: PipelineContext containing runner, php_file, run_dir, etc.

        Returns:
            Path to generated evaluate.json file
        """
        print("────────────────────────────────────────")
        print("     Evaluating Test Output")
        print("────────────────────────────────────────")

        run_dir = context.run_dir
        runner = context.runner
        php_file = Path(context.php_file)
        project_root = Path(runner.project_root)

        module_root = _module_root_from_php(php_file, project_root)
        if not module_root:
            print(f"Error: Could not infer module root from {php_file}")
            raise ValueError(f"Could not infer module root from {php_file}")

        run_dir.mkdir(parents=True, exist_ok=True)

        unit_log_path = run_dir / "phpunit-unit.log"
        kernel_log_path = run_dir / "phpunit-kernel.log"
        exit_code_path = run_dir / "tests.exitcode"

        exit_code = -1
        if exit_code_path.exists():
            try:
                exit_code = int(exit_code_path.read_text().strip())
            except (ValueError, IOError):
                print(f"Warning: Could not read exit_code from {exit_code_path}")
                exit_code = -1

        total_tests = 0
        total_assertions = 0
        total_errors = 0
        all_results: List[TestResult] = []

        if unit_log_path.exists():
            print(f"  Parsing Unit log: {unit_log_path}")
            tests, assertions, errors, results = parse_unit_log(unit_log_path)
            total_tests += tests
            total_assertions += assertions
            total_errors += errors
            all_results.extend(results)
        else:
            print(f"  Unit log not found: {unit_log_path}")

        if kernel_log_path.exists():
            print(f"  Parsing Kernel log: {kernel_log_path}")
            tests, assertions, errors, results = parse_kernel_log(kernel_log_path)
            total_tests += tests
            total_assertions += assertions
            total_errors += errors
            all_results.extend(results)
        else:
            print(f"  Kernel log not found: {kernel_log_path}")

        print(f"  Tests: {total_tests}, Assertions: {total_assertions}, Errors: {total_errors}")

        json_output = serialize_results(all_results, exit_code)
        json_path = run_dir / "evaluate.json"
        json_path.write_text(json.dumps(json_output, indent=2), encoding="utf-8")

        # Also generate markdown version for validator
        from opencode_pipelines.core.utils.markdown_utils import serialize_results_to_markdown_bullets
        markdown_output = serialize_results_to_markdown_bullets([asdict(result) for result in all_results], exit_code)
        markdown_path = run_dir / "evaluate.md"
        markdown_path.write_text(markdown_output, encoding="utf-8")

        print(f"  Output: {json_path}")
        print(f"  Markdown: {markdown_path}")

        return json_path


def _module_root_from_php(php_file: Path, project_root: Path) -> Optional[str]:
    """Extract module root from PHP file path."""
    if php_file.is_absolute():
        rel_path = str(php_file.relative_to(project_root))
    else:
        rel_path = str(php_file)

    m = re.search(r"(web/modules/custom/[^/]+)/.*", rel_path)
    return m.group(1) if m else None


if __name__ == "__main__":
    from opencode_pipelines.core.runner import CommandRunner

    if len(sys.argv) < 3:
        print("Usage: python3 evaluate.py <project_root> <run_dir>")
        sys.exit(1)

    project_root = Path(sys.argv[1])
    run_dir = Path(sys.argv[2])

    runner = CommandRunner(project_root, Path(__file__).parent / "orchestrate_file.py" / ".." / ".." / "bin" / "oc-run.sh")
    php_file = run_dir.parent.parent / "web" / "modules" / "custom" / "qa_pipe_test" / "src" / "Service" / "Adder.php"

    ctx = PipelineContext(
        runner=runner,
        php_file=php_file,
        rel_path=str(php_file),
        rel_noext=str(php_file.with_suffix('')),
        plan=run_dir / "plan.md",
        run_dir=run_dir,
        max_strategic_loops=1,
        max_tactical_retries=1,
        start_at=None,
        force=False,
        data_root=Path(".")
    )

    # Instantiate and run the class
    step = EvaluateStep()
    step.run(ctx)
    sys.exit(0)