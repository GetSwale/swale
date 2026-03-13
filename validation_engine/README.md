# Validation Engine

## Overview

The validation engine provides production-grade testing and validation tools for specification compliance auditing, MyPy error tracking, and test quality analysis. It consolidates validation logic into a unified package with full test coverage (≥80%).

**Key Design Principles:**
- **Joint Detection Pattern**: Unified detection across Python (.py) and Markdown (.md) specs (audit module only)
- **API Resilience**: Dynamic AST-based discovery without hardcoded class names - all modules use this pattern
- **TDD First**: All modules written with tests before implementation
- **Separation of Concerns**: Each submodule has a single, well-defined responsibility

## Architecture Overview

The validation engine is organized into six submodules plus shared base abstractions:

```
validation_engine/
│
├── race_safety/               # LBYL pattern detection for TOCTOU vulnerabilities
│   ├── RaceConditionDetector  # Main scanner class
│   ├── LBYLPattern            # Dataclass for detected patterns
│   └── DetectionResult        # Aggregated scan results
│
├── test_isolation/            # Fixture isolation validation via AST analysis
│   ├── FixtureIsolationValidator  # AST visitor for unsafe patterns
│   ├── FixtureViolation       # Dataclass for violations
│   └── ValidationResult       # Aggregated validation results
│
├── audit/                     # Spec compliance auditing with joint detection pattern
│   ├── ComplianceAuditor      # Main orchestrator for all compliance checks
│   ├── CoreModuleScanner      # AST-based class discovery and semantic indexing
│   ├── SpecParser (ABC)       # Parser interface for .py/.md files
│   │   ├── PythonSpecParser  # Parse Python source via ast module
│   │   └── MarkdownSpecParser# Extract Python from Markdown code blocks
│   ├── ViolationDetector (ABC)# Base class for all detectors
│   │   ├── ImportErrorDetector       # CRITICAL: Missing class references
│   │   ├── SimilarityMatchDetector   # HIGH: Typo suggestions via fuzzy+n-gram
│   │   ├── ProtocolViolationDetector # HIGH: Classes that should be Protocols
│   │   ├── ContextAttributeDetector  # CRITICAL: Invalid context field access
│   │   ├── PatternReinventionDetector# LOW-HIGH: Manual loops/checkpointing/gating
│   │   └── SRPDetector               # HIGH: Classes with >5 methods
│   └── violations.py            # ViolationType enum, VIOLATION_SEVERITY_MAP, patterns
│
├── mypy/                      # MyPy error tracking and acceptance criteria validation
│   ├── MypyErrorTracker       # Parse MyPy output, generate structured reports
│   │   ├── run_mypy()        # Execute mypy subprocess, return exit code + output
│   │   ├── parse_errors()    # Convert raw output to list[MypyError] objects
│   │   └── generate_report() # Write markdown report with errors by file/type
│   └── acceptance_criteria.py # 20 AC checks (AC-4.5.A through AC-4.5.T)
│       ├── CheckStatus        # Enum: PASS, FAIL, WARNING, NOT_APPLICABLE
│       ├── CheckResult        # Single check result with status/message/details
│       └── AcceptanceCriteriaResults # Container for all 20 checks
│
├── test_quality/              # Test anti-pattern detection via AST analysis
│   ├── lazy_tests.py          # Detects 10 lazy testing patterns
│   │   ├── detect_in_directory()  # Scan directory, return DetectionResult
│   │   ├── analyze_test_file()    # Analyze single file for issues
│   │   └── analyze_test_function()# Detect patterns in function via AST
│   ├── imports.py             # Validate test file imports
│   │   └── validate_test_file() # Check imports, return (bool, error | None)
│   └── data structures:
│       ├── TestIssue          # NamedTuple: file_path, line_number, description, pattern_type
│       └── DetectionResult    # NamedTuple: passed, total_issues, issues[]
│
├── utils/                     # Shared utilities for path resolution
│   └── path_resolver.py
│       └── WorkspacePathResolver (class)
│           ├── HOST_WORKSPACE = "/workspace"
│           ├── DDEV_CONTAINER_PATH = "/var/www/html"
│           ├── get_workspace_path(relative) → Path
│           ├── get_ddev_path(relative) → Path
│           ├── is_in_ddev() → bool
│           └── get_project_root() → Path (auto-detects environment)
│
└── base.py                    # Core abstractions (shared across all modules)
    ├── AbstractValidator      # ABC for validator interface
    └── ValidationResult       # Dataclass for structured results
```

Each submodule has its own comprehensive README with:

- Detailed architecture diagrams showing internal structure
- Component reference tables with all classes/functions  
- **Quick Start examples** (CLI and Python usage patterns)
- Integration examples for pre-commit hooks, CI/CD pipelines
- Agent instructions specific to that module

See [Submodule Documentation](#submodule-documentation) below for links.

## Cross-Module Patterns

### Shared Architectural Patterns

All validation_engine modules follow these design principles:

1. **No Hardcoded Class Names** - Discovery via AST patterns (`*Protocol`, `*Context`, `*Pipeline`)
2. **Dynamic Detection** - Classes and relationships discovered at runtime, not compile time
3. **Format Agnostic** - Where applicable, same logic works on .py and .md files
4. **Structured Results** - All validation returns typed data structures (dataclasses, NamedTuples)

### Violation Severity Policy

| Severity | When Used | Examples |
|----------|-----------|----------|
| **CRITICAL** | Broken references, impossible to proceed | Missing imports, invalid context fields |
| **HIGH** | Design violations affecting maintainability | Protocol misuse, SRP violations, similarity matches |
| **MEDIUM** | Minor inconsistencies | Field mismatches, pattern reinvention (checkpointing) |
| **LOW** | Style/consistency issues | Inline conditionals, basic error handling |

See `VIOLATION_SEVERITY_MAP` in [audit/violations.py](./audit/violations.py) for complete mapping. This policy is consistent across all detectors in the audit module.

### Detector Pipeline Reference (audit module only)

The audit module uses a joint detection pattern where multiple detectors run on the same `SpecExtraction` object:

| Order | Detector | Severity | Purpose |
|-------|----------|----------|---------|
| 1 | ImportErrorDetector | CRITICAL | Missing class references not found in core module |
| 2 | SimilarityMatchDetector | HIGH | Suggests similar classes using fuzzy + n-gram matching |
| 3 | ProtocolViolationDetector | HIGH | Flags concrete classes that should be Protocols |
| 4 | ContextAttributeDetector | CRITICAL | Invalid context field access |
| 5 | PatternReinventionDetector | LOW-HIGH | Manual loops/checkpointing/gating logic via regex |
| 6 | SRPDetector | HIGH | Classes with >5 methods (configurable threshold) |

Detectors operate independently but contribute to a unified violation list. See [audit/README.md](./audit/README.md) for detailed detector descriptions and detection patterns.

## Component Reference Table

| Module | Purpose | Key Classes/Functions | Tests | CLI Entry Point |
|--------|---------|----------------------|-------|-----------------|
| `race_safety/` | LBYL pattern detection for TOCTOU vulnerabilities | `RaceConditionDetector`, `DetectionResult` | - | `race_condition_detector.py:main()` |
| `test_isolation/` | Fixture isolation validation via AST analysis | `FixtureIsolationValidatorCLI`, `ValidationResult` | - | `fixture_isolation_validator.py:main()` |
| `audit/` | Spec compliance auditing with pluggable detectors | `ComplianceAuditor`, `CoreModuleScanner`, 7 `ViolationDetector` subclasses | 10 files | - |
| `mypy/` | MyPy error tracking and acceptance criteria (AC-4.5.A-T) | `MypyErrorTracker`, `MyPyAcceptanceCriteria` | 3 files | `acceptance_criteria.py:main()` |
| `test_quality/` | Test anti-pattern detection via AST analysis | `detect_in_directory()`, `analyze_test_function()`, `validate_test_file()` | 2 files | - |
| `utils/` | Workspace/DDEV path resolution utilities | `WorkspacePathResolver` | 1 file | - |

## Agent Instructions

### Discovery Pattern - Always Start with AST Inventory

Before reading implementation code in any validation_engine module, use the pipeline-api-ast-inventory skill to understand the API surface:

```python
# Use the pipeline-api-ast-inventory skill (invoke via task tool)
task(description="Get audit module structure", 
     prompt="/workspace/.opencode/pipelines/src/opencode_pipelines/validation_engine/audit",
     subagent_type="pipeline-api-ast-inventory")
```

**Why this matters:**
- Shows protocol abstractions (`SpecParser`, `ViolationDetector`) before implementation details
- Reveals class hierarchies (ABC patterns, inheritance) upfront
- Prevents token waste from reading irrelevant code

### When to Read Code Directly vs Use Skill

| Task | Recommended Approach |
|------|---------------------|
| Understanding API surface | **AST inventory skill first** |
| Implementation logic ("how does detect() work?") | Delegate to `explore` agent after inventory |
| Finding specific method signatures | AST inventory returns full signatures |
| Behavioral understanding with tests | Explore agent after seeing structure |

## Testing Reference

### Run All Validation Engine Tests
```bash
cd .opencode/pipelines && python -m pytest src/opencode_pipelines/validation_engine/ -v --tb=short
```

### Test Coverage by Submodule
| Module | Test Files | Key Coverage Areas |
|--------|------------|-------------------|
| `race_safety/tests/` | 1 file | LBYL pattern detection, EAFY vs LBYL patterns |
| `test_isolation/tests/` | 1 file | Fixture isolation violations, AST visitor tests |
| `audit/tests/` | 10 files | Core scanner, compliance auditor, all detectors, spec parsers, API resilience |
| `mypy/tests/` | 3 files | Error parsing, run_mypy execution, report generation |
| `test_quality/tests/` | 2 files | Lazy pattern detection (10 patterns), import validation |
| `tests/utils/` | 1 file | Path resolver workspace/DDEV mapping |

### Fixture Patterns Used Across Modules

```python
# Shared fixtures in conftest.py - used by audit tests
@pytest.fixture
def scanner_with_fixtures(sample_core_module_path: Path) -> "CoreModuleScanner":
    scanner = CoreModuleScanner(sample_core_module_path)
    scanner.scan()
    return scanner

# Integration test pattern - used across modules
def test_full_audit_workflow(self, sample_core_module_path: Path):
    auditor = ComplianceAuditor(sample_core_module_path)
    violations = auditor.audit()
    assert len(violations) > 0  # Should detect at least some violations
```

Each submodule has more specific fixture patterns documented in its own README. See [Submodule Documentation](#submodule-documentation).

## Submodule Documentation

Each submodule has its own comprehensive README with detailed architecture diagrams, component reference tables, and Quick Start examples:

- **[race_safety/README.md](./race_safety/README.md)** - LBYL pattern detection for TOCTOU vulnerabilities, EAFY vs LBYL patterns
- **[test_isolation/README.md](./test_isolation/README.md)** - Fixture isolation validation, safe pytest fixture patterns
- **[audit/README.md](./audit/README.md)** - Spec compliance auditing with 7 pluggable detectors, joint detection pipeline architecture
- **[mypy/README.md](./mypy/README.md)** - MyPy error tracking and all 20 acceptance criteria (AC-4.5.A-T) listed explicitly  
- **[test_quality/README.md](./test_quality/README.md)** - Test anti-pattern detection via AST analysis, 10 lazy patterns documented

## Integration Points

### With QA Pipeline

The validation_engine can be integrated into the QA pipeline for comprehensive testing:

1. **Pre-commit**: Run MyPy acceptance criteria checks via `acceptance_criteria.py`
2. **Spec Review**: Use audit module to validate specification files against core module
3. **Test Quality**: Scan test directories for anti-patterns before merging PRs

### With CI/CD Pipeline

The validation tools are designed for CI/CD integration:

- **Mypy AC checks** - Return exit code 0 on success, non-zero on failure
- **Audit violations** - Can be configured to fail builds on CRITICAL/HIGH severity
- **Test quality** - Report mode only (doesn't block) but provides visibility
- **Race Safety** - `race_safety` module integrated into `run_full_suite.sh` for pre-merge checks
- **Fixture Isolation** - `test_isolation` module integrated into `run_full_suite.sh` for test safety validation

See individual module READMEs and [scripts/run_full_suite.sh](../../../scripts/run_full_suite.sh) for specific CI/CD integration examples.