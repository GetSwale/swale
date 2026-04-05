#!/usr/bin/env python3
"""Tests for MyPy acceptance criteria checks."""

from pathlib import Path
from unittest.mock import patch

import pytest


class TestMyPyAcceptanceCriteria:
    """Unit tests for acceptance_criteria module."""

    def test_check_a_zero_errors(self, tmp_path: Path) -> None:
        """AC-03.C.1: Check A returns result when MyPy errors exist."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_a_zero_errors()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.A"

    def test_check_b_strict_mode(self, tmp_path: Path) -> None:
        """AC-03.C.2: Check B validates strict mode compliance."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_b_strict_mode_compliance()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.B"

    def test_check_c_return_type_coverage(self, tmp_path: Path) -> None:
        """AC-03.C.3: Check C validates return type coverage."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_c_return_type_coverage()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.C"

    def test_check_d_generic_parameterization(self, tmp_path: Path) -> None:
        """AC-03.C.4: Check D validates generic parameterization."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_d_generic_parameterization()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.D"

    def test_check_e_cleanup_suppressions(self, tmp_path: Path) -> None:
        """AC-03.C.5: Check E validates suppression cleanup."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_e_cleanup_suppressions()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.E"

    def test_check_f_protocol_implementations(self, tmp_path: Path) -> None:
        """AC-03.C.6: Check F validates protocol implementations."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_f_protocol_implementations()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.F"

    def test_check_o_command_runner_protocols(self, tmp_path: Path) -> None:
        """AC-03.C.7: Check O validates CommandRunner protocol."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_o_command_runner_protocols()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.O"

    def test_check_p_validation_engine_integration(self, tmp_path: Path) -> None:
        """AC-03.C.8: Check P validates validation engine structure."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_p_validation_engine_integration()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.P"

    def test_check_q_test_coverage_requirements(self, tmp_path: Path) -> None:
        """AC-03.C.9: Check Q validates test files exist."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_q_test_coverage_requirements()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.Q"

    def test_check_r_documentation_completeness(self, tmp_path: Path) -> None:
        """AC-03.C.10: Check R validates module documentation."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_r_documentation_completeness()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.R"

    def test_check_s_migration_backward_compat(self, tmp_path: Path) -> None:
        """AC-03.C.11: Check S validates re-export wrapper exists."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_s_migration_backward_compat()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.S"

    def test_check_t_ci_cd_pipeline_passing(self, tmp_path: Path) -> None:
        """AC-03.C.12: Check T validates mypy passes on mypy module."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckResult,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        result = checker.check_t_ci_cd_pipeline_passing()

        assert isinstance(result, CheckResult)
        assert result.criterion_id == "AC-4.5.4.T"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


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
