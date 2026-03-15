"""Tests for DiscoverBlueprints migration."""

from pathlib import Path

import pytest

from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
    DiscoverBlueprints,
)
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult


class TestDiscoverBlueprintsMigration:
    """AC-01.A-C: Tests for DiscoverBlueprints migration."""

    def test_inherits_from_base_step(self) -> None:
        """AC-01.A: Verify DiscoverBlueprints inherits from BaseStep."""
        step = DiscoverBlueprints()
        from opencode_pipelines.core.steps.base import BaseStep

        assert isinstance(step, BaseStep), "Must inherit from BaseStep"

    def test_contains_slug_method_exists(self) -> None:
        """AC-01.A: Verify contains_slug method exists."""
        step = DiscoverBlueprints()
        assert hasattr(step, "contains_slug"), "contains_slug method must exist"
        result = step.contains_slug("discover_blueprints")
        assert result is True, "Slug matching should work"

    def test_contains_slug_method_wrong_slug(self) -> None:
        """AC-01.A: Verify contains_slug returns False for non-matching slug."""
        step = DiscoverBlueprints()
        result = step.contains_slug("wrong_slug")
        assert result is False, "Non-matching slug should return False"

    def test_execute_returns_execution_result(self) -> None:
        """AC-01.B: Verify _execute returns ExecutionResult."""
        from opencode_pipelines.blueprint_implementer.models import (
            BlueprintImplementerMetadata,
        )
        from opencode_pipelines.core.models.models import PipelineContext

        step = DiscoverBlueprints()
        ctx = PipelineContext(
            runner=None,
            plan=Path("/tmp"),
            run_dir=Path("/tmp"),
            metadata=BlueprintImplementerMetadata(),
        )

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "_execute must return ExecutionResult"

    def test_error_uses_error_instance_not_string(self) -> None:
        """AC-01.B: Verify errors use Error instances with categories."""
        from opencode_pipelines.blueprint_implementer.models import (
            BlueprintImplementerMetadata,
        )
        from opencode_pipelines.core.models.models import PipelineContext

        step = DiscoverBlueprints()
        ctx = PipelineContext(
            runner=None,
            plan=Path("/tmp"),
            run_dir=Path("/tmp"),
            metadata=BlueprintImplementerMetadata(),
        )

        result = step._execute(ctx)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(
                result.error, "category"
            ), "Error must have category attribute"
            assert isinstance(
                result.error.category, ErrorCategory
            ), "Category must be ErrorCategory enum"