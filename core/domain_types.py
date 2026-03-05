"""Semantic type aliases for pipeline domain concepts."""

from enum import Enum
from typing import NewType

# Core identifiers
Slug = NewType("Slug", str)
"""Unique step identifier (e.g., 'implement', 'test', 'review')."""

PathRel = NewType("PathRel", str)
"""Relative path without extension (e.g., 'Foo' from 'Foo.php')."""

# Status enumerations
class PlanStatus(str, Enum):
    """Plan lifecycle status."""
    DRAFT = 'DRAFT'
    REVIEW_COMPLETE = 'REVIEW_COMPLETE'

class ImplementationStatus(str, Enum):
    """Implementation state."""
    NOT_STARTED = 'NOT_STARTED'
    IN_PROGRESS = 'IN_PROGRESS'
    COMPLETE = 'COMPLETE'
    BLOCKED = 'BLOCKED'

class ValidationStatus(str, Enum):
    """Validation state."""
    NOT_STARTED = 'NOT_STARTED'
    PASSING = 'PASSING'
    FAILING = 'FAILING'
    SKIPPED = 'SKIPPED'

# Blueprint types
StepSequenceType = NewType("StepSequenceType", str)
"""Type identifier for step sequences: SIMPLE, COMPOSITE, LOOP."""
