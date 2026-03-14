"""Loop limit strategy protocol for OCP compliance."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopStrategyProtocol(Protocol):
    """Protocol for loop limit strategies.

    This protocol defines the interface for determining loop limits dynamically,
    enabling Open/Closed Principle compliance by allowing behavior customization
    without modifying pipeline source code.
    """

    def get_tactical_max_loops(self, ctx: object) -> int:
        """Determine maximum tactical loops for the given context."""
        ...

    def get_strategic_max_loops(self, ctx: object) -> int:
        """Determine maximum strategic loops for the given context."""
        ...


__all__ = ["LoopStrategyProtocol"]
