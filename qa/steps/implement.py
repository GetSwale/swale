#!/usr/bin/env python3
"""
qa_implement.py

Loops over all ClassName.testing-plan.md files in a directory and implements tests.

Usage:
  python3 qa_implement.py <directory>

Only runs on plans where Implementation status is NOT_STARTED or IN_PROGRESS.
Skips plans where Implementation status is COMPLETE or Requires human review is YES.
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

    implemented = skipped = errors = 0
    exit_code = 0
    needs_attention = []

    for plan in plans:
        impl_status = plan_field("Implementation status", plan)
        human_review = plan_field("Requires human review", plan)

        if human_review == "YES":
            print(f"⛔  Skipping (requires human review): {plan}")
            needs_attention.append(f"{plan} (human review required)")
            skipped += 1
            continue

        if impl_status in ("COMPLETE", "COMPLETE_AGAIN"):
            print(f"✅  Skipping (already complete): {plan}")
            skipped += 1
            continue

        print(f"🔨  Implementing: {plan}")
        ec = runner.run_oc("qa-implementer", f"your plan is: {plan}")
        if ec == 0:
            implemented += 1
        else:
            print(f"    ⚠️  Implementer failed for {plan}")
            errors += 1
            exit_code = 1

        print()

    print("─────────────────────────────────")
    print("Done.")
    print(f"  Implemented: {implemented}")
    print(f"  Skipped:     {skipped}")
    print(f"  Errors:      {errors}")

    if errors > 0:
        print("\n⚠️  Files require attention. Check output above.")

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
