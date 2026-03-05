#!/usr/bin/env python3
"""
Mypy Error Tracker for Sub-Segment 4.5.4: MyPy Resolution

This script tracks and reports MyPy errors across phases of type annotation fixes.
Generates markdown reports for audit trail and progress tracking.

Usage:
    ddev exec python3 /var/www/html/src/opencode_pipelines/core/mypy_error_tracker.py --report mypy_errors.md
"""

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess

# Use dataclass for structured error tracking instead of dict[str, object]


@dataclass(frozen=False)
class MypyError:
    """Structured representation of a MyPy error."""

    file: str
    line: int
    column: int
    type: str
    message: str


class MypyErrorTracker:
    """Tracks MyPy errors and generates progress reports."""

    def __init__(self, project_root: str = "/var/www/html") -> None:
        self.project_root = Path(project_root)
        self.pipelines_dir = (
            self.project_root / ".opencode/pipelines/src/opencode_pipelines"
        )

    def run_mypy(self, strict_mode: bool = True) -> tuple[int, str]:
        """Run MyPy and return exit code and output."""
        # Check if we're already inside DDEV container
        import os

        is_in_ddev = os.environ.get("IS_DDEV_PROJECT") == "true"

        if is_in_ddev:
            cmd = ["python3", "-m", "mypy"]
        else:
            cmd = ["ddev", "exec", "python3", "-m", "mypy"]

        # Add config file if it exists
        pyproject_toml = self.project_root / ".opencode/pipelines/pyproject.toml"
        if pyproject_toml.exists():
            cmd.extend(["--config-file=.opencode/pipelines/pyproject.toml"])

        cmd.append("--show-error-codes")

        if strict_mode:
            cmd.extend(["--strict"])

        # Use relative path for pipelines directory
        rel_path = str(self.pipelines_dir.relative_to(self.project_root))
        cmd.append(rel_path)

        result = subprocess.run(
            cmd, capture_output=True, text=True, cwd=str(self.project_root), shell=False
        )

        return result.returncode, result.stdout + result.stderr

    def parse_errors(self, output: str) -> list[MypyError]:
        """Parse MyPy output into structured error objects."""
        errors: list[MypyError] = []

        lines = output.strip().split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]

            # Check if this is an error header line
            match = re.match(r"^(.+?):(\d+):\s+error:\s*(.*)$", line)

            if match:
                file_path, line_num, message_part = match.groups()

                # Collect all lines until we hit the next error or end of block
                full_message_lines = [message_part.strip()]
                i += 1

                while i < len(lines):
                    current_line = lines[i]

                    # Check if this is a new error header (skip notes)
                    if re.match(r"^.+?:\d+:\s+(error|note):", current_line):
                        break

                    # Collect continuation lines
                    if current_line.strip():
                        full_message_lines.append(current_line.strip())

                    i += 1

                # Join message parts and extract error type from brackets
                message = " ".join(full_message_lines)

                # Extract error type from the message (last bracketed item)
                # Pattern matches alphanumeric, underscores, and hyphens in brackets
                bracket_matches = re.findall(r"\[([a-zA-Z0-9_-]+)\]", message)
                error_type = bracket_matches[-1] if bracket_matches else "unknown"

                # Check for specific error groups as per Task requirements
                if (
                    "missing return type" in message.lower()
                    or "has no return type" in message.lower()
                    or "is missing a return type annotation" in message.lower()
                ):
                    error_type = "missing-return-type"
                elif (
                    "cannot be assigned to parameter" in message.lower()
                    or "incompatible type" in message.lower()
                ):
                    error_type = "assignment-error"
                elif (
                    "has no attribute" in message.lower()
                    or "cannot access attribute" in message.lower()
                ):
                    error_type = "attribute-error"

                errors.append(
                    MypyError(
                        file=file_path,
                        line=int(line_num),
                        column=0,
                        type=error_type,
                        message=message.strip(),
                    )
                )
            else:
                i += 1

        return errors

    def generate_report(self, output_file: str | None = None) -> str:
        """Generate markdown report of current MyPy errors."""
        exit_code, output = self.run_mypy(strict_mode=True)
        errors = self.parse_errors(output)

        # Group errors by file
        errors_by_file: dict[str, list[MypyError]] = {}
        for error in errors:
            file_path = error.file
            if file_path not in errors_by_file:
                errors_by_file[file_path] = []
            errors_by_file[file_path].append(error)

        # Generate markdown report
        timestamp = datetime.now().isoformat()
        report = f"""# MyPy Error Report

**Generated:** {timestamp}
**Status:** {"PASS" if exit_code == 0 else "FAIL"}
**Total Errors:** {len(errors)}

## Summary by Error Type

"""

        # Count by error type
        error_types: dict[str, int] = {}
        for error in errors:
            etype = error.type
            error_types[etype] = error_types.get(etype, 0) + 1

        for etype, count in sorted(error_types.items(), key=lambda x: -x[1]):
            report += f"- **{etype}:** {count}\n"

        report += "\n## Errors by File\n\n"

        # Report errors by file (sorted by error count)
        for file_path, file_errors in sorted(
            errors_by_file.items(), key=lambda x: -len(x[1])
        ):
            report += f"### {file_path}\n\n"

            for error in file_errors[:20]:  # Limit to first 20 per file
                report += f"- Line {error.line}: [{error.type}] {error.message}\n"

            if len(file_errors) > 20:
                report += f"... and {len(file_errors) - 20} more errors\n"

            report += "\n"

        # Save to file if specified
        if output_file:
            output_path = self.project_root / output_file
            with open(output_path, "w") as f:
                f.write(report)
            print(f"Report saved to: {output_path}")

        return report

    def compare_reports(
        self, baseline_file: str, current_file: str | None = None
    ) -> "dict[str, object]":
        """Compare two error reports and calculate reduction."""
        # This would parse existing markdown files for comparison
        # For now, return structure for future implementation
        return {
            "baseline": baseline_file,
            "current": current_file or "latest",
            "comparison": "Pending",
        }


def main() -> None:
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Track MyPy errors across phases")
    parser.add_argument("--report", "-r", help="Output report filename (markdown)")
    parser.add_argument("--compare-with", "-c", help="Baseline file for comparison")
    parser.add_argument(
        "--output-format",
        choices=["text", "json", "markdown"],
        default="markdown",
        help="Report output format",
    )

    args = parser.parse_args()

    tracker: MypyErrorTracker = MypyErrorTracker()

    if args.report:
        report = tracker.generate_report(args.report)
        print(report)
    elif args.compare_with:
        comparison = tracker.compare_reports(args.compare_with)
        print(json.dumps(comparison, indent=2))
    else:
        # Default: run and show summary
        exit_code, output = tracker.run_mypy(strict_mode=True)
        errors = tracker.parse_errors(output)

        print(f"\n{'=' * 60}")
        print("MyPy Error Summary")
        print(f"{'=' * 60}")
        print(f"Status: {'PASS ✓' if exit_code == 0 else 'FAIL ✗'}")
        print(f"Total Errors: {len(errors)}\n")

        # Count by type
        error_types: dict[str, int] = {}
        for error in errors:
            etype = error.type
            error_types[etype] = error_types.get(etype, 0) + 1

        print("Errors by Type:")
        for etype, count in sorted(error_types.items(), key=lambda x: -x[1]):
            print(f"  {etype}: {count}")


if __name__ == "__main__":
    main()
