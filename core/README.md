# Core Module

Core utilities for command execution, CLI argument parsing, and plan management.

## Overview

The `core` module provides foundational infrastructure used across all OpenCode pipelines:

- **Command Execution**: Safe subprocess handling with race-condition detection
- **CLI Interface**: Argument parsing and command registration (`oc-run`, `qa-run`)
- **Plan Management**: State tracking for pipeline execution plans
- **Checkpointing**: Resumable execution via checkpoint files
- **Gating**: Pre-execution validation hooks

## Directory Structure

```
core/
├── README.md              ← This file
├── STANDARDS.md           ← Code quality standards reference
├── __init__.py
├── cli.py                 ← CLI argument parsing and command registration
├── domain_types.py        ← Core type definitions (PlanId, StepIndex, etc.)
├── exceptions.py          ← Pipeline-specific exception hierarchy
├── interfaces.py          ← Protocol abstractions for dependency injection
├── models/                ← Data models
│   ├── checkpoint_data.py  ← Checkpoint data models (CheckpointMetadata, StateCheckpoint)
│   ├── step_state.py       ← Step state models (StepState, StepStateManager, AuditEntry)
│   └── ...
├── orchestrator.py        ← High-level pipeline orchestration logic
├── pipeline_configuration.py  ← Pipeline configuration management
├── pipeline_manager.py    ← Pipeline lifecycle management
├── pipeline_registry.py   ← Pipeline discovery and registration
├── plan/                  ← Plan-specific utilities
│   ├── *.py
│   └── py.typed
├── race_condition_detector.py  ← File system race condition detection
├── runner.py              ← Command execution wrapper
├── steps/                 ← Step abstractions and implementations
│   ├── base.py            ← BaseStep abstract class
│   ├── composite.py       ← Composite step types
│   └── fn.py             ← Functional step wrapper
├── tests/                 ← Unit tests (same structure as production)
│   ├── test_*.py
│   └── conftest.py
└── utils/                 ← Utility functions
    ├── checkpoint_manager.py  ← Checkpoint file I/O operations
    ├── checkpoint_utils.py    ← Checkpoint orchestration helpers
    └── ...
```

## Key Components

### Execution Layer

| Module | Purpose | Key Classes |
|--------|---------|-------------|
| `runner.py` | Command execution wrapper | `CommandRunner` |
| `executor.py` | Async executor with retry logic | `PipelineExecutor` |
| `race_condition_detector.py` | Detect file system races | `RaceConditionDetector` |
| `fixture_isolation_validator.py` | Validate test fixture isolation | `FixtureIsolationValidator` |

### Pipeline Management

| Module | Purpose | Key Classes |
|--------|---------|-------------|
| `orchestrator.py` | High-level orchestration logic | `PipelineOrchestrator` |
| `pipeline_manager.py` | Lifecycle management | `PipelineManager` |
| `pipeline_registry.py` | Pipeline discovery | `PipelineRegistry` |
| `pipeline_configuration.py` | Config loading/validation | `PipelineConfig` |

### Step System

| Module | Purpose | Key Classes |
|--------|---------|-------------|
| `steps/base.py` | Abstract step definition | `BaseStep[T]` (ABC) |
| `steps/composite.py` | Composite step types | `CompositeStep`, `StepSequence`, `LoopSequence` |
| `steps/fn.py` | Functional wrapper | `FnStep` |

### CLI & Interfaces

| Module | Purpose | Key Classes/Functions |
|--------|---------|----------------------|
| `cli.py` | Argument parsing, command registration | `create_cli()`, `register_command()` |
| `interfaces.py` | Protocol abstractions | `CommandRunnerProtocol`, `GatingManagerProtocol` |
| `domain_types.py` | Core type definitions | `PlanId`, `StepIndex`, `LoopCount` |

## Usage Patterns

### Defining a Custom Step

```python
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.models import PipelineContext
from opencode_pipelines.core.models.execution_result import ExecutionResult


class MyCustomStep(BaseStep[object]):
    """Example custom step."""

    def _execute(self, ctx: PipelineContext[object]) -> ExecutionResult[PipelineContext[object]]:
        # Implementation here
        return ExecutionResult(success=True, data=ctx)
```

### Registering a Pipeline Command

```python
from opencode_pipelines.core.cli import create_cli

def main():
    cli = create_cli()
    
    @cli.command("my-pipeline")
    def run_pipeline(path: str):
        # Pipeline logic here
        pass
    
    cli()
```

### Using Checkpointing

```python
from opencode_pipelines.core.utils.checkpoint_manager import CheckpointManager
from opencode_pipelines.core.models import StateCheckpoint, StepState

checkpoint = CheckpointManager(plan_id="my-plan")

# Resume from checkpoint if exists
if checkpoint.has_checkpoint():
    state: StateCheckpoint = checkpoint.load()
else:
    # Run pipeline, save checkpoints
    checkpoint.save(current_state)
```

## Testing

All core tests follow the same structure as production code:

```bash
# Run all core tests
ddev exec python3 -m pytest src/opencode_pipelines/core/tests/ -v

# Run specific test module
ddev exec python3 -m pytest src/opencode_pipelines/core/tests/test_runner.py -v
```

## Type Safety

Core module enforces strict typing:

- No `Any` types allowed
- Full annotations on all functions/methods
- Protocols for dependency injection interfaces
- TypedDict for configuration structures

See [STANDARDS.md](./STANDARDS.md) for complete type policy.

## Architecture Principles

1. **Protocol-Based Design**: All external dependencies injected via protocols (`CommandRunnerProtocol`, etc.)
2. **Race-Safe Operations**: EAFY (Existence-And-Then-Fork) pattern prevents file system races
3. **Composable Steps**: `BaseStep` ABC enables arbitrary step composition
4. **Resumable Execution**: Checkpoint system allows pipeline interruption and resume

## Integration with QA Pipeline

The core module is consumed by the QA pipeline (`src/opencode_pipelines/qa/`) for:

- Step execution orchestration
- Plan validation and tracking
- Command runner abstraction
- CLI interface for `qa-run` command

See [QA Pipeline README](../qa/README.md) for integration details.