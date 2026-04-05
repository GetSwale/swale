"""Orchestration logic for blueprint implementer pipeline."""

import os
from pathlib import Path

from click import Context, command, echo, option, pass_context

from opencode_pipelines.blueprint_implementer.models import (
    BlueprintImplementerMetadata,
)
from opencode_pipelines.core.context import PipelineContext

# Determine PROJECT_ROOT using environment variable or relative path calculation
_env_root = os.environ.get("BLUEPRINT_IMPL_PROJECT_ROOT")
PROJECT_ROOT: Path = (
    Path(_env_root).resolve() if _env_root else Path("/var/www/html").resolve()
)
OC_RUN: Path = PROJECT_ROOT / ".opencode/bin/oc-run.sh"


@command("blueprint-implementer")
@option(
    "--target-dir",
    required=True,
    type=Path,
    help="Directory containing ST-* blueprints",
)
@option(
    "--max-retries",
    default=None,
    type=int,
    help="Max retries per subtask (default: env var)",
)
@option(
    "--timeout",
    default=None,
    type=int,
    help="Timeout in seconds per subtask (default: 600)",
)
@option(
    "--resume-from", default=None, type=str, help="Resume from specific subtask prefix"
)
@pass_context
def blueprint_implementer_pipeline(
    ctx: Context,
    target_dir: Path,
    max_retries: int | None,
    timeout: int | None,
    resume_from: str | None,
) -> None:
    """Orchestrate blueprint implementation with validation gates and retry logic."""
    import sys

    from opencode_pipelines.core.runner import CommandRunner

    max_retries = max_retries or int(os.environ.get("BLUEPRINT_IMPL_MAX_RETRIES", "3"))
    timeout = timeout or int(os.environ.get("BLUEPRINT_IMPL_TIMEOUT", "600"))

    target_path = Path(target_dir).resolve()

    metadata = BlueprintImplementerMetadata()
    runner = CommandRunner(PROJECT_ROOT, OC_RUN)

    pipeline_ctx: PipelineContext[BlueprintImplementerMetadata] = PipelineContext(
        runner=runner,
        plan=Path.cwd() / "placeholder.md",
        run_dir=target_path,
        metadata=metadata,
        start_at=resume_from,
    )
    pipeline_ctx.dynamic_fields["target_dir"] = target_path
    pipeline_ctx.dynamic_fields["timeout"] = timeout
    pipeline_ctx.dynamic_fields["max_retries"] = max_retries

    sys.exit(execute_pipeline(pipeline_ctx))


def has_pending_subtasks(ctx: PipelineContext) -> bool:
    """Check if there are any PENDING subtasks remaining.

    Used as LoopSequence condition to exit early when all work is complete.

    Args:
        ctx: Pipeline context with step_manager in dynamic_fields

    Returns:
        True if pending/failed subtasks exist, False otherwise
    """
    from opencode_pipelines.blueprint_implementer.steps.step_states import (
        BlueprintStepStateManager,
        SubtaskCompletionStatus,
    )

    step_manager: BlueprintStepStateManager = ctx.dynamic_fields.get("step_manager")  # type: ignore[assignment]

    for state in step_manager.get_all():
        if state.status == SubtaskCompletionStatus.PENDING or state.should_retry():
            return True

    return False


def main() -> int:
    """CLI entry point for blueprint implementer.

    Returns:
        Exit code from pipeline execution (0=success, 1=failure)
    """
    from click.testing import CliRunner

    runner = CliRunner()
    result = runner.invoke(blueprint_implementer_pipeline, ["--target-dir", "/tmp"])

    return result.exit_code


def execute_pipeline(ctx: PipelineContext[BlueprintImplementerMetadata]) -> int:
    """Execute pipeline and return exit code.

    Returns:
        Exit code 0 for success, 1 for failure based on metadata.failures count
    """
    from opencode_pipelines.blueprint_implementer.pipeline import pipeline
    from opencode_pipelines.core.executor import PipelineExecutor

    try:
        executor = PipelineExecutor[BlueprintImplementerMetadata]()
        result_ctx = executor.execute(pipeline, ctx)

        metadata: BlueprintImplementerMetadata = (
            result_ctx.metadata or BlueprintImplementerMetadata()
        )

        if metadata.failures > 0:
            echo(f"\n{'─' * 60}", err=True)
            echo("Blueprint Implementer Pipeline - Summary", err=True)
            echo(f"{'─' * 60}", err=True)
            echo(f"Total subtasks: {metadata.total_subtasks}", err=True)
            echo(f"Completed:      {metadata.completed}", err=True)
            echo(f"Failed:         {metadata.failures}", err=True)

            return 1

        echo("\n✅ Blueprint Implementer Pipeline - Completed Successfully")
        return 0

    except Exception as e:
        echo(f"\n{'─' * 60}", err=True)
        echo("Blueprint Implementer Pipeline - Failed", err=True)
        echo(f"{'─' * 60}", err=True)
        echo(f"Error: {e}", err=True)

        return 1
