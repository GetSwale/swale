"""Tests for SortByDependencies migration."""

from pathlib import Path

import pytest

from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
    SortByDependencies,
)
from opencode_pipelines.core.models.error import ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult


class TestSortByDependenciesMigration:
    """AC-03.A-C: Tests for SortByDependencies migration."""

    def test_inherits_from_base_step(self) -> None:
        """AC-03.A: Verify SortByDependencies inherits from BaseStep."""
        step = SortByDependencies()
        from opencode_pipelines.core.steps.base import BaseStep

        assert isinstance(step, BaseStep), "Must inherit from BaseStep"

    def test_contains_slug_method_exists(self) -> None:
        """AC-03.A: Verify contains_slug method exists."""
        step = SortByDependencies()
        assert hasattr(step, "contains_slug"), "contains_slug method must exist"

    def test_contains_slug_matches_own_slug(self) -> None:
        """AC-03.A: Verify contains_slug returns True for matching slug."""
        step = SortByDependencies()
        assert step.contains_slug("sort_dependencies") is True

    def test_contains_slug_different_slug(self) -> None:
        """AC-03.A: Verify contains_slug returns False for non-matching slug."""
        step = SortByDependencies()
        assert step.contains_slug("other_step") is False

    def test_execute_returns_execution_result_with_list_type(self) -> None:
        """AC-03.B: Verify _execute returns ExecutionResult[list[tuple[str, Path]]]."""
        step = SortByDependencies()
        result = step._execute(None)  # type: ignore[arg-type]
        assert isinstance(result, ExecutionResult), "_execute must return ExecutionResult"

    def test_execute_returns_error_when_no_blueprints(self) -> None:
        """AC-03.B: Verify _execute returns error when blueprints not provided."""
        step = SortByDependencies()
        result = step._execute(None)  # type: ignore[arg-type]
        assert result.success is False
        assert result.error is not None
        assert result.error.category == ErrorCategory.STEP_VALIDATION_ERROR