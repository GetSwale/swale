from pathlib import Path
import tempfile
import shutil
import pytest
from opencode_pipelines.core.plan import (
    PipelineState, PlanFile, Status, ReviewStatus,
    PipelineContext, SimpleStep, StepSequence, run_steps, replace
)

VALID_PLAN_CONTENT = """# Testing Plan
## Pipeline State
- Plan status: `DRAFT`
- Implementation status: `NOT_STARTED`
- Validation status: `NOT_STARTED`
- Loop count: 0
- Last action: planner
- Requires human review: `NO`
## Summary
- Total gaps identified: 1
## Activity Log
- 2026-01-01 00:00:00 — Planner: Initial draft generated
---
"""

@pytest.fixture
def tmp_dir():
    tmp = Path(tempfile.mkdtemp())
    yield tmp
    shutil.rmtree(tmp)

@pytest.fixture
def plan_file(tmp_dir):
    path = tmp_dir / "test.testing-plan.md"
    path.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
    return PlanFile(path)

def test_pipeline_state_defaults():
    state = PipelineState()
    assert state.plan_status == ReviewStatus.DRAFT
    assert state.implementation_status == Status.NOT_STARTED
    assert state.validation_status == Status.NOT_STARTED
    assert state.loop_count == 0
    assert state.last_action == ''
    assert state.requires_human_review is False

def test_read_state(plan_file):
    state = plan_file.read_state()
    assert state.plan_status == ReviewStatus.DRAFT
    assert state.implementation_status == Status.NOT_STARTED
    assert state.validation_status == Status.NOT_STARTED
    assert state.loop_count == 0
    assert state.last_action == 'planner'
    assert state.requires_human_review is False

def test_write_state(plan_file):
    state = plan_file.read_state()
    state = replace(
        state,
        plan_status=ReviewStatus.REVIEW_COMPLETE,
        loop_count=5,
        requires_human_review=True
    )

    plan_file.write_state(state)

    new_state = plan_file.read_state()
    assert new_state.plan_status == ReviewStatus.REVIEW_COMPLETE
    assert new_state.loop_count == 5
    assert new_state.requires_human_review is True

    # Check physical content
    content = plan_file.path.read_text()
    assert "- Plan status: `REVIEW_COMPLETE`" in content
    assert "- Loop count: 5" in content
    assert "- Requires human review: `YES`" in content

def test_pipeline_context_composition(tmp_dir):
    ctx = PipelineContext(
        runner=None,
        php_file=tmp_dir / "Foo.php",
        rel_path="Foo.php",
        rel_noext="Foo",
        plan=tmp_dir / "Foo.plan.md",
        run_dir=tmp_dir / "run",
        max_strategic_loops=3,
        max_tactical_retries=3,
        start_at=None,
        force=False
    )

    def step_fn(c: PipelineContext) -> PipelineContext:
        return replace(c, total_loops=c.total_loops + 1)

    step = SimpleStep(id=1, name="Test", slug="test", fn=step_fn)

    # Test should_run
    assert step.should_run(ctx) is True

    ctx_skip = replace(ctx, start_at=2)
    assert step.should_run(ctx_skip) is False

    # Test run_steps
    new_ctx = run_steps(ctx, [step, step])
    assert new_ctx.total_loops == 2

def test_step_sequence(tmp_dir):
    ctx = PipelineContext(
        runner=None,
        php_file=tmp_dir / "Foo.php",
        rel_path="Foo.php",
        rel_noext="Foo",
        plan=tmp_dir / "Foo.plan.md",
        run_dir=tmp_dir / "run",
        max_strategic_loops=3,
        max_tactical_retries=3,
        start_at=None,
        force=False
    )

    def step1(c): return replace(c, total_loops=c.total_loops + 1)
    def step2(c): return replace(c, total_loops=c.total_loops + 10)

    # Test basic sequence
    seq = (StepSequence()
           .add("s1", "Step 1", step1)
           .add("s2", "Step 2", step2))

    new_ctx = seq.run(ctx)
    assert new_ctx.total_loops == 11

    # Test semantic gating (start at s2)
    seq2 = StepSequence(start_at="s2")
    seq2.add("s1", "Step 1", step1).add("s2", "Step 2", step2)
    new_ctx2 = seq2.run(ctx)
    assert new_ctx2.total_loops == 10

    # Test numeric gating
    seq3 = StepSequence(start_at=1)
    seq3.add("s1", "Step 1", step1).add("s2", "Step 2", step2)
    new_ctx3 = seq3.run(ctx)
    assert new_ctx3.total_loops == 10

def test_append_activity(plan_file):
    plan_file.append_activity("Test message")
    content = plan_file.path.read_text()
    assert "Test message" in content
    assert "## Activity Log" in content
    # Should be after the header
    lines = content.splitlines()
    header_idx = -1
    msg_idx = -1
    for i, line in enumerate(lines):
        if "## Activity Log" in line:
            header_idx = i
        if "Test message" in line:
            msg_idx = i
    assert msg_idx > header_idx

def test_read_activity(plan_file):
    log = plan_file.read_activity()
    assert "Planner: Initial draft generated" in log
    assert "---" not in log

def test_read_activity_empty():
    pf = PlanFile(Path("/nonexistent"))
    assert pf.read_activity() == ""

def test_validate(plan_file):
    assert plan_file.validate() is True

    plan_file.path.write_text("Short")
    assert plan_file.validate() is False

    plan_file.path.write_text("Line\n" * 15)
    assert plan_file.validate() is False # Missing header
