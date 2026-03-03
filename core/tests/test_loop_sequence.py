"""Tests for LoopSequence abstraction and executor integration."""

import pytest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, MagicMock

from opencode_pipelines.core.blueprint import (
    create_strategic_loop,
    LoopSequence, StepSequence, SimpleStep, PipelineContext,
    create_tactical_loop, LoopIterationContext, PlanFile
)
from opencode_pipelines.core.executor import PipelineExecutor
from opencode_pipelines.core.runner import CommandRunner


class MockCommandRunner(CommandRunner):
    """Mock command runner for testing."""
    
    def __init__(self):
        # Skip parent initialization to avoid shell checks
        pass
    
    def run(self, args, cwd=None, env=None, capture_output=False):
        """Mock run method."""
        result = Mock()
        result.returncode = 0
        result.stdout = ""
        result.stderr = ""
        return result
    
    def run_captured(self, args, cwd=None, env=None):
        """Mock run_captured method."""
        result = Mock()
        result.stdout = ""
        result.stderr = ""
        return result


class TestLoopIterationContext:
    """Test LoopIterationContext behavior."""
    
    def test_initial_state(self):
        """Verify initial iteration context state."""
        ctx = LoopIterationContext(iteration_count=1, max_retries=3)
        
        assert ctx.iteration_count == 1
        assert ctx.is_retry is False
        assert ctx.max_retries == 3
    
    def test_increment_creates_new_instance(self):
        """Verify increment returns new context without modifying original."""
        original = LoopIterationContext(iteration_count=1, max_retries=3)
        incremented = original.increment()
        
        assert original.iteration_count == 1
        assert incremented.iteration_count == 2
        assert incremented.is_retry is True
    
    def test_is_retry_flag(self):
        """Verify is_retry flag is set correctly."""
        first_iter = LoopIterationContext(iteration_count=1, max_retries=3)
        second_iter = first_iter.increment()
        
        assert first_iter.is_retry is False
        assert second_iter.is_retry is True
    
    def test_multiple_increments(self):
        """Verify multiple increments work correctly."""
        ctx = LoopIterationContext(iteration_count=1, max_retries=5)
        ctx2 = ctx.increment()
        ctx3 = ctx2.increment()
        ctx4 = ctx3.increment()
        
        assert ctx.iteration_count == 1
        assert ctx2.iteration_count == 2
        assert ctx3.iteration_count == 3
        assert ctx4.iteration_count == 4


class TestLoopSequenceBasic:
    """Test basic LoopSequence functionality."""
    
    def test_loop_creation(self):
        """Verify LoopSequence can be created with required parameters."""
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        assert loop.name == "Test Loop"
        assert loop.slug == "test-loop"
        assert loop.max_retries_attr == "max_tactical_retries"
        assert loop.steps is inner_seq
    
    def test_loop_contains_slug(self):
        """Verify contains_slug checks inner steps."""
        inner_seq = StepSequence()
        inner_seq.add_step(name="Implement", slug="implement", fn=lambda c: c)
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        assert loop.contains_slug("implement") is True
        assert loop.contains_slug("nonexistent") is False
    
    def test_loop_add_method(self):
        """Verify add method delegates to inner sequence."""
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        step = SimpleStep(name="Test Step", slug="test-step", fn=lambda c: c)
        result = loop.add(step)
        
        assert result is loop  # Returns self for chaining
        assert len(loop.steps.steps) == 1
    
    def test_should_run_respects_max_retries(self):
        """Verify should_run checks max retries."""
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        # Create context with max retries = 0
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=0,
            start_at=None,
            force=False
        )
        
        assert loop.should_run(ctx) is False
    
    def test_should_allows_execution_within_limit(self):
        """Verify should_run allows execution within retry limit."""
        inner_seq = StepSequence()
        
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        # Create context with max retries > current iteration
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=3,
            start_at=None,
            force=False,
            tactical_loop=1  # Current iteration is 1
        )
        
        assert loop.should_run(ctx) is True


class TestCreateTacticalLoop:
    """Test factory function for tactical loops."""
    
    def test_factory_creates_valid_loop(self):
        """Verify create_tactical_loop produces correct configuration."""
        inner_seq = StepSequence()
        
        loop = create_tactical_loop(
            condition=lambda c: True,
            steps=inner_seq
        )
        
        assert loop.name == "Tactical Loop"
        assert loop.slug == "tactical"
        assert loop.max_retries_attr == "max_tactical_retries"
        assert loop.description == "Iterative implement-test-validate cycle"


class TestCreateStrategicLoop:
    """Test factory function for strategic loops."""
    
    def test_factory_creates_valid_loop(self):
        """Verify create_strategic_loop produces correct configuration."""
        inner_seq = StepSequence()
        
        loop = create_strategic_loop(
            condition=lambda c: True,
            steps=inner_seq
        )
        
        assert loop.name == "Strategic Loop"
        assert loop.slug == "strategic"
        assert loop.max_retries_attr == "max_strategic_loops"
        assert loop.description == "Higher-level planning and review cycle"


class TestLoopSequenceIntegration:
    """Test LoopSequence integration with executor."""
    
    @pytest.fixture
    def mock_runner(self):
        """Create a mock command runner."""
        return MockCommandRunner()
    
    @pytest.fixture
    def base_context(self, mock_runner):
        """Create a base pipeline context for testing."""
        return PipelineContext(
            runner=mock_runner,
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=3,
            start_at=None,
            force=False,
            tactical_loop=0,
            strategic_loop=0,
        )
    
    def test_loop_runs_multiple_iterations(self):
        """Verify loop executes multiple times when condition is true."""
        iterations = []
        
        def step_fn(ctx):
            iterations.append(len(iterations) + 1)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # Condition: stop after 3 iterations
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: len(iterations) < 3,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=5,  # High limit, condition controls exit
            start_at=None,
            force=False,
            tactical_loop=0,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert len(iterations) == 3
    
    def test_loop_respects_max_retries(self):
        """Verify loop stops when max retries exceeded."""
        iterations = []
        
        def step_fn(ctx):
            iterations.append(len(iterations) + 1)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # Condition always true, but max_retries should limit
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,  # Always true
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=2,  # Limit to 2 iterations
            start_at=None,
            force=False,
            tactical_loop=0,
            strategic_loop=0,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert len(iterations) == 2
    
    def test_loop_terminates_on_condition_false(self):
        """Verify loop exits when condition becomes false."""
        counter = [0]
        
        def step_fn(ctx):
            counter[0] += 1
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        # Condition: stop after 3 iterations
        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: counter[0] < 3,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=10,  # High limit
            start_at=None,
            force=False,
            tactical_loop=0,
            strategic_loop=0,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert counter[0] == 3
    
    def test_start_at_inside_first_iteration(self):
        """Verify start_at targets step in first loop iteration."""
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
            name="Tactical Loop",
            slug="tactical",
            condition=loop_condition,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=1,  # Only one iteration for this test
            start_at="run_tests",  # Skip implement, start at run_tests
            force=False,
            tactical_loop=0,
            strategic_loop=0,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Should skip "implement" but run "run_tests"
        assert executed == ["run_tests"]
    
    def test_nested_loop_structure(self):
        """Verify loops can be nested (strategic containing tactical)."""
        inner_iterations = []
        outer_iterations = []
        
        def implement_step(ctx):
            inner_iterations.append(len(inner_iterations) + 1)
            return ctx
        
        def analyze_step(ctx):
            outer_iterations.append(len(outer_iterations) + 1)
            return ctx
        
        # Inner tactical sequence
        tactical_seq = StepSequence()
        tactical_seq.add_step(fn=implement_step, name="Implement", slug="implement")
        
        tactical_loop = LoopSequence(
            name="Tactical Loop",
            slug="tactical",
            condition=lambda c: False,  # Don't actually run for this test
            max_retries_attr="max_tactical_retries",
            steps=tactical_seq
        )
        
        # Outer strategic sequence containing tactical loop
        strategic_seq = StepSequence()
        strategic_seq.add_step(fn=analyze_step, name="Analyze", slug="analyze")
        strategic_seq.steps.append(tactical_loop)  # Nested loop as step
        
        strategic_loop = LoopSequence(
            name="Strategic Loop",
            slug="strategic",
            condition=lambda c: False,
            max_retries_attr="max_strategic_loops",
            steps=strategic_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=3,
            start_at=None,
            force=False,
            tactical_loop=0,
            strategic_loop=0,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(strategic_loop, ctx)
        
        # Verify nested structure can be queried
        assert strategic_loop.contains_slug("implement") is True
        assert tactical_loop.contains_slug("implement") is True
    
    def test_total_loops_counter_incremented(self):
        """Verify total_loops counter in context is incremented."""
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
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=5,
            start_at=None,
            force=False,
            tactical_loop=0,
            strategic_loop=0,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        assert result_ctx.total_loops == 2


class TestLoopGating:
    """Test loop-specific gating behavior."""
    
    def test_loop_skipped_when_max_retries_zero(self):
        """Verify entire loop is skipped when max retries is zero."""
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
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=0,  # Zero retries - loop should be skipped
            start_at=None,
            force=False,
            tactical_loop=0,
            strategic_loop=0,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Loop should not execute at all
        assert executed == []


class TestLoopIterationContextInjection:
    """Test that loop iteration context is properly managed."""
    
    def test_loop_slug_attribute_updated(self):
        """Verify loop slug attribute in context is updated each iteration."""
        iterations = []
        
        def step_fn(ctx):
            # Check if tactical_loop attribute exists and is correct
            assert hasattr(ctx, 'tactical_loop')
            iterations.append(ctx.tactical_loop)
            return ctx
        
        inner_seq = StepSequence()
        inner_seq.add_step(fn=step_fn, name="Step", slug="step")
        
        loop = LoopSequence(
            name="Tactical Loop",
            slug="tactical",
            condition=lambda c: len(iterations) < 3,
            max_retries_attr="max_tactical_retries",
            steps=inner_seq
        )
        
        ctx = PipelineContext(
            runner=MockCommandRunner(),
            php_file=Path("/tmp/test.php"),
            rel_path="web/modules/custom/test/test.php",
            rel_noext="test",
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            max_strategic_loops=3,
            max_tactical_retries=5,
            start_at=None,
            force=False,
            tactical_loop=0,
            strategic_loop=0,
        )
        
        executor = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)
        
        # Verify iteration counts are sequential
        assert iterations == [1, 2, 3]
        # Final context should have updated loop counter
        assert result_ctx.tactical_loop == 3
