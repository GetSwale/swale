from __future__ import annotations

# QA Pipeline Implementation
import contextlib
import logging
from typing import TYPE_CHECKING, cast

from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.models.models import PipelineContext
from opencode_pipelines.core.orchestrator import PipelineOrchestrator
from opencode_pipelines.core.plan import (
    BasePipeline,
    plan_is_complete,
)
from opencode_pipelines.core.steps import LoopSequence, StepSequence
from opencode_pipelines.qa.steps import (
    analyze,
    evaluate,
    implement,
    plan,
    preflight,
    review,
    run_tests,
    validate,
)

if TYPE_CHECKING:
    from opencode_pipelines.core.executor import PipelineExecutor
    from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
    from opencode_pipelines.core.pipeline_registry import PipelineRegistry
    from opencode_pipelines.core.steps.base import BaseStep
    from opencode_pipelines.qa.loop import LoopStrategyProtocol
    from opencode_pipelines.qa.models import QACtx, QAMetadata

logger = logging.getLogger(__name__)


class QAPipeline(BasePipeline):  # type: ignore[type-arg]
    """QA-specific pipeline implementation that extends the base pipeline.

    Note: QAPipeline does not use type parameter because it works with QACtx
    (PipelineContext[QAMetadata]) rather than a schema type. This avoids the
    invariant type parameter issue where BaseStep[QAMetadata] cannot be assigned
    to BaseStep[QASchema].
    
    SUPPRESS: Missing type parameters for BasePipeline is intentional per design
    decision documented in docstring (lines 41-44) to avoid invariant type parameter
    issue. Adding type parameter would break runtime compatibility with QACtx.
    """

    executor: PipelineExecutor
    # registry intentionally not declared - inherited from BasePipeline with correct type

    def __init__(
        self,
        registry: PipelineRegistry[object] | None = None,
        config: PipelineConfiguration | None = None,
        executor: PipelineExecutor | None = None,
        loop_strategy: LoopStrategyProtocol | None = None,
    ) -> None:
        from opencode_pipelines.core.executor import PipelineExecutor
        from opencode_pipelines.qa.loop import DefaultLoopStrategy

        self.executor = executor or PipelineExecutor()

        super().__init__(registry)

        if config:
            self.set_config(config)

        # Inject loop strategy with backward-compatible default
        self.loop_strategy = loop_strategy or DefaultLoopStrategy()

        # Initialize with default QA steps - these are BaseStep[QAMetadata]
        self._initialize_default_steps()

    def _get_required_step(self, slug: str) -> BaseStep[object]:
        """Get a step from the registry or raise RuntimeError if not found."""
        step = self.registry.get_step(slug)
        if step is None:
            raise RuntimeError(f"Required step '{slug}' not found in registry")
        return step

    def _initialize_default_steps(self) -> None:
        """Initialize default QA steps."""
        # Register default QA steps as class instances
        self.register_step(preflight.PreflightStep())
        self.register_step(analyze.AnalyzeStep())
        self.register_step(plan.PlanStep())
        self.register_step(review.ReviewStep())
        self.register_step(implement.ImplementStep())
        self.register_step(run_tests.RunTestsStep())
        self.register_step(validate.ValidateStep())
        self.register_step(evaluate.EvaluateStep())

    def _build_pipeline_blueprint(self, ctx: QACtx) -> LoopSequence:
        """Build the complete QA pipeline blueprint using LoopSequence.

        UPDATED PATTERN: Uses step instances directly via .add_step(step_instance)

        Args:
            ctx: Current pipeline context (used for plan path reference and loop limits)

        Returns:
            Wrapped strategic LoopSequence ready for execution
        """
        # Build tactical sequence using step instances directly (no wrappers)
        tactical_seq = (
            StepSequence()
            .add_step(self._get_required_step("implement"))  # Instance, not ._execute
            .add_step(
                self._get_required_step("run_tests")
            )  # Already sets test_exit_code in _execute
            .add_step(self._get_required_step("evaluate"))
            .add_step(self._get_required_step("validate"))
        )

        def tact_condition(c: PipelineContext[object]) -> bool:
            return not plan_is_complete(c.plan)

        # Create tactical loop using direct LoopSequence instantiation with override support
        tact_max = self.loop_strategy.get_tactical_max_loops(ctx)
        tactical_loop = LoopSequence(
            name="Tactical Loop",
            slug="tactical",
            max_loops=tact_max,
            condition=tact_condition,
            steps=tactical_seq,  # Pass StepSequence directly
            description="Iterative implement-test-validate cycle",
        )

        # Build strategic sequence - no wrapper needed for tactical_loop
        analyze_step = self._get_required_step("analyze")
        plan_step = self._get_required_step("plan")
        review_step = self._get_required_step("review")

        strategic_sequence = (
            StepSequence()
            .add_step(analyze_step)  # Instance directly
            .add_step(plan_step)  # Instance directly
            .add_step(review_step)  # Instance directly
            .add_sequence(tactical_loop)  # Nested loop sequence
        )

        # Create strategic outer loop using direct LoopSequence instantiation with override support
        strat_max = self.loop_strategy.get_strategic_max_loops(ctx)

        def plan_complete_check(c: PipelineContext[object]) -> bool:
            return not plan_is_complete(c.plan)

        return LoopSequence(
            name="Strategic Loop",
            slug="strategic",
            max_loops=strat_max,
            condition=plan_complete_check,
            steps=strategic_sequence,  # Pass StepSequence directly
            description="Higher-level planning and review cycle",
        )

    def run_pipeline(self, context: QACtx) -> None:
        """Run the QA pipeline with nested loop structure using LoopSequence.

        UPDATED PATTERN: Preflight acts as a gate that can short-circuit before main pipeline builds

        Args:
            context: Initial QA context
        """
        # Get preflight step
        preflight_step = self._get_required_step("preflight")

        # Run preflight as gate - can short-circuit before main pipeline builds
        preflight_result = preflight_step._execute(context)  # type: ignore[arg-type]

        if not preflight_result.success:
            logger.warning(f"Preflight failed: {preflight_result.error}")
            return  # Short-circuit - don't build main pipeline

        assert preflight_result.data is not None
        context = preflight_result.data  # type: ignore[assignment]

        # Build complete pipeline blueprint using LoopSequence abstractions
        pipeline_blueprint = self._build_pipeline_blueprint(context)

        # Check if pipeline_blueprint is a callable (wrapped loop) or a Step object
        if hasattr(pipeline_blueprint, "max_loops"):
            pass
        else:
            # Fallback for wrapped loops
            pass

        # Execute through executor (handles all gating and loops)
        result = self.executor.execute(pipeline_blueprint, context)  # type: ignore[arg-type]

        # Handle ExecutionResult from executor
        if isinstance(result, ExecutionResult):
            if not result.success:
                logger.error(f"Pipeline failed: {result.error}")
                return
            assert result.data is not None
            context = result.data

        # Generate final report (EAFY pattern - optional, non-fatal operation)
        with contextlib.suppress(FileNotFoundError, PermissionError):
            from opencode_pipelines.qa.steps.report import ReportStep

            ReportStep()._execute(context, pipeline_outcome="complete")

    def run_pipeline_with_config(
        self, context: QACtx, config: PipelineConfiguration
    ) -> None:
        """Run the pipeline with a specific configuration."""
        orchestrator = PipelineOrchestrator(self.registry, config)
        # QACtx (PipelineContext[QAMetadata]) is compatible at runtime since
        # orchestrator only accesses generic context fields. Type cast is safe.
        orchestrator.run_pipeline_with_config(
            cast("PipelineContext[object]", context), config
        )

    def get_step_sequence(self) -> list[str]:
        """Get the default step sequence for QA pipeline, derived from registered steps."""
        return self.registry.get_step_slugs()
