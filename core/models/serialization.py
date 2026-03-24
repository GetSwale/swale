"""Serialization utilities for pipeline models.

This module provides custom JSON encoding/decoding for Error objects,
ensuring Python-specific fields (like original_exception) are excluded
from cross-language serialization while preserving all other data.
"""

from dataclasses import asdict, is_dataclass
import json
from typing import TYPE_CHECKING, TypeVar, cast

if TYPE_CHECKING:
    from opencode_pipelines.core.models.error import Error, ErrorCategory
    from opencode_pipelines.core.models.execution_result import ExecutionResult


# Type variable for enum classes used in deserialization
T_CategoryEnum = TypeVar("T_CategoryEnum")


class PipelineJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder for pipeline models.

    Strips Python-specific fields (like original_exception) from Error objects
    to ensure cross-language compatibility while preserving all other data.

    Usage:
        json.dumps(error, cls=PipelineJSONEncoder)
    """

    def default(self, o: object) -> object:
        # Handle Enum types (convert to string value)
        from enum import Enum

        if isinstance(o, Enum):
            return o.value

        # Handle Error and StepError objects
        if is_dataclass(o):
            result = asdict(o)  # type: ignore[arg-type]

            # Strip Python-only fields from serialized output
            if hasattr(o, "original_exception"):
                result.pop("original_exception", None)

            return result

        # Default behavior for other types
        return super().default(o)


def serialize_error(error: "Error") -> dict[str, object]:
    """Serialize Error to JSON-compatible dict (excludes original_exception).

    Args:
        error: Error or StepError instance

    Returns:
        Dict suitable for JSON encoding (original_exception excluded)
    """
    from dataclasses import asdict

    result = asdict(error)
    result.pop("original_exception", None)  # Strip Python-only field
    return cast("dict[str, object]", result)


def deserialize_error(
    data: dict[str, object], category_enum: T_CategoryEnum
) -> "Error":
    """Deserialize Error from JSON dict (reconstructs category enum).

    Args:
        data: Dict with 'category', 'message', and optional 'details' keys
        category_enum: Enum class to convert category string back to enum value

    Returns:
        Error instance with reconstructed category (original_exception will be None)
    """
    from opencode_pipelines.core.models.error import Error

    category_key = str(data["category"])
    if hasattr(category_enum, category_key):
        category = getattr(category_enum, category_key)
    else:
        # Fallback for unknown categories - use string as-is
        category = category_key

    details_value = data.get("details", {})
    details = (
        cast("dict[str, object]", details_value)
        if isinstance(details_value, dict)
        else {}
    )

    return Error(
        category=cast("ErrorCategory", category),
        message=str(data.get("message", "")),
        details=details,
        original_exception=None,  # Not available from JSON (Python-specific)
    )


def serialize_execution_result(result: "ExecutionResult[object]") -> dict[str, object]:
    """Serialize ExecutionResult to JSON-compatible dict.

    Args:
        result: ExecutionResult instance

    Returns:
        Dict suitable for JSON encoding (errors serialized without original_exception)
    """
    from dataclasses import asdict

    result_dict = asdict(result)

    # Strip original_exception from error if present
    if result_dict.get("error") is not None:
        result_dict["error"] = serialize_error(result_dict["error"])

    return cast("dict[str, object]", result_dict)


def deserialize_execution_result(
    data: dict[str, object], category_enum: T_CategoryEnum
) -> "ExecutionResult[object]":
    """Deserialize ExecutionResult from JSON dict.

    Args:
        data: Dict with 'success', optional 'data', and optional 'error' keys
        category_enum: Enum class for error category reconstruction

    Returns:
        ExecutionResult instance (original_exception will be None on errors)
    """
    from opencode_pipelines.core.models.execution_result import ExecutionResult
    from opencode_pipelines.core.models.metadata import ResultMetadata

    # Reconstruct error if present
    error = None
    if data.get("error") is not None:
        error = deserialize_error(
            cast("dict[str, object]", data["error"]), category_enum
        )

    # Reconstruct metadata
    metadata_data = data.get("metadata", {})
    if isinstance(metadata_data, dict):
        metadata = ResultMetadata.from_dict(cast("dict[str, object]", metadata_data))
    else:
        metadata = ResultMetadata()

    return ExecutionResult(
        success=bool(data.get("success")),
        data=data.get("data"),
        error=error,
        metadata=metadata,
    )


__all__ = [
    "PipelineJSONEncoder",
    "deserialize_error",
    "deserialize_execution_result",
    "serialize_error",
    "serialize_execution_result",
]
