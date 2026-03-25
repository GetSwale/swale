"""Debug test for __orig_bases__ manipulation."""

from pathlib import Path

from opencode_pipelines.core.interfaces.execution import (
    extract_metadata_type_from_context,
    extract_metadata_type_from_step,
    validate_metadata_compatibility,
)
from opencode_pipelines.core.models.models import PipelineContext, PipelineMetadata
from opencode_pipelines.core.steps.fn import FnStep
from opencode_pipelines.core.tests.conftest import MetadataFixture, MockCommandRunner


class DifferentMetadata(PipelineMetadata):
    custom_field: str = "test"


def test_orig_bases_debug() -> None:
    """Debug __orig_bases__ manipulation."""
    step = FnStep[object](
        name="Different Step",
        slug="different_step",
        fn=lambda ctx: ctx,
    )

    print("Before setting __orig_bases__:")
    print(f"  step.__orig_bases__ = {getattr(step, '__orig_bases__', 'NOT FOUND')}")
    print(
        f"  type(step).__orig_bases__ = {getattr(type(step), '__orig_bases__', 'NOT FOUND')}"
    )

    # Set on class (the test does step.__class__.__orig_bases__)
    # SUPPRESS: Test needs to manipulate typing attributes for runtime introspection
    step.__class__.__orig_bases__ = (FnStep[DifferentMetadata],)  # type: ignore[attr-defined]

    print("After setting step.__class__.__orig_bases__:")
    print(f"  step.__orig_bases__ = {getattr(step, '__orig_bases__', 'NOT FOUND')}")
    print(
        f"  type(step).__orig_bases__ = {getattr(type(step), '__orig_bases__', 'NOT FOUND')}"
    )

    # Create context
    ctx = PipelineContext[object](
        runner=MockCommandRunner(),
        plan=Path("/tmp/plan.md"),
        run_dir=Path("/tmp/run"),
        metadata=MetadataFixture(),
        start_at=None,
        force=False,
    )

    print("Context __orig_bases__:")
    print(f"  ctx.__orig_bases__ = {getattr(ctx, '__orig_bases__', 'NOT FOUND')}")
    print(
        f"  type(ctx).__orig_bases__ = {getattr(type(ctx), '__orig_bases__', 'NOT FOUND')}"
    )

    # Try extracting
    extracted_step = extract_metadata_type_from_step(step)
    extracted_ctx = extract_metadata_type_from_context(ctx)
    print(f"Extracted step type: {extracted_step}")
    print(f"Extracted ctx type: {extracted_ctx}")

    # Try validation
    print("Calling validate_metadata_compatibility...")
    try:
        validate_metadata_compatibility(step, ctx)
        print("No error raised!")
    except TypeError as e:
        print(f"TypeError raised: {e}")

    # assert extracted is DifferentMetadata, f"Expected DifferentMetadata, got {extracted}"
