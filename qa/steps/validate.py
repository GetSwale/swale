#!/usr/bin/env python3
"""
qa_validate.py

Loops over all ClassName.testing-plan.md files in a directory and validates
implemented tests.

Usage:
  python3 qa_validate.py <directory>

Only runs on plans where Implementation status is COMPLETE and Validation
status is not ALL_PASSED. Skips plans where Requires human review is YES.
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
from opencode_pipelines.core.plan import PlanFile, Status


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

    validated = skipped = errors = 0
    exit_code = 0
    needs_attention = []

    for plan in plans:
        pf = PlanFile(plan)
        state = pf.read_state()

        if state.requires_human_review:
            print(f"⛔  Skipping (requires human review): {plan}")
            skipped += 1
            continue

        if state.validation_status == Status.ALL_PASSED:
            print(f"✅  Skipping (already validated): {plan}")
            skipped += 1
            continue

        if state.implementation_status != Status.COMPLETE:
            print(f"⏳  Skipping (not yet implemented): {plan}")
            skipped += 1
            continue

        print(f"🔍  Validating: {plan}")
        ec = runner.run_oc("qa-validator", f"your plan is: {plan}")
        if ec == 0:
            validated += 1
            state_after = pf.read_state()
            if state_after.validation_status != Status.ALL_PASSED:
                needs_attention.append(f"{plan} ({state_after.validation_status.value if state_after.validation_status else 'UNKNOWN'})")
        else:
            print(f"    ⚠️  Validator failed for {plan}")
            errors += 1
            exit_code = 1

        print()

    print("─────────────────────────────────")
    print("Done.")
    print(f"  Validated: {validated}")
    print(f"  Skipped:   {skipped}")
    print(f"  Errors:    {errors}")

    if needs_attention or errors > 0:
        print("\n⚠️  Plans requiring attention:")
        for item in needs_attention:
            print(f"  - {item}")

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
