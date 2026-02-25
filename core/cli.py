import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class PipelineArgs:
    """Typed command line arguments for the QA pipeline."""
    target: str  # Can be a file or directory
    max_loops: int = 4
    max_outer_loops: int = 3
    max_inner_loops: int = 3
    start_at: Optional[int | str] = None
    force: bool = False


def parse_pipeline_args() -> PipelineArgs:
    """
    Parse command line arguments and return a typed PipelineArgs object.
    This implementation uses argparse but is structured to be easily
    swapped for Typer in the future.
    """
    parser = argparse.ArgumentParser(
        description="Run QA pipeline for a PHP file or directory."
    )
    # The first positional argument is 'target' for qa-run and 'file' for qa-run-file.
    # We'll call it 'target' here for consistency.
    parser.add_argument("target", help="PHP file or directory to process")

    parser.add_argument(
        "--max-loops",
        type=int,
        default=4,
        help="Total loops for summary display (default: 4)"
    )
    parser.add_argument(
        "--max-outer-loops",
        type=int,
        default=3,
        help="Max strategic loops (default: 3)"
    )
    parser.add_argument(
        "--max-inner-loops",
        type=int,
        default=3,
        help="Max tactical retries per strategic loop (default: 3)"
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
        max_loops=args.max_loops,
        max_outer_loops=args.max_outer_loops,
        max_inner_loops=args.max_inner_loops,
        start_at=args.start_at,
        force=args.force
    )
