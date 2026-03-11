import os
from pathlib import Path

from click import Context, command, echo, option, pass_context


from opencode_pipelines.blueprint_implementer.models import (
    BlueprintImplementerMetadata,
)
from opencode_pipelines.blueprint_implementer.steps.loop_subtasks import (
    LoopSubtasksStep,
)
from opencode_pipelines.core.models import PipelineContext, StepResult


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
    max_retries = max_retries or int(os.environ.get("BLUEPRINT_IMPL_MAX_RETRIES", "3"))
    timeout = timeout or int(os.environ.get("BLUEPRINT_IMPL_TIMEOUT", "600"))

    # Convert to Path and resolve to handle various input formats
    target_path = Path(target_dir)

    if not target_path.exists():
        echo(f"Error: Target directory {target_path} does not exist", err=True)
        # Explicit exit 3 for missing directory
        raise SystemExit(3)

    if not target_path.is_dir():
        echo(f"Error: Target directory {target_path} does not exist", err=True)
        raise SystemExit(3)

    # Use resolve() only AFTER exists check to avoid resolving non-existent paths to CWD
    target_path = target_path.resolve()

    blueprint_files: list[Path] = list(target_path.glob("ST-*/blueprint.md"))
    if not blueprint_files:
        echo(f"Error: No ST-* blueprints found in target directory {target_path}", err=True)
        # Use SystemExit for Click CLI compatibility (tests expect exceptions for validation errors)
        raise SystemExit(4)

    # Prepare context for pipeline execution
    from opencode_pipelines.core.models import PipelineMetadata
    from opencode_pipelines.core.utils.command_runner import CommandRunner

    metadata = BlueprintImplementerMetadata()
    pipeline_ctx: PipelineContext[BlueprintImplementerMetadata] = PipelineContext(
        runner=CommandRunner(),
        plan=None,  # Not used by LoopSubtasksStep
        run_dir=target_path,
        metadata=metadata,
    )
    pipeline_ctx.dynamic_fields["target_dir"] = target_path
    pipeline_ctx.dynamic_fields["timeout"] = timeout
    pipeline_ctx.dynamic_fields["runner"] = CommandRunner()

    # Execute the pipeline
    step = LoopSubtasksStep()
    result: StepResult[BlueprintImplementerMetadata] = step.execute(pipeline_ctx)

    if not result.success:
        # Failure summary (exit code 1)
        metadata = result.data or BlueprintImplementerMetadata()
        echo(f"\n{'─' * 60}", err=True)
        echo("Blueprint Implementer Pipeline - Failed", err=True)
        echo(f"{'─' * 60}", err=True)
        echo(f"Total subtasks: {metadata.total_subtasks}", err=True)
        echo(f"Completed:      {metadata.completed}", err=True)
        echo(f"Failed:         {metadata.failures}", err=True)
        return 1

    # All completed successfully
    echo("\n✅ Blueprint Implementer Pipeline - Completed Successfully")
    return 0
