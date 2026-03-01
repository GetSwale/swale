# QA Pipeline Implementation

from typing import Any, Optional
from dataclasses import replace
from datetime import datetime
from opencode_pipelines.core.blueprint import BasePipeline, PipelineContext, StepSequence, PlanFile, PipelineStop, MaxLoopsExceeded, HumanReviewRequired, PipelineState, Status, ReviewStatus, plan_is_complete, validate_plan_detailed, snapshot_plan
from opencode_pipelines.core.pipeline_registry import PipelineRegistry
from opencode_pipelines.core.pipeline_configuration import PipelineConfiguration
from opencode_pipelines.core.orchestrator import PipelineOrchestrator
from opencode_pipelines.qa.steps import preflight, analyze, plan, review, implement, run_tests, validate, evaluate
from opencode_pipelines.qa.steps import report


class QAPipeline(BasePipeline):
    """QA-specific pipeline implementation that extends the base pipeline."""

    def __init__(self, registry: Optional[PipelineRegistry] = None, config: Optional[PipelineConfiguration] = None):
        super().__init__(registry, config)

        # Initialize with default QA steps
        self._initialize_default_steps()

    def _initialize_default_steps(self):
        """Initialize default QA steps."""
        # Register default QA steps with wrapper to satisfy interface requirements
        self.register_step(self._wrap_step(preflight, "preflight"))
        self.register_step(self._wrap_step(analyze, "analyze"))
        self.register_step(self._wrap_step(plan, "plan"))
        self.register_step(self._wrap_step(review, "review"))
        self.register_step(self._wrap_step(implement, "implement"))
        self.register_step(self._wrap_step(run_tests, "run_tests"))
        self.register_step(self._wrap_step(validate, "validate"))
        self.register_step(self._wrap_step(evaluate, "evaluate"))

    def _wrap_step(self, module, slug):
        """Wrap a step module to satisfy the PipelineStepInterface."""
        # Create a simple wrapper class that implements the interface
        class StepWrapper:
            def __init__(self, module, slug):
                self.module = module
                self._slug = slug

            @property
            def slug(self):
                return self._slug

            @property
            def name(self):
                return self._slug.replace('_', ' ').title()

            def should_run(self, context):
                return True

            def run(self, context):
                # Call the module's run function with proper context
                return self.module.run(context)

        return StepWrapper(module, slug)

    def _tactical_sequence(self, ctx: PipelineContext) -> StepSequence:
        """Create the tactical sequence for implement -> run_tests -> validate."""
        return (StepSequence()
                .add(implement.SLUG, "Implement", lambda c: (implement.run(c), c)[1])
                .add(run_tests.SLUG, "Run Tests", lambda c: replace(c, test_exit_code=run_tests.run(c)))
                .add(evaluate.SLUG, "Evaluate", lambda c: (evaluate.run(c), c)[1])
                .add(validate.SLUG, "Validate", lambda c: (validate.run(c), c)[1]))

    def _strategic_sequence(self, ctx: PipelineContext) -> StepSequence:
        """Create the strategic sequence for analyze -> plan -> review -> tactical loop."""

        # Determine effective start_at for this sequence
        tactical_slugs = ['implement', 'run_tests', 'validate', 'evaluate']
        effective_start_at = ctx.start_at
        if ctx.start_at in tactical_slugs:
            effective_start_at = 'tactical'

        seq = StepSequence(start_at=effective_start_at)

        return (seq
                .add(analyze.SLUG, "Analyze", lambda c: (analyze.run(c), c)[1])
                .add(plan.SLUG, "Plan", lambda c: (plan.run(c), c)[1])
                .add(review.SLUG, "Review", lambda c: (review.run(c), c)[1])
                .add_loop("tactical", "Tactical Loop", self._tactical_iteration, lambda c: not plan_is_complete(c.plan), "max_tactical_retries"))

    def _update_tactical_state(self, ctx: PipelineContext) -> PipelineContext:
        """Update tactical loop state and counters."""
        ctx = replace(
            ctx,
            tactical_loop=ctx.tactical_loop + 1,
            total_loops=ctx.total_loops + 1,
        )

        pf = PlanFile(ctx.plan)
        state = pf.read_state()
        state = replace(
            state,
            loop_count=ctx.total_loops,
            last_action=f"orchestrator-script — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )
        pf.write_state(state)

        print("  ────────────────────────────────────")
        print(f"    Tactical Loop {ctx.tactical_loop} of {ctx.max_tactical_retries} (Total Loops: {ctx.total_loops})")
        print("  ────────────────────────────────────")
        return ctx

    def _update_strategic_state(self, ctx: PipelineContext) -> PipelineContext:
        """Update strategic loop state and counters."""
        ctx = replace(ctx, strategic_loop=ctx.strategic_loop + 1)
        if ctx.strategic_loop > ctx.max_strategic_loops:
            raise MaxLoopsExceeded(f"Max strategic loops ({ctx.max_strategic_loops}) reached")

        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print(f"  Strategic Loop {ctx.strategic_loop} of {ctx.max_strategic_loops}")
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

        # Read previous plan's activity log for parity
        try:
            pf = PlanFile(ctx.plan)
            state = pf.read_state()
            if state.activity:
                PlanFile(ctx.plan).append_activity(f"[Recovering from strategic loop {ctx.strategic_loop - 1}]\n{state.activity}")
        except Exception:
            pass

        return ctx

    def _tactical_iteration(self, ctx: PipelineContext) -> PipelineContext:
        """Execute one tactical iteration (implement -> run_tests -> validate)."""
        ctx = self._update_tactical_state(ctx)
        ctx = self._tactical_sequence(ctx).run(ctx)

        # Reset start_at after the first tactical iteration execution
        if ctx.start_at is not None:
            ctx = replace(ctx, start_at=None)

        return ctx

    def _strategic_iteration(self, ctx: PipelineContext) -> PipelineContext:
        """Execute one strategic iteration (analyze -> plan -> review -> tactical loop)."""
        ctx = self._update_strategic_state(ctx)

        # Use the full strategic sequence
        ctx = self._strategic_sequence(ctx).run(ctx)

        # Reset start_at after first tactical iteration (if we ever use it again in this context)
        if ctx.start_at is not None:
            ctx = replace(ctx, start_at=None)

        return ctx

    def run_pipeline(self, context: PipelineContext) -> None:
        """Run the QA pipeline with nested loop structure."""
        # Use the orchestrator to run the pipeline with the registered steps
        orchestrator = PipelineOrchestrator(self.registry, self.config)

        # First run preflight step
        preflight_seq = StepSequence(start_at=context.start_at)
        preflight_seq = preflight_seq.add(preflight.SLUG, "Preflight", lambda ctx: (preflight.run(ctx), ctx)[1])
        context = preflight_seq.run(context)

        # Then run the main pipeline loop with nested structure
        # The loop continues until plan is complete
        while not plan_is_complete(context.plan):
            context = self._strategic_iteration(context)

            # Break if plan is complete
            if plan_is_complete(context.plan):
                break

        # Generate final report
        try:
            report.run(context, pipeline_outcome="complete")
        except Exception as e:
            print(f"  ⚠️  Report generation failed (non-fatal): {e}")

    def run_pipeline_with_config(self, context: PipelineContext, config: PipelineConfiguration) -> None:
        """Run the pipeline with a specific configuration."""
        orchestrator = PipelineOrchestrator(self.registry, config)
        orchestrator.run_pipeline_with_config(context, config)

    def get_step_sequence(self) -> list[str]:
        """Get the default step sequence for QA pipeline, derived from registered steps."""
        return self.registry.get_step_slugs()
