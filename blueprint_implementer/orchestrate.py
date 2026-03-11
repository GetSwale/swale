import os
from pathlib import Path

from click import Context, command, echo, option, pass_context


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

    if not target_dir.exists():
        echo(f"Error: Target directory {target_dir} does not exist", err=True)
        # Use SystemExit for Click CLI compatibility (tests expect exceptions for validation errors)
        raise SystemExit(3)

    blueprint_files: list[Path] = list(target_dir.glob("ST-*/blueprint.md"))
    if not blueprint_files:
        echo("Error: No ST-* blueprints found in target directory", err=True)
        # Use SystemExit for Click CLI compatibility (tests expect exceptions for validation errors)
        raise SystemExit(3)

    return 0
