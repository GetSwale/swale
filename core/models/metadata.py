from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from opencode_pipelines.core.models.error import Error


@dataclass(frozen=True, kw_only=True)
class ResultMetadata:
    """Type-safe metadata container for ExecutionResult data storage.

    This class provides a wrapper around dict[str, object] with typed accessors
    to prevent runtime errors and enable mypy validation. It's specifically designed
    for storing additional context in ExecutionResult objects during step execution.

    Usage:
        >>> meta = ResultMetadata()
        >>> meta = meta.replace(_data={**meta._data, "key": "value"})
        >>> value = meta.get_str("key")  # Type-safe string access

        >>> retryable = meta.get_bool("retryable", False)  # With default

    Thread-Safety:
    --------------
    This class is frozen (immutable). To modify, create a new instance.
    This prevents race conditions during concurrent pipeline execution.

    Attributes:
        _data: Internal dict storage (protected, use accessors)
        error_history: List of errors encountered during execution (for inspection)
        last_error: Most recent error from step execution (if any)

    Relationship to PipelineMetadata:
    ---------------------------------
    - ResultMetadata: Lightweight dict wrapper for ExecutionResult data
    - PipelineMetadata: Base class for domain metadata (QA, Blueprint extend this)

    They serve different purposes and should NOT be consolidated.

    Future Expansion:
    -----------------
    Consider adding:
    - Validation rules (schema enforcement)
    - Serialization hooks (for checkpointing)
    - Type registries (auto-casting from strings)
    """

    _data: dict[str, object] = field(default_factory=dict, repr=False)
    error_history: list[Error] = field(default_factory=list, repr=False)
    last_error: Error | None = None

    @property
    def test_exit_code(self) -> int | None:
        """Get test exit code from metadata.

        Returns:
            Test exit code if present, None otherwise
        """
        value = self._data.get("test_exit_code")
        if value is None:
            return None
        if isinstance(value, int):
            return value
        return int(str(value))

    def get(self, key: str, default: object | None = None) -> object | None:
        """Get value by key with optional default.

        Args:
            key: Dictionary key to retrieve
            default: Value to return if key not found (defaults to None)

        Returns:
            Value associated with key, or default if not found
        """
        return self._data.get(key, default)

    def get_str(self, key: str, default: str = "") -> str:
        """Get string value by key with type safety.

        Args:
            key: Dictionary key to retrieve
            default: String default if key not found (defaults to "")

        Returns:
            String value associated with key, or default

        Raises:
            TypeError: If value exists but is not a string
        """
        value = self._data.get(key, default)
        if not isinstance(value, str):
            raise TypeError(f"Expected str for '{key}', got {type(value).__name__}")
        return value

    def get_int(self, key: str, default: int = 0) -> int:
        """Get integer value by key with type safety.

        Args:
            key: Dictionary key to retrieve
            default: Integer default if key not found (defaults to 0)

        Returns:
            Integer value associated with key, or default

        Raises:
            TypeError: If value exists but is not a integer
        """
        value = self._data.get(key, default)
        if not isinstance(value, int):
            raise TypeError(f"Expected int for '{key}', got {type(value).__name__}")
        return value

    def get_bool(self, key: str, default: bool = False) -> bool:
        """Get boolean value by key with type safety.

        Args:
            key: Dictionary key to retrieve
            default: Boolean default if key not found (defaults to False)

        Returns:
            Boolean value associated with key, or default

        Raises:
            TypeError: If value exists but is not a boolean
        """
        value = self._data.get(key, default)
        if not isinstance(value, bool):
            raise TypeError(f"Expected bool for '{key}', got {type(value).__name__}")
        return value

    def to_dict(self) -> dict[str, object]:
        """Convert to plain dictionary for serialization.

        Returns:
            Copy of internal _data dict
        """
        return dict(self._data)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> ResultMetadata:
        """Create ResultMetadata instance from dictionary.

        Args:
            data: Dictionary to convert

        Returns:
            New ResultMetadata instance
        """
        return cls(_data=data)

    def replace(
        self,
        _data: dict[str, object] | None = None,
        error_history: list[Error] | None = None,
        last_error: Error | None = None,
        **additional: object,
    ) -> ResultMetadata:
        """Create a new instance with changes applied.

        Args:
            _data: Complete replacement for internal data (optional)
            error_history: Replace entire error history list (optional)
            last_error: Set most recent error (optional)
            **additional: Additional key-value pairs to merge into _data

        Returns:
            New ResultMetadata instance with updated data
        """
        new_data = dict(_data) if _data is not None else dict(self._data)

        for key, value in additional.items():
            new_data[key] = value

        return type(self)(
            _data=new_data,
            error_history=error_history
            if error_history is not None
            else self.error_history,
            last_error=last_error if last_error is not None else self.last_error,
        )


__all__ = ["ResultMetadata"]
