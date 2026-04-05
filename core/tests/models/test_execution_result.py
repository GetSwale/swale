from __future__ import annotations

from dataclasses import replace as dc_replace
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from opencode_pipelines.core.models.execution_result import ExecutionResult

from opencode_pipelines.core.models.metadata import ResultMetadata


class TestExecutionResultCreation:
    """AC-01.01.A: Verify ExecutionResult dataclass structure."""

    def test_execution_result_has_required_fields(self) -> None:
        """AC-01.01.A: ExecutionResult must have success, data, error, metadata fields."""
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        result = ExecutionResult(success=True, data="test_data")

        assert hasattr(result, "success")
        assert hasattr(result, "data")
        assert hasattr(result, "error")
        assert hasattr(result, "metadata")
        assert result.success is True
        assert result.data == "test_data"

    def test_execution_result_is_frozen(self) -> None:
        """AC-01.01.A: ExecutionResult must be frozen (immutable)."""
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        result = ExecutionResult(success=True, data="test")

        # Frozen dataclasses raise AttributeError on direct mutation
        with pytest.raises(AttributeError):
            # mypy knows this is read-only, but at runtime it raises AttributeError
            result.success = False  # type: ignore[misc]

    def test_execution_result_replace_creates_new_instance(self) -> None:
        """AC-01.01.A: dataclasses.replace() must create new instance without mutating original."""
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        original: ExecutionResult[str] = ExecutionResult(success=True, data="original")
        modified: ExecutionResult[str] = dc_replace(
            original, success=False, data="modified"
        )

        # Original should be unchanged (frozen)
        assert original.success is True
        assert original.data == "original"

        # New instance should have updated values
        assert modified.success is False
        assert modified.data == "modified"


class TestExecutionResultShouldRetry:
    """AC-01.01.B: Verify should_retry property behavior."""

    def test_should_retry_false_when_success(self) -> None:
        """should_retry returns False when step succeeded."""
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        result = ExecutionResult(success=True, data="test")
        assert result.should_retry is False

    def test_should_retry_false_without_retryable_flag(self) -> None:
        """should_retry returns False when metadata has no retryable flag."""
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        result: ExecutionResult[str] = ExecutionResult(success=False, error=None)
        assert result.should_retry is False

    def test_should_retry_true_with_retryable_flag(self) -> None:
        """AC-01.01.B: should_retry returns True when metadata.retryable=True."""
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        metadata = ResultMetadata.from_dict({"retryable": True})
        result: ExecutionResult[str] = ExecutionResult(
            success=False, error=None, metadata=metadata
        )
        assert result.should_retry is True

    def test_should_retry_false_with_explicit_non_retryable(self) -> None:
        """should_retry returns False when metadata.retryable=False."""
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        metadata = ResultMetadata.from_dict({"retryable": False})
        result: ExecutionResult[str] = ExecutionResult(
            success=False, error=None, metadata=metadata
        )
        assert result.should_retry is False
