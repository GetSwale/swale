# Core Architecture Standards

This document defines the core architecture standards for the `opencode_pipelines.core` package. These standards are
based on SOLID, DRY, and Modularization principles and must be followed for all new development and refactoring.

## 1. Modularization & Layered Architecture

Modularization is the practice of dividing a system into independent, interchangeable modules, each containing
everything necessary to execute only one aspect of the desired functionality.

- **Layered Responsibility**:
    - **Models Layer**: Pure data containers (e.g., `models.py`). No business logic or external dependencies.
    - **Domain Layer**: Core logic and abstractions (e.g., `step_base.py`, `plan/`). Defines the "What".
    - **Infrastructure Layer**: Execution engines and state persistence (e.g., `executor.py`, `checkpoint.py`). Defines
      the "How".
    - **Utility Layer**: Generic, context-free helpers (e.g., `utils/git.py`).
- **Domain Separation**: Modules should be organized by domain (e.g., `plan/`, `steps/`, `execution/`) rather than by
  type (e.g., `classes/`, `interfaces/`).
- **Minimal Surface Area**: Export only what is necessary via `__init__.py`. Keep internal helpers private or in
  `_utils.py` files.
- **Dependency Direction**: High-level policy (Execution) should depend on low-level abstractions (Steps), not concrete
  implementations. Dependencies should flow towards the stable domain models.

## 2. SOLID Principles

### Single Responsibility Principle (SRP)

- **Definition**: A module or class should have one, and only one, reason to change.
- **Project Application**:
    - Decouple **Pipeline Definition** (Blueprint) from **Pipeline Execution** (Executor).
    - Separate **Plan Parsing** (PlanFile) from **Plan Validation** (Validators).
    - If a class exceeds 300 lines or imports from more than 3 distinct domains, it likely violates SRP.

### Open-Closed Principle (OCP)

- **Definition**: Software entities should be open for extension but closed for modification.
- **Project Application**:
    - Use the **Strategy Pattern** for step execution. Adding a new `BaseStep` subclass (like `ParallelStep`) should not
      require modifying the `PipelineExecutor`.
    - Use **Middleware/Hooks** for cross-cutting concerns (logging, checkpointing) instead of hardcoding them into the
      executor's core loop.

### Liskov Substitution Principle (LSP)

- **Definition**: Subtypes must be substitutable for their base types without altering the correctness of the program.
- **Project Application**:
    - All steps (Simple, Sequence, Loop) must strictly adhere to the `_execute(ctx) -> PipelineContext` contract.
    - Subclasses must not strengthen pre-conditions or weaken post-conditions of the base class.

### Interface Segregation Principle (ISP)

- **Definition**: Clients should not be forced to depend on methods they do not use.
- **Project Application**:
    - Use `Protocol` to define narrow, focused capabilities (e.g., `Gatable`, `Checkpointable`) rather than passing the
      entire `PipelineContext` if only one field is needed.

### Dependency Inversion Principle (DIP)

- **Definition**: Depend on abstractions, not concretions.
- **Project Application**:
    - **Dependency Injection (DI)**: Always inject services (like `CommandRunner`) via the constructor or the context.
      Never hardcode singleton calls or direct class instantiations of external dependencies.
    - **Inversion of Control**: The executor "calls back" to the step's logic, allowing the step to be defined
      independently of the execution environment.

## 3. Composition over Inheritance

- Prefer composing objects to build complex behavior rather than deep inheritance hierarchies.
- **Example**: A `StepSequence` is a **composition** of steps. A `LoopSequence` **wraps** a sequence. This is more
  flexible than a deep tree of inherited "StepWithLoop" classes.

## 4. DRY (Don't Repeat Yourself)

- **Conceptual DRY**: Avoid duplicating knowledge or intent. If the logic for "skipping a step" exists in three places,
  centralize it in `GatingManager`.
- **Structural DRY**: Extract common boilerplate (e.g., logging headers, error wrapping) into decorators or base class
  methods.

## 5. Internal API Evolution & No Backward Compatibility

- We prioritize **correctness and clarity** over legacy support for internal APIs.
- When an API is improved (e.g., removing `StepResult` in favor of direct `PipelineContext`), the change must be atomic
  across the package.
- **Legacy Removal**: Do not leave "deprecated" methods or "legacy" flags. Fix the callers and delete the old code
  immediately.

## 6. Type Safety & Strictness

- Target **MyPy Level 9** compliance.
- Use **Structural Typing** (`Protocol`) for flexible internal APIs.
- Use **Nominal Typing** (Classes/Enums) for stable domain models.
- Avoid `Any`, `getattr()`, and `setattr()` where possible; use typed dictionaries or `dataclasses` instead.

## 7. Testing (TDD/BDD)

- **TDD**: Write a failing test before implementing a fix or a feature.
- **Isolation**: Infrastructure tests (like for the Executor) should use "No-op" mock steps to avoid side effects.
- **Regression**: The full suite must be green before every commit.
