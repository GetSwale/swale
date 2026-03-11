"""Foundation types for validation gates.

See 05-validation-gates.md Section 2.1 for API specification.
"""

from dataclasses import dataclass


@dataclass(frozen=False)
class GateResult:
    """Result of gate validation."""

    success: bool
    """True if all validations passed, False if any check failed."""

    error: str | None = None
    """Human-readable error message if success=False. Empty string if success=True."""

    details: dict[str, object] | None = None
    """Optional: Detailed validation data (test counts, mypy errors list, etc.)."""
