# Core Architecture Standards

This document defines the core architecture standards for the `opencode_pipelines.core` package. These standards are
based on SOLID, DRY, and Modularization principles and must be followed for all new development and refactoring.

## 1. Modularization & Layered Architecture

Modularization is the practice of dividing a system into independent, interchangeable modules, each containing
everything necessary to execute only one aspect of the desired functionality.

- **Layered Responsibility**:
    - **Models Layer**: Pure data containers (e.g., `models.py`). No business logic or external dependencies.
    - **Domain Layer**: Core logic and abstractions (e.g., `steps/base.py`, `plan/`). Defines the "What".
    - **Infrastructure Layer**: Execution engines and state persistence (e.g., `executor.py`, `checkpoint.py`). Defines
      the "How". `PipelineExecutor` is the sole authority for loop iteration logic, while `LoopSequence` defines the
      parameters (the "What").
    - **Utility Layer**: Generic, context-free helpers (e.g., `utils/git.py`).
- **Domain Separation**: Modules should be organized by domain (e.g., `plan/`, `steps/`, `execution/`) rather than by
  type (e.g., `classes/`, `interfaces/`).
- **Minimal Surface Area**: Export only what is necessary via `__init__.py`. Keep internal helpers private or in
  `_utils.py` files. However, some components (e.g., `StepResult`) are intentionally exported as public API when they
  represent discoverable patterns for external pipeline developers building on the platform.
- **Dependency Direction**: High-level policy (Execution) should depend on low-level abstractions (Steps), not concrete
  implementations. Dependencies should flow towards the stable domain models.
- **Loop State Tracking**: Decouple loop iteration tracking from `PipelineContext`. The executor is responsible for
  initializing and resetting `{slug}_iteration` attributes (1-indexed). Nested loops must automatically reset their
  internal counters when the parent loop iterates.
- **Standard Loop Semantics (Double-Gating)**: All loops follow "while True" semantics, exiting when EITHER the
  condition returns `False` OR `max_loops` is reached. This "Double-Gated" approach ensures both business logic
  compliance and operational safety.
- **`max_loops` Default Behavior**: Default `max_loops=1` unless explicitly specified. This ensures safe execution by
  default and requires intentional escalation for repetitive tasks.

- **Internal vs Public API**: Internal dependencies (e.g., `PipelineConfiguration` used by `BasePipeline`) should be
  imported within modules but NOT exported from package `__init__.py` unless explicitly needed by external consumers.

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

- **Safety Verification Before Deletion**: When removing backward-compatibility helpers (e.g., `_SequenceStepWrapper`),
  perform a one-time grep search to verify no runtime usage exists outside of test files before deletion:
  ```bash
  grep -r "_helper_name" .opencode/pipelines/src --include="*.py" | grep -v __pycache__ | grep -v "test_"
  ```
  Document any found usage and address it before removal. This verification step prevents accidental breakage even when
  following strict no-backward-compat policy.

## 6. Type Safety & Strictness

- Target **MyPy Level 9** compliance.
- Use **Structural Typing** (`Protocol`) for flexible internal APIs.
- Use **Nominal Typing** (Classes/Enums) for stable domain models.
- Avoid `Any`, `getattr()`, and `setattr()` where possible; use typed dictionaries or `dataclasses` instead.

## 6.1 Executor Refactor Compliance

The executor refactor implements several architectural improvements that must be followed:

### Strategy Pattern Implementation

- **Step-specific strategies**: Each step type (Simple, Sequence, Loop) has its own execution strategy registered in `StrategyRegistry`.
- **No fallback dispatching**: Removed `_visit_generic()` legacy method. All steps must have a registered strategy.
- **Generic[T] propagation**: The executor is fully generic - `PipelineExecutor[QAMetadata]`, `PipelineExecutor[TestMetadata]`, etc.

### Middleware Integration (Phase 3)

- **CheckpointMiddleware**: Optional middleware for state persistence after key steps.
- **Cross-cutting concerns**: Logging, error handling, and monitoring via middleware chain hooks (`before_step()`, `after_step()`, `on_exception()`).
- **Composability**: Multiple middlewares can be chained without modifying executor core logic.

### Gating Delegation (Phase 2)

- **GatingManager integration**: All slug-based and index-based skip logic delegated to `GatingManager` via context.
- **Context injection**: Executor receives `PipelineContext[T]` with pre-configured gating manager from `create_gating_manager_from_context()`.
- **No hardcoding**: Executor does not directly call gating methods - always through context.

### Loop State Management

- **Executor responsibility**: Loop iteration tracking (`{slug}_iteration`) initialized and reset by executor, not by steps.
- **Nested loop safety**: Parent loop iterations automatically reset internal counters of child loops.
- **Double-gating semantics**: Loops exit when condition returns `False` OR `max_loops` reached (default 1).

### Type Safety Guarantees

- All methods have explicit return types (`-> PipelineContext[T]`).
- Generic propagation ensures type safety from executor to strategies to steps.
- No `Any` types in core executor logic - only in strategy registry due to Python's type system limitations with heterogeneous collections.

## 7. Testing (TDD/BDD)

- **TDD**: Write a failing test before implementing a fix or a feature.
- **Isolation**: Infrastructure tests (like for the Executor) should use "No-op" mock steps to avoid side effects.
- **Regression**: The full suite must be green before every commit.
- **Hierarchical Test Organization**: Test files should mirror source structure hierarchy (e.g., `tests/models/`,
  `tests/steps/`, `tests/plan/`) rather than flat organization. This isolates failures to specific components and makes
  test discovery more intuitive. Split monolithic test files into component-specific tests during refactoring to
  establish
  clear ownership of each component's test coverage.

## 8. Refactor Implementation Patterns

### Component Extraction Strategy

When decomposing a monolithic file (e.g., `blueprint.py`):

1. **Preserve Inheritance Hierarchy**: Verify abstract base classes are truly deprecated before removal. Example:
   `CompositeStep` is NOT deprecated - it provides the composite pattern abstraction inherited by both `LoopSequence`
   and
   `StepSequence`. Keep as abstract base with clear docstring.

2. **Coupled Data Structures**: Move dataclasses tightly coupled to a component into the same file (e.g.,
   `LoopIterationContext` moves with `LoopSequence` in `steps/composite.py`).

3. **Test Extraction Priority**: Extract tests immediately after code move:
    - Critical components first (models, steps)
    - High priority next (plan management)
    - Medium/low priority last (utils, skeletons for uncovered components)

4. **Resilient Dispatching**: Use string-based type name checks (`type(step).__name__ == 'LoopSequence'`) in the
   visitor pattern to ensure resilience against import-related `isinstance` failures caused by multiple module
   imports or path-dependent reloads.

5. **Import Update Order**: When updating consumers:
    - Core infrastructure modules first (`executor.py`, `pipeline_manager.py`)
    - Domain definition files second (`qa/pipeline.py`)
    - Component implementations third (`qa/steps/*.py`)
    - Test files last (after all source updates verified)

6. **Verification Before Deletion**: Always verify no remaining imports exist before deleting the original monolithic
   file:
   ```bash
   grep -r "from.*blueprint import\|import.*blueprint" .opencode/pipelines/src --include="*.py" | grep -v __pycache__
   ```

7. **Recursion Safety**: Ensure composite steps (like `LoopSequence`) do not call themselves recursively through
   internal `_execute` methods when an executor is already active. Prefer `PipelineExecutor.execute()` as the
   entry point.

## Appendix 1: Avoid sys.path.insert

The approach of having each test file do sys.path.insert(0, '/var/www/html/.opencode/pipelines/src') has several
problems:

    Fragile: Hardcoded paths break if project moves or runs from different locations
    Duplication: Every test file must repeat the same logic
    Maintenance burden: Changes require updating all files

Better Solution: pytest configuration ✅

I've added a proper pyproject.toml configuration that handles this robustly:

[tool.pytest.ini_options]
testpaths = ["src/opencode_pipelines/core/tests", "src/opencode_pipelines/qa/tests"]
pythonpath = ["src"]

Leverage this pattern.

## Appendix 2: Agent considerations

- We should try to limit file sizes to 400 lines wherever possible while following python best practices.
- In practice, this probably means limiting the number of classes defined per file.
- As such, we should group classes into logical units, but use targeted groupings.
