"""Unit tests for core data models."""

from pathlib import Path


def test_exit_policy_values() -> None:
    """AC-00.A: ExitPolicy has STRICT and LENIENT values."""
    from opencode_pipelines.validation_engine.validate_all import ExitPolicy

    assert ExitPolicy.STRICT.value == "STRICT"
    assert ExitPolicy.LENIENT.value == "LENIENT"


def test_severity_ordering() -> None:
    """AC-00.A: Severity ordering works via __lt__()."""
    from opencode_pipelines.validation_engine.validate_all import Severity

    assert Severity.CRITICAL < Severity.HIGH
    assert Severity.HIGH < Severity.MEDIUM
    assert Severity.MEDIUM < Severity.LOW


def test_test_status_values() -> None:
    """AC-00.B: TestStatus has PASS, FAIL, FLAKY, ERROR values."""
    from opencode_pipelines.validation_engine.validate_all import TestStatus

    assert TestStatus.PASS.value == "PASS"
    assert TestStatus.FAIL.value == "FAIL"
    assert TestStatus.FLAKY.value == "FLAKY"
    assert TestStatus.ERROR.value == "ERROR"


def test_suite_config_instantiation() -> None:
    """AC-00.C: SuiteConfig can be instantiated with required fields."""
    from pathlib import Path

    from opencode_pipelines.validation_engine.validate_all import SuiteConfig

    config = SuiteConfig(project_root=Path())
    assert config.project_root == Path()


def test_suite_config_helper_methods() -> None:
    """AC-00.C: SuiteConfig.is_strict_mode() and should_fail_on_severity() work."""
    from pathlib import Path

    from opencode_pipelines.validation_engine.validate_all import (
        ExitPolicy,
        Severity,
        SuiteConfig,
    )

    config = SuiteConfig(project_root=Path(), exit_policy=ExitPolicy.STRICT)
    assert config.is_strict_mode() is True
    assert config.should_fail_on_severity(Severity.CRITICAL) is True
    assert config.should_fail_on_severity(Severity.HIGH) is True
    assert config.should_fail_on_severity(Severity.MEDIUM) is False


def test_violation_info_str() -> None:
    """AC-00.D: ViolationInfo.__str__() produces formatted output."""
    from opencode_pipelines.validation_engine.validate_all import (
        Severity,
        ViolationInfo,
    )

    v = ViolationInfo(severity=Severity.HIGH, violation_type="TYPE", message="msg")
    assert "[HIGH]" in str(v)


def test_module_test_result_is_success() -> None:
    """AC-00.D: ModuleTestResult.is_success property works."""
    from pathlib import Path

    from opencode_pipelines.validation_engine.validate_all import (
        ModuleTestResult,
        TestStatus,
    )

    m_pass = ModuleTestResult(
        module_name="test_x", test_dir=Path(), status=TestStatus.PASS
    )
    assert m_pass.is_success is True

    m_flaky = ModuleTestResult(
        module_name="test_y", test_dir=Path(), status=TestStatus.FLAKY
    )
    assert m_flaky.is_success is True

    m_fail = ModuleTestResult(
        module_name="test_z", test_dir=Path(), status=TestStatus.FAIL
    )
    assert m_fail.is_success is False


def test_validation_result_counts() -> None:
    """AC-00.D: ValidationResult.critical_count and high_count properties work."""
    from opencode_pipelines.validation_engine.validate_all import (
        ValidationResult,
    )

    r = ValidationResult(validator_name="test", passed=True, total_issues=0)
    assert r.critical_count == 0
    assert r.high_count == 0


def test_suite_result_is_success_empty() -> None:
    """AC-00.E: SuiteResult.is_success() returns True for empty results."""
    from datetime import datetime
    from pathlib import Path

    from opencode_pipelines.validation_engine.validate_all import (
        SuiteConfig,
        SuiteResult,
    )

    config = SuiteConfig(project_root=Path())
    result = SuiteResult(timestamp=datetime.now(), config=config)
    assert result.is_success() is True


def test_suite_result_is_success_lenient_mode() -> None:
    """AC-00.E: SuiteResult.is_success() returns True in LENIENT mode."""
    from datetime import datetime
    from pathlib import Path

    from opencode_pipelines.validation_engine.validate_all import (
        ExitPolicy,
        SuiteConfig,
        SuiteResult,
    )

    config = SuiteConfig(project_root=Path(), exit_policy=ExitPolicy.LENIENT)
    result = SuiteResult(timestamp=datetime.now(), config=config)
    assert result.is_success() is True


def test_suite_result_get_failure_summary_format() -> None:
    """AC-00.E: SuiteResult.get_failure_summary() produces readable output."""
    from datetime import datetime
    from pathlib import Path

    from opencode_pipelines.validation_engine.validate_all import (
        SuiteConfig,
        SuiteResult,
    )

    config = SuiteConfig(project_root=Path())
    result = SuiteResult(timestamp=datetime.now(), config=config)
    summary = result.get_failure_summary()
    assert isinstance(summary, str)


def test_test_issue_namedtuple() -> None:
    """AC-01.G: TestIssue NamedTuple has correct fields."""

    from opencode_pipelines.validation_engine.validate_all import TestIssue

    issue = TestIssue(
        file_path=Path("test_x.py"),
        line_number=42,
        description="Lazy test pattern",
        pattern_type="LAZY_TEST",
    )

    assert issue.file_path == Path("test_x.py")
    assert issue.line_number == 42
    assert issue.description == "Lazy test pattern"
    assert issue.pattern_type == "LAZY_TEST"


def test_detection_result_namedtuple() -> None:
    """AC-01.G: DetectionResult NamedTuple has correct fields."""

    from opencode_pipelines.validation_engine.validate_all import (
        DetectionResult,
        TestIssue,
    )

    issue = TestIssue(
        file_path=Path("test_x.py"),
        line_number=42,
        description="Lazy test pattern",
        pattern_type="LAZY_TEST",
    )

    result = DetectionResult(passed=False, total_issues=1, issues=[issue])

    assert result.passed is False
    assert result.total_issues == 1
    assert len(result.issues) == 1
    assert result.issues[0] == issue


def test_detection_result_immutable() -> None:
    """AC-01.G: DetectionResult NamedTuple is immutable."""

    from opencode_pipelines.validation_engine.validate_all import (
        DetectionResult,
    )

    result = DetectionResult(passed=False, total_issues=1, issues=[])

    try:
        result.passed = True  # type: ignore[misc]
        raise AssertionError("Should have raised AttributeError")
    except AttributeError:
        pass


def test_detection_result_success_empty() -> None:
    """AC-01.G: DetectionResult with no issues passes."""

    from opencode_pipelines.validation_engine.validate_all import (
        DetectionResult,
    )

    result = DetectionResult(passed=True, total_issues=0, issues=[])

    assert result.passed is True
    assert result.total_issues == 0
