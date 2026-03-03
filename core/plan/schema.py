# State Schema Definitions

"""Domain layer: Schema definitions for pipeline state parsing and persistence."""

from __future__ import annotations

from typing import Protocol, Dict, Optional, Any
from opencode_pipelines.core.models import Status, ReviewStatus, PipelineState


class StateSchema(Protocol):
    """Protocol for defining how to map markdown plan fields to PipelineState.

    This allows different pipelines to define their own field names in the
    markdown file while maintaining a consistent internal PipelineState model.
    """

    @property
    def field_mapping(self) -> Dict[str, str]:
        """Maps internal PipelineState attributes to markdown field labels."""
        ...

    @property
    def required_sections(self) -> list[str]:
        """List of required markdown section headers."""
        ...


class DefaultSchema:
    """Minimal default schema for basic pipelines."""

    @property
    def field_mapping(self) -> Dict[str, str]:
        return {
            "plan_status": "Plan status",
            "implementation_status": "Implementation status",
            "validation_status": "Validation status",
            "loop_count": "Loop count",
            "last_action": "Last action",
            "requires_human_review": "Requires human review",
        }

    @property
    def required_sections(self) -> list[str]:
        return ["## Pipeline State"]
