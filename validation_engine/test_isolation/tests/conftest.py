"""Test fixtures for validation_engine test_isolation module."""

from pathlib import Path
import pytest


@pytest.fixture
def fixture_with_yielding_tempdir(tmp_path: Path) -> Path:
    """Create a test file with yielding TemporaryDirectory pattern."""
    code = '''
import pytest
from pathlib import Path
import tempfile

@pytest.fixture
def isolated_temp_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)
'''
    
    test_file = tmp_path / "test_fixture.py"
    test_file.write_text(code)
    return test_file


@pytest.fixture
def fixture_with_module_level_patch(tmp_path: Path) -> Path:
    """Create a test file with module-level patch decorator."""
    code = '''
from unittest.mock import patch

@patch('mymodule.SomeClass.method')
def test_first(mock_method):
    pass
'''
    
    test_file = tmp_path / "test_module.py"
    test_file.write_text(code)
    return test_file


@pytest.fixture
def safe_fixture_file(tmp_path: Path) -> Path:
    """Create a test file with safe fixture patterns."""
    code = '''
import pytest

@pytest.fixture
def sample_data():
    return {"key": "value"}

@pytest.fixture
def another_safe_fixture():
    return [1, 2, 3]
'''
    
    test_file = tmp_path / "test_safe.py"
    test_file.write_text(code)
    return test_file


@pytest.fixture
def mixed_fixture_files(tmp_path: Path) -> list[Path]:
    """Create multiple fixture files with mix of safe and unsafe patterns."""
    # Unsafe file 1
    unsafe1 = tmp_path / "test_unsafe1.py"
    unsafe1.write_text('''
import pytest
from pathlib import Path
import tempfile

@pytest.fixture
def temp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)
''')
    
    # Safe file
    safe = tmp_path / "test_safe.py"
    safe.write_text('''
import pytest

@pytest.fixture
def sample_data():
    return {"key": "value"}
''')
    
    # Unsafe file 2
    unsafe2 = tmp_path / "test_unsafe2.py"
    unsafe2.write_text('''
import pytest
from pathlib import Path
import tempfile

@pytest.fixture
def isolated_temp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)
''')
    
    return [unsafe1, safe, unsafe2]


@pytest.fixture
def validator_with_files(mixed_fixture_files: list[Path]) -> "FixtureIsolationValidatorCLI":
    """Create a FixtureIsolationValidator with sample files."""
    from opencode_pipelines.validation_engine.test_isolation import (
        FixtureIsolationValidatorCLI
    )
    
    project_root = mixed_fixture_files[0].parent
    validator = FixtureIsolationValidatorCLI(str(project_root))
    return validator


@pytest.fixture
def sample_violation() -> "FixtureViolation":
    """Create a sample fixture violation for testing."""
    from opencode_pipelines.validation_engine.test_isolation import (
        FixtureViolation
    )
    
    return FixtureViolation(
        file_path="test.py",
        line_number=10,
        violation_type="yielding_temp_dir",
        fixture_name="temp_dir",
        code_snippet="@pytest.fixture\ndef temp_dir():...",
        description="Fixture yields TemporaryDirectory",
        recommendation="Move into test function body"
    )