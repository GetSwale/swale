"""Tests for the PipelineExecutor class."""

import sys
import os
from dataclasses import replace

# Add source directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from opencode_pipelines.core.blueprint import (
    StepSequence, SimpleStep, StepResult, 
    PipelineContext, PipelineStop
)
from opencode_pipelines.core.executor import PipelineExecutor


def test_executor_basic_execution():
    """Test that executor can execute steps without gating."""
    executed = []
    
    def step1(ctx):
        executed.append("step1")
        return ctx
    
    def step2(ctx):
        executed.append("step2")
        return ctx
    
    seq = StepSequence()
    seq.add_step("step1", "Step 1", step1)
    seq.add_step("step2", "Step 2", step2)
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at=None,
        force=False
    )
    executor = PipelineExecutor(trace_enabled=True)
    result = executor.execute(seq, ctx)
    
    assert executed == ["step1", "step2"], f"Expected ['step1', 'step2'], got {executed}"


def test_executor_skips_before_start_at():
    """Verify executor skips steps before start_at slug."""
    executed = []
    
    def step1(ctx):
        executed.append("step1")
        return ctx
    
    def step2(ctx):
        executed.append("step2")
        return ctx
    
    seq = StepSequence()
    seq.add_step("Step 1", "step1", step1)
    seq.add_step("Step 2", "step2", step2)
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at="step2",
        force=False,
    )
    executor = PipelineExecutor(trace_enabled=True)
    result = executor.execute(seq, ctx)
    
    assert executed == ["step2"], f"Expected ['step2'], got {executed}"


def test_executor_nested_sequence_gating():
    """Verify executor correctly handles start_at inside nested sequence."""
    executed = []
    
    def inner_step(ctx):
        executed.append("inner")
        return ctx
    
    outer_seq = StepSequence()
    outer_seq.add_step("outer-before", "outer_before", lambda c: c)
    
    inner_seq = StepSequence()
    inner_seq.add_step("inner", "inner", inner_step)
    
    # Use add() method with proper signature for nested sequences
    outer_seq.add(inner_seq.slug, "Inner Sequence", inner_seq, child_slugs=["inner"])
    outer_seq.add_step("outer-after", "outer_after", lambda c: c)
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at="inner",
        force=False,
    )
    executor = PipelineExecutor()
    result = executor.execute(outer_seq, ctx)
    
    assert executed == ["inner"], f"Expected ['inner'], got {executed}"


def test_executor_exception_handling():
    """Verify executor wraps unexpected exceptions with context."""
    def failing_step(ctx):
        raise ValueError("Intentional failure")
    
    seq = StepSequence()
    seq.add_step("failing", "failing", failing_step)
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at=None,
        force=False
    )
    executor = PipelineExecutor()
    
    try:
        executor.execute(seq, ctx)
        assert False, "Expected RuntimeError to be raised"
    except RuntimeError as e:
        assert "Step 'failing' failed" in str(e), f"Unexpected error message: {e}"


def test_executor_pipeline_stop_propagation():
    """Verify PipelineStop exceptions propagate correctly."""
    def stop_step(ctx):
        raise PipelineStop("Stopping pipeline")
    
    seq = StepSequence()
    seq.add_step("stop", "stop", stop_step)
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at=None,
        force=False
    )
    executor = PipelineExecutor()
    
    try:
        executor.execute(seq, ctx)
        assert False, "Expected PipelineStop to be raised"
    except PipelineStop as e:
        assert str(e) == "Stopping pipeline", f"Unexpected message: {e}"


def test_executor_with_simple_step():
    """Test executor with SimpleStep directly."""
    executed = []
    
    def step_fn(ctx):
        executed.append("step1")
        return ctx
    
    simple_step = SimpleStep(
        name="Simple Step",
        slug="simple",
        fn=step_fn,
        child_slugs=[]
    )
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at=None,
        force=False
    )
    executor = PipelineExecutor()
    result = executor.execute(simple_step, ctx)
    
    assert executed == ["step1"], f"Expected ['step1'], got {executed}"


def test_executor_empty_sequence():
    """Test executor with empty sequence."""
    seq = StepSequence()
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at=None,
        force=False
    )
    executor = PipelineExecutor()
    result = executor.execute(seq, ctx)
    
    # Should complete without error
    assert result is not None


def test_execution_trace_recording():
    """Test that execution trace works correctly."""
    executed = []
    
    def step1(ctx):
        executed.append("step1")
        return ctx
    
    def step2(ctx):
        executed.append("step2")
        return ctx
    
    seq = StepSequence()
    seq.add_step("Step 1", "step1", step1)
    seq.add_step("Step 2", "step2", step2)
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at=None,
        force=False
    )
    executor = PipelineExecutor(trace_enabled=True)
    result = executor.execute(seq, ctx)
    
    assert executor._trace is not None
    assert executor._trace.steps_run == ["step1", "step2"]


def test_executor_index_based_start_at():
    """Test index-based start_at gating."""
    executed = []
    
    def step0(ctx):
        executed.append("step0")
        return ctx
    
    def step1(ctx):
        executed.append("step1")
        return ctx
    
    def step2(ctx):
        executed.append("step2")
        return ctx
    
    seq = StepSequence()
    seq.add_step("Step 0", "step0", step0)
    seq.add_step("Step 1", "step1", step1)
    seq.add_step("Step 2", "step2", step2)
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at=1,  # Start from index 1 (step1)
        force=False
    )
    executor = PipelineExecutor(trace_enabled=True)
    result = executor.execute(seq, ctx)
    
    assert executed == ["step1", "step2"], f"Expected ['step1', 'step2'], got {executed}"
    assert executor._trace is not None
    assert executor._trace.steps_skipped == ["step0"]


def test_executor_start_at_clearing_after_exact_match():
    """Test that start_at is cleared after exact slug match."""
    executed = []
    
    def step1(ctx):
        executed.append("step1")
        return ctx
    
    def step2(ctx):
        executed.append("step2")
        # Verify start_at was cleared
        assert ctx.start_at is None, f"Expected start_at to be cleared, got {ctx.start_at}"
        return ctx
    
    seq = StepSequence()
    seq.add_step("Step 1", "target_slug", step1)
    seq.add_step("Step 2", "step2", step2)
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at="target_slug",
        force=False
    )
    executor = PipelineExecutor()
    result = executor.execute(seq, ctx)
    
    assert executed == ["step1", "step2"], f"Expected ['step1', 'step2'], got {executed}"


def test_executor_start_at_clearing_in_nested_sequence():
    """Test that start_at clearing works correctly in nested sequences."""
    executed = []
    
    def inner_step(ctx):
        executed.append("inner")
        # Verify start_at was cleared after reaching target
        assert ctx.start_at is None, f"Expected start_at to be cleared, got {ctx.start_at}"
        return ctx
    
    outer_seq = StepSequence()
    outer_seq.add_step("outer_before", "before", lambda c: (executed.append("before"), c)[1])
    
    inner_seq = StepSequence()
    # Use 'target' as the slug to match what we're searching for
    inner_seq.add_step("inner_target", "target", inner_step)
    
    # Wrap nested sequence properly - child_slugs should contain the actual step slug
    outer_seq.add(inner_seq.slug, "Inner Sequence", inner_seq, child_slugs=["target"])
    outer_seq.add_step("outer_after", "after", lambda c: (executed.append("after"), c)[1])
    
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        tactical_max_loops=3,
        start_at="target",
        force=False
    )
    executor = PipelineExecutor()
    result = executor.execute(outer_seq, ctx)
    
    assert executed == ["inner"], f"Expected ['inner'], got {executed}"


def test_executor_start_at_clearing_across_loop_iterations():
    """Test that start_at clearing works within a single sequence with nested loops."""
    execution_rounds = []
    
    def create_tactical_sequence(ctx):
        seq = StepSequence()
        # Use object.__setattr__ to add dynamic attributes since dataclasses don't support them in replace()
        ctx_with_attr = replace(ctx, total_loops=ctx.total_loops + 1)
        object.__setattr__(ctx_with_attr, 'test_loop_iteration', getattr(ctx, 'test_loop_iteration', 0) + 1)
        seq.add_step("implement", "implement", 
                     lambda c: (execution_rounds.append(("implement", getattr(c, 'test_loop_iteration', 0))), c)[1])
        seq.add_step("run_tests", "run_tests",
                     lambda c: (execution_rounds.append(("run_tests", getattr(c, 'test_loop_iteration', 0))), c)[1])
        result = seq.run(ctx_with_attr)
        return result.ctx if hasattr(result, 'ctx') else result
    
    def outer_iteration(ctx):
        seq = StepSequence()
        seq.add_step("analyze", "analyze", lambda c: (execution_rounds.append(("analyze", ctx.strategic_iteration)), c)[1])
        seq.add_step("plan", "plan", lambda c: (execution_rounds.append(("plan", ctx.strategic_iteration)), c)[1])
        seq.add("tactical", "Tactical Loop", 
                lambda c: create_tactical_sequence(c), child_slugs=["implement", "run_tests"])
        return seq
    
    # Test with start_at="implement" - should skip analyze/plan and run only implement/run_tests
    execution_rounds = []
    ctx = PipelineContext(
        runner=None,
        php_file="",
        rel_path="",
        rel_noext="",
        plan="test-plan",
        run_dir="/tmp/test",
        strategic_max_loops=2,
        start_at="implement",
        force=False
    )
    
    seq = outer_iteration(ctx)
    result = seq.run(ctx)
    ctx = result.ctx if hasattr(result, 'ctx') else result
    
    # Should only execute implement and run_tests (not analyze/plan)
    assert ("implement", 1) in execution_rounds or any("implement" in str(r) for r in execution_rounds), \
        "Implement should execute when start_at matches nested step"
    
    # Verify that steps before the target were skipped
    non_tactical = [r for r in execution_rounds if r[0] not in ["implement", "run_tests"]]
    assert len(non_tactical) == 0, f"Should skip analyze/plan when start_at='implement', got {non_tactical}"

if __name__ == "__main__":
    test_executor_basic_execution()
    print("test_executor_basic_execution passed!")
    test_executor_skips_before_start_at()
    print("test_executor_skips_before_start_at passed!")
    test_executor_nested_sequence_gating()
    print("test_executor_nested_sequence_gating passed!")
    test_executor_exception_handling()
    print("test_executor_exception_handling passed!")
    test_executor_pipeline_stop_propagation()
    print("test_executor_pipeline_stop_propagation passed!")
    test_executor_with_simple_step()
    print("test_executor_with_simple_step passed!")
    test_executor_empty_sequence()
    print("test_executor_empty_sequence passed!")
    test_execution_trace_recording()
    print("test_execution_trace_recording passed!")