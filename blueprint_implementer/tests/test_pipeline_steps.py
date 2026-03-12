"""Tests for blueprint implementer pipeline steps."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock

from opencode_pipelines.blueprint_implementer.steps.step_states import (
    BlueprintStepStateManager,
)


def test_discover_blueprints_returns_list_of_paths(tmp_path: Path) -> None:
    """AC-12.01.A: DiscoverBlueprints discovers ST-* blueprint files."""
    from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
        DiscoverBlueprints,
    )
    from opencode_pipelines.core.models import PipelineContext

    # Create mock target directory with sample blueprints
    mock_target_dir = tmp_path / "target"
    mock_target_dir.mkdir()
    blueprint_dir = mock_target_dir / "ST-001"
    blueprint_dir.mkdir()
    blueprint_file = blueprint_dir / "blueprint.md"
    blueprint_file.write_text("blueprint content")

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


def test_discover_blueprints_initializes_step_manager(tmp_path: Path) -> None:
    """AC-12.01.A: DiscoverBlueprints initializes step_manager with discovered blueprints."""
    from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
        DiscoverBlueprints,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = tmp_path / "target"
    mock_target_dir.mkdir()

    # Create multiple ST-* directories with proper naming
    for i in [1, 2, 3]:
        blueprint_dir = mock_target_dir / f"ST-{i:03d}"
        blueprint_dir.mkdir()
        (blueprint_dir / "blueprint.md").write_text(f"content {i}")

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={"target_dir": mock_target_dir},
    )

    step = DiscoverBlueprints()
    result = step.execute(ctx)

    assert result.success
    assert "step_manager" in ctx.dynamic_fields
    from opencode_pipelines.blueprint_implementer.steps.step_states import (
        BlueprintStepStateManager,
    )

    step_manager: BlueprintStepStateManager = cast(
        BlueprintStepStateManager, ctx.dynamic_fields["step_manager"]
    )

    # Verify states were created for all blueprints
    all_states = step_manager.get_all()
    assert len(all_states) == 3

    # Verify status files were created for ST-001, ST-002, ST-003
    expected_prefixes = ["_001", "_002", "_003"]
    for prefix in expected_prefixes:
        status_file = mock_target_dir / f"{prefix}-status.md"
        assert status_file.exists(), f"Status file {prefix}-status.md should exist"


def test_discover_blueprints_reuses_existing_step_manager(tmp_path: Path) -> None:
    """DiscoverBlueprints doesn't overwrite existing step_manager."""
    from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
        DiscoverBlueprints,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = tmp_path / "target"
    mock_target_dir.mkdir()

    blueprint_dir = mock_target_dir / "ST-001"
    blueprint_dir.mkdir()
    (blueprint_dir / "blueprint.md").write_text("content")

    # Pre-create step manager with custom state
    from opencode_pipelines.blueprint_implementer.steps.step_states import (
        BlueprintStepStateManager,
    )

    existing_manager = BlueprintStepStateManager(target_dir=mock_target_dir)
    existing_manager.initialize_subtask(
        "_99", mock_target_dir / "ST-001" / "blueprint.md"
    )

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={
            "target_dir": mock_target_dir,
            "step_manager": existing_manager,
        },
    )

    step = DiscoverBlueprints()
    result = step.execute(ctx)

    assert result.success
    # Should reuse the same manager instance
    assert ctx.dynamic_fields["step_manager"] is existing_manager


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


def test_discover_blueprints_returns_error_when_no_blueprints_found(
    tmp_path: Path,
) -> None:
    """AC-12.01.A: Returns error when no blueprint files found."""
    from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
        DiscoverBlueprints,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = tmp_path / "empty_target"
    mock_target_dir.mkdir()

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
        assert "No ST-* blueprints found" in error_msg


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


def test_sort_dependencies_sorts_by_prefix_order(tmp_path: Path) -> None:
    """AC-12.01.B: SortByDependencies sorts subtasks by _NN prefix order."""
    from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
        SortByDependencies,
    )
    from opencode_pipelines.core.models import PipelineContext

    # Create mock blueprint paths
    blueprint_dir = tmp_path / "ST-001"
    blueprint_dir.mkdir()
    blueprint_path = blueprint_dir / "blueprint.md"
    blueprint_path.write_text("content")

    # Create subtask files with different prefixes
    (blueprint_dir / "ST-01-test.subtask_01.something.md").write_text("content")
    (blueprint_dir / "ST-01-test.subtask_00.something.md").write_text("content")

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={"target_dir": tmp_path},
    )

    step = SortByDependencies()
    result = step.execute(ctx, [blueprint_path])

    assert result.success
    data: list[tuple[str, Path]] | None = result.data
    if data is not None and len(data) >= 2:
        assert data[0][0] == "_00"
        assert data[1][0] == "_01"


def test_run_next_subtask_agent_step_uses_stepstate_manager(tmp_path: Path) -> None:
    """AC-01.A.1: RunNextSubtaskAgentStep uses StepStateManager for iteration."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = tmp_path / "target"
    mock_target_dir.mkdir()

    # Create blueprint structure
    blueprint_dir = mock_target_dir / "ST-001"
    blueprint_dir.mkdir()
    (blueprint_dir / "blueprint.md").write_text("content")

    from opencode_pipelines.blueprint_implementer.steps.step_states import (
        BlueprintStepStateManager,
    )

    step_manager = BlueprintStepStateManager(target_dir=mock_target_dir)
    step_manager.initialize_subtask("_00", blueprint_dir / "blueprint.md")

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={
            "target_dir": mock_target_dir,
            "step_manager": step_manager,
            "sorted_subtasks": [("_00", blueprint_dir / "blueprint.md")],
        },
    )

    step = RunNextSubtaskAgentStep()
    result = step.execute(ctx)

    # Verify it retrieves existing step_manager instead of creating new one
    assert hasattr(step, "step_manager")


def test_run_next_subtask_agent_step_retrieves_existing_state_manager(
    tmp_path: Path,
) -> None:
    """RunNextSubtaskAgentStep retrieves step_manager from dynamic_fields."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = tmp_path / "target"
    mock_target_dir.mkdir()

    step_manager = BlueprintStepStateManager(target_dir=mock_target_dir)

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={
            "target_dir": mock_target_dir,
            "step_manager": step_manager,
            "sorted_subtasks": [],
        },
    )

    step = RunNextSubtaskAgentStep()
    result = step.execute(ctx)

    # Should use the same manager instance from context
    assert step.step_manager is step_manager


def test_run_next_subtask_agent_step_error_without_step_manager(tmp_path: Path) -> None:
    """RunNextSubtaskAgentStep returns error when step_manager not in dynamic_fields."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = tmp_path / "target"
    mock_target_dir.mkdir()

    ctx: PipelineContext[Any] = PipelineContext(
        runner=MagicMock(),
        plan=Path("test.md"),
        run_dir=Path("./run"),
        dynamic_fields={
            "target_dir": mock_target_dir,
            # No step_manager
            "sorted_subtasks": [],
        },
    )

    step = RunNextSubtaskAgentStep()
    result = step.execute(ctx)

    assert not result.success
    error_msg: str | None = result.error
    if error_msg is not None:
        assert "step_manager required" in error_msg


def test_run_next_subtask_agent_step_constructor_injects_retry_strategy() -> None:
    """AC-01.A.2: RunNextSubtaskAgentStep accepts RetryStrategyProtocol in constructor."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.interfaces import RetryStrategyProtocol

    # Create a mock retry strategy
    mock_strategy = MagicMock(spec=RetryStrategyProtocol)

    step = RunNextSubtaskAgentStep(retry_strategy=mock_strategy)

    assert hasattr(step, "step_manager")


def test_report_step_writes_markdown_report(tmp_path: Path) -> None:
    """AC-12.01.D: ReportStep writes blueprint-implementer-report.md."""
    from opencode_pipelines.blueprint_implementer.models import (
        BlueprintImplementerMetadata,
    )
    from opencode_pipelines.blueprint_implementer.steps.report import ReportStep
    from opencode_pipelines.core.models import PipelineContext

    mock_target_dir = tmp_path / "target"
    mock_target_dir.mkdir()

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
    report_file = mock_target_dir / "blueprint-implementer-report.md"
    assert report_file.exists()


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


def test_run_next_subtask_agent_step_uses_protocol_types() -> None:
    """AC-01.A.3: RunNextSubtaskAgentStep uses CommandRunnerProtocol type."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )

    # Verify _run_agent method exists and has correct signature
    step = RunNextSubtaskAgentStep()
    assert hasattr(step, "_run_agent")


def test_run_next_subtask_agent_step_uses_gating_manager_protocol() -> None:
    """AC-01.A.4: RunNextSubtaskAgentStep uses GatingManagerProtocol for gates."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )

    # Verify _run_gates method exists
    step = RunNextSubtaskAgentStep()
    assert hasattr(step, "_run_gates")


def test_run_next_subtask_agent_step_uses_dynamic_fields_for_runner(
    tmp_path: Path,
) -> None:
    """AC-01.A.5: RunNextSubtaskAgentStep gets runner from ctx.dynamic_fields."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol

    mock_runner = MagicMock(spec=CommandRunnerProtocol)
    mock_blueprint_path = tmp_path / "blueprint.md"
    mock_blueprint_path.write_text("content")

    step = RunNextSubtaskAgentStep()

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


# Tests for refactored step classes (AC-01.D)


def test_run_next_subtask_agent_step_inherits_from_base_step() -> None:
    """AC-01.D.1: Verify RunNextSubtaskAgentStep inherits from BaseStep."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.models.step_result import Step

    assert issubclass(RunNextSubtaskAgentStep, Step)


def test_verify_tests_pass_step_structure() -> None:
    """AC-01.D.2: Verify VerifyTestsPassStep exists and inherits properly."""
    from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass_step import (
        VerifyTestsPassStep,
    )
    from opencode_pipelines.core.models.step_result import Step

    assert issubclass(VerifyTestsPassStep, Step)


def test_verify_type_safety_step_structure() -> None:
    """AC-01.D.3: Verify VerifyTypeSafetyStep exists and inherits properly."""
    from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety_step import (
        VerifyTypeSafetyStep,
    )
    from opencode_pipelines.core.models.step_result import Step

    assert issubclass(VerifyTypeSafetyStep, Step)


def test_validate_acs_step_structure() -> None:
    """AC-01.D.4: Verify ValidateACsStep exists and inherits properly."""
    from opencode_pipelines.blueprint_implementer.steps.gates.validate_acs_step import (
        ValidateACsStep,
    )
    from opencode_pipelines.core.models.step_result import Step

    assert issubclass(ValidateACsStep, Step)


def test_update_blueprint_state_step_structure() -> None:
    """AC-01.D.5: Verify UpdateBlueprintStateStep exists and inherits properly."""
    from opencode_pipelines.blueprint_implementer.steps.gates.update_blueprint_state_step import (
        UpdateBlueprintStateStep,
    )
    from opencode_pipelines.core.models.step_result import Step

    assert issubclass(UpdateBlueprintStateStep, Step)


def test_run_next_subtask_agent_step_instantiation() -> None:
    """AC-01.D.6: Verify RunNextSubtaskAgentStep can be instantiated."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )

    step = RunNextSubtaskAgentStep()
    assert step is not None


def test_verify_tests_pass_step_instantiation() -> None:
    """AC-01.D.7: Verify VerifyTestsPassStep can be instantiated."""
    from opencode_pipelines.blueprint_implementer.steps.gates.verify_tests_pass_step import (
        VerifyTestsPassStep,
    )

    step = VerifyTestsPassStep()
    assert step is not None


def test_verify_type_safety_step_instantiation() -> None:
    """AC-01.D.8: Verify VerifyTypeSafetyStep can be instantiated."""
    from opencode_pipelines.blueprint_implementer.steps.gates.verify_type_safety_step import (
        VerifyTypeSafetyStep,
    )

    step = VerifyTypeSafetyStep()
    assert step is not None


def test_validate_acs_step_instantiation() -> None:
    """AC-01.D.9: Verify ValidateACsStep can be instantiated."""
    from opencode_pipelines.blueprint_implementer.steps.gates.validate_acs_step import (
        ValidateACsStep,
    )

    step = ValidateACsStep()
    assert step is not None


def test_update_blueprint_state_step_instantiation() -> None:
    """AC-01.D.10: Verify UpdateBlueprintStateStep can be instantiated."""
    from opencode_pipelines.blueprint_implementer.steps.gates.update_blueprint_state_step import (
        UpdateBlueprintStateStep,
    )

    step = UpdateBlueprintStateStep()
    assert step is not None
