"""Artifact domain - Artifact model, registry, and contracts."""

from swale.core.artifact.models import ArtifactRecord
from swale.core.artifact.serialization import (
    artifact_record_to_markdown,
    parse_artifact_record_from_markdown,
)

__all__ = [
    "ArtifactRecord",
    "artifact_record_to_markdown",
    "parse_artifact_record_from_markdown",
]

