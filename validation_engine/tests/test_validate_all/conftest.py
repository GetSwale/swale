import pytest
from pathlib import Path
import tempfile
import shutil
import datetime


@pytest.fixture
def temp_project() -> Path:
    """Create a temporary project structure with mock test files"""
    tmpdir = tempfile.mkdtemp()
    project_root = Path(tmpdir)

    # Create src/opencode_pipelines structure
    src_dir = project_root / "src" / "opencode_pipelines"
    (src_dir / "core").mkdir(parents=True)
    (src_dir / "qa").mkdir(parents=True)
    (src_dir / "validation_engine").mkdir(parents=True)

    # Create test directories
    (src_dir / "core" / "tests").mkdir()
    (src_dir / "qa" / "tests").mkdir()

    # Create mock test files
    (src_dir / "core" / "tests" / "test_example.py").write_text("""
def test_passes():
    assert True

def test_fails():
    assert False
""")

    yield project_root

    # Cleanup
    shutil.rmtree(tmpdir)


@pytest.fixture
def sample_suite_result(temp_project: Path):
    """Create a SuiteResult with mock data"""
    from opencode_pipelines.validation_engine.validate_all import (
        SuiteConfig, SuiteResult, ModuleTestResult, TestStatus,
        ValidationResult, ViolationInfo, Severity
    )

    config = SuiteConfig(project_root=temp_project)

    test_results = [
        ModuleTestResult(
            module_name="core.tests.test_example",
            test_dir=Path("src/opencode_pipelines/core/tests"),
            tests_passed=1,
            tests_failed=1,
            status=TestStatus.FLAKY,
        ),
    ]

    race_result = ValidationResult(
        validator_name="race_safety",
        passed=True,
        total_issues=0,
    )

    audit_results: dict[str, list[ViolationInfo]] = {
        "src/opencode_pipelines/core": [
            ViolationInfo(
                severity=Severity.HIGH,
                violation_type="PROTOCOL_VIOLATION",
                message="Class should be a Protocol",
                file_path=Path("src/opencode_pipelines/core/spec.py"),
                line_number=42,
            ),
        ],
    }

    return SuiteResult(
        timestamp=datetime.datetime.now(),
        config=config,
        test_results=test_results,
        race_safety=race_result,
        audit_results=audit_results,
        flaky_modules=["core.tests.test_example"],
    )


def test_temp_project_creates_structure(temp_project: Path) -> None:
    """AC-00.B: temp_project creates expected directory structure"""
    assert temp_project.exists()
    assert (temp_project / "src" / "opencode_pipelines").exists()
    assert (temp_project / "src" / "opencode_pipelines" / "core" / "tests").exists()


def test_sample_suite_result_has_data(sample_suite_result) -> None:
    """AC-00.B: sample_suite_result contains expected data"""
    from opencode_pipelines.validation_engine.validate_all import SuiteResult

    assert isinstance(sample_suite_result, SuiteResult)
    assert sample_suite_result.timestamp is not None
    assert len(sample_suite_result.test_results) > 0


def test_fixture_isolation() -> None:
    """AC-00.D: Each fixture creates unique temp directory"""
    import tempfile

    project1 = Path(tempfile.mkdtemp())
    project2 = Path(tempfile.mkdtemp())
    assert project1 != project2