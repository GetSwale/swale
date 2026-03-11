#!/usr/bin/env python3
"""
Mypy Validation Script for Sub-Segment 4.5.4: MyPy Resolution

Runs acceptance criteria validation tests to verify strict type compliance.

Usage:
    ddev exec python3 /var/www/html/src/opencode_pipelines/core/mypy_validation.py --acceptance-criteria all
"""

import argparse
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import subprocess

# Use dataclasses for structured validation results instead of dict[str, object]


@dataclass(frozen=False)
class ConfigCheckResult:
    """Result of AC-4.5.4.A configuration checks."""

    check_mypy_ini_exists: bool = False
    check_strict_mode_enabled: bool = False

    @property
    def passed(self) -> bool:
        """Return True only if all config checks pass."""
        return self.check_mypy_ini_exists and self.check_strict_mode_enabled


@dataclass(frozen=False)
class ZeroErrorsResult:
    """Result of AC-4.5.4.F zero-errors check."""

    check_zero_mypy_errors: bool = False

    @property
    def passed(self) -> bool:
        """Return True only if zero mypy errors check passes."""
        return self.check_zero_mypy_errors


@dataclass(frozen=False)
class ValidationSummary:
    """Validation summary statistics."""

    total_checks: int = 0
    passed_checks: int = 0
    pass_rate: str = "N/A"


@dataclass(frozen=False)
class ValidationResult:
    """Result of a validation check."""

    passed: bool = False
    error_count: int = 0
    sample_errors: list[str] = field(default_factory=list)


# All possible value types in the validation results mapping
CriterionResult = (
    ValidationResult | ConfigCheckResult | ZeroErrorsResult | ValidationSummary
)


class MypyValidator:
    """Validates MyPy strict mode compliance."""

    def __init__(self, project_root: str = "/var/www/html") -> None:
        self.project_root = Path(project_root)
        self.pipelines_dir = (
            self.project_root / ".opencode/pipelines/src/opencode_pipelines"
        )

    def check_mypy_ini_exists(self) -> bool:
        """AC-4.5.4.A.1: Verify MyPy configuration exists in pyproject.toml."""
        # Use absolute path from project_root - use EAFY pattern (try-except) instead of LBYL
        config_file = self.project_root / ".opencode/pipelines/pyproject.toml"
        try:
            content = config_file.read_text()
            return "[tool.mypy]" in content
        except FileNotFoundError:
            return False

    def check_strict_mode_enabled(self) -> bool:
        """AC-4.5.4.A.2: Verify strict mode is enabled in pyproject.toml."""
        # Use EAFY pattern (try-except) instead of LBYL to prevent TOCTOU race conditions
        pyproject = self.project_root / ".opencode/pipelines/pyproject.toml"
        try:
            content = pyproject.read_text()
            return "strict = true" in content
        except FileNotFoundError:
            return False

    def check_no_missing_return_types(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.B: Verify no 'missing return type' errors remain."""
        _exit_code, output = self._run_mypy()

        missing_return_errors = [
            line
            for line in output.split("\n")
            if "missing return type" in line.lower()
            or "has no return type" in line.lower()
        ]

        return len(missing_return_errors) == 0, missing_return_errors

    def check_no_untyped_defs(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.C: Verify no 'untyped definition' errors remain."""
        _exit_code, output = self._run_mypy()

        untyped_errors = [
            line
            for line in output.split("\n")
            if "untyped definition" in line.lower() or "missing type" in line.lower()
        ]

        return len(untyped_errors) == 0, untyped_errors

    def check_protocol_compliance(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.D: Verify Protocol-based type compliance (no attribute access errors)."""
        _exit_code, output = self._run_mypy()

        protocol_errors = [
            line
            for line in output.split("\n")
            if "cannot access attribute" in line.lower() or "object*" in line
        ]

        return len(protocol_errors) == 0, protocol_errors

    def check_generic_parameterization(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.E: Verify generic types are properly parameterized."""
        _exit_code, output = self._run_mypy()

        generic_errors = [
            line
            for line in output.split("\n")
            if "cannot be assigned to parameter" in line.lower()
            or "invariant type parameter" in line.lower()
        ]

        return len(generic_errors) == 0, generic_errors

    def check_zero_mypy_errors(self) -> bool:
        """AC-4.5.4.F: Verify zero MyPy errors in strict mode."""
        exit_code, _ = self._run_mypy()
        return exit_code == 0

    def check_type_ignore_cleanup(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.G: Verify no # type: ignore comments exist — all are policy violations.

        Per AGENTS.md: a justification comment does not make suppression acceptable.
        Every # type: ignore must be fixed, not documented.
        """
        ignore_comments: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            content = py_file.read_text()
            lines = content.split("\n")

            for i, line in enumerate(lines):
                if "# type: ignore" in line:
                    ignore_comments.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(ignore_comments) == 0, ignore_comments

    def check_no_noqa_comments(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.H: Verify no # noqa comments exist — all are policy violations."""
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                if "# noqa" in line:
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_cast_usage(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.I: Verify no typing.cast() calls exist without stub-defect justification.

        cast() silences mypy with no runtime check — same violation as Any or type: ignore.
        """
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                if "cast(" in line and not line.strip().startswith("#"):
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_kwargs_any(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.J: Verify no **kwargs: Any patterns — use Unpack[TypedDict] or explicit kwargs."""
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                if "**kwargs: Any" in line or "**kwargs:Any" in line:
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_callable_ellipsis(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.K: Verify no Callable[..., T] — ellipsis args are Any in disguise."""
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                if "Callable[..." in line and not line.strip().startswith("#"):
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_object_annotation(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.L: Verify no 'object' used as a type annotation."""
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                # Match ': object' and '-> object' and 'object]' in annotations
                if (
                    ": object" in line
                    or "-> object" in line
                    or "[object]" in line
                    or "[object," in line
                    or ", object]" in line
                ):
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_bare_except_exception(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.M: Verify no bare 'except Exception' or 'except:' clauses."""
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                stripped = line.strip()
                if stripped.startswith("except Exception") or stripped == "except:":
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_suppress_exception(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.N: Verify no contextlib.suppress(Exception) — use specific exception types."""
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                if "suppress(Exception)" in line and not line.strip().startswith("#"):
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_relative_imports(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.O: Verify no relative imports — all imports must be absolute."""
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                stripped = line.strip()
                if stripped.startswith("from .") or stripped.startswith("import ."):
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_hasattr_getattr_workarounds(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.P: Verify hasattr/getattr are not used to avoid declaring proper types.

        Legitimate duck-typing uses are allowed; flagging here for manual review of any
        occurrence so the agent confirms intent rather than papering over an untyped object.
        """
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                if "hasattr(" in line or "getattr(" in line:
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_pass_in_except(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.Q: Verify no bare 'pass' in except blocks without justification comment."""

        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            lines = py_file.read_text().split("\n")
            in_except = False
            for i, line in enumerate(lines):
                stripped = line.strip()
                if re.match(r"except\b", stripped):
                    in_except = True
                elif in_except:
                    if stripped == "pass":
                        # pass with no comment on same line — violation
                        violations.append(f"{py_file}:{i + 1}: {line.strip()}")
                        in_except = False
                    elif stripped and not stripped.startswith("#"):
                        in_except = False

        return len(violations) == 0, violations

    def check_no_exception_swallowing(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.R: Verify exceptions are not swallowed by logging without re-raise.

        Catching an exception and only logging it, without re-raising or handling,
        is a policy violation — silent failure is harder to debug than a crash.
        """

        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            lines = py_file.read_text().split("\n")
            in_except = False
            except_body: list[tuple[int, str]] = []
            for i, line in enumerate(lines):
                stripped = line.strip()
                if re.match(r"except\b", stripped):
                    in_except = True
                    except_body = []
                elif in_except:
                    if stripped and not stripped.startswith("#"):
                        except_body.append((i + 1, stripped))
                        # Block ends when indentation drops back
                        if not line.startswith((" ", "\t")):
                            in_except = False
                            # Check if block only has logger calls and no raise
                            has_log = any(
                                "logger." in s or "logging." in s or "print(" in s
                                for _, s in except_body
                            )
                            has_raise = any(
                                s.startswith("raise") for _, s in except_body
                            )
                            if has_log and not has_raise and except_body:
                                lno, src = except_body[0]
                                violations.append(f"{py_file}:{lno}: {src}")
                            except_body = []

        return len(violations) == 0, violations

    def check_no_dict_str_any(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.S: Verify no dict[str, Any] or dict[str, object] — use TypedDict."""
        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                if "dict[str, Any]" in line or "dict[str, object]" in line:
                    violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def check_no_dict_expansion_into_typed_calls(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.T: Verify no **dict expansion into typed function calls.

        Unpacking a dict as **some_dict bypasses all argument type checking.
        Arguments must be passed explicitly.
        """

        violations: list[str] = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            for i, line in enumerate(py_file.read_text().split("\n")):
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                # Match **identifier (not **kwargs in a def, not **{} literal)
                if re.search(r"\*\*[a-zA-Z_][a-zA-Z0-9_]*", line):
                    # Exclude function definitions (def foo(**kwargs))
                    if not re.match(r"\s*def ", line):
                        violations.append(f"{py_file}:{i + 1}: {line.strip()}")

        return len(violations) == 0, violations

    def _run_mypy(self) -> tuple[int, str]:
        """Run MyPy with strict mode enabled."""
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
        cmd.append("--strict")

        # Use relative path for pipelines directory
        rel_path = str(self.pipelines_dir.relative_to(self.project_root))
        cmd.append(rel_path)

        result = subprocess.run(
            cmd, capture_output=True, text=True, cwd=str(self.project_root), shell=False
        )

        return result.returncode, result.stdout + result.stderr

    def run_validation(self, criteria: str = "all") -> dict[str, CriterionResult]:
        """Run validation suite and return results."""
        results: dict[str, CriterionResult] = {}

        if criteria in ["all", "A"]:
            results["AC-4.5.4.A"] = ConfigCheckResult(
                check_mypy_ini_exists=self.check_mypy_ini_exists(),
                check_strict_mode_enabled=self.check_strict_mode_enabled(),
            )

        if criteria in ["all", "B"]:
            passed, errors = self.check_no_missing_return_types()
            results["AC-4.5.4.B"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "C"]:
            passed, errors = self.check_no_untyped_defs()
            results["AC-4.5.4.C"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "D"]:
            passed, errors = self.check_protocol_compliance()
            results["AC-4.5.4.D"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "E"]:
            passed, errors = self.check_generic_parameterization()
            results["AC-4.5.4.E"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "F"]:
            results["AC-4.5.4.F"] = ZeroErrorsResult(
                check_zero_mypy_errors=self.check_zero_mypy_errors()
            )

        if criteria in ["all", "G"]:
            passed, errors = self.check_type_ignore_cleanup()
            results["AC-4.5.4.G"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "H"]:
            passed, errors = self.check_no_noqa_comments()
            results["AC-4.5.4.H"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "I"]:
            passed, errors = self.check_no_cast_usage()
            results["AC-4.5.4.I"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "J"]:
            passed, errors = self.check_no_kwargs_any()
            results["AC-4.5.4.J"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "K"]:
            passed, errors = self.check_no_callable_ellipsis()
            results["AC-4.5.4.K"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "L"]:
            passed, errors = self.check_no_object_annotation()
            results["AC-4.5.4.L"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "M"]:
            passed, errors = self.check_no_bare_except_exception()
            results["AC-4.5.4.M"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "N"]:
            passed, errors = self.check_no_suppress_exception()
            results["AC-4.5.4.N"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "O"]:
            passed, errors = self.check_no_relative_imports()
            results["AC-4.5.4.O"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "P"]:
            passed, errors = self.check_no_hasattr_getattr_workarounds()
            results["AC-4.5.4.P"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "Q"]:
            passed, errors = self.check_no_pass_in_except()
            results["AC-4.5.4.Q"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "R"]:
            passed, errors = self.check_no_exception_swallowing()
            results["AC-4.5.4.R"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "S"]:
            passed, errors = self.check_no_dict_str_any()
            results["AC-4.5.4.S"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        if criteria in ["all", "T"]:
            passed, errors = self.check_no_dict_expansion_into_typed_calls()
            results["AC-4.5.4.T"] = ValidationResult(
                passed=passed, error_count=len(errors), sample_errors=errors[:3]
            )

        # Calculate overall pass rate
        total_checks = len(results)

        def is_passed_check(result_value: CriterionResult) -> bool:
            """Check if a validation result passed."""
            if isinstance(result_value, ValidationSummary):
                return False
            return result_value.passed

        passed_checks = sum(1 for v in results.values() if is_passed_check(v))

        summary = ValidationSummary(
            total_checks=total_checks,
            passed_checks=passed_checks,
            pass_rate=f"{(passed_checks / total_checks * 100):.1f}%"
            if total_checks > 0
            else "N/A",
        )
        results["_summary"] = summary

        return results

    def print_results(self, results: dict[str, CriterionResult]) -> None:
        """Print validation results in readable format."""
        print("\n" + "=" * 60)
        print("MyPy Validation Results")
        print("=" * 60)

        for criterion, result in results.items():
            if criterion.startswith("_"):
                continue

            print(f"\n{criterion}:")

            if isinstance(result, ConfigCheckResult):
                for fname, fval in [
                    ("check_mypy_ini_exists", result.check_mypy_ini_exists),
                    ("check_strict_mode_enabled", result.check_strict_mode_enabled),
                ]:
                    status = "✓ PASS" if fval else "✗ FAIL"
                    print(f"  {status}: {fname}")
            elif isinstance(result, ZeroErrorsResult):
                status = "✓ PASS" if result.check_zero_mypy_errors else "✗ FAIL"
                print(f"  {status}: check_zero_mypy_errors")
            elif isinstance(result, ValidationResult):
                status = "✓ PASS" if result.passed else "✗ FAIL"
                count = result.error_count
                print(f"  {status}: {count} issues found")
                for error in result.sample_errors:
                    print(f"    - {error[:100]}...")
            elif isinstance(result, ValidationSummary):
                pass  # summary printed separately below

        # Print summary
        if "_summary" in results:
            summary = results["_summary"]
            print("\n" + "-" * 60)
            if isinstance(summary, ValidationSummary):
                print(
                    f"Overall: {summary.passed_checks}/{summary.total_checks} checks passed"
                )
                print(f"Pass Rate: {summary.pass_rate}")
            print("=" * 60)


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Validate MyPy strict mode compliance")
    parser.add_argument(
        "--acceptance-criteria",
        "-a",
        choices=[
            "all",
            "A",
            "B",
            "C",
            "D",
            "E",
            "F",
            "G",
            "H",
            "I",
            "J",
            "K",
            "L",
            "M",
            "N",
            "O",
            "P",
            "Q",
            "R",
            "S",
            "T",
        ],
        default="all",
        help="Which acceptance criteria to validate",
    )
    parser.add_argument(
        "--output-format",
        "-o",
        choices=["text", "json"],
        default="text",
        help="Output format for results",
    )

    args = parser.parse_args()

    validator: MypyValidator = MypyValidator()
    results = validator.run_validation(args.acceptance_criteria)

    if args.output_format == "json":
        print(json.dumps(results, indent=2))
    else:
        validator.print_results(results)


if __name__ == "__main__":
    main()
