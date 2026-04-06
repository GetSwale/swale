"""Serialization protocols for cross-language interoperability.

This module defines protocols for converting data classes to/from dictionaries,
enabling JSON serialization for the Cluster 06 Language-Agnostic Bridge.

All types that need to be serialized for external process communication
must implement DictConvertibleProtocol.

See Also:
    - Cluster 06: Language-Agnostic Bridge (06.00_language-agnostic-bridge.md)
    - 01.04.20: Type Implementations (this protocol implementation)
"""

from typing import Protocol, TypeVar, runtime_checkable

T = TypeVar("T", bound="DictConvertibleProtocol")


@runtime_checkable
class DictConvertibleProtocol(Protocol):
    """Protocol for objects that can be converted to/from dictionaries.

    This protocol enables JSON serialization for cross-language communication
    via the Cluster 06 Language-Agnostic Bridge.

    Required by:
        - PipelineContext (for ExternalStep serialization)
        - ExecutionResult (for cross-language error handling)
        - ArtifactRecord (for artifact registry persistence)
        - Any domain metadata type
        - Any type needing JSON serialization

    Example:
        >>> class MyDataClass(DictConvertibleProtocol):
        ...     def __init__(self, field: str):
        ...         self.field = field
        ...
        ...     def to_dict(self) -> dict[str, object]:
        ...         return {"field": self.field}
        ...
        ...     @classmethod
        ...     def from_dict(cls, data: dict[str, object]) -> "MyDataClass":
        ...         return cls(field=data["field"])
    """

    def to_dict(self) -> dict[str, object]:
        """Convert this object to a dictionary representation.

        Returns:
            Dictionary with string keys and JSON-serializable values.
            Must exclude non-serializable fields (functions, custom objects).

        Note:
            For Cluster 06 bridge compatibility, all values must be
            JSON-serializable (str, int, float, bool, list, dict, None).

        Example:
            >>> obj = MyDataClass(field="test")
            >>> obj.to_dict()
            {'field': 'test'}
        """
        ...

    @classmethod
    def from_dict(cls: type[T], data: dict[str, object]) -> T:
        """Create an instance from a dictionary representation.

        Args:
            data: Dictionary containing object data. Must contain all
                  required fields for object construction.

        Returns:
            New instance of this class with data from dictionary.

        Note:
            Should handle missing optional fields gracefully with defaults.
            Uses TypeVar for proper generic return type with inheritance support.

        Example:
            >>> data = {"field": "test"}
            >>> obj = MyDataClass.from_dict(data)
            >>> obj.field
            'test'
        """
        ...
