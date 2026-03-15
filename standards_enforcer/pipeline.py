"""Standards Enforcer pipeline definition."""

from collections.abc import Callable
from typing import TYPE_CHECKING, TypeAlias

if TYPE_CHECKING:
    from opencode_pipelines.core.models.models import PipelineContext


# Import here to avoid circular imports
# Type alias for clarity when referencing standards enforcer-specific context
from opencode_pipelines.core.models.models import PipelineContext
from collections.abc import Callable
from typing import TYPE_CHECKING, TypeAlias

if TYPE_CHECKING:
    from opencode_pipelines.core.models.models import PipelineContext

from opencode_pipelines.core.steps.composite import LoopSequence, StepSequence
from opencode_pipelines.core.steps.fn import FnStep
from opencode_pipelines.standards_enforcer.models import StandardsEnforcerMetadata

StandardsEnforcerCtx: TypeAlias = PipelineContext[StandardsEnforcerMetadata]


def should_continue_type_loop(ctx: PipelineContext[StandardsEnforcerMetadata]) -> bool:
    """Convergence detection: exit when errors stop decreasing.

    Exit conditions:
    1. Max iterations (5) reached
    2. No progress for 2 consecutive rounds (convergence detected)
    3. All type errors resolved (early success)
    """

    # Exit 1: Max iterations reached
    if ctx.metadata.loop_iterations >= 5:
        return False

    # Exit 2: No progress for 2 consecutive rounds (convergence)
    history = ctx.metadata.error_history
    if len(history) >= 2 and history[-1] == history[-2]:
        return False

    # Exit 3: All errors resolved (early success)
    return ctx.metadata.current_mypy_errors != 0


def _noop_step(ctx: PipelineContext[StandardsEnforcerMetadata]) -> PipelineContext[StandardsEnforcerMetadata]:
    """Helper for placeholder steps that don't modify context."""
    return ctx


# Main pipeline definition
standards_enforcer_pipeline: StepSequence[StandardsEnforcerMetadata] = (
    StepSequence[StandardsEnforcerMetadata]()
    .add_step(FnStep("Baseline Assessment", "baseline_assessment", _noop_step))
    .add_step(FnStep("Ruff Autofix", "ruff_autofix", _noop_step))
    .add_step(FnStep("Ruff Format", "ruff_format", _noop_step))
    .add_sequence(
        LoopSequence[StandardsEnforcerMetadata](
            name="Type Fixes Loop",
            slug="type_fixes",
            max_loops=5,
            condition=lambda c: should_continue_type_loop(c),
            steps=StepSequence[StandardsEnforcerMetadata]()
            .add_step(FnStep("Discover Files", "discover_files", _noop_step))
            .add_step(
                FnStep(
                    "Process Files with Retry Queue",
                    "process_files_with_retry_queue",
                    _noop_step,
                )
            ),
        )
    )
    .add_sequence(
        LoopSequence[StandardsEnforcerMetadata](
            name="Pytest Regression Loop",
            slug="pytest_regression_loop",
            max_loops=3,
            condition=lambda c: c.metadata.pytest_failed > 0,
            steps=StepSequence[StandardsEnforcerMetadata]()
            .add_step(FnStep("Run Pytest", "run_pytest", _noop_step))
            .add_step(
                FnStep(
                    "Fix Test Regressions",
                    "fix_test_regressions",
                    _noop_step,
                )
            ),
        )
    )
    .add_step(FnStep("Generate Report", "generate_report", _noop_step))
)
