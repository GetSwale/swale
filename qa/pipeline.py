from __future__ import annotations
# QA Pipeline Implementation

from typing import Any, Optional, TYPE_CHECKING, TypeVar, cast

if TYPE_CHECKING:
    from opencode_pipelines.core.executor import PipelineExecutor
    from opencode_pipelines.core.pipeline_registry import PipelineRegistry
    from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
from dataclasses import replace
from datetime import datetime

T = TypeVar("T")
from opencode_pipelines.core.plan import (
    BasePipeline, PlanFile,
    plan_is_complete, validate_plan_detailed, snapshot_plan
)
from opencode_pipelines.core.models import PipelineContext, PipelineState, Status, ReviewStatus
from opencode_pipelines.core.steps import StepSequence, LoopSequence
from opencode_pipelines.qa.plan_validator import validate_qa_plan_features, QASchema
from opencode_pipelines.qa.models import QAMetadata, QACtx
from opencode_pipelines.core.exceptions import (
    PipelineStop, MaxLoopsExceeded, HumanReviewRequired
)
from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
from opencode_pipelines.core.orchestrator import PipelineOrchestrator
from opencode_pipelines.qa.steps import preflight, analyze, plan, review, implement, run_tests, validate, evaluate, report


class QAPipeline(BasePipeline[QAMetadata]):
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
        registry: Optional['PipelineRegistry[object]'] = None,
        config: Optional['PipelineConfiguration'] = None,
        executor: Optional['PipelineExecutor[QAMetadata]'] = None
    ) -> None:
        from opencode_pipelines.core.executor import PipelineExecutor
        self.executor = executor or PipelineExecutor[QAMetadata]()

        if registry is not None:
            # Cast to QAMetadata type - intentional due to registry parameter design
            super().__init__(cast(PipelineRegistry[QAMetadata], registry))
        else:
            super().__init__()

        if config:
            self.set_config(config)

        # Initialize with default QA steps - these are BaseStep[QAMetadata]
        self._initialize_default_steps()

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

    def _tactical_sequence(self, ctx: QACtx) -> StepSequence[QAMetadata]:
        """Create the tactical sequence for implement -> run_tests -> validate."""
        implement_step = self.registry.get_step("implement")
        if implement_step is None:
            raise RuntimeError("Implement step not found in registry")
        
        run_tests_step = self.registry.get_step("run_tests")
        if run_tests_step is None:
            raise RuntimeError("Run tests step not found in registry")
        
        evaluate_step = self.registry.get_step("evaluate")
        if evaluate_step is None:
            raise RuntimeError("Evaluate step not found in registry")
        
        validate_step = self.registry.get_step("validate")
        if validate_step is None:
            raise RuntimeError("Validate step not found in registry")

        def execute_run_tests(c: QACtx) -> QACtx:
            """Execute run_tests step and capture exit code in metadata."""
            assert run_tests_step is not None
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

        implement_step_local = implement_step
        evaluate_step_local = evaluate_step
        validate_step_local = validate_step

        def impl_execute(c: QACtx) -> QACtx:
            return implement_step_local._execute(c)
        
        def eval_execute(c: QACtx) -> QACtx:
            return evaluate_step_local._execute(c)
        
        def val_execute(c: QACtx) -> QACtx:
            return validate_step_local._execute(c)

        return (StepSequence[QAMetadata]()
                .add_step("implement", "Implement", impl_execute)
                .add_step("run_tests", "Run Tests", execute_run_tests)
                .add_step("evaluate", "Evaluate", eval_execute)
                .add_step("validate", "Validate", val_execute))

    def _strategic_sequence(self, ctx: QACtx) -> StepSequence[QAMetadata]:
        """Create the strategic sequence for analyze -> plan -> review."""
        analyze_step = self.registry.get_step("analyze")
        if analyze_step is None:
            raise RuntimeError("Analyze step not found in registry")
        
        plan_step = self.registry.get_step("plan")
        if plan_step is None:
            raise RuntimeError("Plan step not found in registry")
        
        review_step = self.registry.get_step("review")
        if review_step is None:
            raise RuntimeError("Review step not found in registry")

        return (StepSequence[QAMetadata]()
                .add_step("analyze", "Analyze", lambda c: analyze_step._execute(c))
                .add_step("plan", "Plan", lambda c: plan_step._execute(c))
                .add_step("review", "Review", lambda c: review_step._execute(c)))

    def _update_tactical_state(self, ctx: QACtx) -> QACtx:
        """Update tactical loop state and counters.

        Persists loop iteration data to plan file for checkpoint recovery.

        Args:
            ctx: QA context with metadata containing tactical_iteration

        Returns:
            Context unchanged (side effect writes to plan file)
        """
        pf = PlanFile(ctx.plan, schema=QASchema())
        state = pf.read_state()

        tact_iter = ctx.metadata.tactical_iteration
        tact_max = ctx.metadata.tactical_max_loops

        from dataclasses import replace
        state = replace(
            state,
            loop_count=ctx.total_loops,
            last_action=f"orchestrator-script — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        pf.write_state(state)

        print("  ────────────────────────────────────")
        print(f"    Tactical Loop {tact_iter} of {tact_max} (Total Loops: {ctx.total_loops})")
        print("  ────────────────────────────────────")

        return ctx

    def _update_strategic_state(self, ctx: QACtx) -> QACtx:
        """Update strategic loop state and counters.

        Increments strategic iteration counter and validates against max_loops limit.

        Args:
            ctx: QA context with metadata containing strategic_iteration

        Raises:
            MaxLoopsExceeded: When strategic_max_loops is reached

        Returns:
            Updated context with incremented strategic_iteration
        """
        strat_iter = ctx.metadata.strategic_iteration
        strat_max = ctx.metadata.strategic_max_loops

        from dataclasses import replace
        new_metadata = replace(ctx.metadata, strategic_iteration=strat_iter + 1)
        new_ctx = ctx.replace(metadata=new_metadata)

        if strat_iter >= strat_max:
            raise MaxLoopsExceeded(f"Max strategic loops ({strat_max}) reached")

        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print(f"  Strategic Loop {strat_iter} of {strat_max}")
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

        # Read previous plan's activity log for parity
        try:
            pf = PlanFile(ctx.plan, schema=QASchema())
            state = pf.read_state()
            if state.activity:
                PlanFile(ctx.plan, schema=QASchema()).append_activity(
                    f"[Recovering from strategic loop {strat_iter - 1}]\n{state.activity}"
                )
        except Exception:
            pass

        return new_ctx

    def _update_plan_statuses(self, ctx: QACtx) -> QACtx:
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
        from opencode_pipelines.core.plan import PlanFile
        from dataclasses import replace
        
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
            print(f"  ⚠️ Status update failed (non-fatal): {e}")
            return ctx

    def _build_pipeline_blueprint(self, ctx: QACtx) -> LoopSequence[QAMetadata]:
        """Build the complete QA pipeline blueprint using LoopSequence.

        Args:
            ctx: Current pipeline context (used for plan path reference and loop limits)

        Returns:
            Configured strategic LoopSequence ready for execution
        """
        # Build tactical sequence (inner loop)
        tactical_seq = self._tactical_sequence(ctx)

        def tact_condition(c: QACtx) -> bool:
            return not plan_is_complete(c.plan)

        # Create tactical loop using direct LoopSequence instantiation with override support
        tact_max = ctx.metadata.tactical_max_loops
        tactical_loop = LoopSequence[QAMetadata](
            name="Tactical Loop",
            slug="tactical",
            max_loops=tact_max,
            condition=tact_condition,
            steps=tactical_seq,
            description="Iterative implement-test-validate cycle"
        )

        # Wrap tactical loop with state update step
        def run_tactical_with_state(loop_ctx: QACtx) -> QACtx:
            loop_ctx = self._update_tactical_state(loop_ctx)
            return tactical_loop._execute(loop_ctx)

        # Build strategic sequence containing analyze -> plan -> review -> tactical loop
        analyze_step = self.get_step("analyze")
        if analyze_step is None:
            raise RuntimeError("Analyze step not found in registry")
        
        plan_step = self.get_step("plan")
        if plan_step is None:
            raise RuntimeError("Plan step not found in registry")
        
        review_step = self.get_step("review")
        if review_step is None:
            raise RuntimeError("Review step not found in registry")

        if analyze_step is None or plan_step is None or review_step is None:
            raise RuntimeError("Required steps not found in registry")

        strategic_sequence = (StepSequence[QAMetadata]()
                              .add_step("analyze", "Analyze", lambda c: analyze_step._execute(c))
                              .add_step("plan", "Plan", lambda c: plan_step._execute(c))
                              .add_step("review", "Review", lambda c: review_step._execute(c))
                              .add_step("tactical_loop_with_state", "Tactical Loop with State", run_tactical_with_state))

        # Create strategic outer loop using direct LoopSequence instantiation with override support
        strat_max = ctx.metadata.strategic_max_loops
        
        def plan_complete_check(c: QACtx) -> bool:
            return not plan_is_complete(c.plan)

        strategic_loop = LoopSequence[QAMetadata](
            name="Strategic Loop",
            slug="strategic",
            max_loops=strat_max,
            condition=plan_complete_check,
            steps=strategic_sequence,
            description="Higher-level planning and review cycle"
        )

        return strategic_loop

    def run_pipeline(self, context: QACtx) -> None:
        """Run the QA pipeline with nested loop structure using LoopSequence."""
        from opencode_pipelines.core.executor import PipelineExecutor

        # Use the orchestrator to run the pipeline with the registered steps
        orchestrator = PipelineOrchestrator(self.registry, self.config)

        # First run preflight step using executor
        preflight_step = self.get_step("preflight")
        if preflight_step is None:
            raise RuntimeError("Preflight step not found in registry")

        def preflight_execute(ctx: QACtx) -> QACtx:
            return preflight_step._execute(ctx)

        if context.start_at is not None:
            preflight_seq = StepSequence[QAMetadata](start_at=context.start_at)
        else:
            preflight_seq = StepSequence[QAMetadata]()

        executor = PipelineExecutor[QAMetadata]()
        result = executor.execute(preflight_seq, context)
        if result is None:
             print("  ⚠️  Preflight execution returned None, using original context.")
             result = context
        context = result

        # Build complete pipeline blueprint using LoopSequence abstractions
        pipeline_blueprint = self._build_pipeline_blueprint(context)

        # Execute through executor (handles all gating and loops)
        executor.execute(pipeline_blueprint, context)

        # Generate final report
        try:
            from opencode_pipelines.qa.steps.report import ReportStep
            ReportStep()._execute(context, pipeline_outcome="complete")
        except Exception as e:
            print(f"  ⚠️  Report generation failed (non-fatal): {e}")

    def run_pipeline_with_config(self, context: QACtx, config: PipelineConfiguration) -> None:
        """Run the pipeline with a specific configuration."""
        orchestrator = PipelineOrchestrator(self.registry, config)
        orchestrator.run_pipeline_with_config(context, config)

    def get_step_sequence(self) -> list[str]:
        """Get the default step sequence for QA pipeline, derived from registered steps."""
        return self.registry.get_step_slugs()
