from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, kw_only=True)
class Metadata:
    """Type-safe metadata container with optional type guards.

    This class provides a wrapper around dict[str, object] with typed accessors
    to prevent runtime errors and enable mypy validation. It's designed for
    use in ExecutionResult, PipelineContext, and domain-specific metadata.

    Usage:
        >>> meta = Metadata()
        >>> meta = meta.replace(_data={**meta._data, "key": "value"})
        >>> value = meta.get_str("key")  # Type-safe string access

        >>> retryable = meta.get_bool("retryable", False)  # With default

    Thread-Safety:
    --------------
    This class is frozen (immutable). To modify, create a new instance.
    This prevents race conditions during concurrent pipeline execution.

    Attributes:
        _data: Internal dict storage (protected, use accessors)

    Future Expansion:
    -----------------
    Consider adding:
    - Validation rules (schema enforcement)
    - Serialization hooks (for checkpointing)
    - Type registries (auto-casting from strings)
    """

    _data: dict[str, object] = field(default_factory=dict, repr=False)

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
            TypeError: If value exists but is not an integer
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
    def from_dict(cls, data: dict[str, object]) -> Metadata:
        """Create Metadata instance from dictionary.

        Args:
            data: Dictionary to convert

        Returns:
            New Metadata instance
        """
        return cls(_data=data)

    def replace(
        self, _data: dict[str, object] | None = None, **additional: object
    ) -> Metadata:
        """Create a new Metadata instance with changes applied.

        Args:
            _data: Complete replacement for internal data (optional)
            **additional: Additional key-value pairs to merge into _data

        Returns:
            New Metadata instance with updated data
        """
        new_data = dict(_data) if _data is not None else dict(self._data)

        for key, value in additional.items():
            new_data[key] = value

        return type(self)(_data=new_data)


__all__ = ["Metadata"]
