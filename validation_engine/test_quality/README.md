# Test Quality Module - Anti-Pattern Detection

## Overview

The test quality module provides AST-based analysis of test code to detect common lazy testing patterns and anti-patterns. It scans Python test files for 10 specific patterns that indicate insufficient test coverage or poor test design, helping maintain high-quality test suites across the codebase.

**Key Features:**
- AST-based detection: No regex parsing - accurate identification via Python's ast module
- 10 lazy patterns detected with severity levels
- Directory scanning: Recursively find and analyze all test files
- NamedTuple results: Structured output for easy processing

## Quick Start

### CLI: Scan Directory for Test Anti-Patterns
```bash
ddev exec "python3 -c \"\
from pathlib import Path\
from opencode_pipelines.validation_engine.test_quality.lazy_tests import detect_in_directory\
result = detect_in_directory(Path('src/opencode_pipelines'))\
if not result.passed:\
    print(f'Found {result.total_issues} test anti-patterns')\
    for issue in result.issues:\
        print(f'{issue.file_path}:{issue.line_number}: {issue.description}')\
else:\
    print('No test anti-patterns found')\
\""
```

### Python: Basic Detection Workflow
```python
from pathlib import Path
from opencode_pipelines.validation_engine.test_quality.lazy_tests import detect_in_directory

result = detect_in_directory(Path("src/opencode_pipelines"))

if not result.passed:
    print(f"Found {result.total_issues} issues:")
    for issue in result.issues:
        print(f"{issue.file_path}:{issue.line_number}: {issue.description}")
else:
    print("All tests pass quality checks!")
```

### Python: Validate Test File Imports
```python
from pathlib import Path
from opencode_pipelines.validation_engine.test_quality.imports import validate_test_file

passed, error = validate_test_file(Path("src/opencode_pipelines/core/tests/test_example.py"))
if passed:
    print("Import validation passed")
else:
    print(f"Import error: {error}")
```

## Architecture Diagram - Internal Structure

```
┌─────────────────────────────────────────────────────────────┐
│                 Test Quality Module Structure                │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  lazy_tests.py                                               │
│         ↓                                                    │
│  detect_in_directory(Path)                                  │
│         ↓                                                    │
│  ┌──────────────────┐   ┌──────────────────┐               │
│  │ scan_for_test_... │ → │ list[Path]      │               │
│  │ files()           │   │ (recursive)     │               │
│  └──────────────────┘   └──────────────────┘               │
│         ↓                                                    │
│  analyze_test_file(Path)                                    │
│         ↓                                                    │
│  analyze_test_function(func_node, test_path)                │
│         ↓                                                    │
│  Detection of 10 lazy patterns → list[TestIssue]            │
│                                                              │
│  imports.py                                                  │
│         ↓                                                    │
│  validate_test_file(Path)                                   │
│         ↓                                                    │
│  AST-based import validation                                │
│         ↓                                                    │
│  (bool, str | None) → (passed, error_message)               │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Detected Patterns - The 10 Lazy Test Patterns

| Pattern | Description | Severity | Example |
|---------|-------------|----------|---------|
| **metadata_only** | Checks metadata without function calls | MEDIUM | `assert class.attr == value` but no method invocations |
| **uninvoked_mocks** | Mock created but never used | HIGH | `mock = MagicMock()` but mock never called in test |
| **hasattr_workaround** | Uses hasattr() as type workaround (policy violation) | ERROR | `if hasattr(obj, 'attr'):` instead of proper typing |
| **none_context** | PipelineContext with None values | MEDIUM | Sets context fields to None without exercising code |
| **no_function_called** | Test sets up but doesn't exercise code | HIGH | Creates objects but never calls methods |
| **static_only** | Only asserts on static/initial values | LOW | Asserts default values without testing behavior |
| **pass_only** | Test body contains only 'pass' | ERROR | `def test_something(): pass` |
| **empty_assertions** | Setup without assertions | MEDIUM | Creates objects but no assertions at all |
| **constant_assertion** | Asserts True/False constants | LOW | `assert True`, `assert False` |
| **constant_comparison** | Compares constant values (assert 1 == 1) | LOW | `assert 5 == 5` |

## Component Reference Table

| Function | Purpose | Returns |
|----------|---------|---------|
| `detect_in_directory(target_path)` | Scans directory for test anti-patterns | `DetectionResult` named tuple |
| `analyze_test_file(test_path)` | Analyzes single test file for patterns | `list[TestIssue]` |
| `analyze_test_function(test_path, func_node)` | Detects 10 lazy patterns in function via AST | `list[TestIssue]` |
| `validate_test_file(test_path)` | Validates single file imports | `(bool, str \| None)` tuple |
| `scan_for_test_files(root_path)` | Recursively discovers test files | `list[Path]` |

## Data Structures

### TestIssue (NamedTuple)
```python
@dataclass(frozen=False)
class TestIssue:
    file_path: Path
    line_number: int
    description: str
    pattern_type: str  # One of the 10 patterns above
```

### DetectionResult (NamedTuple)
```python
@dataclass(frozen=False)
class DetectionResult:
    passed: bool  # True if no issues found
    total_issues: int
    issues: list[TestIssue]
```

## Testing Reference

```bash
# Run all test_quality module tests
cd .opencode/pipelines && python -m pytest src/opencode_pipelines/validation_engine/test_quality/tests/ -v --tb=short

# Test coverage: 2 test files covering lazy pattern detection (10 patterns), import validation
```

## Agent Instructions

### Understanding Detection Patterns

The `analyze_test_function()` function uses AST analysis to detect each of the 10 lazy patterns. When analyzing violations, understand that:

- Each pattern has a specific detection logic via ast module traversal
- Severity levels guide prioritization (ERROR > HIGH > MEDIUM > LOW)
- Multiple issues can be detected in a single test file

### Discovery Pattern

```python
# Use pipeline-api-ast-inventory skill to understand API surface first
task(description="Get test_quality module structure", 
     prompt="/workspace/.opencode/pipelines/src/opencode_pipelines/validation_engine/test_quality",
     subagent_type="pipeline-api-ast-inventory")
```

## Integration Examples

### Pre-commit Test Quality Check
Add this to `.git/hooks/pre-commit` to prevent lazy tests from being committed:

```bash
#!/bin/bash
# Scan test directory for anti-patterns before commit
ddev exec "python3 -c \"\
from pathlib import Path\
from opencode_pipelines.validation_engine.test_quality.lazy_tests import detect_in_directory\
result = detect_in_directory(Path('src/opencode_pipelines'))\nerrors = [i for i in result.issues if 'hasattr_workaround' in i.pattern_type or i.pattern_type == 'pass_only']\nif errors:\n    print(f'ERROR: {len(errors)} critical anti-patterns found')\n    for e in errors: print(f'{e.file_path}:{e.line_number}: {e.description}')\n    exit(1)\nprint('Test quality check passed')\n\""
```

### CI/CD Integration - Report Mode
Run test quality checks as part of CI without blocking (report only):

```bash
ddev exec "python3 -c \"\
from pathlib import Path\
from opencode_pipelines.validation_engine.test_quality.lazy_tests import detect_in_directory\
result = detect_in_directory(Path('src/opencode_pipelines'))\nif result.total_issues > 0:\n    print(f'WARNING: {result.total_issues} test anti-patterns detected')\n    for issue in result.issues[:10]:  # Report first 10\n        print(f'{issue.file_path}:{issue.line_number}: [{issue.pattern_type}] {issue.description}')\nelse:\n    print('All tests pass quality checks!')\n\""
```

### Generate Test Quality Report for PR Review
Create a report to attach to pull requests:

```python
from pathlib import Path
from opencode_pipelines.validation_engine.test_quality.lazy_tests import detect_in_directory
import markdown

result = detect_in_directory(Path("src/opencode_pipelines"))

# Generate markdown report
report = f"""# Test Quality Report

**Scanned:** {result.total_issues} issues found across test files

## Issues by Pattern Type

| Pattern | Count | Severity |
|---------|-------|----------|
"""

pattern_counts: dict[str, int] = {}
for issue in result.issues:
    pattern_counts[issue.pattern_type] = pattern_counts.get(issue.pattern_type, 0) + 1

for pattern, count in sorted(pattern_counts.items(), key=lambda x: -x[1]):
    report += f"| {pattern} | {count} | MEDIUM |\n"

report += f"""
## Detailed Issues

"""
for issue in result.issues[:50]:  # Limit to first 50
    report += f"- `{issue.file_path}:{issue.line_number}`: {issue.description}\n"

# Save to file for PR attachment
with open(".opencode/data/test_quality_report.md", "w") as f:
    f.write(report)

print(f"Report saved to test_quality_report.md ({result.total_issues} issues)")
```

### Custom Pattern Detection
Extend detection with your own patterns:

```python
from pathlib import Path
import ast
from opencode_pipelines.validation_engine.test_quality.lazy_tests import analyze_test_function

def detect_custom_pattern(test_path: Path, func_node: ast.FunctionDef) -> list[str]:
    """Detect custom anti-patterns specific to your project."""
    issues = []
    
    # Example: Detect tests that skip important setup steps
    for stmt in func_node.body:
        if isinstance(stmt, ast.If):
            # Check if test skips validation step
            if hasattr(stmt.test, 'attr') and stmt.test.attr == 'skip_validation':
                issues.append("Test skips validation step")
    
    return issues

# Use with existing detection
tree = ast.parse(test_path.read_text())
for node in ast.walk(tree):
    if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'):
        custom_issues = detect_custom_pattern(test_path, node)
        if custom_issues:
            print(f"Custom issues in {node.name}: {custom_issues}")
```