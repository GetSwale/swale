#!/usr/bin/env python3
"""
qa_plan.py

Generates testing plans for all PHP files in a directory (or a single file).

Plans are stored under:
  .opencode/pipelines/qa/data/test-plans/<project-relative-path>.testing-plan.md

Usage:
  python3 qa_plan.py <path/to/ClassName.php|directory>
"""

import os
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")
PROJECT_ROOT = Path(_env_root).resolve() if _env_root else (SCRIPT_DIR / "../../../../../..").resolve()
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"

PHP_EXCLUDE = {"tests", "Tests", "vendor", "node_modules", ".opencode"}


from opencode_pipelines.core.runner import CommandRunner, DATA_ROOT, translate_args

def emit_plan_for_file(php_file: Path, runner: CommandRunner) -> None:
    plan_dir = DATA_ROOT / "test-plans"
    # Mirror bash: strip PROJECT_ROOT prefix; fall back to full path if outside
    try:
        rel = php_file.relative_to(runner.project_root)
        rel_str = str(rel)
    except ValueError:
        rel_str = str(php_file).lstrip("/")
    rel_noext = rel_str.removesuffix(".php")
    plan = plan_dir / f"{rel_noext}.testing-plan.md"
    plan.parent.mkdir(parents=True, exist_ok=True)

    if plan.exists():
        print(f"✅  Plan exists: {rel_noext}.testing-plan.md")
        return

    print(f"📋  Planning: {rel_str}")
    prompt = f"your file is: {php_file}, plan output path: {plan}"
    translated_prompt = translate_args([prompt], runner.project_root)[0]
    runner.run_oc("qa-planner", translated_prompt)


def find_php_files(directory: Path) -> list[Path]:
    results = []
    for f in sorted(directory.rglob("*.php")):
        if any(part in PHP_EXCLUDE for part in f.parts):
            continue
        results.append(f)
    return results


def main(runner: CommandRunner | None = None) -> None:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("target")
    args = parser.parse_args()

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    target = (runner.project_root / args.target).resolve()

    if target.is_file():
        emit_plan_for_file(target, runner)
        return

    if target.is_dir():
        for f in find_php_files(target):
            emit_plan_for_file(f, runner)
        return

    print(f"Error: '{target}' is not a file or directory", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
