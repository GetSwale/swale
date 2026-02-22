#!/usr/bin/env python3
"""
qa_orchestrate.py

Runs the QA pipeline for a single PHP file or all PHP files in a directory.

Usage:
  python3 qa_orchestrate.py <path/to/ClassName.php> [--max-loops N]
  python3 qa_orchestrate.py <directory> [--max-loops N]
"""

import argparse
import os
import sys
from pathlib import Path
from opencode_pipelines.core.runner import CommandRunner

SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")
PROJECT_ROOT = Path(_env_root).resolve() if _env_root else (SCRIPT_DIR / "../../../../..").resolve()
OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


PHP_EXCLUDE = {"tests", "Tests", "vendor", "node_modules", ".opencode"}


def find_php_files(directory: Path) -> list[Path]:
    """Find all non-test PHP files under a directory, sorted."""
    results = []
    for f in sorted(directory.rglob("*.php")):
        parts = set(f.parts)
        if parts & PHP_EXCLUDE:
            continue
        results.append(f)
    return results


def run_file_pipeline(php_file: Path, max_loops: int, runner: CommandRunner) -> int:
    return runner.run(
        [
            "python3",
            "-m", "opencode_pipelines.qa.orchestrate_file",
            str(php_file),
            "--max-loops", str(max_loops),
        ]
    )


def main(runner: CommandRunner | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run QA pipeline for a PHP file or directory."
    )
    parser.add_argument("target", help="PHP file or directory")
    parser.add_argument("--max-loops", type=int, default=4)
    args = parser.parse_args()

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    target = (runner.project_root / args.target).resolve()

    if target.is_file():
        sys.exit(run_file_pipeline(target, args.max_loops, runner))

    if target.is_dir():
        # Start persistent opencode server for multi-file runs
        runner.run(["bash", str(runner.oc_run_path), "__serve__"])
        server_stopped = False

        def stop_server() -> None:
            nonlocal server_stopped
            if not server_stopped:
                runner.run(["bash", str(runner.oc_run_path), "__stop__"])
                server_stopped = True

        try:
            files = find_php_files(target)

            if not files:
                print(f"No PHP files found in '{target}'")
                stop_server()
                sys.exit(0)

            print(f"Found {len(files)} PHP file(s) in '{target}'\n")

            errors = 0
            for php_file in files:
                ec = run_file_pipeline(php_file, args.max_loops, runner)
                if ec != 0:
                    errors += 1
                    print(f"\n⚠️  Pipeline failed for: {php_file}\n")
        finally:
            stop_server()

        if errors:
            print(f"⚠️  {errors} file(s) failed.")
            sys.exit(1)

        print("✅  All files passed.")
        sys.exit(0)

    print(f"Error: '{target}' is not a file or directory", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
