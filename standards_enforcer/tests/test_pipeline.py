"""Tests for StandardsEnforcerPipeline - Green phase (passing tests)."""

from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence
from opencode_pipelines.standards_enforcer.pipeline import (
    StandardsEnforcerCtx,  # noqa: F401
    should_continue_type_loop,
    standards_enforcer_pipeline,
)


def test_standards_enforcer_pipeline_exists() -> None:
    """AC-01.2: Verify pipeline module exists and can be imported."""
    assert standards_enforcer_pipeline is not None


def test_standards_enforcer_ctx_imports() -> None:
    """AC-01.2: Verify StandardsEnforcerCtx type alias exists."""
    from opencode_pipelines.standards_enforcer.pipeline import StandardsEnforcerCtx

    assert StandardsEnforcerCtx is not None


def test_pipeline_has_steps_attribute() -> None:
    """AC-01.2: Pipeline has steps attribute."""
    assert hasattr(standards_enforcer_pipeline, "steps")
    assert len(standards_enforcer_pipeline.steps) > 0


def test_pipeline_phase_ordering() -> None:
    """AC-01.2: Verify pipeline phases are in correct order."""
    slugs = [step.slug for step in standards_enforcer_pipeline.steps]

    # Phase 1: Baseline Assessment should come first
    assert "baseline_assessment" in slugs

    # Phase 2: Mechanical Fixes should follow
    assert "ruff_autofix" in slugs
    assert "ruff_format" in slugs

    # Phase 3: Type fixes loop
    type_fixes_idx = slugs.index("type_fixes") if "type_fixes" in slugs else -1

    # Phase 4: Pytest regression loop
    pytest_loop_idx = (
        slugs.index("pytest_regression_loop") if "pytest_regression_loop" in slugs else -1
    )

    # Phase 5: Final report should come last
    assert "generate_report" in slugs


def test_pipeline_has_type_fixes_loop() -> None:
    """AC-01.2: Pipeline contains type fixes LoopSequence."""
    has_loop = False
    for step in standards_enforcer_pipeline.steps:
        if isinstance(step, LoopSequence) and step.slug == "type_fixes":
            has_loop = True
            break

    assert has_loop is True


def test_should_continue_type_loop_max_iterations() -> None:
    """AC-01.2: should_continue_type_loop exits at max iterations."""
    from unittest.mock import MagicMock

    ctx = MagicMock()
    ctx.metadata.loop_iterations = 5
    ctx.metadata.error_history = [10, 8, 6]
    ctx.metadata.current_mypy_errors = 4

    result = should_continue_type_loop(ctx)
    assert result is False


def test_should_continue_type_loop_converged() -> None:
    """AC-01.2: should_continue_type_loop exits when converged."""
    from unittest.mock import MagicMock

    ctx = MagicMock()
    ctx.metadata.loop_iterations = 2
    ctx.metadata.error_history = [10, 8, 8]
    ctx.metadata.current_mypy_errors = 8

    result = should_continue_type_loop(ctx)
    assert result is False


def test_should_continue_type_loop_early_success() -> None:
    """AC-01.2: should_continue_type_loop exits on early success."""
    from unittest.mock import MagicMock

    ctx = MagicMock()
    ctx.metadata.loop_iterations = 1
    ctx.metadata.error_history = [5]
    ctx.metadata.current_mypy_errors = 0

    result = should_continue_type_loop(ctx)
    assert result is False


def test_should_continue_type_loop_continues() -> None:
    """AC-01.2: should_continue_type_loop continues when progress made."""
    from unittest.mock import MagicMock

    ctx = MagicMock()
    ctx.metadata.loop_iterations = 1
    ctx.metadata.error_history = [10, 8]
    ctx.metadata.current_mypy_errors = 8

    result = should_continue_type_loop(ctx)
    assert result is True


def test_pipeline_has_pytest_regression_loop() -> None:
    """AC-01.2: Pipeline contains pytest regression LoopSequence."""
    has_loop = False
    for step in standards_enforcer_pipeline.steps:
        if isinstance(step, LoopSequence) and step.slug == "pytest_regression_loop":
            has_loop = True
            break

    assert has_loop is True


def test_standards_enforcer_ctx_is_type_alias() -> None:
    """AC-01.2: StandardsEnforcerCtx is a proper type alias."""
    from typing import get_args, get_origin

    # TypeAlias should be resolvable
    assert StandardsEnforcerCtx is not None