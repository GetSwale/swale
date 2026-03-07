from pathlib import Path
from unittest.mock import patch

import pytest

from opencode_pipelines.core.exceptions import PipelineStop
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.tests.conftest import FakeRunner
from opencode_pipelines.qa.models import QAMetadata
from opencode_pipelines.qa.steps.validate import run


@pytest.fixture
def tmp_dir(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture
def fake_runner() -> FakeRunner:
    return FakeRunner()


VALID_PLAN_CONTENT = """# Testing Plan — Foo
_File: Foo.php_
_Framework: PHPUnit_

## Pipeline State
- Plan status: `DRAFT`
- Implementation status: `IN_PROGRESS`
- Validation status: `NOT_STARTED`
- Loop count: 0
- Last action: orchestrator-script — 2026-02-24 18:00:00
- Requires human review: `NO`

## Unit Test Gaps
- [ ] Gap 1

## Activity Log
- 2026-02-24 — Planner: Initial draft generated

## Summary
- Total gaps identified: 1
"""


def test_run_prompt_construction(tmp_dir: Path, fake_runner: FakeRunner) -> None:
    plan = tmp_dir / "Test.testing-plan.md"
    plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
    run_dir = tmp_dir / "run"
    run_dir.mkdir()

    metadata = QAMetadata(
        php_file=Path("Test.php"),
        rel_path="Test.php",
        rel_noext="Test",
        test_exit_code=0,
    )

    ctx = PipelineContext[QAMetadata](
        runner=fake_runner,
        plan=plan,
        run_dir=run_dir,
        metadata=metadata,
        start_at=None,
        force=False,
    )

    with (
        patch(
            "opencode_pipelines.core.plan.validation.validate_plan_detailed",
            return_value=(True, []),
        ),
        patch("opencode_pipelines.core.plan.validation.snapshot_plan"),
    ):
        with patch("os.environ.copy", return_value={}):
            run(ctx)

    # Check if run_captured was called with the correct prompt
    # The prompt should contain test exit code: 0 and the run_dir
    calls = [c for c in fake_runner.calls if c[0] == "run_captured"]
    assert len(calls) == 1
    cmd = calls[0][1]
    assert "qa-validator" in cmd
    prompt = cmd[-1]
    # test_exit_code is now stored in metadata, not directly on context
    assert "test exit code: 0" in prompt or "exit code: 0" in prompt.lower()
    assert str(run_dir) in prompt


def test_run_fallback_exit_code(tmp_dir: Path, fake_runner: FakeRunner) -> None:
    plan = tmp_dir / "Test.testing-plan.md"
    plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
    run_dir = tmp_dir / "run"
    run_dir.mkdir()
    (run_dir / "tests.exitcode").write_text("42")

    ctx: PipelineContext[QAMetadata] = PipelineContext(
        runner=fake_runner,
        plan=plan,
        run_dir=run_dir,
        metadata=QAMetadata(
            php_file=Path("Test.php"),
            rel_path="Test.php",
            rel_noext="Test",
            test_exit_code=None,  # Trigger fallback
        ),
        start_at=None,
        force=False,
        data_root=tmp_dir,
    )

    with (
        patch(
            "opencode_pipelines.core.plan.validation.validate_plan_detailed",
            return_value=(True, []),
        ),
        patch("opencode_pipelines.core.plan.validation.snapshot_plan"),
    ):
        with patch("os.environ.copy", return_value={}):
            run(ctx)

    calls = [c for c in fake_runner.calls if c[0] == "run_captured"]
    prompt = calls[0][1][-1]
    assert "test exit code: 42" in prompt


def test_run_agent_failure(tmp_dir: Path, fake_runner: FakeRunner) -> None:
    plan = tmp_dir / "Test.testing-plan.md"
    plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
    run_dir = tmp_dir / "run"
    run_dir.mkdir()

    ctx: PipelineContext[QAMetadata] = PipelineContext(
        runner=fake_runner,
        plan=plan,
        run_dir=run_dir,
        metadata=QAMetadata(
            php_file=Path("Test.php"),
            rel_path="Test.php",
            rel_noext="Test",
            test_exit_code=0,
        ),
        start_at=None,
        force=False,
        data_root=tmp_dir,
    )

    # Mock failure of the agent
    fake_runner.return_codes["bash"] = 1

    with pytest.raises(PipelineStop, match="Validator failed with exit code 1"):
        run(ctx)


def test_run_plan_corruption(tmp_dir: Path, fake_runner: FakeRunner) -> None:
    plan = tmp_dir / "Test.testing-plan.md"
    plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
    run_dir = tmp_dir / "run"
    run_dir.mkdir()

    ctx: PipelineContext[QAMetadata] = PipelineContext(
        runner=fake_runner,
        plan=plan,
        run_dir=run_dir,
        metadata=QAMetadata(
            php_file=Path("Test.php"),
            rel_path="Test.php",
            rel_noext="Test",
            test_exit_code=0,
        ),
        start_at=None,
        force=False,
        data_root=tmp_dir,
    )

    # Mock corruption
    with (
        patch(
            "opencode_pipelines.qa.steps.validate.validate_plan_detailed",
            return_value=(False, ["Corrupted"]),
        ),
        pytest.raises(PipelineStop, match="Validator corrupted the plan file"),
    ):
        run(ctx)
