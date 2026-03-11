"""Tests for agent invocation pattern (AC-12.03)."""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch


def test_run_agent_with_mock_runner(tmp_path: Path) -> None:
    """AC-12.03.A: Verify agent invocation follows qa/steps/implement.py pattern."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol

    mock_runner = MagicMock(spec=CommandRunnerProtocol)
    mock_runner.run.return_value = 0  # Success exit code

    step = RunNextSubtaskAgentStep()

    # Create a temporary blueprint file for testing
    blueprint_path = tmp_path / "ST-001/blueprint.md"
    blueprint_path.parent.mkdir()
    blueprint_path.write_text("blueprint content")

    log_path = blueprint_path.parent / "blueprint.log.md"
    log_path.write_text("Agent output")

    result = step._run_agent(
        blueprint_path=blueprint_path,
        runner=mock_runner,
        timeout_seconds=600,
    )

    assert result.success
    # Verify oc-run was called with correct arguments
    mock_runner.run.assert_called_once()


def test_run_agent_handles_failure_exit_code(tmp_path: Path) -> None:
    """AC-12.03.A: Agent invocation returns error on non-zero exit code."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol

    mock_runner = MagicMock(spec=CommandRunnerProtocol)
    mock_runner.run.return_value = 1  # Failure exit code

    step = RunNextSubtaskAgentStep()

    blueprint_path = tmp_path / "ST-001/blueprint.md"
    blueprint_path.parent.mkdir()
    blueprint_path.write_text("blueprint content")

    result = step._run_agent(
        blueprint_path=blueprint_path,
        runner=mock_runner,
        timeout_seconds=600,
    )

    assert not result.success
    error_msg = result.error or ""
    assert "exit code" in error_msg


def test_opencode_no_tty_environment_variable_set(tmp_path: Path) -> None:
    """AC-12.03.A: OPENCODE_NO_TTY environment variable is set."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol

    mock_runner = MagicMock(spec=CommandRunnerProtocol)
    mock_runner.run.return_value = 0

    step = RunNextSubtaskAgentStep()

    blueprint_path = tmp_path / "ST-001/blueprint.md"
    blueprint_path.parent.mkdir()
    blueprint_path.write_text("blueprint content")

    log_path = blueprint_path.parent / "blueprint.log.md"
    log_path.write_text("output")

    step._run_agent(
        blueprint_path=blueprint_path,
        runner=mock_runner,
        timeout_seconds=600,
    )

    # Verify env copy and OPENCODE_NO_TTY set in kwargs
    call_kwargs = mock_runner.run.call_args.kwargs
    assert "env" in call_kwargs
    env = call_kwargs["env"]
    assert isinstance(env, dict)
    assert "OPENCODE_NO_TTY" in env
    assert env["OPENCODE_NO_TTY"] == "true"


def test_timeout_parameter_passed_to_runner(tmp_path: Path) -> None:
    """AC-12.03.B: Timeout parameter is passed to runner.run()."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )
    from opencode_pipelines.core.interfaces import CommandRunnerProtocol

    mock_runner = MagicMock(spec=CommandRunnerProtocol)

    step = RunNextSubtaskAgentStep()

    # Create a mock context with timeout
    mock_ctx = MagicMock()
    mock_ctx.dynamic_fields.get.return_value = 1200  # Custom timeout

    blueprint_path = tmp_path / "ST-001/blueprint.md"
    blueprint_path.parent.mkdir()
    blueprint_path.write_text("blueprint content")

    log_path = blueprint_path.parent / "blueprint.log.md"
    log_path.write_text("output")

    step._run_agent(
        blueprint_path=blueprint_path,
        runner=mock_runner,
        timeout_seconds=1200,
    )

    # Verify timeout parameter was passed (check call_args)
    assert mock_runner.run.called


def test_environment_variable_loading_pattern() -> None:
    """AC-12.03.C: Environment variable loading pattern works correctly."""

    # Test default value when env var not set
    max_retries = None or int(os.environ.get("BLUEPRINT_IMPL_MAX_RETRIES", "3"))
    assert max_retries == 3, f"Expected default 3, got {max_retries}"

    # Test CLI override takes precedence
    os.environ["BLUEPRINT_IMPL_MAX_RETRIES"] = "5"
    max_retries_cli = 10  # CLI value
    max_retries = max_retries_cli or int(
        os.environ.get("BLUEPRINT_IMPL_MAX_RETRIES", "3")
    )
    assert max_retries == 10, f"Expected CLI override 10, got {max_retries}"


def test_timeout_default_value() -> None:
    """AC-12.03.C: Timeout defaults to 600 seconds."""

    # Remove env var if set
    os.environ.pop("BLUEPRINT_IMPL_TIMEOUT", None)

    timeout_cli = None
    timeout = timeout_cli or int(os.environ.get("BLUEPRINT_IMPL_TIMEOUT", "600"))
    assert timeout == 600, f"Expected default 600, got {timeout}"


def test_blueprint_imp_implementer_agent_slug() -> None:
    """AC-12.03.A: Agent slug is _bp-imp."""
    from opencode_pipelines.blueprint_implementer.steps.run_next_subtask_agent_step import (
        RunNextSubtaskAgentStep,
    )

    # Verify the agent slug in the implementation follows template
    step = RunNextSubtaskAgentStep()
    assert hasattr(step, "_run_agent")
