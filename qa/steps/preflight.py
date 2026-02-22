#!/usr/bin/env python3
"""
qa_preflight.py

Verifies prerequisites for the QA pipeline without starting services.
- Requires: docker, ddev
- Requires: ddev project is running (will NOT start it)

Usage:
  python3 qa_preflight.py
"""

import json
import shutil
import subprocess
import sys
from opencode_pipelines.core.runner import CommandRunner


def err(msg: str) -> None:
    print(f"⛔  {msg}", file=sys.stderr)


def ok(msg: str) -> None:
    print(f"✅  {msg}")


def main(runner: CommandRunner | None = None) -> None:
    if runner is None:
        # Fallback for standalone execution if needed, but discouraged
        from pathlib import Path
        project_root = Path(os.environ.get("QA_PROJECT_ROOT", ".")).resolve()
        oc_run_path = project_root / ".opencode/bin/oc-run.sh"
        runner = CommandRunner(project_root, oc_run_path)

    # docker
    if not shutil.which("docker"):
        err("docker is not installed or not on PATH")
        sys.exit(1)

    # ddev
    if not shutil.which("ddev"):
        err("ddev is not installed or not on PATH")
        sys.exit(1)

    # ddev running?
    # Use runner to execute ddev status
    import subprocess
    result = subprocess.run(
        ["ddev", "status", "--json-output"],
        capture_output=True, text=True,
        cwd=runner.project_root,
    )
    try:
        status = json.loads(result.stdout).get("raw", {}).get("status", "")
    except (json.JSONDecodeError, AttributeError):
        status = ""

    if status != "running":
        err("ddev project is not running. Start it first (e.g. 'ddev start'), then rerun.")
        sys.exit(1)

    # phpunit presence inside container
    # Use runner to execute ddev exec
    ec = runner.run_ddev(["exec", "test", "-x", "vendor/bin/phpunit"])
    if ec != 0:
        err("vendor/bin/phpunit not found or not executable inside ddev container")
        sys.exit(1)

    ok("Preflight checks passed (docker + ddev running + phpunit available).")


if __name__ == "__main__":
    main()
