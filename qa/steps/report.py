#!/usr/bin/env python3
"""
report.py

Generates a human-readable Markdown report from a completed (or stopped) pipeline run.
Pure Python — no agent call. Reads the plan file, test files, source class, and PHPUnit
logs to produce a structured summary in run_dir/report.md.

Run unconditionally at pipeline end — including on failure, max loops, and human review stops.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re

from typing import Any as TypingAny

from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.qa.models import QACtx, QAMetadata

# ── Data classes ──────────────────────────────────────────────────────────────


@dataclass
class GapResult:
    description: str
    state: str  # 'x', 'f', ' ', 's'
    section: str  # 'Unit Test Gaps' or 'Kernel Test Gaps'
    test_method: str | None = None
    failure_note: str | None = None
    phpunit_diff: str | None = None
    loop_count: int = 0
    test_result: dict[str, object] | None = None


# ── Plan parsing ──────────────────────────────────────────────────────────────


def _parse_gaps(plan_text: str) -> list[GapResult]:
    """Extract all checklist items from the plan, with their section and state."""
    gaps: list[GapResult] = []
    current_section = "Unknown"

    for line in plan_text.splitlines():
        if line.startswith("### ") and (
            "Unit Test Gaps" in line or "Kernel Test Gaps" in line
        ):
            current_section = line.lstrip("# ").strip()
            continue

        m = re.match(r"- \[([x f s])\] (.+)", line)
        if not m:
            continue

        state = m.group(1).strip()  # 'x', 'f', ' ', 's'
        raw = m.group(2).strip()

        # Split failure note if present: "description — reason"
        description = raw
        failure_note = None
        if state == "f" and " — " in raw:
            parts = raw.split(" — ", 1)
            description = parts[0].strip()
            failure_note = parts[1].strip()

        gaps.append(
            GapResult(
                description=description,
                state=state,
                section=current_section,
                failure_note=failure_note,
            )
        )

    return gaps


def _parse_loop_count(plan_text: str) -> int:
    m = re.search(r"Loop count:\s*(\d+)", plan_text)
    return int(m.group(1)) if m else 0


def _parse_source_path(plan_text: str) -> str | None:
    m = re.search(r"_File:\s*(.+)_", plan_text)
    return m.group(1).strip() if m else None


def _parse_activity(plan_text: str) -> str:
    in_log = False
    lines = []
    for line in plan_text.splitlines():
        if "## Activity Log" in line:
            in_log = True
            continue
        if in_log:
            if line.strip() == "---" or line.startswith("## "):
                break
            if line.strip():
                lines.append(line.strip())
    return "\n".join(lines)


# ── Test file parsing ─────────────────────────────────────────────────────────


def _extract_test_method(test_text: str, gap_description: str) -> str | None:
    """
    Try to find the test method body that most likely corresponds to a gap.
    Strategy: match on snake_case keywords from the gap description against method names.
    Returns the full method source if found, else None.
    """
    # Build a set of significant lowercase words from the gap description
    words = set(re.findall(r"[a-z]{4,}", gap_description.lower()))

    # Find all test methods
    method_pattern = re.compile(
        r"((?:#\[.*?\]\s*\n)*"  # attributes (possibly multiple lines)
        r"\s*public function (test\w+)\s*\([^)]*\)\s*:\s*\w+\s*\{)",
        re.DOTALL,
    )

    best_method = None
    best_score = 0

    # Split into method blocks
    method_starts = [
        (m.start(), m.group(2))
        for m in re.finditer(r"public function (test\w+)", test_text)
    ]

    for i, (start, name) in enumerate(method_starts):
        end = method_starts[i + 1][0] if i + 1 < len(method_starts) else len(test_text)
        body = test_text[start:end]

        name_words = set(re.findall(r"[a-z]{4,}", name.lower()))
        score = len(words & name_words)

        if score > best_score:
            best_score = score
            best_method = body.strip()

    return best_method if best_score > 0 else None


def _derive_test_paths(
    source_rel: str, project_root: Path
) -> tuple[Path | None, Path | None]:
    """Derive unit and kernel test file paths from the source class relative path."""
    # source_rel: web/modules/custom/qa_pipe_test/src/Service/Adder.php
    m = re.match(r"(web/modules/custom/[^/]+)/src/(.+)\.php", source_rel)
    if not m:
        return None, None

    module_root = m.group(1)
    class_rel = m.group(2)  # e.g. Service/Adder
    class_name = Path(class_rel).stem  # e.g. Adder

    unit = project_root / module_root / "tests/src/Unit" / f"{class_rel}Test.php"
    kernel = project_root / module_root / "tests/src/Kernel" / f"{class_rel}Test.php"

    return (unit if unit.exists() else None), (kernel if kernel.exists() else None)


# ── PHPUnit log parsing ───────────────────────────────────────────────────────


def _extract_failure_diff(log_text: str, method_name: str) -> str | None:
    """
    Extract the failure block for a specific test method from PHPUnit log output.
    Returns the relevant excerpt (up to ~20 lines) or None if not found.
    """
    if not method_name:
        return None

    # PHPUnit failure blocks typically look like:
    # FAILED ClassName::methodName
    # or
    # There was 1 failure:
    # 1) ClassName::methodName
    lines = log_text.splitlines()
    start = None

    for i, line in enumerate(lines):
        if method_name in line and ("FAIL" in line or re.match(r"\s*\d+\)", line)):
            start = i
            break

    if start is None:
        return None

    # Grab up to 25 lines from that point
    excerpt_lines = lines[start : start + 25]
    return "\n".join(excerpt_lines).strip()


def _find_method_name_for_gap(test_text: str, gap_description: str) -> str | None:
    """Return the best-matching test method name for a gap description."""
    words = set(re.findall(r"[a-z]{4,}", gap_description.lower()))
    method_names = re.findall(r"public function (test\w+)", test_text)

    best_name = None
    best_score = 0
    for name in method_names:
        name_words = set(re.findall(r"[a-z]{4,}", name.lower()))
        score = len(words & name_words)
        if score > best_score:
            best_score = score
            best_name = name

    return best_name if best_score > 0 else None


# ── Source method extraction ──────────────────────────────────────────────────


def _extract_source_method(source_text: str, gap_description: str) -> str | None:
    """
    Extract the source method most likely referenced by a gap description.
    Matches on method names mentioned in the gap (e.g. `add()` or getLastSum).
    """
    # Look for method names explicitly mentioned in backticks or as camelCase words
    candidates = re.findall(r"`?(\w+)\(\)`?", gap_description)
    if not candidates:
        candidates = re.findall(r"\b([a-z][a-zA-Z]+)\b", gap_description)

    for candidate in candidates:
        # Find the method in source
        m = re.search(
            rf"((?:/\*\*.*?\*/\s*)?(?:public|protected|private)\s+function\s+{re.escape(candidate)}\s*\([^{{]*\).*?\{{)",
            source_text,
            re.DOTALL,
        )
        if m:
            start = m.start()
            # Find the closing brace by counting braces
            depth = 0
            i = m.end() - 1  # position of opening brace
            end = i
            for j in range(i, min(i + 2000, len(source_text))):
                if source_text[j] == "{":
                    depth += 1
                elif source_text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        end = j + 1
                        break
            return source_text[start:end].strip()

    return None


# ── Report sections ───────────────────────────────────────────────────────────


def _format_summary(
    gaps: list[GapResult], pipeline_outcome: str, loop_count: int
) -> str:
    passed = [g for g in gaps if g.state == "x"]
    failed = [g for g in gaps if g.state == "f"]
    pending = [g for g in gaps if g.state == " "]
    skipped = [g for g in gaps if g.state == "s"]

    outcome_icon = {
        "complete": "✅",
        "failed": "❌",
        "max_loops": "⏰",
        "human_review": "👁️",
        "stopped": "⛔",
    }.get(pipeline_outcome, "❓")

    lines = [
        "## Summary",
        "",
        f"**Outcome:** {outcome_icon} {pipeline_outcome.replace('_', ' ').title()}  ",
        f"**Total loops:** {loop_count}  ",
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "| State | Count |",
        "|---|---|",
        f"| ✅ Passed | {len(passed)} |",
        f"| ❌ Failed | {len(failed)} |",
        f"| ⏳ Pending | {len(pending)} |",
        f"| ⏭️ Skipped | {len(skipped)} |",
        f"| **Total** | **{len(gaps)}** |",
    ]
    return "\n".join(lines)


def _format_passed_section(gaps: list[GapResult]) -> str:
    passed = [g for g in gaps if g.state == "x"]
    if not passed:
        return ""

    lines = ["## Passed", ""]
    for g in passed:
        lines.append(f"- ✅ `[{g.section}]` {g.description}")
    return "\n".join(lines)


def _format_failed_section(
    gaps: list[GapResult],
    unit_test_text: str | None,
    kernel_test_text: str | None,
    source_text: str | None,
    unit_log: str | None,
    kernel_log: str | None,
    evaluate_data: dict[str, object] | None = None,
) -> str:
    failed = [g for g in gaps if g.state == "f"]
    if not failed:
        return ""

    lines = ["## Failed", ""]

    # Create a mapping of test names to results for quick lookup
    test_results_map: dict[str, dict[str, object]] = {}
    if evaluate_data:
        results_list = evaluate_data.get("results")
        if isinstance(results_list, list):
            for result in results_list:
                if isinstance(result, dict):
                    full_name = str(result.get("name", ""))
                    test_results_map[full_name] = result

    for g in failed:
        lines.append(f"### ❌ {g.description}")
        lines.append(f"**Section:** {g.section}  ")
        if g.failure_note:
            lines.append(f"**Reason:** {g.failure_note}  ")
        lines.append("")

        # Add detailed test result information if available
        if evaluate_data:
            # Try to match with exact test name from evaluate data
            # First, try to find the test name that matches the gap description
            matched_result = None

            # Look for a matching test result by checking if any test result name contains
            # the method name mentioned in the gap description
            description_words = g.description.lower().split()
            for word in description_words:
                if word.startswith("test") and len(word) > 4:
                    # Try to find a test result that contains this word in its name
                    for full_test_name, result in test_results_map.items():
                        if word in full_test_name.lower():
                            matched_result = result
                            break
                if matched_result:
                    break

            # If no match by word, try to match by module and class
            if not matched_result:
                # Extract class name from gap description if possible
                class_name = None
                if "add" in g.description.lower():
                    class_name = "Adder"
                elif "sub" in g.description.lower():
                    class_name = "Subtractor"
                # Add more heuristics as needed

                if class_name:
                    for full_test_name, result in test_results_map.items():
                        if class_name.lower() in full_test_name.lower():
                            matched_result = result
                            break

            # If we found a matching result, display it
            if matched_result:
                lines.append(
                    f"**Test Result:** {matched_result.get('state', 'UNKNOWN')}  "
                )
                lines.append(
                    f"**Category:** {matched_result.get('category', 'Unknown')}  "
                )
                if matched_result.get("message"):
                    lines.append(
                        f"**Error Message:** {matched_result.get('message')}  "
                    )
                if matched_result.get("line"):
                    lines.append(f"**Line:** {matched_result.get('line')}  ")
                if matched_result.get("details"):
                    lines.append("**Details:**")
                    lines.append("```")
                    details = matched_result.get("details", "")
                    if isinstance(details, str):
                        lines.append(
                            details[:500] + "..." if len(details) > 500 else details
                        )
                    lines.append("```")
                    lines.append("")

        # Pick the right test file
        test_text = unit_test_text if "Unit" in g.section else kernel_test_text
        log_text = unit_log if "Unit" in g.section else kernel_log

        # Source method
        if source_text:
            source_method = _extract_source_method(source_text, g.description)
            if source_method:
                lines.append("**Source method:**")
                lines.append("```php")
                lines.append(source_method)
                lines.append("```")
                lines.append("")

        # Test method
        if test_text:
            method_name = _find_method_name_for_gap(test_text, g.description)
            test_method = _extract_test_method(test_text, g.description)
            if test_method:
                lines.append("**Test method:**")
                lines.append("```php")
                lines.append(test_method[: 60 * 30])  # cap at ~30 lines
                lines.append("```")
                lines.append("")

            # PHPUnit diff
            if log_text and method_name:
                diff = _extract_failure_diff(log_text, method_name)
                if diff:
                    lines.append("**PHPUnit output:**")
                    lines.append("```")
                    lines.append(diff)
                    lines.append("```")
                    lines.append("")

        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def _format_pending_section(gaps: list[GapResult]) -> str:
    pending = [g for g in gaps if g.state == " "]
    if not pending:
        return ""

    lines = ["## Pending (not implemented)", ""]
    for g in pending:
        lines.append(f"- ⏳ `[{g.section}]` {g.description}")
    return "\n".join(lines)


def _format_skipped_section(gaps: list[GapResult], plan_text: str) -> str:
    skipped = [g for g in gaps if g.state == "s"]
    if not skipped:
        return ""

    # Try to extract justifications from Notes section
    notes = ""
    in_notes = False
    for line in plan_text.splitlines():
        if "### Notes" in line:
            in_notes = True
            continue
        if in_notes:
            if line.startswith("###") or line.startswith("---"):
                break
            notes += line + "\n"

    lines = ["## Skipped", ""]
    for g in skipped:
        lines.append(f"- ⏭️ `[{g.section}]` {g.description}")
    if notes.strip():
        lines.append("")
        lines.append("**Notes:**")
        lines.append(notes.strip())
    return "\n".join(lines)


def _format_activity_section(activity: str) -> str:
    if not activity:
        return ""
    return f"## Activity Log\n\n{activity}"


def run(
    context: QACtx, pipeline_outcome: str = "complete"
) -> ExecutionResult[QACtx]:
    """Execute report step."""
    step = ReportStep()
    return step._execute(context, pipeline_outcome)


class ReportStep(BaseStep[QAMetadata]):
    """Report step that reviews testing plans."""

    def __init__(self) -> None:
        super().__init__(name="Review", slug="report")

    def should_run(self, ctx: QACtx) -> bool:
        """Determine if this step should run in the current context."""
        return True

    def contains_slug(self, slug: str) -> bool:
        """Check if this step or any child steps contain the given slug.

        Args:
            slug: The slug to search for

        Returns:
            True if the slug is found in this step or any children
        """
        return self.slug == slug

    def _execute(
        self, ctx: QACtx, pipeline_outcome: str = "complete"
    ) -> ExecutionResult[QACtx]:
        """
        Generate report.md in ctx.run_dir.

        pipeline_outcome: one of 'complete', 'failed', 'max_loops', 'human_review', 'stopped'
        Returns the path to the generated report.
        """
        import json

        print("──────────────────────────────────────")
        print("    Generating Report")
        print("──────────────────────────────────────")

        plan_path: Path = ctx.plan
        run_dir: Path = ctx.run_dir
        project_root: Path = Path(ctx.runner.project_root)

        # Read plan - use EAFY pattern (try-except) instead of LBYL to prevent TOCTOU race conditions
        try:
            plan_text = plan_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            print("  ⚠️  Plan file not found — skipping report.")
            return ExecutionResult(success=True, data=ctx)
        gaps = _parse_gaps(plan_text)
        loop_count = _parse_loop_count(plan_text)
        source_rel = _parse_source_path(plan_text)
        activity = _parse_activity(plan_text)

        # Read evaluate.json - use EAFY pattern (try-except) instead of LBYL
        evaluate_data = None
        evaluate_path = run_dir / "evaluate.json"
        try:
            evaluate_data = json.loads(evaluate_path.read_text(encoding="utf-8"))
        except (OSError, FileNotFoundError, json.JSONDecodeError):
            print("  ⚠️  Failed to read evaluate.json")
            evaluate_data = None

        # Read source class - use EAFY pattern (try-except) instead of LBYL
        source_text = None
        if source_rel:
            source_path = project_root / source_rel
            try:
                source_text = source_path.read_text(encoding="utf-8")
            except (OSError, FileNotFoundError):
                pass

        # Read test files - use EAFY pattern (try-except) instead of LBYL
        unit_test_text = None
        kernel_test_text = None
        if source_rel:
            unit_path, kernel_path = _derive_test_paths(source_rel, project_root)
            try:
                if unit_path:
                    unit_test_text = unit_path.read_text(encoding="utf-8")
            except (OSError, FileNotFoundError):
                pass

            try:
                if kernel_path:
                    kernel_test_text = kernel_path.read_text(encoding="utf-8")
            except (OSError, FileNotFoundError):
                pass

        # Read PHPUnit logs - use EAFY pattern (try-except) instead of LBYL
        unit_log = None
        kernel_log = None
        unit_log_path = run_dir / "phpunit-unit.log"
        kernel_log_path = run_dir / "phpunit-kernel.log"
        try:
            unit_log = unit_log_path.read_text(encoding="utf-8")
        except (OSError, FileNotFoundError):
            pass

        try:
            kernel_log = kernel_log_path.read_text(encoding="utf-8")
        except (OSError, FileNotFoundError):
            pass

        # Derive class name for report title
        class_name = Path(source_rel).stem if source_rel else "Unknown"

        # Build report sections
        sections = [
            f"# QA Report — {class_name}",
            "",
            f"**Source:** `{source_rel or 'unknown'}`  ",
            f"**Plan:** `{plan_path}`  ",
            f"**Run:** `{run_dir}`  ",
            "",
            "---",
            "",
            _format_summary(gaps, pipeline_outcome, loop_count),
            "",
            "---",
            "",
        ]

        failed_section = _format_failed_section(
            gaps,
            unit_test_text,
            kernel_test_text,
            source_text,
            unit_log,
            kernel_log,
            evaluate_data,
        )
        if failed_section:
            sections += [failed_section, "", "---", ""]

        pending_section = _format_pending_section(gaps)
        if pending_section:
            sections += [pending_section, "", "---", ""]

        passed_section = _format_passed_section(gaps)
        if passed_section:
            sections += [passed_section, "", "---", ""]

        skipped_section = _format_skipped_section(gaps, plan_text)
        if skipped_section:
            sections += [skipped_section, "", "---", ""]

        activity_section = _format_activity_section(activity)
        if activity_section:
            sections += [activity_section, ""]

        report_text = "\n".join(sections)
        report_path = run_dir / "report.md"
        report_path.write_text(report_text, encoding="utf-8")

        # Count for summary print
        passed = sum(1 for g in gaps if g.state == "x")
        failed_count = sum(1 for g in gaps if g.state == "f")
        pending = sum(1 for g in gaps if g.state == " ")

        print(f"  ✅ Passed:  {passed}")
        print(f"  ❌ Failed:  {failed_count}")
        print(f"  ⏳ Pending: {pending}")
        print(f"  Report:    {report_path}")

        return ExecutionResult(success=True, data=ctx)


# ── Main entry point ──────────────────────────────────────────────────────────


def main() -> None:
    """Main entry point for direct execution."""
    import argparse

    from opencode_pipelines.core.models import PipelineContext
    from opencode_pipelines.core.runner import PROJECT_ROOT, CommandRunner

    # Resolve OC_RUN
    SCRIPT_DIR = Path(__file__).resolve().parent
    OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"

    parser = argparse.ArgumentParser(
        description="Generate QA report from plan and test results"
    )
    parser.add_argument("plan_file", help="Path to the plan file")
    parser.add_argument(
        "--outcome", default="complete", help="Pipeline outcome (default: complete)"
    )
    parser.add_argument(
        "--run-dir", required=True, help="Run directory containing test results"
    )

    args = parser.parse_args()

    # Create a minimal context for direct execution
    runner = CommandRunner(PROJECT_ROOT, OC_RUN)
    plan_path = Path(args.plan_file).resolve()
    run_dir = Path(args.run_dir).resolve()

    # Create metadata with required fields
    metadata = QAMetadata(
        php_file=Path("unknown.php"),  # Not used in report generation
        rel_path="unknown.php",
        rel_noext="unknown",
        analysis_file=Path("unknown.analysis.md"),  # Not used in report generation
    )

    # Create a basic PipelineContext with QAMetadata
    ctx: QACtx = PipelineContext(
        runner=runner,
        plan=plan_path,
        run_dir=run_dir,
        metadata=metadata,
        start_at=None,
        force=False,
    )

    # Run the report generation
    result = run(ctx, args.outcome)
    if result.success and result.data is not None:
        print(f"Report generated at: {result.data.run_dir / 'report.md'}")


if __name__ == "__main__":
    main()
