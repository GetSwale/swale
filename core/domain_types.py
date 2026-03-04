"""Semantic type aliases for pipeline domain concepts."""

from typing import NewType

# Core identifiers
Slug = NewType("Slug", str)
"""Unique step identifier (e.g., 'implement', 'test', 'review')."""

PathRel = NewType("PathRel", str)
"""Relative path without extension (e.g., 'Foo' from 'Foo.php')."""

# Status enumerations as typed strings
PlanStatus = NewType("PlanStatus", str)
"""Plan lifecycle status: DRAFT, REVIEW_COMPLETE."""

ImplementationStatus = NewType("ImplementationStatus", str)
"""Implementation state: NOT_STARTED, IN_PROGRESS, COMPLETE, BLOCKED."""

ValidationStatus = NewType("ValidationStatus", str)
"""Validation state: NOT_STARTED, PASSING, FAILING, SKIPPED."""

# Blueprint types
StepSequenceType = NewType("StepSequenceType", str)
"""Type identifier for step sequences: SIMPLE, COMPOSITE, LOOP."""
