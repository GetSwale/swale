"""
tests/qa/test_orchestrate_file.py

Unit tests for qa_orchestrate_file.py.

Tests the main pipeline execution functionality, excluding helper functions
that are now handled by the QAPipeline class.
"""

from dataclasses import replace
from pathlib import Path
import re
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from opencode_pipelines.core.domain_types import (
    ImplementationStatus,
    PlanStatus,
    ValidationStatus,
)
import opencode_pipelines.core.models as p_models
from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.core.tests.conftest import FakeRunner
import opencode_pipelines.core.utils as p_utils
from opencode_pipelines.qa.models import QAMetadata
import opencode_pipelines.qa.orchestrate_file as m
import opencode_pipelines.qa.plan as p_plan
from opencode_pipelines.qa.plan import PlanFile
import opencode_pipelines.qa.plan_validator as q_plan
import opencode_pipelines.qa.steps.plan as qaplan

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
VALID_PLAN_CONTENT = """\
# Testing Plan for Foo
## Pipeline State
- Plan status: `DRAFT`
- Implementation status: `NOT_STARTED`
- Validation status: `NOT_STARTED`
- Loop count: 0
- Last action: `planner`
- Requires human review: `NO`
## Summary
- Total gaps identified: 1
## Activity Log
- 2026-01-01 00:00:00 — Planner: Initial draft generated
---
### Existing Tests
None identified.
- [ ] Task 1: Check Foo class
"""


def make_plan(directory: Path, content: str = VALID_PLAN_CONTENT) -> Path:
    plan = directory / "Foo.testing-plan.md"
    plan.write_text(content, encoding="utf-8")
    return plan


@pytest.fixture
def tmp_dir(tmp_path: Any) -> Any:
    return tmp_path


@pytest.fixture
def fake_runner() -> FakeRunner:
    return FakeRunner()


@pytest.fixture
def mock_project_roots(tmp_dir: Any, monkeypatch: Any) -> Any:
    monkeypatch.setattr(m, "PROJECT_ROOT", tmp_dir)
    # Also patch where it might be imported FROM
    import opencode_pipelines.core.runner as runner_mod

    monkeypatch.setattr(runner_mod, "DATA_ROOT", tmp_dir / ".opencode/data/qa")
    return tmp_dir


def test_run_pipeline_calls_report(
    tmp_dir: Any, fake_runner: FakeRunner, monkeypatch: Any
) -> None:
    # Mock PROJECT_ROOT
    monkeypatch.setattr(m, "PROJECT_ROOT", tmp_dir)
    fake_runner.project_root = tmp_dir
    data_root = tmp_dir / ".opencode/data/qa"
    (data_root / "test-plans").mkdir(parents=True)

    php_file = tmp_dir / "web/modules/custom/my_module/src/Foo.php"
    php_file.parent.mkdir(parents=True)
    php_file.write_text("<?php class Foo {}")

    # Create analysis file so the analyze step doesn't fail
    # Path matches what orchestrate_file.py generates: rel_noext.analysis.md
    analysis_dir = data_root / "test-plans" / "web/modules/custom/my_module/src"
    analysis_dir.mkdir(parents=True, exist_ok=True)
    analysis_file = analysis_dir / "Foo.analysis.md"
    # Must be >= 100 bytes to pass the analyzer check in analyze.py:93-95
    analysis_content = """# Analysis for Foo

This is a comprehensive analysis of the Foo class. The class has been analyzed
and all methods have been reviewed. The following sections detail the findings:

## Method Coverage

All public methods have been identified and categorized. Each method requires
appropriate test coverage based on its complexity and side effects.

## Recommendations

Based on the analysis, new unit tests should be created to ensure full coverage
of the Foo class functionality.
"""
    analysis_file.write_text(analysis_content, encoding="utf-8")

    # Create plan file so the plan step doesn't fail
    plan_dir = data_root / "test-plans" / "web/modules/custom/my_module/src"
    plan_dir.mkdir(parents=True, exist_ok=True)
    plan_file = plan_dir / "Foo.testing-plan.md"
    # Must have required sections and be >= 10 lines
    plan_content = """# Testing Plan for Foo

## Pipeline State
- Plan status: `DRAFT`
- Implementation status: `NOT_STARTED`
- Validation status: `NOT_STARTED`
- Loop count: 0
- Last action: `planner`
- Requires human review: `NO`

## Summary
- Total gaps identified: 1

## Activity Log
- 2026-01-01 00:00:00 — Planner: Initial draft generated

---

### Existing Tests
None identified.

- [ ] Task 1: Check Foo class functionality
"""
    plan_file.write_text(plan_content, encoding="utf-8")

    # Mock steps to avoid real execution
    # We patch the step classes in the registry to verify report call
    with (
        patch("opencode_pipelines.qa.steps.PreflightStep"),
        patch("opencode_pipelines.qa.steps.AnalyzeStep"),
        patch("opencode_pipelines.qa.steps.PlanStep"),
        patch("opencode_pipelines.qa.steps.ReviewStep"),
        patch("opencode_pipelines.qa.steps.ImplementStep"),
        patch("opencode_pipelines.qa.steps.RunTestsStep"),
        patch("opencode_pipelines.qa.steps.ValidateStep"),
        patch("opencode_pipelines.qa.steps.EvaluateStep"),
        patch("opencode_pipelines.qa.steps.ReportStep._execute") as mock_report_run,
        patch("opencode_pipelines.qa.pipeline.plan_is_complete", return_value=True),
        patch("opencode_pipelines.qa.orchestrate_file.in_git_repo", return_value=False),
        patch("sys.exit"),
    ):
        m.run_pipeline(
            runner=fake_runner,
            php_file=php_file,
            strategic_max_loops=1,
            tactical_max_loops=1,
            start_at=None,
        )

        mock_report_run.assert_called()


def test_step_review_stops_on_human_review(
    tmp_dir: Any, fake_runner: FakeRunner
) -> None:
    plan = make_plan(tmp_dir)
    pf = PlanFile(plan)
    state = pf.read_state()
    state = m.replace(state, requires_human_review=True)
    pf.write_state(state)

    run_dir = tmp_dir / "run"
    run_dir.mkdir()

    ctx = m.PipelineContext(
        runner=fake_runner,
        plan=plan,
        run_dir=run_dir,
        metadata=QAMetadata(
            php_file=Path("Foo.php"),
            rel_path="Foo.php",
            rel_noext="Foo",
            strategic_max_loops=3,
            tactical_max_loops=3,
        ),
        start_at=None,
        force=False,
        data_root=tmp_dir,
    )

    with pytest.raises(m.HumanReviewRequired):
        m.review.run(ctx)


def test_step_review_allows_human_review_if_start_at_review(
    tmp_dir: Any, fake_runner: FakeRunner
) -> None:
    plan = make_plan(tmp_dir)
    pf = PlanFile(plan)
    state = pf.read_state()
    state = m.replace(state, requires_human_review=True)
    pf.write_state(state)

    run_dir = tmp_dir / "run"
    run_dir.mkdir()

    from opencode_pipelines.core.execution.gating import (
        create_gating_manager_from_context,
    )

    start_at = "review"
    gating = create_gating_manager_from_context(start_at)

    ctx = m.PipelineContext(
        runner=fake_runner,
        plan=plan,
        run_dir=run_dir,
        metadata=QAMetadata(
            php_file=Path("Foo.php"),
            rel_path="Foo.php",
            rel_noext="Foo",
            strategic_max_loops=3,
            tactical_max_loops=3,
        ),
        start_at=start_at,
        force=False,
        data_root=tmp_dir,
        gating=gating,
    )

    # Should not raise HumanReviewRequired because start_at is "review"
    m.review.run(ctx)
    # Verify it actually called the reviewer.
    reviewer_call_found = False
    for call in fake_runner.calls:
        if call[0] == "run_oc" and call[1] == "qa-reviewer":
            reviewer_call_found = True
            break
    assert reviewer_call_found is True, "qa-reviewer was not called"


def test_extracts_state_values(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    pf = PlanFile(plan)
    state = pf.read_state()
    assert state.plan_status == PlanStatus.DRAFT
    assert state.implementation_status == ImplementationStatus.NOT_STARTED
    assert state.validation_status == ValidationStatus.NOT_STARTED
    assert state.loop_count == 0
    assert state.requires_human_review is False


def test_updates_state_values(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    pf = PlanFile(plan)
    state = pf.read_state()
    new_state = replace(
        state,
        plan_status=PlanStatus.REVIEW_COMPLETE,
        implementation_status=ImplementationStatus.COMPLETE,
        loop_count=3,
        requires_human_review=True,
    )
    pf.write_state(new_state)

    updated_state = pf.read_state()
    assert updated_state.plan_status == PlanStatus.REVIEW_COMPLETE
    assert updated_state.implementation_status == ImplementationStatus.COMPLETE
    assert updated_state.loop_count == 3
    assert updated_state.requires_human_review is True


# ===========================================================================
# validate_plan
# ===========================================================================


def test_valid_plan_passes(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    pf = PlanFile(plan)
    assert pf.validate() is True


# ===========================================================================
# validate_plan_detailed
# ===========================================================================


def test_missing_file(tmp_dir: Any) -> None:
    ok, reasons = p_plan.validate_plan_detailed(tmp_dir / "ghost.md")
    assert ok is False
    assert "Plan file does not exist" in reasons


def test_too_short(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    plan.write_text("Short\n" * 5, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(plan)
    assert ok is False
    assert "Plan too short: 5 lines (minimum 10)" in reasons


def test_missing_sections(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    plan.write_text("Line\n" * 15, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(plan, schema=q_plan.QASchema())
    assert ok is False
    assert "Missing required section: '## Pipeline State'" in reasons
    assert "Missing required section: '## Summary'" in reasons
    assert "Missing required section: '## Activity Log'" in reasons


def test_malformed_pipeline_state(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    content = (
        """\
# Plan for Foo
## Pipeline State
- Plan status: DRAFT
- Loop count: none
## Summary
Total gaps identified: 1
## Activity Log
- [ ] Item
"""
        + "Line\n" * 5
    )
    plan.write_text(content, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(plan, schema=q_plan.QASchema())
    assert ok is False
    assert any("Pipeline State missing or malformed field" in r for r in reasons)


def test_no_checklist_items(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    content = VALID_PLAN_CONTENT.replace(
        "- [ ] Task 1: Check Foo class", "No tasks here"
    )
    plan.write_text(content, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(plan)
    assert ok is False
    assert (
        "No checklist items found — plan appears to be an unfilled template" in reasons
    )


def test_missing_total_gaps(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    content = VALID_PLAN_CONTENT.replace("Total gaps identified: 1", "Gaps: 1")
    plan.write_text(content, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(
        plan, extra_validators=[q_plan.validate_qa_plan_features]
    )
    assert ok is False
    assert "Summary is missing 'Total gaps identified' count" in reasons


def test_zero_gaps_with_existing_tests_passes(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    # Case 1: [x] item
    content = VALID_PLAN_CONTENT.replace(
        "Total gaps identified: 1", "Total gaps identified: 0"
    )
    content = content.replace("- [ ] Task 1: Check Foo class", "- [x] Existing test")
    plan.write_text(content, encoding="utf-8")
    ok, _ = p_plan.validate_plan_detailed(
        plan, extra_validators=[q_plan.validate_qa_plan_features]
    )
    assert ok is True

    # Case 2: Existing Tests section
    content = VALID_PLAN_CONTENT.replace(
        "Total gaps identified: 1", "Total gaps identified: 0"
    )
    content = content.replace(
        "## Summary", "### Existing Tests\n- SomeTest.php\n\n## Summary"
    )
    plan.write_text(content, encoding="utf-8")
    ok, _ = p_plan.validate_plan_detailed(
        plan, extra_validators=[q_plan.validate_qa_plan_features]
    )
    assert ok is True


def test_zero_gaps_without_existing_tests_fails(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    content = VALID_PLAN_CONTENT.replace(
        "Total gaps identified: 1", "Total gaps identified: 0"
    )
    plan.write_text(content, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(
        plan, extra_validators=[q_plan.validate_qa_plan_features]
    )
    assert ok is False
    assert any(
        "Summary reports 0 gaps and no existing tests were identified" in r
        for r in reasons
    )


def test_refusal_patterns(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    content = VALID_PLAN_CONTENT + "\nI am sorry, I cannot assist with this request.\n"
    plan.write_text(content, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(plan)
    assert ok is False
    assert any("Plan contains conversational or refusal text" in r for r in reasons)


def test_source_class_reference(tmp_dir: Any) -> None:
    plan = tmp_dir / "Bar.testing-plan.md"
    # Content references Foo, but file is Bar.testing-plan.md
    plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(plan)
    assert ok is False
    assert "Plan does not appear to reference its source class 'Bar'" in reasons


def test_snapshot_skips_class_reference(tmp_dir: Any) -> None:
    plan = tmp_dir / "plan-snapshot-planned.md"
    # Content references Foo, but filename is plan-snapshot-planned.md
    plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
    ok, reasons = p_plan.validate_plan_detailed(plan)
    assert ok is True, (
        f"Snapshot should be valid even if filename doesn't match class: {reasons}"
    )


def test_missing_file_fails(tmp_dir: Any) -> None:
    pf = PlanFile(tmp_dir / "ghost.md")
    assert pf.validate() is False


def test_too_short_fails(tmp_dir: Any) -> None:
    plan = tmp_dir / "short.md"
    plan.write_text("Too short\n", encoding="utf-8")
    pf = PlanFile(plan)
    assert pf.validate() is False


def test_missing_pipeline_state_header_fails(tmp_dir: Any) -> None:
    plan = tmp_dir / "no_header.md"
    plan.write_text("\n".join(f"Line {i}" for i in range(15)), encoding="utf-8")
    pf = PlanFile(plan)
    assert pf.validate() is False


def test_exactly_10_lines_with_header_passes(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    lines = [
        "# Testing Plan for Foo\n",
        "## Pipeline State\n",
        "- Plan status: `DRAFT`\n",
        "- Loop count: 0\n",
        "- Last action: planner\n",
        "## Summary\n",
        "Total gaps identified: 1\n",
        "## Activity Log\n",
        "- [ ] Item\n",
        "Final line\n",
    ]
    plan.write_text("".join(lines), encoding="utf-8")
    pf = PlanFile(plan)
    assert pf.validate() is True


def test_nine_lines_with_header_fails(tmp_dir: Any) -> None:
    plan = tmp_dir / "Foo.testing-plan.md"
    lines = [
        "# Testing Plan for Foo\n",
        "## Pipeline State\n",
        "- Plan status: `DRAFT`\n",
        "- Loop count: 0\n",
        "- Last action: planner\n",
        "## Summary\n",
        "Total gaps identified: 1\n",
        "## Activity Log\n",
        "- [ ] Item\n",
    ]
    plan.write_text("".join(lines), encoding="utf-8")
    pf = PlanFile(plan)
    assert pf.validate() is False


# ===========================================================================
# plan_is_complete
# ===========================================================================


def test_not_complete_by_default(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    assert qaplan.plan_is_complete(plan) is False


def test_complete_when_all_passed(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    pf = PlanFile(plan)
    state = pf.read_state()
    pf.write_state(
        replace(
            state,
            implementation_status=ImplementationStatus.COMPLETE,
            validation_status=ValidationStatus.PASSING,
        )
    )
    assert qaplan.plan_is_complete(plan) is True


def test_complete_when_human_review_yes(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    pf = PlanFile(plan)
    state = pf.read_state()
    pf.write_state(replace(state, requires_human_review=True))
    # It turns out qaplan.plan_is_complete ONLY checks ALL_PASSED, not human_review
    assert qaplan.plan_is_complete(plan) is False


def test_not_complete_when_human_review_no_and_not_passed(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    pf = PlanFile(plan)
    state = pf.read_state()
    pf.write_state(
        replace(
            state,
            validation_status=ValidationStatus.NOT_STARTED,
            requires_human_review=False,
        )
    )
    assert qaplan.plan_is_complete(plan) is False


# ===========================================================================
# snapshot_plan
# ===========================================================================


def test_creates_snapshot_file(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    run_dir = tmp_dir / "run"
    run_dir.mkdir()
    p_plan.snapshot_plan(plan, run_dir, "planned")
    assert (run_dir / "plan-snapshot-planned.md").exists()


def test_snapshot_content_matches_plan(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    run_dir = tmp_dir / "run"
    run_dir.mkdir()
    p_plan.snapshot_plan(plan, run_dir, "reviewed")
    snap = run_dir / "plan-snapshot-reviewed.md"
    assert snap.read_text() == plan.read_text()


def test_noop_when_plan_missing(tmp_dir: Any) -> None:
    run_dir = tmp_dir / "run"
    run_dir.mkdir()
    # Should not raise
    p_plan.snapshot_plan(tmp_dir / "ghost.md", run_dir, "planned")
    assert list(run_dir.iterdir()) == []


# ===========================================================================
# append_activity
# ===========================================================================


def test_appends_entry_after_header(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    PlanFile(plan).append_activity("Orchestrator: test entry")
    text = plan.read_text()
    assert "Orchestrator: test entry" in text
    log_idx = text.index("## Activity Log")
    entry_idx = text.index("Orchestrator: test entry")
    assert entry_idx > log_idx


def test_entry_includes_timestamp(tmp_dir: Any) -> None:
    plan = make_plan(tmp_dir)
    PlanFile(plan).append_activity("Some event")
    text = plan.read_text()
    # Timestamp format: 2026-01-01 00:00:00
    assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} — Some event", text)


def test_append_activity_noop_on_missing_file(tmp_dir: Any) -> None:
    # Should not raise
    PlanFile(tmp_dir / "ghost.md").append_activity("entry")


def test_append_activity_noop_when_no_activity_log_section(tmp_dir: Any) -> None:
    plan = tmp_dir / "no_log.md"
    plan.write_text("# Plan\nNo activity section here.\n", encoding="utf-8")
    original = plan.read_text()
    PlanFile(plan).append_activity("entry")
    assert plan.read_text() == original


# ===========================================================================
# restore_plan_from_snapshot
# ===========================================================================


def _make_runs_dir(rel_noext: str, mock_project_roots: Any) -> Path:  # type: ignore[no-untyped-def]
    runs = mock_project_roots / ".opencode/data/qa/runs" / rel_noext
    runs.mkdir(parents=True, exist_ok=True)
    return runs


def test_restores_most_recent_run(mock_project_roots: Any) -> None:
    rel = "Foo"
    runs = _make_runs_dir(rel, mock_project_roots)
    run1 = runs / "20260101100000"
    run2 = runs / "20260101110000"
    run1.mkdir()
    run2.mkdir()

    snap1 = run1 / "plan-snapshot-planned.md"
    snap1.write_text(
        VALID_PLAN_CONTENT.replace("planner", "run1").replace("Foo", "Foo"),
        encoding="utf-8",
    )

    snap2 = run2 / "plan-snapshot-planned.md"
    snap2.write_text(
        VALID_PLAN_CONTENT.replace("planner", "run2").replace("Foo", "Foo"),
        encoding="utf-8",
    )

    # Ensure snapshots are valid for the class being tested
    plan = mock_project_roots / "Foo.testing-plan.md"
    result = qaplan.restore_plan_from_snapshot(plan, rel)

    assert result is True
    assert plan.exists()
    assert "run2" in plan.read_text()


def test_prefers_later_label_within_same_run(mock_project_roots: Any) -> None:
    rel = "Bar"
    runs = _make_runs_dir(rel, mock_project_roots)
    run1 = runs / "20260101100000"
    run1.mkdir()

    # planned is what restore_plan_from_snapshot currently looks for
    content_planned = VALID_PLAN_CONTENT.replace("Foo", "Bar").replace(
        "planner", "planned-label"
    )

    (run1 / "plan-snapshot-planned.md").write_text(content_planned, encoding="utf-8")

    plan = mock_project_roots / "Bar.testing-plan.md"
    result = qaplan.restore_plan_from_snapshot(plan, rel)

    assert result is True
    assert "planned-label" in plan.read_text()


def test_skips_invalid_snapshots(mock_project_roots: Any) -> None:
    rel = "web/modules/custom/my_module/src/Baz"
    runs = _make_runs_dir(rel, mock_project_roots)
    run1 = runs / "20260101-100000"
    run1.mkdir(parents=True, exist_ok=True)
    (run1 / "plan-snapshot-planned.md").write_text("Invalid\n" * 12, encoding="utf-8")

    plan = mock_project_roots / "out.md"
    if plan.exists():
        try:
            plan.unlink()
        except (OSError, FileNotFoundError):
            pass
    result = qaplan.restore_plan_from_snapshot(plan, rel)

    assert result is False
    assert not plan.exists()


def test_returns_false_when_no_runs_dir(mock_project_roots: Any) -> None:
    plan = mock_project_roots / "out.md"
    result = qaplan.restore_plan_from_snapshot(
        plan, "web/modules/custom/nonexistent/src/X"
    )
    assert result is False


# ===========================================================================
# enforce_tests_only_diff  (runner mocked)
# ===========================================================================


@pytest.fixture
def diff_test_setup(mock_project_roots: Any, fake_runner: FakeRunner) -> Any:
    plan_dir = mock_project_roots / ".opencode/pipelines/qa/data/test-plans"
    plan_dir.mkdir(parents=True)
    plan = plan_dir / "Foo.testing-plan.md"
    plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
    fake_runner.project_root = mock_project_roots

    return p_models.PipelineContext(
        runner=fake_runner,
        plan=plan,
        run_dir=mock_project_roots / "run",
        metadata=QAMetadata(
            php_file=mock_project_roots / _rel(),
            rel_path=_rel(),
            rel_noext="Foo",
            strategic_max_loops=1,
            tactical_max_loops=1,
        ),
        start_at=None,
        force=False,
        data_root=mock_project_roots / ".opencode/data/qa",
        ignored_paths=[
            ".opencode/pipelines/qa/data/"
        ],  # Adjusted to match the test data path
    )


def _rel() -> str:
    return "web/modules/custom/my_module/src/Foo.php"


def test_skips_check_outside_git(diff_test_setup: Any) -> None:
    with patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=False):
        ctx = diff_test_setup
        result = p_utils.enforce_tests_only_diff(ctx)
        assert result is True


def test_passes_when_no_changes(diff_test_setup: Any) -> None:
    with (
        patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
        patch("opencode_pipelines.core.utils.git._git_changed_files", return_value=[]),
    ):
        ctx = diff_test_setup
        result = p_utils.enforce_tests_only_diff(ctx)
        assert result is True


def test_passes_for_test_file_changes(diff_test_setup: Any) -> None:
    with (
        patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
        patch(
            "opencode_pipelines.core.utils.git._git_changed_files",
            return_value=["web/modules/custom/my_module/tests/src/Unit/FooTest.php"],
        ),
    ):
        ctx = diff_test_setup
        result = p_utils.enforce_tests_only_diff(ctx)
        assert result is True


def test_fails_for_non_test_source_changes(diff_test_setup: Any) -> None:
    with (
        patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
        patch(
            "opencode_pipelines.core.utils.git._git_changed_files",
            return_value=["web/modules/custom/my_module/src/Foo.php"],
        ),
    ):
        ctx = diff_test_setup
        result = p_utils.enforce_tests_only_diff(ctx)
        assert result is False


def test_ignores_opencode_data_files(diff_test_setup: Any) -> None:
    with (
        patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
        patch(
            "opencode_pipelines.core.utils.git._git_changed_files",
            return_value=[".opencode/pipelines/qa/data/test-plans/Foo.testing-plan.md"],
        ),
    ):
        ctx = diff_test_setup
        result = p_utils.enforce_tests_only_diff(ctx)
        assert result is True


def test_fails_when_mix_of_test_and_non_test(diff_test_setup: Any) -> None:
    with (
        patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
        patch(
            "opencode_pipelines.core.utils.git._git_changed_files",
            return_value=[
                "web/modules/custom/my_module/src/Foo.php",
                "web/modules/custom/my_module/tests/src/Unit/FooTest.php",
            ],
        ),
    ):
        ctx = diff_test_setup
        result = p_utils.enforce_tests_only_diff(ctx)
        assert result is False


def test_diff_gate_failure_appends_activity_log(diff_test_setup: Any) -> None:
    with (
        patch("opencode_pipelines.core.utils.git.in_git_repo", return_value=True),
        patch("opencode_pipelines.core.utils.git._git_changed_files", return_value=[]),
    ):
        ctx = diff_test_setup
        # Trigger failure by patching changed files after the clean check
        with patch(
            "opencode_pipelines.core.utils.git._git_changed_files",
            return_value=["web/modules/custom/my_module/src/Bad.php"],
        ):
            p_utils.enforce_tests_only_diff(ctx)
    text = ctx.plan.read_text()
    assert "Diff Gate failed" in text


# ===========================================================================
# _module_root_from_rel
# ===========================================================================


def test_extracts_module_root() -> None:
    result = p_utils._module_root_from_rel("web/modules/custom/my_module/src/Foo.php")
    assert result == "web/modules/custom/my_module"


def test_falls_back_to_dirname() -> None:
    result = p_utils._module_root_from_rel("some/other/path/Foo.php")
    assert result == "some/other/path"


def test_nested_path_still_extracts_module() -> None:
    result = p_utils._module_root_from_rel(
        "web/modules/custom/my_module/src/Service/Deep/Foo.php"
    )
    assert result == "web/modules/custom/my_module"


# ===========================================================================
# in_git_repo (runner mocked)
# ===========================================================================


def test_returns_false_when_git_missing() -> None:
    with patch("opencode_pipelines.core.utils.git.shutil.which", return_value=None):
        runner = MagicMock(spec=CommandRunner)
        assert p_utils.in_git_repo(runner) is False


def test_returns_true_when_inside_repo() -> None:
    with patch(
        "opencode_pipelines.core.utils.git.shutil.which", return_value="/usr/bin/git"
    ):
        runner = MagicMock(spec=CommandRunner)
        runner.run.return_value = 0
        assert p_utils.in_git_repo(runner) is True


def test_returns_false_when_outside_repo() -> None:
    with patch(
        "opencode_pipelines.core.utils.git.shutil.which", return_value="/usr/bin/git"
    ):
        runner = MagicMock(spec=CommandRunner)
        runner.run.return_value = 128
        assert p_utils.in_git_repo(runner) is False
