# Pipeline Core Components

This directory contains the core framework for defining and executing OpenCode pipelines.

## Core Abstractions

### 1. `BasePipelineStep` (`step_base.py`)

The abstract base class for all individual pipeline steps. It defines the interface that steps must implement to be
compatible with the registry and orchestrator.

- `slug`: A unique identifier for the step (e.g., `"analyze"`).
- `name`: A human-readable name for the step (e.g., `"Analysis"`).
- `should_run(context)`: Logic to determine if the step should execute based on the current context.
- `run(context)`: The actual logic of the step.

### 2. `BasePipeline` (`blueprint.py`)

The abstract base class for defining a pipeline. A pipeline is responsible for:

- Registering its steps in a `PipelineRegistry`.
- Defining the execution flow (sequences and loops).
- Running the `run_pipeline` logic.

### 3. `PipelineContext` (`blueprint.py`)

A `dataclass` that holds the state of a pipeline execution. It is passed from step to step and contains:

- `runner`: A `CommandRunner` instance for executing CLI commands.
- `php_file`: The target PHP file being processed.
- `plan`: The path to the testing plan file.
- `start_at`: The slug of the step where execution should begin/resume.
- Various loop counters and configuration values.

### 4. `StepSequence` (`blueprint.py`)

A container for a series of steps to be executed in order. It supports:

- Sequential execution.
- Conditional execution based on `start-at` gating.
- Nested sequences and loops.

### 5. `PipelineRegistry` (`pipeline_registry.py`)

A central repository for registering and retrieving `BasePipelineStep` instances by their slug.

## Documentation Guidelines

When implementing new core components:

- Use type hints for all parameters and return types.
- Ensure all "Runnables" implement the `contains_slug(slug)` method to support recursive gating.
- Prefer class-based implementations over procedural modules to maintain type safety and testability.
