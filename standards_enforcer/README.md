# Standards Enforcer

Standards enforcement and validation pipelines for code quality assurance.

## Overview

The `standards_enforcer` module provides pipeline infrastructure for enforcing coding standards, architectural patterns, and quality requirements across Python codebases. It automates the detection of deviations from project standards and can suggest or apply fixes.

## Directory Structure

```
standards_enforcer/
├── README.md              ← This file
├── __init__.py
├── models.py              ← Data models for violations and enforcement rules
├── pipeline.py            ← Standards enforcement pipeline definition
└── steps/                 ← Enforcement steps
│   ├── *.py
│   └── README.md          ← Step documentation
└── tests/                 ← Test suite
    ├── test_*.py
    └── conftest.py
```

## Overview

The `standards_enforcer` module provides automated enforcement of coding standards and architectural patterns. It integrates with the validation engine to detect violations and suggests remediation actions.

## Pipeline Architecture

### Core Components

| Component | Purpose | Key Files |
|-----------|---------|-----------|
| **Pipeline Definition** | Standards enforcement workflow | `pipeline.py` |
| **Models** | Violation and rule data structures | `models.py` |
| **Steps** | Individual enforcement actions | `steps/*.py` |

### Enforcement Workflow

1. **Rule Loading**: Load standards rules from configuration or defaults
2. **Code Analysis**: Scan target codebase for violations
3. **Violation Classification**: Categorize by severity and type
4. **Remediation Suggestions**: Generate fix recommendations
5. **Report Generation**: Create structured violation reports

## Standards Categories

### Code Quality Standards

| Category | Checks Included |
|----------|-----------------|
| **Type Safety** | Missing annotations, Any types, suppressions |
| **Error Handling** | Bare except clauses, missing error handling |
| **File Operations** | Race conditions, improper cleanup |
| **Testing** | Missing tests, poor fixture isolation |

### Architectural Standards

| Category | Checks Included |
|----------|-----------------|
| **Module Organization** | Circular dependencies, proper separation |
| **API Design** | Protocol usage, interface consistency |
| **Pattern Adherence** | PipelineContext patterns, TypedDict usage |

## Usage

### Running the Pipeline

```bash
# Basic usage
python3 -m opencode_pipelines.standards_enforcer.pipeline <target-path>

# With custom rules
python3 -m opencode_pipelines.standards_enforcer.pipeline \
    --rules-config custom_rules.yaml \
    <target-path>

# Generate report only (no fixes)
python3 -m opencode_pipelines.standards_enforcer.pipeline \
    --report-only \
    <target-path>
```

### Configuration

Create a `standards_config.yaml` file:

```yaml
severity_threshold: HIGH  # CRITICAL, HIGH, MEDIUM, LOW
exclude_patterns:
  - "*/tests/*"
  - "*/migrations/*"
enforce_rules:
  - no_any_types
  - no_type_ignore
  - proper_error_handling
  - fixture_isolation
```

## Step Reference

See [steps/README.md](./steps/README.md) for detailed step documentation including:

- Individual standard checks
- Severity classification rules
- Remediation suggestion logic

## Integration with Validation Engine

The standards enforcer leverages `validation_engine` modules:

```python
from opencode_pipelines.validation_engine.mypy import MypyErrorTracker
from opencode_pipelines.validation_engine.audit import ComplianceAuditor
from opencode_pipelines.validation_engine.test_quality import detect_in_directory

# MyPy compliance check
mypy_errors = MypyErrorTracker(target_path).run_mypy()

# Spec compliance audit
violations = ComplianceAuditor(target_path).audit()

# Test quality analysis
test_issues = detect_in_directory(tests_dir)
```

## Testing

```bash
# Run all standards enforcer tests
ddev exec python3 -m pytest src/opencode_pipelines/standards_enforcer/tests/ -v

# Run with specific test class
ddev exec python3 -m pytest src/opencode_pipelines/standards_enforcer/tests/test_pipeline.py::TestPipeline -v
```

## Best Practices

1. **Define Clear Standards**: Document standards in `STANDARDS.md` files at module level
2. **Gradual Enforcement**: Start with LOW severity, gradually increase threshold
3. **Exclude Known Exceptions**: Use exclude_patterns for legacy code or third-party modules
4. **Review Before Apply**: Always review remediation suggestions before applying fixes

## Type Safety

All standards enforcer code follows strict typing:

- No `Any` types in violation models
- Full protocol abstractions for analysis plugins
- TypedDict for configuration structures
- Zero type ignore suppressions

See [STYLE_GUIDE.md](../../pipelines/STYLE_GUIDE.md) for complete type policy.

## Relationship to Other Modules

| Module | Purpose | Integration Point |
|--------|---------|-------------------|
| **Validation Engine** | Low-level validation tools | Standards enforcer uses audit, mypy, test_quality modules |
| **QA Pipeline** | Primary QA workflow | Can invoke standards enforcement as a step |
| **Blueprint Implementer** | Code generation | Uses standards enforcement for generated code quality checks |

See [Core Module README](../core/README.md) and [QA Pipeline README](../qa/README.md) for more integration details.