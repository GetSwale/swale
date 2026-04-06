"""Artifact-specific serialization utilities.

This module contains serialization logic specific to the artifact domain.
Generic serialization utilities remain in core/utils/markdown_utils.py.
"""

import re

from opencode_pipelines.core.artifact.models import ArtifactRecord


def artifact_record_to_markdown(record: ArtifactRecord) -> str:
    """Convert ArtifactRecord to markdown entry format.

    Args:
        record: ArtifactRecord instance to convert

    Returns:
        Markdown text ready to append to IMPLEMENTATION-LOG

    Format:
        ### Validated Artifacts

        #### {artifact_id} ({artifact_type})
        - **Source Subtask**: {source_subtask or "N/A"}
        - **File Path**: {file_path or "N/A"}
        - **Validated At**: {validated_at}
        - **Dependencies**: {dependencies or "None"}
        - **Description**: {description or "N/A"}
    """
    dependencies_str: str = (
        ", ".join(record.dependencies) if record.dependencies else "None"
    )

    lines: list[str] = [
        "### Validated Artifacts",
        "",
        f"#### {record.artifact_id} ({record.artifact_type})",
        f"- **Source Subtask**: {record.source_subtask or 'N/A'}",
        f"- **File Path**: {record.file_path or 'N/A'}",
        f"- **Validated At**: {record.validated_at}",
        f"- **Dependencies**: {dependencies_str}",
        f"- **Description**: {record.description or 'N/A'}",
    ]

    return "\n".join(lines) + "\n"


def parse_artifact_record_from_markdown(md_content: str) -> list[ArtifactRecord]:
    """Parse markdown content back into a list of ArtifactRecord instances.

    Args:
        md_content: Markdown string containing artifact records

    Returns:
        List of ArtifactRecord objects parsed from markdown

    Implementation Notes:
        - Parse header-level artifact IDs (e.g., #### ST-03/AC-01)
        - Extract attribute lines with bullet points using pattern: - **Key:** value
        - Handle optional fields gracefully (dependencies, description)
        - Return empty list if no valid records found
    """
    records: list[ArtifactRecord] = []
    lines = md_content.split("\n")

    current_record_data: dict[str, object] = {}
    in_record = False

    for line in lines:
        # Match header-level artifact IDs (#### ST-03/AC-01)
        header_match = re.match(r"^####\s+(\S+)\s+\(([^)]+)\)", line.strip())
        if header_match:
            # Save previous record if exists
            if in_record and current_record_data.get("artifact_id"):
                records.append(ArtifactRecord.from_dict(current_record_data))

            # Start new record
            in_record = True
            current_record_data = {
                "artifact_id": header_match.group(1),
                "artifact_type": header_match.group(2),
            }
            continue

        # Match bullet points with bold keys: `- **Key:** value`
        stripped_line = line.strip()
        if stripped_line.startswith("- **"):
            match = re.match(r"- \*\*([\w\s]+)\*\*: (.+)", stripped_line)
            if match:
                key = match.group(1).strip()
                value = match.group(2).strip()

                # Strip italics markers (*value*)
                if value.startswith("*") and value.endswith("*"):
                    value = value[1:-1]

                # Convert comma-separated dependency string to list
                normalized_key = key.lower().replace(" ", "_")
                if normalized_key == "dependencies":
                    if value != "None" and value:
                        current_record_data[normalized_key] = [
                            v.strip() for v in value.split(",")
                        ]
                    else:
                        current_record_data[normalized_key] = []
                else:
                    current_record_data[normalized_key] = value

    # Don't forget the last record
    if in_record and current_record_data.get("artifact_id"):
        records.append(ArtifactRecord.from_dict(current_record_data))

    return records
