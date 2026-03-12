#!/usr/bin/env python3
"""
Baseline Generator for pytest, mypy, and ruff

Generates comprehensive baseline reports capturing both summary statistics
and full error details across all three tools.

Usage:
    # From DDEV container
    ddev exec python3 /var/www/html/.opencode/pipelines/src/opencode_pipelines/core/generate_baseline.py --output /workspace/tmp/baseline.md

    # Or from host with proper paths
    python3 .opencode/pipelines/src/opencode_pipelines/core/generate_baseline.py --output baseline.md
"""

from dataclasses import dataclass, field
from datetime import datetime
import os
import re
import subprocess
from pathlib import Path


@dataclass(frozen=False)
class MypyResult:
    """Structured result from mypy run."""

    exit_code: int = 0
    total_errors: int = 0
    errors_by_type: dict[str, int] = field(default_factory=dict)
    errors_by_file: dict[str, list[dict]] = field(default_factory=dict)


@dataclass(frozen=False)
class RuffResult:
    """Structured result from ruff run."""

    exit_code: int = 0
    total_violations: int = 0
    violations_by_rule: dict[str, int] = field(default_factory=dict)
    violations_by_file: dict[str, list[dict]] = field(default_factory=dict)


@dataclass(frozen=False)
class PytestResult:
    """Structured result from pytest run."""

    exit_code: int = 0
    collected: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    error_details: list[dict] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)


class BaselineGenerator:
    """Generates baseline reports for pytest, mypy, and ruff."""

    def __init__(self, project_root: str = "/var/www/html") -> None:
        self.project_root = Path(project_root)
        self.pipelines_dir = (
            self.project_root / ".opencode/pipelines/src/opencode_pipelines"
        )

    def _run_command(self, cmd: list[str], cwd: str | None = None) -> tuple[int, str]:
        """Run a command and return exit code and output."""
        is_in_ddev = os.environ.get("IS_DDEV_PROJECT") == "true"

        if not is_in_ddev and cwd is None:
            cmd = ["ddev", "exec"] + cmd

        result = subprocess.run(
            cmd, capture_output=True, text=True, cwd=cwd or str(self.project_root)
        )
        return result.returncode, result.stdout + result.stderr

    def run_mypy(self) -> MypyResult:
        """Run mypy and parse results."""
        result = MypyResult()

        is_in_ddev = os.environ.get("IS_DDEV_PROJECT") == "true"

        if is_in_ddev:
            cmd = ["python3", "-m", "mypy"]
        else:
            cmd = ["ddev", "exec", "python3", "-m", "mypy"]

        pyproject_toml = self.project_root / ".opencode/pipelines/pyproject.toml"
        if pyproject_toml.exists():
            cmd.extend(["--config-file=.opencode/pipelines/pyproject.toml"])

        cmd.extend(["--show-error-codes", "--strict", str(self.pipelines_dir)])

        exit_code, output = self._run_command(cmd)
        result.exit_code = exit_code

        errors: list[dict] = []
        lines = output.strip().split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            match = re.match(r"^(.+?):(\d+):\s+error:\s*(.*)$", line)

            if match:
                file_path, line_num, message_part = match.groups()

                full_message_lines = [message_part.strip()]
                i += 1

                while i < len(lines):
                    current_line = lines[i]
                    if re.match(r"^.+?:\d+:\s+(error|note):", current_line):
                        break
                    if current_line.strip():
                        full_message_lines.append(current_line.strip())
                    i += 1

                message = " ".join(full_message_lines)
                bracket_matches = re.findall(r"\[([a-zA-Z0-9_-]+)\]", message)
                error_type = bracket_matches[-1] if bracket_matches else "unknown"

                errors.append(
                    {
                        "file": file_path,
                        "line": int(line_num),
                        "type": error_type,
                        "message": message.strip(),
                    }
                )

                result.errors_by_file.setdefault(file_path, []).append(
                    {
                        "line": int(line_num),
                        "type": error_type,
                        "message": message.strip(),
                    }
                )

                if error_type not in result.errors_by_type:
                    result.errors_by_type[error_type] = 0
                result.errors_by_type[error_type] += 1
            else:
                i += 1

        result.total_errors = len(errors)
        return result

    def run_ruff(self) -> RuffResult:
        """Run ruff check and parse results."""
        result = RuffResult()

        is_in_ddev = os.environ.get("IS_DDEV_PROJECT") == "true"

        cmd: list[str] = []
        if is_in_ddev:
            cmd = ["python3", "-m", "ruff", "check"]
        else:
            try:
                import shutil

                ruff_path = shutil.which("ruff") or "ruff"
            except Exception:
                ruff_path = "ruff"
            cmd = ["ddev", "exec", ruff_path, "check"]

        if not cmd:
            return result

        cmd.extend(["--output-format=text"])
        cmd.append(str(self.pipelines_dir))

        try:
            exit_code, output = self._run_command(cmd)
        except FileNotFoundError:
            print("Warning: ruff not found in PATH. Skipping ruff check.")
            return result
        result.exit_code = exit_code

        violations: list[dict] = []
        for line in output.strip().split("\n"):
            if not line or "All checks passed" in line:
                continue

            match = re.match(r'^(.+?):(\d+):(\d+):\s+(\w+)\s+(.*)$', line)
            if match:
                file_path, line_num, col_num, code, message = match.groups()

                violations.append(
                    {
                        "file": file_path,
                        "line": int(line_num),
                        "column": int(col_num),
                        "code": code,
                        "message": message.strip(),
                    }
                )

                result.violations_by_file.setdefault(file_path, []).append(
                    {"line": int(line_num), "code": code, "message": message.strip()}
                )

                if code not in result.violations_by_rule:
                    result.violations_by_rule[code] = 0
                result.violations_by_rule[code] += 1

        result.total_violations = len(violations)
        return result

    def run_pytest(self) -> PytestResult:
        """Run pytest and parse results."""
        result = PytestResult()

        is_in_ddev = os.environ.get("IS_DDEV_PROJECT") == "true"

        if is_in_ddev:
            cmd = ["python3", "-m", "pytest"]
        else:
            cmd = ["ddev", "exec", "python3", "-m", "pytest"]

        cmd.extend(
            [
                str(self.pipelines_dir / "core/tests"),
                str(self.pipelines_dir / "qa/tests"),
                "-v",
                "--tb=short",
            ]
        )

        exit_code, output = self._run_command(cmd)
        result.exit_code = exit_code

        # Parse collected count - handles "collected X items", "X tests collected" formats
        collected_match = re.search(r"(?i)(?:collected|found)\s+(\d+)\s+(?:items|tests?)", output)
        if collected_match:
            result.collected = int(collected_match.group(1))

        # Parse summary line - handles various pytest formats:
        # "X passed, Y skipped" | "X passed, Y failed" | "X passed in Ys"
        # Match only lines with comma after "passed" or ending with "in Xs" to avoid matching test names
        for pattern in [
            r"(?i)(\d+)\s+passed,\s*(\d+)\s+skipped",  # "638 passed, 1 skipped"
            r"(?i)(\d+)\s+passed,\s*(\d+)\s+failed",    # "X passed, Y failed"
            r"(?i)(\d+)\s+passed in \d+[.,]\d+s",       # "638 passed in 3.06s"
        ]:
            match = re.search(pattern, output)
            if match:
                result.passed = int(match.group(1))
                if len(match.groups()) > 1 and match.group(2):
                    second_num_str = match.group(2)
                    # Check context to determine if it's skipped or failed
                    line_context = output[match.start():match.end()+50]
                    if "skipped" in line_context.lower()[:30]:
                        result.skipped = int(second_num_str.replace(",", ".").split()[0])
                    elif "failed" in line_context.lower()[:30]:
                        result.failed = int(second_num_str)
                break  # Use first match found (most specific patterns first)

        for match in re.finditer(r"ERROR.*?(?=PASSED|FAILED|$)", output, re.DOTALL):
            result.error_details.append({"detail": match.group(0)[:200]})

        failure_pattern = r"(FAIL|FAILED)\s+(.+?):(\d+)\s+\((.*)\)"
        for match in re.finditer(failure_pattern, output):
            result.failures.append(
                {
                    "file": match.group(2),
                    "line": int(match.group(3)),
                    "reason": match.group(4).strip(),
                }
            )

        return result

    def generate_markdown_report(self) -> str:
        """Generate comprehensive markdown baseline report."""
        timestamp = datetime.now().isoformat()

        print("Running mypy...")
        mypy_result = self.run_mypy()

        print("Running ruff...")
        ruff_result = self.run_ruff()

        print("Running pytest...")
        pytest_result = self.run_pytest()

        report_lines: list[str] = []
        report_lines.append("# Baseline Report\n")
        report_lines.append(f"**Generated:** {timestamp}\n")
        report_lines.append("---\n")

        # MyPy Section
        report_lines.append("## MyPy Results\n")
        mypy_status = "PASS" if mypy_result.exit_code == 0 else "FAIL"
        report_lines.append(f"**Status:** {mypy_status}\n")
        report_lines.append(f"**Total Errors:** {mypy_result.total_errors}\n")

        if mypy_result.errors_by_type:
            report_lines.append("\n### Errors by Type\n")
            for error_type, count in sorted(
                mypy_result.errors_by_type.items(), key=lambda x: -x[1]
            ):
                report_lines.append(f"- **{error_type}:** {count}\n")

        if mypy_result.errors_by_file:
            report_lines.append("\n### Errors by File\n")
            for file_path, errors in sorted(
                mypy_result.errors_by_file.items(), key=lambda x: -len(x[1])
            ):
                report_lines.append(f"\n#### {file_path}\n")
                for error in errors[:20]:
                    report_lines.append(
                        f"- Line {error['line']}: [{error['type']}] {error['message'][:80]}"
                    )
                if len(errors) > 20:
                    report_lines.append(f"... and {len(errors) - 20} more errors\n")

        # Ruff Section
        report_lines.append("\n---\n\n## Ruff Results\n")
        ruff_status = "PASS" if ruff_result.exit_code == 0 else "FAIL"
        report_lines.append(f"**Status:** {ruff_status}\n")
        report_lines.append(f"**Total Violations:** {ruff_result.total_violations}\n")

        if ruff_result.violations_by_rule:
            report_lines.append("\n### Violations by Rule\n")
            for rule, count in sorted(
                ruff_result.violations_by_rule.items(), key=lambda x: -x[1]
            ):
                report_lines.append(f"- **{rule}:** {count}\n")

        if ruff_result.violations_by_file:
            report_lines.append("\n### Violations by File\n")
            for file_path, violations in sorted(
                ruff_result.violations_by_file.items(), key=lambda x: -len(x[1])
            ):
                report_lines.append(f"\n#### {file_path}\n")
                for violation in violations[:20]:
                    report_lines.append(
                        f"- Line {violation['line']}: [{violation['code']}] {violation['message'][:80]}"
                    )
                if len(violations) > 20:
                    report_lines.append(f"... and {len(violations) - 20} more violations\n")

        # Pytest Section
        report_lines.append("\n---\n\n## Pytest Results\n")
        pytest_status = "PASS" if pytest_result.exit_code == 0 else "FAIL"
        report_lines.append(f"**Status:** {pytest_status}\n")
        report_lines.append(f"**Collected:** {pytest_result.collected}\n")
        report_lines.append(f"**Passed:** {pytest_result.passed}\n")
        report_lines.append(f"**Failed:** {pytest_result.failed}\n")
        report_lines.append(f"**Skipped:** {pytest_result.skipped}\n")

        if pytest_result.failures:
            report_lines.append("\n### Failures\n")
            for failure in pytest_result.failures[:20]:
                report_lines.append(
                    f"- **{failure['file']}** (line {failure['line']}): {failure['reason']}"
                )
            if len(pytest_result.failures) > 20:
                report_lines.append(f"... and {len(pytest_result.failures) - 20} more failures\n")

        if pytest_result.error_details:
            report_lines.append("\n### Errors\n")
            for error in pytest_result.error_details[:10]:
                report_lines.append(f"- {error.get('detail', 'Unknown')}\n")

        # Summary Section
        report_lines.append("\n---\n\n## Summary\n")
        all_passed = (
            mypy_result.exit_code == 0
            and ruff_result.exit_code == 0
            and pytest_result.failed == 0
        )
        overall_status = "ALL CHECKS PASSED" if all_passed else "SOME CHECKS FAILED"
        report_lines.append(f"**Overall Status:** {overall_status}\n")

        return "\n".join(report_lines)

    def generate(self, output_path: str | Path) -> None:
        """Generate baseline and write to file."""
        report = self.generate_markdown_report()
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(report)


def translate_path(path_str: str | Path) -> tuple[str, str]:
    """Translate between host (/workspace) and DDEV container (/var/www/html) paths.
    
    Returns a tuple of (host_path, ddev_container_path).
    """
    path = Path(path_str)
    
    if str(path).startswith("/workspace"):
        return str(path), str(path).replace("/workspace", "/var/www/html", 1)
    elif str(path).startswith("/var/www/html"):
        return str(path).replace("/var/www/html", "/workspace", 1), str(path)
    
    # Assume relative to workspace or absolute path not starting with /workspace
    abs_path = Path.cwd() / path if not path.is_absolute() else path
    if str(abs_path).startswith("/workspace"):
        return translate_path(str(abs_path))
    
    raise ValueError(f"Cannot determine host/container mapping for path: {path}")


def main() -> None:
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate baseline reports for pytest, mypy, and ruff"
    )
    parser.add_argument(
        "--output", "-o", required=True, help="Output file path (e.g., /workspace/tmp/baseline.md)"
    )

    args = parser.parse_args()

    host_path, ddev_path = translate_path(args.output)

    generator: BaselineGenerator = BaselineGenerator()
    generator.generate(ddev_path)
    
    print(f"\nHost output location: {host_path}")
    print(f"DDEV container location: {ddev_path}")


if __name__ == "__main__":
    main()