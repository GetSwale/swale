"""verify_type_safety gate implementation.

See 05-validation-gates.md Section 2.3 for API specification.
"""

from pathlib import Path
import subprocess

from opencode_pipelines.blueprint_implementer.models.gate_result import GateResult
from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
    BlueprintParseResult,
    BlueprintParser,
)
from opencode_pipelines.core.generate_baseline import RuffResult
from opencode_pipelines.core.mypy_error_tracker import MypyErrorTracker


def verify_type_safety(
    blueprint_path: Path,
    target_dir: Path,
    timeout_seconds: int = 600,
) -> GateResult:
    """Run mypy strict mode and ruff check/format on implementation files.

    Args:
        blueprint_path: Path to subtask blueprint file
        target_dir: Directory containing implementation files
        timeout_seconds: Maximum time for validation (default 600s)

    Returns:
        GateResult with success=True if mypy and ruff pass, False otherwise

    Algorithm:
        1. Parse blueprint to discover target implementation files
        2. Run mypy strict mode on each file
        3. Run ruff check on each file
        4. Run ruff format --check on each file
        5. Aggregate results and return GateResult

    Short-Circuit Behavior:
        - Return immediately on mypy failure (no need to run ruff if types are wrong)
        - Return immediately on ruff check failure (no need to run format check)
        - Only run ruff format if both mypy and ruff check pass
    """
    parser = BlueprintParser(blueprint_path)
    parse_result = parser.parse()

    impl_files: list[Path] = _discover_implementation_files(parse_result, target_dir)

    if not impl_files:
        return GateResult(
            success=False,
            error="No implementation files discovered from blueprint",
        )

    target_dir_str = str(target_dir)

    # Step 2: Run mypy strict mode (short-circuit on failure)
    tracker = MypyErrorTracker(project_root=target_dir_str)
    exit_code, output = tracker.run_mypy(strict_mode=True)

    mypy_errors = tracker.parse_errors(output)

    if exit_code != 0:
        return GateResult(
            success=False,
            error=f"mypy strict mode failed: {len(mypy_errors)} errors",
            details={
                "mypy_errors": [
                    {"file": e.file, "line": e.line, "message": e.message}
                    for e in mypy_errors[:20]
                ],
                "ruff_violations": [],
                "format_violations": [],
            },
        )

    # Step 3: Run ruff check (short-circuit on failure)
    ruff_check_result, violations = _run_ruff_check(target_dir, impl_files)

    if ruff_check_result.exit_code != 0:
        return GateResult(
            success=False,
            error=f"ruff check failed: {len(violations)} violations",
            details={
                "mypy_errors": [],
                "ruff_violations": violations,
                "format_violations": [],
            },
        )

    # Step 4: Run ruff format --check (only if mypy and check pass)
    ruff_format_tuple = _run_ruff_format(target_dir, impl_files)
    ruff_format_result = ruff_format_tuple[0]
    format_violations = ruff_format_tuple[1]

    if ruff_format_result.exit_code != 0:
        return GateResult(
            success=False,
            error=f"ruff format failed: {len(format_violations)} violations",
            details={
                "mypy_errors": [],
                "ruff_violations": [],
                "format_violations": format_violations,
            },
        )

    return GateResult(success=True)


def _discover_implementation_files(
    parse_result: BlueprintParseResult, target_dir: Path
) -> list[Path]:
    """Extract implementation file paths from blueprint.

    Args:
        parse_result: BlueprintParseResult instance
        target_dir: Directory containing implementation files

    Searches for file paths in:
    - AC "Required file:" fields (e.g., "**Required file:** `.opencode/.../models.py`")
    - Phase-based implementation steps

    Returns:
        List of unique Path instances

    Note: This method is heuristic-based; blueprints should consistently specify
    target files in "Reference Information" or AC sections.
    """
    impl_files: list[Path] = []

    acs_attr = getattr(parse_result, "acs", [])
    for ac in acs_attr:
        if hasattr(ac, "required_file") and ac.required_file:
            file_path_str = str(ac.required_file)
            file_path = Path(file_path_str)
            if not file_path.is_absolute():
                file_path = target_dir / file_path
            impl_files.append(file_path)

    return list(set(impl_files))


def _run_ruff_check(
    target_dir: Path, files: list[Path]
) -> tuple[RuffResult, list[dict[str, object]]]:
    """Run ruff check on specified files.

    Args:
        target_dir: Working directory for ruff execution
        files: List of file paths to check

    Returns:
        Tuple of (RuffResult, violations list)
    """
    try:
        result = subprocess.run(
            ["ruff", "check"] + [str(f) for f in files],
            cwd=str(target_dir),
            capture_output=True,
            text=True,
            timeout=300,
        )

        passed = result.returncode == 0

        violations: list[dict[str, object]] = []
        if not passed:
            for line in result.stdout.split("\n"):
                if ":" in line and ("error" in line.lower() or "E" in line):
                    parts = line.split(":")
                    if len(parts) >= 3:
                        file_part = parts[0]
                        try:
                            line_num = int(parts[1])
                        except ValueError:
                            line_num = 0
                        violations.append(
                            {
                                "file": file_part,
                                "line": line_num,
                                "message": ":".join(parts[2:]),
                            }
                        )

        return (
            RuffResult(
                exit_code=result.returncode,
                total_violations=len(violations),
                violations_by_rule={},
                violations_by_file={},
            ),
            violations,
        )
    except subprocess.TimeoutExpired:
        return (
            RuffResult(
                exit_code=-1,
                total_violations=0,
                violations_by_rule={},
                violations_by_file={},
            ),
            [],
        )


def _run_ruff_format(
    target_dir: Path, files: list[Path]
) -> tuple[RuffResult, list[dict[str, object]]]:
    """Run ruff format --check on specified files.

    Args:
        target_dir: Working directory for ruff execution
        files: List of file paths to check

    Returns:
        Tuple of (RuffResult, violations list)
    """
    try:
        result = subprocess.run(
            ["ruff", "format", "--check"] + [str(f) for f in files],
            cwd=str(target_dir),
            capture_output=True,
            text=True,
            timeout=300,
        )

        passed = result.returncode == 0

        violations: list[dict[str, object]] = []
        if not passed:
            for line in result.stdout.split("\n"):
                if line.startswith("---") or line.startswith("+++"):
                    continue
                if "diff" in line.lower():
                    parts = line.split()
                    file_part = parts[-1] if parts else "unknown"
                    violations.append({"file": file_part, "line": 0, "message": line})

        return (
            RuffResult(
                exit_code=result.returncode,
                total_violations=len(violations),
                violations_by_rule={},
                violations_by_file={},
            ),
            violations,
        )
    except subprocess.TimeoutExpired:
        return (
            RuffResult(
                exit_code=-1,
                total_violations=0,
                violations_by_rule={},
                violations_by_file={},
            ),
            [],
        )
