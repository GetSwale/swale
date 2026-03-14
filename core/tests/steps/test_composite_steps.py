# Test file for CompositeStep hierarchy (LoopSequence, StepSequence)

"""Unit tests for CompositeStep, LoopSequence, and StepSequence classes."""

from collections.abc import Callable
from typing import Any, TypeVar

from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.steps.composite import (
    CompositeStep,
    LoopSequence,
    StepSequence,
)
from opencode_pipelines.core.steps.simple import SimpleStep
from opencode_pipelines.core.tests.conftest import (
    MetadataFixture as TestMetadata,
)
from opencode_pipelines.core.tests.conftest import (
    MockCommandRunner,
    MockPipelineContext,
)

T = TypeVar("T")


class TestBaseStepInheritance:
    """Tests for BaseStep abstract base class inheritance."""

    def test_simplestep_is_base_step(self) -> None:
        """Verify SimpleStep is a valid BaseStep."""
        from opencode_pipelines.core.steps.base import BaseStep
        step: SimpleStep[TestMetadata] = SimpleStep(
            name="Test", slug="test", fn=lambda c: c
        )
        assert isinstance(step, BaseStep), (
            "SimpleStep should inherit from BaseStep"
        )

    def test_compositestep_is_base_step(self) -> None:
        """Verify CompositeStep inherits from BaseStep."""
        seq: StepSequence[TestMetadata] = StepSequence()
        assert isinstance(seq, CompositeStep), "CompositeStep should be a CompositeStep"

    def test_loopsequence_is_base_step(self) -> None:
        """Verify LoopSequence inherits from BaseStep."""
        loop: LoopSequence[TestMetadata] = LoopSequence(name="Test", slug="test")
        assert isinstance(loop, CompositeStep), "LoopSequence should be a CompositeStep"


class TestContainsSlug:
    """Tests for contains_slug functionality across the hierarchy."""

    def test_simplestep_contains_own_slug(self) -> None:
        """Test that SimpleStep contains its own slug."""
        step: SimpleStep[TestMetadata] = SimpleStep(
            name="Test", slug="test-slug", fn=lambda c: c
        )
        assert step.contains_slug("test-slug") is True

    def test_simplestep_contains_child_slugs(self) -> None:
        """Test that SimpleStep contains its child slugs."""
        step: SimpleStep[TestMetadata] = SimpleStep(
            name="Test",
            slug="parent",
            fn=lambda c: c,
            child_slugs=["child-1", "child-2"],
        )
        assert step.contains_slug("child-1") is True
        assert step.contains_slug("child-2") is True

    def test_simplestep_does_not_contain_other_slugs(self) -> None:
        """Test that SimpleStep doesn't contain unrelated slugs."""
        step: SimpleStep[TestMetadata] = SimpleStep(
            name="Test", slug="test", fn=lambda c: c
        )
        assert step.contains_slug("other-slug") is False

    def test_contains_slug_nested_sequence(self) -> None:
        """Test recursive slug detection across nested sequences."""
        inner: StepSequence[TestMetadata] = StepSequence()
        inner.add_step(SimpleStep("inner_1", "inner-1", lambda c: c))

        outer: StepSequence[TestMetadata] = StepSequence()
        outer.add_step(SimpleStep("outer", "outer", lambda c: c))
        outer.add_sequence(inner)

        assert outer.contains_slug("inner-1") is True
        assert outer.contains_slug("outer") is True
        assert outer.contains_slug("nonexistent") is False


class TestStepSequence:
    """Tests for StepSequence composite pattern."""

    def test_stepsequence_add_simplestep(self, fake_runner: MockCommandRunner) -> None:
        """Test adding SimpleStep to sequence."""
        seq: StepSequence[TestMetadata] = StepSequence()

        def step_fn(
            ctx: PipelineContext[TestMetadata],
        ) -> PipelineContext[TestMetadata]:
            return ctx

        result: StepSequence[TestMetadata] = seq.add_step(SimpleStep("Name", "slug", step_fn))

        assert len(seq.steps) == 1, "Should have one step"
        assert isinstance(seq.steps[0], SimpleStep), "Added step should be SimpleStep"
        assert result is seq, "add_step should return self for chaining"

    def test_stepsequence_add_nested_sequence(
        self, fake_runner: MockCommandRunner
    ) -> None:
        """Test adding nested sequence to sequence."""
        inner: StepSequence[TestMetadata] = StepSequence()
        inner.add_step(SimpleStep("inner", "inner-slug", lambda c: c))

        outer: StepSequence[TestMetadata] = StepSequence()
        result: StepSequence[TestMetadata] = outer.add_sequence(inner)

        assert len(outer.steps) == 1, "Should have one step"
        assert isinstance(outer.steps[0], StepSequence), "Added should be StepSequence"
        assert result is outer, "add_sequence should return self for chaining"

    def test_stepsequence_contains_slug_from_children(
        self, fake_runner: MockCommandRunner
    ) -> None:
        """Test that StepSequence contains slugs from child steps."""
        seq: StepSequence[TestMetadata] = StepSequence()
        seq.add_step(SimpleStep("step1", "slug-1", lambda c: c))
        seq.add_step(SimpleStep("step2", "slug-2", lambda c: c))

        assert seq.contains_slug("slug-1") is True
        assert seq.contains_slug("slug-2") is True
        assert seq.contains_slug("nonexistent") is False


class TestStepSequenceExecution:
    """Tests for StepSequence execution behavior."""

    def test_stepsequence_basic_execution(self, fake_runner: MockCommandRunner) -> None:
        """Test basic sequential step execution."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[TestMetadata]], PipelineContext[TestMetadata]]:
            def step_fn(
                ctx: PipelineContext[TestMetadata],
            ) -> PipelineContext[TestMetadata]:
                executed.append(name)
                return ctx

            return step_fn

        seq: StepSequence[TestMetadata] = StepSequence()
        seq.add_step(SimpleStep("step1", "s1", make_step("step1")))
        seq.add_step(SimpleStep("step2", "s2", make_step("step2")))

        ctx: MockPipelineContext[TestMetadata] = MockPipelineContext(
            runner=fake_runner, metadata=TestMetadata()
        )
        seq._execute(ctx)

        assert executed == ["step1", "step2"], (
            f"Steps should execute in order: {executed}"
        )

    def test_stepsequence_sequential_gating(
        self, fake_runner: MockCommandRunner
    ) -> None:
        """Test sequential gating with start_at parameter."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[TestMetadata]], PipelineContext[TestMetadata]]:
            def step_fn(
                ctx: PipelineContext[TestMetadata],
            ) -> PipelineContext[TestMetadata]:
                executed.append(name)
                return ctx

            return step_fn

        seq: StepSequence[TestMetadata] = StepSequence()
        seq.add_step(SimpleStep("step1", "s1", make_step("step1")))
        seq.add_step(SimpleStep("step2", "s2", make_step("step2")))

        ctx: MockPipelineContext[TestMetadata] = MockPipelineContext(
            start_at="s2", runner=fake_runner, metadata=TestMetadata()
        )
        seq._execute(ctx)

        assert executed == ["step2"], f"Should skip to s2: {executed}"


class TestLoopSequenceBasic:
    """Tests for basic LoopSequence functionality."""

    def test_loop_sequence_repeats_until_condition(
        self, fake_runner: MockCommandRunner
    ) -> None:
        """Test that LoopSequence repeats until condition is met."""
        from opencode_pipelines.core.executor import PipelineExecutor

        def check_condition(ctx: PipelineContext[TestMetadata]) -> bool:
            return ctx.total_loops < 3

        def increment_loop(
            ctx: PipelineContext[TestMetadata],
        ) -> PipelineContext[TestMetadata]:
            return ctx

        inner_seq: StepSequence[TestMetadata] = StepSequence().add_step(
            SimpleStep("increment", "inc", increment_loop)
        )

        seq: LoopSequence[TestMetadata] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            steps=inner_seq,
            condition=check_condition,
            max_loops=10,
        )

        ctx: MockPipelineContext[TestMetadata] = MockPipelineContext(
            total_loops=0, runner=fake_runner, metadata=TestMetadata()
        )
        executor: PipelineExecutor[Any] = PipelineExecutor(trace_enabled=False)
        result: PipelineContext[TestMetadata] = executor.execute(seq, ctx)

        assert result.total_loops == 3

    def test_loop_sequence_max_iterations(self, fake_runner: MockCommandRunner) -> None:
        """Test that LoopSequence respects max_loops limit."""
        from opencode_pipelines.core.executor import PipelineExecutor

        def always_true(ctx: PipelineContext[TestMetadata]) -> bool:
            return True

        def increment_loop(
            ctx: PipelineContext[TestMetadata],
        ) -> PipelineContext[TestMetadata]:
            return ctx

        inner_seq: StepSequence[TestMetadata] = StepSequence().add_step(
            SimpleStep("increment", "inc", increment_loop)
        )

        seq: LoopSequence[TestMetadata] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            steps=inner_seq,
            condition=always_true,
            max_loops=5,
        )

        ctx: MockPipelineContext[TestMetadata] = MockPipelineContext(
            total_loops=0, runner=fake_runner, metadata=TestMetadata()
        )
        executor: PipelineExecutor[Any] = PipelineExecutor(trace_enabled=False)
        result: PipelineContext[TestMetadata] = executor.execute(seq, ctx)

        assert result.total_loops == 5

    def test_loop_sequence_with_nested_steps(
        self, fake_runner: MockCommandRunner
    ) -> None:
        """Test LoopSequence with nested StepSequence."""
        from opencode_pipelines.core.executor import PipelineExecutor

        executed: list[str] = []

        def check_condition(ctx: PipelineContext[TestMetadata]) -> bool:
            return ctx.total_loops < 2

        def run_inner(
            ctx: PipelineContext[TestMetadata],
        ) -> PipelineContext[TestMetadata]:
            executed.append("inner")
            return ctx

        inner_seq: StepSequence[TestMetadata] = StepSequence().add_step(
            SimpleStep("inner", "i", run_inner)
        )

        seq: LoopSequence[TestMetadata] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            steps=inner_seq,
            condition=check_condition,
            max_loops=5,
        )

        ctx: MockPipelineContext[TestMetadata] = MockPipelineContext(
            total_loops=0, runner=fake_runner, metadata=TestMetadata()
        )
        executor: PipelineExecutor[Any] = PipelineExecutor(trace_enabled=False)
        executor.execute(seq, ctx)

        assert executed == ["inner", "inner"], f"Should execute twice: {executed}"

    def test_loop_sequence_initial_execution(
        self, fake_runner: MockCommandRunner
    ) -> None:
        """Test that LoopSequence executes at least once."""
        from opencode_pipelines.core.executor import PipelineExecutor

        executed: list[str] = []

        def check_condition(ctx: PipelineContext[TestMetadata]) -> bool:
            return True

        def run_once(
            ctx: PipelineContext[TestMetadata],
        ) -> PipelineContext[TestMetadata]:
            executed.append("run")
            return ctx

        inner_seq: StepSequence[TestMetadata] = StepSequence().add_step(
            SimpleStep("once", "o", run_once)
        )

        seq: LoopSequence[TestMetadata] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            steps=inner_seq,
            condition=check_condition,
            max_loops=1,
        )

        ctx: MockPipelineContext[TestMetadata] = MockPipelineContext(
            runner=fake_runner, metadata=TestMetadata()
        )
        executor: PipelineExecutor[Any] = PipelineExecutor(trace_enabled=False)
        executor.execute(seq, ctx)

        assert executed == ["run"], f"Should execute at least once: {executed}"


class TestStepSequenceTacticalMapping:
    """Tests for tactical mapping with child_slugs."""
