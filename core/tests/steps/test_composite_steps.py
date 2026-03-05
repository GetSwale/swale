# Test file for CompositeStep hierarchy (LoopSequence, StepSequence)

"""Unit tests for CompositeStep, LoopSequence, and StepSequence classes."""

import pytest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Callable

from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.steps.simple import SimpleStep, BaseStep
from opencode_pipelines.core.steps.composite import (
    CompositeStep,
    StepSequence,
    LoopSequence,
)
from opencode_pipelines.core.tests.conftest import TestMetadataClass as TestMetadata


@dataclass(frozen=False)
class MockPipelineContext(PipelineContext[TestMetadata]):
    """Mock PipelineContext for testing with additional test-specific fields."""

    # Required PipelineContext fields - exact types from base class
    runner: Any = None  # type: ignore[assignment]
    php_file: Path = field(default_factory=lambda: Path("/tmp/test.php"))
    rel_path: str = "test.php"
    rel_noext: str = "test"
    plan: Path = field(default_factory=lambda: Path("/tmp/test-plan.md"))
    run_dir: Path = field(default_factory=lambda: Path("/tmp/runs"))

    # Additional test-specific fields
    executed_steps: list[str] = field(default_factory=list)
    tactical_loop: int = 0
    max_tactical_retries: int = 2
    strategic_loop: int = 0

    def __init__(self, **kwargs: Any) -> None:
        """Initialize with support for arbitrary kwargs to allow dynamic attributes.

        This enables the test pattern of reconstructing contexts with additional
        fields like loop iteration counters via type(ctx)(**{**ctx.__dict__, ...}).
        """
        # Extract known PipelineContext fields
        start_at = kwargs.pop('start_at', None)
        force = kwargs.pop('force', False)
        gating = kwargs.pop('gating', None)

        if start_at is not None and gating is None:
            from opencode_pipelines.core.gating import create_gating_manager_from_context
            gating = create_gating_manager_from_context(start_at)

        # Initialize base class first
        super().__init__(
            runner=kwargs.pop('runner', None),
            php_file=kwargs.pop('php_file', Path("/tmp/test.php")),
            rel_path=kwargs.pop('rel_path', "test.php"),
            rel_noext=kwargs.pop('rel_noext', "test"),
            plan=kwargs.pop('plan', Path("/tmp/test-plan.md")),
            run_dir=kwargs.pop('run_dir', Path("/tmp/runs")),
            start_at=start_at,
            force=force,
            gating=gating,
        )

        # Set MockPipelineContext-specific fields
        self.executed_steps = kwargs.pop('executed_steps', [])
        self.tactical_loop = kwargs.pop('tactical_loop', 0)
        self.max_tactical_retries = kwargs.pop('max_tactical_retries', 2)
        self.strategic_loop = kwargs.pop('strategic_loop', 0)

        # Set any additional dynamic attributes (like loop iteration counters)
        for key, value in kwargs.items():
            object.__setattr__(self, key, value)

    def __post_init__(self) -> None:
        """Ensure required fields have defaults."""
        if not hasattr(self, 'start_at'):
            object.__setattr__(self, 'start_at', None)


class TestBaseStepInheritance:
    """Tests for BaseStep abstract base class inheritance."""

    def test_simplestep_is_base_step(self) -> None:
        """Verify SimpleStep is a valid BaseStep."""
        step: SimpleStep[TestMetadata] = SimpleStep(name="Test", slug="test", fn=lambda c: c)  # type: ignore[arg-type]
        assert isinstance(step, BaseStep), "SimpleStep should inherit from BaseStep"

    def test_compositestep_is_base_step(self) -> None:
        """Verify CompositeStep inherits from BaseStep."""
        seq: StepSequence[TestMetadata] = StepSequence()
        assert isinstance(seq, BaseStep), "CompositeStep should inherit from BaseStep"

    def test_loopsequence_is_base_step(self) -> None:
        """Verify LoopSequence inherits from BaseStep."""
        loop: LoopSequence[TestMetadata] = LoopSequence(name="Test", slug="test")  # type: ignore[call-arg]
        assert isinstance(loop, BaseStep), "LoopSequence should inherit from BaseStep"


class TestContainsSlug:
    """Tests for contains_slug functionality across the hierarchy."""

    def test_simplestep_contains_own_slug(self) -> None:
        """Test that SimpleStep contains its own slug."""
        step: SimpleStep = SimpleStep(name="Test", slug="test-slug", fn=lambda c: c)  # type: ignore[arg-type]
        assert step.contains_slug("test-slug") is True

    def test_simplestep_contains_child_slugs(self) -> None:
        """Test that SimpleStep contains its child slugs."""
        step: SimpleStep = SimpleStep(
            name="Test",
            slug="parent",
            fn=lambda c: c,  # type: ignore[arg-type]
            child_slugs=["child-1", "child-2"]
        )
        assert step.contains_slug("child-1") is True
        assert step.contains_slug("child-2") is True

    def test_simplestep_does_not_contain_other_slugs(self) -> None:
        """Test that SimpleStep doesn't contain unrelated slugs."""
        step: SimpleStep = SimpleStep(name="Test", slug="test", fn=lambda c: c)  # type: ignore[arg-type]
        assert step.contains_slug("other-slug") is False

    def test_contains_slug_nested_sequence(self) -> None:
        """Test recursive slug detection across nested sequences."""
        inner: StepSequence = StepSequence()
        inner.add_step("inner_1", "inner-1", lambda c: c)  # type: ignore[arg-type]

        outer: StepSequence = StepSequence()
        outer.add_step("outer", "outer", lambda c: c)  # type: ignore[arg-type]
        outer.add_sequence(inner)

        assert outer.contains_slug("inner-1") is True
        assert outer.contains_slug("outer") is True
        assert outer.contains_slug("nonexistent") is False


class TestStepSequence:
    """Tests for StepSequence composite pattern."""

    def test_stepsequence_add_simplestep(self):
        """Test adding SimpleStep to sequence."""
        seq = StepSequence()

        def step_fn(ctx):
            return ctx

        # Use new API
        result = seq.add_step("Name", "slug", step_fn)

        assert len(seq.steps) == 1, "Should have one step"
        assert isinstance(seq.steps[0], SimpleStep), "Added step should be SimpleStep"
        assert result is seq, "add_step should return self for chaining"

    def test_stepsequence_add_nested_sequence(self):
        """Test adding nested sequence to sequence."""
        inner = StepSequence()
        inner.add_step("inner", "inner-slug", lambda c: c)

        outer = StepSequence()
        result = outer.add_sequence(inner)

        assert len(outer.steps) == 1, "Should have one step"
        assert isinstance(outer.steps[0], StepSequence), "Added should be StepSequence"
        assert result is outer, "add_sequence should return self for chaining"

    def test_stepsequence_contains_slug_from_children(self):
        """Test that StepSequence contains slugs from child steps."""
        seq = StepSequence()
        seq.add_step("step1", "slug-1", lambda c: c)
        seq.add_step("step2", "slug-2", lambda c: c)

        assert seq.contains_slug("slug-1") is True
        assert seq.contains_slug("slug-2") is True
        assert seq.contains_slug("nonexistent") is False


class TestStepSequenceExecution:
    """Tests for StepSequence execution behavior."""

    def test_stepsequence_basic_execution(self):
        """Test basic sequential step execution."""
        executed = []

        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn

        seq = StepSequence()
        seq.add_step("step1", "s1", make_step("step1"))
        seq.add_step("step2", "s2", make_step("step2"))

        ctx = MockPipelineContext()
        result = seq._execute(ctx)

        assert executed == ["step1", "step2"], f"Steps should execute in order: {executed}"

    def test_stepsequence_sequential_gating(self):
        """Test sequential gating with start_at parameter."""
        executed = []

        def make_step(name):
            def step_fn(ctx):
                executed.append(name)
                return ctx
            return step_fn

        # Add steps in order
        seq = StepSequence()
        seq.add_step("step1", "s1", make_step("step1"))
        seq.add_step("step2", "s2", make_step("step2"))

        # Start from s2 (skip first step)
        ctx = MockPipelineContext(start_at="s2")
        result = seq._execute(ctx)

        assert executed == ["step2"], f"Should skip to s2: {executed}"


class TestLoopSequenceBasic:
    """Tests for basic LoopSequence functionality."""

    def test_loop_sequence_repeats_until_condition(self):
        """Test that LoopSequence repeats until condition is met."""
        def check_condition(ctx):
            # Stop after 3 loops (when total_loops >= 3)
            return ctx.total_loops < 3

        def increment_loop(ctx):
            # NO MANUAL INCREMENT: PipelineExecutor already increments total_loops
            return ctx

        inner_seq = StepSequence().add_step("increment", "inc", increment_loop)

        seq = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            steps=inner_seq,
            condition=check_condition,
            max_loops=10
        )

        ctx = MockPipelineContext(total_loops=0)
        # We need to use PipelineExecutor to get the proper loop behavior
        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(seq, ctx)

        # Iteration 1: total_loops becomes 1 BEFORE. Run happens. cond(1 < 3) True.
        # Iteration 2: total_loops becomes 2 BEFORE. Run happens. cond(2 < 3) True.
        # Iteration 3: total_loops becomes 3 BEFORE. Run happens. cond(3 < 3) False -> exit.
        assert result.total_loops == 3

    def test_loop_sequence_max_iterations(self):
        """Test that LoopSequence respects max_loops limit."""
        def always_true(ctx):
            return True

        def increment_loop(ctx):
            # NO MANUAL INCREMENT
            return ctx

        inner_seq = StepSequence().add_step("increment", "inc", increment_loop)

        seq = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            steps=inner_seq,
            condition=always_true,
            max_loops=5
        )

        ctx = MockPipelineContext(total_loops=0)
        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(seq, ctx)

        # Iteration 1: total_loops=1
        # ...
        # Iteration 5: total_loops=5 -> hit max_loops=5
        assert result.total_loops == 5

    def test_loop_sequence_with_nested_steps(self):
        """Test LoopSequence with nested StepSequence."""
        executed = []

        def check_condition(ctx):
            # Stop when total_loops >= 2.
            # Iteration 1: total_loops=1. cond(1 < 2) True.
            # Iteration 2: total_loops=2. cond(2 < 2) False -> exit.
            return ctx.total_loops < 2

        def run_inner(ctx):
            executed.append("inner")
            return ctx

        inner_seq = StepSequence().add_step("inner", "i", run_inner)

        seq = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            steps=inner_seq,
            condition=check_condition,
            max_loops=5
        )

        ctx = MockPipelineContext(total_loops=0)
        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(seq, ctx)

        assert executed == ["inner", "inner"], f"Should execute twice: {executed}"

    def test_loop_sequence_initial_execution(self):
        """Test that LoopSequence executes at least once."""
        executed = []

        def check_condition(ctx):
            # Always return True (would loop forever without max_loops)
            return True

        def run_once(ctx):
            executed.append("run")
            return ctx

        inner_seq = StepSequence().add_step("once", "o", run_once)

        seq = LoopSequence(
            name="Test Loop",
            slug="test-loop",
            steps=inner_seq,
            condition=check_condition,
            max_loops=1  # Force single execution
        )

        ctx = MockPipelineContext()
        from opencode_pipelines.core.executor import PipelineExecutor
        executor = PipelineExecutor()
        result = executor.execute(seq, ctx)

        assert executed == ["run"], f"Should execute at least once: {executed}"


class TestStepSequenceTacticalMapping:
    """Tests for tactical mapping with child_slugs."""

