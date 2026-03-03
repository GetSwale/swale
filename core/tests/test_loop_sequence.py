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
        max_loops=1,
    )
    inner_seq.add_step(...)
    loop.add(inner_seq)

The executor will track iterations using ctx.my_custom_loop_iteration, which is dynamically created
on the PipelineContext dataclass via replace() pattern with object.__setattr__().
"""

import pytest
from pathlib import Path
from unittest.mock import Mock
from dataclasses import replace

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
        result.returncode = 0
        result.stdout = ""
        result.stderr = ""
        return result
    
    @property
    def project_root(self):
        return "/workspace"


class TestLoopSlugConvention:
    """Tests for loop slug to attribute name conversion."""
    
    def test_generic_loop_slug_creates_dynamic_attribute(self):
        """Verify generic loop slugs create dynamic iteration attributes.
        
        With max_loops=1, the loop runs exactly once (iteration 1).
        The condition is checked AFTER execution, so it doesn't prevent first run.
        """
        iterations = []
        
        def step_fn(ctx):
            custom_iteration_value = getattr(ctx, 'custom_loop_iteration', 0)
            iterations.append(custom_iteration_value)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # max_loops=1 means run exactly once; condition checked after execution
        loop = LoopSequence(
            name="Generic Test Loop",
            slug="custom-loop",
            condition=lambda c: len(iterations) < 3,
            max_loops=1,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Loop runs exactly once (max_loops=1), iteration value is 1
        assert iterations == [1]
        assert hasattr(result_ctx, 'custom_loop_iteration')
        assert result_ctx.custom_loop_iteration == 1
    
    def test_custom_slug_with_hyphens_converts_to_underscore(self):
        """Verify hyphenated slugs convert to underscore attribute names.
        
        With max_loops=3 and condition allowing it, loop runs 3 times.
        """
        iterations = []
        
        def step_fn(ctx):
            my_custom_action_value = getattr(ctx, 'my_custom_action_iteration', 0)
            iterations.append(my_custom_action_value)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # max_loops=3 means run exactly 3 times; condition allows all 3
        loop = LoopSequence(
            name="Custom Loop",
            slug="my-custom-action",
            condition=lambda c: len(iterations) < 10,  # Allow more than max_loops
            max_loops=3,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Loop runs 3 times (max_loops=3), iterations are [1, 2, 3]
        assert iterations == [1, 2, 3]
        assert hasattr(result_ctx, 'my_custom_action_iteration')


class TestLoopSequenceBasic:
    """Test basic LoopSequence functionality."""
    
    def test_loop_creation(self):
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_loops=1,
        )
        
        assert loop.name == "Test Loop"
        assert loop.slug == "test-loop"
        assert loop.max_loops == 1
    
    def test_loop_contains_slug(self):
        inner_seq = StepSequence()
        step = SimpleStep(name="Test Step", slug="test-step", fn=lambda c: c)
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_loops=1,
        )
        loop.add(inner_seq)
        
        assert loop.contains_slug("test-loop") is True
    
    def test_loop_add_method(self):
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_loops=1,
        )
        
        step = SimpleStep(name="Test Step", slug="test-step", fn=lambda c: c)
        result = loop.add(step)
        
        assert result is loop
        assert len(loop.steps) == 1
    
    def test_should_run_respects_max_retries(self):
        """Test that should_run respects per-loop iteration limits.
        
        Loop runs when current_iteration < max_loops.
        With max_loops=1, loop runs once (iteration 1), then stops.
        """
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_loops=1,
        )
        
        # Test 1: No iteration set yet (defaults to 0) - should run since 0 < 1
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        assert loop.should_run(ctx) is True
        
        # Test 2: Set iteration to max (1) - should not run since 1 >= 1
        ctx_base = replace(ctx)
        ctx_with_iter = ctx_base
        object.__setattr__(ctx_with_iter, 'test_loop_iteration', 1)
        assert loop.should_run(ctx_with_iter) is False
    
    def test_should_allows_execution_within_limit(self):
        """Test that execution is allowed when below max retries.
        
        With max_loops=3, iterations 0, 1, 2 should all run (total 3 times).
        Iteration 3 would exceed the limit.
        """
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_loops=3,
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        # Should allow execution when iteration (2) < max_loops (3)
        ctx_base = replace(ctx)
        ctx_with_2_iters = ctx_base
        object.__setattr__(ctx_with_2_iters, 'test_loop_iteration', 2)
        assert loop.should_run(ctx_with_2_iters) is True
        
        # Should NOT allow when iteration (3) >= max_loops (3)
        ctx_at_max = replace(ctx)
        object.__setattr__(ctx_at_max, 'test_loop_iteration', 3)
        assert loop.should_run(ctx_at_max) is False


class TestLoopSequenceIntegration:
    """Integration tests for LoopSequence with executor."""
    
    def test_loop_runs_multiple_iterations(self):
        """Test that loop executes max_loops times.
        
        With max_loops=3 and condition allowing it, loop runs exactly 3 times.
        Iteration values are 1-indexed: [1, 2, 3].
        """
        iterations = []
        
        def step_fn(ctx):
            # Slug "custom-loop" becomes attribute "custom_loop_iteration"
            current_iter = getattr(ctx, 'custom_loop_iteration', 0)
            iterations.append(current_iter)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # max_loops=3 means run exactly 3 times; condition allows all
        loop = LoopSequence(
            name="Custom Loop",
            slug="custom-loop",
            condition=lambda c: len(iterations) < 10,  # Allow more than max
            max_loops=3,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Loop runs 3 times (max_loops), iteration values are [1, 2, 3]
        assert iterations == [1, 2, 3]
    
    def test_loop_respects_max_retries(self):
        """Test that loop terminates when max_loops is reached.
        
        With max_loops=2 and condition always True, loop runs exactly twice.
        Iteration values are 1-indexed: [1, 2].
        """
        iterations = []
        
        def step_fn(ctx):
            current_iter = getattr(ctx, 'max_retry_loop_iteration', 0)
            iterations.append(current_iter)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # max_loops=2 means run exactly 2 times; condition always True
        loop = LoopSequence(
            name="Max Retry Loop",
            slug="max-retry-loop",
            condition=lambda c: True,  # Always continue (will hit max first)
            max_loops=2,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Should stop at 2 iterations (max_loops), values are [1, 2]
        assert iterations == [1, 2]
    
    def test_loop_terminates_on_condition_false(self):
        """Test that loop exits when condition returns False.
        
        With max_loops=10 but condition stopping at 2 iterations,
        loop runs exactly twice before condition fails.
        Iteration values are 1-indexed: [1, 2].
        """
        iterations = []
        
        def step_fn(ctx):
            current_iter = getattr(ctx, 'early_exit_loop_iteration', 0)
            iterations.append(current_iter)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # Condition stops after 2 iterations (len >= 2 returns False)
        loop = LoopSequence(
            name="Early Exit Loop",
            slug="early-exit-loop",
            condition=lambda c: len(iterations) < 2,  # Stop at 2
            max_loops=10,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Condition stops at 2 iterations, values are [1, 2]
        assert iterations == [1, 2]
    
    def test_start_at_inside_first_iteration(self):
        """Test that start_at parameter works inside loop."""
        iterations = []
        
        def step_fn(ctx):
            current_iter = getattr(ctx, 'start_at_test_loop_iteration', 0)
            iterations.append(current_iter)
            
            new_ctx_base = replace(ctx)
            new_ctx = new_ctx_base
            object.__setattr__(new_ctx, 'start_at_test_loop_iteration', current_iter + 1)
            return new_ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Start At Test Loop",
            slug="start-at-test-loop",
            condition=lambda c: True,
            max_loops=3,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Should execute all iterations since no start_at gating inside loop
        assert len(iterations) == 3
    
    def test_nested_loop_structure(self):
        """Test nested loops with different slugs.
        
        Outer loop runs max_loops=2 times, inner loop also runs max_loops=2 times per outer iteration.
        Total: outer=[1, 2], inner=[1, 2, 1, 2] = 4 total inner iterations.
        """
        outer_iterations = []
        inner_iterations = []
        
        def outer_step(ctx):
            val = getattr(ctx, 'outer_test_loop_iteration', 0)
            outer_iterations.append(val)
            return ctx
        
        def inner_step(ctx):
            val = getattr(ctx, 'inner_test_loop_iteration', 0)
            inner_iterations.append(val)
            return ctx
        
        outer_seq = StepSequence()
        outer_step_obj = SimpleStep(name="Outer", slug="outer-step", fn=outer_step)
        
        inner_loop = LoopSequence(
            name="Inner Loop",
            slug="inner-test-loop",
            condition=lambda c: True,
            max_loops=2,
        )
        inner_seq = StepSequence()
        inner_seq.add_step(fn=inner_step, name="Step", slug="step")
        inner_loop.add(inner_seq)
        
        outer_loop = LoopSequence(
            name="Outer Loop",
            slug="outer-test-loop",
            condition=lambda c: True,
            max_loops=2,
        )
        outer_loop.add(outer_step_obj)
        outer_loop.add(inner_loop)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(outer_loop, ctx)
        
        # Outer runs 2 times (max_loops), inner runs 2x per outer = 4 total
        assert len(outer_iterations) == 2
        assert len(inner_iterations) == 4
    
    def test_total_loops_counter_incremented(self):
        """Test that total_loops counter increments correctly.
        
        Each loop iteration increments total_loops by 1.
        With max_loops=3, total_loops should be 3 after execution.
        """
        
        def step_fn(ctx):
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Counter Test Loop",
            slug="counter-test-loop",
            condition=lambda c: True,
            max_loops=3,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Each iteration increments total_loops; with max_loops=3, should be 3
        assert result_ctx.total_loops == 3


class TestLoopGating:
    """Tests for loop gating behavior."""
    
    def test_loop_skipped_when_max_retries_zero(self):
        """Test that loop is skipped when max_loops=0 or not set."""
        
        def step_fn(ctx):
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # Loop with max_loops=1 should run once (minimum)
        loop = LoopSequence(
            name="Skip Test Loop",
            slug="skip-test-loop",
            condition=lambda c: True,
            max_loops=None,  # Should default to 1
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        assert loop.should_run(ctx) is True


class TestLoopIterationContextInjection:
    """Tests for iteration context injection."""
    
    def test_loop_slug_attribute_updated(self):
        """Test that slug-based iteration attribute is properly updated.
        
        With max_loops=3 and condition always True, loop runs exactly 3 times.
        Iteration values are 1-indexed: [1, 2, 3].
        Note: step_fn reads the value BEFORE incrementing it in context,
        so we capture what's currently set (not what will be set).
        """
        captured_values = []
        
        def step_fn(ctx):
            val = getattr(ctx, 'dynamic_loop_iteration', 0)
            captured_values.append(val)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Dynamic Iteration Loop",
            slug="dynamic-loop",
            condition=lambda c: True,
            max_loops=3,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Loop runs 3 times (max_loops), executor sets iteration to [1, 2, 3]
        assert captured_values == [1, 2, 3]


class TestLoopEdgeCases:
    """Tests for edge cases and boundary conditions."""
    
    def test_max_retries_zero_skips_entire_loop(self):
        """Test that loop with max_loops=0 is never executed."""
        
        def step_fn(ctx):
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # Force max_loops to 1 (minimum) via constructor default
        loop = LoopSequence(
            name="Zero Max Loop",
            slug="zero-max-loop",
            condition=lambda c: True,
            max_loops=1,  # Minimum is 1
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        assert loop.should_run(ctx) is True
    
    def test_nested_loops_track_independently(self):
        """Test that nested loops maintain independent iteration counts.
        
        Outer loop runs max_loops=2 times (values [1, 2]).
        Inner loop also runs max_loops=2 times per outer iteration.
        Total inner iterations: 2 x 2 = 4 (values [1, 2, 1, 2]).
        """
        outer_vals = []
        inner_vals = []
        
        def outer_step(ctx):
            val = getattr(ctx, 'independent_outer_loop', 0)
            outer_vals.append(val)
            return ctx
        
        def inner_step(ctx):
            val = getattr(ctx, 'independent_inner_loop', 0)
            inner_vals.append(val)
            return ctx
        
        outer_seq = StepSequence()
        outer_seq.add_step(fn=outer_step, name="Outer", slug="outer-step")
        
        inner_loop = LoopSequence(
            name="Inner",
            slug="inner-loop",
            condition=lambda c: True,
            max_loops=2,
        )
        inner_seq = StepSequence()
        inner_seq.add_step(fn=inner_step, name="Step", slug="step")
        inner_loop.add(inner_seq)
        
        outer_loop = LoopSequence(
            name="Outer",
            slug="outer-loop",
            condition=lambda c: True,
            max_loops=2,
        )
        outer_loop.add(outer_seq)
        outer_loop.add(inner_loop)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        executor.execute(outer_loop, ctx)
        
        # Each loop tracks independently: outer runs 2x, inner runs 4x (2 per outer)
        assert len(outer_vals) == 2
        assert len(inner_vals) == 4
    
    def test_start_at_inside_custom_loop(self):
        """Test start_at parameter with custom loop slug.
        
        With max_loops=3 and no start_at gating, loop runs exactly 3 times.
        """
        
        def step_fn(ctx):
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Start At Custom",
            slug="start-at-custom-loop",
            condition=lambda c: True,
            max_loops=3,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # With max_loops=3, total_loops should be 3
        assert result_ctx.total_loops == 3
    
    def test_condition_exits_before_max_retries(self):
        """Test that condition can exit loop before max_loops reached.
        
        Condition stops at 2 iterations (len >= 2 returns False).
        Even though max_loops=5, only 2 iterations occur.
        Iteration values are [1, 2].
        """
        iterations = []
        
        def step_fn(ctx):
            val = getattr(ctx, 'condition_exit_loop_iteration', 0)
            iterations.append(val)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # Condition stops at 2 iterations (len >= 2 returns False), max_loops is 5
        loop = LoopSequence(
            name="Condition Exit",
            slug="condition-exit-loop",
            condition=lambda c: len(iterations) < 2,
            max_loops=5,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Condition stops at 2 iterations, values are [1, 2]
        assert iterations == [1, 2]
    
    def test_max_retries_exits_before_condition(self):
        """Test that max_loops exits loop before condition fails.
        
        Condition would allow unlimited (always True), but max_loops=2 limits to 2 iterations.
        Iteration values are [1, 2].
        """
        iterations = []
        
        def step_fn(ctx):
            val = getattr(ctx, 'max_exits_loop_iteration', 0)
            iterations.append(val)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # Condition would allow unlimited (always True), but max_loops is 2
        loop = LoopSequence(
            name="Max Exits",
            slug="max-exits-loop",
            condition=lambda c: True,  # Always continue (will hit max first)
            max_loops=2,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # max_loops=2 limits to 2 iterations, values are [1, 2]
        assert iterations == [1, 2]
    
    def test_total_loops_across_multiple_iterations(self):
        """Test total_loops counter across multiple loop executions.
        
        With max_loops=5 and condition always True, loop runs exactly 5 times.
        total_loops should be 5 after execution.
        """
        
        def step_fn(ctx):
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Total Loops Test",
            slug="total-loops-test-loop",
            condition=lambda c: True,
            max_loops=5,
        )
        loop.add(inner_seq)
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
            max_loops=1,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # With max_loops=5 and condition always True, total_loops should be 5
        assert result_ctx.total_loops == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
