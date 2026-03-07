"""Convergence detection for type annotation loop control."""

from dataclasses import dataclass, field


@dataclass(frozen=False)
class StandardsEnforcerMetadata:
    """Metadata for Standards Enforcer pipeline run."""

    loop_iterations: int = 0
    error_history: list[int] = field(default_factory=list)
    current_mypy_errors: int = 0


MAX_LOOPS: int = 5


def should_continue_type_loop(metadata: StandardsEnforcerMetadata) -> bool:
    """Determine if type annotation loop should continue.

    Exit conditions (any one triggers exit):
    1. Max iterations reached (safety mechanism)
    2. No progress for 2 consecutive rounds (convergence detected)
    3. All errors resolved (early success)

    Args:
        metadata: Pipeline run metadata containing iteration count and error history

    Returns:
        True if loop should continue, False if exit conditions met
    """
    # Exit 1: Max iterations reached
    if metadata.loop_iterations >= MAX_LOOPS:
        return False

    # Exit 2: No progress for 2 consecutive rounds (convergence)
    history = metadata.error_history
    if len(history) >= 2 and history[-1] == history[-2]:
        return False

    # Exit 3: All errors resolved (early success)
    return metadata.current_mypy_errors != 0


def update_error_history(metadata: StandardsEnforcerMetadata, error_count: int) -> None:
    """Track error count history for convergence detection.

    Appends new error count and keeps only last 5 entries to prevent unbounded growth.

    Args:
        metadata: Pipeline run metadata containing error_history list
        error_count: Current number of mypy errors
    """
    metadata.error_history.append(error_count)

    # Keep only last 5 entries (prevents unbounded growth)
    if len(metadata.error_history) > 5:
        metadata.error_history = metadata.error_history[-5:]


def increment_loop_iterations(metadata: StandardsEnforcerMetadata) -> None:
    """Increment loop iteration counter.

    Args:
        metadata: Pipeline run metadata containing loop_iterations counter
    """
    metadata.loop_iterations += 1
