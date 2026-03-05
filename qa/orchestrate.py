#!/usr/bin/env python3
"""
qa_orchestrate.py

Runs the QA pipeline for a single PHP file or all PHP files in a directory.

Usage:
  python3 qa_orchestrate.py <path/to/ClassName.php> [options]
  python3 qa_orchestrate.py <directory> [options]

Options:
  --max-loops N               Total loops for summary display (default: 4)
  --strategic-max-loops N     Max strategic loops (default: 2)
  --tactical-max-loops N      Max tactical retries per strategic loop (default: 3)
  --start-at N                Skip to step N (0–5)
  --force                     Force execution even if plan is complete
"""

import os
from pathlib import Path
import sys

from opencode_pipelines.core.cli import PipelineArgs, parse_pipeline_args
from opencode_pipelines.core.runner import CommandRunner

# Resolve PROJECT_ROOT:
# Since this file is in .opencode/pipelines/src/opencode_pipelines/qa/orchestrate.py
# The project root is 5 levels up.
SCRIPT_DIR = Path(__file__).resolve().parent
_env_root = os.environ.get("QA_PROJECT_ROOT")

if _env_root:
    PROJECT_ROOT = Path(_env_root).resolve()
else:
    # Check for ddev environment
    if Path("/workspace").exists() and (Path("/workspace") / "web").exists():
        PROJECT_ROOT = Path("/workspace")
    elif Path("/var/www/html").exists() and (Path("/var/www/html") / "web").exists():
        PROJECT_ROOT = Path("/var/www/html")
    else:
        PROJECT_ROOT = (SCRIPT_DIR / "../../../../..").resolve()

OC_RUN = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


def get_oc_run_path(project_root: Path) -> Path:
    """Resolve oc-run.sh path, allowing for environment override or fallback."""
    env_path = os.environ.get("QA_OC_RUN_PATH")
    if env_path:
        return Path(env_path).resolve()
    return project_root / ".opencode/bin/oc-run.sh"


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


def run_file_pipeline(php_file: Path, args: PipelineArgs, runner: CommandRunner) -> int:
    # Use python3 -u for unbuffered output to avoid stair-stepping
    cmd = [
        "python3",
        "-u",
        "-m",
        "opencode_pipelines.qa.orchestrate_file",
        str(php_file),
        "--strategic-max-loops",
        str(args.strategic_max_loops),
        "--tactical-max-loops",
        str(args.tactical_max_loops),
    ]
    if args.start_at is not None:
        cmd.extend(["--start-at", str(args.start_at)])
    if args.force:
        cmd.append("--force")

    return runner.run(cmd)


def main(runner: CommandRunner | None = None) -> None:
    args = parse_pipeline_args()
    if args.pipeline is None:
        args.pipeline = "qa"

    if runner is None:
        runner = CommandRunner(PROJECT_ROOT, get_oc_run_path(PROJECT_ROOT))

    target = (runner.project_root / args.target).resolve()

    if target.is_file():
        sys.exit(run_file_pipeline(target, args, runner))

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
                ec = run_file_pipeline(php_file, args, runner)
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
