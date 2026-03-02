"""Tests for the formalized step hierarchy (BaseStep, SimpleStep, CompositeStep, StepSequence).

These tests verify the refactored pipeline blueprint structure from Plan 01.
"""

import sys
import os
from dataclasses import dataclass, field
from typing import Optional

# Add the source directory to the path so we can import our modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from opencode_pipelines.core.blueprint import (
    BaseStep, SimpleStep, CompositeStep, StepSequence, StepResult, PipelineContext
)
from unittest.mock import MagicMock


@dataclass
class MockContext:
    """Minimal mock context for testing."""
    start_at: Optional[str] = None
    executed_steps: list[str] = field(default_factory=list)
    tactical_loop: int = 0
    max_tactical_retries: int = 2
    plan: str = "some-plan"
    strategic_loop: int = 0
    total_loops: int = 0


class TestBaseStepInheritance:
    """Tests for BaseStep abstract base class inheritance."""

    def test_simplestep_is_base_step(self):
        """Verify SimpleStep is a valid BaseStep."""
        step = SimpleStep(name="Test", slug="test", fn=lambda c: c)
        assert isinstance(step, BaseStep), "SimpleStep should inherit from BaseStep"

    def test_stepsequence_is_base_step(self):
        """Verify StepSequence is a valid BaseStep."""
        seq = StepSequence()
        assert isinstance(seq, BaseStep), "StepSequence should inherit from BaseStep"


class TestContainsSlug:
    """Tests for contains_slug functionality across the hierarchy."""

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

    def test_contains_slug_nested_sequence(self):
        """Test recursive slug detection across nested sequences."""
        inner = StepSequence()
        inner.add_step("inner_1", "inner-1", lambda c: c)
        
        outer = StepSequence()
        outer.add_step("outer", "outer", lambda c: c)
        outer.add_sequence(inner)
        
        assert outer.contains_slug("inner-1") is True
        assert outer.contains_slug("outer") is True
        assert outer.contains_slug("nonexistent") is False

    def test_contains_slug_with_wrapped_sequence(self):
        """Test contains_slug with backward-compatibility wrapper."""
        inner = StepSequence()
        inner.add_step("inner-step", "inner-slug", lambda c: c)
        
        outer = StepSequence()
        # Use old API which wraps the sequence
        outer.add("outer-wrap", "Outer Wrap", inner, child_slugs=["wrapped-child"])
        
        assert outer.contains_slug("inner-slug") is True
        assert outer.contains_slug("wrapped-child") is True


class TestSimpleStepExecution:
    """Tests for SimpleStep execution and StepResult wrapper."""

    def test_simplestep_run(self):
        """Verify SimpleStep executes function correctly."""
        executed = []
        
        def step_fn(ctx):
            executed.append("executed")
            return ctx
        
        ctx = MockContext()
        step = SimpleStep(name="Test", slug="test", fn=step_fn)
        result = step.run(ctx)
        
        assert isinstance(result, StepResult), "run() should return StepResult"
        assert result.ctx is not None, "StepResult should contain context"
        assert len(executed) == 1, "Function should be called once"

    def test_simplestep_should_run_default(self):
        """Test that should_run defaults to True."""
        step = SimpleStep(name="Test", slug="test", fn=lambda c: c)
        ctx = MockContext()
        assert step.should_run(ctx) is True

    def test_simplestep_should_run_override(self):
        """Test custom should_run override in subclass."""
        class CustomStep(SimpleStep):
            def should_run(self, ctx: MockContext) -> bool:
                return ctx.total_loops > 0
        
        step = CustomStep(name="Custom", slug="custom", fn=lambda c: c)
        
        # Should not run when total_loops == 0
        ctx1 = MockContext(total_loops=0)
        assert step.should_run(ctx1) is False
        
        # Should run when total_loops > 0
        ctx2 = MockContext(total_loops=1)
        assert step.should_run(ctx2) is True


class TestStepSequence:
    """Tests for StepSequence composite pattern."""

    def test_stepsequence_add_simplestep(self):
        """Test adding SimpleStep to sequence."""
        seq = StepSequence()
        
        def step_fn(ctx):
            return ctx
        
        # Use new API
        result = seq.add_step("Name", "slug", step_fn)
        
        assert len(seq.steps) == 1, "Should have one step"
        assert isinstance(seq.steps[0], SimpleStep), "Added step should be SimpleStep"
        assert result is seq, "add_step should return self for chaining"

    def test_stepsequence_add_nested_sequence(self):
        """Test adding nested sequence to sequence."""
        inner = StepSequence()
        inner.add_step("inner", "inner-slug", lambda c: c)
        
        outer = StepSequence()
        result = outer.add_sequence(inner)
        
        assert len(outer.steps) == 1, "Should have one step"
        assert isinstance(outer.steps[0], StepSequence), "Added should be StepSequence"
        assert result is outer, "add_sequence should return self for chaining"

    def test_stepsequence_backward_compat_add(self):
        """Test backward compatibility add() method."""
        seq = StepSequence()
        
        def step_fn(ctx):
            return ctx
        
        # Use old API
        result = seq.add("slug", "Name", step_fn)
        
        assert len(seq.steps) == 1, "Should have one step"
        assert isinstance(seq.steps[0], SimpleStep), "Added step should be SimpleStep"

    def test_stepsequence_contains_slug_from_children(self):
        """Test that StepSequence contains slugs from child steps."""
        seq = StepSequence()
        seq.add_step("step1", "slug-1", lambda c: c)
        seq.add_step("step2", "slug-2", lambda c: c)
        
        assert seq.contains_slug("slug-1") is True
        assert seq.contains_slug("slug-2") is True
        assert seq.contains_slug("nonexistent") is False


class TestStepResultWrapper:
    """Tests for StepResult wrapper class."""

    def test_stepresult_contains_context(self):
        """Test that StepResult wraps context correctly."""
        ctx = MockContext()
        result = StepResult(ctx)
        
        assert result.ctx is ctx, "StepResult should contain the original context"

    def test_stepresult_is_immutable_wrapper(self):
        """Test that StepResult doesn't modify the wrapped context."""
        ctx = MockContext(total_loops=5)
        result = StepResult(ctx)
        
        # Context should be the same object
        assert result.ctx is ctx, "Should wrap same context object"


class TestIntegration:
    """Integration tests for the complete hierarchy."""

    def test_full_hierarchy_execution(self):
        """Test execution through full hierarchy with nested sequences."""
        executed = []
        
        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn
        
        # Create nested structure
        inner_seq = StepSequence()
        inner_seq.add_step("inner-1", "i1", make_step("inner-1"))
        inner_seq.add_step("inner-2", "i2", make_step("inner-2"))
        
        outer_seq = StepSequence()
        outer_seq.add_step("outer-1", "o1", make_step("outer-1"))
        outer_seq.add_sequence(inner_seq)
        outer_seq.add_step("outer-2", "o2", make_step("outer-2"))
        
        ctx = MockContext()
        result = outer_seq.run(ctx)
        
        # Verify execution order and StepResult wrapper
        assert isinstance(result, StepResult), "Should return StepResult"
        assert executed == ["outer-1", "inner-1", "inner-2", "outer-2"], \
            f"Steps should execute in order: {executed}"

    def test_start_at_with_hierarchy(self):
        """Test start_at gating with nested hierarchy."""
        executed = []
        
        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn
        
        inner_seq = StepSequence()
        inner_seq.add_step("inner-1", "i1", make_step("inner-1"))
        inner_seq.add_step("inner-2", "i2", make_step("inner-2"))
        
        outer_seq = StepSequence(start_at="i2")
        outer_seq.add_step("outer-1", "o1", make_step("outer-1"))
        outer_seq.add_sequence(inner_seq)
        outer_seq.add_step("outer-2", "o2", make_step("outer-2"))
        
        ctx = MockContext(start_at="i2")
        result = outer_seq.run(ctx)
        
        # Should skip outer-1 and inner-1, only run i2 and o2
        assert executed == ["inner-2", "outer-2"], \
            f"Should start from i2: {executed}"


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))