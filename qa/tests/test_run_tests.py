"""
tests/qa/test_run_tests.py

Unit tests for qa_run_tests.py.

Covers module root inference and ddev command construction.
Subprocess calls are mocked — no real ddev invocations.

LIBRARY UPGRADE NOTE: When adding pytest, replace TestCase with plain
functions and use tmp_path + monkeypatch fixtures.
"""

import sys
from pathlib import Path
import pytest
from opencode_pipelines.qa.steps import run_tests as m

@pytest.fixture
def runner(tmp_path):
    from opencode_pipelines.core.tests.conftest import FakeRunner
    return FakeRunner(tmp_path, tmp_path / "oc-run.sh")

def test_infers_module_root_correctly(runner, tmp_path, monkeypatch):
    module = tmp_path / "web/modules/custom/my_module"
    unit_dir = module / "tests/src/Unit"
    unit_dir.mkdir(parents=True)

    run_dir = tmp_path / "run"
    source = str(module / "src/Foo.php")

    monkeypatch.setattr(sys, "argv", ["run_tests.py", source, str(run_dir)])

    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 0
    assert (run_dir / "phpunit-unit.log").exists()

def test_runs_kernel_tests_when_dir_exists(runner, tmp_path, monkeypatch):
    module = tmp_path / "web/modules/custom/my_module"
    (module / "tests/src/Unit").mkdir(parents=True)
    (module / "tests/src/Kernel").mkdir(parents=True)

    run_dir = tmp_path / "run"
    source = str(module / "src/Foo.php")

    monkeypatch.setattr(sys, "argv", ["run_tests.py", source, str(run_dir)])

    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 0
    assert (run_dir / "phpunit-unit.log").exists()
    assert (run_dir / "phpunit-kernel.log").exists()

def test_fails_when_module_root_cannot_be_inferred(runner, tmp_path, monkeypatch):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    monkeypatch.setattr(sys, "argv", ["run_tests.py", "/some/random/path/Foo.php", str(run_dir)])

    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1

def test_writes_exit_code_file(runner, tmp_path, monkeypatch):
    module = tmp_path / "web/modules/custom/my_module"
    (module / "tests/src/Unit").mkdir(parents=True)
    run_dir = tmp_path / "run"

    monkeypatch.setattr(sys, "argv", ["run_tests.py", str(module / "src/Foo.php"), str(run_dir)])

    with pytest.raises(SystemExit):
        m.main(runner)

    assert (run_dir / "tests.exitcode").exists()
    assert (run_dir / "tests.exitcode").read_text() == "0"

def test_exit_code_file_reflects_failure(runner, tmp_path, monkeypatch):
    module = tmp_path / "web/modules/custom/my_module"
    (module / "tests/src/Unit").mkdir(parents=True)
    run_dir = tmp_path / "run"

    runner.register_ddev_exit(["exec", "vendor/bin/phpunit", "-c", "web/core/phpunit.xml.dist", str(module / "tests/src/Unit")], 1)
    monkeypatch.setattr(sys, "argv", ["run_tests.py", str(module / "src/Foo.php"), str(run_dir)])

    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1
    assert (run_dir / "tests.exitcode").read_text() == "1"

def test_no_unit_dir_skips_unit_tests(runner, tmp_path, monkeypatch):
    module = tmp_path / "web/modules/custom/my_module"
    module.mkdir(parents=True)
    run_dir = tmp_path / "run"

    monkeypatch.setattr(sys, "argv", ["run_tests.py", str(module / "src/Foo.php"), str(run_dir)])

    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 0
    # Should not have called ddev exec for phpunit
    assert not (run_dir / "phpunit-unit.log").exists()

def test_usage_error_when_missing_args(runner, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_tests.py"])
    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1
