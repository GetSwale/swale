"""Execute next pending subtask using StepStateManager pattern."""

from __future__ import annotations

import os
from pathlib import Path

from opencode_pipelines.blueprint_implementer.models import BlueprintImplementerMetadata
from opencode_pipelines.blueprint_implementer.steps.step_states import (
    BlueprintStepState,
    BlueprintStepStateManager,
    SubtaskCompletionStatus,
)
from opencode_pipelines.core.context import PipelineContext
from opencode_pipelines.core.interfaces import CommandRunnerProtocol
from opencode_pipelines.core.models.error import Error, ErrorCategory
from opencode_pipelines.core.models.execution_result import ExecutionResult
from opencode_pipelines.core.models.step_state import StepStateManager
from opencode_pipelines.core.steps.base import BaseStep
from opencode_pipelines.core.utils.retry_strategies import (
    DefaultRetryStrategy,
    RetryStrategyProtocol,
)

# Determine PROJECT_ROOT using environment variable or relative path calculation
_env_root = os.environ.get("BLUEPRINT_IMPL_PROJECT_ROOT")
PROJECT_ROOT: Path = (
    Path(_env_root).resolve()
    if _env_root
    else (Path(__file__).parent.parent.parent.parent.resolve())
)
OC_RUN: Path = PROJECT_ROOT / ".opencode/bin/oc-run.sh"

BlueprintImplementerCtx = PipelineContext[BlueprintImplementerMetadata]


class RunNextSubtaskAgentStep(BaseStep[BlueprintImplementerMetadata]):
    """Execute agent for next pending subtask using StepStateManager.

    This step processes ONE pending/failed subtask per execution, enabling safe
    retry semantics through separation of validation from state application.

    Attributes:
        step_manager: BlueprintStepStateManager instance for tracking subtask states
    """

    def __init__(
        self,
        retry_strategy: RetryStrategyProtocol | None = None,
    ) -> None:
        """Initialize RunNextSubtaskAgentStep with constructor injection of retry strategy.

        Args:
            retry_strategy: Optional RetryStrategyProtocol instance for backoff logic.
                If not provided, uses DefaultRetryStrategy().
        """
        super().__init__(name="run_next_subtask_agent", slug="run_next_subtask_agent")
        self.step_manager: StepStateManager[BlueprintStepState] = StepStateManager(
            retry_strategy=retry_strategy or DefaultRetryStrategy()
        )

    def _execute(
        self, ctx: BlueprintImplementerCtx
    ) -> ExecutionResult[BlueprintImplementerCtx]:
        """Get next pending subtask and run agent for it only.

        Args:
            ctx: Pipeline context containing dynamic_fields with target_dir, runner, timeout, sorted_subtasks

        Returns:
            ExecutionResult with updated context on success, or error
        """
        # Use dynamic_fields instead of direct ctx attribute access (parent spec Section 2.4)
        target_dir_val = ctx.dynamic_fields.get("target_dir")
        if not isinstance(target_dir_val, Path):
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message="target_dir required in dynamic_fields",
                    details={"field": "target_dir"},
                ),
                data=None,
            )

        # Retrieve existing step manager instead of creating new one
        step_manager_val = ctx.dynamic_fields.get("step_manager")
        if not isinstance(step_manager_val, BlueprintStepStateManager):
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message="step_manager required in dynamic_fields - run discover_blueprints first",
                    details={"field": "step_manager"},
                ),
                data=None,
            )

        self.step_manager = step_manager_val

        # Get sorted subtasks from context (discovered and sorted by previous steps)
        sorted_subtasks_val = ctx.dynamic_fields.get("sorted_subtasks")
        if not isinstance(sorted_subtasks_val, list):
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message="sorted_subtasks required in dynamic_fields",
                    details={"field": "sorted_subtasks"},
                ),
                data=None,
            )

        subtasks: list[tuple[str, Path]] = sorted_subtasks_val

        # Use StepStateManager for iteration with resume logic
        failure_count = 0

        for prefix, blueprint_path in subtasks:
            state = self.step_manager.get_or_create(prefix)

            # Use core should_retry() instead of manual checkpoint checks (parent spec line 294)
            if (
                not state.should_retry()
                and state.status != SubtaskCompletionStatus.PENDING
            ):
                print(f"Skipping completed subtask: {prefix}")
                continue

            # Transition to in_progress using core state machine methods
            state.transition_to(SubtaskCompletionStatus.IN_PROGRESS)

            try:
                # Execute agent via CommandRunnerProtocol
                runner_val = ctx.dynamic_fields.get("runner")
                if not isinstance(runner_val, CommandRunnerProtocol):
                    return ExecutionResult(
                        success=False,
                        error=Error(
                            category=ErrorCategory.STEP_EXECUTION_ERROR,
                            message="runner required in dynamic_fields",
                            details={"field": "runner"},
                        ),
                        data=None,
                    )

                timeout_value = ctx.dynamic_fields.get("timeout")
                timeout_seconds: int = (
                    timeout_value if isinstance(timeout_value, int) else 600
                )
                agent_result = self._run_agent(
                    blueprint_path,
                    runner_val,
                    timeout_seconds,
                )

                if not agent_result.success:
                    error_msg = (
                        agent_result.error.message
                        if agent_result.error is not None
                        and hasattr(agent_result.error, "message")
                        else str(agent_result.error)
                        if agent_result.error
                        else "Agent execution failed"
                    )
                    state.record_failure(error_msg or "Agent execution failed")
                    failure_count += 1
                    continue

                # Run gates via GatingManagerProtocol (if available in ctx)
                agent_output = agent_result.data or ""
                gate_results = self._run_gates(blueprint_path, agent_output)

                if not all(g.success for g in gate_results):
                    error_msg = (
                        gate_results[-1].error.message
                        if gate_results[-1].error is not None
                        and hasattr(gate_results[-1].error, "message")
                        else str(gate_results[-1].error)
                        if gate_results[-1].error
                        else "Gate validation failed"
                    )
                    state.record_failure(error_msg or "Gate validation failed")
                    failure_count += 1
                else:
                    # All gates passed — mark complete using core method
                    state.mark_complete()

            except (OSError, FileNotFoundError) as e:
                state.record_failure(f"IO error during execution: {e}")
                failure_count += 1

        return ExecutionResult(
            success=failure_count == 0,
            data=ctx,
        )

    def _run_agent(
        self,
        blueprint_path: Path,
        runner: CommandRunnerProtocol,
        timeout_seconds: int,
    ) -> ExecutionResult[str]:
        """Invoke _bp-imp agent via oc-run.

        Args:
            blueprint_path: Path to the blueprint.md file
            runner: CommandRunnerProtocol instance for command execution
            timeout_seconds: Timeout in seconds for agent invocation

        Returns:
            ExecutionResult with log path on success, or error
        """
        translated_prompt = blueprint_path.read_text(encoding="utf-8")

        env = os.environ.copy()
        env["OPENCODE_NO_TTY"] = "true"

        log_path = blueprint_path.parent / f"{blueprint_path.stem}.log.md"

        ec = runner.run(
            [
                "bash",
                str(OC_RUN),
                "run",
                "--agent",
                "_bp-imp",
                translated_prompt,
            ],
            log_file=log_path,
            env=env,
            timeout=timeout_seconds,
        )

        if ec != 0:
            return ExecutionResult(
                success=False,
                error=Error(
                    category=ErrorCategory.STEP_EXECUTION_ERROR,
                    message=f"Agent execution failed with exit code {ec}",
                    details={"exit_code": ec, "blueprint_path": str(blueprint_path)},
                ),
                data=None,
            )

        return ExecutionResult(success=True, data=log_path.read_text())

    def _run_gates(
        self, blueprint_path: Path, agent_output: str
    ) -> list[ExecutionResult[object]]:
        """Run validation gates on the agent output.

        Args:
            blueprint_path: Path to the blueprint.md file
            agent_output: Output from the agent execution

        Returns:
            List of ExecutionResult objects for each gate's result
        """
        # TODO: Implement actual gate logic based on BlueprintValidatorProtocol
        # For now, return a single passing gate as placeholder
        return [ExecutionResult[object](success=True, data="Gate passed")]

    def contains_slug(self, slug: str) -> bool:
        """Check if this step's slug matches."""
        return self.slug == slug
