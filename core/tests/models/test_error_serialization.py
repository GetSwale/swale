"""Tests for Error serialization to exclude original_exception from JSON."""

import json

from opencode_pipelines.core.models.error import Error, ErrorCategory, StepError
from opencode_pipelines.core.models.serialization import PipelineJSONEncoder


class TestErrorSerialization:
    """Test that Error objects can be serialized without original_exception."""

    def test_error_serialization_excludes_original_exception(self) -> None:
        """Verify original_exception is not included in JSON output."""
        
        try:
            raise ValueError("Test error message")
        except Exception as e:
            original = e
        
        # Base Error doesn't have step_slug or attempt_count
        error = Error(
            category=ErrorCategory.STEP_EXECUTION_ERROR,
            message="Step failed",
            details={"key": "value"},
            original_exception=original,
        )

        json_str = json.dumps(error, cls=PipelineJSONEncoder)
        parsed = json.loads(json_str)

        # Original exception should NOT be in JSON (can't serialize it anyway)
        assert "original_exception" not in parsed
        
        # But other fields should be present
        assert parsed["category"] == ErrorCategory.STEP_EXECUTION_ERROR.value
        assert parsed["message"] == "Step failed"
        assert parsed["details"]["key"] == "value"

    def test_error_with_none_original_exception(self) -> None:
        """Verify errors without original_exception serialize correctly."""
        
        error = Error(
            category=ErrorCategory.SYSTEM_ERROR,
            message="Validation failed",
            details={"field": "email"},
            original_exception=None,
        )

        json_str = json.dumps(error, cls=PipelineJSONEncoder)
        parsed = json.loads(json_str)

        assert parsed["category"] == ErrorCategory.SYSTEM_ERROR.value
        assert "original_exception" not in parsed

    def test_step_error_serialization(self) -> None:
        """Verify StepError serializes correctly."""
        
        try:
            raise TypeError("Type error")
        except Exception as e:
            original = e
        
        step_error = StepError(
            category=ErrorCategory.STEP_EXECUTION_ERROR,
            step_slug="processing_step",
            message="Processing failed",
            details={"iteration": 3},
            original_exception=original,
        )

        json_str = json.dumps(step_error, cls=PipelineJSONEncoder)
        parsed = json.loads(json_str)

        assert parsed["category"] == ErrorCategory.STEP_EXECUTION_ERROR.value
        assert parsed["step_slug"] == "processing_step"


class TestStepErrorMetadata:
    """Test that StepError captures exception metadata for cross-language access."""

    def test_exception_metadata_in_details(self) -> None:
        """Verify exception type and message are captured in details dict."""
        
        try:
            raise RuntimeError("Custom error")
        except Exception as e:
            original = e
        
        step_error = StepError(
            category=ErrorCategory.STEP_EXECUTION_ERROR,
            step_slug="test_step",
            message="Step failed",
            details={
                "exception_type": type(original).__name__,
                "exception_message": str(original),
            },
            original_exception=original,
        )

        # Check that metadata was captured
        assert "exception_type" in step_error.details
        assert "exception_message" in step_error.details
        assert step_error.details["exception_type"] == "RuntimeError"
        assert step_error.details["exception_message"] == "Custom error"