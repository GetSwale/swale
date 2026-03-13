# OpenCode Pipelines

Python-based orchestration pipelines for agent-driven QA and development workflow.

## Module Overview

```
src/opencode_pipelines/
├── core/                    ← Core utilities (command execution, CLI, plan management)
│   ├── README.md           ← This file
│   └── STANDARDS.md        ← Code quality standards
├── qa/                      ← Primary QA pipeline logic
│   ├── README.md
│   ├── AGENTS.md
│   ├── orchestrate.py      ← Entry point for directory-wide processing
│   ├── orchestrate_file.py ← Per-file pipeline orchestration
│   └── steps/              ← Individual pipeline step implementations
├── blueprint_implementer/   ← Blueprint-based implementation pipelines
│   └── README.md           ← This file
├── standards_enforcer/      ← Standards enforcement and validation pipelines
│   └── README.md           ← This file
└── validation_engine/       ← Production-grade testing and validation tools
    ├── README.md           ← Architecture overview (this file)
    ├── audit/              ← Spec compliance auditing with pluggable detectors
    ├── mypy/               ← MyPy error tracking and acceptance criteria validation
    ├── test_quality/       ← Test anti-pattern detection via AST analysis
    └── utils/              ← Shared utilities for path resolution
```

## Quick Start

### Installation

```bash
# Install dependencies in DDEV environment
ddev exec pip3 install pytest --break-system-packages

# Install package in editable mode
ddev exec pip3 install -e .opencode/pipelines --break-system-packages
```

### Running Pipelines

**QA Pipeline (primary):**
```bash
ddev exec python3 -m opencode_pipelines.qa.orchestrate web/modules/custom/my_module/src/MyService.php
```

**Blueprint Implementer:**
```bash
ddev exec python3 -m opencode_pipelines.blueprint_implementer.orchestrate <blueprint-dir>
```

**Standards Enforcer:**
```bash
ddev exec python3 -m opencode_pipelines.standards_enforcer.pipeline <target-path>
```

### Running Tests

```bash
cd .opencode/pipelines && python -m pytest
```

## Documentation Index

| Module | Docs |
|--------|------|
| **Core** | [README](core/README.md), [STANDARDS](core/STANDARDS.md) |
| **QA Pipeline** | [README](qa/README.md), [AGENTS](qa/AGENTS.md), [Steps Guide](qa/steps/README.md) |
| **Blueprint Implementer** | [README](blueprint_implementer/README.md) |
| **Standards Enforcer** | [README](standards_enforcer/README.md) |
| **Validation Engine** | [README](validation_engine/README.md), [Audit](validation_engine/audit/README.md), [MyPy](validation_engine/mypy/README.md), [Test Quality](validation_engine/test_quality/README.md) |

## Architecture Principles

- **Pipeline Context Typing**: All pipeline state uses typed `dynamic_fields` patterns
- **Race-Safe Operations**: EAFY (Existence-And-Then-Fork) pattern for file system operations
- **No Suppressions**: Zero `# type: ignore`, no bare `except Exception`
- **TDD First**: Tests written before implementation with ≥80% coverage target

## QA Tools Reference

All validation commands run via `ddev exec`:

```bash
# Mypy type checking
ddev exec python3 -m mypy .opencode/pipelines/src/

# Ruff linting and formatting
ddev exec ruff check .opencode/pipelines/src/
ddev exec ruff format --check .opencode/pipelines/src/

# Pytest validation
cd .opencode/pipelines && python -m pytest
```

See [VALIDATION_TOOLS.md](../../VALIDATION_TOOLS.md) for complete QA tool documentation.

## Agent System

AI agents are defined in `.opencode/agents/` (symlinked from module-specific `agents/` directories). Each agent file contains YAML frontmatter specifying model, temperature, and permissions.

See [AGENTS.md](../../AGENTS.md) for agent organization and invocation patterns.
