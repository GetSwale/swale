"""Serialization utilities for pipeline models.

This module provides custom JSON encoding/decoding for Error objects,
ensuring Python-specific fields (like original_exception) are excluded
from cross-language serialization while preserving all other data.
"""

import json
from dataclasses import asdict, is_dataclass
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from opencode_pipelines.core.models.error import Error


class PipelineJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder for pipeline models.

    Strips Python-specific fields (like original_exception) from Error objects
    to ensure cross-language compatibility while preserving all other data.

    Usage:
        json.dumps(error, cls=PipelineJSONEncoder)
    """

    def default(self, obj):  # type: ignore[no-untyped-def]
        # Handle Enum types (convert to string value)
        from enum import Enum
        
        if isinstance(obj, Enum):
            return obj.value
        
        # Handle Error and StepError objects
        if is_dataclass(obj):
            result = asdict(obj)  # type: ignore[arg-type]

            # Strip Python-only fields from serialized output
            if hasattr(obj, "original_exception"):
                result.pop("original_exception", None)

            return result

        # Default behavior for other types
        return super().default(obj)


def serialize_error(error: "Error") -> dict[str, object]:
    """Serialize Error to JSON-compatible dict (excludes original_exception).

    Args:
        error: Error or StepError instance

    Returns:
        Dict suitable for JSON encoding (original_exception excluded)
    """
    from dataclasses import asdict

    result = asdict(error)  # type: ignore[arg-type]
    result.pop("original_exception", None)  # Strip Python-only field
    return cast(dict[str, object], result)


def deserialize_error(data: dict[str, object], category_enum):  # type: ignore[no-untyped-def] -> "Error":
    """Deserialize Error from JSON dict (reconstructs category enum).

    Args:
        data: Dict with 'category', 'message', and optional 'details' keys
        category_enum: Enum class to convert category string back to enum value

    Returns:
        Error instance with reconstructed category (original_exception will be None)
    """
    if hasattr(category_enum, data["category"]):  # type: ignore[arg-type]
        category = getattr(category_enum, data["category"])  # type: ignore[arg-type]
    else:
        # Fallback for unknown categories - use string as-is
        category = data["category"]

    from opencode_pipelines.core.models.error import Error

    return Error(
        category=category if isinstance(category, object) else data["category"],  # type: ignore[arg-type]
        message=data.get("message", ""),  # type: ignore[arg-type]
        details=data.get("details", {}),  # type: ignore[arg-type]
        original_exception=None,  # Not available from JSON (Python-specific)
    )


def serialize_execution_result(result):  # type: ignore[no-untyped-def] -> dict[str, object]:
    """Serialize ExecutionResult to JSON-compatible dict.

    Args:
        result: ExecutionResult instance

    Returns:
        Dict suitable for JSON encoding (errors serialized without original_exception)
    """
    from dataclasses import asdict

    result_dict = asdict(result)  # type: ignore[arg-type]

    # Strip original_exception from error if present
    if result_dict.get("error") is not None:
        result_dict["error"] = serialize_error(result_dict["error"])

    return cast(dict[str, object], result_dict)


def deserialize_execution_result(data: dict[str, object], category_enum):  # type: ignore[no-untyped-def] -> "ExecutionResult":
    """Deserialize ExecutionResult from JSON dict.

    Args:
        data: Dict with 'success', optional 'data', and optional 'error' keys
        category_enum: Enum class for error category reconstruction

    Returns:
        ExecutionResult instance (original_exception will be None on errors)
    """
    from opencode_pipelines.core.models.execution_result import ExecutionResult

    # Reconstruct error if present
    error = None
    if data.get("error") is not None:
        error = deserialize_error(data["error"], category_enum)  # type: ignore[arg-type]

    return ExecutionResult(
        success=bool(data.get("success")),  # type: ignore[arg-type]
        data=data.get("data"),
        error=error,
        metadata=data.get("metadata", {}),  # type: ignore[arg-type]
    )


__all__ = [
    "PipelineJSONEncoder",
    "serialize_error",
    "deserialize_error",
    "serialize_execution_result",
    "deserialize_execution_result",
]