"""
tests/core/test_runner.py

Unit tests for core/runner.py.

Covers path translation and mode dispatch. All subprocess.run calls mocked.
"""

from contextlib import redirect_stdout
import io
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from opencode_pipelines.core import runner as m


@pytest.fixture
def temp_project_root(tmp_path: Path, monkeypatch: Any) -> Path:
    monkeypatch.setattr(m, "PROJECT_ROOT", tmp_path)
    return tmp_path


def test_translates_project_root_to_workspace(temp_project_root: Path) -> None:
    args: list[str] = [f"{temp_project_root}/web/modules/custom/foo.php"]
    result: list[str] = m.translate_args(args, temp_project_root)
    assert result == ["/workspace/web/modules/custom/foo.php"]


def test_translates_multiple_occurrences(temp_project_root: Path) -> None:
    args: list[str] = [
        f"file1: {temp_project_root}/a.php, file2: {temp_project_root}/b.php"
    ]
    result: list[str] = m.translate_args(args, temp_project_root)
    assert "/workspace/a.php" in result[0]
    assert "/workspace/b.php" in result[0]
    assert str(temp_project_root) not in result[0]


def test_leaves_non_path_args_unchanged(temp_project_root: Path) -> None:
    args: list[str] = ["run", "--agent", "planner", "just a string"]
    result: list[str] = m.translate_args(args, temp_project_root)
    assert result == args


def test_translates_multiple_args(temp_project_root: Path) -> None:
    args: list[str] = [
        str(temp_project_root / "a.php"),
        "literal",
        str(temp_project_root / "b.php"),
    ]
    result: list[str] = m.translate_args(args, temp_project_root)
    assert result[0] == "/workspace/a.php"
    assert result[1] == "literal"
    assert result[2] == "/workspace/b.php"


def test_returns_true_when_container_running() -> None:
    with patch("opencode_pipelines.core.runner.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(
            stdout="other-container\nopencode-server\n",
            returncode=0,
        )
        assert m.server_is_running() is True


def test_returns_false_when_container_not_running() -> None:
    with patch("opencode_pipelines.core.runner.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stdout="other-container\n", returncode=0)
        assert m.server_is_running() is False


def test_returns_false_when_no_containers() -> None:
    with patch("opencode_pipelines.core.runner.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(stdout="", returncode=0)
        assert m.server_is_running() is False


def test_stops_container() -> None:
    with patch("opencode_pipelines.core.runner.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        m.cmd_stop()
        mock_run.assert_called_once()
        assert "stop" in mock_run.call_args[0][0]


def test_prints_stopped_message() -> None:
    with patch("opencode_pipelines.core.runner.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        buf = io.StringIO()
        with redirect_stdout(buf):
            m.cmd_stop()
        assert "stopped" in buf.getvalue()


def test_prints_no_server_when_not_running() -> None:
    with patch("opencode_pipelines.core.runner.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=1)
        buf = io.StringIO()
        with redirect_stdout(buf):
            m.cmd_stop()
        assert "No server" in buf.getvalue()


def test_runs_standalone_when_no_server(temp_project_root: Path) -> None:
    with (
        patch("opencode_pipelines.core.runner.server_is_running", return_value=False),
        patch("opencode_pipelines.core.runner.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        code: int = m.cmd_run(
            ["run", "--agent", "planner", "prompt"], temp_project_root
        )
        assert code == 0
        cmd = mock_run.call_args[0][0]
        assert "docker" in cmd[0]
        assert "run" in cmd


def test_execs_into_server_when_running(temp_project_root: Path) -> None:
    with (
        patch("opencode_pipelines.core.runner.server_is_running", return_value=True),
        patch("opencode_pipelines.core.runner.sys.stdin") as mock_stdin,
        patch("opencode_pipelines.core.runner.subprocess.run") as mock_run,
    ):
        mock_stdin.isatty.return_value = False
        mock_run.return_value = MagicMock(returncode=0)
        code: int = m.cmd_run(
            ["run", "--agent", "planner", "prompt"], temp_project_root
        )
        assert code == 0
        cmd = mock_run.call_args[0][0]
        assert "exec" in cmd
        assert "opencode-server" in cmd


def test_translates_paths_in_run(temp_project_root: Path) -> None:
    with (
        patch("opencode_pipelines.core.runner.server_is_running", return_value=False),
        patch("opencode_pipelines.core.runner.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=0)
        prompt = f"file: {temp_project_root}/Foo.php"
        m.cmd_run(["run", "--agent", "planner", prompt], temp_project_root)
        cmd = mock_run.call_args[0][0]
        # The prompt argument itself must be translated
        prompt_in_cmd: list[str] = [a for a in cmd if "file:" in a]
        assert prompt_in_cmd, "prompt not found in cmd"
        assert "/workspace/Foo.php" in prompt_in_cmd[0]
        assert str(temp_project_root) not in prompt_in_cmd[0]


def test_returns_nonzero_exit_code(temp_project_root: Path) -> None:
    with (
        patch("opencode_pipelines.core.runner.server_is_running", return_value=False),
        patch("opencode_pipelines.core.runner.subprocess.run") as mock_run,
    ):
        mock_run.return_value = MagicMock(returncode=1)
        code: int = m.cmd_run(
            ["run", "--agent", "planner", "prompt"], temp_project_root
        )
        assert code == 1


def test_includes_workspace_volume(temp_project_root: Path) -> None:
    flags: list[str] = m.common_flags(temp_project_root)
    flags_str = " ".join(flags)
    assert "/workspace" in flags_str


def test_includes_network_host(temp_project_root: Path) -> None:
    flags: list[str] = m.common_flags(temp_project_root)
    assert "host" in flags


def test_includes_workdir(temp_project_root: Path) -> None:
    flags: list[str] = m.common_flags(temp_project_root)
    assert "/workspace" in flags


def test_includes_opencode_env_flag(temp_project_root: Path) -> None:
    flags: list[str] = m.common_flags(temp_project_root)
    flags_str = " ".join(flags)
    assert "OPENCODE_EXPERIMENTAL_LSP_TOOL" in flags_str
