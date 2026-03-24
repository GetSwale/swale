"""Protocol defining the metadata interface contract.

This protocol ensures all metadata implementations support required operations
for pipeline execution, particularly immutable updates via .replace().

Usage:
------
- Define minimum interface that ALL metadata classes must support
- Enables structural typing checks without inheritance requirements
- Allows mocking in tests with MagicMock implementing protocol methods

Relationship to concrete classes:
---------------------------------
- Metadata (metadata.py): Dict wrapper with typed accessors + replace()
- PipelineMetadata (models.py): Base class for domain metadata + replace()
- Both satisfy MetadataProtocol structurally

Phase 0 Implementation:
-----------------------
The executor calls ctx.metadata.replace(error_history=..., last_error=...)
without knowing the concrete type. This protocol enforces that contract.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from opencode_pipelines.core.models.error import Error


@runtime_checkable
class MetadataProtocol(Protocol):
    """Protocol for metadata objects supporting immutable updates.

    This protocol defines the minimum interface required by all metadata
    implementations to support pipeline execution patterns, particularly:

    1. Error tracking via error_history and last_error fields
    2. Immutable updates via .replace() method
    3. Domain-specific field access (via inheritance or dynamic_fields)

    Attributes:
        error_history: List of errors encountered during execution
        last_error: Most recent error from step execution (if any)

    Example usage in executor:
        >>> def handle_result(ctx, result):
        ...     if not result.success and result.error:
        ...         # MetadataProtocol ensures .replace() exists
        ...         new_meta = ctx.metadata.replace(
        ...             error_history=ctx.metadata.error_history + [result.error],
        ...             last_error=result.error
        ...         )
        ...         return ctx.replace(metadata=new_meta)

    Testing with mocks:
        >>> from unittest.mock import MagicMock
        >>> mock_meta = MagicMock(spec=MetadataProtocol)
        >>> mock_meta.error_history = []
        >>> mock_meta.last_error = None
        >>> assert isinstance(mock_meta, MetadataProtocol)  # True!
    """

    error_history: list[Error]
    last_error: Error | None

    def replace(
        self,
        error_history: list[Error] | None = ...,
        last_error: Error | None = ...,
        **additional: object,
    ) -> MetadataProtocol: ...


__all__ = ["MetadataProtocol"]
