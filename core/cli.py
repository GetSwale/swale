import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class PipelineArgs:
    """Typed command line arguments for a pipeline."""
    target: str  # Can be a file or directory
    strategic_max_loops: int = 2
    tactical_max_loops: int = 3
    start_at: Optional[int | str] = None
    force: bool = False
    pipeline: Optional[str] = None


def parse_pipeline_args() -> PipelineArgs:
    """
    Parse command line arguments and return a typed PipelineArgs object.
    This implementation uses argparse but is structured to be easily
    swapped for Typer in the future.
    """
    parser = argparse.ArgumentParser(
        description="Run a pipeline for a target file or directory."
    )
    # The first positional argument is 'target'.
    parser.add_argument("target", help="Target file or directory to process")

    parser.add_argument(
        "--pipeline",
        type=str,
        default=None,
        help="Pipeline to run"
    )

    parser.add_argument(
        "--strategic-max-loops",
        type=int,
        default=2,
        help="Max strategic loops (outer planning cycle, default: 2)"
    )
    parser.add_argument(
        "--tactical-max-loops",
        type=int,
        default=3,
        help="Max tactical loops (inner implement-test-validate cycle, default: 3)"
    )
    def auto_int_or_str(value: str) -> int | str:
        try:
            return int(value)
        except ValueError:
            return value

    parser.add_argument(
        "--start-at",
        type=auto_int_or_str,
        default=None,
        help="Skip to step N (0–5) or step slug (e.g., 'implement')"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force execution even if plan is complete"
    )
    parser.add_argument(
        "--print-logs",
        action="store_true",
        help="No-op for compatibility with opencode run flags"
    )

    args, unknown = parser.parse_known_args()

    return PipelineArgs(
        target=args.target,
        strategic_max_loops=args.strategic_max_loops,
        tactical_max_loops=args.tactical_max_loops,
        start_at=args.start_at,
        force=args.force,
        pipeline=args.pipeline
    )
