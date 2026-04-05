#!/usr/bin/env python3
"""Mypy Error Tracker for Sub-Segment 4.5.4: MyPy Resolution."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re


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
        import os

        is_in_ddev = os.environ.get("IS_DDEV_PROJECT") == "true"

        if is_in_ddev:
            cmd = ["python3", "-m", "mypy"]
        else:
            cmd = ["ddev", "exec", "python3", "-m", "mypy"]

        pyproject_toml = self.project_root / ".opencode/pipelines/pyproject.toml"
        if pyproject_toml.exists():
            cmd.extend(["--config-file=.opencode/pipelines/pyproject.toml"])

        cmd.append("--show-error-codes")

        if strict_mode:
            cmd.extend(["--strict"])

        rel_path = str(self.pipelines_dir.relative_to(self.project_root))
        cmd.append(rel_path)

        import subprocess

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

            match = re.match(r"^(.+?):(\d+):(\d+):\s+error:\s*(.*)$", line)

            if match:
                file_path, line_num_str, column_str, message_part = match.groups()
                line_num = int(line_num_str)
                column = int(column_str)

                full_message_lines = [message_part.strip()]
                i += 1

                while i < len(lines):
                    current_line = lines[i]

                    if re.match(r"^.+?:\d+:\d+:\s+(error|note):", current_line):
                        break

                    if current_line.strip():
                        full_message_lines.append(current_line.strip())

                    i += 1

                message = " ".join(full_message_lines)

                bracket_matches = re.findall(r"\[([a-zA-Z0-9_-]+)\]", message)
                error_type = bracket_matches[-1] if bracket_matches else "unknown"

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
                        line=line_num,
                        column=column,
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

        errors_by_file: dict[str, list[MypyError]] = {}
        for error in errors:
            file_path = error.file
            if file_path not in errors_by_file:
                errors_by_file[file_path] = []
            errors_by_file[file_path].append(error)

        timestamp = datetime.now().isoformat()
        report = f"""# MyPy Error Report

**Generated:** {timestamp}
**Status:** {"PASS" if exit_code == 0 else "FAIL"}
**Total Errors:** {len(errors)}

## Summary by Error Type

"""

        error_types: dict[str, int] = {}
        for error in errors:
            etype = error.type
            error_types[etype] = error_types.get(etype, 0) + 1

        for etype, count in sorted(error_types.items(), key=lambda x: -x[1]):
            report += f"- **{etype}:** {count}\n"

        report += "\n## Errors by File\n\n"

        for file_path, file_errors in sorted(
            errors_by_file.items(), key=lambda x: -len(x[1])
        ):
            report += f"### {file_path}\n\n"

            for error in file_errors[:20]:
                report += f"- Line {error.line}: [{error.type}] {error.message}\n"

            if len(file_errors) > 20:
                report += f"... and {len(file_errors) - 20} more errors\n"

            report += "\n"

        if output_file:
            output_path = self.project_root / output_file
            with output_path.open("w") as f:
                f.write(report)
            print(f"Report saved to: {output_path}")

        return report


if __name__ == "__main__":
    import sys

    tracker = MypyErrorTracker()
    errors = tracker.parse_errors(sys.stdin.read())
    print(f"Found {len(errors)} errors")
