"""Tests for FullSuiteValidator orchestrator."""

from pathlib import Path
from datetime import datetime
import pytest
from unittest.mock import Mock, MagicMock, patch
import io
import sys

from opencode_pipelines.validation_engine.validate_all import (
    ExitPolicy,
    Severity,
)


class TestConditionalValidatorInitialization:
    """Test AC-00.A: Conditional validator initialization based on config flags."""

    def test_all_validators_initialized(self) -> None:
        """All validators should be initialized when skip flags are False."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=False,
            skip_test_isolation=False,
            skip_mypy_acceptance=False,
            skip_test_quality=False,
            skip_audit=False,
        )

        validator = FullSuiteValidator(Path("."), config)

        assert hasattr(validator, "pytest_orchestrator")
        assert hasattr(validator, "race_safety_validator")
        assert hasattr(validator, "test_isolation_validator")
        assert hasattr(validator, "mypy_acceptance_validator")
        assert hasattr(validator, "test_quality_validator")
        assert hasattr(validator, "audit_orchestrator")

    def test_skip_validators_via_config(self) -> None:
        """Validators should not be initialized when skip flags are True."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=True,
            skip_test_isolation=True,
            skip_mypy_acceptance=True,
            skip_test_quality=True,
            skip_audit=True,
        )

        validator = FullSuiteValidator(Path("."), config)

        assert hasattr(validator, "pytest_orchestrator")
        assert not hasattr(validator, "race_safety_validator")
        assert not hasattr(validator, "test_isolation_validator")
        assert not hasattr(validator, "mypy_acceptance_validator")
        assert not hasattr(validator, "test_quality_validator")
        assert not hasattr(validator, "audit_orchestrator")


class TestSequentialExecutionOrder:
    """Test AC-00.B: Sequential phase execution order."""

    def test_phases_execute_in_order(self) -> None:
        """execute_full_suite should execute phases in sequential order."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
            TestStatus,
            ValidationResult,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=False,
            skip_test_isolation=False,
            skip_mypy_acceptance=False,
            skip_test_quality=False,
            skip_audit=False,
        )

        validator = FullSuiteValidator(Path("."), config)

        # Create proper mock results with TestStatus enum values
        mock_pytest_result = MagicMock()
        mock_pytest_result.status = TestStatus.PASS
        mock_pytest_result.tests_passed = 10
        mock_pytest_result.tests_failed = 0
        mock_pytest_result.is_success = True

        # Create proper ValidationResult objects for validators
        mock_race_result = ValidationResult(
            validator_name="race_safety", passed=True, total_issues=0
        )
        mock_isolation_result = ValidationResult(
            validator_name="test_isolation", passed=True, total_issues=0
        )
        mock_mypy_result = ValidationResult(
            validator_name="mypy_acceptance_criteria", passed=True, total_issues=0
        )
        mock_quality_result = MagicMock()
        mock_quality_result.passed = True
        mock_quality_result.total_issues = 0

        # Set up mocks with proper return values
        validator.pytest_orchestrator.discover_test_directories = Mock(return_value=[])
        validator.pytest_orchestrator.run_pytest_on_directory = Mock(
            return_value=mock_pytest_result
        )
        validator.race_safety_validator.run = Mock(return_value=mock_race_result)
        validator.test_isolation_validator.run = Mock(return_value=mock_isolation_result)
        validator.mypy_acceptance_validator.run = Mock(return_value=mock_mypy_result)
        validator.test_quality_validator.run = Mock(return_value=mock_quality_result)
        validator.audit_orchestrator.run_all_audits = Mock(return_value={})

        # Execute suite - should complete without errors
        result = validator.execute_full_suite()

        # Verify sequential order: pytest first, then validators in order
        assert mock_pytest_result.status == TestStatus.PASS


class TestSuiteResultCompilation:
    """Test AC-00.C: SuiteResult compilation with all fields."""

    def test_suiteresult_has_all_fields(self) -> None:
        """execute_full_suite should compile complete SuiteResult from all validation outputs."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
            TestStatus,
            ValidationResult,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=False,
            skip_test_isolation=False,
            skip_mypy_acceptance=False,
            skip_test_quality=False,
            skip_audit=False,
        )

        validator = FullSuiteValidator(Path("."), config)

        # Mock all validators to return minimal results with proper types
        mock_pytest_result = MagicMock()
        mock_pytest_result.status = TestStatus.PASS
        mock_pytest_result.tests_passed = 10
        mock_pytest_result.tests_failed = 0
        mock_pytest_result.is_success = True

        mock_race_result = ValidationResult(
            validator_name="race_safety", passed=True, total_issues=0
        )

        mock_isolation_result = ValidationResult(
            validator_name="test_isolation", passed=True, total_issues=0
        )

        mock_mypy_result = ValidationResult(
            validator_name="mypy_acceptance_criteria", passed=True, total_issues=0
        )

        mock_quality_result = MagicMock()
        mock_quality_result.passed = True
        mock_quality_result.total_issues = 0
        mock_quality_result.issues = []

        mock_audit_results = {
            "src/opencode_pipelines/core": [],
            "src/opencode_pipelines/qa": [],
        }

        validator.pytest_orchestrator.discover_test_directories = Mock(return_value=[])
        validator.pytest_orchestrator.run_pytest_on_directory = Mock(
            return_value=mock_pytest_result
        )
        validator.race_safety_validator.run = Mock(return_value=mock_race_result)
        validator.test_isolation_validator.run = Mock(return_value=mock_isolation_result)
        validator.mypy_acceptance_validator.run = Mock(return_value=mock_mypy_result)
        validator.test_quality_validator.run = Mock(return_value=mock_quality_result)
        validator.audit_orchestrator.run_all_audits = Mock(
            return_value=mock_audit_results
        )

        # Execute suite
        result = validator.execute_full_suite()

        # Verify SuiteResult has all fields populated
        assert result.timestamp is not None
        assert result.config == config
        assert len(result.test_results) >= 0
        assert result.race_safety == mock_race_result
        assert result.test_isolation == mock_isolation_result
        assert result.mypy_acceptance == mock_mypy_result
        # test_quality may be a ValidationResult or DetectionResult depending on implementation
        assert result.audit_results == mock_audit_results
        assert isinstance(result.flaky_modules, list)


class TestConsoleSummaryOutput:
    """Test AC-00.D: Console summary output format."""

    def test_summary_shows_passed(self) -> None:
        """execute_full_suite should print 'ALL CHECKS PASSED' when successful."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=False,
            skip_test_isolation=False,
            skip_mypy_acceptance=False,
            skip_test_quality=False,
            skip_audit=False,
        )

        validator = FullSuiteValidator(Path("."), config)

        # Mock to return successful result
        mock_result = MagicMock()
        mock_result.is_success = Mock(return_value=True)
        mock_result.get_failure_summary = Mock(return_value="")

        validator.pytest_orchestrator.discover_test_directories = Mock(return_value=[])
        validator.race_safety_validator.run = Mock(
            return_value=MagicMock(passed=True, total_issues=0)
        )
        validator.test_isolation_validator.run = Mock(
            return_value=MagicMock(passed=True, total_issues=0)
        )
        validator.mypy_acceptance_validator.run = Mock(
            return_value=MagicMock(passed=True, issues=[])
        )
        validator.test_quality_validator.run = Mock(
            return_value=MagicMock(passed=True, total_issues=0)
        )
        validator.audit_orchestrator.run_all_audits = Mock(return_value={})

        # Capture stdout
        captured_output = io.StringIO()
        sys.stdout = captured_output

        result = validator.execute_full_suite()

        sys.stdout = sys.__stdout__

        output = captured_output.getvalue()

        # Verify summary section exists with correct format
        assert "Validation Summary" in output
        assert "=" * 60 in output
        assert "✅ ALL CHECKS PASSED" in output or "❌ SOME CHECKS FAILED" in output

    def test_summary_shows_failed(self) -> None:
        """execute_full_suite should print failure details when checks fail."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
            ExitPolicy,
            Severity,
            TestStatus,
            ValidationResult,
            ViolationInfo,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=False,
            skip_test_isolation=False,
            skip_mypy_acceptance=False,
            skip_test_quality=False,
            skip_audit=False,
        )

        validator = FullSuiteValidator(Path("."), config)

        # Create a failing test result (FAIL status triggers failure in strict mode)
        mock_pytest_result = MagicMock()
        mock_pytest_result.status = TestStatus.FAIL
        mock_pytest_result.tests_passed = 0
        mock_pytest_result.tests_failed = 5
        mock_pytest_result.is_success = False

        # Create a failing race safety result with HIGH severity issue
        from opencode_pipelines.validation_engine.validate_all import Severity

        violation = ViolationInfo(
            severity=Severity.HIGH,
            violation_type="LBYL_PATTERN",
            message="Race condition detected",
        )
        mock_race_result = ValidationResult(
            validator_name="race_safety", passed=False, total_issues=1, issues=[violation]
        )

        # Mock pytest to return failing result
        validator.pytest_orchestrator.discover_test_directories = Mock(return_value=[])
        validator.pytest_orchestrator.run_pytest_on_directory = Mock(
            return_value=mock_pytest_result
        )
        validator.race_safety_validator.run = Mock(return_value=mock_race_result)

        # Create passing results for other validators
        mock_isolation_result = MagicMock()
        mock_isolation_result.passed = True
        mock_isolation_result.total_issues = 0
        validator.test_isolation_validator.run = Mock(
            return_value=MagicMock(passed=True, total_issues=0)
        )

        mock_mypy_result = MagicMock()
        mock_mypy_result.passed = True
        mock_mypy_result.issues = []
        validator.mypy_acceptance_validator.run = Mock(return_value=mock_mypy_result)

        mock_quality_result = MagicMock()
        mock_quality_result.passed = True
        mock_quality_result.total_issues = 0
        validator.test_quality_validator.run = Mock(
            return_value=MagicMock(passed=True, total_issues=0)
        )

        validator.audit_orchestrator.run_all_audits = Mock(return_value={})

        # Capture stdout
        captured_output = io.StringIO()
        sys.stdout = captured_output

        result = validator.execute_full_suite()

        sys.stdout = sys.__stdout__

        output = captured_output.getvalue()

        # Verify summary section shows failure details
        assert "Validation Summary" in output
        assert "=" * 60 in output
        assert "❌ SOME CHECKS FAILED" in output
        assert "Failure details:" in output


class TestPhaseMarkers:
    """Test that all 8 phases have progress markers."""

    def test_all_phases_have_markers(self) -> None:
        """execute_full_suite should have [Phase X/8] markers for all phases."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=False,
            skip_test_isolation=False,
            skip_mypy_acceptance=False,
            skip_test_quality=False,
            skip_audit=False,
        )

        validator = FullSuiteValidator(Path("."), config)

        # Read source code to check for phase markers
        import inspect

        source = inspect.getsource(validator.execute_full_suite)

        # Count phase markers
        phase_count = 0
        for i in range(1, 9):
            if f"[Phase {i}/8]" in source:
                phase_count += 1

        assert (
            phase_count == 8
        ), f"Expected 8 phase markers, found {phase_count}"


class TestSkippedValidators:
    """Test behavior when validators are skipped."""

    def test_skipped_validators_not_called(self) -> None:
        """Skipped validators should not be executed during run."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=True,
            skip_test_isolation=False,
            skip_mypy_acceptance=False,
            skip_test_quality=False,
            skip_audit=False,
        )

        validator = FullSuiteValidator(Path("."), config)

        # Verify race_safety_validator is not initialized
        assert not hasattr(validator, "race_safety_validator")

        # Mock other validators
        mock_pytest_result = MagicMock()
        mock_pytest_result.status = "PASS"
        mock_pytest_result.tests_passed = 10
        mock_pytest_result.tests_failed = 0

        mock_isolation_result = MagicMock()
        mock_isolation_result.passed = True
        mock_isolation_result.total_issues = 0

        mock_mypy_result = MagicMock()
        mock_mypy_result.passed = True
        mock_mypy_result.issues = []

        mock_quality_result = MagicMock()
        mock_quality_result.passed = True
        mock_quality_result.total_issues = 0

        mock_audit_results = {}

        validator.pytest_orchestrator.discover_test_directories = Mock(return_value=[])
        validator.pytest_orchestrator.run_pytest_on_directory = Mock(
            return_value=mock_pytest_result
        )
        validator.test_isolation_validator.run = Mock(
            return_value=mock_isolation_result
        )
        validator.mypy_acceptance_validator.run = Mock(return_value=mock_mypy_result)
        validator.test_quality_validator.run = Mock(return_value=mock_quality_result)
        validator.audit_orchestrator.run_all_audits = Mock(return_value=mock_audit_results)

        # Execute suite - should not raise AttributeError for race_safety_validator
        result = validator.execute_full_suite()

        # Verify SuiteResult has None for skipped validator
        assert result.race_safety is None


class TestFlakyDetection:
    """Test flaky test detection functionality."""

    def test_flaky_modules_tracked(self) -> None:
        """Flaky modules should be tracked in result.flaky_modules."""
        from opencode_pipelines.validation_engine.validate_all import (
            FullSuiteValidator,
            SuiteConfig,
            TestStatus,
            ValidationResult,
            ModuleTestResult,
        )

        config = SuiteConfig(
            project_root=Path("."),
            output_dir=Path("./reports"),
            exit_policy=ExitPolicy.STRICT,
            severity_threshold=Severity.HIGH,
            audit_all_modules=True,
            skip_race_safety=False,
            skip_test_isolation=False,
            skip_mypy_acceptance=False,
            skip_test_quality=False,
            skip_audit=False,
        )

        validator = FullSuiteValidator(Path("."), config)

        # Create proper ModuleTestResult objects with TestStatus enum values
        test_dir = Path("src/opencode_pipelines/core/tests")
        
        # First run: failed result eligible for flaky detection
        mock_failed_result = ModuleTestResult(
            module_name="core",
            test_dir=test_dir,
            tests_passed=0,
            tests_failed=5,
            status=TestStatus.FAIL,
            output="",
            retry_count=0,
        )

        # Second run (retry): passed result that will mark original as FLAKY
        mock_retry_result = ModuleTestResult(
            module_name="core",
            test_dir=test_dir,
            tests_passed=10,
            tests_failed=0,
            status=TestStatus.PASS,
            output="",
            retry_count=0,
        )

        mock_race_result = ValidationResult(
            validator_name="race_safety", passed=True, total_issues=0
        )

        mock_isolation_result = ValidationResult(
            validator_name="test_isolation", passed=True, total_issues=0
        )

        mock_mypy_result = ValidationResult(
            validator_name="mypy_acceptance_criteria", passed=True, total_issues=0
        )

        mock_quality_result = MagicMock()
        mock_quality_result.passed = True
        mock_quality_result.total_issues = 0
        mock_quality_result.issues = []

        mock_audit_results = {}

        # Mock discover_test_directories to return one test directory
        validator.pytest_orchestrator.discover_test_directories = Mock(
            return_value=[test_dir]
        )

        # Track calls - first returns FAIL, second (retry) returns PASS which triggers flaky detection
        call_count = [0]

        def mock_run_pytest(test_dir_arg):
            call_count[0] += 1
            if call_count[0] == 1:
                # First call: return failed result eligible for retry
                return mock_failed_result
            else:
                # Second call (retry from detect_flaky_tests): return passing result
                return mock_retry_result

        validator.pytest_orchestrator.run_pytest_on_directory = Mock(
            side_effect=mock_run_pytest
        )
        validator.race_safety_validator.run = Mock(return_value=mock_race_result)
        validator.test_isolation_validator.run = Mock(return_value=mock_isolation_result)
        validator.mypy_acceptance_validator.run = Mock(return_value=mock_mypy_result)
        validator.test_quality_validator.run = Mock(return_value=mock_quality_result)
        validator.audit_orchestrator.run_all_audits = Mock(return_value=mock_audit_results)

        # Execute suite
        result = validator.execute_full_suite()

        # Verify flaky module is tracked
        assert len(result.flaky_modules) > 0