import pytest
from typing import Any
from pathlib import Path
from opencode_pipelines.qa.steps import report
from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.qa.models import QAMetadata

def test_parse_gaps() -> None:
    plan_text = """
### Unit Test Gaps
- [x] test one
- [f] test two — some failure
- [ ] test three
- [s] test four
### Kernel Test Gaps
- [x] test five
"""
    gaps = report._parse_gaps(plan_text)
    assert len(gaps) == 5
    assert gaps[0].description == "test one"
    assert gaps[0].state == "x"
    assert gaps[0].section == "Unit Test Gaps"

    assert gaps[1].description == "test two"
    assert gaps[1].state == "f"
    assert gaps[1].failure_note == "some failure"

    assert gaps[4].description == "test five"
    assert gaps[4].state == "x"
    assert gaps[4].section == "Kernel Test Gaps"

def test_parse_loop_count() -> None:
    plan_text = "Loop count: 5"
    assert report._parse_loop_count(plan_text) == 5
    assert report._parse_loop_count("no count") == 0

@pytest.fixture
def fake_runner(tmp_path: Path) -> Any:
    """Create a mock runner for testing."""
    class FakeRunner:
        project_root = str(tmp_path)
    
    return FakeRunner()

def test_report_run(tmp_path: Path, fake_runner: Any) -> None:
    plan_path = tmp_path / "Test.testing-plan.md"
    content = (
        "_File: web/modules/custom/qa_pipe_test/src/Service/Adder.php_\n"
        "Loop count: 2\n"
        "## Pipeline State\n"
        "Plan status: `REVIEW_COMPLETE`\n"
        "## Summary\n"
        "Total gaps identified: 1\n"
        "### Unit Test Gaps\n"
        "- [x] test add()\n"
        "## Activity Log\n"
        "- 2024-01-01 — started\n"
        "---\n"
    )
    plan_path.write_text(content, encoding="utf-8")
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    metadata = QAMetadata(
        php_file=Path("web/modules/custom/qa_pipe_test/src/Service/Adder.php"),
        rel_path="web/modules/custom/qa_pipe_test/src/Service/Adder.php",
        rel_noext="Adder",
    )

    ctx: PipelineContext[QAMetadata] = PipelineContext.with_gating(
        runner=fake_runner,
        plan=plan_path,
        run_dir=run_dir,
        metadata=metadata,
    )

    report_path = report.run(ctx, "complete")

    assert report_path.exists()
    content = report_path.read_text()
    assert "# QA Report — Adder" in content
    assert "## Summary" in content
    assert "Outcome:** ✅ Complete" in content
    assert "test add()" in content
    assert "## Activity Log" in content
