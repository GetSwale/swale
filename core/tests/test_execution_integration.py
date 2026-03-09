"""Integration tests for fixed exception handling in execution flow."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from opencode_pipelines.core.exceptions import (
    HumanReviewRequired,
    MaxLoopsExceeded,
    NonTestEditsDetected,
    PipelineStop,
)
from opencode_pipelines.core.executor import PipelineExecutor
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.steps import SimpleStep


class TestExecutionWithFixedExceptionHandling:
    """Integration tests to verify exception handling fixes don't break execution."""

    def test_executor_handles_pipeline_stop_correctly(self) -> None:
        """Verify PipelineStop is re-raised after middleware notification."""
        mock_runner = MagicMock()

        executor = PipelineExecutor[object]()

        def failing_step(ctx: PipelineContext) -> PipelineContext:
            raise PipelineStop("Test stop")

        ctx = PipelineContext(
            runner=mock_runner,
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=None,
            dynamic_fields={},
        )

        # Should re-raise PipelineStop
        with pytest.raises(PipelineStop) as exc_info:
            executor.execute(
                SimpleStep(name="test", slug="test_step", fn=failing_step), ctx
            )

        assert str(exc_info.value) == "Test stop"

    def test_executor_handles_runtime_error_correctly(self) -> None:
        """Verify RuntimeError wraps original exception."""
        mock_runner = MagicMock()

        executor = PipelineExecutor[object]()

        def failing_step(ctx: PipelineContext) -> PipelineContext:
            raise ValueError("Original error")

        ctx = PipelineContext(
            runner=mock_runner,
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=None,
            dynamic_fields={},
        )

        # Should wrap in RuntimeError with cause
        with pytest.raises(RuntimeError) as exc_info:
            executor.execute(
                SimpleStep(name="test", slug="test_step", fn=failing_step), ctx
            )

        assert isinstance(exc_info.value.__cause__, ValueError)
        assert "Original error" in str(exc_info.value)

    def test_executor_handles_max_loops_exceeded(self) -> None:
        """Verify MaxLoopsExceeded is re-raised after middleware notification."""
        mock_runner = MagicMock()

        executor = PipelineExecutor[object]()

        def failing_step(ctx: PipelineContext) -> PipelineContext:
            raise MaxLoopsExceeded("Max loops reached")

        ctx = PipelineContext(
            runner=mock_runner,
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=None,
            dynamic_fields={},
        )

        # Should re-raise MaxLoopsExceeded
        with pytest.raises(MaxLoopsExceeded) as exc_info:
            executor.execute(
                SimpleStep(name="test", slug="test_step", fn=failing_step), ctx
            )

        assert str(exc_info.value) == "Max loops reached"

    def test_executor_handles_human_review_required(self) -> None:
        """Verify HumanReviewRequired is re-raised after middleware notification."""
        mock_runner = MagicMock()

        executor = PipelineExecutor[object]()

        def failing_step(ctx: PipelineContext) -> PipelineContext:
            raise HumanReviewRequired("Human review needed")

        ctx = PipelineContext(
            runner=mock_runner,
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=None,
            dynamic_fields={},
        )

        # Should re-raise HumanReviewRequired
        with pytest.raises(HumanReviewRequired) as exc_info:
            executor.execute(
                SimpleStep(name="test", slug="test_step", fn=failing_step), ctx
            )

        assert str(exc_info.value) == "Human review needed"

    def test_executor_handles_non_test_edits_detected(self) -> None:
        """Verify NonTestEditsDetected is re-raised after middleware notification."""
        mock_runner = MagicMock()

        executor = PipelineExecutor[object]()

        def failing_step(ctx: PipelineContext) -> PipelineContext:
            raise NonTestEditsDetected("Unexpected edits detected")

        ctx = PipelineContext(
            runner=mock_runner,
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=None,
            dynamic_fields={},
        )

        # Should re-raise NonTestEditsDetected
        with pytest.raises(NonTestEditsDetected) as exc_info:
            executor.execute(
                SimpleStep(name="test", slug="test_step", fn=failing_step), ctx
            )

        assert str(exc_info.value) == "Unexpected edits detected"


class TestMiddlewareExceptionHandling:
    """Tests to verify middleware errors don't break execution."""

    def test_middleware_exception_handling(self) -> None:
        """Verify middleware errors are logged but don't break execution."""
        from opencode_pipelines.core.execution.middleware import (
            ExecutionMiddleware,
            MiddlewareChain,
        )

        class FailingMiddleware(ExecutionMiddleware[object]):
            def on_exception(
                self, step: object | None, ctx: PipelineContext[object], exception: Exception
            ) -> None:
                raise AttributeError("Middleware error")

        chain = MiddlewareChain([FailingMiddleware()])
        mock_runner = MagicMock()
        step = SimpleStep(name="test", slug="test_step", fn=lambda ctx: ctx)
        ctx = PipelineContext[object](
            runner=mock_runner,
            plan=Path("/tmp/test.md"),
            run_dir=Path("/tmp/run"),
            metadata=None,
            dynamic_fields={},
        )

        # Should not raise - middleware errors should be logged and ignored
        try:
            chain.on_exception(step, ctx, ValueError("Test"))
        except Exception as e:
            pytest.fail(f"Middleware error should not propagate: {e}")


def test_checkpoint_middleware_type_compatibility() -> None:
    """Verify CheckpointMiddleware type conversions work correctly."""
    from opencode_pipelines.core.checkpoint import (
        extract_loop_counters_from_context,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_runner = MagicMock()
    ctx = PipelineContext[object](
        runner=mock_runner,
        plan=Path("/tmp/test.md"),
        run_dir=Path("/tmp/run"),
        metadata=None,
        dynamic_fields={"iteration_1": 5},
    )

    loop_counters = extract_loop_counters_from_context(ctx)

    # Should be able to pass to checkpoint without type errors
    assert isinstance(loop_counters, dict)