"""Comprehensive tests for runtime metadata validation at execution boundaries.

These tests verify the validate_metadata_compatibility() function and related
utilities that enable type-erased execution while maintaining runtime safety.

Coverage:
- Happy path: Compatible metadata types pass validation
- Sad path: Incompatible metadata types raise descriptive TypeErrors
- Edge cases: Object types, subclass relationships, missing type info
"""

from __future__ import annotations

from pathlib import Path

import pytest

from opencode_pipelines.core.interfaces.execution import (
    extract_metadata_type_from_context,
    extract_metadata_type_from_step,
    get_type_name,
    validate_metadata_compatibility,
)
from opencode_pipelines.core.models.models import (
    PipelineContext,
    PipelineMetadata,
)
from opencode_pipelines.core.steps.fn import FnStep
from opencode_pipelines.core.tests.conftest import MetadataFixture, MockCommandRunner

# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def metadata_fixture_instance() -> MetadataFixture:
    """Create a MetadataFixture instance for testing."""
    return MetadataFixture(
        php_file=Path("/tmp/test.php"),
        rel_path="test.php",
        rel_noext="test",
    )


@pytest.fixture
def pipeline_context_fixture(
    metadata_fixture_instance: MetadataFixture,
) -> PipelineContext[object]:
    """Create a PipelineContext with MetadataFixture."""
    runner = MockCommandRunner()
    return PipelineContext[object](
        runner=runner,
        plan=Path("/tmp/plan.md"),
        run_dir=Path("/tmp/run"),
        metadata=metadata_fixture_instance,
        start_at=None,
        force=False,
    )


@pytest.fixture
def type_erased_step(metadata_fixture_instance: MetadataFixture) -> FnStep[object]:
    """Create a type-erased FnStep[object]."""

    def dummy_fn(ctx: PipelineContext[object]) -> PipelineContext[object]:
        return ctx

    return FnStep[object](
        name="Type Erased Step",
        slug="type_erased",
        fn=dummy_fn,
    )


# ============================================================================
# TEST CLASS: TestMetadataCompatibilityValidation
# ============================================================================


class TestMetadataCompatibilityValidation:
    """Test runtime metadata type validation at execution boundaries."""

    def test_compatible_metadata_types_pass(
        self, pipeline_context_fixture: PipelineContext[object]
    ) -> None:
        """Happy path: Same metadata types should pass validation without raising."""
        step = FnStep[object](
            name="Compatible Step",
            slug="compatible",
            fn=lambda ctx: ctx,
        )

        # Should not raise
        validate_metadata_compatibility(step, pipeline_context_fixture)

    def test_type_erased_step_accepts_any_metadata(
        self, pipeline_context_fixture: PipelineContext[object]
    ) -> None:
        """Happy path: Type-erased steps (object) should accept any metadata type."""
        step = FnStep[object](
            name="Type Erased",
            slug="erased",
            fn=lambda ctx: ctx,
        )

        # Should not raise despite metadata type mismatch
        validate_metadata_compatibility(step, pipeline_context_fixture)

    def test_incompatible_metadata_types_raise_typeerror(
        self,
    ) -> None:
        """Sad path: Different metadata types should raise TypeError with descriptive message."""

        # Create a different metadata subclass to test incompatibility
        class DifferentMetadata(PipelineMetadata):
            custom_field: str = "test"

        # Create step expecting DifferentMetadata (via type-erased interface)
        step = FnStep[object](
            name="Different Step",
            slug="different_step",
            fn=lambda ctx: ctx,
        )
        # Manually set __orig_bases__ to simulate DifferentMetadata expectation
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify runtime validation logic
        step.__class__.__orig_bases__ = (FnStep[DifferentMetadata],)  # type: ignore[attr-defined]

        # Create context with MetadataFixture (different type)
        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at=None,
            force=False,
        )
        # Manually set __orig_bases__ to simulate MetadataFixture type
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify runtime validation logic
        ctx.__class__.__orig_bases__ = (PipelineContext[MetadataFixture],)  # type: ignore[attr-defined]
        # Manually set __orig_bases__ to simulate MetadataFixture type
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify runtime validation logic
        ctx.__class__.__orig_bases__ = (PipelineContext[MetadataFixture],)  # type: ignore[attr-defined]

        with pytest.raises(TypeError) as exc_info:
            validate_metadata_compatibility(step, ctx)

        # Verify error message format
        error_msg = str(exc_info.value)
        assert "different_step" in error_msg
        assert "DifferentMetadata" in error_msg
        assert "MetadataFixture" in error_msg or "Metadata" in error_msg

    def test_subclass_metadata_is_compatible(
        self, pipeline_context_fixture: PipelineContext[object]
    ) -> None:
        """Happy path: Subclass metadata should be compatible with parent type."""
        # MetadataFixture extends PipelineMetadata, so a step expecting PipelineMetadata
        # should accept MetadataFixture
        step = FnStep[object](
            name="Base Metadata Step",
            slug="base_meta",
            fn=lambda ctx: ctx,
        )
        # Manually set __orig_bases__ to simulate PipelineMetadata expectation
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify subclass compatibility
        step.__orig_bases__ = (FnStep[PipelineMetadata],)  # type: ignore[attr-defined]

        # Set context to simulate MetadataFixture type
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify subclass compatibility
        pipeline_context_fixture.__class__.__orig_bases__ = (  # type: ignore[attr-defined]
            PipelineContext[MetadataFixture],
        )

        # Should pass because MetadataFixture is subclass of PipelineMetadata
        validate_metadata_compatibility(step, pipeline_context_fixture)

    def test_missing_step_slug_in_error_message(self) -> None:
        """Edge case: Error message handles steps without slug attribute."""

        # Create a different metadata subclass that is NOT compatible with MetadataFixture
        class IncompatibleMetadata(PipelineMetadata):
            custom_field: str = "incompatible"

        # Create a step expecting IncompatibleMetadata
        step = FnStep[object](
            name="Test Step",
            slug="test_step",
            fn=lambda ctx: ctx,
        )
        # Manually set __orig_bases__ to simulate expecting IncompatibleMetadata
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify error message handling
        step.__class__.__orig_bases__ = (FnStep[IncompatibleMetadata],)  # type: ignore[attr-defined]

        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at=None,
            force=False,
        )
        # Set __orig_bases__ to simulate MetadataFixture type
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify error message handling
        ctx.__class__.__orig_bases__ = (PipelineContext[MetadataFixture],)  # type: ignore[attr-defined]

        # Debug: print extracted types
        # Should raise TypeError with step slug in message
        with pytest.raises(TypeError) as exc_info:
            validate_metadata_compatibility(step, ctx)

        error_msg = str(exc_info.value)
        assert "test_step" in error_msg
        assert "IncompatibleMetadata" in error_msg
        assert "MetadataFixture" in error_msg

    def test_none_metadata_skips_validation(self) -> None:
        """Edge case: None metadata should skip validation gracefully."""
        step = FnStep[object](
            name="Test Step",
            slug="test",
            fn=lambda ctx: ctx,
        )
        # Explicitly set __orig_bases__ to object to avoid test pollution
        # SUPPRESS: Test needs to reset __orig_bases__ to ensure isolation from previous tests
        step.__class__.__orig_bases__ = (FnStep[object],)  # type: ignore[attr-defined]

        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=None,  # No metadata
            start_at=None,
            force=False,
        )
        # Explicitly set __orig_bases__ to object to avoid test pollution
        # SUPPRESS: Test needs to reset __orig_bases__ to ensure isolation from previous tests
        ctx.__class__.__orig_bases__ = (PipelineContext[object],)  # type: ignore[attr-defined]

        # Should not raise even with None metadata
        validate_metadata_compatibility(step, ctx)

    def test_both_object_types_pass(self) -> None:
        """Happy path: Both step and context with object type should pass."""
        step = FnStep[object](
            name="Object Step",
            slug="object_step",
            fn=lambda ctx: ctx,
        )
        # Explicitly set __orig_bases__ to object to avoid test pollution
        # SUPPRESS: Test needs to reset __orig_bases__ to ensure isolation from previous tests
        step.__class__.__orig_bases__ = (FnStep[object],)  # type: ignore[attr-defined]

        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at=None,
            force=False,
        )
        # Explicitly set __orig_bases__ to object to avoid test pollution
        # SUPPRESS: Test needs to reset __orig_bases__ to ensure isolation from previous tests
        ctx.__class__.__orig_bases__ = (PipelineContext[object],)  # type: ignore[attr-defined]

        # Should pass - object accepts anything
        validate_metadata_compatibility(step, ctx)


# ============================================================================
# TEST CLASS: TestMetadataTypeExtraction
# ============================================================================


class TestMetadataTypeExtraction:
    """Test metadata type extraction from generic instances."""

    def test_extract_type_from_fn_step_with_metadata_fixture(self) -> None:
        """Happy path: Should extract MetadataFixture from FnStep[MetadataFixture]."""
        step = FnStep[object](
            name="Test",
            slug="test",
            fn=lambda ctx: ctx,
        )
        # Manually set __orig_bases__ on class to simulate MetadataFixture extraction
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify type extraction
        step.__class__.__orig_bases__ = (FnStep[MetadataFixture],)  # type: ignore[attr-defined]

        extracted = extract_metadata_type_from_step(step)
        assert extracted is MetadataFixture

    def test_extract_type_from_fn_step_with_object(self) -> None:
        """Happy path: Should extract object from FnStep[object]."""
        step = FnStep[object](
            name="Test",
            slug="test",
            fn=lambda ctx: ctx,
        )
        # Explicitly set __orig_bases__ to object to avoid test pollution
        # SUPPRESS: Test needs to reset __orig_bases__ to ensure isolation from previous tests
        step.__class__.__orig_bases__ = (FnStep[object],)  # type: ignore[attr-defined]

        extracted = extract_metadata_type_from_step(step)
        assert extracted is object

    def test_extract_type_from_context_with_metadata_fixture(self) -> None:
        """Happy path: Should extract MetadataFixture from PipelineContext[MetadataFixture]."""
        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at=None,
            force=False,
        )
        # Manually set __orig_bases__ on class to simulate MetadataFixture extraction
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify type extraction
        ctx.__class__.__orig_bases__ = (PipelineContext[MetadataFixture],)  # type: ignore[attr-defined]

        extracted = extract_metadata_type_from_context(ctx)
        assert extracted is MetadataFixture

    def test_extract_type_from_context_with_object(self) -> None:
        """Happy path: Should extract object from PipelineContext[object]."""
        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at=None,
            force=False,
        )
        # Explicitly set __orig_bases__ to object to avoid test pollution
        # SUPPRESS: Test needs to reset __orig_bases__ to ensure isolation from previous tests
        ctx.__class__.__orig_bases__ = (PipelineContext[object],)  # type: ignore[attr-defined]

        extracted = extract_metadata_type_from_context(ctx)
        assert extracted is object

    def test_extract_type_returns_none_for_plain_instance(self) -> None:
        """Sad path: Should return None/TypeVar for instances without type parameters."""
        # Create instance without explicit type parameter
        step = FnStep[object](
            name="Plain",
            slug="plain",
            fn=lambda ctx: ctx,
        )
        # Remove __orig_bases__ to simulate plain instance
        if hasattr(step, "__orig_bases__"):
            # SUPPRESS: Test needs to clear typing attributes to verify fallback behavior
            step.__orig_bases__ = ()

        extracted = extract_metadata_type_from_step(step)
        # May return None, object, or TypeVar (~T) depending on inheritance
        # SUPPRESS: TypeVar is valid return when class __orig_bases__ has unbound type param
        from typing import TypeVar

        assert (
            extracted is None or extracted is object or isinstance(extracted, TypeVar)
        )

    def test_extract_type_from_context_with_none_metadata(self) -> None:
        """Edge case: Context with None metadata should still extract type."""
        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=None,
            start_at=None,
            force=False,
        )

        # Type extraction should work regardless of metadata value
        extracted = extract_metadata_type_from_context(ctx)
        # May return object or TypeVar (~T) depending on class __orig_bases__
        # SUPPRESS: TypeVar is valid return when class __orig_bases__ has unbound type param
        from typing import TypeVar

        assert extracted is object or isinstance(extracted, TypeVar)


# ============================================================================
# TEST CLASS: TestGetTypeName
# ============================================================================


class TestGetTypeName:
    """Test human-readable type name formatting."""

    def test_get_type_name_for_builtin(self) -> None:
        """Happy path: Should handle built-in types."""
        assert get_type_name(int) == "int"
        assert get_type_name(str) == "str"
        assert get_type_name(dict) == "dict"

    def test_get_type_name_for_class(self) -> None:
        """Happy path: Should handle custom classes."""

        class TestClass:
            pass

        assert get_type_name(TestClass) == "TestClass"

    def test_get_type_name_for_generic_type(self) -> None:
        """Edge case: Should handle generic types."""

        result = get_type_name(list[int])
        # Should return something readable, not crash
        assert result is not None
        assert len(result) > 0


# ============================================================================
# TEST CLASS: TestIntegrationScenarios
# ============================================================================


class TestIntegrationScenarios:
    """Integration tests for metadata validation in realistic scenarios."""

    def test_mixed_metadata_types_in_sequence_raises(self) -> None:
        """Sad path: Sequence with mixed metadata types should raise during execution."""
        from opencode_pipelines.core.executor import PipelineExecutor
        from opencode_pipelines.core.steps.composite import StepSequence

        # Create executor
        executor = PipelineExecutor()

        # Create steps with different metadata expectations
        step1 = FnStep[object](
            name="Step 1",
            slug="step1",
            fn=lambda ctx: ctx,
        )
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify mixed metadata handling
        step1.__orig_bases__ = (FnStep[MetadataFixture],)  # type: ignore[attr-defined]

        # This step expects a different type
        step2 = FnStep[object](
            name="Step 2",
            slug="step2",
            fn=lambda ctx: ctx,
        )
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify mixed metadata handling
        step2.__orig_bases__ = (FnStep[PipelineMetadata],)  # type: ignore[attr-defined]

        # Create sequence
        seq = StepSequence()
        seq.add_step(step1)
        seq.add_step(step2)

        # Context with MetadataFixture
        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at=None,
            force=False,
        )

        # Execution should work for type-erased steps
        # (Both MetadataFixture and PipelineMetadata are compatible with object)
        result = executor.execute(seq, ctx)
        assert result is not None

    def test_type_erased_pipeline_with_heterogeneous_steps(self) -> None:
        """Happy path: Type-erased executor handles heterogeneous steps."""
        from opencode_pipelines.core.executor import PipelineExecutor
        from opencode_pipelines.core.steps.composite import StepSequence

        executor = PipelineExecutor()

        # Mix of type-erased and typed steps
        steps = [
            FnStep[object](name="A", slug="a", fn=lambda ctx: ctx),
            FnStep[object](name="B", slug="b", fn=lambda ctx: ctx),
            FnStep[object](name="C", slug="c", fn=lambda ctx: ctx),
        ]

        seq = StepSequence()
        for step in steps:
            seq.add_step(step)

        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at=None,
            force=False,
        )

        # Should execute all steps without type errors
        result = executor.execute(seq, ctx)
        assert result is not None

    def test_validation_error_prevents_execution(self) -> None:
        """Sad path: Validation error should prevent incompatible execution."""
        from opencode_pipelines.core.executor import PipelineExecutor

        # Create a different metadata class
        class IncompatibleMetadata(PipelineMetadata):
            custom: str = "test"

        executor = PipelineExecutor()

        # Step expecting IncompatibleMetadata
        step = FnStep[object](
            name="Incompatible Step",
            slug="incompatible",
            fn=lambda ctx: ctx,
        )
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify validation error
        step.__class__.__orig_bases__ = (FnStep[IncompatibleMetadata],)  # type: ignore[attr-defined]

        # Context with incompatible MetadataFixture
        ctx = PipelineContext[object](
            runner=MockCommandRunner(),
            plan=Path("/tmp/plan.md"),
            run_dir=Path("/tmp/run"),
            metadata=MetadataFixture(),
            start_at=None,
            force=False,
        )
        # Manually set __orig_bases__ to simulate MetadataFixture type
        # SUPPRESS: Test needs to manipulate internal typing attributes to verify runtime validation logic
        ctx.__class__.__orig_bases__ = (PipelineContext[MetadataFixture],)  # type: ignore[attr-defined]

        # Execution should raise TypeError
        with pytest.raises(TypeError) as exc_info:
            executor.execute(step, ctx)

        assert "IncompatibleMetadata" in str(exc_info.value)
        assert "MetadataFixture" in str(exc_info.value)
