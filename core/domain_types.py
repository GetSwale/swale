"""Type aliases for improved type safety and documentation.

This module provides NewType-based type aliases to improve code clarity
and enable static type checkers to distinguish between semantically
different string or path types at compile time.

Design Rationale:
-----------------
NewType creates distinct types that are compatible with their base type
at runtime but treated as separate types by mypy and other static analyzers.
This prevents accidental mixing of, for example, file paths with slugs.

Usage Example:
-------------
    >>> from opencode_pipelines.core.domain_types import Slug, PathRel

    >>> step_slug: Slug = "analyze"  # ✅ Valid
    >>> rel_path: PathRel = "src/Foo.php"  # ✅ Valid

    >>> another_slug: Slug = rel_path  # ❌ Type error at static analysis

Type Aliases:
-------------
- Slug: String type alias for step slugs (e.g., "analyze", "implement")
- PathRel: String type alias for relative paths from project root
"""

from enum import Enum
from typing import NewType


class PlanStatus(str, Enum):
    """Plan lifecycle status."""

    DRAFT = "DRAFT"
    REVIEW_COMPLETE = "REVIEW_COMPLETE"


class ImplementationStatus(str, Enum):
    """Implementation state."""

    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETE = "COMPLETE"
    BLOCKED = "BLOCKED"


class ValidationStatus(str, Enum):
    """Validation state."""

    NOT_STARTED = "NOT_STARTED"
    PASSING = "PASSING"
    FAILING = "FAILING"
    SKIPPED = "SKIPPED"


# Slug type for step identifiers - prevents mixing with arbitrary strings
Slug = NewType("Slug", str)

# PathRel type for relative paths - distinguishes from absolute paths or filenames
PathRel = NewType("PathRel", str)
