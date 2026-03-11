"""verify_tests_pass gate implementation.

See 05-validation-gates.md Section 2.2 for API specification.
"""

from pathlib import Path
import subprocess

from opencode_pipelines.blueprint_implementer.models.data_classes import CanonicalACID
from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult
from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
    BlueprintParser,
)
from opencode_pipelines.core.generate_baseline import PytestResult


def verify_tests_pass(
    blueprint_path: Path,
    target_dir: Path,
    ac_ids: list[CanonicalACID],
    timeout_seconds: int = 300,
) -> GateResult:
    """Run pytest on test files matching AC IDs from blueprint.

    Args:
        blueprint_path: Path to subtask blueprint file
        target_dir: Directory containing blueprint and generated artifacts
        ac_ids: List of AC ID instances from parsed blueprint
        timeout_seconds: Maximum time for pytest execution (default 300s)

    Returns:
        GateResult with success=True if all tests pass, False otherwise

    Algorithm:
        1. Parse blueprint to discover AC IDs and test file mappings
        2. For each AC with associated test file:
           a. Run pytest on that specific test file
           b. Collect exit code and output
        3. Aggregate results across all test files
        4. Return GateResult with pass/fail status
    """
    parser = BlueprintParser(blueprint_path)
    result = parser.parse()

    test_files: dict[CanonicalACID, Path] = {}
    for ac in result.acs:
        if hasattr(ac, "test_file_path") and ac.test_file_path is not None:
            test_file = ac.test_file_path
            if isinstance(test_file, Path) and test_file.exists():
                test_files[ac.id] = test_file

    if not test_files:
        return GateResult(
            success=False,
            error="No test files discovered from blueprint",
        )

    all_passed = True
    failures: list[dict[str, object]] = []

    for ac_id, test_file in test_files.items():
        pytest_result = _run_pytest_on_file(test_file, timeout_seconds)

        if not pytest_result.passed:
            all_passed = False
            failures.append(
                {
                    "ac_id": str(ac_id),
                    "test_file": str(test_file),
                    "error": pytest_result.error_details or "",
                    "output": pytest_result.failures,
                }
            )

    if not all_passed:
        return GateResult(
            success=False,
            error=f"{len(failures)} test file(s) failed",
            details={"failures": failures},
        )

    return GateResult(success=True)


def _run_pytest_on_file(test_file: Path, timeout_seconds: int) -> PytestResult:
    """Run pytest on a single test file with timeout.

    Args:
        test_file: Path to the test file to run
        timeout_seconds: Maximum time for pytest execution

    Returns:
        PytestResult with passed flag, error message, and output

    Uses subprocess with timeout for execution.
    """
    try:
        result = subprocess.run(
            ["python3", "-m", "pytest", str(test_file), "-v"],
            cwd=str(test_file.parent),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )

        passed = result.returncode == 0
        return PytestResult(
            exit_code=result.returncode,
            collected=0,
            passed=1 if passed else 0,
            failed=0 if passed else 1,
            skipped=0,
            error_details=[{"detail": result.stderr or result.stdout}],
            failures=[],
        )
    except subprocess.TimeoutExpired:
        return PytestResult(
            exit_code=-1,
            collected=0,
            passed=False,
            failed=1,
            skipped=0,
            error_details=[{"detail": "pytest timed out"}],
            failures=[],
        )
