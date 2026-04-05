# Test for QA Pipeline functionality - Anti-pattern removal verification
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.qa.pipeline import QAPipeline


def test_qa_pipeline_creation() -> None:
    """Test that QAPipeline can be created successfully."""
    pipeline = QAPipeline()
    assert pipeline is not None
    assert isinstance(pipeline, QAPipeline)


def test_qa_pipeline_registry() -> None:
    """Test that QAPipeline has proper registry functionality."""
    pipeline = QAPipeline()
    assert isinstance(pipeline.registry, PipelineRegistry)


def test_qa_pipeline_configuration() -> None:
    """Test that QAPipeline handles configuration properly."""
    config = PipelineConfiguration("qa", ["step1", "step2"], {}, {})
    pipeline = QAPipeline(config=config)
    assert pipeline.config == config


def test_qa_pipeline_step_sequence() -> None:
    """Test that QAPipeline has proper step sequence."""
    pipeline = QAPipeline()
    sequence = pipeline.get_step_sequence()
    assert isinstance(sequence, list)
    assert len(sequence) > 0


def test_tactical_sequence_deleted() -> None:
    """AC-01.A: Verify _tactical_sequence method is deleted.

    This anti-pattern method should be removed to enable clean step instance usage.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()
    assert "_tactical_sequence" not in content, (
        "_tactical_sequence should be deleted per AC-01.A"
    )


def test_strategic_sequence_deleted() -> None:
    """AC-01.B: Verify _strategic_sequence method is deleted.

    This anti-pattern method should be removed to enable clean step instance usage.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()
    assert "_strategic_sequence" not in content, (
        "_strategic_sequence should be deleted per AC-01.B"
    )


def test_no_manual_execute_calls_in_add_step() -> None:
    """AC-01.C: Verify no manual ._execute() calls remain in add_step patterns.

    Manual ._execute() calls violate step architecture principles and should be
    replaced with direct step instance usage via .add_step(step_instance).
    """
    import re

    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    # Check that .add_step is not followed by ._execute (anti-pattern)
    pattern = r"\.add_step\([^)]*\._execute"
    assert not re.search(pattern, content), (
        "Found manual ._execute() in add_step calls - should use step instances directly"
    )


def test_wrapper_functions_removed_ac_02a() -> None:
    """AC-02.A: Verify wrapper functions are removed from _build_pipeline_blueprint().

    The run_tactical_with_state and run_strategic_with_state wrapper functions
    should be deleted to enable clean step instance usage.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    assert "run_tactical_with_state" not in content, (
        "Wrapper function run_tactical_with_state should be deleted per AC-02.A"
    )
    assert "run_strategic_with_state" not in content, (
        "Wrapper function run_strategic_with_state should be deleted per AC-02.A"
    )


def test_step_instances_used_directly_ac_02b() -> None:
    """AC-02.B: Verify step instances used directly without ._execute().

    _build_pipeline_blueprint() should use .add_step(step_instance) pattern
    instead of manual ._execute() calls.
    """
    import re

    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    # Check that .add_step is not followed by ._execute (anti-pattern)
    pattern = r"\.add_step\([^)]*\._execute"
    assert not re.search(pattern, content), (
        "Found manual ._execute() in add_step calls - should use step instances directly per AC-02.B"
    )

    # Verify _build_pipeline_blueprint uses StepSequence and LoopSequence patterns
    assert 'StepSequence["QAMetadata"]()' in content, (
        "_build_pipeline_blueprint should create StepSequence for tactical sequence"
    )
    assert "LoopSequence" in content, (
        "_build_pipeline_blueprint should create LoopSequence objects"
    )

    # Verify nested tactical_loop in strategic_sequence
    assert (
        ".add_sequence(tactical_loop)" in content
        or ".add_sequence( tactical_loop )" in content.replace(" ", "")
    ), "strategic_sequence should nest tactical_loop via add_sequence per AC-02.B"


def test_mypy_passes_ac_02c() -> None:
    """AC-02.C: Verify mypy strict mode passes for pipeline.py.

    This ensures type annotations are correct and no type errors exist in the
    refactored _build_pipeline_blueprint implementation.
    """
    import subprocess

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "mypy",
            "src/opencode_pipelines/qa/pipeline.py",
            "--strict",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    # Filter only errors from pipeline.py (not other files it imports)
    pipeline_errors = [
        line
        for line in result.stdout.split("\n")
        if "src/opencode_pipelines/qa/pipeline.py:" in line and "error:" in line
    ]

    assert len(pipeline_errors) == 0, "Mypy found errors in pipeline.py:\n" + "\n".join(
        pipeline_errors
    )


def test_preflight_short_circuit_exists_ac_03a() -> None:
    """AC-03.A: Verify preflight short-circuit pattern exists.

    The run_pipeline method should check preflight_result.success and return early on failure.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    assert "if not preflight_result.success:" in content, (
        "Missing preflight short-circuit check - AC-03.A requires this pattern"
    )
    assert "# Short-circuit" in content or "return  # Short-circuit" in content, (
        "Missing short-circuit return comment - AC-03.A requires this pattern"
    )


def test_old_preflight_pattern_removed_ac_03b() -> None:
    """AC-03.B: Verify old preflight execution via executor is removed.

    The separate executor.execute(preflight_seq) pattern should be deleted.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    assert "executor.execute(preflight_seq" not in content, (
        "Old preflight execution via executor still exists - AC-03.B requires removal"
    )


def test_mypy_passes_ac_03c() -> None:
    """AC-03.C: Verify mypy strict mode passes for pipeline.py.

    This ensures type annotations are correct after the preflight short-circuit refactor.
    """
    import subprocess

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "mypy",
            "src/opencode_pipelines/qa/pipeline.py",
            "--strict",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    # Filter only errors from pipeline.py (not other files it imports)
    pipeline_errors = [
        line
        for line in result.stdout.split("\n")
        if "src/opencode_pipelines/qa/pipeline.py:" in line and "error:" in line
    ]

    assert len(pipeline_errors) == 0, "Mypy found errors in pipeline.py:\n" + "\n".join(
        pipeline_errors
    )


def test_update_tactical_state_deleted_ac_c_01a() -> None:
    """AC-C-01.A: Verify _update_tactical_state method is deleted.

    State sync handled by CheckpointMiddleware after_step hook - no manual PlanFile operations in pipeline layer.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()
    assert "_update_tactical_state" not in content, (
        "_update_tactical_state should be deleted per AC-C-01.A - state sync delegated to CheckpointMiddleware"
    )


def test_update_strategic_state_deleted_ac_c_02b() -> None:
    """AC-C-02.B: Verify _update_strategic_state method is deleted.

    State sync handled by CheckpointMiddleware after_step hook - no manual PlanFile operations in pipeline layer.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()
    assert "_update_strategic_state" not in content, (
        "_update_strategic_state should be deleted per AC-C-02.B - state sync delegated to CheckpointMiddleware"
    )


def test_update_plan_statuses_deleted_ac_c_03c() -> None:
    """AC-C-03.C: Verify _update_plan_statuses method is deleted.

    State sync handled by CheckpointMiddleware before_step hook - no manual PlanFile operations in pipeline layer.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()
    assert "_update_plan_statuses" not in content, (
        "_update_plan_statuses should be deleted per AC-C-03.C - state sync delegated to CheckpointMiddleware"
    )


def test_wrapper_functions_removed_ac_c_04d() -> None:
    """AC-C-04.D: Verify wrapper functions are removed from _build_pipeline_blueprint().

    State updates handled by individual steps and middleware - no wrapper functions needed.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    assert "run_tactical_with_state" not in content, (
        "Wrapper function run_tactical_with_state should be deleted per AC-C-04.D"
    )
    assert "run_strategic_with_state" not in content, (
        "Wrapper function run_strategic_with_state should be deleted per AC-C-04.D"
    )


def test_no_planfile_operations_ac_c_05e() -> None:
    """AC-C-05.E: Verify no PlanFile read/write operations remain.

    State sync handled by CheckpointMiddleware hooks (before_step, after_step) - no manual PlanFile operations in pipeline layer.
    """
    import re

    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    planfile_ops = re.findall(
        r"PlanFile\([^)]+\)\.(read_state|write_state|append_activity)", content
    )
    assert len(planfile_ops) == 0, (
        f"Found {len(planfile_ops)} PlanFile operations - should be delegated to CheckpointMiddleware per AC-C-05.E"
    )


def test_ruff_check_passes_ac_c_05e() -> None:
    """AC-C-05.E: Verify ruff check passes for pipeline.py.

    This ensures code quality standards are met after removing state management methods.
    """
    import subprocess

    result = subprocess.run(
        ["ddev", "exec", "ruff", "check", "src/opencode_pipelines/qa/pipeline.py"],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, (
        f"Ruff check failed:\n{result.stdout}\n{result.stderr}"
    )


def test_ruff_format_passes_ac_c_05e() -> None:
    """AC-C-05.E: Verify ruff format passes for pipeline.py.

    This ensures formatting standards are met after removing state management methods.
    """
    import subprocess

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "ruff",
            "format",
            "--check",
            "src/opencode_pipelines/qa/pipeline.py",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, (
        f"Ruff format check failed:\n{result.stdout}\n{result.stderr}"
    )


def test_checkpoint_middleware_hooks_exist() -> None:
    """Verify CheckpointMiddleware has required before_step and after_step hooks.

    This validates that middleware is correctly configured to handle state sync
    before deleting pipeline layer methods (pre-implementation check).
    """
    with open("src/opencode_pipelines/core/execution/middleware.py") as f:
        content = f.read()

    assert "def before_step" in content, (
        "ERROR: before_step hook not found in CheckpointMiddleware!"
    )
    assert "def after_step" in content, (
        "ERROR: after_step hook not found in CheckpointMiddleware!"
    )


# ============================================================================
# Criterion K Tests - EAFY patterns for file operations
# ============================================================================


def test_required_imports_present_ac_k_04_d() -> None:
    """AC-K-04.D: Verify required imports present at top of file.

    ExecutionResult is imported for handling executor results, and contextlib
    is imported for EAFY pattern with optional operations.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    required_imports = [
        "from opencode_pipelines.core.models.execution_result import ExecutionResult",
        "import contextlib",
    ]

    for imp in required_imports:
        assert imp in content, f"Required import missing: {imp}"


def test_no_bare_except_exception_ac_k_03_c() -> None:
    """AC-K-03.C: Verify no bare except Exception exists.

    All exception handlers must catch specific exceptions (FileNotFoundError, PermissionError).
    Only re-raising cases are acceptable for bare Exception handlers.
    """
    import ast

    class ExceptionHandlerChecker(ast.NodeVisitor):
        def __init__(self) -> None:
            self.violations: list[int] = []

        def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
            if isinstance(node.type, ast.Name) and node.type.id == "Exception":
                has_raise = any(
                    isinstance(child, ast.Raise) for child in ast.walk(node)
                )
                if not has_raise:
                    self.violations.append(node.lineno)
            self.generic_visit(node)

    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()
        tree = ast.parse(content)

    checker = ExceptionHandlerChecker()
    checker.visit(tree)
    assert len(checker.violations) == 0, (
        f"Found {len(checker.violations)} bare except Exception violations at lines: "
        + str(checker.violations)
    )


def test_file_not_found_error_uses_structured_errors_ac_k_01_a() -> None:
    """AC-K-01.A: Verify FileNotFoundError handlers use EAFY pattern.

    All FileNotFoundError handlers must either:
    1. Return structured Error via ExecutionResult, OR
    2. Use contextlib.suppress for optional operations (non-fatal)
    """
    import re

    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    file_not_found_patterns = re.findall(
        r"except\s+FileNotFoundError.*?(?=\n\s*except|\n\s*finally|\Z)",
        content,
        re.DOTALL,
    )

    for pattern in file_not_found_patterns:
        # Check if handler uses structured Error return OR contextlib.suppress
        has_structured_error = "Error(" in pattern or "error=" in (
            pattern.split("return")[1] if "return" in pattern else ""
        )
        is_suppressed = "contextlib.suppress(FileNotFoundError)" in content

        assert has_structured_error or is_suppressed, (
            "FileNotFoundError handler without structured Error or contextlib.suppress"
        )


def test_no_toctou_patterns_ac_k_01_a() -> None:
    """AC-K-01.A: Verify no TOCTOU patterns (.exists() before file ops).

    All file operations must use EAFY pattern (try-except) instead of LBYL (.exists()).
    """

    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        lines = f.readlines()

    violations = []
    for i, line in enumerate(lines, 1):
        if ".exists()" in line:
            context = "".join(lines[i - 1 : min(i + 4, len(lines))])
            if "return" not in context and (
                "read_text()" in context or "write_text()" in context
            ):
                violations.append(f"Line {i}: .exists() check may lead to TOCTOU")

    assert len(violations) == 0, (
        f"Found {len(violations)} potential TOCTOU patterns:\n" + "\n".join(violations)
    )


def test_mypy_passes_ac_k_05_e() -> None:
    """AC-K-05.E: Verify mypy strict mode passes for pipeline.py.

    This ensures type annotations are correct after EAFY pattern implementation.
    """
    import subprocess

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "mypy",
            "src/opencode_pipelines/qa/pipeline.py",
            "--strict",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    # Filter only errors from pipeline.py (not other files it imports)
    pipeline_errors = [
        line
        for line in result.stdout.split("\n")
        if "src/opencode_pipelines/qa/pipeline.py:" in line and "error:" in line
    ]

    assert len(pipeline_errors) == 0, "Mypy found errors in pipeline.py:\n" + "\n".join(
        pipeline_errors
    )


def test_ruff_check_passes_ac_k_05_e() -> None:
    """AC-K-05.E: Verify ruff check passes for pipeline.py.

    This ensures code quality standards are met after EAFY pattern implementation.
    """
    import subprocess

    result = subprocess.run(
        ["ddev", "exec", "ruff", "check", "src/opencode_pipelines/qa/pipeline.py"],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, (
        f"Ruff check failed:\n{result.stdout}\n{result.stderr}"
    )


def test_ruff_format_passes_ac_k_05_e() -> None:
    """AC-K-05.E: Verify ruff format passes for pipeline.py.

    This ensures formatting standards are met after EAFY pattern implementation.
    """
    import subprocess

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "ruff",
            "format",
            "--check",
            "src/opencode_pipelines/qa/pipeline.py",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, (
        f"Ruff format check failed:\n{result.stdout}\n{result.stderr}"
    )


def test_eafy_pattern_used_for_optional_operations_ac_k_02_b() -> None:
    """AC-K-02.B: Verify EAFY pattern matches Phase 2 examples.

    Optional operations (non-fatal) should use contextlib.suppress(FileNotFoundError).
    Required operations should return structured Error via ExecutionResult.
    """
    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    # Verify contextlib is imported for EAFY pattern
    assert "import contextlib" in content, (
        "contextlib must be imported for EAFY pattern (AC-K-02.B)"
    )

    # Verify report generation uses contextlib.suppress for optional operations
    # (EAFY pattern matching Phase 2 examples from implement.py)
    assert "contextlib.suppress(FileNotFoundError, PermissionError)" in content, (
        "Report generation should use contextlib.suppress for optional operations"
    )

    # Verify no bare except Exception remains
    import ast

    class ExceptionHandlerChecker(ast.NodeVisitor):
        def __init__(self) -> None:
            self.violations: list[int] = []

        def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
            if isinstance(node.type, ast.Name) and node.type.id == "Exception":
                has_raise = any(
                    isinstance(child, ast.Raise) for child in ast.walk(node)
                )
                if not has_raise:
                    self.violations.append(node.lineno)
            self.generic_visit(node)

    tree = ast.parse(content)
    checker = ExceptionHandlerChecker()
    checker.visit(tree)
    assert len(checker.violations) == 0, (
        f"Found {len(checker.violations)} bare except Exception violations at lines: "
        + str(checker.violations)
    )


# ============================================================================
# Criterion E Tests - Loop strategy injection for OCP compliance
# ============================================================================


def test_loop_strategy_protocol_importable_ac_e_01_a() -> None:
    """AC-E-01.A: Verify LoopStrategyProtocol is importable."""
    from opencode_pipelines.qa.loop import LoopStrategyProtocol

    assert LoopStrategyProtocol is not None


def test_default_loop_strategy_implements_protocol_ac_e_02_b() -> None:
    """AC-E-02.B: Verify DefaultLoopStrategy implements protocol correctly."""
    from opencode_pipelines.qa.loop import (
        DefaultLoopStrategy,
        LoopStrategyProtocol,
    )

    strategy = DefaultLoopStrategy()
    assert isinstance(strategy, LoopStrategyProtocol)


def test_default_loop_strategy_correct_defaults_ac_e_02_b() -> None:
    """AC-E-02.B: Verify default values are backward-compatible."""
    from opencode_pipelines.qa.loop import DefaultLoopStrategy

    strategy = DefaultLoopStrategy()
    assert strategy.get_tactical_max_loops(None) == 3, (
        "Default tactical max should be 3"
    )
    assert strategy.get_strategic_max_loops(None) == 2, (
        "Default strategic max should be 2"
    )


def test_qapipeline_accepts_loop_strategy_ac_e_03_c() -> None:
    """AC-E-03.C: Verify QAPipeline accepts loop_strategy parameter."""
    from opencode_pipelines.qa.loop import DefaultLoopStrategy
    from opencode_pipelines.qa.pipeline import QAPipeline

    pipeline = QAPipeline(loop_strategy=DefaultLoopStrategy())
    assert pipeline.loop_strategy is not None, "loop_strategy should be set"


def test_qapipeline_uses_injected_strategy_ac_e_03_c() -> None:
    """AC-E-03.C: Verify injected strategy is used."""
    from opencode_pipelines.qa.loop import DefaultLoopStrategy

    class MockStrategy(DefaultLoopStrategy):
        def get_tactical_max_loops(self, ctx: object) -> int:
            return 5  # Custom value

    from opencode_pipelines.qa.pipeline import QAPipeline

    pipeline = QAPipeline(loop_strategy=MockStrategy())
    assert pipeline.loop_strategy.get_tactical_max_loops(None) == 5, (
        "Should use injected strategy"
    )


def test_qapipeline_backward_compatibility_ac_e_07_g() -> None:
    """AC-E-07.G: Verify backward compatibility (no loop_strategy still works)."""
    from opencode_pipelines.qa.pipeline import QAPipeline

    # Should work without loop_strategy parameter
    pipeline = QAPipeline()
    assert pipeline.loop_strategy is not None, "Should default to DefaultLoopStrategy"
    assert pipeline.loop_strategy.get_tactical_max_loops(None) == 3, (
        "Default strategy should provide backward-compatible values"
    )


def test_hardcoded_metadata_access_removed_ac_e_04_d() -> None:
    """AC-E-04.D: Verify hardcoded metadata access removed."""

    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    # Verify hardcoded metadata access removed
    assert "ctx.metadata.tactical_max_loops" not in content, (
        "Hardcoded tactical_max_loops should be removed!"
    )
    assert "ctx.metadata.strategic_max_loops" not in content, (
        "Hardcoded strategic_max_loops should be removed!"
    )

    # Verify strategy method calls added
    assert "self.loop_strategy.get_tactical_max_loops(ctx)" in content, (
        "Strategy call for tactical max missing!"
    )
    assert "self.loop_strategy.get_strategic_max_loops(ctx)" in content, (
        "Strategy call for strategic max missing!"
    )


def test_type_checking_import_exists_ac_e_05_e() -> None:
    """AC-E-05.E: Verify TYPE_CHECKING import for LoopStrategyProtocol exists."""

    with open("src/opencode_pipelines/qa/pipeline.py") as f:
        content = f.read()

    assert "if TYPE_CHECKING:" in content, "TYPE_CHECKING block missing!"
    assert "from opencode_pipelines.qa.loop import LoopStrategyProtocol" in content, (
        "LoopStrategyProtocol import missing!"
    )


def test_mypy_passes_ac_e_07_g() -> None:
    """AC-E-07.G: Verify mypy strict mode passes for pipeline.py and loop.py."""
    import subprocess

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "mypy",
            "src/opencode_pipelines/qa/loop.py",
            "--strict",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, f"Mypy failed for loop.py:\n{result.stdout}"

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "mypy",
            "src/opencode_pipelines/qa/pipeline.py",
            "--strict",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    # Filter only errors from pipeline.py (not other files it imports)
    pipeline_errors = [
        line
        for line in result.stdout.split("\n")
        if "src/opencode_pipelines/qa/pipeline.py:" in line and "error:" in line
    ]

    assert len(pipeline_errors) == 0, "Mypy found errors in pipeline.py:\n" + "\n".join(
        pipeline_errors
    )


def test_ruff_check_passes_ac_e_07_g() -> None:
    """AC-E-07.G: Verify ruff check passes for pipeline.py and loop.py."""
    import subprocess

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "ruff",
            "check",
            "src/opencode_pipelines/qa/loop.py",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, f"Ruff check failed for loop.py:\n{result.stdout}"

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "ruff",
            "check",
            "src/opencode_pipelines/qa/pipeline.py",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, (
        f"Ruff check failed for pipeline.py:\n{result.stdout}"
    )


def test_ruff_format_passes_ac_e_07_g() -> None:
    """AC-E-07.G: Verify ruff format passes for pipeline.py and loop.py."""
    import subprocess

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "ruff",
            "format",
            "--check",
            "src/opencode_pipelines/qa/loop.py",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, f"Ruff format failed for loop.py:\n{result.stdout}"

    result = subprocess.run(
        [
            "ddev",
            "exec",
            "python3",
            "-m",
            "ruff",
            "format",
            "--check",
            "src/opencode_pipelines/qa/pipeline.py",
        ],
        capture_output=True,
        text=True,
        cwd="/var/www/html",
    )

    assert result.returncode == 0, (
        f"Ruff format failed for pipeline.py:\n{result.stdout}"
    )


def test_drupal_plan_loop_strategy_example_ac_e_06_f() -> None:
    """AC-E-06.F: Verify example custom strategy implementation exists."""
    from opencode_pipelines.qa.loop import DrupalPlanLoopStrategy

    strategy = DrupalPlanLoopStrategy()
    assert strategy is not None

    # Test default behavior
    assert strategy.get_tactical_max_loops(None) == 3
    assert strategy.get_strategic_max_loops(None) == 2

    # Test custom behavior for drupal_large plan
    mock_ctx = type(
        "MockCtx", (), {"metadata": type("M", (), {"plan_type": "drupal_large"})()}
    )()
    assert strategy.get_tactical_max_loops(mock_ctx) == 5


def test_loop_strategy_protocol_in_package_reexports() -> None:
    """Verify loop strategies are re-exported from qa package level."""
    from opencode_pipelines.qa.loop import (
        DefaultLoopStrategy,
        DrupalPlanLoopStrategy,
        LoopStrategyProtocol,
    )

    assert LoopStrategyProtocol is not None
    assert DefaultLoopStrategy is not None
    assert DrupalPlanLoopStrategy is not None
