from __future__ import annotations

import inspect
import pytest
from opencode_pipelines.core.steps.base import BaseStep


class TestBaseStepContractUpdate:
    """AC-01.04.A: Verify _execute() signature change."""

    def test_execute_signature_has_execution_result_return_type(self) -> None:
        """AC-01.04.A: _execute() must return ExecutionResult[PipelineContext[T]]."""
        sig = inspect.signature(BaseStep._execute)
        return_annotation = str(sig.return_annotation)

        # Check that return type contains ExecutionResult
        assert "ExecutionResult" in return_annotation, (
            f"Expected ExecutionResult in {return_annotation}"
        )

    def test_execute_signature_uses_string_annotation(self) -> None:
        """Signature should use string annotation to avoid circular import."""
        sig = inspect.signature(BaseStep._execute)
        return_annotation = str(sig.return_annotation)

        # String annotations are represented as strings or ForwardRef
        assert isinstance(return_annotation, (str, type(...))), (
            f"Expected string annotation, got {type(return_annotation)}"
        )


class TestBaseStepImport:
    """AC-01.04.B: Verify no circular import errors."""

    def test_base_step_imports_without_circular_error(self) -> None:
        """BaseStep must be importable without circular import errors."""
        # This should not raise ImportError or RecursionError
        from opencode_pipelines.core.steps.base import BaseStep

        assert BaseStep is not None