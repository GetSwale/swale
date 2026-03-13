"""Core data models for the full suite validation orchestrator."""

from __future__ import annotations

from abc import abstractmethod
import argparse
from dataclasses import dataclass, field
from enum import Enum
import os
from pathlib import Path
import re
import subprocess
from typing import TYPE_CHECKING, NamedTuple, Protocol

if TYPE_CHECKING:
    from datetime import datetime

from opencode_pipelines.validation_engine.audit.compliance_auditor import (
    ComplianceAuditor,
)


class ExitPolicy(str, Enum):
    """Controls when the suite fails"""

    STRICT = "STRICT"  # Fail on any violation >= severity_threshold
    LENIENT = "LENIENT"  # Only fail on explicit FAIL/ERROR status


class Severity(str, Enum):
    """Violation severity levels in order of importance"""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Severity):
            return NotImplemented
        order = {
            Severity.CRITICAL: 0,
            Severity.HIGH: 1,
            Severity.MEDIUM: 2,
            Severity.LOW: 3,
        }
        return order[self] < order[other]


class TestStatus(str, Enum):
    """Test execution result status"""

    PASS = "PASS"
    FAIL = "FAIL"
    FLAKY = "FLAKY"  # Failed first run but passed on retry
    ERROR = "ERROR"  # Catastrophic failure (not re-run)


@dataclass(frozen=False)
class SuiteConfig:
    """Configuration for full suite validation"""

    # Core settings
    project_root: Path
    output_dir: Path = field(default_factory=lambda: Path("tmp"))

    # Exit policy (default: STRICT with HIGH threshold)
    exit_policy: ExitPolicy = ExitPolicy.STRICT
    severity_threshold: Severity = Severity.HIGH

    # Audit configuration
    audit_all_modules: bool = True
    module_deny_list: set[Path] = field(
        default_factory=lambda: {Path("src/opencode_pipelines/standards_enforcer")}
    )

    # Flaky test detection
    flaky_test_retries: int = 1

    # Validator control (for testing/skipping)
    skip_race_safety: bool = False
    skip_test_isolation: bool = False
    skip_mypy_acceptance: bool = False
    skip_test_quality: bool = False
    skip_audit: bool = False

    # Verbosity
    verbose: bool = False

    def is_strict_mode(self) -> bool:
        return self.exit_policy == ExitPolicy.STRICT

    def should_fail_on_severity(self, severity: Severity) -> bool:
        """Check if a violation at given severity should cause failure"""
        if not self.is_strict_mode():
            return False
        return severity <= self.severity_threshold


@dataclass(frozen=False)
class ViolationInfo:
    """Single violation information"""

    severity: Severity
    violation_type: str
    message: str
    file_path: Path | None = None
    line_number: int | None = None

    def __str__(self) -> str:
        return f"[{self.severity.value}] {self.violation_type}: {self.message}"


@dataclass(frozen=False)
class ModuleTestResult:
    """Results from running pytest on a single module"""

    module_name: str
    test_dir: Path

    tests_passed: int = 0
    tests_failed: int = 0
    status: TestStatus = TestStatus.PASS

    output: str = ""
    retry_count: int = 0  # Number of times this was re-run

    @property
    def is_success(self) -> bool:
        return self.status in (TestStatus.PASS, TestStatus.FLAKY)


@dataclass(frozen=False)
class ValidationResult:
    """Results from a validation check"""

    validator_name: str
    passed: bool
    total_issues: int
    issues: list[ViolationInfo] = field(default_factory=list)

    @property
    def critical_count(self) -> int:
        return sum(1 for v in self.issues if v.severity == Severity.CRITICAL)

    @property
    def high_count(self) -> int:
        return sum(1 for v in self.issues if v.severity == Severity.HIGH)


@dataclass(frozen=False)
class SuiteResult:
    """Complete results from full suite execution"""

    # Metadata
    timestamp: datetime
    config: SuiteConfig

    # Test results (one per module)
    test_results: list[ModuleTestResult] = field(default_factory=list)

    # Validation results (single each, optional if skipped)
    race_safety: ValidationResult | None = None
    test_isolation: ValidationResult | None = None
    mypy_acceptance: ValidationResult | None = None
    test_quality: ValidationResult | None = None

    # Audit results (one per module audited)
    audit_results: dict[str, list[ViolationInfo]] = field(default_factory=dict)

    # Flaky detection
    flaky_modules: list[str] = field(default_factory=list)

    def is_success(self) -> bool:
        """Determine if suite passed based on exit policy"""
        if not self.config.is_strict_mode():
            return True

        # Check test failures (FAIL status, not FLAKY)
        for result in self.test_results:
            if result.status == TestStatus.FAIL or result.status == TestStatus.ERROR:
                return False

        # Check validation results
        validators = [
            self.race_safety,
            self.test_isolation,
            self.mypy_acceptance,
            self.test_quality,
        ]

        for validator in validators:
            if validator and not validator.passed:
                for issue in validator.issues:
                    if self.config.should_fail_on_severity(issue.severity):
                        return False

        # Check audit results
        for module_violations in self.audit_results.values():
            for violation in module_violations:
                if self.config.should_fail_on_severity(violation.severity):
                    return False

        return True

    def get_failure_summary(self) -> str:
        """Generate human-readable failure summary"""
        failures = []

        # Test failures
        failed_tests = [r for r in self.test_results if r.status == TestStatus.FAIL]
        if failed_tests:
            failures.append(f"{len(failed_tests)} test modules failed")

        # Validation failures
        validators = [
            (self.race_safety, "Race condition"),
            (self.test_isolation, "Fixture isolation"),
            (self.mypy_acceptance, "MyPy acceptance criteria"),
            (self.test_quality, "Test quality"),
        ]

        for validator, name in validators:
            if validator and not validator.passed:
                critical = validator.critical_count
                high = validator.high_count
                if critical > 0:
                    failures.append(f"{name}: {critical} CRITICAL issues")
                elif high > 0:
                    failures.append(f"{name}: {high} HIGH severity issues")

        # Audit failures
        audit_failures = []
        for module, violations in self.audit_results.items():
            critical = sum(1 for v in violations if v.severity == Severity.CRITICAL)
            high = sum(1 for v in violations if v.severity == Severity.HIGH)
            if critical > 0 or high > 0:
                audit_failures.append(f"{module}: {critical} CRITICAL, {high} HIGH")

        if audit_failures:
            failures.extend(audit_failures)

        return "\n".join(f"- {f}" for f in failures)


class TestIssue(NamedTuple):
    """Test anti-pattern issue"""

    file_path: Path
    line_number: int
    description: str
    pattern_type: str


class DetectionResult(NamedTuple):
    """Result from test quality detection"""

    passed: bool
    total_issues: int
    issues: list[TestIssue]


class Validator(Protocol):
    """Protocol for all validators - enables duck-typing polymorphism.

    All validator implementations must provide:
    - name: str - Identifier for the validator
    - severity_threshold: Severity - Minimum severity to report
    - run() -> ValidationResult - Execute validation and return results
    """

    name: str
    severity_threshold: Severity

    @abstractmethod
    def run(self) -> ValidationResult:
        """Execute validation and return standardized results."""
        ...


class PytestOrchestrator:
    """Discovers test directories, executes pytest via subprocess, parses results, detects flaky tests."""

    def __init__(self, project_root: Path):
        self.project_root = project_root

    def discover_test_directories(self) -> list[Path]:
        """Find all directories named 'tests' under src/opencode_pipelines/"""
        test_dirs: list[Path] = []
        for root, dirs, _ in os.walk(str(self.project_root / "src")):
            if "tests" in dirs and "__pycache__" not in root:
                test_path = Path(root) / "tests"
                if "validation_engine" not in str(test_path):
                    test_dirs.append(test_path)

        return sorted(test_dirs)

    def run_pytest_on_directory(self, test_dir: Path) -> ModuleTestResult:
        """Execute pytest on a directory and parse results."""
        cmd = [
            "ddev",
            "exec",
            "python3",
            "-m",
            "pytest",
            str(test_dir),
            "-v",
            "--tb=no",
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
                cwd=str(self.project_root),
            )

            stdout = result.stdout
            stderr = result.stderr
            combined_output = f"{stdout}\n{stderr}" if stderr else stdout

            passed_count = self._extract_test_count(combined_output, "passed")
            failed_count = self._extract_test_count(combined_output, "failed")

            if result.returncode == 0:
                status = TestStatus.PASS
            elif failed_count > 0:
                status = TestStatus.FAIL
            else:
                status = TestStatus.ERROR

            return ModuleTestResult(
                module_name=test_dir.name,
                test_dir=test_dir,
                tests_passed=passed_count,
                tests_failed=failed_count,
                status=status,
                output=combined_output,
                retry_count=0,
            )
        except subprocess.TimeoutExpired:
            return ModuleTestResult(
                module_name=test_dir.name,
                test_dir=test_dir,
                tests_passed=0,
                tests_failed=0,
                status=TestStatus.ERROR,
                output="Test execution timed out after 300 seconds",
                retry_count=0,
            )

    def _extract_test_count(self, output: str, keyword: str) -> int:
        """Extract test count from pytest output."""
        patterns = [
            rf"(\d+) {keyword}",
            rf"\[\d+%\]\s*(\d+)\s*{keyword}",
            rf"(\d+)\s+{keyword}\s+",
        ]

        for pattern in patterns:
            match = re.search(pattern, output)
            if match:
                return int(match.group(1))

        return 0

    def detect_flaky_tests(
        self, results: list[ModuleTestResult]
    ) -> tuple[list[ModuleTestResult], list[str]]:
        """Re-run failed modules once to identify flaky tests."""
        flaky_modules: list[str] = []
        updated_results: list[ModuleTestResult] = []

        for result in results:
            if result.status == TestStatus.FAIL and result.retry_count == 0:
                retry_result = self.run_pytest_on_directory(result.test_dir)
                retry_result.retry_count = 1

                if retry_result.status == TestStatus.PASS:
                    # Was flaky - failed first, passed on retry
                    result.status = TestStatus.FLAKY
                    result.tests_passed = retry_result.tests_passed
                    result.tests_failed = retry_result.tests_failed
                    result.output = retry_result.output
                    flaky_modules.append(result.module_name)
                    updated_results.append(result)
                else:
                    # Still failing, return the retry result
                    updated_results.append(retry_result)
            else:
                updated_results.append(result)

        return updated_results, flaky_modules


class RaceSafetyValidator:
    """Wraps validation_engine.race_safety.RaceConditionDetector"""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root

    def run(self) -> ValidationResult:
        """Run race condition detection for LBYL patterns."""
        import sys

        sys.path.insert(0, str(self.project_root / "src"))

        from opencode_pipelines.validation_engine.race_safety import (
            RaceConditionDetector,
        )

        detector = RaceConditionDetector()
        result = detector.scan_directory()

        issues: list[ViolationInfo] = []
        for pattern in result.patterns:
            severity = Severity.HIGH

            issues.append(
                ViolationInfo(
                    severity=severity,
                    violation_type="LBYL_PATTERN",
                    message=f"Look-Before-You-Leap pattern detected at {pattern.file_path}:{pattern.line_number}",
                    file_path=Path(pattern.file_path),
                    line_number=pattern.line_number,
                )
            )

        return ValidationResult(
            validator_name="race_safety",
            passed=result.total_patterns_found == 0,
            total_issues=result.total_patterns_found,
            issues=issues,
        )


class TestIsolationValidator:
    """Wraps validation_engine.test_isolation.FixtureIsolationValidatorCLI"""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root

    def run(self) -> ValidationResult:
        """Run fixture isolation validation."""
        import sys

        sys.path.insert(0, str(self.project_root / "src"))

        from opencode_pipelines.validation_engine.test_isolation import (
            FixtureIsolationValidatorCLI,
        )

        validator = FixtureIsolationValidatorCLI()
        result = validator.validate_directory()

        issues: list[ViolationInfo] = []
        for violation in result.violations:
            severity = Severity.HIGH

            fixture_info = (
                f" (fixture: {violation.fixture_name})"
                if violation.fixture_name
                else ""
            )
            message = f"{violation.description}{fixture_info} at {violation.file_path}:{violation.line_number}"

            issues.append(
                ViolationInfo(
                    severity=severity,
                    violation_type="fixture_isolation",
                    message=message,
                    file_path=Path(violation.file_path),
                    line_number=violation.line_number,
                )
            )

        return ValidationResult(
            validator_name="test_isolation",
            passed=result.total_violations_found == 0,
            total_issues=result.total_violations_found,
            issues=issues,
        )


class MypyAcceptanceValidator:
    """Wraps validation_engine.mypy.acceptance_criteria.MyPyAcceptanceCriteria"""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root

    def run(self) -> ValidationResult:
        """Run all 20 MyPy acceptance criteria checks (AC-4.5.A through AC-4.5.T)."""
        import sys

        sys.path.insert(0, str(self.project_root / "src"))

        from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
            CheckStatus,
            MyPyAcceptanceCriteria,
        )

        checker = MyPyAcceptanceCriteria()
        results = checker.run_all_checks()

        issues: list[ViolationInfo] = []
        for check in results.checks:
            if check.status == CheckStatus.FAIL:
                severity = Severity.HIGH
                issues.append(
                    ViolationInfo(
                        severity=severity,
                        violation_type=f"AC-{check.criterion_id}",
                        message=check.message,
                    )
                )

        return ValidationResult(
            validator_name="mypy_acceptance_criteria",
            passed=results.all_passed,
            total_issues=len(
                [c for c in results.checks if c.status == CheckStatus.FAIL]
            ),
            issues=issues,
        )


class TestQualityValidator:
    """Wraps validation_engine.test_quality lazy pattern detection"""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root

    def run(self) -> DetectionResult:
        """Run test quality checks on all test files."""
        import sys

        sys.path.insert(0, str(self.project_root / "src"))

        from opencode_pipelines.validation_engine.test_quality.lazy_tests import (
            detect_in_directory,
        )

        lazy_result = detect_in_directory(self.project_root / "src/opencode_pipelines")

        issues: list[TestIssue] = []
        for issue in lazy_result.issues:
            file_path_str = (
                issue.message.split(":")[0] if ":" in issue.message else "unknown"
            )
            issues.append(
                TestIssue(
                    file_path=Path(file_path_str),
                    line_number=0,
                    description=issue.message,
                    pattern_type=issue.pattern,
                )
            )

        passed = len(lazy_result.issues) == 0
        total_issues = len(lazy_result.issues)

        return DetectionResult(passed=passed, total_issues=total_issues, issues=issues)

    def validate_imports(self, test_file: Path) -> tuple[bool, str | None]:
        """Validate imports for a single test file."""
        import sys

        sys.path.insert(0, str(self.project_root / "src"))

        from opencode_pipelines.validation_engine.test_quality.imports import (
            validate_test_file,
        )

        passed, error = validate_test_file(test_file)
        return passed, error


class AuditOrchestrator:
    """Runs compliance audits across multiple modules with deny-list support."""

    def __init__(self, project_root: Path, config: SuiteConfig) -> None:
        self.project_root = project_root
        self.config = config

    def get_modules_to_audit(self) -> list[Path]:
        """Get all modules except those in the deny-list."""
        if not self.config.audit_all_modules and self.config.module_deny_list:
            return [self.config.module_deny_list.pop()]

        pipeline_dir = self.project_root / "src/opencode_pipelines"

        if not pipeline_dir.exists():
            return []

        all_modules = [
            d
            for d in pipeline_dir.iterdir()
            if d.is_dir() and not d.name.startswith("_")
        ]

        module_paths = [p.relative_to(self.project_root) for p in all_modules]

        return [m for m in module_paths if m not in self.config.module_deny_list]

    def audit_module(self, module_path: Path) -> list[ViolationInfo]:
        """Run audit on a single module and map severities."""
        import sys

        sys.path.insert(0, str(self.project_root / "src"))

        abs_path = (self.project_root / module_path).absolute()

        auditor = ComplianceAuditor(abs_path)
        violations = auditor.audit()

        result_violations: list[ViolationInfo] = []
        severity_map = {
            "CRITICAL": Severity.CRITICAL,
            "HIGH": Severity.HIGH,
            "MEDIUM": Severity.MEDIUM,
            "LOW": Severity.LOW,
        }

        for v in violations:
            severity = severity_map.get(v.severity, Severity.MEDIUM)
            violation_type = (
                v.violation_type.value
                if hasattr(v.violation_type, "value")
                else str(v.violation_type)
            )

            result_violations.append(
                ViolationInfo(
                    severity=severity,
                    violation_type=violation_type,
                    message=v.message,
                    file_path=Path(v.file_path) if v.file_path else None,
                    line_number=v.line_number,
                )
            )

        return result_violations

    def run_all_audits(self) -> dict[str, list[ViolationInfo]]:
        """Run audit on all modules and aggregate results."""
        if self.config.skip_audit:
            return {}

        module_paths = self.get_modules_to_audit()
        results: dict[str, list[ViolationInfo]] = {}

        for module_path in module_paths:
            violations = self.audit_module(module_path)
            results[str(module_path)] = violations

        return results


class FullSuiteValidator:
    """Main orchestrator - coordinates all validators sequentially."""

    def __init__(self, project_root: Path, config: SuiteConfig) -> None:
        self.project_root = project_root
        self.config = config

        # Initialize pytest orchestrator (always required)
        self.pytest_orchestrator = PytestOrchestrator(project_root)

        # Conditionally initialize validators based on config flags
        if not config.skip_race_safety:
            self.race_safety_validator = RaceSafetyValidator(project_root)

        if not config.skip_test_isolation:
            self.test_isolation_validator = TestIsolationValidator(project_root)

        if not config.skip_mypy_acceptance:
            self.mypy_acceptance_validator = MypyAcceptanceValidator(project_root)

        if not config.skip_test_quality:
            self.test_quality_validator = TestQualityValidator(project_root)

        if not config.skip_audit:
            self.audit_orchestrator = AuditOrchestrator(project_root, config)

    def execute_full_suite(self) -> SuiteResult:
        """Execute full validation suite in sequential order."""
        from datetime import datetime

        print()
        print("=" * 60)
        print(f"Validation Suite - {self.project_root}")
        print("=" * 60)
        # Handle both enum and string values for config attributes
        exit_policy_str = (
            self.config.exit_policy.value
            if hasattr(self.config.exit_policy, "value")
            else self.config.exit_policy
        )
        severity_threshold_str = (
            self.config.severity_threshold.value
            if hasattr(self.config.severity_threshold, "value")
            else self.config.severity_threshold
        )
        print(f"Exit Policy: {exit_policy_str}")
        print(f"Severity Threshold: {severity_threshold_str}")
        print()

        # Phase 1: Discover test directories
        print("[Phase 1/8] Discovering test directories...")
        test_directories = self.pytest_orchestrator.discover_test_directories()
        print(f"      Found {len(test_directories)} test directory(ies)")
        print()

        # Phase 2: Run pytest on all modules
        print("[Phase 2/8] Running pytest on all modules...")
        all_test_results: list[ModuleTestResult] = []

        for test_dir in test_directories:
            test_result = self.pytest_orchestrator.run_pytest_on_directory(test_dir)
            all_test_results.append(test_result)
            status_icon = "✅" if test_result.is_success else "❌"
            # Handle both enum and string values for status
            status_str = (
                test_result.status.value
                if hasattr(test_result.status, "value")
                else test_result.status
            )
            print(
                f"      {status_icon} {test_result.module_name}: {test_result.tests_passed} passed, {test_result.tests_failed} failed ({status_str})"
            )

        print()

        # Phase 3: Detect flaky tests by re-running failed modules
        print("[Phase 3/8] Detecting flaky tests...")
        all_test_results, flaky_modules = self.pytest_orchestrator.detect_flaky_tests(
            all_test_results
        )

        if flaky_modules:
            for module in flaky_modules:
                print(
                    f"      ⚠️  {module}: identified as FLAKY (failed first run, passed on retry)"
                )
        else:
            print("      ✅ No flaky tests detected")
        print()

        # Phase 4: Race condition validation (optional)
        print("[Phase 4/8] Running race safety checks...")
        race_result: ValidationResult | None = None
        if hasattr(self, "race_safety_validator"):
            race_result = self.race_safety_validator.run()
            status_icon = "✅" if race_result.passed else "⚠️"
            print(
                f"      {status_icon} Race safety: {race_result.total_issues} LBYL patterns found"
            )
        else:
            print("      ⏭️  Skipped (config.skip_race_safety=True)")
        print()

        # Phase 5: Fixture isolation validation (optional)
        print("[Phase 5/8] Running fixture isolation checks...")
        isolation_result: ValidationResult | None = None
        if hasattr(self, "test_isolation_validator"):
            isolation_result = self.test_isolation_validator.run()
            status_icon = "✅" if isolation_result.passed else "⚠️"
            print(
                f"      {status_icon} Fixture isolation: {isolation_result.total_issues} violations found"
            )
        else:
            print("      ⏭️  Skipped (config.skip_test_isolation=True)")
        print()

        # Phase 6: MyPy acceptance criteria (optional)
        print("[Phase 6/8] Running MyPy acceptance checks...")
        mypy_result: ValidationResult | None = None
        if hasattr(self, "mypy_acceptance_validator"):
            mypy_result = self.mypy_acceptance_validator.run()
            status_icon = "✅" if mypy_result.passed else "⚠️"
            print(
                f"      {status_icon} MyPy acceptance: {mypy_result.total_issues} criteria failed"
            )
        else:
            print("      ⏭️  Skipped (config.skip_mypy_acceptance=True)")
        print()

        # Phase 7: Test quality checks (optional)
        print("[Phase 7/8] Running test quality checks...")
        quality_result: DetectionResult | None = None
        if hasattr(self, "test_quality_validator"):
            quality_result = self.test_quality_validator.run()
            status_icon = "✅" if quality_result.passed else "⚠️"
            print(
                f"      {status_icon} Test quality: {quality_result.total_issues} issues found"
            )
        else:
            print("      ⏭️  Skipped (config.skip_test_quality=True)")
        print()

        # Phase 8: Audit all modules
        print("[Phase 8/8] Running compliance audits...")
        audit_results: dict[str, list[ViolationInfo]] = {}
        if hasattr(self, "audit_orchestrator"):
            audit_results = self.audit_orchestrator.run_all_audits()

            total_critical = 0
            total_high = 0
            for module_path, violations in audit_results.items():
                critical_count = sum(
                    1 for v in violations if v.severity == Severity.CRITICAL
                )
                high_count = sum(1 for v in violations if v.severity == Severity.HIGH)
                total_critical += critical_count
                total_high += high_count

                status_icon = "⚠️" if critical_count > 0 or high_count > 0 else "✅"

                print(
                    f"      {status_icon} {module_path}: {len(violations)} total violations ({critical_count} CRITICAL, {high_count} HIGH)"
                )

            if not audit_results or (total_critical == 0 and total_high == 0):
                print("      ✅ No critical/high severity violations found")
        else:
            print("      ⏭️  Skipped (config.skip_audit=True)")
        print()

        # Compile SuiteResult from all validation outputs
        suite_result = SuiteResult(
            timestamp=datetime.now(),
            config=self.config,
            test_results=all_test_results,
            race_safety=race_result,
            test_isolation=isolation_result,
            mypy_acceptance=mypy_result,
            test_quality=ValidationResult(
                validator_name="test_quality",
                passed=quality_result.passed if quality_result else True,
                total_issues=quality_result.total_issues if quality_result else 0,
                issues=[
                    ViolationInfo(
                        severity=Severity.MEDIUM,
                        violation_type="TEST_QUALITY",
                        message=issue.description,
                        file_path=issue.file_path,
                        line_number=issue.line_number,
                    )
                    for issue in quality_result.issues
                    if quality_result
                ],
            )
            if quality_result
            else None,
            audit_results=audit_results,
            flaky_modules=flaky_modules,
        )

        # Print summary with pass/fail status and failure details
        print()
        print("=" * 60)
        print("Validation Summary")
        print("=" * 60)

        if suite_result.is_success():
            print("✅ ALL CHECKS PASSED")
        else:
            print("❌ SOME CHECKS FAILED")
            print("\nFailure details:")
            print(suite_result.get_failure_summary())

        return suite_result


class MarkdownReportGenerator:
    """Generates structured markdown reports from SuiteResult."""

    def __init__(self) -> None:
        pass

    def generate_report(self, result: SuiteResult) -> str:
        """Generate complete markdown report with 7 sections."""
        sections = [
            self._generate_header(result),
            self._generate_test_summary(result),
            self._generate_validation_results(result),
            self._generate_audit_results(result),
            self._generate_flaky_tests(result),
            self._generate_recommendations(result),
            self._generate_config_info(result),
        ]

        return "\n\n".join(sections)

    def _generate_header(self, result: SuiteResult) -> str:
        """Generate report header with timestamp, status icon, and config table."""
        status = "✅ ALL PASSED" if result.is_success() else "❌ SOME FAILED"

        timestamp_str = result.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        project_root_str = str(result.config.project_root)

        return f"""# Full Suite Validation Report

**Generated:** {timestamp_str}
**Project Root:** `{project_root_str}`
**Status:** {status}

## Configuration

| Setting | Value |
|---------|-------|
| Exit Policy | `{result.config.exit_policy.value if hasattr(result.config.exit_policy, "value") else result.config.exit_policy}` |
| Severity Threshold | `{result.config.severity_threshold.value if hasattr(result.config.severity_threshold, "value") else result.config.severity_threshold}` |
| Audit All Modules | `{result.config.audit_all_modules}` |
"""

    def _generate_test_summary(self, result: SuiteResult) -> str:
        """Generate test execution summary table with per-module results."""
        total_passed = sum(r.tests_passed for r in result.test_results)
        total_failed = sum(r.tests_failed for r in result.test_results)

        rows = []
        for r in result.test_results:
            icon = (
                "✅"
                if r.status == TestStatus.PASS
                else ("⚠️" if r.status == TestStatus.FLAKY else "❌")
            )
            status_str = r.status.value if hasattr(r.status, "value") else r.status
            rows.append(
                f"| {icon} | `{r.module_name}` | {r.tests_passed} passed | {r.tests_failed} failed | {status_str} |"
            )

        join_rows = "\n".join(rows)

        return f"""## Test Execution Summary

| Status | Module | Passed | Failed | Result |
|--------|--------|--------|--------|--------|
{join_rows}
| **Total** | - | {total_passed} | {total_failed} | - |
"""

    def _generate_validation_results(self, result: SuiteResult) -> str:
        """Generate validation checks summary table."""
        rows = []

        if result.race_safety:
            icon = "✅" if result.race_safety.passed else "⚠️"
            rows.append(
                f"| {icon} | Race Condition Detection | `{result.race_safety.total_issues}` LBYL patterns |"
            )

        if result.test_isolation:
            icon = "✅" if result.test_isolation.passed else "⚠️"
            rows.append(
                f"| {icon} | Fixture Isolation | `{result.test_isolation.total_issues}` violations |"
            )

        if result.mypy_acceptance:
            failed_checks = len(
                [c for c in result.mypy_acceptance.issues if "AC-" in c.violation_type]
            )
            icon = "✅" if result.mypy_acceptance.passed else "⚠️"
            rows.append(
                f"| {icon} | MyPy Acceptance Criteria | `{failed_checks}` failed checks (A-T) |"
            )

        if result.test_quality:
            icon = "✅" if result.test_quality.passed else "⚠️"
            rows.append(
                f"| {icon} | Test Quality | `{result.test_quality.total_issues}` anti-patterns |"
            )

        join_rows = "\n".join(rows)

        return f"""## Validation Checks

| Check | Status | Details |
|-------|--------|---------|
{join_rows}
"""

    def _generate_audit_results(self, result: SuiteResult) -> str:
        """Generate per-module audit results sections grouped by severity."""
        if not result.audit_results:
            return "## Audit Results\n\n✅ No modules audited.\n"

        sections = []
        sections.append("## Audit Results")
        sections.append("")

        for module_name, violations in result.audit_results.items():
            critical = sum(1 for v in violations if v.severity == Severity.CRITICAL)
            high = sum(1 for v in violations if v.severity == Severity.HIGH)

            icon = "✅" if not violations else ("⚠️" if critical == 0 else "❌")

            sections.append(f"### Audit Results: `{module_name}`")
            sections.append("")

            if not violations:
                sections.append("✅ No violations detected\n")
            else:
                sections.append(
                    f"**{icon} {len(violations)} total violations** ({critical} CRITICAL, {high} HIGH)"
                )
                sections.append("")

                for severity in [
                    Severity.CRITICAL,
                    Severity.HIGH,
                    Severity.MEDIUM,
                    Severity.LOW,
                ]:
                    sev_violations = [v for v in violations if v.severity == severity]
                    if sev_violations:
                        icon_map = {
                            Severity.CRITICAL: "🔴",
                            Severity.HIGH: "🟠",
                            Severity.MEDIUM: "🟡",
                            Severity.LOW: "🟢",
                        }

                        sections.append(
                            f"#### {icon_map[severity]} {severity.value if hasattr(severity, 'value') else severity} Severity"
                        )
                        sections.append("")

                        for v in sev_violations[:10]:
                            file_info = (
                                f" at `{v.file_path}:{v.line_number}`"
                                if v.file_path and v.line_number
                                else ""
                            )
                            sections.append(
                                f"- **{v.violation_type}**: {v.message}{file_info}"
                            )

                        if len(sev_violations) > 10:
                            sections.append(
                                f"\n*...and {len(sev_violations) - 10} more {severity.value.lower() if hasattr(severity, 'value') else severity.lower()} violations*\n"
                            )

                        sections.append("")

            sections.append("---\n")

        return "\n".join(sections)

    def _generate_flaky_tests(self, result: SuiteResult) -> str:
        """Generate flaky test detection section."""
        if not result.flaky_modules:
            return ""

        flaky_rows = "\n".join(
            f"| `{module}` | FLAKY |" for module in result.flaky_modules
        )

        return f"""## Flaky Test Detection

⚠️  **Flaky modules detected** (failed first run but passed on retry):

| Module | Status |
|--------|--------|
{flaky_rows}

### Recommendations

1. Investigate test isolation issues in flaky modules
2. Check for timing-dependent assertions
3. Verify no shared global state between tests
"""

    def _generate_recommendations(self, result: SuiteResult) -> str:
        """Generate recommendations based on failures."""
        if result.is_success():
            return ""

        sections = ["## Recommendations"]
        sections.append("")

        failed_tests = [r for r in result.test_results if r.status == TestStatus.FAIL]
        if failed_tests:
            sections.append("### Test Failures")
            sections.append("")
            sections.append(
                "1. Run individual failing tests to confirm isolation issues:"
            )
            sections.append("   ```bash")
            sections.append(
                f'   ddev exec "python3 -m pytest {failed_tests[0].test_dir} -v"'
            )
            sections.append("   ```")
            sections.append("")

        validators_with_issues = []
        if result.race_safety and not result.race_safety.passed:
            validators_with_issues.append(
                ("Race Condition", "Use EAFY pattern instead of LBYL")
            )
        if result.test_isolation and not result.test_isolation.passed:
            validators_with_issues.append(
                (
                    "Fixture Isolation",
                    "Ensure fixtures don't yield control with temp paths",
                )
            )
        if result.mypy_acceptance and not result.mypy_acceptance.passed:
            failed_count = len(
                [c for c in result.mypy_acceptance.issues if "AC-" in c.violation_type]
            )
            validators_with_issues.append(
                ("MyPy Acceptance Criteria", f"Address {failed_count} failed AC checks")
            )

        if validators_with_issues:
            sections.append("### Validation Issues")
            sections.append("")

            for name, recommendation in validators_with_issues:
                sections.append(f"- **{name}**: {recommendation}")

            sections.append("")

        audit_failures = [
            (module, violations)
            for module, violations in result.audit_results.items()
            if any(v.severity == Severity.CRITICAL for v in violations)
        ]

        if audit_failures:
            sections.append("### Spec Compliance Issues")
            sections.append("")

            for module, violations in audit_failures:
                critical = [v for v in violations if v.severity == Severity.CRITICAL]
                sections.append(f"- **{module}**: {len(critical)} CRITICAL violations")
                for v in critical[:3]:
                    sections.append(f"  - `{v.violation_type}`: {v.message}")

            sections.append("")

        return "\n".join(sections)

    def _generate_config_info(self, result: SuiteResult) -> str:
        """Generate configuration information section."""
        config = result.config
        skipped = []
        if config.skip_race_safety:
            skipped.append("Race Condition Detection")
        if config.skip_test_isolation:
            skipped.append("Fixture Isolation Validation")
        if config.skip_mypy_acceptance:
            skipped.append("MyPy Acceptance Criteria")
        if config.skip_test_quality:
            skipped.append("Test Quality Checks")
        if config.skip_audit:
            skipped.append("Spec Compliance Audit")

        sections = [
            "## Execution Configuration",
            "",
            f"- **Exit Policy**: `{config.exit_policy.value if hasattr(config.exit_policy, 'value') else config.exit_policy}`",
            f"- **Severity Threshold**: `{config.severity_threshold.value if hasattr(config.severity_threshold, 'value') else config.severity_threshold}`",
            f"- **Audit Scope**: {'All modules' if config.audit_all_modules else 'Single module'}",
        ]

        if skipped:
            sections.append("")
            sections.append("### Skipped Checks")
            sections.append("")
            for check in skipped:
                sections.append(f"- {check}")

        return "\n".join(sections)

    def save_report(self, result: SuiteResult, output_dir: Path | None = None) -> Path:
        """Save report to file and return path."""
        if output_dir is None:
            output_dir = result.config.output_dir

        output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = result.timestamp.strftime("%Y%m%d_%H%M%S")
        report_path = output_dir / f"full_suite_report_{timestamp}.md"

        with report_path.open("w") as f:
            f.write(self.generate_report(result))

        return report_path


def parse_args(args: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments.

    Args:
        args: Optional list of arguments (defaults to sys.argv[1:])

    Returns:
        Parsed arguments namespace
    """

    parser = argparse.ArgumentParser(
        prog="validate-all",
        description="Full Suite Validation Orchestrator - Runs all validation checks sequentially",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --project-root /workspace
  %(prog)s --exit-policy LENIENT --severity-threshold MEDIUM
  %(prog)s --module src/opencode_pipelines/core --no-output
  %(prog)s --audit-all-modules --skip-race-safety

Exit Codes:
  0 - All validation checks passed
  1 - Validation failed (some checks did not pass)
  2 - Unexpected error occurred
        """,
    )

    # Core options
    parser.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="Project root directory (auto-detect if not specified)",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Report output directory (default: tmp/ in project root)",
    )

    # Exit policy configuration
    parser.add_argument(
        "--exit-policy",
        choices=["STRICT", "LENIENT"],
        default="STRICT",
        help="Exit policy: STRICT (fail on violations) or LENIENT (warnings only)",
    )

    parser.add_argument(
        "--severity-threshold",
        choices=["CRITICAL", "HIGH", "MEDIUM", "LOW"],
        default="HIGH",
        help="Minimum severity level that causes failure in STRICT mode",
    )

    # Audit configuration with mutually exclusive group
    audit_group = parser.add_mutually_exclusive_group()

    audit_group.add_argument(
        "--module",
        type=Path,
        default=None,
        metavar="PATH",
        help="Audit single module (disables full audit)",
    )

    audit_group.add_argument(
        "--audit-all-modules",
        action="store_true",
        default=False,
        help="Audit all modules (default behavior)",
    )

    # Deny-list management
    parser.add_argument(
        "--deny-module",
        type=Path,
        action="append",
        default=[],
        metavar="PATH",
        help="Exclude module from audit (can be specified multiple times)",
    )

    # Skip validators group
    skip_group = parser.add_argument_group("Skip Validation Checks")

    skip_group.add_argument(
        "--skip-race-safety",
        action="store_true",
        default=False,
        help="Skip race condition detection (LBYL patterns)",
    )

    skip_group.add_argument(
        "--skip-test-isolation",
        action="store_true",
        default=False,
        help="Skip fixture isolation validation",
    )

    skip_group.add_argument(
        "--skip-mypy-acceptance",
        action="store_true",
        default=False,
        help="Skip MyPy acceptance criteria checks",
    )

    skip_group.add_argument(
        "--skip-test-quality",
        action="store_true",
        default=False,
        help="Skip test quality anti-pattern detection",
    )

    skip_group.add_argument(
        "--skip-audit",
        action="store_true",
        default=False,
        help="Skip spec compliance audit",
    )

    # Verbosity and output options
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        default=False,
        help="Enable verbose output with full traceback on errors",
    )

    parser.add_argument(
        "--no-output",
        action="store_true",
        default=False,
        help="Skip markdown report generation (useful for CI/CD)",
    )

    # Version flag
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0",
        help="Show version number and exit",
    )

    return parser.parse_args(args)


def main(args: list[str] | None = None) -> int:
    """Main entry point - returns exit code.

    Args:
        args: Optional list of arguments (defaults to sys.argv[1:])

    Returns:
        Exit code: 0=success, 1=failure, 2=error
    """
    import traceback

    parsed_args = parse_args(args)

    # Determine project root with auto-detection fallback
    if parsed_args.project_root:
        project_root = parsed_args.project_root.resolve()
    else:
        current = Path.cwd()
        possible_roots = [
            current,
            current.parent,
            Path("/workspace"),
            Path("/var/www/html"),
        ]

        project_root = None
        for root in possible_roots:
            if (root / "src" / "opencode_pipelines").exists():
                project_root = root.resolve()
                break

        if not project_root:
            print("❌ Error: Could not detect project root")
            print(
                "   Please specify --project-root or run from a directory containing src/opencode_pipelines/"
            )
            return 1

    # Determine output directory
    if parsed_args.output_dir:
        output_dir = parsed_args.output_dir.resolve()
    else:
        output_dir = project_root / "tmp"

    # Build SuiteConfig object with all parsed configuration
    config = SuiteConfig(
        project_root=project_root,
        output_dir=output_dir,
        exit_policy=ExitPolicy(parsed_args.exit_policy),
        severity_threshold=Severity(parsed_args.severity_threshold),
        audit_all_modules=parsed_args.audit_all_modules
        if parsed_args.audit_all_modules is not None
        else True,
        module_deny_list=set(parsed_args.deny_module)
        if parsed_args.deny_module
        else set(),
        skip_race_safety=parsed_args.skip_race_safety,
        skip_test_isolation=parsed_args.skip_test_isolation,
        skip_mypy_acceptance=parsed_args.skip_mypy_acceptance,
        skip_test_quality=parsed_args.skip_test_quality,
        skip_audit=parsed_args.skip_audit,
        verbose=parsed_args.verbose,
    )

    # Handle single module mode by disabling audit when --module specified
    if parsed_args.module:
        config.audit_all_modules = False
        config.module_deny_list.add(parsed_args.module)

    try:
        print(f"🔍 Initializing validation suite for {project_root}")

        validator = FullSuiteValidator(project_root, config)
        result = validator.execute_full_suite()

        # Generate report (unless disabled via --no-output flag)
        if not parsed_args.no_output:
            generator = MarkdownReportGenerator()

            print("\n📄 Generating report...")
            report_path = generator.save_report(result, output_dir=output_dir)

            print(f"✅ Report saved to: {report_path}")

        # Print summary with status icon
        print("\n" + "=" * 60)

        if result.is_success():
            print("✅ Full suite validation PASSED")
            return 0
        print("❌ Full suite validation FAILED")

        summary = result.get_failure_summary()
        if summary:
            print("\nFailure details:")
            for line in summary.split("\n"):
                if line.strip():
                    print(f"  {line}")

        return 1

    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")

        if parsed_args.verbose:
            traceback.print_exc()

        return 2


if __name__ == "__main__":
    import sys

    exit_code = main(sys.argv[1:])
    sys.exit(exit_code)
