# Blueprint Implementer

Blueprint-based implementation pipelines for automated code generation and refactoring.

## Overview

The `blueprint_implementer` module provides pipeline infrastructure for implementing design blueprints through AI-driven code generation. It orchestrates multi-step workflows that transform abstract specifications into concrete implementations.

## Directory Structure

```
blueprint_implementer/
├── README.md              ← This file
├── __init__.py
├── orchestrate.py         ← Entry point for blueprint processing
├── pipeline.py            ← Blueprint implementation pipeline definition
├── models/                ← Data models for blueprints and results
│   └── *.py
├── steps/                 ← Implementation steps
│   ├── *.py
│   └── README.md          ← Step documentation
├── validators/            ← Post-implementation validation
│   └── *.py
└── tests/                 ← Comprehensive test suite
    ├── test_*.py
    └── conftest.py
```

## Pipeline Architecture

### Core Components

| Component | Purpose | Key Files |
|-----------|---------|-----------|
| **Orchestrator** | Entry point and workflow coordination | `orchestrate.py` |
| **Pipeline Definition** | Step chain configuration | `pipeline.py` |
| **Steps** | Individual implementation phases | `steps/*.py` |
| **Validators** | Post-implementation checks | `validators/*.py` |

### Implementation Workflow

1. **Blueprint Parsing**: Extract requirements from blueprint specification
2. **Code Generation**: AI-driven implementation of specified features
3. **Validation**: Automated testing and quality checks
4. **Refinement**: Iterative improvement based on validation results

## Usage

### Running the Pipeline

```bash
# Basic usage
python3 -m opencode_pipelines.blueprint_implementer.orchestrate <blueprint-dir>

# With options
python3 -m opencode_pipelines.blueprint_implementer.orchestrate \
    --max-loops 5 \
    --start-at-step 2 \
    <blueprint-dir>
```

### Blueprint Structure

Blueprints should be organized as:

```
my-blueprint/
├── specification.md      ← Feature requirements and constraints
├── models/              ← Data model definitions (if applicable)
│   └── *.py
├── expected_tests/      ← Expected test coverage
│   └── *.py
└── config.yaml          ← Pipeline configuration overrides
```

## Step Reference

See [steps/README.md](./steps/README.md) for detailed step documentation including:

- Step descriptions and responsibilities
- Input/output contracts
- Configuration options
- Failure recovery behavior

## Validation Patterns

The `validators/` module provides post-implementation checks:

| Validator | Purpose |
|-----------|---------|
| **Syntax Validator** | Python syntax and import validation |
| **Type Checker** | MyPy compliance verification |
| **Test Coverage** | Required test presence validation |
| **API Consistency** | Interface contract adherence |

## Testing

```bash
# Run all blueprint implementer tests
ddev exec python3 -m pytest src/opencode_pipelines/blueprint_implementer/tests/ -v

# Run with coverage
ddev exec python3 -m pytest src/opencode_pipelines/blueprint_implementer/tests/ --cov=opencode_pipelines.blueprint_implementer
```

## Integration Points

### With QA Pipeline

Blueprint implementer can be invoked from the QA pipeline as a custom step for:

- Automated feature implementation from specifications
- Refactoring suggestions based on analysis results
- Test generation from requirement documents

See [QA Pipeline README](../qa/README.md) for integration patterns.

### With Validation Engine

Post-implementation validation uses `validation_engine` modules:

```python
from opencode_pipelines.validation_engine.mypy import MypyErrorTracker
from opencode_pipelines.validation_engine.test_quality import detect_in_directory

# Validate implementation quality
mypy_tracker = MypyErrorTracker(target_path)
errors = mypy_tracker.run_mypy()

# Check test quality
issues = detect_in_directory(tests_dir)
```

## Best Practices

1. **Blueprint Clarity**: Ensure specifications are unambiguous and complete before implementation
2. **Incremental Validation**: Run validators after each major step, not just at the end
3. **Test-First Approach**: Define expected tests in `expected_tests/` before running implementation
4. **Loop Limits**: Set reasonable max-loop values (5-10) to prevent infinite refinement cycles

## Type Safety

All blueprint implementer code follows strict typing:

- No `Any` types
- Full protocol abstractions for external dependencies
- TypedDict for configuration structures
- Zero type ignore suppressions

See [STYLE_GUIDE.md](../../pipelines/STYLE_GUIDE.md) for complete type policy.