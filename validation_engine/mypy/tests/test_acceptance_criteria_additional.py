#!/usr/bin/env python3
"""Additional tests for MyPy acceptance criteria - covering uncovered branches."""

from pathlib import Path
from unittest.mock import patch

import pytest


class TestMyPyAcceptanceCriteriaBranchCoverage:
    """Unit tests to cover specific branches in acceptance_criteria module."""

    def test_check_c_return_type_coverage_warning(self, tmp_path: Path) -> None:
        """AC-03.C.3: Check C warns when coverage below 95%."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        core_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/core"
        )
        models_dir = core_dir / "models"
        models_dir.mkdir(parents=True)

        # Create file with function without return type annotation
        models_file = models_dir / "models.py"
        models_file.write_text(
            """
class TestClass:
    def method(self):
        pass
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_c_return_type_coverage()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.C"

    def test_check_d_generic_parameterization_warning(self, tmp_path: Path) -> None:
        """AC-03.C.4: Check D warns when unparameterized types found."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        src_dir = (
            test_dir / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines"
        )
        src_dir.mkdir(parents=True)

        # Create file with unparameterized PipelineContext
        test_file = src_dir / "example.py"
        test_file.write_text(
            """
from opencode_pipelines.core.models import PipelineContext

class Example:
    ctx: PipelineContext  # Not parameterized
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_d_generic_parameterization()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.D"
        assert result.status == CheckStatus.WARNING
        assert "unparameterized" in result.message.lower()

    def test_check_e_cleanup_suppressions_fail(self, tmp_path: Path) -> None:
        """AC-03.C.5: Check E fails when suppressions found."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        src_dir = (
            test_dir / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines"
        )
        src_dir.mkdir(parents=True)

        # Create file with type: ignore comment (not metadata related)
        test_file = src_dir / "example.py"
        test_file.write_text(
            """
x: int  # type: ignore for testing
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_e_cleanup_suppressions()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.E"
        assert result.status == CheckStatus.FAIL
        assert "suppression" in result.message.lower()

    def test_check_f_protocol_implementations_warning(self, tmp_path: Path) -> None:
        """AC-03.C.6: Check F warns when no protocol files found."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        src_dir = (
            test_dir / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines"
        )
        src_dir.mkdir(parents=True)

        # Create file without protocol in name
        (src_dir / "regular.py").write_text("x: int")

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_f_protocol_implementations()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.F"
        assert result.status == CheckStatus.WARNING

    def test_check_g_no_any_types_in_core_warning(self, tmp_path: Path) -> None:
        """AC-03.C.13: Check G warns when Any types found outside executor.py."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        core_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/core"
        )
        core_dir.mkdir(parents=True)

        # Create file with Any types (not in executor.py)
        test_file = core_dir / "example.py"
        test_file.write_text(
            """
from typing import Any

def func(x: Any) -> Any:
    return x
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_g_no_any_types_in_core()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.G"
        assert result.status == CheckStatus.WARNING

    def test_check_h_abstract_method_signatures_warning(self, tmp_path: Path) -> None:
        """AC-03.C.14: Check H warns when no abstract methods found."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        steps_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/core/steps"
        )
        steps_dir.mkdir(parents=True)

        # Create base.py without @abstractmethod decorator
        base_file = steps_dir / "base.py"
        base_file.write_text(
            """
class BaseStep:
    def execute(self):
        pass
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_h_abstract_method_signatures()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.H"
        assert result.status == CheckStatus.WARNING

    def test_check_j_step_execute_return_types_warning(self, tmp_path: Path) -> None:
        """AC-03.C.16: Check J warns when step _execute missing return type."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        qa_steps_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/qa/steps"
        )
        qa_steps_dir.mkdir(parents=True)

        # Create step without return type annotation on _execute
        step_file = qa_steps_dir / "example_step.py"
        step_file.write_text(
            """
class ExampleStep:
    def _execute(self):
        pass
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_j_step_execute_return_types()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.J"

    def test_check_k_executor_signature_compliance_warning(
        self, tmp_path: Path
    ) -> None:
        """AC-03.C.17: Check K warns when executor.execute() missing."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        core_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/core"
        )
        core_dir.mkdir(parents=True)

        # Create executor.py without execute method
        executor_file = core_dir / "executor.py"
        executor_file.write_text(
            """
class Executor:
    pass
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_k_executor_signature_compliance()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.K"
        assert result.status == CheckStatus.WARNING

    def test_check_l_loop_sequence_typing_warning(self, tmp_path: Path) -> None:
        """AC-03.C.18: Check L warns when LoopSequence not generic."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        steps_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/core/steps"
        )
        steps_dir.mkdir(parents=True)

        # Create loops.py with LoopSequence but not Generic[T]
        loops_file = steps_dir / "loops.py"
        loops_file.write_text(
            """
class LoopSequence:
    pass
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_l_loop_sequence_typing()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.L"
        assert result.status == CheckStatus.WARNING

    def test_check_m_checkpoint_serialization_warning(self, tmp_path: Path) -> None:
        """AC-03.C.19: Check M warns when checkpoint.to_dict() missing return type."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        core_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/core"
        )
        core_dir.mkdir(parents=True)

        # Create checkpoint.py without return type on to_dict()
        checkpoint_file = core_dir / "checkpoint.py"
        checkpoint_file.write_text(
            """
class Checkpoint:
    def to_dict(self):
        return {}
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_m_checkpoint_serialization()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.M"
        assert result.status == CheckStatus.WARNING

    def test_check_n_metadata_class_annotations_warning(self, tmp_path: Path) -> None:
        """AC-03.C.20: Check N warns when metadata class lacks annotations."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        models_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/core/models"
        )
        models_dir.mkdir(parents=True)

        # Create models.py with metadata class without field annotations
        models_file = models_dir / "models.py"
        models_file.write_text(
            """
class TestMetadata:
    field1 = None
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_n_metadata_class_annotations()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.N"

    def test_check_o_command_runner_protocols_warning(self, tmp_path: Path) -> None:
        """AC-03.C.7: Check O warns when no CommandRunner protocol found."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        src_dir = (
            test_dir / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines"
        )
        src_dir.mkdir(parents=True)

        # Create file without CommandRunnerProtocol
        (src_dir / "no_protocol.py").write_text("x: int")

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_o_command_runner_protocols()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.O"
        assert result.status == CheckStatus.WARNING

    def test_check_p_validation_engine_integration_fail(self, tmp_path: Path) -> None:
        """AC-03.C.8: Check P fails when validation engine missing submodules."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        src_dir = (
            test_dir / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines"
        )
        src_dir.mkdir(parents=True)

        # Create validation_engine without mypy or test_quality subdirs
        (src_dir / "validation_engine").mkdir()

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_p_validation_engine_integration()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.P"
        assert result.status == CheckStatus.FAIL

    def test_check_q_test_coverage_requirements_fail(self, tmp_path: Path) -> None:
        """AC-03.C.9: Check Q fails when no MyPy tests found."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        mypy_tests_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/validation_engine/mypy/tests"
        )
        mypy_tests_dir.mkdir(parents=True)

        # Create directory but no test_*.py files
        (mypy_tests_dir / "not_a_test.py").write_text("x: int")

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_q_test_coverage_requirements()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.Q"
        assert result.status == CheckStatus.FAIL

    def test_check_r_documentation_completeness_warning(self, tmp_path: Path) -> None:
        """AC-03.C.10: Check R warns when module documentation incomplete."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        mypy_module = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/validation_engine/mypy/error_tracker.py"
        )
        mypy_module.parent.mkdir(parents=True)
        # Create file without proper docstring
        mypy_module.write_text(
            """class MypyErrorTracker:
    pass
"""
        )

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_r_documentation_completeness()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.R"

    def test_check_s_migration_backward_compat_fail(self, tmp_path: Path) -> None:
        """AC-03.C.11: Check S fails when re-export wrapper missing."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        test_dir = tmp_path / "test_project"
        core_dir = (
            test_dir
            / ".opencode/pipelines/src/opencode_pipelines/opencode_pipelines/core"
        )
        core_dir.mkdir(parents=True)

        # Create wrapper file without proper import
        wrapper_file = core_dir / "mypy_error_tracker.py"
        wrapper_file.write_text("# Empty file\n")

        checker = MyPyAcceptanceCriteria(project_root=str(test_dir))
        result = checker.check_s_migration_backward_compat()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.S"
        assert result.status == CheckStatus.FAIL


class TestCheckStatus:
    """Unit tests for CheckStatus enum."""

    def test_check_status_values(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckStatus,
        )

        assert CheckStatus.PASS.value == "pass"
        assert CheckStatus.FAIL.value == "fail"
        assert CheckStatus.WARNING.value == "warning"
        assert CheckStatus.NOT_APPLICABLE.value == "not_applicable"


class TestCheckResult:
    """Unit tests for CheckResult dataclass."""

    def test_check_result_creation(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            CheckStatus,
        )

        result = CheckResult(
            criterion_id="AC-4.5.4.A",
            status=CheckStatus.PASS,
            message="All checks passed",
            details={"key": "value"},
        )

        assert result.criterion_id == "AC-4.5.4.A"
        assert result.status == CheckStatus.PASS
        assert result.message == "All checks passed"
        assert result.details["key"] == "value"


class TestAcceptanceCriteriaResults:
    """Unit tests for AcceptanceCriteriaResults container."""

    def test_add_check(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            AcceptanceCriteriaResults,
            CheckResult,
            CheckStatus,
        )

        results = AcceptanceCriteriaResults()
        result = CheckResult(
            criterion_id="AC-4.5.4.A",
            status=CheckStatus.PASS,
            message="Test",
        )
        results.add(result)

        assert len(results.checks) == 1
        assert results.checks[0].criterion_id == "AC-4.5.4.A"

    def test_all_passed(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            AcceptanceCriteriaResults,
            CheckResult,
            CheckStatus,
        )

        results = AcceptanceCriteriaResults()
        result1 = CheckResult(
            criterion_id="AC-4.5.4.A",
            status=CheckStatus.PASS,
            message="Test 1",
        )
        result2 = CheckResult(
            criterion_id="AC-4.5.4.B",
            status=CheckStatus.PASS,
            message="Test 2",
        )
        results.add(result1)
        results.add(result2)

        assert results.all_passed is True

    def test_all_passed_with_fail(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            AcceptanceCriteriaResults,
            CheckResult,
            CheckStatus,
        )

        results = AcceptanceCriteriaResults()
        result1 = CheckResult(
            criterion_id="AC-4.5.4.A",
            status=CheckStatus.PASS,
            message="Test 1",
        )
        result2 = CheckResult(
            criterion_id="AC-4.5.4.B",
            status=CheckStatus.FAIL,
            message="Test 2",
        )
        results.add(result1)
        results.add(result2)

        assert results.all_passed is False

    def test_failed_count(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            AcceptanceCriteriaResults,
            CheckResult,
            CheckStatus,
        )

        results = AcceptanceCriteriaResults()
        result1 = CheckResult(
            criterion_id="AC-4.5.4.A",
            status=CheckStatus.PASS,
            message="Test 1",
        )
        result2 = CheckResult(
            criterion_id="AC-4.5.4.B",
            status=CheckStatus.FAIL,
            message="Test 2",
        )
        result3 = CheckResult(
            criterion_id="AC-4.5.4.C",
            status=CheckStatus.FAIL,
            message="Test 3",
        )
        results.add(result1)
        results.add(result2)
        results.add(result3)

        assert results.failed_count == 2


class TestMyPyAcceptanceCriteriaInit:
    """Unit tests for MyPyAcceptanceCriteria initialization."""

    def test_init_default_path(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        assert checker.project_root is not None

    def test_init_custom_path(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria(project_root=str(tmp_path))
        assert str(checker.project_root) == str(tmp_path)


class TestRunAllChecks:
    """Unit tests for run_all_checks method."""

    def test_run_all_checks(self, tmp_path: Path) -> None:
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            AcceptanceCriteriaResults,
            CheckResult,
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()

        with patch.object(
            checker,
            "check_a_zero_errors",
            return_value=CheckResult(
                criterion_id="AC-4.5.4.A",
                status=CheckStatus.PASS,
                message="Test",
            ),
        ):
            results = checker.run_all_checks()

        assert isinstance(results, AcceptanceCriteriaResults)
        assert len(results.checks) == 20


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
