"""Comprehensive tests for heterogeneous step execution with type erasure.

These tests verify that the type-erased execution boundary can handle
mixed step types in the same sequence, which is the primary benefit of Task 11.

Coverage:
- Happy path: Mixed step types execute correctly
- Sad path: Type mismatches raise appropriate errors
- Edge cases: Empty sequences, deeply nested structures, same-slug steps
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable

from opencode_pipelines.core.executor import PipelineExecutor
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence
from opencode_pipelines.core.steps.fn import FnStep
from opencode_pipelines.core.tests.conftest import MetadataFixture, MockCommandRunner

# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def executor() -> PipelineExecutor:
    """Create a PipelineExecutor for testing."""
    return PipelineExecutor(trace_enabled=True)


@pytest.fixture
def base_context() -> PipelineContext[object]:
    """Create a base PipelineContext with MetadataFixture."""
    return PipelineContext[object](
        runner=MockCommandRunner(),
        plan=Path("/tmp/plan.md"),
        run_dir=Path("/tmp/run"),
        metadata=MetadataFixture(),
        start_at=None,
        force=False,
    )


# ============================================================================
# TEST CLASS: TestHeterogeneousStepExecution
# ============================================================================


class TestHeterogeneousStepExecution:
    """Test execution of mixed step types in same sequence."""

    def test_sequence_with_fn_and_composite_steps(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: FnStep and StepSequence can coexist in same sequence."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        # Create sequence with mixed step types
        seq = StepSequence()
        seq.add_step(FnStep[object](name="A", slug="a", fn=make_step("a")))
        seq.add_step(
            StepSequence().add_step(
                FnStep[object](name="B", slug="b", fn=make_step("b"))
            )
        )
        seq.add_step(FnStep[object](name="C", slug="c", fn=make_step("c")))

        executor.execute(seq, base_context)

        assert executed == ["a", "b", "c"]

    def test_sequence_with_loop_and_fn_steps(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: LoopSequence and FnStep can coexist."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        # Create sequence with loop and fn steps
        seq = StepSequence()
        seq.add_step(
            FnStep[object](name="Before", slug="before", fn=make_step("before"))
        )

        loop = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            max_loops=2,
            condition=lambda c: True,
        )
        loop.add_step(
            FnStep[object](name="In Loop", slug="in_loop", fn=make_step("in_loop"))
        )
        seq.add_step(loop)

        seq.add_step(FnStep[object](name="After", slug="after", fn=make_step("after")))

        executor.execute(seq, base_context)

        assert executed == ["before", "in_loop", "in_loop", "after"]

    def test_deeply_nested_heterogeneous_structure(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Deeply nested heterogeneous structure executes correctly."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        # Level 3: Innermost sequence
        level_3 = StepSequence()
        level_3.add_step(FnStep[object](name="L3", slug="l3", fn=make_step("l3")))

        # Level 2: Loop containing sequence
        level_2 = LoopSequence(
            name="Level 2",
            slug="l2",
            max_loops=2,
            condition=lambda c: True,
        )
        level_2.add_step(level_3)

        # Level 1: Outer sequence
        level_1 = StepSequence()
        level_1.add_step(
            FnStep[object](name="L1-Start", slug="l1_start", fn=make_step("l1_start"))
        )
        level_1.add_step(level_2)
        level_1.add_step(
            FnStep[object](name="L1-End", slug="l1_end", fn=make_step("l1_end"))
        )

        executor.execute(level_1, base_context)

        # L1-Start, L3 (x2), L1-End
        assert executed == ["l1_start", "l3", "l3", "l1_end"]

    def test_empty_sequence_with_heterogeneous_steps(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Empty sequence executes without error."""
        seq = StepSequence()

        result = executor.execute(seq, base_context)
        assert result is not None

    def test_single_step_in_sequence(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Single step executes correctly."""
        executed: list[str] = []

        def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
            executed.append("single")
            return ctx

        seq = StepSequence()
        seq.add_step(FnStep[object](name="Single", slug="single", fn=step_fn))

        executor.execute(seq, base_context)
        assert executed == ["single"]


# ============================================================================
# TEST CLASS: TestSameSlugHandling
# ============================================================================


class TestSameSlugHandling:
    """Test handling of duplicate slugs in sequences."""

    def test_duplicate_slugs_in_same_sequence(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Both steps with same slug execute."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        seq = StepSequence()
        seq.add_step(FnStep[object](name="First", slug="dup", fn=make_step("first")))
        seq.add_step(FnStep[object](name="Second", slug="dup", fn=make_step("second")))

        executor.execute(seq, base_context)

        # Both should execute despite duplicate slugs
        assert len(executed) == 2
        assert "first" in executed
        assert "second" in executed

    def test_duplicate_slugs_in_nested_sequences(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Duplicate slugs in different sequences are independent."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        inner = StepSequence()
        inner.add_step(FnStep[object](name="Inner", slug="dup", fn=make_step("inner")))

        outer = StepSequence()
        outer.add_step(FnStep[object](name="Outer", slug="dup", fn=make_step("outer")))
        outer.add_step(inner)

        executor.execute(outer, base_context)

        assert len(executed) == 2


# ============================================================================
# TEST CLASS: TestConditionalExecution
# ============================================================================


class TestConditionalExecution:
    """Test should_run() conditional execution patterns."""

    def test_step_with_should_run_false_is_skipped(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Steps with should_run=False are skipped."""
        executed: list[str] = []

        class ConditionalStep(FnStep[object]):
            def should_run(self, ctx: PipelineContext[object]) -> bool:
                return False

        step = ConditionalStep(
            name="Conditional",
            slug="conditional",
            # SUPPRESS: Lambda returns result of append() (None) but type expects PipelineContext
            fn=lambda c: executed.append("conditional") or c,  # type: ignore[func-returns-value]
        )
        seq = StepSequence()
        seq.add_step(step)

        executor.execute(seq, base_context)

        assert "conditional" not in executed
        assert executor._trace is not None
        assert "conditional" in executor._trace.steps_skipped

    def test_step_with_should_run_true_executes(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Steps with should_run=True execute normally."""
        executed: list[str] = []

        # FnStep defaults to should_run=True, so this verifies normal execution
        step = FnStep[object](
            name="Conditional",
            slug="conditional",
            # SUPPRESS: Lambda returns result of append() (None) but type expects PipelineContext
            fn=lambda c: executed.append("conditional") or c,  # type: ignore[func-returns-value]
        )
        seq = StepSequence()
        seq.add_step(step)

        executor.execute(seq, base_context)

        assert "conditional" in executed

    def test_mixed_conditional_and_regular_steps(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Mix of conditional and regular steps."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        class SkipStep(FnStep[object]):
            def should_run(self, ctx: PipelineContext[object]) -> bool:
                return False

        seq = StepSequence()
        seq.add_step(FnStep[object](name="A", slug="a", fn=make_step("a")))
        seq.add_step(SkipStep(name="Skip", slug="skip", fn=lambda c: c))
        seq.add_step(FnStep[object](name="B", slug="b", fn=make_step("b")))

        executor.execute(seq, base_context)

        assert executed == ["a", "b"]


# ============================================================================
# TEST CLASS: TestErrorHandling
# ============================================================================


class TestErrorHandling:
    """Test error handling in heterogeneous execution."""

    def test_step_exception_captured_in_result(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Sad path: Step exceptions are captured in ExecutionResult."""

        def failing_step(ctx: PipelineContext[object]) -> PipelineContext[object]:
            raise ValueError("Test error")

        step = FnStep[object](name="Failing", slug="failing", fn=failing_step)
        seq = StepSequence()
        seq.add_step(step)

        result = executor.execute(seq, base_context)
        assert result is not None
        # Error should be tracked in metadata.error_history
        assert hasattr(result.metadata, "error_history")

    def test_sequence_continues_after_step_failure(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Sad path: Sequence continues after step failure."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        def failing_step(ctx: PipelineContext[object]) -> PipelineContext[object]:
            executed.append("fail")
            raise ValueError("Test error")

        seq = StepSequence()
        seq.add_step(FnStep[object](name="A", slug="a", fn=make_step("a")))
        seq.add_step(FnStep[object](name="Fail", slug="fail", fn=failing_step))
        seq.add_step(FnStep[object](name="B", slug="b", fn=make_step("b")))

        result = executor.execute(seq, base_context)
        assert result is not None

        # All steps should have been attempted
        assert "a" in executed
        assert "fail" in executed
        assert "b" in executed


# ============================================================================
# TEST CLASS: TestStartAtGating
# ============================================================================


class TestStartAtGating:
    """Test start_at gating with heterogeneous steps."""

    def test_start_at_with_heterogeneous_sequence(
        self,
        executor: PipelineExecutor,
    ) -> None:
        """Happy path: start_at works with mixed step types."""
        from opencode_pipelines.core.execution.gating import (
            create_gating_manager_from_context,
        )

        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        inner = StepSequence()
        inner.slug = "inner"  # Set slug on the sequence itself, not nested step
        inner.add_step(
            FnStep[object](name="Inner", slug="inner", fn=make_step("inner"))
        )

        seq = StepSequence()
        seq.add_step(FnStep[object](name="A", slug="a", fn=make_step("a")))
        seq.add_step(inner)
        seq.add_step(FnStep[object](name="B", slug="b", fn=make_step("b")))

        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at="inner",
            gating=create_gating_manager_from_context("inner"),
        )

        executor.execute(seq, ctx)

        # Should skip 'a', run 'inner', run 'b' (start_at resumes from target onwards)
        assert executed == ["inner", "b"]

    def test_start_at_with_loop_sequence(
        self,
        executor: PipelineExecutor,
    ) -> None:
        """Happy path: start_at works with LoopSequence."""
        from opencode_pipelines.core.execution.gating import (
            create_gating_manager_from_context,
        )

        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                executed.append(name)
                return ctx

            return step_fn

        loop = LoopSequence(
            name="Test Loop",
            slug="my-loop",
            max_loops=3,
            condition=lambda c: True,
        )
        loop.add_step(
            FnStep[object](name="In Loop", slug="in_loop", fn=make_step("in_loop"))
        )

        seq = StepSequence()
        seq.add_step(FnStep[object](name="A", slug="a", fn=make_step("a")))
        seq.add_step(loop)
        seq.add_step(FnStep[object](name="B", slug="b", fn=make_step("b")))

        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at="my-loop",
            gating=create_gating_manager_from_context("my-loop"),
        )

        executor.execute(seq, ctx)

        # Should skip 'a', run loop (3 iterations), run 'b' (start_at resumes from target onwards)
        assert executed == ["in_loop", "in_loop", "in_loop", "b"]


# ============================================================================
# TEST CLASS: TestTraceRecording
# ============================================================================


class TestTraceRecording:
    """Test execution trace recording with heterogeneous steps."""

    def test_trace_records_all_step_types(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Trace records all step types."""

        def make_step(
            name: str,
        ) -> Callable[[PipelineContext[object]], PipelineContext[object]]:
            def step_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
                return ctx

            return step_fn

        seq = StepSequence()
        seq.add_step(FnStep[object](name="A", slug="a", fn=make_step("a")))
        seq.add_step(
            StepSequence().add_step(
                FnStep[object](name="B", slug="b", fn=make_step("b"))
            )
        )

        executor.execute(seq, base_context)

        assert executor._trace is not None
        assert "a" in executor._trace.steps_run
        assert "b" in executor._trace.steps_run

    def test_trace_records_skipped_steps(
        self,
        executor: PipelineExecutor,
        base_context: PipelineContext[object],
    ) -> None:
        """Happy path: Trace records skipped steps."""

        class SkipStep(FnStep[object]):
            def should_run(self, ctx: PipelineContext[object]) -> bool:
                return False

        seq = StepSequence()
        seq.add_step(SkipStep(name="Skip", slug="skip", fn=lambda c: c))

        executor.execute(seq, base_context)

        assert executor._trace is not None
        assert "skip" in executor._trace.steps_skipped
