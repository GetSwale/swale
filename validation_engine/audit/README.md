# Audit Module - Spec Compliance Auditing

## Overview

The audit module provides API-resilient specification compliance auditing using a joint detection pattern that works across both Python (.py) and Markdown (.md) spec files. It uses AST-based class discovery and pluggable detectors to identify violations of design patterns, protocols, and architectural principles.

**Key Features:**
- Joint detection: Works on .py and .md files uniformly
- API resilience: No hardcoded class names - dynamic discovery via AST
- Pluggable detectors: 6 violation detector classes for different check types
- Reference documentation generation: `generate_reference_documentation()` for agents

## Quick Start

### CLI: Audit a Module for Violations
```bash
ddev exec "python3 -c \"\
from pathlib import Path\
from opencode_pipelines.validation_engine.audit.compliance_auditor import ComplianceAuditor\
auditor = ComplianceAuditor(Path('src/opencode_pipelines/core'))\
violations = auditor.audit()\
print(f'Found {len(violations)} violations')\
for v in violations:\
    print(f'[{v.severity}] {v.violation_type.value}: {v.message}')\
\""
```

### Python: Basic Audit Workflow
```python
from pathlib import Path
from opencode_pipelines.validation_engine.audit.compliance_auditor import ComplianceAuditor

auditor = ComplianceAuditor(Path("src/opencode_pipelines/core"))
violations = auditor.audit()

# Generate reference documentation for agents
reference = auditor.generate_reference_documentation()
print(f"Spec classes: {list(reference['spec_classes'].keys())}")
```

## Architecture Diagram - Internal Structure

```
┌─────────────────────────────────────────────────────────────┐
│                    Audit Module Structure                    │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ComplianceAuditor (Main Orchestrator)                      │
│         ↓                                                    │
│  ┌──────────────────┐   ┌──────────────────┐               │
│  │ CoreModuleScanner│   │ SpecParser (ABC) │               │
│  │ - scan()         │   ├──────────────────┤               │
│  │ - find_class()   │   │ • PythonSpec     │               │
│  │ - semantic index │   │ • MarkdownSpec   │               │
│  └──────────────────┘   └──────────────────┘               │
│         ↓                                                    │
│  ┌─────────────────────────────────────────────┐           │
│  │        Joint Detection Pipeline             │           │
│  ├─────────────────────────────────────────────┤           │
│  │ [1] ImportErrorDetector (CRITICAL)          │           │
│  │ [2] SimilarityMatchDetector (HIGH)          │           │
│  │ [3] ProtocolViolationDetector (HIGH)        │           │
│  │ [4] ContextAttributeDetector (CRITICAL)     │           │
│  │ [5] PatternReinventionDetector (LOW-HIGH)   │           │
│  │ [6] SRPDetector (HIGH, >5 methods)          │           │
│  └─────────────────────────────────────────────┘           │
│         ↓                                                    │
│  Violations[] → Structured reporting                        │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Component Reference Table

| Class/Function | Purpose | Key Methods |
|----------------|---------|-------------|
| `ComplianceAuditor` | Main orchestrator for all compliance checks | `audit()`, `generate_reference_documentation()` |
| `CoreModuleScanner` | AST-based class discovery and semantic indexing | `scan()`, `find_class()`, `find_similar_classes()` |
| `SpecParser` (ABC) | Parser interface for .py/.md files | `parse()`, `get_supported_extensions()` |
| `PythonSpecParser` | Parse Python source files via ast module | Implements SpecParser |
| `MarkdownSpecParser` | Extract Python code from Markdown code blocks | Uses marko library |
| `ViolationDetector` (ABC) | Base class for all detectors | `detect(extraction)` |

## Detector Pipeline - Execution Order & Severity

```
┌─────────────────────────────────────────────────────────────┐
│  Joint Detection Pipeline - Execution Order                 │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  [1] ImportErrorDetector     → CRITICAL: Missing classes   │
│       ↓                                                     │
│  [2] SimilarityMatchDetector → HIGH: Typo suggestions      │
│       ↓                                                     │
│  [3] ProtocolViolationDetect → HIGH: Should be Protocol    │
│       ↓                                                     │
│  [4] ContextAttributeDetect  → CRITICAL: Invalid fields    │
│       ↓                                                     │
│  [5] PatternReinventionDetect→ LOW-HIGH: Anti-patterns     │
│       ↓                                                     │
│  [6] SRPDetector             → HIGH: >5 methods            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Detector Descriptions (Brief)

1. **ImportErrorDetector** - Reports CRITICAL for class references not found in core module
2. **SimilarityMatchDetector** - Suggests similar classes using fuzzy + n-gram matching (HIGH)
3. **ProtocolViolationDetector** - Flags concrete classes that should be Protocols (HIGH)
4. **ContextAttributeDetector** - Validates context field access, reports CRITICAL for invalid fields
5. **PatternReinventionDetector** - Scans for manual loops/checkpointing/gating logic via regex (LOW-HIGH)
6. **SRPDetector** - Counts methods per class, flags >5 threshold as SRP violation (HIGH)

## Violation Severity Policy

| Severity | When Used | Examples |
|----------|-----------|----------|
| CRITICAL | Broken references, impossible to proceed | Missing imports, invalid context fields |
| HIGH | Design violations affecting maintainability | Protocol misuse, SRP violations, similarity matches |
| MEDIUM | Minor inconsistencies | Field mismatches, pattern reinvention (checkpointing) |
| LOW | Style/consistency issues | Inline conditionals, basic error handling |

## Testing Reference

```bash
# Run all audit module tests
cd .opencode/pipelines && python -m pytest src/opencode_pipelines/validation_engine/audit/tests/ -v --tb=short

# Test coverage: 10 test files covering core scanner, compliance auditor, all detectors, spec parsers
```

## Agent Instructions

### Understanding the Detector Pipeline

When analyzing violations from `ComplianceAuditor.audit()`, understand that detectors run jointly on the same `SpecExtraction` object. Each detector operates independently but contributes to a unified violation list.

**Key patterns for agents:**
- Detectors use shared scanner infrastructure (`CoreModuleScanner`)
- No hardcoded class names - all discovery is dynamic via AST
- Severity levels follow consistent policy (CRITICAL > HIGH > MEDIUM > LOW)

### Discovery Pattern

```python
# Use pipeline-api-ast-inventory skill to understand API surface first
task(description="Get audit module structure", 
     prompt="/workspace/.opencode/pipelines/src/opencode_pipelines/validation_engine/audit",
     subagent_type="pipeline-api-ast-inventory")
```

## Integration Examples

### Pre-commit Validation Hook
Add this to `.git/hooks/pre-commit` for automated validation:

```bash
#!/bin/bash
# Run audit on changed spec files
ddev exec "python3 -c \"\
from pathlib import Path\
from opencode_pipelines.validation_engine.audit.compliance_auditor import ComplianceAuditor\
auditor = ComplianceAuditor(Path('src/opencode_pipelines/core'))\
violations = auditor.audit()\ncritical = [v for v in violations if v.severity == 'CRITICAL']\nif critical:\n    print(f'CRITICAL violations found:')\n    for v in critical: print(v.message)\n    exit(1)\n\""
```

### CI/CD Integration
In your CI pipeline, run audit and fail on CRITICAL/HIGH severity:

```bash
ddev exec "python3 -c \"\
from pathlib import Path\
from opencode_pipelines.validation_engine.audit.compliance_auditor import ComplianceAuditor\
auditor = ComplianceAuditor(Path('src/opencode_pipelines/core'))\
violations = auditor.audit()\nhigh_or_critical = [v for v in violations if v.severity in ('CRITICAL', 'HIGH')]\nif high_or_critical:\n    print(f'Failed: {len(high_or_critical)} HIGH/CRITICAL violations')\n    exit(1)\nprint('Audit passed')\n\""
```

### Generate Reference Documentation for Agents
Use the reference documentation generator to help agents understand spec classes:

```python
from pathlib import Path
from opencode_pipelines.validation_engine.audit.compliance_auditor import ComplianceAuditor

auditor = ComplianceAuditor(Path("src/opencode_pipelines/core"))
reference = auditor.generate_reference_documentation()

# Output structured JSON for agent consumption
import json
print(json.dumps(reference, indent=2))
```