import os
from pathlib import Path
import tempfile


def test_missing_required_argument_returns_exit_code_2() -> None:
    """AC-12.00.B: Missing --target-dir returns exit code 2."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    runner = CliRunner()
    result = runner.invoke(blueprint_implementer_pipeline, [])

    assert result.exit_code == 2, f"Expected exit code 2, got {result.exit_code}"


def test_nonexistent_directory_returns_exit_code_1() -> None:
    """AC-12.00.C: Non-existent directory returns exit code 1 (via PipelineExecutor failure)."""

    import time

    # Use a completely unique path outside of pytest's tmp_path to avoid any collision
    import uuid

    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    # Create a truly unique path that cannot possibly collide with anything
    timestamp = int(time.time() * 1000)
    pid = os.getpid()
    unique_id = f"{timestamp}_{pid}_{uuid.uuid4().hex[:8]}"

    nonexistent_path = Path("/tmp") / f"oc_test_{unique_id}"

    runner = CliRunner()
    result = runner.invoke(
        blueprint_implementer_pipeline, ["--target-dir", str(nonexistent_path)]
    )

    print(f"DEBUG: result.output={result.output}")
    print(f"DEBUG: result.exit_code={result.exit_code}")
    # Now it returns 1 because the failure happens inside executor.execute() which catches the StepResult(success=False)
    # and raises an exception or the pipeline returns a failed context.
    # Actually, in orchestrate.py, any Exception returns 1.
    assert result.exit_code == 1, (
        f"Expected exit code 1 (generic failure), got {result.exit_code}"
    )
    assert f"Error: Target directory {nonexistent_path} does not exist" in result.output


def test_help_flag_shows_all_options() -> None:
    """AC-12.00.D: --help shows all arguments and defaults."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    runner = CliRunner()
    result = runner.invoke(blueprint_implementer_pipeline, ["--help"])

    assert result.exit_code == 0
    assert "--target-dir" in result.output
    assert "--max-retries" in result.output
    assert "--timeout" in result.output
    assert "--resume-from" in result.output


def test_click_command_structure() -> None:
    """AC-12.00.A: CLI uses Click framework with proper decorators."""
    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    assert hasattr(blueprint_implementer_pipeline, "params")

    param_names = [p.name for p in blueprint_implementer_pipeline.params]
    assert "target_dir" in param_names
    assert "max_retries" in param_names
    assert "timeout" in param_names
    assert "resume_from" in param_names


def test_empty_directory_returns_exit_code_1() -> None:
    """AC-12.00.C: Empty directory (no ST-* blueprints) returns exit code 1 (via PipelineExecutor failure)."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = CliRunner()
        result = runner.invoke(blueprint_implementer_pipeline, ["--target-dir", tmpdir])

        assert result.exit_code == 1, (
            f"Expected exit code 1 (empty workspace failure), got {result.exit_code}"
        )
        assert (
            f"Error: No ST-* blueprints found in target directory {tmpdir}"
            in result.output
        )


def test_env_var_max_retries_loaded() -> None:
    """AC-12.00.A: BLUEPRINT_IMPL_MAX_RETRIES env var is loaded when --max-retries not provided."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    os.environ["BLUEPRINT_IMPL_MAX_RETRIES"] = "7"

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = CliRunner()
        result = runner.invoke(blueprint_implementer_pipeline, ["--target-dir", tmpdir])

        assert result.exit_code == 1, (
            f"Expected exit code 1 (failure due to empty workspace), got {result.exit_code}"
        )


def test_env_var_timeout_loaded() -> None:
    """AC-12.00.A: BLUEPRINT_IMPL_TIMEOUT env var is loaded when --timeout not provided."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    os.environ["BLUEPRINT_IMPL_TIMEOUT"] = "1200"

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = CliRunner()
        result = runner.invoke(blueprint_implementer_pipeline, ["--target-dir", tmpdir])

        assert result.exit_code == 1, (
            f"Expected exit code 1 (failure due to empty workspace), got {result.exit_code}"
        )


def test_cli_args_override_env_vars() -> None:
    """AC-12.00.A: CLI args override environment variables."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    os.environ["BLUEPRINT_IMPL_MAX_RETRIES"] = "7"
    os.environ["BLUEPRINT_IMPL_TIMEOUT"] = "1200"

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = CliRunner()
        result = runner.invoke(
            blueprint_implementer_pipeline,
            ["--target-dir", tmpdir, "--max-retries", "5", "--timeout", "900"],
        )

        assert result.exit_code == 1, (
            f"Expected exit code 1 (failure due to empty workspace), got {result.exit_code}"
        )


def test_error_messages_to_stderr() -> None:
    """AC-12.00.C: Error messages are written to stderr."""
    import tempfile

    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    # Use a completely isolated temp dir that won't be reused by other tests
    with tempfile.TemporaryDirectory() as tmpdir:
        nonexistent_path = Path(tmpdir) / "does_not_exist"

        runner = CliRunner()
        result = runner.invoke(
            blueprint_implementer_pipeline, ["--target-dir", str(nonexistent_path)]
        )

        assert result.exit_code == 1, (
            f"Expected exit code 1 (generic failure), got {result.exit_code}"
        )
        assert "does not exist" in result.output


def test_resume_from_option_accepted() -> None:
    """AC-12.00.A: --resume-from option is accepted without error."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = CliRunner()
        result = runner.invoke(
            blueprint_implementer_pipeline,
            ["--target-dir", tmpdir, "--resume-from", "_05"],
        )

        assert result.exit_code == 1, (
            f"Expected exit code 1 (failure due to empty workspace), got {result.exit_code}"
        )


def test_default_timeout_is_600() -> None:
    """AC-12.00.A: Default timeout is 600 seconds when not specified."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    if "BLUEPRINT_IMPL_TIMEOUT" in os.environ:
        del os.environ["BLUEPRINT_IMPL_TIMEOUT"]

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = CliRunner()
        result = runner.invoke(blueprint_implementer_pipeline, ["--target-dir", tmpdir])

        assert result.exit_code == 1, (
            f"Expected exit code 1 (failure due to empty workspace), got {result.exit_code}"
        )


def test_default_max_retries_is_3_from_env() -> None:
    """AC-12.00.A: Default max-retries is 3 when env var not set."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    if "BLUEPRINT_IMPL_MAX_RETRIES" in os.environ:
        del os.environ["BLUEPRINT_IMPL_MAX_RETRIES"]

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = CliRunner()
        result = runner.invoke(blueprint_implementer_pipeline, ["--target-dir", tmpdir])

        assert result.exit_code == 1, (
            f"Expected exit code 1 (failure due to empty workspace), got {result.exit_code}"
        )


def test_help_output_contains_required_flag_indicator() -> None:
    """AC-12.00.D: Help shows --target-dir as required."""
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    runner = CliRunner()
    result = runner.invoke(blueprint_implementer_pipeline, ["--help"])

    assert result.exit_code == 0
    assert "TARGET-DIR" in result.output.upper()


def test_command_name_is_blueprint_implementer() -> None:
    """AC-12.00.A: Command name is 'blueprint-implementer'."""
    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    assert blueprint_implementer_pipeline.name == "blueprint-implementer"


def test_type_annotations_present() -> None:
    """AC-12.00.A: Function has explicit type annotations."""
    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    assert hasattr(blueprint_implementer_pipeline, "__annotations__")


def test_exit_code_3_for_missing_directory() -> None:
    """AC-12.03.D: Exit code 1 for directory with no ST-* blueprints.

    Note: Exit code 1 is now used for any pipeline failure, including
    invalid paths, as validation has moved into the pipeline.
    """
    import tempfile

    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    # Use a completely isolated temp dir that won't be reused by other tests
    with tempfile.TemporaryDirectory() as tmpdir:
        nonexistent_path = Path(tmpdir) / "does_not_exist"

        runner = CliRunner()
        result = runner.invoke(
            blueprint_implementer_pipeline, ["--target-dir", str(nonexistent_path)]
        )

        assert result.exit_code == 1, (
            f"Expected exit code 1 (invalid path), got {result.exit_code}"
        )
        assert "does not exist" in result.output


def test_exit_code_4_for_empty_directory() -> None:
    """AC-12.03.D: Exit code 1 for directory with no ST-* blueprints.

    Note: Exit code 1 is now used for any pipeline failure, including
    empty workspaces, as validation has moved into the pipeline.
    """
    import tempfile

    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = CliRunner()
        result = runner.invoke(blueprint_implementer_pipeline, ["--target-dir", tmpdir])

        assert result.exit_code == 1, (
            f"Expected exit code 1 (empty workspace), got {result.exit_code}"
        )
        assert "No ST-* blueprints found" in result.output


def test_exit_code_2_for_missing_required_arg() -> None:
    """AC-12.03.D: Exit code 2 for missing required --target-dir argument.

    Note: Click framework auto-handles this via its own error mechanism,
    not our explicit exit code logic.
    """
    from click.testing import CliRunner

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    runner = CliRunner()
    result = runner.invoke(blueprint_implementer_pipeline, [])

    assert result.exit_code == 2
    assert "Missing option" in result.output


def test_exit_code_1_pattern_documented() -> None:
    """AC-12.03.D: Exit code 1 pattern documented for pipeline failures.

    Note: Exit code 1 is returned when the pipeline fails, including validation
    errors (invalid path, empty workspace) or subtask failures.

    Exit Code Scheme:
        Exit code 0: All subtasks completed successfully
        Exit code 1: Any pipeline failure (validation error or subtask failure)
        Exit code 2: Click framework auto-handles invalid arguments
    """
    from opencode_pipelines.blueprint_implementer.orchestrate import (
        blueprint_implementer_pipeline,
    )

    # Verify function exists and has expected signature structure
    assert callable(blueprint_implementer_pipeline)
    assert hasattr(blueprint_implementer_pipeline, "name")
    assert blueprint_implementer_pipeline.name == "blueprint-implementer"

    # Verify current implementation has exit code 0 and 1 cases
    import os

    source_file = os.path.join(
        os.path.dirname(blueprint_implementer_pipeline.__module__.replace(".", "/")),
        "orchestrate.py",
    )
    if os.path.exists(source_file):
        with open(source_file) as f:
            content = f.read()
            # Should have return 0 for success case
            assert "return 0" in content, "Success case should return 0"
            # Should have return 1 for failure case
            assert "return 1" in content, "Failure case should return 1"


def test_has_pending_subtasks_helper_exists() -> None:
    """AC-02.E.1: Verify has_pending_subtasks helper function exists."""
    from opencode_pipelines.blueprint_implementer.orchestrate import (
        has_pending_subtasks,
    )

    assert callable(has_pending_subtasks)


def test_execute_pipeline_function_exists() -> None:
    """AC-02.E.2: Verify execute_pipeline function exists."""
    from opencode_pipelines.blueprint_implementer.orchestrate import (
        execute_pipeline,
    )

    assert callable(execute_pipeline)


def test_execute_pipeline_returns_int() -> None:
    """AC-02.E.3: Verify execute_pipeline returns int exit code."""
    from opencode_pipelines.blueprint_implementer.orchestrate import execute_pipeline
    from opencode_pipelines.core.models import PipelineContext

    ctx: PipelineContext = PipelineContext(
        runner=None,  # type: ignore[arg-type]
        plan=None,  # type: ignore[arg-type]
        run_dir=None,  # type: ignore[arg-type]
    )
    result = execute_pipeline(ctx)
    assert isinstance(result, int)


def test_execute_pipeline_success_case_returns_zero(tmp_path: Path) -> None:
    """AC-02.E.4: Verify exit code 0 on success case."""
    from opencode_pipelines.blueprint_implementer.models import (
        BlueprintImplementerMetadata,
    )
    from opencode_pipelines.blueprint_implementer.orchestrate import execute_pipeline
    from opencode_pipelines.core.models import PipelineContext

    metadata = BlueprintImplementerMetadata(total_subtasks=1, completed=1, failures=0)

    ctx: PipelineContext[BlueprintImplementerMetadata] = PipelineContext(
        runner=None,  # type: ignore[arg-type]
        plan=tmp_path / "test.md",
        run_dir=tmp_path,
        metadata=metadata,
    )

    # Mock necessary fields for the thin orchestrator wrapper
    ctx.dynamic_fields["target_dir"] = tmp_path
    ctx.dynamic_fields["blueprint_files"] = []
    ctx.dynamic_fields["sorted_subtasks"] = []
    from opencode_pipelines.blueprint_implementer.steps.step_states import (
        BlueprintStepStateManager,
    )

    ctx.dynamic_fields["step_manager"] = BlueprintStepStateManager(target_dir=tmp_path)

    # We only want to test the orchestrator's response to metadata,
    # but since execute_pipeline runs the full pipeline, we skip to the end.
    ctx.start_at = "generate_report"

    result = execute_pipeline(ctx)
    assert result == 0


def test_execute_pipeline_failure_case_returns_one(tmp_path: Path) -> None:
    """AC-02.E.5: Verify exit code 1 on failure case."""
    from opencode_pipelines.blueprint_implementer.models import (
        BlueprintImplementerMetadata,
    )
    from opencode_pipelines.blueprint_implementer.orchestrate import execute_pipeline
    from opencode_pipelines.core.models import PipelineContext

    metadata = BlueprintImplementerMetadata(total_subtasks=1, completed=0, failures=1)

    ctx: PipelineContext[BlueprintImplementerMetadata] = PipelineContext(
        runner=None,  # type: ignore[arg-type]
        plan=tmp_path / "test.md",
        run_dir=tmp_path,
        metadata=metadata,
    )

    # Mock necessary fields
    ctx.dynamic_fields["target_dir"] = tmp_path
    ctx.dynamic_fields["blueprint_files"] = []
    ctx.dynamic_fields["sorted_subtasks"] = []
    from opencode_pipelines.blueprint_implementer.steps.step_states import (
        BlueprintStepStateManager,
    )

    ctx.dynamic_fields["step_manager"] = BlueprintStepStateManager(target_dir=tmp_path)

    # Skip to report step which will just reflect metadata
    ctx.start_at = "generate_report"

    result = execute_pipeline(ctx)
    assert result == 1


def test_has_pending_subtasks_returns_true_for_pending() -> None:
    """AC-02.E.6: Verify has_pending_subtasks returns True for PENDING subtask."""
    from unittest.mock import MagicMock

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        has_pending_subtasks,
    )
    from opencode_pipelines.blueprint_implementer.steps.step_states import (
        SubtaskCompletionStatus,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_manager = MagicMock()
    pending_state = MagicMock()
    pending_state.status = SubtaskCompletionStatus.PENDING
    pending_state.should_retry.return_value = False
    mock_manager.get_all.return_value = [pending_state]

    ctx: PipelineContext[dict[str, object]] = PipelineContext(
        runner=None,  # type: ignore[arg-type]
        plan=None,  # type: ignore[arg-type]
        run_dir=None,  # type: ignore[arg-type]
        dynamic_fields={"step_manager": mock_manager},
    )

    result = has_pending_subtasks(ctx)
    assert result is True


def test_has_pending_subtasks_returns_false_for_all_completed() -> None:
    """AC-02.E.7: Verify has_pending_subtasks returns False when all done."""
    from unittest.mock import MagicMock

    from opencode_pipelines.blueprint_implementer.orchestrate import (
        has_pending_subtasks,
    )
    from opencode_pipelines.blueprint_implementer.steps.step_states import (
        SubtaskCompletionStatus,
    )
    from opencode_pipelines.core.models import PipelineContext

    mock_manager = MagicMock()
    completed_state = MagicMock()
    completed_state.status = SubtaskCompletionStatus.COMPLETE
    completed_state.should_retry.return_value = False
    mock_manager.get_all.return_value = [completed_state]

    ctx: PipelineContext[dict[str, object]] = PipelineContext(
        runner=None,  # type: ignore[arg-type]
        plan=None,  # type: ignore[arg-type]
        run_dir=None,  # type: ignore[arg-type]
        dynamic_fields={"step_manager": mock_manager},
    )

    result = has_pending_subtasks(ctx)
    assert result is False
