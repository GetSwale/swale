"""Loop limit strategy protocol for OCP compliance."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, TypeVar, runtime_checkable

if TYPE_CHECKING:
    from opencode_pipelines.core.models.models import PipelineContext

# Type variable for context - implementations specify the exact metadata type
# Using object as bound for infrastructure-level generic code
# Contravariant because ctx is used as parameter (not return type)
CtxT = TypeVar("CtxT", bound="PipelineContext[object]", contravariant=True)


@runtime_checkable
class LoopStrategyProtocol(Protocol[CtxT]):
    """Protocol for loop limit strategies.

    This protocol defines the interface for determining loop limits dynamically,
    enabling Open/Closed Principle compliance by allowing behavior customization
    without modifying pipeline source code.
    """

    def get_tactical_max_loops(self, ctx: CtxT) -> int:
        """Determine maximum tactical loops for the given context."""
        ...

    def get_strategic_max_loops(self, ctx: CtxT) -> int:
        """Determine maximum strategic loops for the given context."""
        ...


__all__ = ["LoopStrategyProtocol"]
