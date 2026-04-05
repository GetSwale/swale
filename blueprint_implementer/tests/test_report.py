"""Tests for ReportStep migration."""

import inspect
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from opencode_pipelines.blueprint_implementer.models import BlueprintImplementerMetadata
from opencode_pipelines.blueprint_implementer.steps.report import ReportStep
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.models.error import ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult


class TestReportStepMigration:
    """AC-04.A-C: Tests for ReportStep migration with unique signature change."""

    @pytest.fixture
    def mock_runner(self) -> MagicMock:
        """Create a mock CommandRunnerProtocol."""
        return MagicMock()

    @pytest.fixture
    def mock_plan(self) -> Path:
        """Create a mock plan path."""
        return Path("/tmp/test.md")

    @pytest.fixture
    def mock_run_dir(self) -> Path:
        """Create a mock run directory path."""
        return Path("/tmp/run")

    @pytest.fixture
    def pipeline_context(
        self, mock_runner: MagicMock, mock_plan: Path, mock_run_dir: Path
    ) -> PipelineContext[BlueprintImplementerMetadata]:
        """Create a PipelineContext with BlueprintImplementerMetadata."""
        return PipelineContext(
            runner=mock_runner,
            plan=mock_plan,
            run_dir=mock_run_dir,
            metadata=BlueprintImplementerMetadata(),
        )

    def test_inherits_from_base_step(self) -> None:
        """AC-04.A: Verify ReportStep inherits from BaseStep."""
        step = ReportStep()
        from opencode_pipelines.core.steps.base import BaseStep

        assert isinstance(step, BaseStep), "Must inherit from BaseStep"

    def test_contains_slug_method_exists(self) -> None:
        """AC-04.A: Verify contains_slug method exists."""
        step = ReportStep()
        assert hasattr(step, "contains_slug"), "contains_slug method must exist"

    def test_execute_signature_changed_no_metadata_parameter(self) -> None:
        """AC-04.A: Verify _execute has single ctx parameter (metadata extracted from ctx)."""
        step = ReportStep()
        sig = inspect.signature(step._execute)
        params = list(sig.parameters.keys())
        assert "ctx" in params, "_execute must have ctx parameter"
        assert "metadata" not in params, (
            "_execute must NOT have metadata parameter (extracted from ctx)"
        )

    def test_execute_returns_execution_result(
        self, pipeline_context: PipelineContext[BlueprintImplementerMetadata]
    ) -> None:
        """AC-04.B: Verify _execute returns ExecutionResult."""
        step = ReportStep()
        result = step._execute(pipeline_context)
        assert isinstance(result, ExecutionResult), (
            "_execute must return ExecutionResult"
        )

    def test_error_uses_error_instance_not_string(
        self, pipeline_context: PipelineContext[BlueprintImplementerMetadata]
    ) -> None:
        """AC-04.B: Verify errors use Error instances with categories."""
        step = ReportStep()
        result = step._execute(pipeline_context)
        assert isinstance(result, ExecutionResult), "Must return ExecutionResult"
        if not result.success and result.error:
            assert hasattr(result.error, "category"), (
                "Error must have category attribute"
            )
            assert isinstance(result.error.category, ErrorCategory), (
                "Category must be ErrorCategory enum"
            )

    def test_contains_slug_true(self) -> None:
        """Verify contains_slug returns True for matching slug."""
        step = ReportStep(slug="report")
        assert step.contains_slug("report"), "Should return True for matching slug"

    def test_contains_slug_false(self) -> None:
        """Verify contains_slug returns False for non-matching slug."""
        step = ReportStep(slug="other")
        assert not step.contains_slug("report"), (
            "Should return False for non-matching slug"
        )
