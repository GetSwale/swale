#!/usr/bin/env python3
"""
run_tests.py

Runs the full Python unit test suite.

Usage:
  python3 run_tests.py       # all tests
  python3 run_tests.py -v    # verbose

LIBRARY UPGRADE NOTE: Replace with pytest once available:
  pip install pytest
  pytest tests/ -v
  pytest tests/ -v --cov=src/opencode_pipelines
"""

import sys
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Legacy locations (standalone scripts — imported by current unit tests)
# (Deprioritised once fully migrated to src layout)
sys.path.insert(0, str(ROOT / "qa/scripts"))
sys.path.insert(0, str(ROOT / "qa/scripts/steps"))
sys.path.insert(0, str((ROOT / "../bin").resolve()))  # oc_run.py

# New package location (Phase 2 — also resolvable via pip install -e .)
sys.path.insert(0, str(ROOT / "src"))
# Allow tests to resolve .conftest and other local test modules
sys.path.insert(0, str(ROOT / "tests"))

def run_pytest():
    # Try running pytest via subprocess to ensure PYTHONPATH is respected
    env = os.environ.copy()
    env["PYTHONPATH"] = ":".join(sys.path)
    try:
        # Check if pytest is available
        subprocess.run(["pytest", "--version"], capture_output=True, check=True)
        print("Running tests with pytest...")
        result = subprocess.run(["pytest", "tests/", "-v"], env=env)
        return result.returncode == 0
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None

if __name__ == "__main__":
    import os

    # Try pytest first
    pytest_success = run_pytest()
    if pytest_success is not None:
        sys.exit(0 if pytest_success else 1)

    # Fallback to unittest
    print("pytest not found, falling back to unittest...")
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), pattern="test_*.py", top_level_dir=str(ROOT))
    verbosity = 2 if "-v" in sys.argv else 1
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
