# Pipeline Step Implementation Guide

This directory contains the individual steps used in the QA pipeline. Each step is implemented as a class that inherits
from `BasePipelineStep`.

## Step Requirements

Every step file in this directory MUST follow these requirements:

### 1. Class-Based Implementation

Each step must be encapsulated in a class that inherits from `opencode_pipelines.core.step_base.BasePipelineStep`.

```python
from opencode_pipelines.core.step_base import BasePipelineStep
from opencode_pipelines.core.blueprint import PipelineContext

class MyCustomStep(BasePipelineStep):
    def __init__(self):
        super().__init__(slug="my_step", name="My Custom Step")

    def should_run(self, context: PipelineContext) -> bool:
        # Logic to determine if this step should execute
        return True

    def run(self, context: PipelineContext) -> Any:
        # Core logic of the step
        return context
```

### 2. SLUG Constant

A `SLUG` constant must be defined at the module level. This slug is used for registration and `start-at` gating.

```python
SLUG = "my_step"
```

### 3. Standalone `run()` Function

For backward compatibility and easier procedural calling, a module-level `run()` function should be provided that
instantiates the class and calls its `run()` method.

```python
def run(context: PipelineContext) -> Any:
    step = MyCustomStep()
    return step.run(context)
```

### 4. `main()` Function for CLI Execution

To support direct execution of the step file from the command line, a `main()` function must be implemented. This is
useful for debugging and testing steps in isolation.

```python
def main(runner: CommandRunner | None = None) -> None:
    # 1. Parse CLI arguments (usually php_file and run_dir)
    # 2. Build or mock a PipelineContext
    # 3. Instantiate and run the step class
    step = MyCustomStep()
    step.run(ctx)

if __name__ == "__main__":
    main()
```

### 5. Type Hinting

All methods should use type hints, especially for `PipelineContext` and return values, to ensure compatibility with the
pipeline orchestrator.

## Registration

Steps are registered in the `QAPipeline` class (located in `opencode_pipelines.qa.pipeline`).

```python
def _initialize_default_steps(self):
    self.register_step(MyCustomStep())
```

## Testing

Each step should have a corresponding test file in `opencode_pipelines.qa.tests`.
