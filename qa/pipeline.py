from __future__ import annotations
# QA Pipeline Implementation

import logging
from dataclasses import replace
from datetime import datetime
from typing import Any, Optional, TYPE_CHECKING, TypeVar, cast

from opencode_pipelines.core.plan import (
    BasePipeline, PlanFile,
    plan_is_complete,
)
from opencode_pipelines.qa.plan_validator import QASchema
from opencode_pipelines.core.models import Status
from opencode_pipelines.core.steps import StepSequence, LoopSequence
from opencode_pipelines.core.exceptions import (
    MaxLoopsExceeded
)
from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
from opencode_pipelines.core.orchestrator import PipelineOrchestrator
from opencode_pipelines.qa.steps import (
    preflight, analyze, plan, review, implement, run_tests, validate, evaluate
)

if TYPE_CHECKING:
    from opencode_pipelines.core.executor import PipelineExecutor
    from opencode_pipelines.qa.models import QAMetadata, QACtx
    from opencode_pipelines.core.steps.base import BaseStep

logger = logging.getLogger(__name__)


class QAPipeline(BasePipeline["QAMetadata"]):
    """QA-specific pipeline implementation that extends the base pipeline.

    Note: QAPipeline does not use type parameter because it works with QACtx
    (PipelineContext[QAMetadata]) rather than a schema type. This avoids the
    invariant type parameter issue where BaseStep[QAMetadata] cannot be assigned
    to BaseStep[QASchema].
    """

    executor: "PipelineExecutor[QAMetadata]"
    # registry intentionally not declared - inherited from BasePipeline with correct type

    def __init__(
        self,
        registry: Optional[PipelineRegistry[Any]] = None,
        config: Optional[PipelineConfiguration] = None,
        executor: Optional["PipelineExecutor[QAMetadata]"] = None
    ) -> None:
        from opencode_pipelines.core.executor import PipelineExecutor
        self.executor = executor or PipelineExecutor()

        if registry is not None:
            # Cast to QAMetadata type - intentional due to registry parameter design
            super().__init__(cast(PipelineRegistry["QAMetadata"], registry))
        else:
            super().__init__()

        if config:
            self.set_config(config)

        # Initialize with default QA steps - these are BaseStep[QAMetadata]
        self._initialize_default_steps()

    def _get_required_step(self, slug: str) -> "BaseStep[QAMetadata]":
        """Get a step from the registry or raise RuntimeError if not found."""
        step = self.registry.get_step(slug)
        if step is None:
            raise RuntimeError(f"Required step '{slug}' not found in registry")
        return cast("BaseStep[QAMetadata]", step)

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

    def _tactical_sequence(self, ctx: "QACtx") -> StepSequence["QAMetadata"]:
        """Create the tactical sequence for implement -> run_tests -> validate."""
        implement_step = self._get_required_step("implement")
        run_tests_step = self._get_required_step("run_tests")
        evaluate_step = self._get_required_step("evaluate")
        validate_step = self._get_required_step("validate")

        def execute_run_tests(c: "QACtx") -> "QACtx":
            """Execute run_tests step and capture exit code in metadata."""
            result = run_tests_step._execute(c)
            # Update metadata with test results (safely handle result type)
            test_exit_code = None
            if hasattr(result, 'metadata') and hasattr(result.metadata, 'test_exit_code'):
                test_exit_code = result.metadata.test_exit_code
            new_metadata = replace(
                c.metadata,
                test_exit_code=test_exit_code
            )
            return c.replace(metadata=new_metadata)

        return (StepSequence["QAMetadata"]()
                .add_step("implement", "Implement", implement_step._execute)
                .add_step("run_tests", "Run Tests", execute_run_tests)
                .add_step("evaluate", "Evaluate", evaluate_step._execute)
                .add_step("validate", "Validate", validate_step._execute)
                .add_step("sync_status", "Sync Plan Status", self._update_plan_statuses))

    def _strategic_sequence(self, ctx: "QACtx") -> StepSequence["QAMetadata"]:
        """Create the strategic sequence for analyze -> plan -> review."""
        analyze_step = self._get_required_step("analyze")
        plan_step = self._get_required_step("plan")
        review_step = self._get_required_step("review")

        return (StepSequence["QAMetadata"]()
                .add_step("analyze", "Analyze", analyze_step._execute)
                .add_step("plan", "Plan", plan_step._execute)
                .add_step("review", "Review", review_step._execute)
                .add_step("sync_status", "Sync Plan Status", self._update_plan_statuses))

    def _update_tactical_state(self, ctx: "QACtx") -> "QACtx":
        """Update tactical loop state and counters.

        Persists loop iteration data to plan file for checkpoint recovery.

        Args:
            ctx: QA context with metadata containing tactical_iteration

        Returns:
            Context with refreshed metadata statuses
        """
        # Sync status from plan file first to ensure metadata is up to date
        ctx = self._update_plan_statuses(ctx)

        pf = PlanFile(ctx.plan, schema=QASchema())
        state = pf.read_state()

        tact_iter = ctx.metadata.tactical_iteration
        tact_max = ctx.metadata.tactical_max_loops

        state = replace(
            state,
            loop_count=ctx.total_loops,
            last_action=f"orchestrator-script — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        pf.write_state(state)

        logger.info("  ────────────────────────────────────")
        logger.info(f"    Tactical Loop {tact_iter} of {tact_max} (Total Loops: {ctx.total_loops})")
        logger.info("  ────────────────────────────────────")

        return ctx

    def _update_strategic_state(self, ctx: "QACtx") -> "QACtx":
        """Update strategic loop state and counters.

        Increments strategic iteration counter and validates against max_loops limit.

        Args:
            ctx: QA context with metadata containing strategic_iteration

        Raises:
            MaxLoopsExceeded: When strategic_max_loops is reached

        Returns:
            Updated context with incremented strategic_iteration and refreshed statuses
        """
        # Sync status from plan file first to ensure metadata is up to date
        ctx = self._update_plan_statuses(ctx)

        strat_iter = ctx.metadata.strategic_iteration
        strat_max = ctx.metadata.strategic_max_loops

        new_metadata = replace(ctx.metadata, strategic_iteration=strat_iter + 1)
        new_ctx = ctx.replace(metadata=new_metadata)

        if strat_iter >= strat_max:
            raise MaxLoopsExceeded(f"Max strategic loops ({strat_max}) reached")

        logger.info("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        logger.info(f"  Strategic Loop {strat_iter} of {strat_max}")
        logger.info("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

        # Read previous plan's activity log for parity
        try:
            pf = PlanFile(ctx.plan, schema=QASchema())
            state = pf.read_state()
            if state.activity:
                pf.append_activity(
                    f"[Recovering from strategic loop {strat_iter - 1}]\n{state.activity}"
                )
        except Exception as e:
            logger.debug(f"Failed to read activity log for parity: {e}")

        return new_ctx

    def _update_plan_statuses(self, ctx: "QACtx") -> "QACtx":
        """Update QA-specific statuses from the plan file.

        This method parses the markdown plan to extract current status values
        and updates the metadata accordingly. It is domain-specific logic that
        should never be called from core.

        Args:
            ctx: QA context with plan path available

        Returns:
            Updated context with refreshed metadata statuses

        Example:
            >>> pipeline = QAPipeline()
            >>> new_ctx = pipeline._update_plan_statuses(ctx)
            >>> assert new_ctx.metadata.plan_status == PlanStatus("REVIEW_COMPLETE")
        """
        try:
            pf = PlanFile(ctx.plan, schema=QASchema())
            state = pf.read_state()

            # Update metadata with latest plan status values
            new_metadata = replace(
                ctx.metadata,
                plan_status=state.plan_status,  # type: ignore[arg-type]
                implementation_status=state.implementation_status,  # type: ignore[arg-type]
                validation_status=state.validation_status  # type: ignore[arg-type]
            )

            return ctx.replace(metadata=new_metadata)

        except Exception as e:
            # Graceful degradation - if we can't read the plan, keep existing statuses
            logger.warning(f"  ⚠️ Status update failed (non-fatal): {e}")
            return ctx

    def _build_pipeline_blueprint(self, ctx: "QACtx") -> "Any":
        """Build the complete QA pipeline blueprint using LoopSequence.

        Args:
            ctx: Current pipeline context (used for plan path reference and loop limits)

        Returns:
            Wrapped strategic LoopSequence ready for execution
        """
        # Build tactical sequence (inner loop)
        tactical_seq = self._tactical_sequence(ctx)

        def tact_condition(c: "QACtx") -> bool:
            return not plan_is_complete(c.plan)

        # Create tactical loop using direct LoopSequence instantiation with override support
        tact_max = ctx.metadata.tactical_max_loops
        tactical_loop = LoopSequence["QAMetadata"](
            name="Tactical Loop",
            slug="tactical",
            max_loops=tact_max,
            condition=tact_condition,
            steps=tactical_seq,
            description="Iterative implement-test-validate cycle"
        )

        # Wrap tactical loop with state update step
        def run_tactical_with_state(loop_ctx: "QACtx") -> "QACtx":
            loop_ctx = self._update_tactical_state(loop_ctx)
            return tactical_loop._execute(loop_ctx)

        # Build strategic sequence containing analyze -> plan -> review -> tactical loop
        analyze_step = self._get_required_step("analyze")
        plan_step = self._get_required_step("plan")
        review_step = self._get_required_step("review")

        strategic_sequence = (StepSequence["QAMetadata"]()
                              .add_step("analyze", "Analyze", analyze_step._execute)
                              .add_step("plan", "Plan", plan_step._execute)
                              .add_step("review", "Review", review_step._execute)
                              .add_step("sync_status", "Sync Plan Status", self._update_plan_statuses)
                              .add_step("tactical_loop_with_state", "Tactical Loop with State", run_tactical_with_state))

        # Create strategic outer loop using direct LoopSequence instantiation with override support
        strat_max = ctx.metadata.strategic_max_loops

        def plan_complete_check(c: "QACtx") -> bool:
            return not plan_is_complete(c.plan)

        strategic_loop = LoopSequence["QAMetadata"](
            name="Strategic Loop",
            slug="strategic",
            max_loops=strat_max,
            condition=plan_complete_check,
            steps=strategic_sequence,
            description="Higher-level planning and review cycle"
        )

        # Wrap strategic loop with state update step
        def run_strategic_with_state(loop_ctx: "QACtx") -> "QACtx":
            loop_ctx = self._update_strategic_state(loop_ctx)
            return strategic_loop._execute(loop_ctx)

        return run_strategic_with_state

    def run_pipeline(self, context: "QACtx") -> None:
        """Run the QA pipeline with nested loop structure using LoopSequence."""
        from opencode_pipelines.core.executor import PipelineExecutor

        # First run preflight step using executor
        preflight_step = self._get_required_step("preflight")

        if context.start_at is not None:
            preflight_seq = StepSequence["QAMetadata"](start_at=context.start_at)
        else:
            preflight_seq = StepSequence["QAMetadata"]()

        executor = PipelineExecutor["QAMetadata"]()
        result = executor.execute(preflight_seq, context)
        if result is None:
            logger.warning("  ⚠️  Preflight execution returned None, using original context.")
            result = context
        context = result

        # Build complete pipeline blueprint using LoopSequence abstractions
        pipeline_blueprint = self._build_pipeline_blueprint(context)

        # Check if pipeline_blueprint is a callable (wrapped loop) or a Step object
        if hasattr(pipeline_blueprint, 'max_loops'):
            max_loops = pipeline_blueprint.max_loops
        else:
            # Fallback for wrapped loops
            max_loops = context.metadata.strategic_max_loops

        # Execute through executor (handles all gating and loops)
        executor.execute(pipeline_blueprint, context)

        # Generate final report
        try:
            from opencode_pipelines.qa.steps.report import ReportStep
            ReportStep()._execute(context, pipeline_outcome="complete")
        except Exception as e:
            logger.warning(f"  ⚠️  Report generation failed (non-fatal): {e}")

    def run_pipeline_with_config(self, context: "QACtx", config: PipelineConfiguration) -> None:
        """Run the pipeline with a specific configuration."""
        orchestrator = PipelineOrchestrator(self.registry, config)
        orchestrator.run_pipeline_with_config(context, config)

    def get_step_sequence(self) -> list[str]:
        """Get the default step sequence for QA pipeline, derived from registered steps."""
        return self.registry.get_step_slugs()
