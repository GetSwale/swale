# Test file for SimpleStep execution

"""Unit tests for SimpleStep class."""

import pytest
from dataclasses import dataclass, field
from typing import Optional, Any

from opencode_pipelines.core.steps import SimpleStep
from opencode_pipelines.core.models import PipelineContext


@dataclass(frozen=False)
class MockPipelineContext(PipelineContext):
    """Mock PipelineContext for testing with additional test-specific fields."""

    # Additional test-specific fields using Any to allow mock flexibility
    total_loops: int = 0
    test_exit_code: Optional[int] = None
    plan_status: str = "DRAFT"
    implementation_status: str = "NOT_STARTED"
    validation_status: str = "NOT_STARTED"
    dynamic_fields: dict[str, Any] = field(default_factory=dict)
    data_root: Any = None
    strategic_max_loops: int = 2
    tactical_max_loops: int = 3
    analysis_file: Any = None
    ignored_paths: list[str] = field(default_factory=list)
    unit_log_override: Any = None
    kernel_log_override: Any = None

    def __init__(self, **kwargs):
        """Initialize with support for arbitrary kwargs to allow dynamic attributes.

        This enables the test pattern of reconstructing contexts with additional
        fields like loop iteration counters via type(ctx)(**{**ctx.__dict__, ...}).
        """
        # Extract known PipelineContext fields
        runner = kwargs.pop('runner', None)
        php_file = kwargs.pop('php_file', "test.php")
        rel_path = kwargs.pop('rel_path', "test.php")
        rel_noext = kwargs.pop('rel_noext', "test")
        plan = kwargs.pop('plan', "plan.md")
        run_dir = kwargs.pop('run_dir', "/tmp/run")
        start_at = kwargs.pop('start_at', None)
        force = kwargs.pop('force', False)
        gating = kwargs.pop('gating', None)

        # Initialize base class first
        super().__init__(
            runner=runner,
            php_file=php_file,
            rel_path=rel_path,
            rel_noext=rel_noext,
            plan=plan,
            run_dir=run_dir,
            start_at=start_at,
            force=force,
            gating=gating,
        )

        # Set MockPipelineContext-specific fields
        self.total_loops = kwargs.pop('total_loops', 0)
        self.test_exit_code = kwargs.pop('test_exit_code', None)
        self.plan_status = kwargs.pop('plan_status', "DRAFT")
        self.implementation_status = kwargs.pop('implementation_status', "NOT_STARTED")
        self.validation_status = kwargs.pop('validation_status', "NOT_STARTED")
        self.dynamic_fields = kwargs.pop('dynamic_fields', {})
        self.data_root = kwargs.pop('data_root', None)
        self.strategic_max_loops = kwargs.pop('strategic_max_loops', 2)
        self.tactical_max_loops = kwargs.pop('tactical_max_loops', 3)
        self.analysis_file = kwargs.pop('analysis_file', None)
        self.ignored_paths = kwargs.pop('ignored_paths', [])
        self.unit_log_override = kwargs.pop('unit_log_override', None)
        self.kernel_log_override = kwargs.pop('kernel_log_override', None)

        # Set any additional dynamic attributes (like loop iteration counters)
        for key, value in kwargs.items():
            object.__setattr__(self, key, value)


class TestSimpleStepExecution:
    """Tests for SimpleStep execution."""

    def test_simplestep_run(self) -> None:
        """Verify SimpleStep executes function correctly."""
        executed = []

        def step_fn(ctx):
            executed.append("executed")
            return ctx

        ctx = MockPipelineContext()
        step = SimpleStep(name="Test", slug="test", fn=step_fn)
        result = step._execute(ctx)

        assert result is ctx, "run() should return context"
        assert len(executed) == 1, "Function should be called once"

    def test_simplestep_should_run_default(self) -> None:
        """Test that should_run defaults to True."""
        step: SimpleStep = SimpleStep(name="Test", slug="test", fn=lambda c: c)
        ctx = MockPipelineContext()
        assert step.should_run(ctx) is True

    def test_simplestep_should_run_override(self) -> None:
        """Test custom should_run override in subclass."""
        class CustomStep(SimpleStep):
            def should_run(self, ctx: PipelineContext[Any]) -> bool:
                return ctx.total_loops > 0

        step: CustomStep = CustomStep(name="Custom", slug="custom", fn=lambda c: c)

        # Should not run when total_loops == 0
        ctx1 = MockPipelineContext(total_loops=0)
        assert step.should_run(ctx1) is False

        # Should run when total_loops > 0
        ctx2 = MockPipelineContext(total_loops=1)
        assert step.should_run(ctx2) is True


class TestSimpleStepSlugContainment:
    """Tests for SimpleStep contains_slug functionality."""

    def test_simplestep_contains_own_slug(self) -> None:
        """Test that SimpleStep contains its own slug."""
        step: SimpleStep = SimpleStep(name="Test", slug="test-slug", fn=lambda c: c)
        assert step.contains_slug("test-slug") is True

    def test_simplestep_contains_child_slugs(self) -> None:
        """Test that SimpleStep contains its child slugs."""
        step: SimpleStep = SimpleStep(
            name="Test",
            slug="parent",
            fn=lambda c: c,
            child_slugs=["child-1", "child-2"]
        )
        assert step.contains_slug("child-1") is True
        assert step.contains_slug("child-2") is True

    def test_simplestep_does_not_contain_other_slugs(self) -> None:
        """Test that SimpleStep doesn't contain unrelated slugs."""
        step: SimpleStep = SimpleStep(name="Test", slug="test", fn=lambda c: c)
        assert step.contains_slug("other-slug") is False
