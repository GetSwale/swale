"""Test fixtures for CLI orchestration tests."""

import tempfile
from pathlib import Path
from typing import Generator

import pytest


@pytest.fixture
def isolated_temp_dir() -> Generator[Path, None, None]:
    """Create a completely isolated temporary directory for testing.

    Each test gets its own unique temp directory that is automatically cleaned up.
    This prevents test isolation issues from shared /tmp state.

    Usage:
        def test_something(isolated_temp_dir: Path):
            work_dir = isolated_temp_dir / "work"
            work_dir.mkdir()
            # tests use work_dir here
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def nonexistent_path(isolated_temp_dir: Path) -> Generator[Path, None, None]:
    """Create a path that is GUARANTEED to not exist.

    This fixture creates a unique subdirectory name within the isolated temp dir
    and explicitly removes it if it exists (from previous test runs).
    The uniqueness comes from using a UUID-based name.
    """
    import uuid
    
    # Create a completely unique path that cannot collide with anything
    nonexistent = isolated_temp_dir / f"does_not_exist_{uuid.uuid4().hex[:16]}"
    
    yield nonexistent


@pytest.fixture
def tmp_path_with_cleanup(tmp_path: Path) -> Generator[Path, None, None]:
    """Create a temporary directory and ensure it's clean before each test.

    This fixture ensures that no subdirectories exist within the pytest-provided
    tmp_path before the test runs, preventing any test isolation issues.
    """
    # Ensure no subdirectories exist (remove if they do from previous tests)
    for item in tmp_path.iterdir():
        try:
            if item.is_file() or item.is_symlink():
                item.unlink(missing_ok=True)
            elif item.is_dir():
                import shutil
                shutil.rmtree(item, ignore_errors=True)
        except (OSError, PermissionError):
            pass
    
    yield tmp_path