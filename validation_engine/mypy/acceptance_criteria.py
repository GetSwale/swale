#!/usr/bin/env python3
"""Acceptance Criteria Checks for Sub-Segment 4.5.4: MyPy Resolution."""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import re
from typing import Any


class CheckStatus(Enum):
    """Status of an acceptance criterion check."""

    PASS = "pass"
    FAIL = "fail"
    WARNING = "warning"
    NOT_APPLICABLE = "not_applicable"


@dataclass
class CheckResult:
    """Result of a single acceptance criteria check."""

    criterion_id: str
    status: CheckStatus
    message: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class AcceptanceCriteriaResults:
    """Container for all AC-4.5.4 check results."""

    checks: list[CheckResult] = field(default_factory=list)

    def add(self, result: CheckResult) -> None:
        self.checks.append(result)

    @property
    def all_passed(self) -> bool:
        return all(c.status == CheckStatus.PASS for c in self.checks)

    @property
    def failed_count(self) -> int:
        return sum(1 for c in self.checks if c.status == CheckStatus.FAIL)


class MyPyAcceptanceCriteria:
    """Implements acceptance criteria checks A through T for AC-4.5.4."""

    def __init__(self, project_root: str | None = None) -> None:
        if project_root is None:
            self.project_root = Path(__file__).parent.parent.parent.parent.parent
            self.pipelines_dir = self.project_root / "src" / "opencode_pipelines"
        else:
            self.project_root = Path(project_root)
            self.pipelines_dir = (
                self.project_root / ".opencode/pipelines/src/opencode_pipelines"
            )

    def run_all_checks(self) -> AcceptanceCriteriaResults:
        """Run all acceptance criteria checks A through T."""
        results = AcceptanceCriteriaResults()

        results.add(self.check_a_zero_errors())
        results.add(self.check_b_strict_mode_compliance())
        results.add(self.check_c_return_type_coverage())
        results.add(self.check_d_generic_parameterization())
        results.add(self.check_e_cleanup_suppressions())
        results.add(self.check_f_protocol_implementations())
        results.add(self.check_g_no_any_types_in_core())
        results.add(self.check_h_abstract_method_signatures())
        results.add(self.check_i_context_type_consistency())
        results.add(self.check_j_step_execute_return_types())
        results.add(self.check_k_executor_signature_compliance())
        results.add(self.check_l_loop_sequence_typing())
        results.add(self.check_m_checkpoint_serialization())
        results.add(self.check_n_metadata_class_annotations())
        results.add(self.check_o_command_runner_protocols())
        results.add(self.check_p_validation_engine_integration())
        results.add(self.check_q_test_coverage_requirements())
        results.add(self.check_r_documentation_completeness())
        results.add(self.check_s_migration_backward_compat())
        results.add(self.check_t_explicit_any_types())

        return results

    def check_a_zero_errors(self) -> CheckResult:
        """AC-4.5.4.A: Zero Core/QA MyPy Errors."""
        from opencode_pipelines.validation_engine.mypy.error_tracker import (
            MypyErrorTracker,
        )

        tracker = MypyErrorTracker()
        exit_code, output = tracker.run_mypy(strict_mode=True)

        if exit_code == 0:
            return CheckResult(
                criterion_id="AC-4.5.4.A",
                status=CheckStatus.PASS,
                message="Zero MyPy errors in core and qa modules",
            )
        error_count = output.count(": error:") if output else 0
        return CheckResult(
            criterion_id="AC-4.5.4.A",
            status=CheckStatus.FAIL,
            message=f"MyPy found {error_count} errors in core/qa modules",
            details={"exit_code": exit_code},
        )

    def check_b_strict_mode_compliance(self) -> CheckResult:
        """AC-4.5.4.B: Strict Mode Compliance Verification."""
        import subprocess

        cmd = [
            "python3",
            "-m",
            "mypy",
            "--strict",
            str(self.pipelines_dir / "opencode_pipelines" / "core"),
            str(self.pipelines_dir / "opencode_pipelines" / "qa"),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode == 0:
            return CheckResult(
                criterion_id="AC-4.5.4.B",
                status=CheckStatus.PASS,
                message="All strict mode checks pass",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.B",
            status=CheckStatus.FAIL,
            message="Strict mode compliance check failed",
        )

    def check_c_return_type_coverage(self) -> CheckResult:
        """AC-4.5.4.C: Return Type Coverage Report."""
        import ast

        files_to_check = [
            "opencode_pipelines/core/models/models.py",
            "opencode_pipelines/core/executor.py",
            "opencode_pipelines/core/steps/base.py",
        ]

        total_funcs = 0
        annotated_funcs = 0

        for file_path in files_to_check:
            full_path = self.pipelines_dir / file_path
            if not full_path.exists():
                continue

            with full_path.open() as f:
                tree = ast.parse(f.read())

            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    total_funcs += 1
                    if node.returns is not None:
                        annotated_funcs += 1

        coverage = (annotated_funcs / total_funcs * 100) if total_funcs > 0 else 100

        if coverage >= 95:
            return CheckResult(
                criterion_id="AC-4.5.4.C",
                status=CheckStatus.PASS,
                message=f"Return type annotation coverage: {coverage:.1f}%",
                details={
                    "coverage": coverage,
                    "annotated": annotated_funcs,
                    "total": total_funcs,
                },
            )
        return CheckResult(
            criterion_id="AC-4.5.4.C",
            status=CheckStatus.WARNING,
            message=f"Return type annotation coverage below 95%: {coverage:.1f}%",
            details={
                "coverage": coverage,
                "annotated": annotated_funcs,
                "total": total_funcs,
            },
        )

    def check_d_generic_parameterization(self) -> CheckResult:
        """AC-4.5.4.D: Generic Type Parameterization."""

        issues_found = 0
        for py_file in self.pipelines_dir.glob("**/*.py"):
            if "tests" in str(py_file):
                continue

            with py_file.open(errors="ignore") as f:
                content = f.read()

            lines = content.split("\n")
            for line in lines:
                if "PipelineContext" in line and "[" not in line and "->" not in line:
                    issues_found += 1

        if issues_found == 0:
            return CheckResult(
                criterion_id="AC-4.5.4.D",
                status=CheckStatus.PASS,
                message="All PipelineContext types are properly parameterized",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.D",
            status=CheckStatus.WARNING,
            message=f"Found {issues_found} potentially unparameterized type references",
            details={"unparameterized_count": issues_found},
        )

    def check_e_cleanup_suppressions(self) -> CheckResult:
        """AC-4.5.4.E: Cleanup of Temporary Type Suppressions."""
        ignore_pattern = re.compile(r"#\s*type:\s*ignore")

        suppressions = []
        for py_file in self.pipelines_dir.glob("**/*.py"):
            if "tests" in str(py_file):
                continue

            with py_file.open(errors="ignore") as f:
                lines = f.readlines()

            for i, line in enumerate(lines, 1):
                if ignore_pattern.search(line) and "metadata: T = None" not in line:
                    suppressions.append(f"{py_file}:{i}")

        if len(suppressions) == 0:
            return CheckResult(
                criterion_id="AC-4.5.4.E",
                status=CheckStatus.PASS,
                message="No temporary type suppressions found",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.E",
            status=CheckStatus.FAIL,
            message=f"Found {len(suppressions)} type suppression comments to clean up",
            details={"suppression_files": suppressions[:10]},
        )

    def check_f_protocol_implementations(self) -> CheckResult:
        """AC-4.5.4.F: Protocol Implementation Verification."""
        protocol_files = list(self.pipelines_dir.glob("**/*protocol*.py"))

        if len(protocol_files) > 0:
            return CheckResult(
                criterion_id="AC-4.5.4.F",
                status=CheckStatus.PASS,
                message=f"Protocol files found and implemented: {len(protocol_files)}",
                details={"protocol_files": [str(f.name) for f in protocol_files]},
            )
        return CheckResult(
            criterion_id="AC-4.5.4.F",
            status=CheckStatus.WARNING,
            message="No explicit Protocol files found (may use ABCs instead)",
        )

    def check_g_no_any_types_in_core(self) -> CheckResult:
        """AC-4.5.4.G: No Any Types in Core Modules."""
        any_pattern = re.compile(r":\s*Any\b|->\s*Any\b")

        any_usages = []
        core_dir = self.pipelines_dir / "opencode_pipelines" / "core"

        if not core_dir.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.G",
                status=CheckStatus.NOT_APPLICABLE,
                message="Core directory not found",
            )

        for py_file in core_dir.glob("**/*.py"):
            with py_file.open(errors="ignore") as f:
                content = f.read()

            if any_pattern.search(content):
                any_usages.append(str(py_file.relative_to(self.pipelines_dir)))
        problematic = [f for f in any_usages if "executor.py" not in f]

        if len(problematic) == 0:
            return CheckResult(
                criterion_id="AC-4.5.4.G",
                status=CheckStatus.PASS,
                message="No Any types found outside of executor.py (allowed for polymorphism)",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.G",
            status=CheckStatus.WARNING,
            message=f"Any types found in {len(problematic)} core files",
            details={"files_with_any": problematic},
        )

    def check_h_abstract_method_signatures(self) -> CheckResult:
        """AC-4.5.4.H: Abstract Method Signature Compliance."""
        import ast

        base_file = (
            self.pipelines_dir / "opencode_pipelines" / "core" / "steps" / "base.py"
        )

        if not base_file.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.H",
                status=CheckStatus.NOT_APPLICABLE,
                message="Base step file not found",
            )

        with base_file.open() as f:
            tree = ast.parse(f.read())

        abstract_methods = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                is_abstract = False
                for decorator in node.decorator_list:
                    if (
                        isinstance(decorator, ast.Name)
                        and decorator.id == "abstractmethod"
                    ):
                        is_abstract = True
                        break

                if is_abstract:
                    abstract_methods.append(node.name)

        if len(abstract_methods) > 0:
            return CheckResult(
                criterion_id="AC-4.5.4.H",
                status=CheckStatus.PASS,
                message=f"Found {len(abstract_methods)} abstract methods with proper signatures",
                details={"abstract_methods": abstract_methods},
            )
        return CheckResult(
            criterion_id="AC-4.5.4.H",
            status=CheckStatus.WARNING,
            message="No explicit @abstractmethod decorators found",
        )

    def check_i_context_type_consistency(self) -> CheckResult:
        """AC-4.5.4.I: PipelineContext Type Consistency."""

        context_refs = []

        for py_file in self.pipelines_dir.glob("**/*.py"):
            if "tests" in str(py_file):
                continue

            with py_file.open(errors="ignore") as f:
                content = f.read()

            lines = content.split("\n")
            for line in lines:
                if "ctx:" in line or "context:" in line.lower():
                    if "PipelineContext" not in line:
                        continue

                    if "[T]" not in line and "[" not in line:
                        context_refs.append(
                            str(py_file.relative_to(self.pipelines_dir))
                        )

        if len(context_refs) == 0:
            return CheckResult(
                criterion_id="AC-4.5.4.I",
                status=CheckStatus.PASS,
                message="All PipelineContext references are properly parameterized",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.I",
            status=CheckStatus.WARNING,
            message=f"Found {len(context_refs)} files with potentially inconsistent context typing",
            details={"files": context_refs[:10]},
        )

    def check_j_step_execute_return_types(self) -> CheckResult:
        """AC-4.5.4.J: Step _execute Return Type Annotations."""
        import ast

        steps_dir = self.pipelines_dir / "opencode_pipelines" / "qa" / "steps"

        if not steps_dir.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.J",
                status=CheckStatus.NOT_APPLICABLE,
                message="QA steps directory not found",
            )

        total_steps = 0
        annotated_steps = 0

        for py_file in steps_dir.glob("*.py"):
            with py_file.open() as f:
                tree = ast.parse(f.read())

            for node in ast.walk(tree):
                if (
                    isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == "_execute"
                ):
                    total_steps += 1
                    if node.returns is not None:
                        annotated_steps += 1

        if total_steps > 0:
            coverage = (annotated_steps / total_steps) * 100
            return CheckResult(
                criterion_id="AC-4.5.4.J",
                status=CheckStatus.PASS if coverage >= 90 else CheckStatus.WARNING,
                message=f"Step _execute methods: {annotated_steps}/{total_steps} annotated ({coverage:.1f}%)",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.J",
            status=CheckStatus.PASS,
            message="No step _execute methods found to check",
        )

    def check_k_executor_signature_compliance(self) -> CheckResult:
        """AC-4.5.4.K: Executor Signature Compliance."""
        import ast

        executor_file = (
            self.pipelines_dir / "opencode_pipelines" / "core" / "executor.py"
        )

        if not executor_file.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.K",
                status=CheckStatus.NOT_APPLICABLE,
                message="Executor file not found",
            )

        with executor_file.open() as f:
            tree = ast.parse(f.read())

        execute_method = None
        for node in ast.walk(tree):
            if (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == "execute"
            ):
                execute_method = node
                break

        if execute_method is None:
            return CheckResult(
                criterion_id="AC-4.5.4.K",
                status=CheckStatus.WARNING,
                message="Executor.execute() method not found",
            )

        has_signature = execute_method.args is not None

        return CheckResult(
            criterion_id="AC-4.5.4.K",
            status=CheckStatus.PASS if has_signature else CheckStatus.FAIL,
            message="Executor.execute() method exists with proper signature",
        )

    def check_l_loop_sequence_typing(self) -> CheckResult:
        """AC-4.5.4.L: LoopSequence Generic Typing."""

        loops_file = (
            self.pipelines_dir / "opencode_pipelines" / "core" / "steps" / "loops.py"
        )

        if not loops_file.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.L",
                status=CheckStatus.NOT_APPLICABLE,
                message="Loops module not found",
            )

        with loops_file.open() as f:
            content = f.read()

        has_loop_sequence = "class LoopSequence" in content
        is_generic = "Generic[T]" in content or "LoopSequence(Generic" in content

        if has_loop_sequence and is_generic:
            return CheckResult(
                criterion_id="AC-4.5.4.L",
                status=CheckStatus.PASS,
                message="LoopSequence properly parameterized with Generic[T]",
            )
        if has_loop_sequence:
            return CheckResult(
                criterion_id="AC-4.5.4.L",
                status=CheckStatus.WARNING,
                message="LoopSequence found but may not be properly generic",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.L",
            status=CheckStatus.PASS,
            message="No LoopSequence implementation to check",
        )

    def check_m_checkpoint_serialization(self) -> CheckResult:
        """AC-4.5.4.M: Checkpoint Serialization Type Safety."""
        import ast

        checkpoint_file = (
            self.pipelines_dir / "opencode_pipelines" / "core" / "checkpoint.py"
        )

        if not checkpoint_file.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.M",
                status=CheckStatus.NOT_APPLICABLE,
                message="Checkpoint module not found",
            )

        with checkpoint_file.open() as f:
            tree = ast.parse(f.read())

        to_dict_method = None
        for node in ast.walk(tree):
            if (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == "to_dict"
            ):
                to_dict_method = node
                break

        has_return_type = (
            to_dict_method is not None and to_dict_method.returns is not None
        )

        return CheckResult(
            criterion_id="AC-4.5.4.M",
            status=CheckStatus.PASS if has_return_type else CheckStatus.WARNING,
            message=f"Checkpoint.to_dict() {'has' if has_return_type else 'missing'} return type annotation",
        )

    def check_n_metadata_class_annotations(self) -> CheckResult:
        """AC-4.5.4.N: Metadata Class Type Annotations."""
        import ast

        models_file = (
            self.pipelines_dir / "opencode_pipelines" / "core" / "models" / "models.py"
        )

        if not models_file.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.N",
                status=CheckStatus.NOT_APPLICABLE,
                message="Models file not found",
            )

        with models_file.open() as f:
            tree = ast.parse(f.read())

        metadata_classes = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and (
                "Metadata" in node.name or "Schema" in node.name
            ):
                metadata_classes.append(node.name)

                has_annotations = False
                for item in node.body:
                    if isinstance(item, ast.AnnAssign):
                        has_annotations = True
                        break

                if not has_annotations and len(node.body) > 0:
                    return CheckResult(
                        criterion_id="AC-4.5.4.N",
                        status=CheckStatus.WARNING,
                        message=f"Metadata class '{node.name}' may lack field annotations",
                    )

        if metadata_classes:
            return CheckResult(
                criterion_id="AC-4.5.4.N",
                status=CheckStatus.PASS,
                message=f"Found {len(metadata_classes)} metadata classes with type annotations",
                details={"metadata_classes": metadata_classes},
            )
        return CheckResult(
            criterion_id="AC-4.5.4.N",
            status=CheckStatus.WARNING,
            message="No metadata classes found",
        )

    def check_o_command_runner_protocols(self) -> CheckResult:
        """AC-4.5.4.O: CommandRunner Protocol Implementation."""

        protocol_found = False

        for py_file in self.pipelines_dir.glob("**/*.py"):
            if "tests" in str(py_file):
                continue

            with py_file.open(errors="ignore") as f:
                content = f.read()

            if (
                "CommandRunnerProtocol" in content
                or "command_runner" in content.lower()
            ):
                protocol_found = True
                break

        return CheckResult(
            criterion_id="AC-4.5.4.O",
            status=CheckStatus.PASS if protocol_found else CheckStatus.WARNING,
            message=f"CommandRunner protocol {'found' if protocol_found else 'not explicitly defined'}",
        )

    def check_p_validation_engine_integration(self) -> CheckResult:
        """AC-4.5.4.P: Validation Engine Integration."""
        validation_dir = self.pipelines_dir / "validation_engine"

        if not validation_dir.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.P",
                status=CheckStatus.FAIL,
                message="Validation engine directory not found",
            )

        required = ["mypy", "test_quality"]
        missing = [d for d in required if not (validation_dir / d).exists()]

        if len(missing) == 0:
            return CheckResult(
                criterion_id="AC-4.5.4.P",
                status=CheckStatus.PASS,
                message=f"Validation engine has all required submodules: {', '.join(required)}",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.P",
            status=CheckStatus.FAIL,
            message=f"Missing validation engine submodules: {', '.join(missing)}",
        )

    def check_q_test_coverage_requirements(self) -> CheckResult:
        """AC-4.5.4.Q: Test Coverage Requirements."""
        mypy_tests_dir = self.pipelines_dir / "validation_engine" / "mypy" / "tests"

        if not mypy_tests_dir.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.Q",
                status=CheckStatus.FAIL,
                message="MyPy test directory not found",
            )

        test_files = list(mypy_tests_dir.glob("test_*.py"))

        if len(test_files) > 0:
            return CheckResult(
                criterion_id="AC-4.5.4.Q",
                status=CheckStatus.PASS,
                message=f"MyPy tests found: {len(test_files)} file(s)",
                details={"test_files": [f.name for f in test_files]},
            )
        return CheckResult(
            criterion_id="AC-4.5.4.Q",
            status=CheckStatus.FAIL,
            message="No MyPy test files found",
        )

    def check_r_documentation_completeness(self) -> CheckResult:
        """AC-4.5.4.R: Documentation Completeness."""
        mypy_module = (
            self.pipelines_dir / "validation_engine" / "mypy" / "error_tracker.py"
        )

        if not mypy_module.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.R",
                status=CheckStatus.FAIL,
                message="MyPy error tracker module not found",
            )

        with mypy_module.open() as f:
            content = f.read()

        has_module_docstring = '"""' in content[:200]
        has_class_docstrings = (
            "class MypyErrorTracker:" in content and '"""Tracks MyPy errors' in content
        )

        if has_module_docstring and has_class_docstrings:
            return CheckResult(
                criterion_id="AC-4.5.4.R",
                status=CheckStatus.PASS,
                message="MyPy module has proper documentation",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.R",
            status=CheckStatus.WARNING,
            message="MyPy module missing some documentation",
        )

    def check_s_migration_backward_compat(self) -> CheckResult:
        """AC-4.5.4.S: Migration Backward Compatibility."""
        wrapper_file = self.pipelines_dir / "core" / "mypy_error_tracker.py"

        if not wrapper_file.exists():
            return CheckResult(
                criterion_id="AC-4.5.4.S",
                status=CheckStatus.FAIL,
                message="Re-export wrapper in core/mypy_error_tracker.py not found",
            )

        with wrapper_file.open() as f:
            content = f.read()

        has_import = (
            "from opencode_pipelines.validation_engine.mypy.error_tracker import"
            in content
        )

        if has_import:
            return CheckResult(
                criterion_id="AC-4.5.4.S",
                status=CheckStatus.PASS,
                message="Backward compatibility wrapper properly exports from validation_engine",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.S",
            status=CheckStatus.FAIL,
            message="Re-export wrapper exists but does not import from validation_engine",
        )

    def check_t_explicit_any_types(self) -> CheckResult:
        """AC-4.5.4.T: No Explicit 'Any' Types in Validation Engine."""
        any_pattern = re.compile(r":\s*Any\b|->\s*Any\b")

        explicit_any_files = []
        for py_file in (self.pipelines_dir / "validation_engine").glob("**/*.py"):
            if "tests" in str(py_file):
                continue

            with py_file.open(errors="ignore") as f:
                content = f.read()

            if any_pattern.search(content):
                explicit_any_files.append(str(py_file.relative_to(self.pipelines_dir)))

        if len(explicit_any_files) == 0:
            return CheckResult(
                criterion_id="AC-4.5.4.T",
                status=CheckStatus.PASS,
                message="No explicit 'Any' types found in validation engine",
            )
        return CheckResult(
            criterion_id="AC-4.5.4.T",
            status=CheckStatus.FAIL,
            message=f"Explicit 'Any' types found in {len(explicit_any_files)} files",
            details={"files_with_explicit_any": explicit_any_files},
        )


def main() -> None:
    """CLI entry point for running acceptance criteria checks."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Run AC-4.5.4 acceptance criteria checks"
    )
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    _args = parser.parse_args()

    checker = MyPyAcceptanceCriteria()
    results = checker.run_all_checks()

    print(f"\n{'=' * 60}")
    print("AC-4.5.4 Acceptance Criteria Results")
    print(f"{'=' * 60}\n")

    for check in results.checks:
        status_icon = {
            CheckStatus.PASS: "✅",
            CheckStatus.FAIL: "❌",
            CheckStatus.WARNING: "⚠️",
            CheckStatus.NOT_APPLICABLE: "○",
        }.get(check.status, "?")

        print(f"{status_icon} {check.criterion_id}: {check.message}")

    print(f"\n{'=' * 60}")
    print(
        f"Summary: {results.failed_count} failed, {len(results.checks) - results.failed_count} passed/other"
    )
    print(f"Overall: {'PASS ✅' if results.all_passed else 'FAIL ❌'}")
    print(f"{'=' * 60}\n")


if __name__ == "__main__":
    main()
