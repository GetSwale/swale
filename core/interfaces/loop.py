"""Loop limit strategy protocol and implementations for OCP compliance."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class LoopStrategyProtocol(Protocol):
    """Protocol for loop limit strategies.

    This protocol defines the interface for determining loop limits dynamically,
    enabling Open/Closed Principle compliance by allowing behavior customization
    without modifying QAPipeline source code.
    """

    def get_tactical_max_loops(self, ctx: object) -> int:
        """Determine maximum tactical loops for the given context."""
        ...

    def get_strategic_max_loops(self, ctx: object) -> int:
        """Determine maximum strategic loops for the given context."""
        ...


class DefaultLoopStrategy:
    """Default loop limit strategy with backward-compatible values.

    This strategy provides the same behavior as the original hardcoded
    metadata access, ensuring no breaking changes during migration.

    Attributes:
        default_tactical_max_loops: Default tactical loop limit (3)
        default_strategic_max_loops: Default strategic loop limit (2)
    """

    default_tactical_max_loops: int = 3
    default_strategic_max_loops: int = 2

    def get_tactical_max_loops(self, ctx: object) -> int:
        return self.default_tactical_max_loops

    def get_strategic_max_loops(self, ctx: object) -> int:
        return self.default_strategic_max_loops


class DrupalPlanLoopStrategy:
    """Custom loop strategy for specific plan types.

    This example demonstrates how to implement custom strategies without
    modifying QAPipeline source code, satisfying Open/Closed Principle.
    """

    def get_tactical_max_loops(self, ctx: object) -> int:
        """Determine tactical max loops based on context."""
        metadata = getattr(ctx, "metadata", None)
        if metadata is not None:
            plan_type = getattr(metadata, "plan_type", None)
            if plan_type == "drupal_large":
                return 5
        return 3

    def get_strategic_max_loops(self, ctx: object) -> int:
        """Determine strategic max loops based on context."""
        metadata = getattr(ctx, "metadata", None)
        if metadata is not None:
            complexity = getattr(metadata, "complexity", None)
            if complexity == "high":
                return 4
        return 2


__all__ = ["DefaultLoopStrategy", "DrupalPlanLoopStrategy", "LoopStrategyProtocol"]
