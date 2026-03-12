"""Base abstractions for the validation engine."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=False)
class ValidationResult:
    """Structured result from validator execution.

    Attributes:
        passed: Whether validation succeeded
        message: Human-readable summary of result
        details: Optional additional structured data for detailed reports
    """

    passed: bool
    message: str
    details: dict[str, object] | None = None


class AbstractValidator(ABC):
    """Abstract base class for all validation logic.

    Subclasses must implement the validate() method which returns a ValidationResult.
    This follows the strategy pattern where different validators can be composed
    and executed sequentially as specified in the parent spec.
    """

    @abstractmethod
    def validate(self) -> ValidationResult:
        """Run validation logic and return result.

        Returns:
            ValidationResult indicating pass/fail status with optional details

        Raises:
            NotImplementedError: If subclass does not implement this method
        """
        raise NotImplementedError("Subclasses must implement validate()")
