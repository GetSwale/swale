"""Artifact domain - Artifact model, registry, and contracts."""

from opencode_pipelines.core.artifact.models import ArtifactRecord
from opencode_pipelines.core.artifact.serialization import (
    artifact_record_to_markdown,
    parse_artifact_record_from_markdown,
)

__all__ = [
    "ArtifactRecord",
    "artifact_record_to_markdown",
    "parse_artifact_record_from_markdown",
]

