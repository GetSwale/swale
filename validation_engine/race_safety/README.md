# Race Safety Validation

Detects Look-Before-You-Leap (LBYL) patterns that could cause TOCTOU race conditions.

## Overview

The `race_safety` module scans Python code for unsafe file system operations where existence checks precede IO operations, creating time-of-check-to-time-of-use vulnerabilities.

## Architecture

```
race_safety/
├── README.md              ← This file
├── __init__.py
└── race_condition_detector.py  # Main detection logic
    ├── LBYLPattern        # Dataclass for detected patterns
    ├── DetectionResult    # Aggregated results
    └── RaceConditionDetector  # Core scanner class
```

## Detection Patterns

| Pattern Type | Regex Example | Risk Level | Recommended Fix |
|--------------|---------------|------------|-----------------|
| `negative_exists_check` | `if not path.exists():` | CRITICAL | Use try-except FileNotFoundError |
| `positive_exists_check` | `if path.exists():` | HIGH | Use `exist_ok=True` parameter |
| `negative_isdir_check` | `if not dir.is_dir():` | CRITICAL | Use EAFY pattern with mkdir() |
| `negative_isfile_check` | `if not file.is_file():` | CRITICAL | Use try-except FileNotFoundError |

## Usage

### As a Module

```python
from opencode_pipelines.validation_engine.race_safety import RaceConditionDetector, DetectionResult

# Scan pipelines directory
detector = RaceConditionDetector()
result: DetectionResult = detector.scan_directory()

if result.has_violations:
    print(f"Found {result.total_patterns_found} LBYL patterns")
    for pattern in result.patterns:
        print(f"{pattern.file_path}:{pattern.line_number}")
```

### Command Line

```bash
# Basic scan
ddev exec "python3 -m opencode_pipelines.validation_engine.race_safety"

# Generate report
ddev exec "python3 src/opencode_pipelines/validation_engine/race_condition_detector.py --report /workspace/tmp/race_report.md"
```

## EAFY vs LBYL Pattern

### ❌ Bad (LBYL - TOCTOU Vulnerable)

```python
from pathlib import Path

def read_file(path: Path) -> str | None:
    # Race condition: file could be deleted between check and open
    if path.exists():
        with open(path, 'r') as f:
            return f.read()
    return None
```

### ✅ Good (EAFY - Race Safe)

```python
from pathlib import Path

def read_file(path: Path) -> str | None:
    # Atomic operation - no race condition possible
    try:
        with open(path, 'r') as f:
            return f.read()
    except FileNotFoundError:
        return None
```

## Integration

This module is used by:

- `run_full_suite.sh` - Full regression test runner
- CI/CD pipelines for pre-commit validation
- Manual code review workflows

See [validation_engine README](../README.md) for complete architecture overview.