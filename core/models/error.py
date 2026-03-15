"""Error hierarchy for structured domain-agnostic error handling.

This module provides the foundation for typed error classification with frozen immutability
and JSON serialization compatibility across package boundaries.

Core Design:
-----------
1. ErrorCategory enum - Standardized error classification using string values
2. Error base class - Frozen dataclass accepted by all domains
3. StepError extension - Domain-agnostic step-specific fields (step_slug, attempt_count)

Domain Extension Pattern:
------------------------
Domains create their OWN enums with namespaced values for domain-specific categories.
Example:

    from enum import Enum

    class QACategory(Enum):
        TEST_FAILURE = "qa.test_failure"
        VALIDATION_FAILED = "qa.validation_failed"

    # Usage in domain code:
    error = Error(
        category=QACategory.TEST_FAILURE,  # Domain enum accepted
        message="Test suite failed with exit code 1"
    )

The Error.category field accepts:
- ErrorCategory (core categories)
- Domain-specific enums (e.g., QACategory, BlueprintCategory)
- str (fallback for dynamic/unknown categories)

This design enables:
1. Core remains minimal and stable for pip distribution
2. Domains have full control over their error taxonomy
3. JSON serialization works across language boundaries
4. Type checkers can validate known enums while allowing str fallback
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class ErrorCategory(Enum):
    """Standardized error classification for distributable core.

    Core Categories:
    ---------------
    These are the standard categories provided by the core package.
    They cover system-level and step-level errors that apply universally.

    Domain Extensions:
    -----------------
    Domains should create their OWN enums with namespaced values for
    domain-specific error categories. Example:

        from enum import Enum

        class QACategory(Enum):
            TEST_FAILURE = "qa.test_failure"
            VALIDATION_FAILED = "qa.validation_failed"
            TIMEOUT_EXCEEDED = "qa.timeout_exceeded"

        # Usage in domain code:
        error = Error(
            category=QACategory.TEST_FAILURE,  # Domain enum accepted
            message="Test suite failed with exit code 1"
        )

    Type Flexibility:
    -----------------
    The Error.category field accepts:
    - ErrorCategory (core categories)
    - Domain-specific enums (e.g., QACategory, BlueprintCategory)
    - str (fallback for dynamic/unknown categories)

    This design enables:
    1. Core remains minimal and stable for pip distribution
    2. Domains have full control over their error taxonomy
    3. JSON serialization works across language boundaries
    4. Type checkers can validate known enums while allowing str fallback

    NOTE: No retry logic or domain behavior - pure categorization only.
    """

    # System-level (always available)
    SYSTEM_ERROR = "system_error"
    MAX_RETRIES_EXCEEDED = "max_retries_exceeded"

    # Step-level errors (namespaced for extensibility)
    STEP_VALIDATION_ERROR = "step.validation_error"
    STEP_EXECUTION_ERROR = "step.execution_error"

    # Pipeline-level errors (for future pipeline-specific failures)
    PIPELINE_CONFIG_ERROR = "pipeline.config_error"
    PIPELINE_VALIDATION_ERROR = "pipeline.validation_error"


__all__ = ["ErrorCategory"]


@dataclass(frozen=True)
class Error:
    """Base error type for ExecutionResult.

    Cross-language compatible via category string + details dict.
    Python runtime has access to original_exception for isinstance() checks.
    Excluded from JSON serialization via custom encoder.

    Attributes:
        category: Typed classification of the error (for filtering, logging)
        message: Human-readable error description
        details: Optional structured data about the failure
        original_exception: Original exception object for Python runtime access (excluded from serialization)
    """

    category: ErrorCategory
    message: str
    details: dict[str, object] = field(default_factory=dict)
    
    # Python-only: Original exception object for isinstance() checks
    # Excluded from JSON serialization via custom encoder
    original_exception: Exception | None = None


__all__.extend(["Error", "ErrorCategory"])


@dataclass(frozen=True)
class StepError(Error):
    """Domain-agnostic step error - shared across all domains.

    Extends base Error with fields common to ALL step types (QA, Blueprint, etc.)

    Attributes:
        category: Inherited from Error
        message: Inherited from Error
        details: Inherited from Error
        step_slug: The slug of the step that failed (optional)
        attempt_count: How many attempts were made before failure (optional)
        original_exception: Original exception object for Python runtime access (excluded from serialization)
    """

    step_slug: str | None = None
    attempt_count: int = 1


__all__.extend(["StepError"])
