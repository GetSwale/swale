# Checkpoint Orchestration Utilities

"""Pipeline-level checkpoint orchestration functions.

These utilities handle checkpoint creation decisions and loop counter management.
They are separate from checkpoint_manager.py which handles file-level I/O operations.
"""

from __future__ import annotations

from typing import TypeVar

# Type variable for generic context functions - unbound because functions only
# access attributes dynamically via dir()/getattr() and work with any object
# that has *_iteration attributes (not specifically PipelineContext)
CtxVar = TypeVar("CtxVar")


def should_create_checkpoint(step_slug: str) -> bool:
    """Determine if a checkpoint should be created after this step.

    This allows selective checkpointing for performance optimization - only save state after meaningful steps that change execution behavior.

    Args:
        step_slug: The slug identifier of the step that just completed

    Returns:
        True if checkpoint should be created, False otherwise
    """
    key_steps = {"run_tests", "validate", "evaluate", "plan"}

    return step_slug in key_steps


def extract_loop_counters_from_context(ctx: CtxVar) -> dict[str, int]:
    """Extract all loop iteration counters from a PipelineContext.

    This utility function identifies and extracts dynamically created loop counter attributes (pattern: *_iteration suffix). Used during checkpoint creation to capture per-loop state.

    Args:
        ctx: PipelineContext instance (or any object with *_iteration attributes)

    Returns:
        Dictionary mapping attribute names to integer values for all *_iteration attributes
    """
    loop_counters = {}

    for attr_name in dir(ctx):
        if attr_name.startswith("_") or attr_name in ("total_loops", "test_exit_code"):
            continue

        # Match pattern {slug}_iteration where slug is any identifier
        if attr_name.endswith("_iteration"):
            try:
                value = getattr(ctx, attr_name)
                if isinstance(value, int):
                    loop_counters[attr_name] = value
            except (AttributeError, TypeError):
                pass

    return loop_counters


def apply_loop_counters_to_context(ctx: CtxVar, counters: dict[str, int]) -> None:
    """Apply loop iteration counters to a PipelineContext.

    This is the inverse of extract_loop_counters_from_context - used during rehydration to restore loop state from checkpoint.

    Args:
        ctx: PipelineContext instance to update
        counters: Dictionary mapping attribute names to integer values

    Side Effects:
        Sets attributes on ctx object using object.__setattr__ for slot compliance
    """
    for attr_name, value in counters.items():
        object.__setattr__(ctx, attr_name, value)


def filter_non_serializable(
    obj: object,
) -> dict[str, object] | list[object] | str | int | float | bool | None:
    """Recursively convert non-serializable objects to JSON-compatible format.

    This handles Path objects by converting them to strings and recursively processes nested structures.

    Args:
        obj: Object to convert (can be Path, dict, list, or any object with __dict__)

    Returns:
        JSON-serializable representation of the object
    """
    from pathlib import Path

    if isinstance(obj, (Path,)):
        return str(obj)

    if hasattr(obj, "__dict__"):
        return {k: filter_non_serializable(v) for k, v in obj.__dict__.items()}

    if isinstance(obj, list):
        return [filter_non_serializable(item) for item in obj]
    if isinstance(obj, dict):
        return {k: filter_non_serializable(v) for k, v in obj.items()}
    return obj  # type: ignore[return-value]  # SUPPRESS: obj is object type from function parameter — mandatory for handling arbitrary objects


__all__ = [
    "apply_loop_counters_to_context",
    "extract_loop_counters_from_context",
    "filter_non_serializable",
    "should_create_checkpoint",
]
