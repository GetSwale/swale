from __future__ import annotations

import pytest
from opencode_pipelines.core.models.error import ErrorCategory, Error, StepError


class TestErrorCategoryEnum:
    """AC-01.02.A: Verify ErrorCategory enum structure and values."""

    def test_system_error_value(self) -> None:
        """AC-01.02.A: SYSTEM_ERROR category has correct string value."""
        assert ErrorCategory.SYSTEM_ERROR.value == "system_error"

    def test_max_retries_exceeded_value(self) -> None:
        """AC-01.02.A: MAX_RETRIES_EXCEEDED category has correct string value."""
        assert ErrorCategory.MAX_RETRIES_EXCEEDED.value == "max_retries_exceeded"

    def test_step_validation_error_value(self) -> None:
        """AC-01.02.A: STEP_VALIDATION_ERROR category has namespaced value."""
        assert ErrorCategory.STEP_VALIDATION_ERROR.value == "step.validation_error"

    def test_step_execution_error_value(self) -> None:
        """AC-01.02.A: STEP_EXECUTION_ERROR category has namespaced value."""
        assert ErrorCategory.STEP_EXECUTION_ERROR.value == "step.execution_error"

    def test_pipeline_config_error_value(self) -> None:
        """AC-01.02.A: PIPELINE_CONFIG_ERROR category has namespaced value."""
        assert ErrorCategory.PIPELINE_CONFIG_ERROR.value == "pipeline.config_error"

    def test_pipeline_validation_error_value(self) -> None:
        """AC-01.02.A: PIPELINE_VALIDATION_ERROR category has namespaced value."""
        assert ErrorCategory.PIPELINE_VALIDATION_ERROR.value == "pipeline.validation_error"

    def test_all_categories_have_string_values(self) -> None:
        """All categories must have string values for JSON serialization."""
        for category in ErrorCategory:
            assert isinstance(category.value, str)
            assert len(category.value) > 0


class TestBaseErrorClass:
    """AC-01.02.B: Verify base Error dataclass structure and behavior."""

    def test_error_has_required_fields(self) -> None:
        """AC-01.02.B: Error must have category, message, details fields."""
        error = Error(
            category=ErrorCategory.SYSTEM_ERROR,
            message="test message",
            details={"key": "value"}
        )

        assert error.category == ErrorCategory.SYSTEM_ERROR
        assert error.message == "test message"
        assert error.details == {"key": "value"}

    def test_error_details_default_empty_dict(self) -> None:
        """Error details defaults to empty dict when not provided."""
        error = Error(category=ErrorCategory.SYSTEM_ERROR, message="test")
        assert error.details == {}

    def test_error_is_frozen(self) -> None:
        """AC-01.02.B: Error must be frozen (immutable)."""
        error = Error(
            category=ErrorCategory.SYSTEM_ERROR,
            message="test"
        )

        # Frozen dataclasses raise AttributeError on direct mutation
        with pytest.raises(AttributeError):
            error.message = "new message"


class TestStepErrorExtension:
    """AC-01.02.C: Verify StepError extends Error correctly."""

    def test_step_error_has_additional_fields(self) -> None:
        """AC-01.02.C: StepError must have step_slug and attempt_count fields."""
        error = StepError(
            category=ErrorCategory.STEP_VALIDATION_ERROR,
            message="validation failed",
            step_slug="implement",
            attempt_count=3
        )

        assert error.category == ErrorCategory.STEP_VALIDATION_ERROR
        assert error.message == "validation failed"
        assert error.step_slug == "implement"
        assert error.attempt_count == 3

    def test_step_error_defaults(self) -> None:
        """StepError step_slug defaults to None, attempt_count to 1."""
        error = StepError(
            category=ErrorCategory.STEP_EXECUTION_ERROR,
            message="execution failed"
        )

        assert error.step_slug is None
        assert error.attempt_count == 1

    def test_step_error_inherits_from_error(self) -> None:
        """StepError must be instance of Error."""
        error = StepError(
            category=ErrorCategory.SYSTEM_ERROR,
            message="test"
        )

        assert isinstance(error, Error)

    def test_step_error_is_frozen(self) -> None:
        """AC-01.02.C: StepError must inherit frozen immutability."""
        error = StepError(
            category=ErrorCategory.SYSTEM_ERROR,
            message="test"
        )

        with pytest.raises(AttributeError):
            error.attempt_count = 5