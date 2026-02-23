"""
tests/qa/test_orchestrate_file.py

Unit tests for qa_orchestrate_file.py.

Covers all pure functions and subprocess-dependent helpers via mocking.
No real filesystem I/O beyond tempfile, no real subprocess calls.

LIBRARY UPGRADE NOTE: When adding pytest, replace unittest.TestCase with
plain functions and use pytest fixtures instead of setUp/tearDown.
"""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, call, patch

# ---------------------------------------------------------------------------
# Path setup — import the module under test directly from its current location
# ---------------------------------------------------------------------------
import opencode_pipelines.qa.orchestrate_file as m
from opencode_pipelines.core.runner import CommandRunner
from opencode_pipelines.core.tests.conftest import FakeRunner
from opencode_pipelines.core.plan import PipelineState, PlanFile, Status, ReviewStatus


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
- Last action: planner
- Requires human review: `NO`
## Summary
- Total gaps identified: 1
## Activity Log
- 2026-01-01 00:00:00 — Planner: Initial draft generated
---
- [ ] Task 1: Check Foo class
"""


def make_plan(directory: Path, content: str = VALID_PLAN_CONTENT) -> Path:
    plan = directory / "Foo.testing-plan.md"
    plan.write_text(content, encoding="utf-8")
    return plan


# ===========================================================================
# Typed State tests
# ===========================================================================
class TestTypedStateIntegration(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_plan_is_complete_with_typed_state(self):
        plan = make_plan(self.tmp)
        # Default is not complete
        self.assertFalse(m.plan_is_complete(plan))

        pf = PlanFile(plan)
        state = pf.read_state()
        state = m.replace(state, validation_status=Status.ALL_PASSED)
        pf.write_state(state)
        self.assertTrue(m.plan_is_complete(plan))

        state = pf.read_state()
        state = m.replace(state, validation_status=Status.NOT_STARTED, requires_human_review=True)
        pf.write_state(state)
        self.assertTrue(m.plan_is_complete(plan))

    def test_step_review_stops_on_human_review(self):
        plan = make_plan(self.tmp)
        pf = PlanFile(plan)
        state = pf.read_state()
        state = m.replace(state, requires_human_review=True)
        pf.write_state(state)

        runner = FakeRunner()
        run_dir = self.tmp / "run"
        run_dir.mkdir()

        ctx = m.PipelineContext(
            runner=runner,
            php_file=Path("Foo.php"),
            rel_path="Foo.php",
            rel_noext="Foo",
            plan=plan,
            run_dir=run_dir,
            max_strategic_loops=3,
            max_tactical_retries=3,
            start_at=None,
            force=False
        )

        with self.assertRaises(m.HumanReviewRequired):
            m.step_review(ctx)

    def test_step_review_allows_human_review_if_start_at_review(self):
        plan = make_plan(self.tmp)
        pf = PlanFile(plan)
        state = pf.read_state()
        state = m.replace(state, requires_human_review=True)
        pf.write_state(state)

        runner = FakeRunner()
        run_dir = self.tmp / "run"
        run_dir.mkdir()

        ctx = m.PipelineContext(
            runner=runner,
            php_file=Path("Foo.php"),
            rel_path="Foo.php",
            rel_noext="Foo",
            plan=plan,
            run_dir=run_dir,
            max_strategic_loops=3,
            max_tactical_retries=3,
            start_at="review",
            force=False
        )

        # Should not raise HumanReviewRequired because start_at is "review"
        m.step_review(ctx)
        # Verify it actually called the reviewer.
        reviewer_call_found = False
        for call_type, cmd, log_file, kwargs in runner.calls:
            if call_type == "run_captured" and "qa-reviewer" in cmd:
                reviewer_call_found = True
                break
        self.assertTrue(reviewer_call_found, "qa-reviewer was not called")


# ===========================================================================
# plan_field
# ===========================================================================
class TestPlanField(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_extracts_backtick_value(self):
        plan = make_plan(self.tmp)
        self.assertEqual(m.plan_field("Plan status", plan), "DRAFT")

    def test_extracts_implementation_status(self):
        plan = make_plan(self.tmp)
        self.assertEqual(m.plan_field("Implementation status", plan), "NOT_STARTED")

    def test_extracts_validation_status(self):
        plan = make_plan(self.tmp)
        self.assertEqual(m.plan_field("Validation status", plan), "NOT_STARTED")

    def test_extracts_requires_human_review(self):
        plan = make_plan(self.tmp)
        self.assertEqual(m.plan_field("Requires human review", plan), "NO")

    def test_extracts_loop_count(self):
        plan = make_plan(self.tmp)
        self.assertEqual(m.plan_field("Loop count", plan), "0")

    def test_returns_empty_for_missing_key(self):
        plan = make_plan(self.tmp)
        self.assertEqual(m.plan_field("Nonexistent key", plan), "")

    def test_returns_empty_for_missing_file(self):
        self.assertEqual(m.plan_field("Plan status", self.tmp / "ghost.md"), "")

    def test_strips_asterisk_bold_markers(self):
        plan = self.tmp / "bold.md"
        plan.write_text("- Plan status: **DRAFT**\n" * 12, encoding="utf-8")
        self.assertEqual(m.plan_field("Plan status", plan), "DRAFT")


# ===========================================================================
# set_plan_field
# ===========================================================================
class TestSetPlanField(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_updates_backtick_value(self):
        plan = make_plan(self.tmp)
        m.set_plan_field("Plan status", "REVIEW_COMPLETE", plan)
        self.assertEqual(m.plan_field("Plan status", plan), "REVIEW_COMPLETE")

    def test_updates_implementation_status(self):
        plan = make_plan(self.tmp)
        m.set_plan_field("Implementation status", "COMPLETE", plan)
        self.assertEqual(m.plan_field("Implementation status", plan), "COMPLETE")

    def test_updates_loop_count(self):
        plan = make_plan(self.tmp)
        m.set_plan_field("Loop count", "3", plan)
        self.assertEqual(m.plan_field("Loop count", plan), "3")

    def test_noop_on_missing_key(self):
        plan = make_plan(self.tmp)
        original = plan.read_text()
        m.set_plan_field("Nonexistent key", "VALUE", plan)
        self.assertEqual(plan.read_text(), original)

    def test_noop_on_missing_file(self):
        # Should not raise
        m.set_plan_field("Plan status", "DRAFT", self.tmp / "ghost.md")

    def test_preserves_other_content(self):
        plan = make_plan(self.tmp)
        m.set_plan_field("Plan status", "REVIEW_COMPLETE", plan)
        text = plan.read_text()
        self.assertIn("## Activity Log", text)
        self.assertIn("NOT_STARTED", text)


# ===========================================================================
# validate_plan
# ===========================================================================
class TestValidatePlan(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_valid_plan_passes(self):
        plan = make_plan(self.tmp)
        self.assertTrue(m.validate_plan(plan))

# ===========================================================================
# validate_plan_detailed
# ===========================================================================
class TestValidatePlanDetailed(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_missing_file(self):
        ok, reasons = m.validate_plan_detailed(self.tmp / "ghost.md")
        self.assertFalse(ok)
        self.assertIn("Plan file does not exist", reasons)

    def test_too_short(self):
        plan = self.tmp / "Foo.testing-plan.md"
        plan.write_text("Short\n" * 5, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertFalse(ok)
        self.assertIn("Plan too short: 5 lines (minimum 10)", reasons)

    def test_missing_sections(self):
        plan = self.tmp / "Foo.testing-plan.md"
        plan.write_text("Line\n" * 15, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertFalse(ok)
        self.assertIn("Missing required section: '## Pipeline State'", reasons)
        self.assertIn("Missing required section: '## Summary'", reasons)
        self.assertIn("Missing required section: '## Activity Log'", reasons)

    def test_malformed_pipeline_state(self):
        plan = self.tmp / "Foo.testing-plan.md"
        content = """\
# Plan for Foo
## Pipeline State
- Plan status: DRAFT
- Loop count: none
## Summary
Total gaps identified: 1
## Activity Log
- [ ] Item
""" + "Line\n" * 5
        plan.write_text(content, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertFalse(ok)
        self.assertTrue(any("Pipeline State missing or malformed field" in r for r in reasons))

    def test_no_checklist_items(self):
        plan = self.tmp / "Foo.testing-plan.md"
        content = VALID_PLAN_CONTENT.replace("- [ ] Task 1: Check Foo class", "No tasks here")
        plan.write_text(content, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertFalse(ok)
        self.assertIn("No checklist items found — plan appears to be an unfilled template", reasons)

    def test_missing_total_gaps(self):
        plan = self.tmp / "Foo.testing-plan.md"
        content = VALID_PLAN_CONTENT.replace("Total gaps identified: 1", "Gaps: 1")
        plan.write_text(content, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertFalse(ok)
        self.assertIn("Summary is missing 'Total gaps identified' count", reasons)

    def test_zero_gaps_with_existing_tests_passes(self):
        plan = self.tmp / "Foo.testing-plan.md"
        # Case 1: [x] item
        content = VALID_PLAN_CONTENT.replace("Total gaps identified: 1", "Total gaps identified: 0")
        content = content.replace("- [ ] Task 1: Check Foo class", "- [x] Existing test")
        plan.write_text(content, encoding="utf-8")
        ok, _ = m.validate_plan_detailed(plan)
        self.assertTrue(ok)

        # Case 2: Existing Tests section
        content = VALID_PLAN_CONTENT.replace("Total gaps identified: 1", "Total gaps identified: 0")
        content = content.replace("## Summary", "### Existing Tests\n- SomeTest.php\n\n## Summary")
        plan.write_text(content, encoding="utf-8")
        ok, _ = m.validate_plan_detailed(plan)
        self.assertTrue(ok)

    def test_zero_gaps_without_existing_tests_fails(self):
        plan = self.tmp / "Foo.testing-plan.md"
        content = VALID_PLAN_CONTENT.replace("Total gaps identified: 1", "Total gaps identified: 0")
        plan.write_text(content, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertFalse(ok)
        self.assertTrue(any("Summary reports 0 gaps and no existing tests were identified" in r for r in reasons))
    def test_refusal_patterns(self):
        plan = self.tmp / "Foo.testing-plan.md"
        content = VALID_PLAN_CONTENT + "\nI am sorry, I cannot assist with this request.\n"
        plan.write_text(content, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertFalse(ok)
        self.assertTrue(any("Plan contains conversational or refusal text" in r for r in reasons))

    def test_source_class_reference(self):
        plan = self.tmp / "Bar.testing-plan.md"
        # Content references Foo, but file is Bar.testing-plan.md
        plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertFalse(ok)
        self.assertIn("Plan does not appear to reference its source class 'Bar'", reasons)

    def test_snapshot_skips_class_reference(self):
        plan = self.tmp / "plan-snapshot-planned.md"
        # Content references Foo, but filename is plan-snapshot-planned.md
        plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
        ok, reasons = m.validate_plan_detailed(plan)
        self.assertTrue(ok, f"Snapshot should be valid even if filename doesn't match class: {reasons}")

    def test_missing_file_fails(self):
        self.assertFalse(m.validate_plan(self.tmp / "ghost.md"))

    def test_too_short_fails(self):
        plan = self.tmp / "short.md"
        plan.write_text("Too short\n", encoding="utf-8")
        self.assertFalse(m.validate_plan(plan))

    def test_missing_pipeline_state_header_fails(self):
        plan = self.tmp / "no_header.md"
        plan.write_text("\n".join(f"Line {i}" for i in range(15)), encoding="utf-8")
        self.assertFalse(m.validate_plan(plan))

    def test_exactly_10_lines_with_header_passes(self):
        plan = self.tmp / "Foo.testing-plan.md"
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
            "Final line\n"
        ]
        plan.write_text("".join(lines), encoding="utf-8")
        self.assertTrue(m.validate_plan(plan))

    def test_nine_lines_with_header_fails(self):
        plan = self.tmp / "Foo.testing-plan.md"
        lines = [
            "# Testing Plan for Foo\n",
            "## Pipeline State\n",
            "- Plan status: `DRAFT`\n",
            "- Loop count: 0\n",
            "- Last action: planner\n",
            "## Summary\n",
            "Total gaps identified: 1\n",
            "## Activity Log\n",
            "- [ ] Item\n"
        ]
        plan.write_text("".join(lines), encoding="utf-8")
        self.assertFalse(m.validate_plan(plan))


# ===========================================================================
# plan_is_complete
# ===========================================================================
class TestPlanIsComplete(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_not_complete_by_default(self):
        plan = make_plan(self.tmp)
        self.assertFalse(m.plan_is_complete(plan))

    def test_complete_when_all_passed(self):
        plan = make_plan(self.tmp)
        m.set_plan_field("Validation status", "ALL_PASSED", plan)
        self.assertTrue(m.plan_is_complete(plan))

    def test_complete_when_human_review_yes(self):
        plan = make_plan(self.tmp)
        m.set_plan_field("Requires human review", "YES", plan)
        self.assertTrue(m.plan_is_complete(plan))

    def test_not_complete_when_human_review_no_and_not_passed(self):
        plan = make_plan(self.tmp)
        m.set_plan_field("Validation status", "NOT_STARTED", plan)
        self.assertFalse(m.plan_is_complete(plan))


# ===========================================================================
# snapshot_plan
# ===========================================================================
class TestSnapshotPlan(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_creates_snapshot_file(self):
        plan = make_plan(self.tmp)
        run_dir = self.tmp / "run"
        run_dir.mkdir()
        m.snapshot_plan(plan, run_dir, "planned")
        self.assertTrue((run_dir / "plan-snapshot-planned.md").exists())

    def test_snapshot_content_matches_plan(self):
        plan = make_plan(self.tmp)
        run_dir = self.tmp / "run"
        run_dir.mkdir()
        m.snapshot_plan(plan, run_dir, "reviewed")
        snap = run_dir / "plan-snapshot-reviewed.md"
        self.assertEqual(snap.read_text(), plan.read_text())

    def test_noop_when_plan_missing(self):
        run_dir = self.tmp / "run"
        run_dir.mkdir()
        # Should not raise
        m.snapshot_plan(self.tmp / "ghost.md", run_dir, "planned")
        self.assertEqual(list(run_dir.iterdir()), [])


# ===========================================================================
# append_activity_log
# ===========================================================================
class TestAppendActivityLog(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_appends_entry_after_header(self):
        plan = make_plan(self.tmp)
        m.append_activity_log(plan, "Orchestrator: test entry")
        text = plan.read_text()
        self.assertIn("Orchestrator: test entry", text)
        log_idx = text.index("## Activity Log")
        entry_idx = text.index("Orchestrator: test entry")
        self.assertGreater(entry_idx, log_idx)

    def test_entry_includes_timestamp(self):
        plan = make_plan(self.tmp)
        m.append_activity_log(plan, "Some event")
        text = plan.read_text()
        # Timestamp format: 2026-01-01 00:00:00
        import re
        self.assertRegex(text, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} — Some event")

    def test_noop_on_missing_file(self):
        # Should not raise
        m.append_activity_log(self.tmp / "ghost.md", "entry")

    def test_noop_when_no_activity_log_section(self):
        plan = self.tmp / "no_log.md"
        plan.write_text("# Plan\nNo activity section here.\n", encoding="utf-8")
        original = plan.read_text()
        m.append_activity_log(plan, "entry")
        self.assertEqual(plan.read_text(), original)


# ===========================================================================
# restore_plan_from_snapshot
# ===========================================================================
class TestRestorePlanFromSnapshot(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        # Wire PROJECT_ROOT so restore finds the right runs dir
        self._orig_root = m.PROJECT_ROOT
        self._orig_data = m.DATA_ROOT
        m.PROJECT_ROOT = self.tmp
        m.DATA_ROOT = self.tmp / ".opencode/data/qa"

    def tearDown(self):
        m.PROJECT_ROOT = self._orig_root
        m.DATA_ROOT = self._orig_data
        shutil.rmtree(self.tmp)

    def _make_runs_dir(self, rel_noext: str) -> Path:
        runs = m.DATA_ROOT / "runs" / rel_noext
        runs.mkdir(parents=True, exist_ok=True)
        return runs

    def test_restores_most_recent_run(self):
        rel = "web/modules/custom/my_module/src/Foo"
        runs = self._make_runs_dir(rel)
        run1 = runs / "20260101-100000"
        run2 = runs / "20260101-110000"
        run1.mkdir(); run2.mkdir()

        snap1 = run1 / "plan-snapshot-validated.md"
        snap1.write_text(VALID_PLAN_CONTENT.replace("planner", "run1"), encoding="utf-8")

        snap2 = run2 / "plan-snapshot-planned.md"
        snap2.write_text(VALID_PLAN_CONTENT.replace("planner", "run2"), encoding="utf-8")

        # Ensure snapshots are valid for the class being tested
        # In restore_plan_from_snapshot, the class_stem is derived from plan.stem.
        # But wait, plan is the output path.
        plan = self.tmp / "Foo.testing-plan.md"
        result = m.restore_plan_from_snapshot(plan, rel)

        self.assertTrue(result)
        self.assertTrue(plan.exists())
        self.assertIn("run2", plan.read_text())

    def test_prefers_later_label_within_same_run(self):
        rel = "web/modules/custom/my_module/src/Bar"
        runs = self._make_runs_dir(rel)
        run1 = runs / "20260101-100000"
        run1.mkdir()

        # validated is higher priority than planned
        content_planned = VALID_PLAN_CONTENT.replace("Foo", "Bar").replace("planner", "planned-label")
        content_validated = VALID_PLAN_CONTENT.replace("Foo", "Bar").replace("planner", "validated-label")

        (run1 / "plan-snapshot-planned.md").write_text(content_planned, encoding="utf-8")
        (run1 / "plan-snapshot-validated.md").write_text(content_validated, encoding="utf-8")

        plan = self.tmp / "Bar.testing-plan.md"
        result = m.restore_plan_from_snapshot(plan, rel)

        self.assertTrue(result)
        self.assertIn("validated-label", plan.read_text())

    def test_skips_invalid_snapshots(self):
        rel = "web/modules/custom/my_module/src/Baz"
        runs = self._make_runs_dir(rel)
        run1 = runs / "20260101-100000"
        run1.mkdir()
        (run1 / "plan-snapshot-planned.md").write_text("Invalid\n" * 12, encoding="utf-8")

        plan = self.tmp / "out.md"
        result = m.restore_plan_from_snapshot(plan, rel)

        self.assertFalse(result)
        self.assertFalse(plan.exists())

    def test_returns_false_when_no_runs_dir(self):
        plan = self.tmp / "out.md"
        result = m.restore_plan_from_snapshot(plan, "web/modules/custom/nonexistent/src/X")
        self.assertFalse(result)


# ===========================================================================
# enforce_tests_only_diff  (runner mocked)
# ===========================================================================
class TestEnforceTestsOnlyDiff(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._orig_root = m.PROJECT_ROOT
        m.PROJECT_ROOT = self.tmp
        plan_dir = self.tmp / ".opencode/pipelines/qa/data/test-plans"
        plan_dir.mkdir(parents=True)
        self.plan = plan_dir / "Foo.testing-plan.md"
        self.plan.write_text(VALID_PLAN_CONTENT, encoding="utf-8")
        self.runner = FakeRunner()
        self.runner.project_root = self.tmp

    def tearDown(self):
        m.PROJECT_ROOT = self._orig_root
        shutil.rmtree(self.tmp)

    def _rel(self):
        return "web/modules/custom/my_module/src/Foo.php"

    @patch("opencode_pipelines.qa.orchestrate_file.in_git_repo", return_value=False)
    def test_skips_check_outside_git(self, _):
        result = m.enforce_tests_only_diff(self._rel(), self.plan, self.runner)
        self.assertTrue(result)

    @patch("opencode_pipelines.qa.orchestrate_file.in_git_repo", return_value=True)
    @patch("opencode_pipelines.qa.orchestrate_file._git_changed_files", return_value=[])
    def test_passes_when_no_changes(self, _gc, _gr):
        result = m.enforce_tests_only_diff(self._rel(), self.plan, self.runner)
        self.assertTrue(result)

    @patch("opencode_pipelines.qa.orchestrate_file.in_git_repo", return_value=True)
    @patch("opencode_pipelines.qa.orchestrate_file._git_changed_files",
           return_value=["web/modules/custom/my_module/tests/src/Unit/FooTest.php"])
    def test_passes_for_test_file_changes(self, _gc, _gr):
        result = m.enforce_tests_only_diff(self._rel(), self.plan, self.runner)
        self.assertTrue(result)

    @patch("opencode_pipelines.qa.orchestrate_file.in_git_repo", return_value=True)
    @patch("opencode_pipelines.qa.orchestrate_file._git_changed_files",
           return_value=["web/modules/custom/my_module/src/Foo.php"])
    def test_fails_for_non_test_source_changes(self, _gc, _gr):
        result = m.enforce_tests_only_diff(self._rel(), self.plan, self.runner)
        self.assertFalse(result)

    @patch("opencode_pipelines.qa.orchestrate_file.in_git_repo", return_value=True)
    @patch("opencode_pipelines.qa.orchestrate_file._git_changed_files",
           return_value=[".opencode/pipelines/qa/data/test-plans/Foo.testing-plan.md"])
    def test_ignores_opencode_data_files(self, _gc, _gr):
        result = m.enforce_tests_only_diff(self._rel(), self.plan, self.runner)
        self.assertTrue(result)

    @patch("opencode_pipelines.qa.orchestrate_file.in_git_repo", return_value=True)
    @patch("opencode_pipelines.qa.orchestrate_file._git_changed_files",
           return_value=["web/modules/custom/my_module/src/Foo.php",
                         "web/modules/custom/my_module/tests/src/Unit/FooTest.php"])
    def test_fails_when_mix_of_test_and_non_test(self, _gc, _gr):
        result = m.enforce_tests_only_diff(self._rel(), self.plan, self.runner)
        self.assertFalse(result)

    @patch("opencode_pipelines.qa.orchestrate_file.in_git_repo", return_value=True)
    @patch("opencode_pipelines.qa.orchestrate_file._git_changed_files", return_value=[])
    def test_diff_gate_failure_appends_activity_log(self, _gc, _gr):
        # Trigger failure by patching changed files after the clean check
        with patch("opencode_pipelines.qa.orchestrate_file._git_changed_files",
                   return_value=["web/modules/custom/my_module/src/Bad.php"]):
            m.enforce_tests_only_diff(self._rel(), self.plan, self.runner)
        text = self.plan.read_text()
        self.assertIn("Diff Gate failed", text)


# ===========================================================================
# _module_root_from_rel
# ===========================================================================
class TestModuleRootFromRel(unittest.TestCase):

    def test_extracts_module_root(self):
        result = m._module_root_from_rel("web/modules/custom/my_module/src/Foo.php")
        self.assertEqual(result, "web/modules/custom/my_module")

    def test_falls_back_to_dirname(self):
        result = m._module_root_from_rel("some/other/path/Foo.php")
        self.assertEqual(result, "some/other/path")

    def test_nested_path_still_extracts_module(self):
        result = m._module_root_from_rel(
            "web/modules/custom/my_module/src/Service/Deep/Foo.php")
        self.assertEqual(result, "web/modules/custom/my_module")


# ===========================================================================
# in_git_repo (runner mocked)
# ===========================================================================
class TestInGitRepo(unittest.TestCase):

    @patch("opencode_pipelines.qa.orchestrate_file.shutil.which", return_value=None)
    def test_returns_false_when_git_missing(self, _):
        runner = MagicMock(spec=CommandRunner)
        self.assertFalse(m.in_git_repo(runner))

    @patch("opencode_pipelines.qa.orchestrate_file.shutil.which", return_value="/usr/bin/git")
    def test_returns_true_when_inside_repo(self, _):
        runner = MagicMock(spec=CommandRunner)
        runner.run.return_value = 0
        self.assertTrue(m.in_git_repo(runner))

    @patch("opencode_pipelines.qa.orchestrate_file.shutil.which", return_value="/usr/bin/git")
    def test_returns_false_when_outside_repo(self, _):
        runner = MagicMock(spec=CommandRunner)
        runner.run.return_value = 128
        self.assertFalse(m.in_git_repo(runner))


# ===========================================================================
# run_cmd (FakeRunner)
# ===========================================================================
class TestRunCmd(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._orig_root = m.PROJECT_ROOT
        m.PROJECT_ROOT = self.tmp
        self.runner = FakeRunner()
        self.runner.project_root = self.tmp

    def tearDown(self):
        m.PROJECT_ROOT = self._orig_root
        shutil.rmtree(self.tmp)

    def test_returns_exit_code(self):
        self.runner.return_codes["echo"] = 0
        ec = m.run_cmd(self.runner, ["echo", "hi"])
        self.assertEqual(ec, 0)
        self.assertEqual(self.runner.calls[0][1], ["echo", "hi"])

    def test_writes_to_log_file(self):
        log = self.tmp / "out.log"
        self.runner.return_codes["echo:stdout"] = "hello\n"
        self.runner.return_codes["echo"] = 0

        m.run_cmd(self.runner, ["echo", "hello"], log_file=log)
        # Check that runner was called
        self.assertEqual(self.runner.calls[0][0], "run_captured")
        # In FakeRunner, log_file parameter is stored in calls[0][2] if it was passed
        self.assertEqual(self.runner.calls[0][2], log)

    def test_nonzero_exit_returned(self):
        self.runner.return_codes["false"] = 1
        ec = m.run_cmd(self.runner, ["false"])
        self.assertEqual(ec, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
