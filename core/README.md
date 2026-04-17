# Core Module

The `core` module contains the foundational primitives for swale pipelines.

> **Status**: _Most stable part of the codebase, but still under active development._

## What's Here

- **Step primitives**: `BaseStep`, `CompositeStep`, `FnStep` — the building blocks of all workflows
- **Execution engine**: `PipelineExecutor` with gating, retry, and checkpointing support
- **PipelineContext**: Mutable state that flows through a pipeline
- **Protocols**: Dependency injection interfaces (`CommandRunnerProtocol`, etc.)
- **CLI utilities**: Argument parsing and command registration

## Directory Structure

```
core/
├── __init__.py
├── cli.py                 ← CLI argument parsing
├── context.py             ← PipelineContext dataclass
├── domain_types.py        ← Core type definitions
├── exceptions.py          ← Pipeline exception hierarchy
├── executor.py            ← Pipeline execution engine
├── pipeline_registry.py   ← Pipeline discovery
├── runner.py              ← Command execution (Docker/opencode integration)
├── execution/             ← Execution primitives
│   ├── base.py            ← Base execution logic
│   ├── gating.py          ← Pre-step validation gates
│   ├── middleware.py      ← CheckpointMiddleware
│   └── strategies/        ← Loop, Sequence, Simple strategies
├── interfaces/            ← Protocol definitions
│   └── *.py               ← CommandRunnerProtocol, etc.
├── models/                ← Data models
│   ├── checkpoint_data.py ← Checkpoint models
│   └── step_state.py      ← StepState, StepStateManager
├── steps/                 ← Step abstractions
│   ├── base.py            ← BaseStep[T] (ABC)
│   ├── composite.py       ← CompositeStep, StepSequence
│   └── simple.py          ← Simple step implementations
├── utils/                 ← Utility functions
│   └── checkpoint_manager.py  ← Checkpoint persistence
└── tests/                 ← Unit tests
```

## Key Classes

### BaseStep

The abstract base class for all steps. Implement `_execute()` to define step behavior:

```python
from swale.core.steps.base import BaseStep
from swale.core.context import PipelineContext
from swale.core.models import ExecutionResult

class MyStep(BaseStep[dict]):
    def _execute(self, ctx: PipelineContext[dict]) -> ExecutionResult[PipelineContext[dict]]:
        # Do work
        return ExecutionResult(success=True, data=ctx)
```

### PipelineContext

The mutable state container that flows through a pipeline:

```python
from swale.core.context import PipelineContext

ctx = PipelineContext[dict](
    config={"key": "value"},
    dynamic_fields={"intermediate": "data"}
)
```

### PipelineExecutor

Runs steps with gating, retry, and checkpointing:

```python
from swale.core.executor import PipelineExecutor

executor = PipelineExecutor(steps=[step1, step2, step3])
result = executor.run(ctx)
```

## Protocols

Core uses protocols for dependency injection. Key protocols:

- `CommandRunnerProtocol`: Abstracts command execution
- `GatingManagerProtocol`: Pre-step validation

See `core/interfaces/` for full definitions.

## Testing

```bash
# Run all core tests
pytest src/swale/core/tests/ -v

# Run specific test file
pytest src/swale/core/tests/test_executor.py -v
```

## See Also

- [Main swale README](../README.md) — Framework overview
- [Agent Harness](../agent_harness/README.md) — Agent invocation
