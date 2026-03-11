"""Orchestration logic for blueprint implementer pipeline."""

import os
from pathlib import Path

from click import Context, command, echo, option, pass_context

from opencode_pipelines.blueprint_implementer.models import (
    BlueprintImplementerMetadata,
)
from opencode_pipelines.core.models import PipelineContext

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
) -> int:
    """Orchestrate blueprint implementation with validation gates and retry logic."""
    from opencode_pipelines.core.runner import CommandRunner

    max_retries = max_retries or int(os.environ.get("BLUEPRINT_IMPL_MAX_RETRIES", "3"))
    timeout = timeout or int(os.environ.get("BLUEPRINT_IMPL_TIMEOUT", "600"))

    target_path = Path(target_dir)

    if not target_path.exists():
        echo(f"Error: Target directory {target_path} does not exist", err=True)
        raise SystemExit(3)

    if not target_path.is_dir():
        echo(f"Error: Target directory {target_path} does not exist", err=True)
        raise SystemExit(3)

    target_path = target_path.resolve()

    blueprint_files: list[Path] = list(target_path.glob("ST-*/blueprint.md"))
    if not blueprint_files:
        echo(
            f"Error: No ST-* blueprints found in target directory {target_path}",
            err=True,
        )
        raise SystemExit(4)

    metadata = BlueprintImplementerMetadata()
    runner = CommandRunner(PROJECT_ROOT, OC_RUN)
    pipeline_ctx: PipelineContext[BlueprintImplementerMetadata] = PipelineContext(
        runner=runner,
        plan=Path("test.md"),
        run_dir=target_path,
        metadata=metadata,
    )
    pipeline_ctx.dynamic_fields["target_dir"] = target_path
    pipeline_ctx.dynamic_fields["timeout"] = timeout
    pipeline_ctx.dynamic_fields["runner"] = runner

    from opencode_pipelines.blueprint_implementer.pipeline import pipeline

    try:
        result_ctx = pipeline._execute(pipeline_ctx)

        final_metadata: BlueprintImplementerMetadata = (
            result_ctx.metadata or BlueprintImplementerMetadata()
        )

        if final_metadata.failures > 0:
            echo(f"\n{'─' * 60}", err=True)
            echo("Blueprint Implementer Pipeline - Failed", err=True)
            echo(f"{'─' * 60}", err=True)
            echo(f"Total subtasks: {final_metadata.total_subtasks}", err=True)
            echo(f"Completed:      {final_metadata.completed}", err=True)
            echo(f"Failed:         {final_metadata.failures}", err=True)
            return 1

        echo("\n✅ Blueprint Implementer Pipeline - Completed Successfully")
        return 0

    except Exception as e:
        echo(f"\n{'─' * 60}", err=True)
        echo("Blueprint Implementer Pipeline - Failed", err=True)
        echo(f"{'─' * 60}", err=True)
        echo(f"Error: {e}", err=True)
        return 1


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

    try:
        result_ctx = pipeline._execute(ctx)

        metadata: BlueprintImplementerMetadata = (
            result_ctx.metadata or BlueprintImplementerMetadata()
        )

        if metadata.failures > 0:
            print(f"\n{'─' * 60}")
            print("Blueprint Implementer Pipeline - Summary")
            print(f"{'─' * 60}")
            print(f"Total subtasks: {metadata.total_subtasks}")
            print(f"Completed:      {metadata.completed}")
            print(f"Failed:         {metadata.failures}")

            return 1

        print("\n✅ Blueprint Implementer Pipeline - Completed Successfully")
        return 0

    except Exception as e:
        print(f"\n{'─' * 60}")
        print("Blueprint Implementer Pipeline - Failed")
        print(f"{'─' * 60}")
        print(f"Error: {e}")

        return 1
