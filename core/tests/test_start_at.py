import os
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Callable, List, Optional

if TYPE_CHECKING:
    from opencode_pipelines.core.gating import GatingManager

from opencode_pipelines.core.steps import StepSequence
from opencode_pipelines.core.models import PipelineContext


@dataclass
class MockContext:
    start_at: Optional[str] = None
    executed_steps: List[str] = field(default_factory=list)
    tactical_loop: int = 0
    max_tactical_retries: int = 2
    plan: str = "some-plan"
    strategic_loop: int = 0
    total_loops: int = 0
    gating: Optional["GatingManager"] = None

    def replace(self, **kwargs: Any) -> "MockContext":
        return replace(self, **kwargs)


def test_step_sequence_start_at() -> None:
    """Test that StepSequence respects start_at."""
    executed: List[str] = []

    def step1(ctx: MockContext) -> MockContext:
        executed.append("step1")
        return ctx

    def step2(ctx: MockContext) -> MockContext:
        executed.append("step2")
        return ctx

    def step3(ctx: MockContext) -> MockContext:
        executed.append("step3")
        return ctx

    # Case 1: Start at the beginning
    ctx = MockContext()  # type: MockContext
    from opencode_pipelines.core.gating import GatingManager
    ctx.gating = GatingManager(target=None)  # type: ignore[assignment]
    seq = StepSequence(start_at=None)  # type: StepSequence
    seq.add("step1", "Step 1", step1)  # type: ignore[arg-type]
    seq.add("step2", "Step 2", step2)  # type: ignore[arg-type]
    seq.add("step3", "Step 3", step3)  # type: ignore[arg-type]
    seq._execute(ctx)  # type: ignore[arg-type]
    assert executed == ["step1", "step2", "step3"], f"Expected [step1, step2, step3], got {executed}"

    # Case 2: Start at step2
    executed = []
    ctx2 = MockContext(start_at="step2")  # type: MockContext
    ctx2.gating = GatingManager(target="step2")  # type: ignore[assignment]
    seq2: StepSequence = StepSequence()  # Should fallback to ctx.start_at
    seq2.add("step1", "Step 1", step1)  # type: ignore[arg-type]
    seq2.add("step2", "Step 2", step2)  # type: ignore[arg-type]
    seq2.add("step3", "Step 3", step3)  # type: ignore[arg-type]
    seq2._execute(ctx2)  # type: ignore[arg-type]
    assert executed == ["step2", "step3"], f"Expected [step2, step3], got {executed}"

def test_nested_step_sequence_start_at() -> None:
    """Test that nested StepSequences respect start_at."""
    executed: List[str] = []

    def step1(ctx: MockContext) -> MockContext:
        executed.append("step1")
        return ctx

    def step2_1(ctx: MockContext) -> MockContext:
        executed.append("step2_1")
        return ctx

    def step2_2(ctx: MockContext) -> MockContext:
        executed.append("step2_2")
        return ctx

    def step3(ctx: MockContext) -> MockContext:
        executed.append("step3")
        return ctx

    # Nested sequence
    sub_seq = StepSequence()  # type: StepSequence
    sub_seq.add("step2_1", "Step 2.1", step2_1)  # type: ignore[arg-type]
    sub_seq.add("step2_2", "Step 2.2", step2_2)  # type: ignore[arg-type]

    seq = StepSequence()  # type: StepSequence
    seq.add("step1", "Step 1", step1)  # type: ignore[arg-type]
    seq.add("step2", "Step 2", sub_seq)
    seq.add("step3", "Step 3", step3)  # type: ignore[arg-type]

    from opencode_pipelines.core.gating import GatingManager
    ctx = MockContext(start_at="step2_2")  # type: MockContext
    ctx.gating = GatingManager(target="step2_2")  # type: ignore[assignment]
    seq._execute(ctx)  # type: ignore[arg-type]

    assert executed == ["step2_2", "step3"], f"Expected [step2_2, step3], got {executed}"

def test_full_qa_sim() -> None:
    """Simulate the full QA pipeline structure."""
    executed: List[str] = []

    def step_fn(slug: str) -> Callable[[MockContext], MockContext]:
        def fn(ctx: MockContext) -> MockContext:
            executed.append(slug)
            return ctx
        return fn

    # Tactical sequence
    def get_tactical_sequence(ctx: MockContext) -> StepSequence:  # type: ignore[type-arg]
        seq: StepSequence = (StepSequence()  # type: ignore[assignment]
                .add("implement", "Implement", step_fn("implement"))  # type: ignore[arg-type]
                .add("run_tests", "Run Tests", step_fn("run_tests"))  # type: ignore[arg-type]
                .add("validate", "Validate", step_fn("validate")))  # type: ignore[arg-type]
        return seq

    def tactical_iteration(ctx: MockContext) -> MockContext:  # type: ignore[type-arg]
        ctx = ctx.replace(total_loops=ctx.total_loops + 1, tactical_loop=ctx.tactical_loop + 1)
        ctx = get_tactical_sequence(ctx)._execute(ctx)  # type: ignore[arg-type, assignment]
        return ctx

    # Strategic sequence
    def get_strategic_sequence(ctx: MockContext) -> StepSequence:  # type: ignore[type-arg]
        seq: StepSequence = (StepSequence()  # type: ignore[assignment]
                .add("analyze", "Analyze", step_fn("analyze"))  # type: ignore[arg-type]
                .add("plan", "Plan", step_fn("plan"))  # type: ignore[arg-type]
                .add("review", "Review", step_fn("review"))  # type: ignore[arg-type]
                .add("tactical", "Tactical Loop", tactical_iteration, child_slugs=["implement", "run_tests", "validate"]))  # type: ignore[arg-type]
        return seq

    # Case: start-at="implement" but from strategic level
    executed = []
    from opencode_pipelines.core.gating import GatingManager
    ctx = MockContext(start_at="implement", max_tactical_retries=1)  # type: MockContext
    ctx.gating = GatingManager(target="implement")  # type: ignore[assignment]
    seq: StepSequence = get_strategic_sequence(ctx)  # type: ignore[type-arg]
    seq._execute(ctx)  # type: ignore[arg-type]
    assert executed == ["implement", "run_tests", "validate"], f"Expected [implement, run_tests, validate], got {executed}"

