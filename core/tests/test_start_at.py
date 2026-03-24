from collections.abc import Callable
from pathlib import Path

from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.steps.composite import StepSequence
from opencode_pipelines.core.steps.fn import FnStep
from opencode_pipelines.core.tests.conftest import (
    MockCommandRunner,
    MockPipelineContext,
)


def test_step_sequence_start_at() -> None:
    """Test that StepSequence respects start_at."""
    executed: list[str] = []

    def step1(ctx: PipelineContext[object]) -> PipelineContext[object]:
        executed.append("step1")
        return ctx

    def step2(ctx: PipelineContext[object]) -> PipelineContext[object]:
        executed.append("step2")
        return ctx

    def step3(ctx: PipelineContext[object]) -> PipelineContext[object]:
        executed.append("step3")
        return ctx

    tmp_path = Path("/tmp/test_start_at")

    # Case 1: Start at the beginning
    runner = MockCommandRunner()
    seq: StepSequence[object] = StepSequence(start_at=None)
    seq.add_step(FnStep(name="Step 1", slug="step1", fn=step1))
    seq.add_step(FnStep(name="Step 2", slug="step2", fn=step2))
    seq.add_step(FnStep(name="Step 3", slug="step3", fn=step3))

    ctx: MockPipelineContext[object] = MockPipelineContext(
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        metadata=None,
    )
    seq._execute(ctx)
    assert executed == ["step1", "step2", "step3"], (
        f"Expected [step1, step2, step3], got {executed}"
    )

    # Case 2: Start at step2
    executed = []
    ctx2: MockPipelineContext[object] = MockPipelineContext(
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        start_at="step2",
        metadata=None,
    )
    seq2: StepSequence[object] = StepSequence()
    seq2.add_step(FnStep(name="Step 1", slug="step1", fn=step1))
    seq2.add_step(FnStep(name="Step 2", slug="step2", fn=step2))
    seq2.add_step(FnStep(name="Step 3", slug="step3", fn=step3))
    seq2._execute(ctx2)
    assert executed == ["step2", "step3"], f"Expected [step2, step3], got {executed}"


def test_nested_step_sequence_start_at() -> None:
    """Test that nested StepSequences respect start_at."""
    executed: list[str] = []

    def step1(ctx: PipelineContext[object]) -> PipelineContext[object]:
        executed.append("step1")
        return ctx

    def step2_1(ctx: PipelineContext[object]) -> PipelineContext[object]:
        executed.append("step2_1")
        return ctx

    def step2_2(ctx: PipelineContext[object]) -> PipelineContext[object]:
        executed.append("step2_2")
        return ctx

    def step3(ctx: PipelineContext[object]) -> PipelineContext[object]:
        executed.append("step3")
        return ctx

    tmp_path = Path("/tmp/test_nested_start_at")
    runner = MockCommandRunner()

    # Nested sequence
    sub_seq: StepSequence[object] = StepSequence()
    sub_seq.add_step(FnStep(name="Step 2.1", slug="step2_1", fn=step2_1))
    sub_seq.add_step(FnStep(name="Step 2.2", slug="step2_2", fn=step2_2))

    seq: StepSequence[object] = StepSequence()
    seq.add_step(FnStep(name="Step 1", slug="step1", fn=step1))
    seq.add_sequence(sub_seq)
    seq.add_step(FnStep(name="Step 3", slug="step3", fn=step3))

    ctx: MockPipelineContext[object] = MockPipelineContext(
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        start_at="step2_2",
        metadata=None,
    )
    seq._execute(ctx)

    assert executed == ["step2_2", "step3"], (
        f"Expected [step2_2, step3], got {executed}"
    )


def test_full_qa_sim() -> None:
    """Simulate the full QA pipeline structure."""
    executed: list[str] = []

    def step_fn(
        slug: str,
    ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
        def fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
            executed.append(slug)
            return ctx

        return fn

    tmp_path = Path("/tmp/test_full_qa_sim")
    runner = MockCommandRunner()

    # Tactical sequence
    def get_tactical_sequence(ctx: PipelineContext[object]) -> StepSequence[object]:
        seq: StepSequence[object] = StepSequence()
        seq.add_step(
            FnStep(name="Implement", slug="implement", fn=step_fn("implement"))
        )
        seq.add_step(
            FnStep(name="Run Tests", slug="run_tests", fn=step_fn("run_tests"))
        )
        seq.add_step(FnStep(name="Validate", slug="validate", fn=step_fn("validate")))
        return seq

    def tactical_iteration(ctx: PipelineContext[object]) -> None:
        get_tactical_sequence(ctx)._execute(ctx)

    # Strategic sequence
    def get_strategic_sequence(ctx: PipelineContext[object]) -> StepSequence[object]:
        seq: StepSequence[object] = StepSequence()
        seq.add_step(FnStep(name="Analyze", slug="analyze", fn=step_fn("analyze")))
        seq.add_step(FnStep(name="Plan", slug="plan", fn=step_fn("plan")))
        seq.add_step(FnStep(name="Review", slug="review", fn=step_fn("review")))

        tactical_seq = get_tactical_sequence(ctx)
        seq.add_sequence(tactical_seq)

        return seq

    # Case: start-at="implement" but from strategic level
    executed = []
    ctx: MockPipelineContext[object] = MockPipelineContext(
        runner=runner,
        plan=tmp_path / "plan.md",
        run_dir=tmp_path / "run",
        start_at="implement",
        metadata=None,
    )
    seq: StepSequence[object] = get_strategic_sequence(ctx)
    seq._execute(ctx)
    assert executed == ["implement", "run_tests", "validate"], (
        f"Expected [implement, run_tests, validate], got {executed}"
    )
