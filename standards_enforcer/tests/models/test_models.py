"""Tests for StandardsEnforcerMetadata - Green phase (passing tests)."""

import pytest
from opencode_pipelines.standards_enforcer.models import StandardsEnforcerMetadata


def test_standards_enforcer_metadata_exists() -> None:
    """AC-01.1: Verify models module exists and can be imported."""
    from opencode_pipelines.standards_enforcer.models import StandardsEnforcerMetadata

    assert StandardsEnforcerMetadata is not None


def test_has_unresolved_type_errors_with_no_errors() -> None:
    """AC-01.1: has_unresolved_type_errors returns False when no errors."""
    metadata = StandardsEnforcerMetadata(current_mypy_errors=0)
    result = metadata.has_unresolved_type_errors()
    assert result is False


def test_has_unresolved_type_errors_with_errors() -> None:
    """AC-01.1: has_unresolved_type_errors returns True when errors exist."""
    metadata = StandardsEnforcerMetadata(current_mypy_errors=5)
    result = metadata.has_unresolved_type_errors()
    assert result is True


def test_error_count_decreasing_with_single_iteration() -> None:
    """AC-01.1: error_count_decreasing returns True when history < 2."""
    metadata = StandardsEnforcerMetadata(error_history=[5])
    result = metadata.error_count_decreasing()
    assert result is True


def test_error_count_decreasing_with_progress() -> None:
    """AC-01.1: error_count_decreasing returns True when errors decrease."""
    metadata = StandardsEnforcerMetadata(error_history=[5, 3])
    result = metadata.error_count_decreasing()
    assert result is True


def test_error_count_decreasing_converged() -> None:
    """AC-01.1: error_count_decreasing returns False when converged."""
    metadata = StandardsEnforcerMetadata(error_history=[5, 3, 3])
    result = metadata.error_count_decreasing()
    assert result is False


def test_to_dict_includes_all_fields() -> None:
    """AC-01.1: to_dict serializes all required fields."""
    metadata = StandardsEnforcerMetadata(
        baseline_mypy_errors=10,
        baseline_ruff_violations=5,
        current_mypy_errors=8,
        current_ruff_violations=3,
        error_history=[10, 8],
        loop_iterations=2,
        mechanical_fixes_applied=4,
        fixes_with_rollback=1,
        typed_dicts_generated=2,
        unsolvable_issues_logged=1,
        pytest_collected=50,
        pytest_passed=45,
        pytest_failed=5,
        test_regressions_fixed=3,
    )

    result = metadata.to_dict()

    assert result["baseline_mypy_errors"] == 10
    assert result["baseline_ruff_violations"] == 5
    assert result["current_mypy_errors"] == 8
    assert result["current_ruff_violations"] == 3
    assert result["error_history"] == [10, 8]
    assert result["loop_iterations"] == 2
    assert result["mechanical_fixes_applied"] == 4
    assert result["fixes_with_rollback"] == 1
    assert result["typed_dicts_generated"] == 2
    assert result["unsolvable_issues_logged"] == 1
    assert result["pytest_collected"] == 50
    assert result["pytest_passed"] == 45
    assert result["pytest_failed"] == 5
    assert result["test_regressions_fixed"] == 3


def test_from_dict_deserializes_correctly() -> None:
    """AC-01.1: from_dict deserializes dictionary to metadata."""
    data = {
        "baseline_mypy_errors": 10,
        "baseline_ruff_violations": 5,
        "current_mypy_errors": 8,
        "current_ruff_violations": 3,
        "error_history": [10, 8],
        "loop_iterations": 2,
        "mechanical_fixes_applied": 4,
        "fixes_with_rollback": 1,
        "typed_dicts_generated": 2,
        "unsolvable_issues_logged": 1,
        "pytest_collected": 50,
        "pytest_passed": 45,
        "pytest_failed": 5,
        "test_regressions_fixed": 3,
    }

    metadata = StandardsEnforcerMetadata.from_dict(data)

    assert metadata.baseline_mypy_errors == 10
    assert metadata.baseline_ruff_violations == 5
    assert metadata.current_mypy_errors == 8
    assert metadata.current_ruff_violations == 3
    assert metadata.error_history == [10, 8]
    assert metadata.loop_iterations == 2


def test_from_dict_with_empty_dict() -> None:
    """AC-01.1: from_dict handles empty dict with defaults."""
    metadata = StandardsEnforcerMetadata.from_dict({})

    assert metadata.baseline_mypy_errors == 0
    assert metadata.current_mypy_errors == 0
    assert metadata.error_history == []
    assert metadata.loop_iterations == 0


def test_standards_enforcer_metadata_has_defaults() -> None:
    """AC-01.1: StandardsEnforcerMetadata has all required default values."""
    metadata = StandardsEnforcerMetadata()

    assert metadata.baseline_mypy_errors == 0
    assert metadata.baseline_ruff_violations == 0
    assert metadata.current_mypy_errors == 0
    assert metadata.current_ruff_violations == 0
    assert metadata.error_history == []
    assert metadata.loop_iterations == 0
    assert metadata.max_retry_count_per_file == 3
    assert metadata.mechanical_fixes_applied == 0
    assert metadata.fixes_with_rollback == 0
    assert metadata.typed_dicts_generated == 0
    assert metadata.unsolvable_issues_logged == 0
    assert metadata.pytest_collected == 0
    assert metadata.pytest_passed == 0
    assert metadata.pytest_failed == 0
    assert metadata.test_regressions_fixed == 0
    assert metadata.checkpoint_path is None
    assert metadata.backup_manifest_path is None
    assert metadata.unsolvable_issues_path == "UNSOLVABLE_ISSUES.md"


def test_standards_enforcer_metadata_extends_pipeline_metadata() -> None:
    """AC-01.1: StandardsEnforcerMetadata extends PipelineMetadata."""
    from opencode_pipelines.core.models.models import PipelineMetadata

    metadata = StandardsEnforcerMetadata()

    assert isinstance(metadata, PipelineMetadata)
    assert hasattr(metadata, "plan_status")
    assert hasattr(metadata, "implementation_status")
    assert hasattr(metadata, "validation_status")