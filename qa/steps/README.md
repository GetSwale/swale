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

    def _execute(self, context: PipelineContext) -> Any:
        # Core logic of the step
        return context
```

### 2. Standalone `run()` Function (Optional Helper)

For backward compatibility and easier procedural calling, a module-level `run()` function can be provided that
instantiates the class and calls its `_execute()` method. This is commonly used for standalone CLI execution.

```python
def run(context: PipelineContext) -> Any:
    step = MyCustomStep()
    return step._execute(context)  # ← Calls internal _execute() method
```

### 3. `main()` Function for CLI Execution

To support direct execution of the step file from the command line, a `main()` function must be implemented. This is
useful for debugging and testing steps in isolation.

```python
def main(runner: CommandRunner | None = None) -> None:
    # 1. Parse CLI arguments (usually php_file and run_dir)
    # 2. Build or mock a PipelineContext
    # 3. Instantiate and run the step class
    step = MyCustomStep()
    step._execute(ctx)  # ← Calls internal _execute() method

if __name__ == "__main__":
    main()
```

### 4. Type Hinting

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
