"""Gating utilities for pipeline step execution."""

from typing import Optional


def gate(start_at: Optional[str | int], step_slug: str, step_slugs: list[str]) -> bool:
    """Returns True if the step should run given the starting point.

    Args:
        start_at: Optional starting point (slug string or index integer)
        step_slug: The slug of the current step being checked
        step_slugs: Ordered list of all slugs in the current sequence

    Returns:
        True if the step should execute, False if it should be skipped
    """
    if start_at is None:
        return True

    if isinstance(start_at, int):
        # Treat as index
        if start_at < 0:
            return True
        try:
            current_index = step_slugs.index(step_slug)
            return current_index >= start_at
        except ValueError:
            return True

    if start_at not in step_slugs:
        # If the start_at is not in this sequence, it might be in a subsequent sequence
        # or it might have already passed.
        # But for this sequence, if it's not here, we shouldn't just run everything.
        return False

    return step_slugs.index(step_slug) >= step_slugs.index(start_at)
