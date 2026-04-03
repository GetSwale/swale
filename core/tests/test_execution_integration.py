"""Integration tests for functional error handling in execution flow."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.models import PipelineMetadata
from opencode_pipelines.core.steps.fn import FnStep


class TestExecutionWithFunctionalErrorHandling:
    """Integration tests to verify functional error handling works correctly."""

    @pytest.fixture
    def mock_context(self, tmp_path: Path) -> PipelineContext[PipelineMetadata]:
        """Create a minimal context with proper metadata for testing."""

        return PipelineContext(
            runner=MagicMock(),
            plan=tmp_path / "test.md",
            run_dir=tmp_path / "run",
            metadata=PipelineMetadata(),
            dynamic_fields={},
        )

    def test_executor_handles_exception_with_original_exception(
        self, tmp_path: Path
    ) -> None:
        """Verify exceptions are captured with original_exception for isinstance() checks."""
        from opencode_pipelines.core.steps.fn import FnStep

        def failing_step(
            ctx: PipelineContext[PipelineMetadata],
        ) -> PipelineContext[PipelineMetadata]:
            raise ValueError("Test error")

        ctx = PipelineContext[PipelineMetadata](
            runner=MagicMock(),
            plan=tmp_path / "test.md",
            run_dir=tmp_path / "run",
            metadata=PipelineMetadata(),
            dynamic_fields={},
        )

        # FnStep catches the exception and returns ExecutionResult(success=False)
        step = FnStep(name="test", slug="test_step", fn=failing_step)
        result = step._execute(ctx)

        # Verify execution captured error with original_exception
        assert not result.success, "Result should be failed"
        assert result.error is not None, "Error should be present"
        assert result.error.original_exception is not None, (
            "Original exception should be stored"
        )
        assert isinstance(result.error.original_exception, ValueError), (
            "Should be ValueError"
        )

    def test_executor_handles_runtime_error_with_metadata(self, tmp_path: Path) -> None:
        """Verify exceptions include metadata for cross-language access."""
        from opencode_pipelines.core.steps.fn import FnStep

        def failing_step(
            ctx: PipelineContext[PipelineMetadata],
        ) -> PipelineContext[PipelineMetadata]:
            raise TypeError("Original error")

        ctx = PipelineContext[PipelineMetadata](
            runner=MagicMock(),
            plan=tmp_path / "test.md",
            run_dir=tmp_path / "run",
            metadata=PipelineMetadata(),
            dynamic_fields={},
        )

        step = FnStep(name="test", slug="test_step", fn=failing_step)
        result = step._execute(ctx)

        # Verify error has metadata for cross-language access
        assert not result.success
        assert result.error is not None
        assert "exception_type" in result.error.details, (
            "Exception type should be in details"
        )
        assert "exception_message" in result.error.details, (
            "Exception message should be in details"
        )


class TestMiddlewareExceptionHandling:
    """Tests to verify middleware errors don't break execution."""

    def test_middleware_exception_handling(self, tmp_path: Path) -> None:
        """Verify middleware errors are logged but don't break execution."""
        from opencode_pipelines.core.execution.middleware import (
            ExecutionMiddleware,
            MiddlewareChain,
        )

        class FailingMiddleware(ExecutionMiddleware[PipelineMetadata]):
            def on_exception(
                self,
                step: object | None,
                ctx: PipelineContext[PipelineMetadata],
                exception: Exception,
            ) -> None:
                raise AttributeError("Middleware error")

        chain: MiddlewareChain[PipelineMetadata] = MiddlewareChain(
            [FailingMiddleware()]
        )
        mock_runner = MagicMock()
        step: FnStep[PipelineMetadata] = FnStep(
            name="test", slug="test_step", fn=lambda ctx: ctx
        )
        ctx = PipelineContext[PipelineMetadata](
            runner=mock_runner,
            plan=tmp_path / "test.md",
            run_dir=tmp_path / "run",
            metadata=PipelineMetadata(),
            dynamic_fields={},
        )

        # Should not raise - middleware errors should be logged and ignored
        try:
            chain.on_exception(step, ctx, ValueError("Test"))
        except Exception as e:
            pytest.fail(f"Middleware error should not propagate: {e}")


def test_checkpoint_middleware_type_compatibility(tmp_path: Path) -> None:
    """Verify CheckpointMiddleware type conversions work correctly."""
    from opencode_pipelines.core.utils.checkpoint_utils import (
        extract_loop_counters_from_context,
    )

    mock_runner = MagicMock()
    ctx = PipelineContext[PipelineMetadata](
        runner=mock_runner,
        plan=tmp_path / "test.md",
        run_dir=tmp_path / "run",
        metadata=PipelineMetadata(),
        dynamic_fields={"iteration_1": 5},
    )

    loop_counters = extract_loop_counters_from_context(ctx)

    # Should be able to pass to checkpoint without type errors
    assert isinstance(loop_counters, dict)
