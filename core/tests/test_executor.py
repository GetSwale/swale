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
        max_strategic_loops=10,
        start_at=None,
        force=False,
        max_tactical_retries=2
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
        max_strategic_loops=10,
        start_at="step2",
        force=False,
        max_tactical_retries=2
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
        max_strategic_loops=10,
        start_at="inner",
        force=False,
        max_tactical_retries=2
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
        max_strategic_loops=10,
        start_at=None,
        force=False,
        max_tactical_retries=2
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
        max_strategic_loops=10,
        start_at=None,
        force=False,
        max_tactical_retries=2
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
        max_strategic_loops=10,
        start_at=None,
        force=False,
        max_tactical_retries=2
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
        max_strategic_loops=10,
        start_at=None,
        force=False,
        max_tactical_retries=2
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
        max_strategic_loops=10,
        start_at=None,
        force=False,
        max_tactical_retries=2
    )
    executor = PipelineExecutor(trace_enabled=True)
    result = executor.execute(seq, ctx)
    
    assert executor._trace is not None
    assert executor._trace.steps_run == ["step1", "step2"]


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