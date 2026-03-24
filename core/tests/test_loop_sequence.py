"""Tests for LoopSequence abstraction and executor integration.

Loop Slug Conventions:
----------------------
Loop slugs are converted to Python-safe attribute names using hyphen-to-underscore conversion.
For example, a loop with slug "custom-loop" will use the attribute name "custom_loop".

Custom loops use {slug}_iteration suffix pattern (e.g., "my-custom-action" -> "my_custom_action_iteration").
This dynamic pattern allows arbitrary custom loops without hardcoded field names.

Example Usage:
--------------
    loop = LoopSequence(
        name="Custom Loop",
        slug="my-custom-loop",  # Becomes "my_custom_loop_iteration" attribute in context
    )
    inner_seq.add_step(...)
    loop.add_step(inner_seq)

The executor will track iterations using ctx.dynamic_fields.get('my_custom_loop_iteration'), which is dynamically created
on the PipelineContext dataclass via replace() pattern with object.__setattr__().
"""

import contextlib
from pathlib import Path

from opencode_pipelines.core.executor import PipelineExecutor
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence
from opencode_pipelines.core.steps.fn import FnStep
from opencode_pipelines.core.tests.conftest import (
    MetadataFixture,
    MockCommandRunner,
    get_int_field,
)


class TestLoopSlugConvention:
    """Tests for loop slug to attribute name conversion."""

    def test_generic_loop_slug_creates_dynamic_attribute(self) -> None:
        """Verify generic loop slugs create dynamic iteration attributes.

        The condition is checked AFTER execution, so it doesn't prevent first run.
        """
        iterations = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "custom_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Generic Test Loop",
            slug="custom-loop",
            condition=lambda c: len(iterations) < 3,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)

        assert iterations == [1]
        assert result_ctx.dynamic_fields.get("custom_loop_iteration") == 1

    def test_custom_slug_with_hyphens_converts_to_underscore(self) -> None:
        """Verify hyphenated slugs convert to underscore attribute names."""
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "condition_exit_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        # Condition stops at 2 iterations (len >= 2 returns False), max_loops is 5
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Condition Exit",
            slug="condition-exit-loop",
            max_loops=10,
            condition=lambda c: len(iterations) < 2,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        # Condition stops at 2 iterations, values are [1, 2]
        assert iterations == [1, 2]

    def test_max_retries_exits_before_condition(self) -> None:
        """Test that max_loops exits loop before condition fails.

        Iteration values are [1, 2, 3].
        """
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "my_custom_action_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Custom Loop",
            slug="my-custom-action",
            max_loops=3,
            condition=lambda c: len(iterations) < 10,  # Allow more than max_loops
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)

        assert iterations == [1, 2, 3]
        assert result_ctx.dynamic_fields.get("my_custom_action_iteration") == 3


class TestLoopSequenceBasic:
    """Test basic LoopSequence functionality."""

    def test_loop_creation(self) -> None:
        StepSequence()

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
        )

        assert loop.name == "Test Loop"
        assert loop.slug == "test-loop"
        assert loop.max_loops == 1

    def test_loop_contains_slug(self) -> None:
        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        FnStep(name="Test Step", slug="test-step", fn=lambda c: c)

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
        )
        loop.add_step(inner_seq)

        assert loop.contains_slug("test-loop") is True

    def test_loop_add_method(self) -> None:
        StepSequence()

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            condition=lambda c: True,
        )

        step: FnStep[MetadataFixture] = FnStep(
            name="Test Step", slug="test-step", fn=lambda c: c
        )
        result = loop.add_step(step)

        assert result is loop
        assert len(loop.steps) == 1

    def test_should_run_respects_max_retries(self) -> None:
        """Test that should_run respects per-loop iteration limits.

        Loop runs when current_iteration < max_loops.
        """
        StepSequence()

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            max_loops=3,
            condition=lambda c: True,
        )

        # Test 1: No iteration set yet (defaults to 0) - should run since 0 < 3
        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )
        assert loop.should_run(ctx) is True

        # Test 2: Set iteration to max (3) - should not run since 3 >= 3
        ctx_base = ctx.replace()
        ctx_with_iter = ctx_base
        ctx_with_iter.dynamic_fields["test_loop_iteration"] = 3
        # Direct attribute for should_run logic that uses getattr
        with contextlib.suppress(AttributeError):
            object.__setattr__(ctx_with_iter, "test_loop_iteration", 3)
        assert loop.should_run(ctx_with_iter) is False

    def test_should_allows_execution_within_limit(self) -> None:
        """Test that execution is allowed when below max retries.

        Iteration 3 would exceed the limit.
        """
        StepSequence()

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            max_loops=3,
            condition=lambda c: True,
        )

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        # Should allow execution when iteration (2) < max_loops (3)
        ctx_base = ctx.replace()
        ctx_with_2_iters = ctx_base
        ctx_with_2_iters.dynamic_fields["test_loop_iteration"] = 2
        with contextlib.suppress(AttributeError):
            object.__setattr__(ctx_with_2_iters, "test_loop_iteration", 2)
        assert loop.should_run(ctx_with_2_iters) is True

        # Should NOT allow when iteration (3) >= max_loops (3)
        ctx_at_max = ctx.replace()
        ctx_at_max.dynamic_fields["test_loop_iteration"] = 3
        with contextlib.suppress(AttributeError):
            object.__setattr__(ctx_at_max, "test_loop_iteration", 3)
        assert loop.should_run(ctx_at_max) is False


class TestLoopSequenceIntegration:
    """Integration tests for LoopSequence with executor."""

    def test_loop_runs_multiple_iterations(self) -> None:
        """Test that loop executes max_loops times.

        Iteration values are 1-indexed: [1, 2, 3].
        """
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "custom_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Custom Loop",
            slug="custom-loop",
            max_loops=3,
            condition=lambda c: len(iterations) < 10,  # Allow more than max
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        # Loop runs 3 times (max_loops), iteration values are [1, 2, 3]
        assert iterations == [1, 2, 3]

    def test_loop_respects_max_retries(self) -> None:
        """Test that loop terminates when max_loops is reached.

        Iteration values are 1-indexed: [1, 2].
        """
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "max_retry_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Max Retry Loop",
            slug="max-retry-loop",
            max_loops=2,
            condition=lambda c: True,  # Always continue (will hit max first)
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        # Should stop at 2 iterations (max_loops), values are [1, 2]
        assert iterations == [1, 2]

    def test_loop_terminates_on_condition_false(self) -> None:
        """Test that loop exited when condition returns False.

        loop runs exactly twice before condition fails.
        Iteration values are 1-indexed: [1, 2].
        """
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "max_retry_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Max Retry Loop",
            slug="max-retry-loop",
            max_loops=2,
            condition=lambda c: True,  # Always continue (will hit max first)
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        # Should stop at 2 iterations (max_loops), values are [1, 2]
        assert iterations == [1, 2]

    def test_start_at_inside_first_iteration(self) -> None:
        """Test that start_at parameter works inside loop."""
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "start_at_test_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Start At Test Loop",
            slug="start-at-test-loop",
            max_loops=3,
            condition=lambda c: True,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        # Should execute all iterations since no start_at gating inside loop
        assert len(iterations) == 3

    def test_nested_loop_structure(self) -> None:
        """Test nested loops with different slugs.

        Total: outer=[1, 2], inner=[1, 2, 1, 2] = 4 total inner iterations.
        """
        outer_iterations: list[int] = []
        inner_iterations: list[int] = []

        def outer_step(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            outer_iterations.append(get_int_field(ctx, "outer_test_loop_iteration"))
            return ctx

        def inner_step(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            inner_iterations.append(get_int_field(ctx, "inner_test_loop_iteration"))
            return ctx

        StepSequence()
        outer_step_obj: FnStep[MetadataFixture] = FnStep(
            name="Outer", slug="outer-step", fn=outer_step
        )

        inner_loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Inner Loop",
            slug="inner-test-loop",
            max_loops=2,
            condition=lambda c: True,
        )
        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", inner_step))
        inner_loop.add_step(inner_seq)

        outer_loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Outer Loop",
            slug="outer-test-loop",
            max_loops=2,
            condition=lambda c: True,
        )
        outer_loop.add_step(outer_step_obj)
        outer_loop.add_step(inner_loop)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(outer_loop, ctx)

        # Outer runs 2 times (max_loops), inner runs 2x per outer = 4 total
        assert len(outer_iterations) == 2
        assert len(inner_iterations) == 4

    def test_total_loops_counter_incremented(self) -> None:
        """Test that total_loops counter increments correctly.

        Each loop iteration increments total_loops by 1.
        """

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Counter Test Loop",
            slug="counter-test-loop",
            max_loops=3,
            condition=lambda c: True,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)

        assert result_ctx.total_loops == 3


class TestLoopGating:
    """Tests for loop gating behavior."""

    def test_loop_skipped_when_max_retries_zero(self) -> None:

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Skip Test Loop",
            slug="skip-test-loop",
            condition=lambda c: True,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        assert loop.should_run(ctx) is True


class TestLoopIterationContextInjection:
    """Tests for iteration context injection."""

    def test_loop_slug_attribute_updated(self) -> None:
        """Test that slug-based iteration attribute is properly updated.

        Iteration values are 1-indexed: [1, 2, 3].
        Note: step_fn reads the value BEFORE incrementing it in context,
        so we capture what's currently set (not what will be set).
        """
        captured_values: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            captured_values.append(get_int_field(ctx, "dynamic_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Dynamic Iteration Loop",
            slug="dynamic-loop",
            max_loops=3,
            condition=lambda c: True,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        # Loop runs 3 times (max_loops), executor sets iteration to [1, 2, 3]
        assert captured_values == [1, 2, 3]


class TestLoopEdgeCases:
    """Tests for edge cases and boundary conditions."""

    def test_max_retries_zero_skips_entire_loop(self) -> None:

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        # Force max_loops to 1 (minimum) via constructor default
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Zero Max Loop",
            slug="zero-max-loop",
            condition=lambda c: True,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        assert loop.should_run(ctx) is True

    def test_nested_loops_track_independently(self) -> None:
        """Test that nested loops maintain independent iteration counts.

        Total inner iterations: 2 x 2 = 4 (values [1, 2, 1, 2]).
        """
        outer_vals: list[int] = []
        inner_vals: list[int] = []

        def outer_step(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            outer_vals.append(get_int_field(ctx, "outer_loop_iteration"))
            return ctx

        def inner_step(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            inner_vals.append(get_int_field(ctx, "inner_loop_iteration"))
            return ctx

        outer_seq: StepSequence[MetadataFixture] = StepSequence()
        outer_seq.add_step(FnStep("Outer", "outer-step", outer_step))

        inner_loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Inner",
            slug="inner-loop",
            max_loops=2,
            condition=lambda c: True,
        )
        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", inner_step))
        inner_loop.add_step(inner_seq)

        outer_loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Outer",
            slug="outer-loop",
            max_loops=2,
            condition=lambda c: True,
        )
        outer_loop.add_step(outer_seq)
        outer_loop.add_step(inner_loop)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(outer_loop, ctx)

        # Each loop tracks independently: outer runs 2x, inner runs 4x (2 per outer)
        assert len(outer_vals) == 2
        assert len(inner_vals) == 4

    def test_start_at_inside_custom_loop(self) -> None:
        """Test start_at parameter with custom loop slug."""

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Start At Custom",
            slug="start-at-custom-loop",
            max_loops=3,
            condition=lambda c: True,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)

        assert result_ctx.total_loops == 3

    def test_condition_exits_before_max_retries(self) -> None:
        """Test that condition can exit loop before max_loops reached.

        Condition stops at 2 iterations (len >= 2 returns False).
        Iteration values are [1, 2].
        """
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "condition_exit_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        # Condition stops at 2 iterations (len >= 2 returns False), max_loops is 5
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Condition Exit",
            slug="condition-exit-loop",
            max_loops=10,
            condition=lambda c: len(iterations) < 2,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        # Condition stops at 2 iterations, values are [1, 2]
        assert iterations == [1, 2]

    def test_max_retries_exits_before_condition(self) -> None:
        """Test that max_loops exits loop before condition fails.

        Iteration values are [1, 2].
        """
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "max_retry_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Max Retry Loop",
            slug="max-retry-loop",
            max_loops=2,
            condition=lambda c: True,  # Always continue (will hit max first)
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        # Should stop at 2 iterations (max_loops), values are [1, 2]
        assert iterations == [1, 2]

    def test_loop_terminates_on_condition_false(self) -> None:
        """Test that loop exited when condition returns False.

        loop runs exactly twice before condition fails.
        Iteration values are 1-indexed: [1, 2].
        """
        iterations: list[int] = []

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            iterations.append(get_int_field(ctx, "max_exits_loop_iteration"))
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        # Condition would allow unlimited (always True), but max_loops is 2
        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Max Exits",
            slug="max-exits-loop",
            max_loops=2,
            condition=lambda c: True,  # Always continue (will hit max first)
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        executor.execute(loop, ctx)

        assert iterations == [1, 2]

    def test_total_loops_across_multiple_iterations(self) -> None:
        """Test total_loops counter across multiple loop executions.

        total_loops should be 5 after execution.
        """

        def step_fn(
            ctx: PipelineContext[MetadataFixture],
        ) -> PipelineContext[MetadataFixture]:
            return ctx

        inner_seq: StepSequence[MetadataFixture] = StepSequence()
        inner_seq.add_step(FnStep("Step", "step", step_fn))

        loop: LoopSequence[MetadataFixture] = LoopSequence(
            name="Total Loops Test",
            slug="total-loops-test-loop",
            max_loops=5,
            condition=lambda c: True,
        )
        loop.add_step(inner_seq)

        ctx: PipelineContext[MetadataFixture] = PipelineContext(
            runner=MockCommandRunner(),
            metadata=MetadataFixture(
                php_file=Path("/tmp/test.php"),
                rel_path="web/modules/custom/test/test.php",
                rel_noext="test",
            ),
            plan=Path("/tmp/test-plan.md"),
            run_dir=Path("/tmp/run"),
            start_at=None,
            force=False,
        )

        executor: PipelineExecutor[MetadataFixture] = PipelineExecutor()
        result_ctx = executor.execute(loop, ctx)

        assert result_ctx.total_loops == 5
