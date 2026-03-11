"""Test fixtures for CLI orchestration tests.

This module provides test fixtures that are imported from or re-exported
from core/tests/conftest.py to avoid duplication (DRY SOLID principle).
"""

from pathlib import Path


def test_tmp_path_with_cleanup(tmp_path: Path) -> None:
    """Helper fixture pattern - use tmp_path directly for cleanup needs.

    This demonstrates the pattern for ensuring clean state in tests that need
    to work with pytest's built-in tmp_path fixture and ensure no subdirectories exist.

    Usage:
        def test_something(tmp_path: Path):
            # Ensure tmp_path is clean before use
            for item in tmp_path.iterdir():
                if item.is_file() or item.is_symlink():
                    item.unlink(missing_ok=True)
                elif item.is_dir():
                    import shutil
                    shutil.rmtree(item, ignore_errors=True)

    For guaranteed non-existent paths, create them inline using tmp_path / "unique_name".
    """
    pass
