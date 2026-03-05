# Test file for SimpleStep execution

"""Unit tests for SimpleStep class."""

from __future__ import annotations

import pytest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from opencode_pipelines.core.steps import SimpleStep
from opencode_pipelines.core.models import PipelineContext


@dataclass(frozen=False)
class MockPipelineContext(PipelineContext["MockPipelineContext"]):
    """Mock PipelineContext for testing with additional test-specific fields.

    This class extends PipelineContext to provide test-specific fields while maintaining
    proper type safety through generic parameterization.
    """

    total_loops: int = 0
    test_exit_code: Optional[int] = None
    plan_status: str = "DRAFT"
    implementation_status: str = "NOT_STARTED"
    validation_status: str = "NOT_STARTED"
    dynamic_fields: dict[str, str] = field(default_factory=dict)
    strategic_max_loops: int = 2
    tactical_max_loops: int = 3
    analysis_file: Optional[str] = None
    ignored_paths: list[str] = field(default_factory=list)
    unit_log_override: Optional[str] = None
    kernel_log_override: Optional[str] = None

    def __init__(
        self,
        total_loops: int = 0,
        test_exit_code: Optional[int] = None,
        plan_status: str = "DRAFT",
        implementation_status: str = "NOT_STARTED",
        validation_status: str = "NOT_STARTED",
        dynamic_fields: Optional[dict[str, str]] = None,
        strategic_max_loops: int = 2,
        tactical_max_loops: int = 3,
        analysis_file: Optional[str] = None,
        ignored_paths: Optional[list[str]] = None,
        unit_log_override: Optional[str] = None,
        kernel_log_override: Optional[str] = None,
        **extra_kwargs: object,
    ) -> None:
        """Initialize with support for arbitrary kwargs to allow dynamic attributes.

        This enables the test pattern of reconstructing contexts with additional
        fields like loop iteration counters via type(ctx)(**{**ctx.__dict__, ...}).
        """
        from opencode_pipelines.core.tests.conftest import MockCommandRunner
        
        runner = MockCommandRunner()
        
        super().__init__(
            runner=runner,
            php_file=Path("test.php"),
            rel_path="test.php",
            rel_noext="test",
            plan=Path("plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            gating=None,
        )

        self.total_loops = total_loops
        self.test_exit_code = test_exit_code
        self.plan_status = plan_status
        self.implementation_status = implementation_status
        self.validation_status = validation_status
        self.dynamic_fields = dynamic_fields if dynamic_fields is not None else {}
        self.strategic_max_loops = strategic_max_loops
        self.tactical_max_loops = tactical_max_loops
        self.analysis_file = analysis_file
        self.ignored_paths = ignored_paths if ignored_paths is not None else []
        self.unit_log_override = unit_log_override
        self.kernel_log_override = kernel_log_override

        for _key, _value in extra_kwargs.items():
            object.__setattr__(self, _key, _value)


class TestSimpleStepExecution:
    """Tests for SimpleStep execution."""

    def test_simplestep_run(self) -> None:
        """Verify SimpleStep executes function correctly."""
        executed: list[str] = []

        from opencode_pipelines.core.models import PipelineContext
        
        def step_fn(ctx: PipelineContext[MockPipelineContext]) -> PipelineContext[MockPipelineContext]:
            executed.append("executed")
            return ctx

        ctx = MockPipelineContext()
        step: SimpleStep[MockPipelineContext] = SimpleStep(name="Test", slug="test", fn=step_fn)
        result = step._execute(ctx)

        assert result is ctx, "run() should return context"
        assert len(executed) == 1, "Function should be called once"

    def test_simplestep_should_run_default(self) -> None:
        """Test that should_run defaults to True."""
        from opencode_pipelines.core.models import PipelineContext
        
        def identity_fn(ctx: PipelineContext[MockPipelineContext]) -> PipelineContext[MockPipelineContext]:
            return ctx

        step: SimpleStep[MockPipelineContext] = SimpleStep(name="Test", slug="test", fn=identity_fn)
        ctx = MockPipelineContext()
        assert step.should_run(ctx) is True

    def test_simplestep_should_run_override(self) -> None:
        """Test custom should_run override in subclass."""
        from opencode_pipelines.core.models import PipelineContext
        
        class CustomStep(SimpleStep[MockPipelineContext]):
            def should_run(self, ctx: PipelineContext[MockPipelineContext]) -> bool:
                return ctx.total_loops > 0

        def identity_fn(ctx: PipelineContext[MockPipelineContext]) -> PipelineContext[MockPipelineContext]:
            return ctx

        step = CustomStep(name="Custom", slug="custom", fn=identity_fn)

        ctx1 = MockPipelineContext(total_loops=0)
        assert step.should_run(ctx1) is False

        ctx2 = MockPipelineContext(total_loops=1)
        assert step.should_run(ctx2) is True


class TestSimpleStepSlugContainment:
    """Tests for SimpleStep contains_slug functionality."""

    def test_simplestep_contains_own_slug(self) -> None:
        """Test that SimpleStep contains its own slug."""
        from opencode_pipelines.core.models import PipelineContext
        
        def identity_fn(ctx: PipelineContext[MockPipelineContext]) -> PipelineContext[MockPipelineContext]:
            return ctx

        step: SimpleStep[MockPipelineContext] = SimpleStep(name="Test", slug="test-slug", fn=identity_fn)
        assert step.contains_slug("test-slug") is True

    def test_simplestep_contains_child_slugs(self) -> None:
        """Test that SimpleStep contains its child slugs."""
        from opencode_pipelines.core.models import PipelineContext
        
        def identity_fn(ctx: PipelineContext[MockPipelineContext]) -> PipelineContext[MockPipelineContext]:
            return ctx

        step: SimpleStep[MockPipelineContext] = SimpleStep(
            name="Test",
            slug="parent",
            fn=identity_fn,
            child_slugs=["child-1", "child-2"]
        )
        assert step.contains_slug("child-1") is True
        assert step.contains_slug("child-2") is True

    def test_simplestep_does_not_contain_other_slugs(self) -> None:
        """Test that SimpleStep doesn't contain unrelated slugs."""
        from opencode_pipelines.core.models import PipelineContext
        
        def identity_fn(ctx: PipelineContext[MockPipelineContext]) -> PipelineContext[MockPipelineContext]:
            return ctx

        step: SimpleStep[MockPipelineContext] = SimpleStep(name="Test", slug="test", fn=identity_fn)
        assert step.contains_slug("other-slug") is False
