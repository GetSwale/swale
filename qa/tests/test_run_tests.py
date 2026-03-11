"""
tests/qa/test_run_tests.py

Unit tests for qa_run_tests.py.

Covers module root inference and ddev command construction.
Subprocess calls are mocked — no real ddev invocations.

LIBRARY UPGRADE NOTE: When adding pytest, replace TestCase with plain
functions and use tmp_path + monkeypatch fixtures.
"""

import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

from opencode_pipelines.qa.steps import run_tests as m


@pytest.fixture
def runner(tmp_path: Path) -> Any:
    from opencode_pipelines.core.tests.conftest import FakeRunner

    return FakeRunner(tmp_path, tmp_path / "oc-run.sh")


def test_infers_module_root_correctly(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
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


def test_runs_kernel_tests_when_dir_exists(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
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


def test_fails_when_module_root_cannot_be_inferred(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    monkeypatch.setattr(
        sys, "argv", ["run_tests.py", "/some/random/path/Foo.php", str(run_dir)]
    )

    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1


def test_writes_exit_code_file(runner: Any, tmp_path: Path, monkeypatch: Any) -> None:
    module = tmp_path / "web/modules/custom/my_module"
    (module / "tests/src/Unit").mkdir(parents=True)
    run_dir = tmp_path / "run"

    monkeypatch.setattr(
        sys, "argv", ["run_tests.py", str(module / "src/Foo.php"), str(run_dir)]
    )

    with pytest.raises(SystemExit):
        m.main(runner)

    assert (run_dir / "tests.exitcode").exists()
    assert (run_dir / "tests.exitcode").read_text() == "0"


def test_exit_code_file_reflects_failure(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    module = tmp_path / "web/modules/custom/my_module"
    (module / "tests/src/Unit").mkdir(parents=True)
    run_dir = tmp_path / "run"

    runner.register_ddev_exit(
        [
            "exec",
            "vendor/bin/phpunit",
            "-c",
            "web/core/phpunit.xml.dist",
            str(module / "tests/src/Unit"),
        ],
        1,
    )
    monkeypatch.setattr(
        sys, "argv", ["run_tests.py", str(module / "src/Foo.php"), str(run_dir)]
    )

    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1
    assert (run_dir / "tests.exitcode").read_text() == "1"


def test_no_unit_dir_skips_unit_tests(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    module = tmp_path / "web/modules/custom/my_module"
    module.mkdir(parents=True)
    run_dir = tmp_path / "run"

    monkeypatch.setattr(
        sys, "argv", ["run_tests.py", str(module / "src/Foo.php"), str(run_dir)]
    )

    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 0
    # Should not have called ddev exec for phpunit
    log_file = run_dir / "phpunit-unit.log"
    assert not log_file.exists()


def test_usage_error_when_missing_args(runner: Any, monkeypatch: Any) -> None:
    monkeypatch.setattr(sys, "argv", ["run_tests.py"])
    with pytest.raises(SystemExit) as excinfo:
        m.main(runner)
    assert excinfo.value.code == 1


def test_captures_json_from_stdout_unit_test(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    """Test that JSON is captured from PHPUnit stdout for unit tests."""
    module = tmp_path / "web/modules/custom/my_module"
    unit_dir = module / "tests/src/Unit"
    unit_dir.mkdir(parents=True)

    run_dir = tmp_path / "run"
    source = str(module / "src/Foo.php")

    # Mock PHPUnit output with JSON at the end
    phpunit_output = r"""PHPUnit 10.5 by Sebastian Bergmann and contributors.

Test file "Unit/AdderTest.php" executed in 0.01 seconds

.F                                                                  2 / 2 (100%)

Time: 00:00.01, Memory: 8.00 MB

There was 1 failure:

1) Drupal\Tests\qa_pipe_test\Unit\Service\AdderTest::testAdd
Failed asserting that 3 is equal to 4.

FAILURES!
Tests: 2, Assertions: 3, Failures: 1.

{"counts":{"tests":2,"failed":1,"assertions":3},"failed":[{"class_name":"Drupal\\Tests\\qa_pipe_test\\Unit\\Service\\AdderTest","method_name":"testAdd","line_number":42}]}
"""
    runner.register_ddev_exit(
        [
            "exec",
            "vendor/bin/phpunit",
            "-c",
            "/var/www/html/phpunit.xml.dist",
            str(unit_dir),
        ],
        1,
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 1, phpunit_output, ""),
    )

    monkeypatch.setattr(sys, "argv", ["run_tests.py", source, str(run_dir)])

    with pytest.raises(SystemExit):
        m.main(runner)

    # Verify both log and JSON files were created
    assert (run_dir / "phpunit-unit.log").exists()
    assert (run_dir / "phpunit-results.json").exists()

    json_content = json.loads((run_dir / "phpunit-results.json").read_text())
    assert "counts" in json_content or "summary" in json_content


def test_captures_json_from_stdout_kernel_test(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    """Test that JSON is captured from PHPUnit stdout for kernel tests."""
    module = tmp_path / "web/modules/custom/my_module"
    (module / "tests/src/Unit").mkdir(parents=True)
    kernel_dir = module / "tests/src/Kernel"
    kernel_dir.mkdir(parents=True)

    run_dir = tmp_path / "run"
    source = str(module / "src/Foo.php")

    # Mock PHPUnit output with JSON at the end
    phpunit_output = r"""PHPUnit 10.5 by Sebastian Bergmann and contributors.

Test file "Kernel/AdderTest.php" executed in 0.02 seconds

.F                                                                  2 / 2 (100%)

Time: 00:00.02, Memory: 12.00 MB

There was 1 failure:

1) Drupal\Tests\qa_pipe_test\Kernel\Service\AdderTest::testAdd
Failed asserting that 3 is equal to 4.

FAILURES!
Tests: 2, Assertions: 3, Failures: 1.

{"counts":{"tests":2,"failed":1,"assertions":3},"errors":[{"class_name":"Drupal\\Tests\\qa_pipe_test\\Kernel\\Service\\AdderTest","method_name":"testAdd","line_number":42}]}
"""
    cmd = [
        "exec",
        "env",
        "SIMPLETEST_DB=mysql://db:db@db/db",
        "SIMPLETEST_BASE_URL=http://web",
        "vendor/bin/phpunit",
        "-c",
        "/var/www/html/phpunit.xml.dist",
        str(kernel_dir),
    ]
    runner.register_ddev_exit(cmd, 1)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 1, phpunit_output, ""),
    )

    monkeypatch.setattr(sys, "argv", ["run_tests.py", source, str(run_dir)])

    with pytest.raises(SystemExit):
        m.main(runner)

    # Verify both log and JSON files were created
    assert (run_dir / "phpunit-kernel.log").exists()
    assert (run_dir / "phpunit-kernel-results.json").exists()

    json_content = json.loads((run_dir / "phpunit-kernel-results.json").read_text())
    assert "counts" in json_content or "summary" in json_content


def test_fallback_to_config_file_json(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    """Test fallback to config file JSON when stdout parsing fails."""
    module = tmp_path / "web/modules/custom/my_module"
    unit_dir = module / "tests/src/Unit"
    unit_dir.mkdir(parents=True)

    run_dir = tmp_path / "run"
    source = str(module / "src/Foo.php")

    # Create a fake config file JSON (simulating extension output to file)
    # The fallback looks for phpunit-results.json in the unit_dir itself
    config_json_path = unit_dir / "phpunit-results.json"
    config_json = {"counts": {"tests": 1, "failed": 0, "assertions": 2}, "failed": []}
    config_json_path.write_text(json.dumps(config_json), encoding="utf-8")

    # Mock PHPUnit output without JSON (so parsing fails and fallback is used)
    phpunit_output = """PHPUnit 10.5 by Sebastian Bergmann and contributors.

.                                                                   1 / 1 (100%)

Time: 00:00.01, Memory: 8.00 MB

OK (1 test, 2 assertions)
"""
    runner.register_ddev_exit(
        [
            "exec",
            "vendor/bin/phpunit",
            "-c",
            "/var/www/html/phpunit.xml.dist",
            str(unit_dir),
        ],
        0,
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 0, phpunit_output, ""),
    )

    monkeypatch.setattr(sys, "argv", ["run_tests.py", source, str(run_dir)])

    with pytest.raises(SystemExit):
        m.main(runner)

    # Verify JSON was created from config file fallback
    assert (run_dir / "phpunit-results.json").exists()
    json_content = json.loads((run_dir / "phpunit-results.json").read_text())
    assert json_content["counts"]["tests"] == 1


def test_handles_empty_test_results(
    runner: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    """Test handling of empty test results."""
    module = tmp_path / "web/modules/custom/my_module"
    unit_dir = module / "tests/src/Unit"
    unit_dir.mkdir(parents=True)

    run_dir = tmp_path / "run"
    source = str(module / "src/Foo.php")

    # Mock PHPUnit output with no tests
    phpunit_output = """PHPUnit 10.5 by Sebastian Bergmann and contributors.

No tests executed!

{"counts":{"tests":0,"failed":0,"assertions":0},"failed":[]}
"""
    runner.register_ddev_exit(
        [
            "exec",
            "vendor/bin/phpunit",
            "-c",
            "/var/www/html/phpunit.xml.dist",
            str(unit_dir),
        ],
        0,
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 0, phpunit_output, ""),
    )

    monkeypatch.setattr(sys, "argv", ["run_tests.py", source, str(run_dir)])

    with pytest.raises(SystemExit):
        m.main(runner)

    # Verify JSON was created even for empty results
    assert (run_dir / "phpunit-results.json").exists()
    json_content = json.loads((run_dir / "phpunit-results.json").read_text())
    assert json_content["counts"]["tests"] == 0
