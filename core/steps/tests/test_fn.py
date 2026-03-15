from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import MagicMock
from opencode_pipelines.core.models.models import PipelineContext
from opencode_pipelines.core.steps.fn import FnStep


class TestFnStepBase:
    """Base test class with helper methods."""

    def _create_mock_context(self):
        """Helper to create a minimal PipelineContext for testing."""
        return PipelineContext(
            runner=MagicMock(), plan=Path("."), run_dir=Path("."), metadata=None
        )


class TestFnStepCreation(TestFnStepBase):
    """AC-01.03.A: Verify FnStep dataclass structure and instantiation."""

    def test_fn_step_has_required_fields(self) -> None:
        """AC-01.03.A: FnStep must have name, slug, fn fields."""
        from opencode_pipelines.core.steps.fn import FnStep

        def dummy_fn(ctx):
            return ctx

        step = FnStep(name="Test", slug="test", fn=dummy_fn)

        assert hasattr(step, "name")
        assert hasattr(step, "slug")
        assert hasattr(step, "fn")
        assert step.name == "Test"
        assert step.slug == "test"

    def test_fn_step_inherits_from_base_step(self) -> None:
        """AC-01.03.A: FnStep must inherit from BaseStep."""
        from opencode_pipelines.core.steps.fn import FnStep
        from opencode_pipelines.core.steps.base import BaseStep

        assert issubclass(FnStep, BaseStep)

    def test_fn_step_execute_returns_execution_result(self) -> None:
        """AC-01.03.A: _execute() must return ExecutionResult[PipelineContext[T]]."""
        from opencode_pipelines.core.steps.fn import FnStep
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        def dummy_fn(ctx):
            return ctx

        step = FnStep(name="Test", slug="test", fn=dummy_fn)
        ctx = self._create_mock_context()

        result = step._execute(ctx)

        assert isinstance(result, ExecutionResult)
        assert result.success is True
        assert result.data is ctx


class TestFnStepErrorHandling(TestFnStepBase):
    """AC-01.03.A: Verify FnStep error handling with StepError."""

    def test_fn_step_catches_exceptions_and_returns_error(self) -> None:
        """FnStep _execute() must catch exceptions and return Error instance."""
        from opencode_pipelines.core.steps.fn import FnStep
        from opencode_pipelines.core.models.execution_result import ExecutionResult

        def failing_fn(ctx):
            raise ValueError("Test error")

        step = FnStep(name="Failing", slug="failing", fn=failing_fn)
        ctx = self._create_mock_context()

        result = step._execute(ctx)

        assert isinstance(result, ExecutionResult)
        assert result.success is False
        assert result.error is not None


class TestFnStepContainsSlug(TestFnStepBase):
    """AC-01.03.A: Verify contains_slug() leaf node behavior."""

    def test_contains_slug_matches_own_slug(self) -> None:
        """FnStep.contains_slug() returns True for own slug."""
        from opencode_pipelines.core.steps.fn import FnStep

        step = FnStep(name="Test", slug="test_slug", fn=lambda ctx: ctx)

        assert step.contains_slug("test_slug") is True

    def test_contains_slug_false_for_other_slugs(self) -> None:
        """FnStep.contains_slug() returns False for other slugs."""
        from opencode_pipelines.core.steps.fn import FnStep

        step = FnStep(name="Test", slug="test_slug", fn=lambda ctx: ctx)

        assert step.contains_slug("other_slug") is False