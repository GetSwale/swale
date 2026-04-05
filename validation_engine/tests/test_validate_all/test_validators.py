"""Unit tests for validator wrapper classes."""

from pathlib import Path
from unittest.mock import MagicMock, Mock, patch


class TestRaceSafetyValidator:
    """Tests for RaceSafetyValidator class."""

    @patch("opencode_pipelines.validation_engine.race_safety.RaceConditionDetector")
    def test_run_returns_validation_result(self, mock_detector_class) -> None:
        """AC-02.A: Should return ValidationResult with correct structure."""
        from opencode_pipelines.validation_engine.validate_all import (
            RaceSafetyValidator,
            ValidationResult,
        )

        mock_instance = MagicMock()
        mock_pattern = MagicMock()
        mock_pattern.file_path = "/workspace/src/test.py"
        mock_pattern.line_number = 42

        mock_instance.scan_directory.return_value = MagicMock(
            patterns=[mock_pattern], total_patterns_found=1
        )
        mock_detector_class.return_value = mock_instance

        validator = RaceSafetyValidator(Path("/workspace"))
        result = validator.run()

        assert isinstance(result, ValidationResult)
        assert result.validator_name == "race_safety"
        assert result.passed is False
        assert result.total_issues == 1
        assert len(result.issues) == 1

    @patch("opencode_pipelines.validation_engine.race_safety.RaceConditionDetector")
    def test_run_returns_passed_when_no_patterns(self, mock_detector_class) -> None:
        """AC-02.A: Should return passed=True when no LBYL patterns detected."""
        from opencode_pipelines.validation_engine.validate_all import (
            RaceSafetyValidator,
            ValidationResult,
        )

        mock_instance = MagicMock()
        mock_instance.scan_directory.return_value = MagicMock(
            patterns=[], total_patterns_found=0
        )
        mock_detector_class.return_value = mock_instance

        validator = RaceSafetyValidator(Path("/workspace"))
        result = validator.run()

        assert isinstance(result, ValidationResult)
        assert result.passed is True
        assert result.total_issues == 0
        assert len(result.issues) == 0

    @patch("opencode_pipelines.validation_engine.race_safety.RaceConditionDetector")
    def test_run_maps_patterns_to_violation_info(self, mock_detector_class) -> None:
        """AC-02.A: Should map detected patterns to ViolationInfo with HIGH severity."""
        from opencode_pipelines.validation_engine.validate_all import (
            RaceSafetyValidator,
            Severity,
            ViolationInfo,
        )

        mock_instance = MagicMock()
        mock_pattern = MagicMock()
        mock_pattern.file_path = "/workspace/src/example.py"
        mock_pattern.line_number = 123

        mock_instance.scan_directory.return_value = MagicMock(
            patterns=[mock_pattern], total_patterns_found=1
        )
        mock_detector_class.return_value = mock_instance

        validator = RaceSafetyValidator(Path("/workspace"))
        result = validator.run()

        assert len(result.issues) == 1
        violation = result.issues[0]
        assert isinstance(violation, ViolationInfo)
        assert violation.severity == Severity.HIGH
        assert violation.violation_type == "LBYL_PATTERN"
        assert "Look-Before-You-Leap pattern detected" in violation.message
        assert "example.py" in str(violation.file_path)
        assert violation.line_number == 123


class TestTestIsolationValidator:
    """Tests for TestIsolationValidator class."""

    @patch(
        "opencode_pipelines.validation_engine.test_isolation.FixtureIsolationValidatorCLI"
    )
    def test_run_returns_validation_result(self, mock_validator_class) -> None:
        """AC-02.B: Should return ValidationResult with correct structure."""
        from opencode_pipelines.validation_engine.validate_all import (
            TestIsolationValidator,
            ValidationResult,
        )

        mock_instance = MagicMock()
        mock_violation = MagicMock()
        mock_violation.fixture_name = "db_setup"
        mock_violation.description = "Shared state detected"
        mock_violation.file_path = "/workspace/src/test_example.py"
        mock_violation.line_number = 56

        mock_instance.validate_directory.return_value = MagicMock(
            violations=[mock_violation], total_violations_found=1
        )
        mock_validator_class.return_value = mock_instance

        validator = TestIsolationValidator(Path("/workspace"))
        result = validator.run()

        assert isinstance(result, ValidationResult)
        assert result.validator_name == "test_isolation"
        assert result.passed is False
        assert result.total_issues == 1
        assert len(result.issues) == 1

    @patch(
        "opencode_pipelines.validation_engine.test_isolation.FixtureIsolationValidatorCLI"
    )
    def test_run_returns_passed_when_no_violations(self, mock_validator_class) -> None:
        """AC-02.B: Should return passed=True when no fixture violations found."""
        from opencode_pipelines.validation_engine.validate_all import (
            TestIsolationValidator,
            ValidationResult,
        )

        mock_instance = MagicMock()
        mock_instance.validate_directory.return_value = MagicMock(
            violations=[], total_violations_found=0
        )
        mock_validator_class.return_value = mock_instance

        validator = TestIsolationValidator(Path("/workspace"))
        result = validator.run()

        assert isinstance(result, ValidationResult)
        assert result.passed is True
        assert result.total_issues == 0
        assert len(result.issues) == 0

    @patch(
        "opencode_pipelines.validation_engine.test_isolation.FixtureIsolationValidatorCLI"
    )
    def test_run_maps_violations_to_violation_info(self, mock_validator_class) -> None:
        """AC-02.B: Should map violations to ViolationInfo with fixture details."""
        from opencode_pipelines.validation_engine.validate_all import (
            Severity,
            TestIsolationValidator,
            ViolationInfo,
        )

        mock_instance = MagicMock()
        mock_violation = MagicMock()
        mock_violation.fixture_name = "api_client"
        mock_violation.description = "Global mutable state shared between tests"
        mock_violation.file_path = "/workspace/src/test_api.py"
        mock_violation.line_number = 89

        mock_instance.validate_directory.return_value = MagicMock(
            violations=[mock_violation], total_violations_found=1
        )
        mock_validator_class.return_value = mock_instance

        validator = TestIsolationValidator(Path("/workspace"))
        result = validator.run()

        assert len(result.issues) == 1
        violation = result.issues[0]
        assert isinstance(violation, ViolationInfo)
        assert violation.severity == Severity.HIGH
        assert violation.violation_type == "fixture_isolation"
        assert "Global mutable state shared between tests" in violation.message
        assert "(fixture: api_client)" in violation.message


class TestMypyAcceptanceValidator:
    """Tests for MypyAcceptanceValidator class."""

    @patch(
        "opencode_pipelines.validation_engine.mypy.acceptance_criteria.MyPyAcceptanceCriteria"
    )
    def test_run_returns_validation_result(self, mock_checker_class) -> None:
        """AC-02.C: Should return ValidationResult with correct structure."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckStatus,
        )
        from opencode_pipelines.validation_engine.validate_all import (
            MypyAcceptanceValidator,
            ValidationResult,
        )

        mock_instance = MagicMock()
        mock_check_result = MagicMock()
        mock_check_result.criterion_id = "4.5.A"
        mock_check_result.status = CheckStatus.PASS
        mock_check_result.message = "All type annotations present"

        mock_failed_check = MagicMock()
        mock_failed_check.criterion_id = "4.5.B"
        mock_failed_check.status = CheckStatus.FAIL
        mock_failed_check.message = "Missing return type annotation"

        mock_instance.run_all_checks.return_value = MagicMock(
            checks=[mock_check_result, mock_failed_check], all_passed=False
        )
        mock_checker_class.return_value = mock_instance

        validator = MypyAcceptanceValidator(Path("/workspace"))
        result = validator.run()

        assert isinstance(result, ValidationResult)
        assert result.validator_name == "mypy_acceptance_criteria"
        assert result.passed is False
        assert result.total_issues == 1
        assert len(result.issues) == 1

    @patch(
        "opencode_pipelines.validation_engine.mypy.acceptance_criteria.MyPyAcceptanceCriteria"
    )
    def test_run_returns_passed_when_all_checks_pass(self, mock_checker_class) -> None:
        """AC-02.C: Should return passed=True when all acceptance criteria pass."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckStatus,
        )
        from opencode_pipelines.validation_engine.validate_all import (
            MypyAcceptanceValidator,
            ValidationResult,
        )

        mock_instance = MagicMock()
        mock_check_result = MagicMock()
        mock_check_result.criterion_id = "4.5.A"
        mock_check_result.status = CheckStatus.PASS
        mock_check_result.message = "Check passed"

        mock_instance.run_all_checks.return_value = MagicMock(
            checks=[mock_check_result], all_passed=True
        )
        mock_checker_class.return_value = mock_instance

        validator = MypyAcceptanceValidator(Path("/workspace"))
        result = validator.run()

        assert isinstance(result, ValidationResult)
        assert result.passed is True
        assert result.total_issues == 0
        assert len(result.issues) == 0

    @patch(
        "opencode_pipelines.validation_engine.mypy.acceptance_criteria.MyPyAcceptanceCriteria"
    )
    def test_run_filters_failed_checks_only(self, mock_checker_class) -> None:
        """AC-02.C: Should only create ViolationInfo for failed checks."""
        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckStatus,
        )
        from opencode_pipelines.validation_engine.validate_all import (
            MypyAcceptanceValidator,
            Severity,
            ViolationInfo,
        )

        mock_instance = MagicMock()
        passed_check = MagicMock()
        passed_check.criterion_id = "4.5.A"
        passed_check.status = CheckStatus.PASS
        passed_check.message = "All type stubs present"

        failed_check = MagicMock()
        failed_check.criterion_id = "4.5.C"
        failed_check.status = CheckStatus.FAIL
        failed_check.message = "Missing type hints in function signature"

        another_passed_check = MagicMock()
        another_passed_check.criterion_id = "4.5.D"
        another_passed_check.status = CheckStatus.PASS
        another_passed_check.message = "No implicit any detected"

        mock_instance.run_all_checks.return_value = MagicMock(
            checks=[passed_check, failed_check, another_passed_check], all_passed=False
        )
        mock_checker_class.return_value = mock_instance

        validator = MypyAcceptanceValidator(Path("/workspace"))
        result = validator.run()

        assert len(result.issues) == 1
        violation = result.issues[0]
        assert isinstance(violation, ViolationInfo)
        assert violation.severity == Severity.HIGH
        assert violation.violation_type == "AC-4.5.C"
        assert "Missing type hints in function signature" in violation.message


class TestTestQualityValidator:
    """AC-03.A,B,C: TestQualityValidator Implementation"""

    @patch(
        "opencode_pipelines.validation_engine.test_quality.lazy_tests.detect_in_directory"
    )
    def test_run_returns_detection_result(self, mock_detect) -> None:
        """Should return DetectionResult with correct structure."""
        from opencode_pipelines.validation_engine.validate_all import (
            DetectionResult,
            TestQualityValidator,
        )

        lazy_issue = Mock()
        lazy_issue.message = "/test/file.py:some message"
        lazy_issue.pattern = "LAZY_IMPORT"

        mock_detect.return_value = Mock(issues=[lazy_issue], files_scanned=5)

        validator = TestQualityValidator(Path("/workspace"))
        result = validator.run()

        assert isinstance(result, DetectionResult), "Should return DetectionResult"
        assert len(result.issues) == 1, "Should have one issue"
        assert result.passed is False
        assert result.total_issues == 1

    @patch(
        "opencode_pipelines.validation_engine.test_quality.lazy_tests.detect_in_directory"
    )
    def test_run_no_lazy_patterns(self, mock_detect) -> None:
        """Should return passed=True when no lazy patterns found."""
        from opencode_pipelines.validation_engine.validate_all import (
            TestQualityValidator,
        )

        mock_detect.return_value = Mock(issues=[], files_scanned=10)

        validator = TestQualityValidator(Path("/workspace"))
        result = validator.run()

        assert result.passed is True
        assert result.total_issues == 0
        assert len(result.issues) == 0

    @patch(
        "opencode_pipelines.validation_engine.test_quality.imports.validate_test_file"
    )
    def test_validate_imports_valid_file(self, mock_validate) -> None:
        """Should return (True, None) for valid test file."""
        from opencode_pipelines.validation_engine.validate_all import (
            TestQualityValidator,
        )

        mock_validate.return_value = (True, None)

        validator = TestQualityValidator(Path("/workspace"))
        result = validator.validate_imports(Path("/test/valid_test.py"))

        assert isinstance(result, tuple), "Should return tuple"
        assert len(result) == 2, "Tuple should have 2 elements"
        assert result[0] is True
        assert result[1] is None

    @patch(
        "opencode_pipelines.validation_engine.test_quality.imports.validate_test_file"
    )
    def test_validate_imports_invalid_file(self, mock_validate) -> None:
        """Should return (False, error_message) for invalid file."""
        from opencode_pipelines.validation_engine.validate_all import (
            TestQualityValidator,
        )

        mock_validate.return_value = (False, "Missing pytest import")

        validator = TestQualityValidator(Path("/workspace"))
        result = validator.validate_imports(Path("/test/invalid_test.py"))

        assert isinstance(result, tuple), "Should return tuple"
        assert len(result) == 2, "Tuple should have 2 elements"
        assert result[0] is False
        assert result[1] == "Missing pytest import"


class TestAuditOrchestrator:
    """AC-04.A,B,C,D: AuditOrchestrator Implementation"""

    def test_get_modules_to_audit_excludes_deny_list(self) -> None:
        """AC-04.B: Should exclude deny-listed modules from audit."""
        from opencode_pipelines.validation_engine.validate_all import (
            AuditOrchestrator,
            ExitPolicy,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("/workspace"),
            exit_policy=ExitPolicy.STRICT,
            module_deny_list={Path("src/opencode_pipelines/standards_enforcer")},
        )
        orchestrator = AuditOrchestrator(Path("/workspace"), config)

        modules = orchestrator.get_modules_to_audit()

        assert Path("src/opencode_pipelines/standards_enforcer") not in modules

    def test_get_modules_to_audit_includes_all_when_no_deny_list(self) -> None:
        """AC-04.B: Should include all modules when no deny-list."""
        from opencode_pipelines.validation_engine.validate_all import (
            AuditOrchestrator,
            ExitPolicy,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("/workspace"),
            exit_policy=ExitPolicy.STRICT,
            module_deny_list=set(),  # Empty deny-list
        )
        orchestrator = AuditOrchestrator(Path("/workspace"), config)

        modules = orchestrator.get_modules_to_audit()

        assert isinstance(modules, list), "Should return list of paths"

    @patch("opencode_pipelines.validation_engine.validate_all.ComplianceAuditor")
    def test_audit_module_maps_severity(self, mock_auditor_class: Mock) -> None:
        """AC-04.C: Should map audit severity strings to Severity enum."""
        from opencode_pipelines.validation_engine.validate_all import (
            AuditOrchestrator,
            ExitPolicy,
            Severity,
            SuiteConfig,
        )

        mock_violation = Mock()
        mock_violation.severity = "HIGH"
        mock_violation.violation_type = "TYPE_CHECK"
        mock_violation.message = "Type check failed"
        mock_violation.file_path = Path("/test/file.py")
        mock_violation.line_number = 42

        mock_auditor_instance = Mock()
        mock_auditor_instance.audit.return_value = [mock_violation]
        mock_auditor_class.return_value = mock_auditor_instance

        config = SuiteConfig(
            project_root=Path("/workspace"),
            exit_policy=ExitPolicy.STRICT,
            module_deny_list=set(),
        )
        orchestrator = AuditOrchestrator(Path("/workspace"), config)

        result = orchestrator.audit_module(Path("src/opencode_pipelines/qa"))

        assert isinstance(result, list), "Should return list of ViolationInfo"
        assert len(result) == 1
        assert result[0].severity == Severity.HIGH

    @patch(
        "opencode_pipelines.validation_engine.validate_all.AuditOrchestrator.get_modules_to_audit"
    )
    def test_run_all_audits_skips_when_skip_audit(self, mock_get_modules: Mock) -> None:
        """AC-04.C: Should return empty dict when skip_audit is True."""
        from opencode_pipelines.validation_engine.validate_all import (
            AuditOrchestrator,
            ExitPolicy,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("/workspace"),
            exit_policy=ExitPolicy.STRICT,
            skip_audit=True,  # Skip audit flag set
        )
        orchestrator = AuditOrchestrator(Path("/workspace"), config)

        result = orchestrator.run_all_audits()

        assert result == {}, "Should return empty dict when skip_audit is True"

    @patch(
        "opencode_pipelines.validation_engine.validate_all.AuditOrchestrator.get_modules_to_audit"
    )
    @patch(
        "opencode_pipelines.validation_engine.validate_all.AuditOrchestrator.audit_module"
    )
    def test_run_all_audits_aggregates_results(
        self, mock_audit_module: Mock, mock_get_modules: Mock
    ) -> None:
        """AC-04.C: Should aggregate audit results into dict."""
        from opencode_pipelines.validation_engine.validate_all import (
            AuditOrchestrator,
            ExitPolicy,
            Severity,
            SuiteConfig,
            ViolationInfo,
        )

        mock_get_modules.return_value = [
            Path("src/opencode_pipelines/qa"),
            Path("src/opencode_pipelines/blueprint_implementer"),
        ]

        mock_violation = ViolationInfo(
            severity=Severity.MEDIUM,
            violation_type="TEST_COVERAGE",
            message="Low coverage detected",
        )
        mock_audit_module.side_effect = [[mock_violation], []]

        config = SuiteConfig(
            project_root=Path("/workspace"),
            exit_policy=ExitPolicy.STRICT,
            skip_audit=False,
        )
        orchestrator = AuditOrchestrator(Path("/workspace"), config)

        result = orchestrator.run_all_audits()

        assert isinstance(result, dict), "Should return dict"
        assert len(result) == 2, "Should have entries for both modules"
        assert str(Path("src/opencode_pipelines/qa")) in result
        assert str(Path("src/opencode_pipelines/blueprint_implementer")) in result
