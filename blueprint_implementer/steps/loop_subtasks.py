"""Execute loop using core StepStateManager pattern."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from opencode_pipelines.blueprint_implementer.models import BlueprintImplementerMetadata
from opencode_pipelines.blueprint_implementer.steps.discover_blueprints import (
    DiscoverBlueprints,
)
from opencode_pipelines.blueprint_implementer.steps.sort_dependencies import (
    SortByDependencies,
)
from opencode_pipelines.blueprint_implementer.steps.step_states import (
    BlueprintStepStateManager,
    SubtaskCompletionStatus,
)
from opencode_pipelines.core.checkpoint import StepStateManager
from opencode_pipelines.core.interfaces import CommandRunnerProtocol
from opencode_pipelines.core.models import PipelineContext, StepResult
from opencode_pipelines.core.utils.retry_strategies import (
    DefaultRetryStrategy,
    RetryStrategyProtocol,
)

# Determine PROJECT_ROOT using environment variable or relative path calculation
_env_root = os.environ.get("BLUEPRINT_IMPL_PROJECT_ROOT")
PROJECT_ROOT: Path = (
    Path(_env_root).resolve() if _env_root else (Path(__file__).parent.parent.parent.parent.resolve())
)
OC_RUN: Path = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


class LoopSubtasksStep:
    """Execute loop using core StepStateManager pattern from core.

    This step orchestrates the execution of blueprint subtasks, using
    StepStateManager for resume logic, CommandRunnerProtocol for agent invocation,
    and GatingManagerProtocol for gate validation.

    Attributes:
        step_manager: StepStateManager instance for tracking subtask states
    """

    def __init__(
        self,
        retry_strategy: RetryStrategyProtocol | None = None,
    ) -> None:
        """Initialize LoopSubtasksStep with constructor injection of retry strategy.

        Args:
            retry_strategy: Optional RetryStrategyProtocol instance for backoff logic.
                If not provided, uses DefaultRetryStrategy().
        """
        # Use core base class instead of implementing loop logic manually
        self.step_manager: StepStateManager[Any] = StepStateManager(
            retry_strategy=retry_strategy or DefaultRetryStrategy()
        )

    def execute(self, ctx: PipelineContext[Any]) -> StepResult[BlueprintImplementerMetadata]:
        """Execute subtasks using step manager resume logic.

        Args:
            ctx: Pipeline context containing dynamic_fields with target_dir and runner

        Returns:
            StepResult with BlueprintImplementerMetadata on success, or error message
        """
        # Use dynamic_fields instead of direct ctx attribute access (parent spec Section 2.4)
        target_dir_val = ctx.dynamic_fields.get("target_dir")
        if not isinstance(target_dir_val, Path):
            return StepResult(
                success=False,
                error="target_dir required in dynamic_fields",
                data=None,
            )

        # Initialize step manager with target directory for this domain
        self.step_manager = BlueprintStepStateManager(
            target_dir=target_dir_val,
            retry_strategy=self.step_manager.retry_strategy,
        )

        # Discover and sort subtasks (calls internal methods)
        discover_result = DiscoverBlueprints().execute(ctx)
        if not discover_result.success:
            return StepResult(
                success=False,
                error=f"Discovery failed: {discover_result.error}",
                data=None,
            )

        blueprints = discover_result.data
        if not blueprints:
            return StepResult(
                success=False,
                error="No blueprints discovered",
                data=None,
            )

        sort_result = SortByDependencies().execute(ctx, blueprints)
        if not sort_result.success:
            return StepResult(
                success=False,
                error=f"Sorting failed: {sort_result.error}",
                data=None,
            )

        subtasks = sort_result.data
        if not subtasks:
            return StepResult(
                success=False,
                error="No subtasks found",
                data=None,
            )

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
                    return StepResult(
                        success=False,
                        error="runner required in dynamic_fields",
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
                    state.record_failure(agent_result.error or "Agent execution failed")
                    failure_count += 1
                    continue

                # Run gates via GatingManagerProtocol (if available in ctx)
                agent_output = agent_result.data or ""
                gate_results = self._run_gates(blueprint_path, agent_output)

                if not all(g.success for g in gate_results):
                    state.record_failure(
                        gate_results[-1].error or "Gate validation failed"
                    )
                    failure_count += 1
                else:
                    # All gates passed — mark complete using core method
                    state.mark_complete()

            except (OSError, FileNotFoundError) as e:
                state.record_failure(f"IO error during execution: {e}")
                failure_count += 1

        return StepResult(
            success=failure_count == 0,
            data=BlueprintImplementerMetadata(
                total_subtasks=len(subtasks),
                completed=len(subtasks) - failure_count,
                failures=failure_count,
            ),
        )

    def _run_agent(
        self,
        blueprint_path: Path,
        runner: CommandRunnerProtocol,
        timeout_seconds: int,
    ) -> StepResult[str]:
        """Invoke _bp-imp agent via oc-run.

        Args:
            blueprint_path: Path to the blueprint.md file
            runner: CommandRunnerProtocol instance for command execution
            timeout_seconds: Timeout in seconds for agent invocation

        Returns:
            StepResult with log path on success, or error message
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
            return StepResult(
                success=False,
                error=f"Agent execution failed with exit code {ec}",
                data=None,
            )

        return StepResult(success=True, data=log_path.read_text())

    def _run_gates(
        self, blueprint_path: Path, agent_output: str
    ) -> list[StepResult[Any]]:
        """Run validation gates on the agent output.

        Args:
            blueprint_path: Path to the blueprint.md file
            agent_output: Output from the agent execution

        Returns:
            List of StepResult objects for each gate's result
        """
        # TODO: Implement actual gate logic based on BlueprintValidatorProtocol
        # For now, return a single passing gate as placeholder
        return [StepResult[Any](success=True, data="Gate passed")]
