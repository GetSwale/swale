"""
tests/qa/test_preflight.py

Unit tests for qa_preflight.py.

All subprocess.run and shutil.which calls are mocked — no real processes.

LIBRARY UPGRADE NOTE: When adding pytest, replace TestCase with plain
functions and use monkeypatch instead of unittest.mock.patch.
"""

from pathlib import Path
from typing import Any

import pytest

from opencode_pipelines.qa.steps import preflight as m


@pytest.fixture
def runner(tmp_path: Path) -> Any:
    from opencode_pipelines.core.tests.conftest import FakeRunner

    return FakeRunner(tmp_path, tmp_path / "oc-run.sh")


def test_fails_when_docker_missing(runner: Any, monkeypatch: Any) -> None:
    monkeypatch.setattr(
        "shutil.which", lambda cmd: None if cmd == "docker" else "/usr/bin/" + cmd
    )
    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1


def test_fails_when_ddev_missing(runner: Any, monkeypatch: Any) -> None:
    monkeypatch.setattr(
        "shutil.which", lambda cmd: None if cmd == "ddev" else "/usr/bin/" + cmd
    )
    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1


def test_fails_when_ddev_not_running(runner: Any, monkeypatch: Any) -> None:
    monkeypatch.setattr("shutil.which", lambda cmd: "/usr/bin/" + cmd)
    monkeypatch.delenv("IS_DDEV_PROJECT", raising=False)
    monkeypatch.delenv("DDEV_PROJECT", raising=False)
    runner.register_capture(
        ["ddev", "status", "--json-output"], stdout='{"raw":{"status":"stopped"}}'
    )
    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1


def test_fails_on_bad_json(runner: Any, monkeypatch: Any) -> None:
    monkeypatch.setattr("shutil.which", lambda cmd: "/usr/bin/" + cmd)
    monkeypatch.delenv("IS_DDEV_PROJECT", raising=False)
    monkeypatch.delenv("DDEV_PROJECT", raising=False)
    runner.register_capture(["ddev", "status", "--json-output"], stdout="not json")
    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1


def test_fails_when_phpunit_missing(runner: Any, monkeypatch: Any) -> None:
    monkeypatch.setattr("shutil.which", lambda cmd: "/usr/bin/" + cmd)
    runner.register_capture(
        ["ddev", "status", "--json-output"], stdout='{"raw":{"status":"running"}}'
    )
    runner.register_ddev_exit(["exec", "test", "-x", "vendor/bin/phpunit"], 1)
    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1


def test_passes_when_everything_ok(runner: Any, monkeypatch: Any) -> None:
    monkeypatch.setattr("shutil.which", lambda cmd: "/usr/bin/" + cmd)
    runner.register_capture(
        ["ddev", "status", "--json-output"], stdout='{"raw":{"status":"running"}}'
    )
    runner.register_ddev_exit(["exec", "test", "-x", "vendor/bin/phpunit"], 0)
    m.main(runner)


def test_error_message_mentions_docker(
    runner: Any, monkeypatch: Any, capsys: Any
) -> None:
    monkeypatch.setattr(
        "shutil.which", lambda cmd: None if cmd == "docker" else "/usr/bin/" + cmd
    )
    with pytest.raises(SystemExit):
        m.main(runner)
    captured = capsys.readouterr()
    assert "docker" in captured.err


def test_error_message_mentions_ddev_not_running(
    runner: Any, monkeypatch: Any, capsys: Any
) -> None:
    monkeypatch.setattr("shutil.which", lambda cmd: "/usr/bin/" + cmd)
    monkeypatch.delenv("IS_DDEV_PROJECT", raising=False)
    monkeypatch.delenv("DDEV_PROJECT", raising=False)
    runner.register_capture(
        ["ddev", "status", "--json-output"], stdout='{"raw":{"status":"stopped"}}'
    )
    with pytest.raises(SystemExit):
        m.main(runner)
    captured = capsys.readouterr()
    assert "ddev project is not running" in captured.err
