"""
tests/core/test_runner.py

Unit tests for opencode_pipelines.core.runner.py (future: core/runner.py).

Covers path translation and mode dispatch. All subprocess.run calls mocked.

LIBRARY UPGRADE NOTE: When adding pytest, replace TestCase with plain
functions and use monkeypatch for env vars.
"""

import os
import sys
import tempfile
import shutil
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, call

# SRC = Path(__file__).resolve().parents[3] / "bin"
# sys.path.insert(0, str(SRC))

from opencode_pipelines.core import runner as m


class TestTranslateArgs(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._orig_root = m.PROJECT_ROOT
        m.PROJECT_ROOT = self.tmp

    def tearDown(self):
        m.PROJECT_ROOT = self._orig_root
        shutil.rmtree(self.tmp)

    def test_translates_project_root_to_workspace(self):
        args = [f"{self.tmp}/web/modules/custom/foo.php"]
        result = m.translate_args(args, self.tmp)
        self.assertEqual(result, ["/workspace/web/modules/custom/foo.php"])

    def test_translates_multiple_occurrences(self):
        args = [f"file1: {self.tmp}/a.php, file2: {self.tmp}/b.php"]
        result = m.translate_args(args, self.tmp)
        self.assertIn("/workspace/a.php", result[0])
        self.assertIn("/workspace/b.php", result[0])
        self.assertNotIn(str(self.tmp), result[0])

    def test_leaves_non_path_args_unchanged(self):
        args = ["run", "--agent", "qa-planner", "just a string"]
        result = m.translate_args(args, self.tmp)
        self.assertEqual(result, args)

    def test_translates_multiple_args(self):
        args = [str(self.tmp / "a.php"), "literal", str(self.tmp / "b.php")]
        result = m.translate_args(args, self.tmp)
        self.assertEqual(result[0], "/workspace/a.php")
        self.assertEqual(result[1], "literal")
        self.assertEqual(result[2], "/workspace/b.php")


class TestServerIsRunning(unittest.TestCase):

    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_returns_true_when_container_running(self, mock_run):
        mock_run.return_value = MagicMock(
            stdout="other-container\nopencode-server\n",
            returncode=0,
        )
        self.assertTrue(m.server_is_running())

    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_returns_false_when_container_not_running(self, mock_run):
        mock_run.return_value = MagicMock(stdout="other-container\n", returncode=0)
        self.assertFalse(m.server_is_running())

    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_returns_false_when_no_containers(self, mock_run):
        mock_run.return_value = MagicMock(stdout="", returncode=0)
        self.assertFalse(m.server_is_running())


class TestCmdStop(unittest.TestCase):

    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_stops_container(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        m.cmd_stop()
        mock_run.assert_called_once()
        self.assertIn("stop", mock_run.call_args[0][0])

    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_prints_stopped_message(self, mock_run):
        import io
        from contextlib import redirect_stdout
        mock_run.return_value = MagicMock(returncode=0)
        buf = io.StringIO()
        with redirect_stdout(buf):
            m.cmd_stop()
        self.assertIn("stopped", buf.getvalue())

    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_prints_no_server_when_not_running(self, mock_run):
        import io
        from contextlib import redirect_stdout
        mock_run.return_value = MagicMock(returncode=1)
        buf = io.StringIO()
        with redirect_stdout(buf):
            m.cmd_stop()
        self.assertIn("No server", buf.getvalue())


class TestCmdRun(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._orig_root = m.PROJECT_ROOT
        m.PROJECT_ROOT = self.tmp

    def tearDown(self):
        m.PROJECT_ROOT = self._orig_root
        shutil.rmtree(self.tmp)

    @patch("opencode_pipelines.core.runner.server_is_running", return_value=False)
    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_runs_standalone_when_no_server(self, mock_run, _):
        mock_run.return_value = MagicMock(returncode=0)
        code = m.cmd_run(["run", "--agent", "qa-planner", "prompt"], self.tmp)
        self.assertEqual(code, 0)
        cmd = mock_run.call_args[0][0]
        self.assertIn("docker", cmd[0])
        self.assertIn("run", cmd)

    @patch("opencode_pipelines.core.runner.server_is_running", return_value=True)
    @patch("opencode_pipelines.core.runner.sys.stdin")
    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_execs_into_server_when_running(self, mock_run, mock_stdin, _):
        mock_stdin.isatty.return_value = False
        mock_run.return_value = MagicMock(returncode=0)
        code = m.cmd_run(["run", "--agent", "qa-planner", "prompt"], self.tmp)
        self.assertEqual(code, 0)
        cmd = mock_run.call_args[0][0]
        self.assertIn("exec", cmd)
        self.assertIn("opencode-server", cmd)

    @patch("opencode_pipelines.core.runner.server_is_running", return_value=False)
    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_translates_paths_in_run(self, mock_run, _):
        mock_run.return_value = MagicMock(returncode=0)
        prompt = f"file: {self.tmp}/Foo.php"
        m.cmd_run(["run", "--agent", "qa-planner", prompt], self.tmp)
        cmd = mock_run.call_args[0][0]
        # The prompt argument itself must be translated
        prompt_in_cmd = [a for a in cmd if "file:" in a]
        self.assertTrue(prompt_in_cmd, "prompt not found in cmd")
        self.assertIn("/workspace/Foo.php", prompt_in_cmd[0])
        self.assertNotIn(str(self.tmp), prompt_in_cmd[0])

    @patch("opencode_pipelines.core.runner.server_is_running", return_value=False)
    @patch("opencode_pipelines.core.runner.subprocess.run")
    def test_returns_nonzero_exit_code(self, mock_run, _):
        mock_run.return_value = MagicMock(returncode=1)
        code = m.cmd_run(["run", "--agent", "qa-planner", "prompt"], self.tmp)
        self.assertEqual(code, 1)


class TestCommonFlags(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_includes_workspace_volume(self):
        flags = m.common_flags(self.tmp)
        flags_str = " ".join(flags)
        self.assertIn("/workspace", flags_str)

    def test_includes_network_host(self):
        flags = m.common_flags(self.tmp)
        self.assertIn("host", flags)

    def test_includes_workdir(self):
        flags = m.common_flags(self.tmp)
        self.assertIn("/workspace", flags)

    def test_includes_opencode_env_flag(self):
        flags = m.common_flags(self.tmp)
        flags_str = " ".join(flags)
        self.assertIn("OPENCODE_EXPERIMENTAL_LSP_TOOL", flags_str)


if __name__ == "__main__":
    unittest.main(verbosity=2)
