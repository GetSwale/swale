#!/usr/bin/env python3
"""
qa_review.py

Loops over all ClassName.testing-plan.md files in a directory and reviews them.

Usage:
  python3 qa_review.py <directory> [--force]

Behavior:
  - Runs qa-reviewer agent on every *.testing-plan.md found
  - Skips plans where Requires human review is YES
  - Skips plans where Plan status is already REVIEW_COMPLETE unless --force
"""

import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")
PROJECT_ROOT = Path(_env_root).resolve() if _env_root else (SCRIPT_DIR / "../../../../../..").resolve()
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


from opencode_pipelines.core.runner import CommandRunner


def plan_field(key: str, plan: Path) -> str:
    if not plan.exists():
        return ""
    for line in plan.read_text(encoding="utf-8").splitlines():
        if key in line and ":" in line:
            _, _, value = line.partition(":")
            return value.strip().strip("`").strip("*").strip()
    return ""


def main(runner: CommandRunner | None = None) -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("directory")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    directory = Path(args.directory)
    if not directory.is_dir():
        print(f"Error: '{directory}' is not a directory")
        sys.exit(1)

    plans = sorted(directory.rglob("*.testing-plan.md"))
    if not plans:
        print(f"No testing plan files found in '{directory}'")
        sys.exit(0)

    print(f"Found {len(plans)} plan(s) in '{directory}'\n")

    reviewed = skipped = errors = 0
    exit_code = 0
    needs_attention = []

    for plan in plans:
        plan_status = plan_field("Plan status", plan)
        human_review = plan_field("Requires human review", plan)
        source_file = Path(str(plan).replace(".testing-plan.md", ".php"))

        if human_review == "YES":
            print(f"⛔  Skipping (requires human review): {plan}")
            needs_attention.append(f"{plan} (human review required)")
            skipped += 1
            continue

        if plan_status in ("REVIEW_COMPLETE", "REVIEW_COMPLETE_AGAIN") and not args.force:
            print(f"✅  Skipping (already reviewed): {plan}")
            skipped += 1
            continue

        print(f"🔄  Reviewing: {plan}")
        ec = runner.run_oc("qa-reviewer", f"your file is: {source_file}, plan is: {plan}")
        if ec == 0:
            reviewed += 1
        else:
            print(f"    ⚠️  Reviewer failed for {plan}")
            errors += 1
            exit_code = 1

        print()

    print("─────────────────────────────────")
    print("Done.")
    print(f"  Reviewed: {reviewed}")
    print(f"  Skipped:  {skipped}")
    print(f"  Errors:   {errors}")

    if errors > 0:
        print("\n⚠️  Files require attention. Check output above.")

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
