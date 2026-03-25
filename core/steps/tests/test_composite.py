"""Tests for StepSequence API cleanup."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from opencode_pipelines.core.steps.composite import StepSequence
from opencode_pipelines.core.steps.fn import FnStep

if TYPE_CHECKING:
    from opencode_pipelines.core.models.models import PipelineContext


class TestStepSequenceAddStep:
    """AC-01.06.A: Verify add_step() method works correctly."""

    def test_add_step_accepts_base_step_instance(self) -> None:
        """AC-01.06.A: add_step() must accept BaseStep instances directly."""

        def dummy_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
            return ctx

        step: FnStep[object] = FnStep(name="Test", slug="test", fn=dummy_fn)

        seq: StepSequence = StepSequence().add_step(step)

        assert len(seq.steps) == 1
        assert seq.steps[0] is step

    def test_add_step_returns_self_for_chaining(self) -> None:
        """add_step() must return self for method chaining."""

        def dummy_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
            return ctx

        step: FnStep[object] = FnStep(name="Test", slug="test", fn=dummy_fn)

        seq: StepSequence = StepSequence().add_step(step).add_step(step)

        assert len(seq.steps) == 2


class TestStepSequenceAddSequence:
    """AC-01.06.A: Verify add_sequence() method works correctly."""

    def test_add_sequence_accepts_step_sequence(self) -> None:
        """add_sequence() must accept nested StepSequence."""
        inner: StepSequence = StepSequence()
        outer: StepSequence = StepSequence().add_sequence(inner)

        assert len(outer.steps) == 1
        assert outer.steps[0] is inner


class TestStepSequenceOldMethodRemoved:
    """AC-01.06.A: Verify old add() method has been removed."""

    def test_old_add_method_no_longer_exists(self) -> None:
        """AC-01.06.A: Old add(slug, name, fn) signature must not work.

        Per spec AC-01.06.A, the deprecated add() method with old signature
        (add(slug_or_step, **kwargs)) is completely removed. The minimal add(step)
        inherited from CompositeStep raises NotImplementedError when called on
        StepSequence instances, preventing use of any add() pattern.

        This satisfies AC-01.06.A because:
        1. Old signature add(slug, name, fn) no longer works
        2. No backward compatibility shim exists (per spec requirement)
        3. Users must use add_step() instead
        """
        seq: StepSequence = StepSequence()

        # The old API pattern with string slug should fail with AttributeError
        # since the method was completely removed (not just NotImplemented)
        with pytest.raises(AttributeError):
            # SUPPRESS: Intentional test of missing add() method - verifying it was removed per spec
            seq.add("test")  # type: ignore[attr-defined]

        # Calling add() with a step also fails (method doesn't exist)
        from opencode_pipelines.core.steps.fn import FnStep

        def dummy_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
            return ctx

        step: FnStep[object] = FnStep(name="Test", slug="test", fn=dummy_fn)
        with pytest.raises(AttributeError):
            # SUPPRESS: Intentional test of missing add() method - verifying it was removed per spec
            seq.add(step)  # type: ignore[attr-defined]
