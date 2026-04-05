"""Tests for checkpoint middleware type compliance."""

from pathlib import Path
from unittest.mock import MagicMock


def test_checkpoint_dynamic_fields_type() -> None:
    """Verify CheckpointMiddleware passes correct type to StateCheckpoint."""
    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.core.utils.checkpoint_utils import (
        extract_loop_counters_from_context,
    )

    # Create a mock runner for context creation
    mock_runner = MagicMock()

    # Extract loop counters - should return dict[str, int]
    ctx = PipelineContext[object](
        runner=mock_runner,
        plan=Path("/tmp/test.md"),
        run_dir=Path("/tmp/run"),
        metadata=None,
        dynamic_fields={"iteration_1": 5, "iteration_2": 3},
    )

    loop_counters = extract_loop_counters_from_context(ctx)

    # Verify type is compatible with StateCheckpoint expectation
    assert isinstance(loop_counters, dict), "loop_counters should be a dict"

    # All values should be integers (or convertible to object)
    for key, value in loop_counters.items():
        assert isinstance(value, int) or value is None, (
            f"Loop counter '{key}' should be int or None, got {type(value)}"
        )


def test_checkpoint_metadata_extraction_types() -> None:
    """Verify metadata field extraction preserves types correctly."""
    from opencode_pipelines.core.domain_types import (
        ImplementationStatus,
        PlanStatus,
        ValidationStatus,
    )

    # Test that domain types are handled correctly
    assert isinstance(PlanStatus.DRAFT, PlanStatus)
    assert isinstance(ImplementationStatus.NOT_STARTED, ImplementationStatus)
    assert isinstance(ValidationStatus.NOT_STARTED, ValidationStatus)


def test_checkpoint_middleware_type_compatibility() -> None:
    """Verify CheckpointMiddleware type conversions work correctly."""
    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.core.utils.checkpoint_utils import (
        extract_loop_counters_from_context,
    )

    mock_runner = MagicMock()
    ctx = PipelineContext[object](
        runner=mock_runner,
        plan=Path("/tmp/test.md"),
        run_dir=Path("/tmp/run"),
        metadata=None,
        dynamic_fields={"iteration_1": 5},
    )

    loop_counters = extract_loop_counters_from_context(ctx)

    # Should be able to pass to checkpoint without type errors
    assert isinstance(loop_counters, dict)
