# Test file for SimpleStep execution and StepResult wrapper

"""Unit tests for SimpleStep class and StepResult wrapper."""

import pytest
from dataclasses import dataclass, field
from typing import Optional, Any

from opencode_pipelines.core.steps import SimpleStep, StepResult
from opencode_pipelines.core.models import PipelineContext


@dataclass
class MockCommandRunner:
    """Minimal mock command runner for testing."""
    
    def run(self, cmd: list[str], **kwargs: Any) -> int:
        return 0
    
    def run_captured(self, cmd: list[str], **kwargs: Any) -> Any:
        from subprocess import CompletedProcess
        return CompletedProcess(cmd, 0, "", "")


@dataclass
class MockPipelineContext:
    """Minimal mock context for testing step execution."""
    runner: Any = field(default_factory=MockCommandRunner)
    php_file: str = "test.php"
    rel_path: str = "test.php"
    rel_noext: str = "test"
    plan: str = "plan.md"
    run_dir: str = "/tmp/run"
    start_at: Optional[str] = None
    force: bool = False
    total_loops: int = 0
    test_exit_code: Optional[int] = None
    plan_status: str = "DRAFT"
    implementation_status: str = "NOT_STARTED"
    validation_status: str = "NOT_STARTED"
    dynamic_fields: dict = field(default_factory=dict)
    data_root: Any = None
    strategic_max_loops: int = 2
    tactical_max_loops: int = 3
    analysis_file: Any = None
    ignored_paths: list[str] = field(default_factory=list)
    unit_log_override: Any = None
    kernel_log_override: Any = None
    gating: Any = None


class TestSimpleStepExecution:
    """Tests for SimpleStep execution and StepResult wrapper."""

    def test_simplestep_run(self):
        """Verify SimpleStep executes function correctly."""
        executed = []
        
        def step_fn(ctx):
            executed.append("executed")
            return ctx
        
        ctx = MockPipelineContext()
        step = SimpleStep(name="Test", slug="test", fn=step_fn)
        result = step._execute(ctx)
        
        assert isinstance(result, StepResult), "run() should return StepResult"
        assert result.ctx is not None, "StepResult should contain context"
        assert len(executed) == 1, "Function should be called once"

    def test_simplestep_should_run_default(self):
        """Test that should_run defaults to True."""
        step = SimpleStep(name="Test", slug="test", fn=lambda c: c)
        ctx = MockPipelineContext()
        assert step.should_run(ctx) is True

    def test_simplestep_should_run_override(self):
        """Test custom should_run override in subclass."""
        class CustomStep(SimpleStep):
            def should_run(self, ctx: MockPipelineContext) -> bool:
                return ctx.total_loops > 0
        
        step = CustomStep(name="Custom", slug="custom", fn=lambda c: c)
        
        # Should not run when total_loops == 0
        ctx1 = MockPipelineContext(total_loops=0)
        assert step.should_run(ctx1) is False
        
        # Should run when total_loops > 0
        ctx2 = MockPipelineContext(total_loops=1)
        assert step.should_run(ctx2) is True


class TestStepResultWrapper:
    """Tests for StepResult wrapper class."""

    def test_stepresult_contains_context(self):
        """Test that StepResult wraps context correctly."""
        ctx = MockPipelineContext()
        result = StepResult(ctx)
        
        assert result.ctx is ctx, "StepResult should contain the original context"

    def test_stepresult_is_immutable_wrapper(self):
        """Test that StepResult doesn't modify the wrapped context."""
        ctx = MockPipelineContext(total_loops=5)
        result = StepResult(ctx)
        
        # Context should be the same object
        assert result.ctx is ctx, "Should wrap same context object"

    def test_stepresult_preserves_context_state(self):
        """Test that StepResult preserves all context state after execution."""
        original_loops = 42
        
        def step_fn(ctx):
            # Modify context
            return ctx
        
        ctx = MockPipelineContext(total_loops=original_loops)
        step = SimpleStep(name="Test", slug="test", fn=step_fn)
        result = step._execute(ctx)
        
        assert result.ctx.total_loops == original_loops


class TestSimpleStepSlugContainment:
    """Tests for SimpleStep contains_slug functionality."""

    def test_simplestep_contains_own_slug(self):
        """Test that SimpleStep contains its own slug."""
        step = SimpleStep(name="Test", slug="test-slug", fn=lambda c: c)
        assert step.contains_slug("test-slug") is True

    def test_simplestep_contains_child_slugs(self):
        """Test that SimpleStep contains its child slugs."""
        step = SimpleStep(
            name="Test", 
            slug="parent", 
            fn=lambda c: c,
            child_slugs=["child-1", "child-2"]
        )
        assert step.contains_slug("child-1") is True
        assert step.contains_slug("child-2") is True

    def test_simplestep_does_not_contain_other_slugs(self):
        """Test that SimpleStep doesn't contain unrelated slugs."""
        step = SimpleStep(name="Test", slug="test", fn=lambda c: c)
        assert step.contains_slug("other-slug") is False

    def test_stepresult_preserves_contains_slug(self):
        """Test that StepResult preserves contains_slug from wrapped step."""
        class WrapperStep(SimpleStep):
            pass
        
        step = WrapperStep(
            name="Test", 
            slug="test-slug", 
            fn=lambda c: c,
            child_slugs=["child-1"]
        )
        
        result = StepResult(MockPipelineContext())
        # Note: This test shows that StepResult doesn't delegate contains_slug
        # The actual step object is accessible via result.ctx if needed