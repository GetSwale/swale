# Integration tests for full step hierarchy execution flow

"""End-to-end tests verifying complete pipeline execution through the step hierarchy."""

from collections.abc import Callable
from dataclasses import field
from pathlib import Path

from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.steps import FnStep, LoopSequence, StepSequence
from opencode_pipelines.core.tests.conftest import MetadataFixture, MockCommandRunner


class ExecutionContext(PipelineContext[MetadataFixture]):
    """Mock PipelineContext for testing execution flow with additional test-specific fields."""

    # Additional test-specific fields using Any to allow mock flexibility
    executed_steps: list[str] = field(default_factory=list)
    tactical_loop: int = 0
    max_tactical_retries: int = 2
    strategic_loop: int = 0

    def __init__(self, **kwargs: object) -> None:
        """Initialize with support for arbitrary kwargs to allow dynamic attributes.

        This enables the test pattern of reconstructing contexts with additional
        fields like loop iteration counters via type(ctx)(**{**ctx.__dict__, ...}).
        """
        # Extract known PipelineContext fields
        runner = kwargs.pop("runner", None) or MockCommandRunner()
        php_file = kwargs.pop("php_file", Path("/tmp/test.php"))
        rel_path = kwargs.pop("rel_path", "test.php")
        rel_noext = kwargs.pop("rel_noext", "test")
        plan = kwargs.pop("plan", Path("/tmp/test-plan.md"))
        run_dir = kwargs.pop("run_dir", Path("/tmp/runs"))
        start_at = kwargs.pop("start_at", None)
        force = kwargs.pop("force", False)
        gating = kwargs.pop("gating", None)

        metadata = kwargs.pop("metadata", None) or MetadataFixture(
            php_file=php_file,  # type: ignore[arg-type]
            rel_path=rel_path,  # type: ignore[arg-type]
            rel_noext=rel_noext,  # type: ignore[arg-type]
        )

        # Initialize base class first
        super().__init__(
            runner=runner,  # type: ignore[arg-type]
            plan=plan,  # type: ignore[arg-type]
            run_dir=run_dir,  # type: ignore[arg-type]
            metadata=metadata,  # type: ignore[arg-type]
            start_at=start_at,  # type: ignore[arg-type]
            force=force,  # type: ignore[arg-type]
            gating=gating,  # type: ignore[arg-type]
        )

        # Set ExecutionContext-specific fields
        self.executed_steps = kwargs.pop("executed_steps", [])  # type: ignore[assignment]
        self.tactical_loop = kwargs.pop("tactical_loop", 0)  # type: ignore[assignment]
        self.max_tactical_retries = kwargs.pop("max_tactical_retries", 2)  # type: ignore[assignment]
        self.strategic_loop = kwargs.pop("strategic_loop", 0)  # type: ignore[assignment]

        # Set any additional dynamic attributes (like loop iteration counters)
        for key, value in kwargs.items():
            object.__setattr__(self, key, value)


class TestFullHierarchyExecution:
    """Integration tests for complete step hierarchy execution."""

    def test_full_hierarchy_execution(self) -> None:
        """Test execution through full hierarchy with nested sequences."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[
            [PipelineContext[MetadataFixture]], PipelineContext[MetadataFixture]
        ]:
            def step_fn(
                ctx: PipelineContext[MetadataFixture],
            ) -> PipelineContext[MetadataFixture]:
                executed.append(name)
                return ctx

            return step_fn

        # Create nested structure: outer -> [outer-1, inner_seq, outer-2]
        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("inner-1", "i1", make_step("inner-1")))
        inner_seq.add_step(FnStep("inner-2", "i2", make_step("inner-2")))

        outer_seq: StepSequence[MetadataFixture] = StepSequence()
        outer_seq.add_step(FnStep("outer-1", "o1", make_step("outer-1")))
        outer_seq.add_sequence(inner_seq)
        outer_seq.add_step(FnStep("outer-2", "o2", make_step("outer-2")))

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            runner=MockCommandRunner(),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )
        outer_seq._execute(ctx)

        # Verify execution order and StepResult wrapper
        assert executed == ["outer-1", "inner-1", "inner-2", "outer-2"], (
            f"Steps should execute in order: {executed}"
        )

    def test_start_at_with_hierarchy(self) -> None:
        """Test start_at gating with nested hierarchy."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[
            [PipelineContext[MetadataFixture]], PipelineContext[MetadataFixture]
        ]:
            def step_fn(
                ctx: PipelineContext[MetadataFixture],
            ) -> PipelineContext[MetadataFixture]:
                executed.append(name)
                return ctx

            return step_fn

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("inner-1", "i1", make_step("inner-1")))
        inner_seq.add_step(FnStep("inner-2", "i2", make_step("inner-2")))

        outer_seq: StepSequence[MetadataFixture] = StepSequence(start_at="i2")
        outer_seq.add_step(FnStep("outer-1", "o1", make_step("outer-1")))
        outer_seq.add_sequence(inner_seq)
        outer_seq.add_step(FnStep("outer-2", "o2", make_step("outer-2")))

        from opencode_pipelines.core.gating import create_gating_manager_from_context

        ctx = ExecutionContext(
            start_at="i2",
            gating=create_gating_manager_from_context("i2"),
        )
        outer_seq._execute(ctx)

        # Should skip outer-1 and inner-1, only run i2 and o2
        assert executed == ["inner-2", "outer-2"], f"Should start from i2: {executed}"

    def test_loop_sequence_with_gating(self) -> None:
        """Test LoopSequence integration with StepSequence gating."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[
            [PipelineContext[MetadataFixture]], PipelineContext[MetadataFixture]
        ]:
            def step_fn(
                ctx: PipelineContext[MetadataFixture],
            ) -> PipelineContext[MetadataFixture]:
                executed.append(name)
                return ctx

            return step_fn

        # Helper to create new ExecutionContext with updated total_loops
        def increment_loops(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            return ctx.replace(total_loops=ctx.total_loops + 1)

        inner: StepSequence[MetadataFixture] = StepSequence[MetadataFixture]().add_step(
            FnStep("increment", "inc", increment_loops)
        )

        # Loop until we've done 3 iterations (Double-Gating: exits when condition is False)
        # Iteration 1: total_loops becomes 1 BEFORE. Run happens. cond(1 < 2) True.
        # Iteration 2: total_loops becomes 2 BEFORE. Run happens. cond(2 < 2) False -> exit.
        def should_continue(ctx: PipelineContext[MetadataFixture]) -> bool:
            return ctx.total_loops < 2

        loop_seq = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=should_continue,
            steps=inner,
            max_loops=5,
        )

        ctx = ExecutionContext(total_loops=0)
        from opencode_pipelines.core.executor import PipelineExecutor

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        result = executor.execute(loop_seq, ctx)

        assert result.total_loops == 2

    def test_complex_nested_structure(self) -> None:
        """Test complex multi-level nested structure with loops."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[
            [PipelineContext[MetadataFixture]], PipelineContext[MetadataFixture]
        ]:
            def step_fn(
                ctx: PipelineContext[MetadataFixture],
            ) -> PipelineContext[MetadataFixture]:
                executed.append(name)
                return ctx

            return step_fn

        # Level 1: Outer loop (2 iterations)
        level_1_inner: StepSequence[MetadataFixture] = StepSequence()
        level_1_inner.add_step(FnStep("l1-step", "l1s", make_step("l1-step")))

        def check_loop(ctx: PipelineContext[MetadataFixture]) -> bool:
            return ctx.total_loops < 2

        level_1_loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Level 1",
            slug="l1",
            condition=check_loop,
            steps=level_1_inner,
            max_loops=3,
        )

        # Level 2: Outer sequence containing loop and standalone step
        outer_seq: StepSequence[MetadataFixture] = StepSequence()
        outer_seq.add_step(FnStep("start", "s", make_step("start")))
        outer_seq.add_step(level_1_loop)
        outer_seq.add_step(FnStep("end", "e", make_step("end")))

        ctx = ExecutionContext(total_loops=0)
        from opencode_pipelines.core.executor import PipelineExecutor

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(outer_seq, ctx)

        # Iteration 1: total_loops=1. cond(1 < 2) True.
        # Iteration 2: total_loops=2. cond(2 < 2) False -> exit.
        # Expected: start, (l1-step x 2), end
        expected = ["start", "l1-step", "l1-step", "end"]
        assert executed == expected, f"Expected {expected}, got {executed}"


class TestExecutionFlowWithConditionals:
    """Integration tests for conditional execution flows."""

    def test_conditional_step_skipping(self) -> None:
        """Test that steps with should_run=False are skipped."""
        executed: list[str] = []

        class ConditionalStep(FnStep[MetadataFixture]):
            def __init__(
                self, *args: object, condition: bool = True, **kwargs: object
            ) -> None:
                super().__init__(*args, **kwargs)  # type: ignore[arg-type]
                self._condition = condition

            def should_run(self, ctx: PipelineContext[MetadataFixture]) -> bool:
                return self._condition

        seq: StepSequence[MetadataFixture] = StepSequence()

        def step_always(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            executed.append("always")
            return ctx

        seq.add_step(FnStep("always", "a", step_always))

        # Manually create a step that returns its context
        class SkipStep(FnStep[MetadataFixture]):
            def should_run(self, ctx: PipelineContext[MetadataFixture]) -> bool:
                return False

        def step_conditional(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            executed.append("conditional")
            return ctx

        cond_step = SkipStep(name="conditional", slug="c", fn=step_conditional)
        seq.add_step(cond_step)

        def step_also_always(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            executed.append("also_always")
            return ctx

        seq.add_step(FnStep("also_always", "aa", step_also_always))

        ctx = ExecutionContext()
        from opencode_pipelines.core.executor import PipelineExecutor

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(seq, ctx)

        assert executed == ["always", "also_always"], (
            f"Conditional step should be skipped: {executed}"
        )

    def test_sequential_gating_with_loops(self) -> None:
        """Test sequential gating combined with loop sequences."""
        executed: list[str] = []

        def make_step(
            name: str,
        ) -> Callable[
            [PipelineContext[MetadataFixture]], PipelineContext[MetadataFixture]
        ]:
            def step_fn(
                ctx: PipelineContext[MetadataFixture],
            ) -> PipelineContext[MetadataFixture]:
                executed.append(name)
                return ctx

            return step_fn

        # Create sequence with tactical as a nested StepSequence (not wrapped in FnStep)
        seq: StepSequence[MetadataFixture] = StepSequence()
        seq.add_step(FnStep("plan", "plan", make_step("plan")))
        seq.add_step(FnStep("review", "review", make_step("review")))

        tactical_seq: StepSequence[MetadataFixture] = StepSequence()
        tactical_seq.add_step(FnStep("implement", "impl", make_step("implement")))
        tactical_seq.add_step(FnStep("run_tests", "tests", make_step("run_tests")))

        # Add tactical sequence directly (not wrapped in FnStep) so gating can find impl slug
        seq.add_sequence(tactical_seq)

        # Start from implement (child of tactical)
        from opencode_pipelines.core.gating import create_gating_manager_from_context

        ctx = ExecutionContext(
            start_at="impl",
            gating=create_gating_manager_from_context("impl"),
        )

        from opencode_pipelines.core.executor import PipelineExecutor

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(seq, ctx)

        # Should skip plan, review; run tactical (because it contains impl slug)
        assert executed == ["implement", "run_tests"], (
            f"Should start from child slug: {executed}"
        )


class TestExecutionFlowEdgeCases:
    """Integration tests for edge cases in execution flow."""

    def test_empty_sequence(self) -> None:
        """Test that empty sequence executes without error."""
        seq: StepSequence[MetadataFixture] = StepSequence()

        ctx = ExecutionContext()
        result = seq._execute(ctx)

        assert result.success is True, "Empty sequence should succeed"
        assert result.data is not None, (
            "ExecutionResult should have data for successful execution"
        )
        assert result.data.start_at == ctx.start_at, (
            "Empty sequence should preserve context properties"
        )

    def test_single_step_sequence(self) -> None:
        """Test sequence with single step."""
        executed: list[str] = []

        seq: StepSequence[MetadataFixture] = StepSequence()

        def single_step(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            executed.append("single")
            return ctx

        seq.add_step(FnStep("single", "s", single_step))

        ctx = ExecutionContext()
        seq._execute(ctx)

        assert executed == ["single"], f"Single step should execute: {executed}"

    def test_deeply_nested_sequences(self) -> None:
        """Test deeply nested sequence structure (5 levels)."""
        executed: list[str] = []

        def make_step(
            name: str, level: int
        ) -> Callable[
            [PipelineContext[MetadataFixture]], PipelineContext[MetadataFixture]
        ]:
            def step_fn(
                ctx: PipelineContext[MetadataFixture],
            ) -> PipelineContext[MetadataFixture]:
                executed.append(f"L{level}-{name}")
                return ctx

            return step_fn

        # Level 5 (deepest)
        l5: StepSequence[MetadataFixture] = StepSequence[MetadataFixture]().add_step(
            FnStep("step", "l5s", make_step("step", 5))
        )

        # Level 4
        l4: StepSequence[MetadataFixture] = StepSequence[
            MetadataFixture
        ]().add_sequence(l5)

        # Level 3
        l3: StepSequence[MetadataFixture] = StepSequence[
            MetadataFixture
        ]().add_sequence(l4)

        # Level 2
        l2: StepSequence[MetadataFixture] = StepSequence[
            MetadataFixture
        ]().add_sequence(l3)

        # Level 1 (outermost)
        l1: StepSequence[MetadataFixture] = StepSequence[MetadataFixture]()
        l1.add_step(FnStep("start", "l1s", make_step("start", 1)))
        l1.add_sequence(l2)
        l1.add_step(FnStep("end", "l1e", make_step("end", 1)))

        ctx = ExecutionContext()
        l1._execute(ctx)

        expected = ["L1-start", "L5-step", "L1-end"]
        assert executed == expected, f"Deep nesting order: {executed}"

    def test_loop_with_empty_inner_sequence(self) -> None:
        """Test LoopSequence with empty inner sequence."""

        def should_continue(ctx: PipelineContext[MetadataFixture]) -> bool:
            return ctx.total_loops < 2

        # Empty inner sequence
        inner: StepSequence[MetadataFixture] = StepSequence()

        seq = LoopSequence(
            name="Empty Loop",
            slug="empty-loop",
            condition=should_continue,
            steps=inner,
            max_loops=5,
        )

        ctx = ExecutionContext(total_loops=0)
        from opencode_pipelines.core.executor import PipelineExecutor

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        result = executor.execute(seq, ctx)

        # Should still count iterations even with empty inner sequence
        # Iteration 1: total_loops=1. cond(1 < 2) True.
        # Iteration 2: total_loops=2. cond(2 < 2) False -> exit.
        assert result.total_loops == 2

    def test_sequence_with_same_slug_multiple_times(self) -> None:
        """Test that duplicate slugs in same sequence are handled."""
        executed: list[str] = []

        def step1_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            executed.append("first")
            return ctx

        def step2_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            executed.append("second")
            return ctx

        seq: StepSequence[MetadataFixture] = StepSequence()
        seq.add_step(FnStep("step1", "dup", step1_fn))
        seq.add_step(FnStep("step2", "dup", step2_fn))  # Same slug

        ctx = ExecutionContext()
        seq._execute(ctx)

        # Both steps should execute despite duplicate slugs
        assert len(executed) == 2, f"Both steps should execute: {executed}"
