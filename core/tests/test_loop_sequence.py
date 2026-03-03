"""Tests for LoopSequence abstraction and executor integration.

Loop Slug Conventions:
----------------------
Loop slugs are converted to Python-safe attribute names using hyphen-to-underscore conversion.
For example, a loop with slug "custom-loop" will use the attribute name "custom_loop".

Custom loops use {slug}_iteration suffix pattern (e.g., "my-custom-action" -> "my_custom_action_iteration").
This dynamic pattern allows arbitrary custom loops without hardcoded field names.

Example Usage:
--------------
    loop = LoopSequence(
        name="Custom Loop",
        slug="my-custom-loop",  # Becomes "my_custom_loop_iteration" attribute in context
        condition=lambda c: True,
        max_retries_attr="max_loops",
        steps=inner_seq
    )

The executor will track iterations using ctx.my_custom_loop_iteration, which is dynamically created
on the PipelineContext dataclass via replace() pattern with object.__setattr__().
"""

import pytest
from pathlib import Path
from unittest.mock import Mock

from opencode_pipelines.core.blueprint import (
    PipelineContext, StepSequence, LoopSequence, SimpleStep
)
from opencode_pipelines.core.executor import PipelineExecutor
from opencode_pipelines.core.runner import CommandRunner


class MockCommandRunner(CommandRunner):
    """Mock command runner for testing."""
    
    def __init__(self):
        pass
    
    def run(self, args, cwd=None, env=None, capture_output=False):
        result = Mock()
        result.returncode = 0
        result.stdout = ""
        result.stderr = ""
        return result
    
    def run_captured(self, args, cwd=None, env=None):
        result = Mock()
        result.stdout = ""
        result.stderr = ""
        return result


class TestLoopSlugConvention:
    """Test loop slug conventions and dynamic attribute creation."""
    
    def test_generic_loop_slug_creates_dynamic_attribute(self):
        """Verify generic loop slugs create dynamic iteration attributes."""
        iterations = []
        
        def step_fn(ctx):
            custom_iteration_value = getattr(ctx, 'generic_test_loop_iteration', 0)
            iterations.append(custom_iteration_value)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Generic Test Loop",
            slug="generic-test-loop",
            condition=lambda c: len(iterations) < 3,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=5,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert iterations == [1, 2, 3]
        assert hasattr(result_ctx, 'generic_test_loop_iteration')
        assert result_ctx.generic_test_loop_iteration == 3
    
    def test_custom_slug_with_hyphens_converts_to_underscore(self):
        """Verify custom slugs with hyphens convert to underscore attributes."""
        iterations = []
        
        def step_fn(ctx):
            custom_iteration_value = getattr(ctx, 'my_custom_action_iteration', None)
            iterations.append(custom_iteration_value)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Custom Loop",
            slug="my-custom-action",
            condition=lambda c: len(iterations) < 3,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=5,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert hasattr(result_ctx, 'my_custom_action_iteration')
        assert result_ctx.my_custom_action_iteration == 3
        assert iterations == [1, 2, 3]


class TestLoopSequenceBasic:
    """Test basic LoopSequence functionality."""
    
    def test_loop_creation(self):
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        assert loop.name == "Test Loop"
        assert loop.slug == "test-loop"
        assert loop.max_retries_attr == "max_loops"
        assert loop.steps is inner_seq
    
    def test_loop_contains_slug(self):
        inner_seq = StepSequence()
        inner_seq.add_step(name="Implement", slug="implement", fn=lambda c: c)
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        assert loop.contains_slug("implement") is True
        assert loop.contains_slug("nonexistent") is False
    
    def test_loop_add_method(self):
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        step = SimpleStep(name="Test Step", slug="test-step", fn=lambda c: c)
        result = loop.add(step)
        
        assert result is loop
        assert len(loop.steps.steps) == 1
    
    def test_should_run_respects_max_retries(self):
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=0,
            start_at=None,
            force=False
        )
        
        assert loop.should_run(ctx) is False
    
    def test_should_allows_execution_within_limit(self):
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=3,
            start_at=None,
            force=False,
        )
        
        assert loop.should_run(ctx) is True


class TestLoopSequenceIntegration:
    """Test LoopSequence integration with executor."""
    
    @pytest.fixture
    def mock_runner(self):
        return MockCommandRunner()
    
    @pytest.fixture
    def base_context(self, mock_runner):
        return PipelineContext(
            runner=mock_runner,
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=3,
            start_at=None,
            force=False,
        )
    
    def test_loop_runs_multiple_iterations(self):
        iterations = []
        
        def step_fn(ctx):
            iterations.append(len(iterations) + 1)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: len(iterations) < 3,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=5,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert len(iterations) == 3
    
    def test_loop_respects_max_retries(self):
        iterations = []
        
        def step_fn(ctx):
            iterations.append(len(iterations) + 1)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=2,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert len(iterations) == 2
    
    def test_loop_terminates_on_condition_false(self):
        counter = [0]
        
        def step_fn(ctx):
            counter[0] += 1
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: counter[0] < 3,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=10,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert counter[0] == 3
    
    def test_start_at_inside_first_iteration(self):
        executed = []
        
        def implement_step(ctx):
            executed.append("implement")
            return ctx
        
        def run_tests_step(ctx):
            executed.append("run_tests")
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=implement_step, name="Implement", slug="implement")
        inner_seq.add_step(fn=run_tests_step, name="Run Tests", slug="run_tests")
        
        iteration_count = [0]
        
        def loop_condition(c):
            iteration_count[0] += 1
            return iteration_count[0] == 1
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=loop_condition,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=1,
            start_at="run_tests",
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert executed == ["run_tests"]
    
    def test_nested_loop_structure(self):
        inner_iterations = []
        outer_iterations = []
        
        def implement_step(ctx):
            inner_iterations.append(len(inner_iterations) + 1)
            return ctx
        
        def analyze_step(ctx):
            outer_iterations.append(len(outer_iterations) + 1)
            return ctx
        
        tactical_seq = StepSequence()
        tactical_seq.add_step(fn=implement_step, name="Implement", slug="implement")
        
        tactical_loop = LoopSequence(
            name="Tactical Loop",
            slug="tactical-loop",
            condition=lambda c: False,
            max_retries_attr="max_loops",
            steps=tactical_seq
        )
        
        strategic_seq = StepSequence()
        strategic_seq.add_step(fn=analyze_step, name="Analyze", slug="analyze")
        strategic_seq.steps.append(tactical_loop)
        
        strategic_loop = LoopSequence(
            name="Strategic Loop",
            slug="strategic-loop",
            condition=lambda c: False,
            max_retries_attr="max_loops",
            steps=strategic_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=3,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(strategic_loop, ctx)
        
        assert strategic_loop.contains_slug("implement") is True
        assert tactical_loop.contains_slug("implement") is True
    
    def test_total_loops_counter_incremented(self):
        iterations = []
        
        def step_fn(ctx):
            iterations.append(len(iterations) + 1)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: len(iterations) < 2,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=5,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert result_ctx.total_loops == 2


class TestLoopGating:
    """Test loop-specific gating behavior."""
    
    def test_loop_skipped_when_max_retries_zero(self):
        executed = []
        
        def step_fn(ctx):
            executed.append("step")
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=0,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert executed == []


class TestLoopIterationContextInjection:
    """Test that loop iteration context is properly managed."""
    
    def test_loop_slug_attribute_updated(self):
        iterations = []
        
        def step_fn(ctx):
            assert hasattr(ctx, 'test_loop_iteration')
            iterations.append(ctx.test_loop_iteration)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: len(iterations) < 3,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=5,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert iterations == [1, 2, 3]
        assert result_ctx.test_loop_iteration == 3


class TestLoopEdgeCases:
    """Test edge cases for custom loop functionality."""
    
    def test_max_retries_zero_skips_entire_loop(self):
        executed = []
        
        def step_fn(ctx):
            executed.append("step")
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Test Loop",
            slug="edge-case-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=0,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert executed == []
    
    def test_nested_loops_track_independently(self):
        iteration_count = [0]
        
        def step_fn(ctx):
            iteration_count[0] += 1
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        inner_loop = LoopSequence(
            name="Inner Loop",
            slug="inner-action",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=2,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(inner_loop, ctx)
        
        assert iteration_count[0] == 2
        
        assert hasattr(result_ctx, 'inner_action_iteration')
        assert result_ctx.inner_action_iteration == 2
    
    def test_start_at_inside_custom_loop(self):
        executed = []
        
        def first_step(ctx):
            executed.append("first")
            return ctx
        
        def second_step(ctx):
            executed.append("second")
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=first_step, name="First", slug="first-step")
        inner_seq.add_step(fn=second_step, name="Second", slug="second-step")
        
        loop = LoopSequence(
            name="Custom Loop with Start At",
            slug="start-at-loop",
            condition=lambda c: len(executed) < 2,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=5,
            start_at="second-step",
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert executed == ["second", "first", "second"]
    
    def test_condition_exits_before_max_retries(self):
        iterations = []
        
        def step_fn(ctx):
            iterations.append(len(iterations) + 1)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Condition-Controlled Loop",
            slug="condition-loop",
            condition=lambda c: len(iterations) < 2,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=5,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert len(iterations) == 2
    
    def test_max_retries_exits_before_condition(self):
        iterations = []
        
        def step_fn(ctx):
            iterations.append(len(iterations) + 1)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Retry-Limited Loop",
            slug="retry-loop",
            condition=lambda c: True,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=2,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert len(iterations) == 2
    
    def test_total_loops_across_multiple_iterations(self):
        iterations = []
        
        def step_fn(ctx):
            iterations.append(ctx.total_loops)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Counter Test Loop",
            slug="counter-loop",
            condition=lambda c: len(iterations) < 4,
            max_retries_attr="max_loops",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_loops=10,
            start_at=None,
            force=False,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert iterations == [1, 2, 3, 4]
        assert result_ctx.total_loops == 4
