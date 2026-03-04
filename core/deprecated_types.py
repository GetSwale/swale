"""Type aliases for pipeline domain concepts.

This module provides type-safe string wrappers and status enumerations
for the QA pipeline domain layer.

Deprecated: Use opencode_pipelines.core.domain_types instead.
This file exists for backward compatibility during migration.
"""

from opencode_pipelines.core.domain_types import (
    PlanStatus,
    ImplementationStatus,
    ValidationStatus,
)

__all__ = ["PlanStatus", "ImplementationStatus", "ValidationStatus"]