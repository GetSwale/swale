import os
from dataclasses import dataclass, field, replace
from typing import Optional, Any

# Add the source directory to the path so we can import our modules

from opencode_pipelines.core.steps import StepSequence
from opencode_pipelines.core.models import PipelineContext

@dataclass
class MockContext:
    start_at: Optional[str] = None
    executed_steps: list[str] = field(default_factory=list)
    tactical_loop: int = 0
    max_tactical_retries: int = 2
    plan: str = "some-plan"
    strategic_loop: int = 0
    total_loops: int = 0
    gating: Optional[Any] = None

    def replace(self, **kwargs):
        return replace(self, **kwargs)

def test_step_sequence_start_at():
    """Test that StepSequence respects start_at."""
    executed = []

    def step1(ctx):
        executed.append("step1")
        return ctx

    def step2(ctx):
        executed.append("step2")
        return ctx

    def step3(ctx):
        executed.append("step3")
        return ctx

    # Case 1: Start at the beginning
    ctx = MockContext()
    from opencode_pipelines.core.gating import GatingManager
    ctx.gating = GatingManager(target=None)
    seq = StepSequence(start_at=None)
    seq.add("step1", "Step 1", step1)
    seq.add("step2", "Step 2", step2)
    seq.add("step3", "Step 3", step3)
    seq._execute(ctx)
    assert executed == ["step1", "step2", "step3"], f"Expected [step1, step2, step3], got {executed}"

    # Case 2: Start at step2
    executed = []
    ctx = MockContext(start_at="step2")
    ctx.gating = GatingManager(target="step2")
    seq = StepSequence() # Should fallback to ctx.start_at
    seq.add("step1", "Step 1", step1)
    seq.add("step2", "Step 2", step2)
    seq.add("step3", "Step 3", step3)
    seq._execute(ctx)
    assert executed == ["step2", "step3"], f"Expected [step2, step3], got {executed}"

def test_nested_step_sequence_start_at():
    """Test that nested StepSequences respect start_at."""
    executed = []

    def step1(ctx):
        executed.append("step1")
        return ctx

    def step2_1(ctx):
        executed.append("step2_1")
        return ctx

    def step2_2(ctx):
        executed.append("step2_2")
        return ctx

    def step3(ctx):
        executed.append("step3")
        return ctx

    # Nested sequence
    sub_seq = StepSequence()
    sub_seq.add("step2_1", "Step 2.1", step2_1)
    sub_seq.add("step2_2", "Step 2.2", step2_2)

    seq = StepSequence()
    seq.add("step1", "Step 1", step1)
    seq.add("step2", "Step 2", sub_seq)
    seq.add("step3", "Step 3", step3)

    from opencode_pipelines.core.gating import GatingManager
    ctx = MockContext(start_at="step2_2")
    ctx.gating = GatingManager(target="step2_2")
    seq._execute(ctx)

    assert executed == ["step2_2", "step3"], f"Expected [step2_2, step3], got {executed}"

def test_full_qa_sim():
    """Simulate the full QA pipeline structure."""
    executed = []

    def step_fn(slug):
        def fn(ctx):
            executed.append(slug)
            return ctx
        return fn

    # Tactical sequence
    def get_tactical_sequence(ctx):
        seq = (StepSequence()
                .add("implement", "Implement", step_fn("implement"))
                .add("run_tests", "Run Tests", step_fn("run_tests"))
                .add("validate", "Validate", step_fn("validate")))
        return seq

    def tactical_iteration(ctx):
        ctx = ctx.replace(total_loops=ctx.total_loops + 1, tactical_loop=ctx.tactical_loop + 1)
        ctx = get_tactical_sequence(ctx)._execute(ctx)
        return ctx

    # Strategic sequence
    def get_strategic_sequence(ctx):
        seq = (StepSequence()
                .add("analyze", "Analyze", step_fn("analyze"))
                .add("plan", "Plan", step_fn("plan"))
                .add("review", "Review", step_fn("review"))
                .add("tactical", "Tactical Loop", tactical_iteration, child_slugs=["implement", "run_tests", "validate"]))
        return seq

    # Case: start-at="implement" but from strategic level
    executed = []
    from opencode_pipelines.core.gating import GatingManager
    ctx = MockContext(start_at="implement", max_tactical_retries=1)
    ctx.gating = GatingManager(target="implement")
    seq = get_strategic_sequence(ctx)
    seq._execute(ctx)
    assert executed == ["implement", "run_tests", "validate"], f"Expected [implement, run_tests, validate], got {executed}"

