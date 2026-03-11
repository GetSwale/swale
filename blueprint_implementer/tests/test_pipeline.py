"""Tests for pipeline.py wiring."""

import pytest


def test_discover_blueprints_step_exists() -> None:
    """AC-00.C.1: Verify DiscoverBlueprints step is first in sequence."""
    from opencode_pipelines.blueprint_implementer.pipeline import pipeline

    assert hasattr(pipeline, "steps"), "Pipeline must have steps attribute"
    assert len(pipeline.steps) > 0, "Pipeline must have at least one step"
    first_step = pipeline.steps[0]
    assert first_step.name == "Discover Blueprints", f"First step should be 'Discover Blueprints', got {first_step.name}"


def test_sort_dependencies_step_exists() -> None:
    """AC-00.C.2: Verify SortByDependencies step is second in sequence."""
    from opencode_pipelines.blueprint_implementer.pipeline import pipeline

    assert len(pipeline.steps) >= 2, "Pipeline must have at least two steps"
    second_step = pipeline.steps[1]
    assert second_step.name == "Sort by Dependencies", f"Second step should be 'Sort by Dependencies', got {second_step.name}"


def test_process_pending_subtasks_sequence_exists() -> None:
    """AC-00.C.3: Verify LoopSequence exists in the middle of pipeline."""
    from opencode_pipelines.blueprint_implementer.pipeline import pipeline

    assert len(pipeline.steps) >= 2, "Pipeline must have at least two steps"
    has_loop_sequence = any(
        hasattr(step, "_sequence") or step.name == "Process All Pending Subtasks"
        for step in pipeline.steps[:3]
    )
    assert has_loop_sequence, "Pipeline must contain LoopSequence for subtask execution"


def test_report_step_exists() -> None:
    """AC-00.C.4: Verify ReportStep is last in sequence."""
    from opencode_pipelines.blueprint_implementer.pipeline import pipeline

    assert len(pipeline.steps) > 0, "Pipeline must have at least one step"
    last_step = pipeline.steps[-1]
    assert last_step.name == "Generate Report", f"Last step should be 'Generate Report', got {last_step.name}"


def test_pipeline_instance_is_exported() -> None:
    """AC-00.C.5: Verify module-level pipeline export works."""
    from opencode_pipelines.blueprint_implementer.pipeline import (
        pipeline as exported_pipeline,
    )

    assert exported_pipeline is not None, "pipeline must be exported"
    assert hasattr(exported_pipeline, "steps"), "Exported pipeline must have steps attribute"


def test_blueprint_implementer_ctx_type_alias_exists() -> None:
    """AC-00.C.6: Verify BlueprintImplementerCtx type alias exists."""
    from opencode_pipelines.blueprint_implementer.pipeline import (
        BlueprintImplementerCtx,
    )

    assert BlueprintImplementerCtx is not None, "BlueprintImplementerCtx must be defined"
    # TypeAlias should resolve to a valid type
    assert str(BlueprintImplementerCtx) != "<class 'typing.Any'>", "Type alias must have proper definition"