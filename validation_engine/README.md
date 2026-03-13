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

## Full Suite Orchestrator

The validation engine includes a comprehensive orchestrator that runs all validation checks sequentially and generates structured reports.

### Quick Start

```bash
# Run full suite (default: STRICT mode, HIGH threshold)
ddev exec "python3 -m opencode_pipelines.validation_engine.validate_all"

# Or via bash wrapper
ddev exec "bash scripts/run_full_suite.sh"

# Custom configuration
ddev exec "python3 -m opencode_pipelines.validation_engine.validate_all \
    --exit-policy LENIENT \
    --severity-threshold MEDIUM \
    --verbose"
```

### CLI Options

| Option | Description | Default |
|--------|-------------|---------|
| `--project-root PATH` | Project root directory (auto-detect) | Auto-detect |
| `--output-dir PATH` | Report output directory | `tmp/` in project root |
| `--exit-policy STRICT\|LENIENT` | Exit policy: fail on violations or warnings only | STRICT |
| `--severity-threshold CRITICAL\|HIGH\|MEDIUM\|LOW` | Minimum severity that causes failure (STRICT mode) | HIGH |
| `--module PATH` | Audit single module (disables full audit) | None |
| `--audit-all-modules` | Audit all modules (default behavior) | False |
| `--deny-module PATH` | Exclude module from audit (can be repeated) | [] |
| `--skip-race-safety` | Skip race condition detection (LBYL patterns) | False |
| `--skip-test-isolation` | Skip fixture isolation validation | False |
| `--skip-mypy-acceptance` | Skip MyPy acceptance criteria checks | False |
| `--skip-test-quality` | Skip test quality anti-pattern detection | False |
| `--skip-audit` | Skip spec compliance audit | False |
| `--verbose`, `-v` | Enable verbose output with full traceback on errors | False |
| `--no-output` | Skip markdown report generation (useful for CI/CD) | False |
| `--version` | Show version number and exit | N/A |

### Execution Flow

```mermaid
sequenceDiagram
    participant User
    participant Orchestrator
    participant Pytest
    participant RaceSafety
    participant TestIsolation
    participant MyPyAC
    participant TestQuality
    participant Audit
    participant ReportGen

    User->>Orchestrator: Run validate-all
    Orchestrator->>Pytest: Discover test directories
    Pytest-->>Orchestrator: List of test dirs
    Orchestrator->>Pytest: Run pytest on each module
    Pytest-->>Orchestrator: Test results (pass/fail/flaky)
    
    alt skip_race_safety=False
        Orchestrator->>RaceSafety: Run LBYL detection
        RaceSafety-->>Orchestrator: Validation result
    end
    
    alt skip_test_isolation=False
        Orchestrator->>TestIsolation: Validate fixture isolation
        TestIsolation-->>Orchestrator: Validation result
    end
    
    alt skip_mypy_acceptance=False
        Orchestrator->>MyPyAC: Run 20 AC checks (A-T)
        MyPyAC-->>Orchestrator: Acceptance criteria results
    end
    
    alt skip_test_quality=False
        Orchestrator->>TestQuality: Detect anti-patterns
        TestQuality-->>Orchestrator: Quality issues list
    end
    
    alt skip_audit=False
        Orchestrator->>Audit: Audit all modules
        Audit-->>Orchestrator: Per-module violations dict
    end
    
    Orchestrator->>ReportGen: Generate markdown report
    ReportGen-->>Orchestrator: Report path
    Orchestrator-->>User: Exit code (0=success, 1=failure)
```

### Exit Policy

The orchestrator supports two exit policy modes that control when the suite fails:

**STRICT Mode (default):**
- Fails if any test module has `FAIL` or `ERROR` status
- Fails if validation checks have issues at or above severity threshold
- Default severity threshold is `HIGH` (CRITICAL and HIGH cause failure)
- Use `--severity-threshold MEDIUM` or `--severity-threshold LOW` for stricter checking

**LENIENT Mode:**
- Only fails on explicit `FAIL`/`ERROR` test statuses
- Validation issues are reported but don't cause suite failure
- Useful for incremental adoption and visibility without blocking

```bash
# Lenient mode - report only, never block
ddev exec "python3 -m opencode_pipelines.validation_engine.validate_all --exit-policy LENIENT"

# Strict mode with lower threshold (MEDIUM severity causes failure)
ddev exec "python3 -m opencode_pipelines.validation_engine.validate_all --severity-threshold MEDIUM"
```

### Report Structure

The generated markdown report contains 7 sections:

1. **Header** - Timestamp, project root, status icon, configuration table
2. **Test Execution Summary** - Table with per-module results (passed/failed/flaky)
3. **Validation Checks** - Summary of race safety, fixture isolation, MyPy AC, test quality
4. **Audit Results** - Per-module sections grouped by severity (CRITICAL/HIGH/MEDIUM/LOW)
5. **Flaky Test Detection** - List of modules that failed first run but passed on retry
6. **Recommendations** - Actionable guidance based on failures detected
7. **Execution Configuration** - Active settings and skipped checks

Example report snippet:

```markdown
# Full Suite Validation Report

**Generated:** 2024-03-13 18:30:45
**Project Root:** `/workspace`
**Status:** ✅ ALL PASSED

## Test Execution Summary

| Status | Module | Passed | Failed | Result |
|--------|--------|--------|--------|--------|
| ✅ | `core.tests.test_example` | 1 passed | 0 failed | PASS |
| **Total** | - | 1 | 0 | - |

## Audit Results

### Audit Results: `src/opencode_pipelines/core`

✅ No violations detected

---
```

### Integration Examples

#### Pre-commit Hook

Add to `.pre-commit-config.yaml`:

```yaml
- repo: local
  hooks:
    - id: validate-all
      name: Full Suite Validation
      entry: ddev exec python3 -m opencode_pipelines.validation_engine.validate_all
      language: system
      pass_filenames: false
      files: ^src/opencode_pipelines/.*\.(py|md)$
```

#### CI/CD Pipeline (GitHub Actions)

```yaml
- name: Run Validation Suite
  run: |
    ddev exec python3 -m opencode_pipelines.validation_engine.validate_all \
      --exit-policy STRICT \
      --severity-threshold HIGH \
      --no-output
    
    # Check exit code
    if [ $? -ne 0 ]; then
      echo "❌ Validation failed"
      exit 1
    fi
```

#### Custom Deny List

Exclude specific modules from audit (e.g., experimental or third-party code):

```bash
ddev exec "python3 -m opencode_pipelines.validation_engine.validate_all \
    --deny-module src/opencode_pipelines/experimental \
    --deny-module src/opencode_pipelines/third_party"
```

### Architecture

The orchestrator separates concerns into distinct components:

- **FullSuiteValidator** - Main coordinator that runs validators sequentially
- **PytestOrchestrator** - Discovers test directories and executes pytest
- **RaceSafetyValidator** / **TestIsolationValidator** / etc. - Individual validator implementations
- **AuditOrchestrator** - Runs compliance audits across multiple modules
- **MarkdownReportGenerator** - Produces structured markdown reports from SuiteResult

This separation enables:
- Selective validation (skip specific checks via `--skip-*` flags)
- Custom configurations per environment
- Easier testing of individual components

## Migration Guide

### From Old to New Architecture

**Old approach:**
```bash
# run_full_suite.sh contained inline Python one-liners
ddev exec "python3 -c 'from race_safety import ...'"
ddev exec "python3 -c 'from test_isolation import ...'"
```

**New approach:**
```bash
# Simple bash wrapper delegates to Python orchestrator
ddev exec "bash scripts/run_full_suite.sh"

# Or customize via CLI flags
ddev exec "bash scripts/run_full_suite.sh --exit-policy LENIENT"
```

### Breaking Changes

- **Exit codes**: Now follows standard convention (0=success, 1=failure, 2=error)
- **Report format**: Restructured with per-module audit sections
- **Default behavior**: Audits ALL modules (was only core/qa implicitly)

### Migration Steps

1. Replace `run_full_suite.sh` content with new thin wrapper
2. Update CI/CD pipelines to use new CLI options if needed
3. Review report format changes for existing dashboards/reports
4. Test with `--verbose` flag before full rollout
