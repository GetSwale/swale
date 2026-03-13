"""Test fixtures for validation_engine race_safety module."""

from pathlib import Path
import pytest


@pytest.fixture
def sample_python_file(tmp_path: Path) -> Path:
    """Create a sample Python file with LBYL pattern."""
    code = '''
from pathlib import Path

def read_file(path: Path) -> str | None:
    if not path.exists():
        return None
    return path.read_text()
'''
    
    test_file = tmp_path / "sample.py"
    test_file.write_text(code)
    return test_file


@pytest.fixture
def safe_python_file(tmp_path: Path) -> Path:
    """Create a sample Python file with EAFY pattern."""
    code = '''
from pathlib import Path

def read_file(path: Path) -> str | None:
    try:
        return path.read_text()
    except FileNotFoundError:
        return None
'''
    
    test_file = tmp_path / "safe.py"
    test_file.write_text(code)
    return test_file


@pytest.fixture
def mixed_python_files(tmp_path: Path) -> list[Path]:
    """Create multiple Python files with mix of safe and unsafe patterns."""
    # Unsafe file 1
    unsafe1 = tmp_path / "unsafe1.py"
    unsafe1.write_text('''
from pathlib import Path

def check_file(path: Path):
    if path.exists():
        return path.read_text()
''')
    
    # Safe file
    safe = tmp_path / "safe.py"
    safe.write_text('''
from pathlib import Path

def read_file(path: Path):
    try:
        return path.read_text()
    except FileNotFoundError:
        pass
''')
    
    # Unsafe file 2 (is_dir check)
    unsafe2 = tmp_path / "unsafe2.py"
    unsafe2.write_text('''
from pathlib import Path

def ensure_dir(path: Path):
    if not path.is_dir():
        path.mkdir(parents=True)
''')
    
    return [unsafe1, safe, unsafe2]


@pytest.fixture
def detector_with_files(mixed_python_files: list[Path]) -> "RaceConditionDetector":
    """Create a RaceConditionDetector with sample files."""
    from opencode_pipelines.validation_engine.race_safety import RaceConditionDetector
    
    # Create temporary pipelines directory for testing
    test_pipelines_dir = mixed_python_files[0].parent / "opencode_pipelines"
    test_pipelines_dir.mkdir(exist_ok=True)
    
    detector = RaceConditionDetector(pipelines_dir=test_pipelines_dir)
    return detector