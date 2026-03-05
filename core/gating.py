"""Centralized gating manager for pipeline execution control.

This module provides a single source of truth for whether the pipeline
should skip execution based on start_at conditions, replacing manual
start_at clearing throughout the executor.

Design Principles:
- Single responsibility: Only manages gating state, not execution
- Immutable transitions: State only moves from LOCKED → UNLOCKED
- Token-aware: Prevents duplicate matches across pipeline branches
"""

from dataclasses import dataclass, field
from typing import Any, Optional, Set
from enum import Enum

from opencode_pipelines.core.interfaces import GatingManagerProtocol


class GatingState(str, Enum):
    """Enum representing the current gating state."""

    LOCKED = "locked"  # Still waiting for start_at match
    UNLOCKED = "unlocked"  # Start_at has been matched, all steps run normally


@dataclass(frozen=False)
class GatingManager(GatingManagerProtocol):
    """Gating manager for controlling step execution based on start_at conditions.
    
    Dataclasses automatically generate efficient memory layouts without __dict__,
    providing similar benefits to explicit __slots__ declarations.
    """
    
    target: Optional[str | int] = field(default=None)
    state: GatingState = field(default=GatingState.LOCKED)
    _matched_tokens: Set[str] = field(default_factory=set, init=False)

    def __post_init__(self) -> None:
        """Initialize matched tokens set if not provided."""
        if self._matched_tokens is None:
            object.__setattr__(self, '_matched_tokens', set())

    @property
    def is_locked(self) -> bool:
        """Check if gating is still active (hasn't been unlocked yet)."""
        return self.state == GatingState.LOCKED

    @property
    def is_unlocked(self) -> bool:
        """Check if gating has been cleared."""
        return self.state == GatingState.UNLOCKED

    def should_skip_step(self, step_slug: str) -> bool:
        """
        Determine if a step should be skipped based on current gating state.

        Args:
            step_slug: The slug of the step being evaluated

        Returns:
            True if the step should be skipped, False otherwise

        Logic:
            - If already unlocked, never skip (return False)
            - If locked and this is the target slug, don't skip (will unlock)
            - If locked and not target slug, skip (return True)
        """
        if self.is_unlocked:
            return False

        # Still locked - check if this step matches our target
        if isinstance(self.target, str):
            # If the target is a slug, we skip until we find it
            return step_slug != self.target
        elif isinstance(self.target, int):
            # Integer targets are handled by should_skip_index()
            # Return False here to allow index gating to take over
            return False
        else:
            # Target is None (no gating)
            return False

    def should_skip_index(self, index: int, total_steps: int) -> bool:
        """Check if step at given index should be skipped based on integer target.

        Args:
            index: Current step index in sequence
            total_steps: Total number of steps (for negative index resolution)

        Returns:
            True if step should be skipped, False otherwise

        Logic:
            - If already unlocked, never skip (return False)
            - If target is int and index < resolved_target_index, skip
            - Handles negative indices by converting to positive with clamping
        """
        if self.is_unlocked:
            return False

        if not isinstance(self.target, int):
            # Not an integer target, let slug gating handle it
            return False

        # Resolve the TARGET index (not current index) for comparison
        resolved_target_index = self._resolve_negative_index(self.target, total_steps)
        
        # Skip if before target (and not at target)
        return index < resolved_target_index

    def _resolve_negative_index(self, index: int, total_steps: int) -> int:
        """Convert negative indices to positive with clamping.

        Args:
            index: Index that may be negative (e.g., -1 means last step)
            total_steps: Total number of steps for resolution context

        Returns:
            Resolved non-negative index, clamped to valid range [0, total_steps]
        """
        if index < 0:
            resolved = total_steps + index
            # Clamp to valid range [0, total_steps]
            return max(0, min(resolved, total_steps))
        return index

    def unlock_if_match_with_index(
        self, 
        slug: str, 
        unique_id: Optional[str],
        current_index: int,
        total_steps: int
    ) -> bool:
        """Unlock gating when reaching target index or matching slug.

        Args:
            slug: Step slug being executed
            unique_id: Unique execution token for this step instance
            current_index: Current step index in sequence
            total_steps: Total number of steps (for negative index resolution)

        Returns:
            True if gating was unlocked by this call, False otherwise

        Side Effects:
            - Sets state to UNLOCKED if target matches (slug or index)
            - Records matched token to prevent duplicate unlocks
        """
        if self.is_unlocked:
            return False

        # Check for slug match (existing logic)
        slug_matches = (isinstance(self.target, str) and slug == self.target)

        # Check for index match (new logic)
        index_matches = False
        if isinstance(self.target, int):
            resolved_index = self._resolve_negative_index(current_index, total_steps)
            index_matches = current_index == resolved_index

        # Check for token match (if provided)
        token_matches = False
        if unique_id and self.target in self._matched_tokens:
            token_matches = True

        if slug_matches or index_matches or token_matches:
            object.__setattr__(self, 'state', GatingState.UNLOCKED)

            # Record the token to prevent future matches
            if unique_id:
                self._matched_tokens.add(unique_id)

            return True

        return False

    def unlock_if_match(self, step_slug: str, unique_token: Optional[str] = None) -> bool:
        """
        Check if the current step matches the target and unlock gating if so.

        Args:
            step_slug: The slug of the step being evaluated
            unique_token: Optional unique identifier for this execution instance

        Returns:
            True if gating was unlocked by this call, False otherwise

        Side Effects:
            - Sets state to UNLOCKED if target matches
            - Records matched token to prevent duplicate unlocks
        """
        if self.is_unlocked:
            return False

        # Check for slug match
        slug_matches = (isinstance(self.target, str) and step_slug == self.target)

        # Check for token match (if provided)
        token_matches = False
        if unique_token and self.target in self._matched_tokens:
            token_matches = True

        if slug_matches or token_matches:
            object.__setattr__(self, 'state', GatingState.UNLOCKED)

            # Record the token to prevent future matches
            if unique_token:
                self._matched_tokens.add(unique_token)

            return True

        return False

    def reset(self) -> None:
        """Reset gating state to locked with original target."""
        object.__setattr__(self, 'state', GatingState.LOCKED)
        object.__setattr__(self, '_matched_tokens', set())

    def get_max_loops(self, step_slug: str) -> int:
        """
        Get the maximum number of loops allowed for a step.

        This is a placeholder implementation that should be overridden or
        implemented to read from a configuration source or metadata.

        Args:
            step_slug: The slug of the step to check

        Returns:
            The maximum number of loops allowed
        """
        return 1

    def get_status(self) -> "dict[str, Any]":
        """Return current gating status as a dictionary for debugging."""
        return {
            "target": self.target,
            "state": self.state.value,
            "is_locked": self.is_locked,
            "is_unlocked": self.is_unlocked,
            "matched_tokens": list(self._matched_tokens)
        }


@dataclass(frozen=False)
class StepExecutionToken:
    """
    Unique execution token for a step instance.

    This allows the GatingManager to distinguish between multiple
    occurrences of the same slug in different parts of the pipeline.

    Example:
        Two "tactical" loops at different strategic levels would have
        different tokens like "tactical-strategic-1" and "tactical-strategic-2"

    Attributes:
        step_slug: The slug of the step being executed
        context_path: Path indicating nesting level (e.g., "strategic-1.tactical-2")
    """

    step_slug: str
    context_path: str  # e.g., "strategic-1.tactical-2" to track nesting

    @property
    def unique_id(self) -> str:
        """Generate the full unique identifier for this execution."""
        return f"{self.context_path}.{self.step_slug}" if self.context_path else self.step_slug


def create_gating_manager_from_context(start_at: Optional[str | int]) -> GatingManager:
    """
    Factory function to create a GatingManager from PipelineContext start_at value.

    This provides a consistent way to initialize gating state across the codebase.

    Args:
        start_at: The start_at value from PipelineContext (str, int, or None)

    Returns:
        A configured GatingManager ready for use
    """
    return GatingManager(target=start_at)


def generate_step_token(step_slug: str, context_path: str = "") -> StepExecutionToken:
    """
    Generate a unique execution token for a step based on its slug and path.

    Args:
        step_slug: The slug of the step to tokenize
        context_path: Optional path indicating nesting level (e.g., "strategic-1")

    Returns:
        A StepExecutionToken with unique_id suitable for GatingManager
    """
    return StepExecutionToken(
        step_slug=step_slug,
        context_path=context_path
    )
