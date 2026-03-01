# Core Pipeline Utilities

The `core` module provides the foundational infrastructure and shared utilities used by all OpenCode orchestration
pipelines. Unlike the concrete pipeline modules, it does not define its own specialized AI agents. Instead, it defines
the common
abstractions and logic that allow other pipelines to interact with agents, manage state, and execute commands.

## Key Components

### 1. Command Execution (`runner.py`)

The `CommandRunner` class handles the execution of shell commands and OpenCode agent calls. It ensures that:

- Absolute host paths are correctly translated to container-relative paths.
- The `PYTHONPATH` is correctly configured to include the pipeline source.
- Agent runs are properly logged and managed.

### 2. Planning and State Management (`blueprint.py`)

This file defines the "source of truth" for how a pipeline progresses. It includes:

- `PipelineState`: A dataclass for tracking plan status, implementation status, and loop counts.
- `PlanFile`: A utility for reading and writing structured markdown-based testing plans.
- `Step` and `StepSequence`: Abstractions for defining and running discrete pipeline stages.

### 3. Pipeline Orchestration (`orchestrator.py`)

Provides the generic pipeline orchestration logic that allows different pipeline implementations to register
and run their steps dynamically.

### 4. Pipeline Registry (`pipeline_registry.py`)

A system for registering and managing pipeline steps from different implementations (e.g., QA, etc.)

### 5. CLI and Argument Parsing (`cli.py`)

Provides a unified interface for all OpenCode pipelines, ensuring consistent options for:

- Target files and directories.
- Strategic and tactical loop limits.
- Step-skipping and forcing execution.

## Future Agents

If core-level agents are introduced (e.g., for general project analysis or multi-pipeline coordination), they will be
documented here.
