#!/usr/bin/env python3
"""
Fixture Isolation Validator

Validates that test fixtures follow safe isolation patterns and don't introduce race conditions.

Usage:
    ddev exec "python3 -m opencode_pipelines.validation_engine.test_isolation"
    ddev exec "python3 src/opencode_pipelines/validation_engine/fixture_isolation_validator.py --report /workspace/tmp/fixture_report.md"
"""

import ast
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=False)
class FixtureViolation:
    """Represents a fixture isolation violation."""

    file_path: str
    line_number: int
    violation_type: str  # yielding_temp_dir, module_level_patch, etc.
    fixture_name: str | None
    code_snippet: str
    description: str
    recommendation: str


@dataclass(frozen=False)
class ValidationResult:
    """Results from fixture isolation validation."""

    total_files_scanned: int = 0
    total_violations_found: int = 0
    violations: list[FixtureViolation] = field(default_factory=list)

    @property
    def has_violations(self) -> bool:
        return self.total_violations_found > 0


class FixtureIsolationValidator(ast.NodeVisitor):
    """AST visitor that detects unsafe fixture patterns."""

    UNSAFE_PATTERNS = {
        "yielding_temp_dir": (
            "Fixture yields a TemporaryDirectory or isolated path - use inline context manager instead",
            "Move tempfile.TemporaryDirectory() into the test function body",
        ),
        "module_level_patch": (
            "@patch decorator at module/class level - scope leaks between tests",
            "Use with patch.object(...) inside each test function",
        ),
    }

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path
        self.violations: list[FixtureViolation] = []
        self.in_fixture = False
        self.fixture_name: str | None = None
        self.in_test_function = False
        self.test_function_depth = 0

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        """Check function definitions for fixture violations."""
        # Check if this is a pytest fixture (with or without parentheses)
        is_fixture = any(
            (
                isinstance(dec, ast.Call)
                and (
                    (isinstance(dec.func, ast.Name) and dec.func.id == "fixture")
                    or (
                        isinstance(dec.func, ast.Attribute)
                        and dec.func.attr == "fixture"
                    )
                )
            )
            or (isinstance(dec, ast.Name) and dec.id == "fixture")
            or (isinstance(dec, ast.Attribute) and dec.attr == "fixture")
            for dec in node.decorator_list
        )

        if is_fixture:
            self.in_fixture = True
            self.fixture_name = node.name

            # Check fixture body for unsafe patterns
            for child in ast.walk(node):
                if isinstance(child, ast.Yield):
                    # Look at what's being yielded
                    if child.value:
                        yield_expr = (
                            ast.unparse(child.value)
                            if hasattr(ast, "unparse")
                            else str(child.value)
                        )

                        # Only flag if fixture directly creates TemporaryDirectory,
                        # not if it yields a path from another fixture (valid pattern)
                        if (
                            "TemporaryDirectory" in yield_expr
                            and self.fixture_name != "temp_directory"
                        ):
                            try:
                                rel_path = self.file_path.relative_to(
                                    Path("/workspace")
                                )
                            except ValueError:
                                rel_path = self.file_path

                            self.violations.append(
                                FixtureViolation(
                                    file_path=str(rel_path),
                                    line_number=node.lineno,
                                    violation_type="yielding_temp_dir",
                                    fixture_name=self.fixture_name,
                                    code_snippet=f"@pytest.fixture\ndef {node.name}(...):\n    ...",
                                    description=self.UNSAFE_PATTERNS[
                                        "yielding_temp_dir"
                                    ][0],
                                    recommendation=self.UNSAFE_PATTERNS[
                                        "yielding_temp_dir"
                                    ][1],
                                )
                            )

        elif node.name.startswith("test_"):
            self.in_test_function = True

            # Check for module-level patches in test functions (should be scoped)
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call):
                    func_name = None
                    if isinstance(dec.func, ast.Name):
                        func_name = dec.func.id

                    if func_name and "patch" in func_name.lower():
                        # Check if it's a context manager (should be) or decorator (bad)
                        try:
                            rel_path = self.file_path.relative_to(Path("/workspace"))
                        except ValueError:
                            rel_path = self.file_path

                        self.violations.append(
                            FixtureViolation(
                                file_path=str(rel_path),
                                line_number=node.lineno,
                                violation_type="module_level_patch",
                                fixture_name=None,
                                code_snippet=f"@{ast.unparse(dec)}",
                                description=self.UNSAFE_PATTERNS["module_level_patch"][
                                    0
                                ],
                                recommendation=self.UNSAFE_PATTERNS[
                                    "module_level_patch"
                                ][1],
                            )
                        )


class FixtureIsolationValidatorCLI:
    """Command-line interface for fixture isolation validation."""

    def __init__(
        self, project_root: str | None = None, pipelines_dir: Path | None = None
    ) -> None:
        # If pipelines_dir is explicitly provided (for testing), derive project_root from it
        if pipelines_dir:
            self.pipelines_dir = pipelines_dir
            # For tests, use the parent of pipelines_dir as project_root
            self.project_root = pipelines_dir.parent
        else:
            # Auto-detect based on PYTHONPATH or default locations
            if Path("/workspace").exists() and (Path("/workspace") / "web").exists():
                self.project_root = Path("/workspace")
            elif (
                Path("/var/www/html").exists()
                and (Path("/var/www/html") / "web").exists()
            ):
                self.project_root = Path("/var/www/html")
            else:
                self.project_root = Path.cwd()

            # Find pipelines directory - could be in .opencode or src directly
            possible_dirs = [
                self.project_root / ".opencode/pipelines/src/opencode_pipelines",
                self.project_root / "src/opencode_pipelines",
            ]

            for potential_dir in possible_dirs:
                if potential_dir.exists():
                    self.pipelines_dir = potential_dir
                    return

            raise RuntimeError(
                f"Could not find opencode_pipelines directory under {self.project_root}"
            )

    def validate_file(self, file_path: Path) -> list[FixtureViolation]:
        """Validate a single test file."""
        violations: list[FixtureViolation] = []

        try:
            content = file_path.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(file_path))
        except (OSError, SyntaxError):
            return violations

        validator = FixtureIsolationValidator(file_path)
        validator.visit(tree)
        violations.extend(validator.violations)

        return violations

    def validate_directory(self) -> ValidationResult:
        """Validate all test files in the pipelines directory."""
        result = ValidationResult()

        for py_file in self.pipelines_dir.rglob("*.py"):
            # Only scan test files and conftest.py
            if "tests" not in str(py_file):
                continue

            result.total_files_scanned += 1
            violations = self.validate_file(py_file)
            result.violations.extend(violations)

        result.total_violations_found = len(result.violations)
        return result

    def generate_report(self, result: ValidationResult) -> str:
        """Generate a markdown report of validation results."""
        lines = [
            "# Fixture Isolation Validation Report",
            "",
            f"**Files Scanned:** {result.total_files_scanned}",
            f"**Violations Found:** {result.total_violations_found}",
            ""
            if result.total_violations_found == 0
            else "**Status: VIOLATIONS DETECTED**\n" + "=" * 60 + "\n",
        ]

        if result.violations:
            # Group by file
            by_file: dict[str, list[FixtureViolation]] = {}
            for violation in result.violations:
                if violation.file_path not in by_file:
                    by_file[violation.file_path] = []
                by_file[violation.file_path].append(violation)

            for file_path, violations in sorted(by_file.items()):
                lines.extend(
                    [
                        f"## {file_path}",
                        "",
                        "| Line | Fixture | Violation Type | Description |",
                        "|------|---------|----------------|-------------|",
                    ]
                )

                for violation in violations:
                    fixture_name = violation.fixture_name or "N/A"
                    lines.append(
                        f"| {violation.line_number} | {fixture_name} | {violation.violation_type} | {violation.description} |"
                    )

                    # Show recommendation
                    lines.extend(
                        ["", "**Recommendation:**", violation.recommendation, ""]
                    )
        else:
            lines.append("✅ All fixtures follow safe isolation patterns.")

        lines.extend(
            [
                "",
                "---",
                "",
                "**Best Practices:**",
                "",
                "1. Use inline `with tempfile.TemporaryDirectory()` in test functions instead of yielding from fixtures",
                "2. Scope all mocks with `with patch.object(...)` inside test function bodies",
                "3. Never use module-level or class-level @patch decorators",
                "4. Prefer fixture injection over global state for test isolation",
            ]
        )

        return "\n".join(lines)


def main() -> None:
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Validate test fixtures follow safe isolation patterns"
    )
    parser.add_argument(
        "--report",
        "-r",
        type=str,
        default=None,
        help="Path to write markdown report (optional)",
    )

    args = parser.parse_args()

    validator = FixtureIsolationValidatorCLI()
    result = validator.validate_directory()

    # Print summary to stdout
    print(f"Scanned {result.total_files_scanned} test files")
    print(f"Found {result.total_violations_found} fixture isolation violations")

    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)

        report_content = validator.generate_report(result)
        report_path.write_text(report_content, encoding="utf-8")

        print(f"\nReport written to: {args.report}")


if __name__ == "__main__":
    main()
