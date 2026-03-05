#!/usr/bin/env python3
"""
Mypy Validation Script for Sub-Segment 4.5.4: MyPy Resolution

Runs acceptance criteria validation tests to verify strict type compliance.

Usage:
    ddev exec python3 src/opencode_pipelines/core/mypy_validation.py --acceptance-criteria all
"""

import subprocess
from pathlib import Path
from typing import Optional, Any


class MypyValidator:
    """Validates MyPy strict mode compliance."""

    def __init__(self, project_root: str = "/var/www/html") -> None:
        self.project_root = Path(project_root)
        self.pipelines_dir = self.project_root / ".opencode/pipelines/src/opencode_pipelines"

    def check_mypy_ini_exists(self) -> bool:
        """AC-4.5.4.A.1: Verify MyPy configuration exists in pyproject.toml."""
        # Use absolute path from project_root
        config_file = self.project_root / ".opencode/pipelines/pyproject.toml"
        if config_file.exists():
            content = config_file.read_text()
            return "[tool.mypy]" in content
        return False

    def check_strict_mode_enabled(self) -> bool:
        """AC-4.5.4.A.2: Verify strict mode is enabled in pyproject.toml."""
        pyproject = self.project_root / ".opencode/pipelines/pyproject.toml"
        if pyproject.exists():
            content = pyproject.read_text()
            return "strict = true" in content
        return False

    def check_no_missing_return_types(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.B: Verify no 'missing return type' errors remain."""
        exit_code, output = self._run_mypy()

        missing_return_errors = [
            line for line in output.split('\n')
            if "missing return type" in line.lower() or "has no return type" in line.lower()
        ]

        return len(missing_return_errors) == 0, missing_return_errors

    def check_no_untyped_defs(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.C: Verify no 'untyped definition' errors remain."""
        exit_code, output = self._run_mypy()

        untyped_errors = [
            line for line in output.split('\n')
            if "untyped definition" in line.lower() or "missing type" in line.lower()
        ]

        return len(untyped_errors) == 0, untyped_errors

    def check_protocol_compliance(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.D: Verify Protocol-based type compliance (no attribute access errors)."""
        exit_code, output = self._run_mypy()

        protocol_errors = [
            line for line in output.split('\n')
            if "cannot access attribute" in line.lower() or "object*" in line
        ]

        return len(protocol_errors) == 0, protocol_errors

    def check_generic_parameterization(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.E: Verify generic types are properly parameterized."""
        exit_code, output = self._run_mypy()

        generic_errors = [
            line for line in output.split('\n')
            if "cannot be assigned to parameter" in line.lower() or
               "invariant type parameter" in line.lower()
        ]

        return len(generic_errors) == 0, generic_errors

    def check_zero_mypy_errors(self) -> bool:
        """AC-4.5.4.F: Verify zero MyPy errors in strict mode."""
        exit_code, _ = self._run_mypy()
        return exit_code == 0

    def check_type_ignore_cleanup(self) -> tuple[bool, list[str]]:
        """AC-4.5.4.G: Verify type: ignore comments are cleaned up or justified."""
        # Search for all type: ignore comments in source files
        ignore_comments = []

        for py_file in self.pipelines_dir.rglob("*.py"):
            content = py_file.read_text()
            lines = content.split('\n')

            for i, line in enumerate(lines):
                if "# type: ignore" in line and not any(
                    justification in line.lower()
                    for justification in ["justified", "temporary", "upstream bug"]
                ):
                    ignore_comments.append(f"{py_file}:{i+1}: {line.strip()}")

        return len(ignore_comments) == 0, ignore_comments

    def _run_mypy(self) -> tuple[int, str]:
        """Run MyPy with strict mode enabled."""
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
        cmd.append("--strict")

        # Use relative path for pipelines directory
        rel_path = str(self.pipelines_dir.relative_to(self.project_root))
        cmd.append(rel_path)

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(self.project_root),
            shell=False
        )

        return result.returncode, result.stdout + result.stderr

    def run_validation(self, criteria: str = "all") -> dict[str, Any]:
        """Run validation suite and return results."""
        results: dict[str, Any] = {}

        if criteria in ["all", "A"]:
            results["AC-4.5.4.A"] = {
                "check_mypy_ini_exists": self.check_mypy_ini_exists(),
                "check_strict_mode_enabled": self.check_strict_mode_enabled()
            }

        if criteria in ["all", "B"]:
            passed, errors = self.check_no_missing_return_types()
            results["AC-4.5.4.B"] = {
                "passed": passed,
                "error_count": len(errors),
                "sample_errors": errors[:3]
            }

        if criteria in ["all", "C"]:
            passed, errors = self.check_no_untyped_defs()
            results["AC-4.5.4.C"] = {
                "passed": passed,
                "error_count": len(errors),
                "sample_errors": errors[:3]
            }

        if criteria in ["all", "D"]:
            passed, errors = self.check_protocol_compliance()
            results["AC-4.5.4.D"] = {
                "passed": passed,
                "error_count": len(errors),
                "sample_errors": errors[:3]
            }

        if criteria in ["all", "E"]:
            passed, errors = self.check_generic_parameterization()
            results["AC-4.5.4.E"] = {
                "passed": passed,
                "error_count": len(errors),
                "sample_errors": errors[:3]
            }

        if criteria in ["all", "F"]:
            results["AC-4.5.4.F"] = {
                "check_zero_mypy_errors": self.check_zero_mypy_errors()
            }

        if criteria in ["all", "G"]:
            passed, errors = self.check_type_ignore_cleanup()
            results["AC-4.5.4.G"] = {
                "passed": passed,
                "unjustified_ignores": len(errors),
                "sample_errors": errors[:3]
            }

        # Calculate overall pass rate
        total_checks = sum(1 for v in results.values() if isinstance(v, dict))
        
        def is_passed_check(result_dict: Any) -> bool:
            """Check if a validation result passed."""
            if not isinstance(result_dict, dict):
                return False
            
            # Check for direct boolean checks (AC-A, AC-F)
            if any(k.startswith("check_") and v is True for k, v in result_dict.items()):
                return all(isinstance(k, str) and k.startswith("check_") and val is True 
                          for k, val in result_dict.items())
            
            # Check for error-count based checks (AC-B through AC-E, AC-G)
            if "passed" in result_dict:
                passed_val = result_dict["passed"]
                return bool(passed_val) if isinstance(passed_val, bool) else False
            
            return False
        
        passed_checks = sum(1 for v in results.values() if is_passed_check(v))

        results["_summary"] = {
            "total_checks": total_checks,
            "passed_checks": passed_checks,
            "pass_rate": f"{(passed_checks/total_checks*100):.1f}%" if total_checks > 0 else "N/A"
        }

        return results

    def print_results(self, results: dict[str, Any]) -> None:
        """Print validation results in readable format."""
        print("\n" + "=" * 60)
        print("MyPy Validation Results")
        print("=" * 60)

        for criterion, result in results.items():
            if criterion.startswith("_"):
                continue

            print(f"\n{criterion}:")

            if isinstance(result, dict):
                if "check_" in list(result.keys())[0]:
                    # Direct boolean checks
                    for check_name, passed in result.items():
                        status = "✓ PASS" if passed else "✗ FAIL"
                        print(f"  {status}: {check_name}")
                elif "passed" in result:
                    # Check with error counts
                    status = "✓ PASS" if result["passed"] else "✗ FAIL"
                    # Handle different key names for error count
                    error_count_key = 'error_count' if 'error_count' in result else \
                                     'unjustified_ignores' if 'unjustified_ignores' in result else None
                    if error_count_key:
                        print(f"  {status}: {result[error_count_key]} issues found")
                    if result.get("sample_errors"):
                        for error in result["sample_errors"]:
                            print(f"    - {error[:100]}...")
                else:
                    # Generic dict output
                    for key, value in result.items():
                        print(f"  {key}: {value}")
            else:
                print(f"  Result: {result}")

        # Print summary
        if "_summary" in results:
            summary = results["_summary"]
            print("\n" + "-" * 60)
            print(f"Overall: {summary['passed_checks']}/{summary['total_checks']} checks passed")
            print(f"Pass Rate: {summary['pass_rate']}")
            print("=" * 60)


def main() -> None:
    """CLI entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Validate MyPy strict mode compliance")
    parser.add_argument(
        "--acceptance-criteria", "-a",
        choices=["all", "A", "B", "C", "D", "E", "F", "G"],
        default="all",
        help="Which acceptance criteria to validate"
    )
    parser.add_argument(
        "--output-format", "-o",
        choices=["text", "json"],
        default="text",
        help="Output format for results"
    )

    args = parser.parse_args()

    validator: MypyValidator = MypyValidator()
    results = validator.run_validation(args.acceptance_criteria)

    if args.output_format == "json":
        import json
        print(json.dumps(results, indent=2))
    else:
        validator.print_results(results)


if __name__ == "__main__":
    main()
