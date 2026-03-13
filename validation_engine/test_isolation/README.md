# Test Isolation Validation

Validates pytest fixtures follow safe isolation patterns and don't introduce race conditions.

## Overview

The `test_isolation` module uses AST analysis to detect unsafe fixture patterns that can cause test flakiness through:

- **Fixture Pollution**: Shared mutable state between tests
- **TOCTOU Bugs**: Temp file paths yielded from fixtures
- **Scope Leaks**: Module-level patches affecting unrelated tests

## Architecture

```
test_isolation/
├── README.md              ← This file
├── __init__.py
└── fixture_isolation_validator.py  # Main validation logic
    ├── FixtureViolation     # Dataclass for violations
    ├── ValidationResult     # Aggregated results  
    ├── FixtureIsolationValidator  # AST visitor class
    └── FixtureIsolationValidatorCLI  # CLI interface
```

## Violation Types

| Type | Description | Severity | Fix |
|------|-------------|----------|-----|
| `yielding_temp_dir` | Fixture yields TemporaryDirectory or isolated path | HIGH | Move into test function body |
| `module_level_patch` | @patch decorator at module/class level | MEDIUM | Use context manager in test |

## Usage

### As a Module

```python
from opencode_pipelines.validation_engine.test_isolation import (
    FixtureIsolationValidatorCLI, 
    ValidationResult
)

# Validate all test files
validator = FixtureIsolationValidatorCLI()
result: ValidationResult = validator.validate_directory()

if result.has_violations:
    print(f"Found {result.total_violations_found} violations")
    for v in result.violations:
        print(f"{v.file_path}:{v.line_number} - {v.fixture_name}")
```

### Command Line

```bash
# Basic validation
ddev exec "python3 -m opencode_pipelines.validation_engine.test_isolation"

# Generate report  
ddev exec "python3 src/opencode_pipelines/validation_engine/fixture_isolation_validator.py --report /workspace/tmp/fixture_report.md"
```

## Safe Fixture Patterns

### ❌ Bad (Yielding Temp Dir)

```python
import pytest
from pathlib import Path
import tempfile

@pytest.fixture
def isolated_temp_dir():
    # TOCTOU vulnerability: path exists when yielded, but could change
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)

def test_something(isolated_temp_dir):
    # Race condition possible if something deletes the dir between yields
    pass
```

### ✅ Good (Inline Context Manager)

```python
import pytest
from pathlib import Path
import tempfile

def test_something():
    # Safe: temp dir created and destroyed within test scope
    with tempfile.TemporaryDirectory() as tmpdir:
        work_dir = Path(tmpdir)
        # Use work_dir here - guaranteed to exist for duration of block
        pass
```

### ❌ Bad (Module-Level Patch)

```python
from unittest.mock import patch
import pytest

@patch('mymodule.SomeClass.method')  # Affects ALL tests in module!
def test_first(mock_method):
    pass

def test_second():  # mock_method still patched!
    pass
```

### ✅ Good (Inline Patch)

```python
from unittest.mock import patch
import pytest

def test_first():
    with patch('mymodule.SomeClass.method') as mock_method:
        pass

def test_second():
    # No leakage - patch was context-managed
    pass
```

## Integration

This module is used by:

- `run_full_suite.sh` - Full regression test runner  
- CI/CD pipelines for pre-merge validation
- Test quality audits via `validation_engine.test_quality`

See [validation_engine README](../README.md) for complete architecture overview.