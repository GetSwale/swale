"""Control flow exceptions for step execution.

These exceptions are used for control flow mechanisms, not error handling.
They enable primitives like Branch, Switch, and LoopSequence to implement
skip logic and other control flow patterns.

See Cluster 02.07.x for full specification.
"""

from __future__ import annotations


class ControlFlowException(BaseException):
    """Base class for control flow exceptions.

    Control flow exceptions are used to signal execution control decisions
    (e.g., skip a step, break from a loop) rather than errors. They inherit
    from BaseException (not Exception) to distinguish them from error conditions.

    Unlike errors, control flow exceptions:
    - Are not logged as failures
    - Don't trigger retry mechanisms
    - Are handled by parent primitives for flow control

    Subclasses:
        SkipDueToParentFailure: Skip execution due to parent step failure
    """

    def __init__(self, message: str = "") -> None:
        """Initialize control flow exception.

        Args:
            message: Optional description of the control flow decision
        """
        super().__init__(message)
        self.message = message


class SkipDueToParentFailure(ControlFlowException):
    """Signal that a step should be skipped due to parent failure.

    This exception is raised when a step should not execute because a parent
    step failed or a conditional branch was not selected. It is caught by
    the execution framework and converted to a skipped state rather than a
    failure.

    Use cases:
        - Branch primitive: Skip unselected branch
        - Switch primitive: Skip non-matching cases
        - LoopSequence: Skip remaining iterations after break

    Example:
        >>> class MyStep(BaseStep):
        ...     async def _execute(self, ctx: PipelineContext) -> PipelineContext:
        ...         if not self.should_execute(ctx):
        ...             raise SkipDueToParentFailure("Condition not met")
        ...         return await self.do_work(ctx)
    """

    def __init__(self, message: str = "Step skipped due to parent failure") -> None:
        """Initialize skip exception.

        Args:
            message: Optional description of why the step is being skipped
        """
        super().__init__(message)
