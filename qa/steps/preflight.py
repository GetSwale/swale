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


def err(msg: str) -> None:
    print(f"⛔  {msg}", file=sys.stderr)


def ok(msg: str) -> None:
    print(f"✅  {msg}")


def main() -> None:
    # docker
    if not shutil.which("docker"):
        err("docker is not installed or not on PATH")
        sys.exit(1)

    # ddev
    if not shutil.which("ddev"):
        err("ddev is not installed or not on PATH")
        sys.exit(1)

    # ddev running?
    result = subprocess.run(
        ["ddev", "status", "--json-output"],
        capture_output=True, text=True,
    )
    try:
        status = json.loads(result.stdout).get("raw", {}).get("status", "")
    except (json.JSONDecodeError, AttributeError):
        status = ""

    if status != "running":
        err("ddev project is not running. Start it first (e.g. 'ddev start'), then rerun.")
        sys.exit(1)

    # phpunit presence inside container
    result = subprocess.run(
        ["ddev", "exec", "test", "-x", "vendor/bin/phpunit"],
        capture_output=True,
    )
    if result.returncode != 0:
        err("vendor/bin/phpunit not found or not executable inside ddev container")
        sys.exit(1)

    ok("Preflight checks passed (docker + ddev running + phpunit available).")


if __name__ == "__main__":
    main()
