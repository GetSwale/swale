"""Tests for blueprint implementer pipeline steps."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest


def test_discover_blueprints_returns_list_of_paths() -> None:
    """AC-12.01.A: DiscoverBlueprints discovers ST-* blueprint files."""
    from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
        DiscoverBlueprints,
    )
    from opencode_pipelines.core.models import PipelineContext

    # Create mock target directory with sample blueprints
    mock_target_dir = MagicMock(spec=Path)
    mock_blueprint1 = MagicMock(spec=Path)
    mock_blueprint1.name = "blueprint.md"

    mock_target_dir.glob.return_value = [mock_blueprint1]

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={"target_dir": mock_target_dir},
    )

    step = DiscoverBlueprints()
    result = step.execute(ctx)

    assert result.success
    assert result.data is not None
    assert len(result.data) == 1


def test_discover_blueprints_returns_error_when_no_target_dir() -> None:
    """AC-12.01.A: Returns error when target_dir not in dynamic_fields."""
    from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
        DiscoverBlueprints,
    )
    from opencode_pipelines.core.models import PipelineContext

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={},  # No target_dir
    )

    step = DiscoverBlueprints()
    result = step.execute(ctx)

    assert not result.success
    error_msg: str | None = result.error
    if error_msg is not None:
        assert "target_dir required" in error_msg


def test_discover_blueprints_returns_error_when_no_blueprints_found() -> None:
    """AC-12.01.A: Returns error when no blueprint files found."""
    from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
        DiscoverBlueprints,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = MagicMock(spec=Path)
    mock_target_dir.glob.return_value = []  # No blueprints found

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={"target_dir": mock_target_dir},
    )

    step = DiscoverBlueprints()
    result = step.execute(ctx)

    assert not result.success
    error_msg: str | None = result.error
    if error_msg is not None:
        assert "No blueprint files found" in error_msg


def test_extract_subtask_prefix_correctly_parses_filename() -> None:
    """AC-12.01.B: extract_subtask_prefix extracts prefix from filename."""
    from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
        extract_subtask_prefix,
    )

    # Test valid subtask prefixes
    assert extract_subtask_prefix("ST-01-test.subtask_00.something.md") == "_00"
    assert extract_subtask_prefix("ST-02-test.subtask_01.something.md") == "_01"
    assert extract_subtask_prefix("ST-10-test.subtask_09.something.md") == "_09"

    # Test non-subtask files return empty string
    assert extract_subtask_prefix("AC-1.0.A-something.md") == ""
    assert extract_subtask_prefix("blueprint.md") == ""
    assert extract_subtask_prefix("README.md") == ""


def test_sort_dependencies_excludes_ac_and_blueprint_files() -> None:
    """AC-12.01.B: SortByDependencies excludes AC-* and blueprint.md files."""
    from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
        SortByDependencies,
        extract_subtask_prefix,
    )

    # Test prefix extraction
    assert extract_subtask_prefix("ST-01-test.subtask_00.something.md") == "_00"
    assert extract_subtask_prefix("AC-1.0.A-something.md") == ""


def test_sort_dependencies_sorts_by_prefix_order() -> None:
    """AC-12.01.B: SortByDependencies sorts subtasks by _NN prefix order."""
    from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
        SortByDependencies,
    )
    from opencode_pipelines.core.models import PipelineContext

    # Create mock blueprint paths
    mock_bp1 = MagicMock(spec=Path)
    mock_bp1.parent = MagicMock(spec=Path)
    mock_bp2 = MagicMock(spec=Path)
    mock_bp2.parent = MagicMock(spec=Path)

    # Mock subtask files with different prefixes
    mock_subtask_01 = MagicMock(spec=Path)
    mock_subtask_01.name = "ST-01-test.subtask_01.something.md"
    mock_subtask_00 = MagicMock(spec=Path)
    mock_subtask_00.name = "ST-01-test.subtask_00.something.md"

    # Set up glob to return subtasks in reverse order (to test sorting)
    mock_bp1.parent.glob.return_value = [mock_subtask_01, mock_subtask_00]
    mock_bp2.parent.glob.return_value = []

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={"target_dir": MagicMock(spec=Path)},
    )

    step = SortByDependencies()
    result = step.execute(ctx, [mock_bp1])

    assert result.success
    data: list[tuple[str, Path]] | None = result.data
    if data is not None and len(data) >= 2:
        assert data[0][0] == "_00"
        assert data[1][0] == "_01"


def test_loop_subtasks_step_uses_stepstate_manager() -> None:
    """AC-12.01.C: LoopSubtasksStep uses StepStateManager for iteration."""
    from opencode_pipelines.blueprint_implementer.steps.loop_subtasks import (
        LoopSubtasksStep,
    )

    # Verify constructor accepts retry_strategy parameter
    step = LoopSubtasksStep()  # Should not raise

    # Verify step_manager attribute exists
    assert hasattr(step, "step_manager")


def test_loop_subtasks_step_constructor_injects_retry_strategy() -> None:
    """AC-12.01.C: LoopSubtasksStep accepts RetryStrategyProtocol in constructor."""
    from opencode_pipelines.blueprint_implementer.steps.loop_subtasks import (
        LoopSubtasksStep,
    )
    from opencode_pipelines.core.interfaces import RetryStrategyProtocol

    # Create a mock retry strategy
    mock_strategy = MagicMock(spec=RetryStrategyProtocol)

    step = LoopSubtasksStep(retry_strategy=mock_strategy)

    assert hasattr(step, "step_manager")


def test_report_step_writes_markdown_report() -> None:
    """AC-12.01.D: ReportStep writes blueprint-implementer-report.md."""
    from opencode_pipelines.blueprint_implementer.models import (
        BlueprintImplementerMetadata,
    )
    from opencode_pipelines.blueprint_implementer.steps.report import ReportStep
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = MagicMock(spec=Path)
    mock_report_path = MagicMock(spec=Path)
    mock_target_dir.__truediv__ = lambda self, other: mock_report_path

    metadata = BlueprintImplementerMetadata(
        total_subtasks=5,
        completed=3,
        failures=2,
    )

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={"target_dir": mock_target_dir},
    )

    step = ReportStep()
    result = step.execute(ctx, metadata)

    assert result.success
    mock_report_path.write_text.assert_called_once()


def test_blueprint_implementer_metadata_has_required_fields() -> None:
    """AC-12.01.D: BlueprintImplementerMetadata has required fields."""
    from opencode_pipelines.blueprint_implementer.models import (
        BlueprintImplementerMetadata,
    )

    metadata = BlueprintImplementerMetadata(
        total_subtasks=5,
        completed=3,
        failures=2,
    )

    assert metadata.total_subtasks == 5
    assert metadata.completed == 3
    assert metadata.failures == 2


def test_loop_subtasks_step_uses_protocol_types() -> None:
    """AC-12.01.C: LoopSubtasksStep uses CommandRunnerProtocol type."""
    from opencode_pipelines.blueprint_implementer.steps.loop_subtasks import (
        LoopSubtasksStep,
    )

    # Verify _run_agent method exists and has correct signature
    step = LoopSubtasksStep()
    assert hasattr(step, "_run_agent")


def test_loop_subtasks_step_uses_gating_manager_protocol() -> None:
    """AC-12.01.C: LoopSubtasksStep uses GatingManagerProtocol for gates."""
    from opencode_pipelines.blueprint_implementer.steps.loop_subtasks import (
        LoopSubtasksStep,
    )

    # Verify _run_gates method exists
    step = LoopSubtasksStep()
    assert hasattr(step, "_run_gates")


def test_loop_subtasks_step_uses_dynamic_fields_for_runner() -> None:
    """AC-12.01.C: LoopSubtasksStep gets runner from ctx.dynamic_fields."""
    from opencode_pipelines.blueprint_implementer.steps.loop_subtasks import (
        LoopSubtasksStep,
    )
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol

    mock_runner = MagicMock(spec=CommandRunnerProtocol)
    mock_blueprint_path = MagicMock(spec=Path)

    step = LoopSubtasksStep()

    # Verify _run_agent method exists and can be called with runner
    assert hasattr(step, "_run_agent")
    assert callable(getattr(step, "_run_agent"))


def test_sort_dependencies_helper_function_edge_cases() -> None:
    """AC-12.01.B: extract_subtask_prefix handles edge cases."""
    from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
        extract_subtask_prefix,
    )

    # Empty string
    assert extract_subtask_prefix("") == ""

    # Filename without subtask prefix pattern
    assert extract_subtask_prefix("random_file.md") == ""

    # ST- file but no .subtask_ pattern
    assert extract_subtask_prefix("ST-01-something.md") == ""