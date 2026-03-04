# Integration tests for full step hierarchy execution flow

"""End-to-end tests verifying complete pipeline execution through the step hierarchy."""

import os
import pytest
from dataclasses import dataclass, field
from typing import Optional, Any

# Add the source directory to the path so we can import our modules

from opencode_pipelines.core.steps import SimpleStep, StepSequence, LoopSequence


@dataclass
class ExecutionContext:
    """Mock context tracking full execution flow."""
    start_at: Optional[str] = None
    executed_steps: list[str] = field(default_factory=list)
    tactical_loop: int = 0
    max_tactical_retries: int = 2
    plan: str = "some-plan"
    strategic_loop: int = 0
    total_loops: int = 0
    gating: Any = None
    dynamic_fields: dict[str, Any] = field(default_factory=dict)

    def replace(self, **kwargs):
        from dataclasses import replace
        return replace(self, **kwargs)


class TestFullHierarchyExecution:
    """Integration tests for complete step hierarchy execution."""

    def test_full_hierarchy_execution(self):
        """Test execution through full hierarchy with nested sequences."""
        executed = []

        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn

        # Create nested structure: outer -> [outer-1, inner_seq, outer-2]
        inner_seq = StepSequence()
        inner_seq.add_step("inner-1", "i1", make_step("inner-1"))
        inner_seq.add_step("inner-2", "i2", make_step("inner-2"))

        outer_seq = StepSequence()
        outer_seq.add_step("outer-1", "o1", make_step("outer-1"))
        outer_seq.add_sequence(inner_seq)
        outer_seq.add_step("outer-2", "o2", make_step("outer-2"))

        ctx = ExecutionContext()
        result = outer_seq._execute(ctx)

        # Verify execution order and StepResult wrapper
        assert executed == ["outer-1", "inner-1", "inner-2", "outer-2"], \
            f"Steps should execute in order: {executed}"

    def test_start_at_with_hierarchy(self):
        """Test start_at gating with nested hierarchy."""
        executed = []

        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn

        inner_seq = StepSequence()
        inner_seq.add_step("inner-1", "i1", make_step("inner-1"))
        inner_seq.add_step("inner-2", "i2", make_step("inner-2"))

        outer_seq = StepSequence(start_at="i2")
        outer_seq.add_step("outer-1", "o1", make_step("outer-1"))
        outer_seq.add_sequence(inner_seq)
        outer_seq.add_step("outer-2", "o2", make_step("outer-2"))

        ctx = ExecutionContext(start_at="i2")
        result = outer_seq._execute(ctx)

        # Should skip outer-1 and inner-1, only run i2 and o2
        assert executed == ["inner-2", "outer-2"], \
            f"Should start from i2: {executed}"

    def test_loop_sequence_with_gating(self):
        """Test LoopSequence integration with StepSequence gating."""
        executed = []

        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn

        # Helper to create new ExecutionContext with updated total_loops
        def increment_loops(ctx):
            return ctx.replace(total_loops=ctx.total_loops + 1)

        inner = StepSequence().add_step("increment", "inc", increment_loops)

        # Loop until we've done 3 iterations (Double-Gating: exits when condition is False)
        # Iteration 1: total_loops becomes 1 BEFORE. Run happens. cond(1 < 2) True.
        # Iteration 2: total_loops becomes 2 BEFORE. Run happens. cond(2 < 2) False -> exit.
        def should_continue(ctx):
            return ctx.total_loops < 2

        loop_seq = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=should_continue,
            steps=inner,
            max_loops=5
        )

        ctx = ExecutionContext(total_loops=0)
        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(loop_seq, ctx)

        assert result.total_loops == 2

    def test_complex_nested_structure(self):
        """Test complex multi-level nested structure with loops."""
        executed = []

        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn

        # Level 1: Outer loop (2 iterations)
        level_1_inner = StepSequence()
        level_1_inner.add_step("l1-step", "l1s", make_step("l1-step"))

        def check_loop(ctx):
            return ctx.total_loops < 2

        level_1_loop = LoopSequence(
            name="Level 1",
            slug="l1",
            condition=check_loop,
            steps=level_1_inner,
            max_loops=3
        )

        # Level 2: Outer sequence containing loop and standalone step
        outer_seq = StepSequence()
        outer_seq.add_step("start", "s", make_step("start"))
        outer_seq.add_sequence(level_1_loop)
        outer_seq.add_step("end", "e", make_step("end"))

        ctx = ExecutionContext(total_loops=0)
        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(outer_seq, ctx)

        # Iteration 1: total_loops=1. cond(1 < 2) True.
        # Iteration 2: total_loops=2. cond(2 < 2) False -> exit.
        # Expected: start, (l1-step x 2), end
        expected = ["start", "l1-step", "l1-step", "end"]
        assert executed == expected, f"Expected {expected}, got {executed}"


class TestExecutionFlowWithConditionals:
    """Integration tests for conditional execution flows."""

    def test_conditional_step_skipping(self):
        """Test that steps with should_run=False are skipped."""
        executed = []

        class ConditionalStep(SimpleStep):
            def __init__(self, *args, condition=True, **kwargs):
                super().__init__(*args, **kwargs)
                self._condition = condition

            def should_run(self, ctx: ExecutionContext) -> bool:
                return self._condition

        seq = StepSequence()
        seq.add_step("always", "a", lambda c: executed.append("always") or c)

        # Manually create a step that returns its context
        class SkipStep(SimpleStep):
            def should_run(self, ctx):
                return False

        cond_step = SkipStep(name="conditional", slug="c",
                             fn=lambda c: executed.append("conditional") or c)
        seq.add(cond_step)

        seq.add_step("also_always", "aa", lambda c: executed.append("also_always") or c)

        ctx = ExecutionContext()
        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(seq, ctx)

        assert executed == ["always", "also_always"], \
            f"Conditional step should be skipped: {executed}"

    def test_sequential_gating_with_loops(self):
        """Test sequential gating combined with loop sequences."""
        executed = []

        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn

        # Create sequence where tactical is a child of parent
        seq = StepSequence()
        seq.add_step("plan", "plan", make_step("plan"))
        seq.add_step("review", "review", make_step("review"))

        tactical_seq = StepSequence()
        tactical_seq.add_step("implement", "impl", make_step("implement"))
        tactical_seq.add_step("run_tests", "tests", make_step("run_tests"))

        # Wrap with parent that has child_slugs
        seq.add_step("tactical", "tactical",
                     lambda c: tactical_seq._execute(c).ctx,
                     child_slugs=["implement", "run_tests"])

        # Start from implement (child of tactical)
        from opencode_pipelines.core.gating import create_gating_manager_from_context
        ctx = ExecutionContext(start_at="implement")
        ctx.gating = create_gating_manager_from_context("implement")

        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(seq, ctx)

        # Should skip plan, review; run tactical (because it contains implement)
        assert executed == ["implement", "run_tests"], \
            f"Should start from child slug: {executed}"


class TestExecutionFlowEdgeCases:
    """Integration tests for edge cases in execution flow."""

    def test_empty_sequence(self):
        """Test that empty sequence executes without error."""
        seq = StepSequence()

        ctx = ExecutionContext()
        result = seq._execute(ctx)

        assert result.ctx is ctx, "Empty sequence should return context unchanged"

    def test_single_step_sequence(self):
        """Test sequence with single step."""
        executed = []

        seq = StepSequence()
        seq.add_step("single", "s", lambda c: executed.append("single"))

        ctx = ExecutionContext()
        result = seq._execute(ctx)

        assert executed == ["single"], f"Single step should execute: {executed}"

    def test_deeply_nested_sequences(self):
        """Test deeply nested sequence structure (5 levels)."""
        executed = []

        def make_step(name, level):
            def step_fn(ctx):
                executed.append(f"L{level}-{name}")
                return ctx
            return step_fn

        # Level 5 (deepest)
        l5 = StepSequence().add_step("step", "l5s", make_step("step", 5))

        # Level 4
        l4 = StepSequence().add_sequence(l5)

        # Level 3
        l3 = StepSequence().add_sequence(l4)

        # Level 2
        l2 = StepSequence().add_sequence(l3)

        # Level 1 (outermost)
        l1 = StepSequence()
        l1.add_step("start", "l1s", make_step("start", 1))
        l1.add_sequence(l2)
        l1.add_step("end", "l1e", make_step("end", 1))

        ctx = ExecutionContext()
        result = l1._execute(ctx)

        expected = ["L1-start", "L5-step", "L1-end"]
        assert executed == expected, f"Deep nesting order: {executed}"

    def test_loop_with_empty_inner_sequence(self):
        """Test LoopSequence with empty inner sequence."""

        def should_continue(ctx):
            return ctx.total_loops < 2

        # Empty inner sequence
        inner = StepSequence()

        seq = LoopSequence(
            name="Empty Loop",
            slug="empty-loop",
            condition=should_continue,
            steps=inner,
            max_loops=5
        )

        ctx = ExecutionContext(total_loops=0)
        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(seq, ctx)

        # Should still count iterations even with empty inner sequence
        # Iteration 1: total_loops=1. cond(1 < 2) True.
        # Iteration 2: total_loops=2. cond(2 < 2) False -> exit.
        assert result.total_loops == 2

    def test_sequence_with_same_slug_multiple_times(self):
        """Test that duplicate slugs in same sequence are handled."""
        executed = []

        def step1_fn(c):
            executed.append("first")
            return c

        def step2_fn(c):
            executed.append("second")
            return c

        seq = StepSequence()
        seq.add_step("step1", "dup", step1_fn)
        seq.add_step("step2", "dup", step2_fn)  # Same slug

        ctx = ExecutionContext()
        result = seq._execute(ctx)

        # Both steps should execute despite duplicate slugs
        assert len(executed) == 2, f"Both steps should execute: {executed}"
