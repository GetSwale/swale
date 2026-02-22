#!/usr/bin/env python3
"""
run_tests.py

Runs PHPUnit in a ddev project and writes logs/artifacts for the orchestrator.

It will:
  - infer the custom module root from a given source file path
  - run Unit tests (if present)
  - run Kernel tests (if present) with required SIMPLETEST_* env vars
  - write:
      <run-dir>/phpunit-unit.log
      <run-dir>/phpunit-kernel.log (if kernel tests run)
      <run-dir>/phpunit.exitcode (overall exit code)

Usage:
  python3 run_tests.py <absolute/source/file.php> <run-dir>
"""

import os
import re
import subprocess
import sys
from pathlib import Path


def run_ddev(cmd: list[str], log_file: Path) -> int:
    """Run a ddev command, tee output to log_file, return exit code."""
    with open(log_file, "w", encoding="utf-8") as fh:
        with subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        ) as proc:
            for line in proc.stdout:
                print(line, end="")
                fh.write(line)
            proc.wait()
            return proc.returncode


def main() -> None:
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <absolute/source/file.php> <run-dir>", file=sys.stderr)
        sys.exit(1)

    source_file = sys.argv[1]
    run_dir = Path(sys.argv[2])
    run_dir.mkdir(parents=True, exist_ok=True)

    # Infer module root from the source file path
    cwd = Path(os.environ.get("QA_PROJECT_ROOT", "")).resolve() if os.environ.get("QA_PROJECT_ROOT") else Path.cwd()
    module_root = ""
    m = re.search(r"(.*web/modules/custom/[^/]+)/.*", source_file)
    if m:
        absolute_module_root = m.group(1)
        try:
            module_root = str(Path(absolute_module_root).relative_to(cwd))
        except ValueError:
            module_root = absolute_module_root.lstrip("/")
    else:
        print(f"⛔  Could not infer module root from: {source_file}", file=sys.stderr)
        sys.exit(1)

    phpunit = "vendor/bin/phpunit"
    config = "web/core/phpunit.xml.dist"
    unit_dir = module_root + "/tests/src/Unit"
    kernel_dir = module_root + "/tests/src/Kernel"

    overall_exit = 0

    print("──────────────────────────────────────")
    print("  Running tests via ddev")
    print(f"  Module root: {module_root}")
    print("──────────────────────────────────────\n")

    if (cwd / unit_dir).is_dir():
        print(f"▶ Unit tests: {unit_dir}")
        ec = run_ddev(
            ["ddev", "exec", phpunit, "-c", config, unit_dir],
            run_dir / "phpunit-unit.log",
        )
        if ec != 0:
            overall_exit = 1
    else:
        print(f"ℹ️  No Unit tests directory found at: {unit_dir}")

    if (cwd / kernel_dir).is_dir():
        print(f"\n▶ Kernel tests: {kernel_dir}")
        print("  (with SIMPLETEST_DB + SIMPLETEST_BASE_URL)")
        ec = run_ddev(
            [
                "ddev", "exec",
                f"SIMPLETEST_DB=mysql://db:db@db/db SIMPLETEST_BASE_URL=http://web "
                f"{phpunit} -c {config} {kernel_dir}",
            ],
            run_dir / "phpunit-kernel.log",
        )
        if ec != 0:
            overall_exit = 1
    else:
        print(f"\nℹ️  No Kernel tests directory found at: {kernel_dir}")

    (run_dir / "phpunit.exitcode").write_text(str(overall_exit))

    if overall_exit == 0:
        print("\n✅  Test run passed.")
    else:
        print(f"\n⛔  Test run failed. See logs in: {run_dir}")

    sys.exit(overall_exit)


if __name__ == "__main__":
    main()
