# MyPy Module - Error Tracking and Acceptance Criteria

## Overview

The mypy module provides tools for tracking MyPy type errors and validating compliance with acceptance criteria AC-4.5.A through AC-4.5.T (20 checks). This module is **evergreen** - it serves as reusable infrastructure for ongoing type safety validation across the codebase, independent of any specific migration or project phase.

**Key Features:**
- `MypyErrorTracker`: Parses MyPy output, generates structured reports with progress tracking
- `MyPyAcceptanceCriteria`: Implements all 20 AC checks (A-T) for systematic validation
- CLI entry point: Run all acceptance criteria via `python3 -m acceptance_criteria`

## Quick Start

### CLI: Run All Acceptance Criteria Checks
```bash
# Run all 20 AC checks with formatted output
ddev exec "python3 -m opencode_pipelines.validation_engine.mypy.acceptance_criteria"

# Exit code: 0 if all pass, non-zero if any fail
echo $?
```

### Python: MyPy Error Tracking
```bash
ddev exec "python3 -c \"\
from opencode_pipelines.validation_engine.mypy.error_tracker import MypyErrorTracker\
tracker = MypyErrorTracker()\
exit_code, output = tracker.run_mypy(strict_mode=True)\
errors = tracker.parse_errors(output)\
report = tracker.generate_report('mypy_errors.md')\
print(f'Found {len(errors)} errors')\
\""
```

### Python: Run Specific Acceptance Criteria Checks
```python
from opencode_pipelines.validation_engine.mypy.acceptance_criteria import MyPyAcceptanceCriteria, CheckStatus

checker = MyPyAcceptanceCriteria()
results = checker.run_all_checks()

for check in results.checks:
    icon = {CheckStatus.PASS: "✅", CheckStatus.FAIL: "❌", 
            CheckStatus.WARNING: "⚠️", CheckStatus.NOT_APPLICABLE: "○"}[check.status]
    print(f"{icon} {check.criterion_id}: {check.message}")

print(f"\nOverall: {'PASS' if results.all_passed else 'FAIL'} ({results.failed_count} failed)")
```

## Architecture Diagram - Internal Structure

```
┌─────────────────────────────────────────────────────────────┐
│                    MyPy Module Structure                     │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  MypyErrorTracker                                            │
│         ↓                                                    │
│  ┌──────────────┐   ┌──────────────┐                       │
│  │ run_mypy()   │ → │ subprocess   │                       │
│  │ parse_errors │ ← │ output       │                       │
│  │ generate_... │   └──────────────┘                       │
│  └──────────────┘                                           │
│                                                              │
│  MyPyAcceptanceCriteria                                      │
│         ↓                                                    │
│  run_all_checks() → [check_A through check_T]               │
│         ↓                                                    │
│  AcceptanceCriteriaResults                                   │
│    - checks: list[CheckResult]                              │
│    - all_passed: bool                                        │
│    - failed_count: int                                       │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Acceptance Criteria (AC-4.5.A through AC-4.5.T)

All 20 acceptance criteria implemented in `acceptance_criteria.py`:

| ID | Name | Description | Check Method |
|----|------|-------------|--------------|
| **A** | Zero Core/QA MyPy Errors | Verify zero type errors in core and qa modules | `check_a_zero_errors()` |
| **B** | Strict Mode Compliance | All strict mode checks pass | `check_b_strict_mode_compliance()` |
| **C** | Return Type Coverage | ≥95% return type annotation coverage | `check_c_return_type_coverage()` |
| **D** | Generic Parameterization | All PipelineContext types properly parameterized | `check_d_generic_parameterization()` |
| **E** | Cleanup Suppressions | No temporary `# type: ignore` comments | `check_e_cleanup_suppressions()` |
| **F** | Protocol Implementations | Protocol files found and implemented | `check_f_protocol_implementations()` |
| **G** | No Any Types in Core | No `Any` types outside executor.py (allowed for polymorphism) | `check_g_no_any_types_in_core()` |
| **H** | Abstract Method Signatures | All abstract methods have proper signatures | `check_h_abstract_method_signatures()` |
| **I** | Context Type Consistency | PipelineContext references properly parameterized | `check_i_context_type_consistency()` |
| **J** | Step Execute Return Types | Step `_execute` methods annotated (≥90%) | `check_j_step_execute_return_types()` |
| **K** | Executor Signature Compliance | Executor.execute() method exists with proper signature | `check_k_executor_signature_compliance()` |
| **L** | LoopSequence Generic Typing | LoopSequence properly parameterized with Generic[T] | `check_l_loop_sequence_typing()` |
| **M** | Checkpoint Serialization | Checkpoint.to_dict() has return type annotation | `check_m_checkpoint_serialization()` |
| **N** | Metadata Class Annotations | Metadata classes have field annotations | `check_n_metadata_class_annotations()` |
| **O** | CommandRunner Protocol | CommandRunner protocol found/defined | `check_o_command_runner_protocols()` |
| **P** | Validation Engine Integration | All required submodules present (mypy, test_quality) | `check_p_validation_engine_integration()` |
| **Q** | Test Coverage Requirements | MyPy tests exist in mypy/tests/ | `check_q_test_coverage_requirements()` |
| **R** | Documentation Completeness | MyPy module has proper docstrings | `check_r_documentation_completeness()` |
| **S** | Migration Backward Compat | Re-export wrapper exists for backward compat | `check_s_migration_backward_compat()` |
| **T** | CI/CD Pipeline Passing | Mypy validation passes for mypy module | `check_t_ci_cd_pipeline_passing()` |

## Component Reference Table

| Class/Function | Purpose | Key Methods |
|----------------|---------|-------------|
| `MypyErrorTracker` | Parse MyPy output, generate structured reports | `run_mypy()`, `parse_errors()`, `generate_report()` |
| `MyPyAcceptanceCriteria` | Run all 20 AC checks (A-T) | `run_all_checks()`, individual check methods |
| `CheckStatus` | Enum for check results: PASS/FAIL/WARNING/NOT_APPLICABLE | - |
| `CheckResult` | Single check result with status and message | - |
| `AcceptanceCriteriaResults` | Container for all AC check results | `add()`, `all_passed`, `failed_count` |

## Testing Reference

```bash
# Run all mypy module tests
cd .opencode/pipelines && python -m pytest src/opencode_pipelines/validation_engine/mypy/tests/ -v --tb=short

# Test coverage: 3 test files covering error parsing, run_mypy execution, report generation
```

## Agent Instructions

### Understanding Acceptance Criteria Flow

The `MyPyAcceptanceCriteria` class runs all 20 checks (A-T) sequentially and returns an `AcceptanceCriteriaResults` object. Each check independently validates a specific aspect of type safety compliance.

**Key patterns for agents:**
- Checks are independent - failure in one doesn't affect others
- Results include status (PASS/FAIL/WARNING/NOT_APPLICABLE) and detailed messages
- Use `results.all_passed` for quick boolean, iterate `results.checks` for details

### Discovery Pattern

```python
# Use pipeline-api-ast-inventory skill to understand API surface first
task(description="Get mypy module structure", 
     prompt="/workspace/.opencode/pipelines/src/opencode_pipelines/validation_engine/mypy",
     subagent_type="pipeline-api-ast-inventory")
```

## Integration Examples

### Pre-commit Validation Hook
Add this to `.git/hooks/pre-commit`:

```bash
#!/bin/bash
# Run MyPy acceptance criteria before commits
ddev exec "python3 -m opencode_pipelines.validation_engine.mypy.acceptance_criteria"
```

Exit code 0 means all checks pass, non-zero indicates failures.

### CI/CD Pipeline Integration
In your CI configuration:

```yaml
- name: Run MyPy Acceptance Criteria
  run: |
    ddev exec "python3 -m opencode_pipelines.validation_engine.mypy.acceptance_criteria" || exit 1
    
- name: Generate Error Report
  run: |
    ddev exec "python3 -c \"\
from opencode_pipelines.validation_engine.mypy.error_tracker import MypyErrorTracker\
tracker = MypyErrorTracker()\nreport = tracker.generate_report('mypy_errors.md')\nwith open('.opencode/data/mypy_errors.md', 'w') as f: f.write(report)\n\""
```

### Track Progress Over Time
Save results to track type safety improvements:

```python
from opencode_pipelines.validation_engine.mypy.acceptance_criteria import MyPyAcceptanceCriteria, CheckStatus
import json
from datetime import datetime

checker = MyPyAcceptanceCriteria()
results = checker.run_all_checks()

# Save structured results for trend analysis
report = {
    "timestamp": datetime.now().isoformat(),
    "all_passed": results.all_passed,
    "failed_count": results.failed_count,
    "checks": [
        {"id": c.criterion_id, "status": c.status.value, "message": c.message}
        for c in results.checks
    ]
}

with open(".opencode/data/mypy_ac_history.json", "a") as f:
    f.write(json.dumps(report) + "\n")
```

### Custom Check Implementation
Extend acceptance criteria with custom checks:

```python
from opencode_pipelines.validation_engine.mypy.acceptance_criteria import (
    MyPyAcceptanceCriteria, CheckResult, CheckStatus
)

class CustomChecker(MyPyAcceptanceCriteria):
    def check_custom_pattern(self) -> CheckResult:
        """Check for a specific pattern in your codebase."""
        # Implement custom validation logic here
        if self.found_issue():
            return CheckResult(
                criterion_id="CUSTOM-001",
                status=CheckStatus.FAIL,
                message="Custom pattern violation detected"
            )
        return CheckResult(
            criterion_id="CUSTOM-001", 
            status=CheckStatus.PASS,
            message="Custom check passed"
        )

checker = CustomChecker()
results = checker.run_all_checks()
```