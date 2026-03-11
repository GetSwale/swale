"""Markdown utilities for bidirectional JSON↔MD conversion."""

import json
from pathlib import Path
from typing import TypedDict

from opencode_pipelines.core.models.artifact_record import ArtifactRecord


class TestResult(TypedDict):
    """Structured test result dictionary."""

    name: str
    state: str
    category: str
    module: str | None
    assertion_count: int
    status: str
    message: str | None
    line: int | None


class MarkdownParserUtility:
    """Shared utility for bidirectional JSON↔MD conversion.

    This class provides static methods for converting between markdown and JSON
    formats, supporting pipeline state synchronization across all pipelines.

    Design Principles:
        - Core utilities provide generic infrastructure; domain-specific logic lives in pipeline modules
        - All methods are static to avoid unnecessary instantiation
        - Full type annotations per AGENTS.md requirements (no Any types)
    """

    @staticmethod
    def serialize_results_to_markdown_bullets(
        results: list[TestResult], exit_code: int
    ) -> str:
        """Convert test results to markdown bullets format for validator agent.

        Args:
            results: List of test result dictionaries with typed structure
            exit_code: Test suite exit code (0 = success)

        Returns:
            Markdown formatted string suitable for human-readable logs

        Example:
            >>> results = [{
            ...     "name": "test_example",
            ...     "state": "PASSED",
            ...     "category": "unit",
            ...     "module": "src/module.py",
            ...     "assertion_count": 5,
            ...     "status": "passed"
            ... }]
            >>> MarkdownParserUtility.serialize_results_to_markdown_bullets(results, 0)
            '# Test Results Summary\\n\\n**Exit Code:** 0\\n...'
        """
        markdown_lines: list[str] = [
            "# Test Results Summary",
            "",
            f"**Exit Code:** {exit_code}",
            f"**Timestamp**: {__import__('datetime').datetime.now().isoformat()}",
            "",
            "## Test Results",
            "",
        ]

        if not results:
            markdown_lines.append("- No test results found.")
            return "\n".join(markdown_lines)

        for result in results:
            markdown_lines.append(f"- **Test**: {result['name']}")
            markdown_lines.append(f"  - State: {result['state']}")
            markdown_lines.append(f"  - Category: {result['category']}")
            markdown_lines.append(f"  - Module: {result['module'] or 'N/A'}")
            markdown_lines.append(f"  - Assertions: {result['assertion_count']}")
            markdown_lines.append(f"  - Status: {result['status']}")
            if result.get("message"):
                markdown_lines.append(f"  - Message: {result['message']}")
            if result.get("line"):
                markdown_lines.append(f"  - Line: {result['line']}")
            markdown_lines.append("")

        return "\n".join(markdown_lines)

    @staticmethod
    def serialize_results_to_markdown_table(
        results: list[TestResult], exit_code: int
    ) -> str:
        """Convert test results to markdown table format for reports.

        Args:
            results: List of test result dictionaries with typed structure
            exit_code: Test suite exit code (0 = success)

        Returns:
            Markdown formatted string with table suitable for reports
        """
        markdown_lines: list[str] = [
            "# Test Results Summary",
            "",
            f"**Exit Code**: {exit_code}",
            f"**Timestamp**: {__import__('datetime').datetime.now().isoformat()}",
            "",
            "## Test Results",
            "",
        ]

        if not results:
            markdown_lines.append("No test results found.")
            return "\n".join(markdown_lines)

        # Add table header
        markdown_lines.extend(
            [
                "| Test Name | State | Category | Module | Assertions | Status |",
                "|-----------|-------|----------|--------|------------|--------|",
            ]
        )

        for result in results:
            module = result["module"] or "N/A"
            markdown_lines.append(
                f"| {result['name']} | {result['state']} | "
                f"{result['category']} | {module} | {result['assertion_count']} | "
                f"{result['status']} |"
            )

        return "\n".join(markdown_lines)

    @staticmethod
    def save_bidirectional(
        md_path: Path, json_data: dict[str, object] | ArtifactRecord
    ) -> tuple[Path, Path]:
        """Save data in both markdown and JSON formats (keep in sync).

        Args:
            md_path: Path where .md file will be written (e.g., `/path/to/status.md`)
            json_data: Dictionary or ArtifactRecord instance containing data to persist

        Returns:
            Tuple of (markdown_path, json_path) — actual paths where files were written

        Side Effects:
            - Writes markdown file to md_path
            - Derives JSON path by replacing .md extension with .json
            - Serializes json_data as JSON and writes to JSON path
            - Ensures parent directories exist before writing

        Example Usage:
            >>> from pathlib import Path
            >>> MarkdownParserUtility.save_bidirectional(
            ...     md_path=Path("/tmp/status.md"),
            ...     json_data={"status": "complete", "count": 42}
            ... )
            (PosixPath('/tmp/status.md'), PosixPath('/tmp/status.json'))

        Note:
            Agents write only markdown files per AGENTS.md policy. This utility
            keeps both formats in sync for machine-readable access.
        """
        # Ensure parent directories exist
        md_path.parent.mkdir(parents=True, exist_ok=True)

        # Derive JSON path from markdown path
        json_path = Path(str(md_path).replace(".md", ".json"))

        # Handle ArtifactRecord input by converting to dict
        if isinstance(json_data, ArtifactRecord):
            data_to_save: dict[str, object] = json_data.to_dict()
        else:
            data_to_save = json_data

        # Write markdown content (simple key-value format for now)
        md_content = MarkdownParserUtility._dict_to_markdown(data_to_save)
        md_path.write_text(md_content, encoding="utf-8")

        # Write JSON content with sorted keys for consistency
        json_content = json.dumps(data_to_save, indent=2, sort_keys=True, default=str)
        json_path.write_text(json_content, encoding="utf-8")

        return (md_path, json_path)

    @staticmethod
    def load_bidirectional(path: Path) -> tuple[dict[str, object], str]:
        """Load data from either markdown or JSON format.

        Args:
            path: Path to either .md or .json file

        Returns:
            Tuple of (data_dict, source_format) where:
                - data_dict: Parsed data as dictionary
                - source_format: String indicating original format ("markdown" or "json")

        Behavior:
            1. Checks if path exists; returns empty dict + "unknown" if not found
            2. Determines source format by file extension
            3. If markdown: parses content and converts to dictionary structure
            4. If JSON: loads JSON and returns as-is

        Example Usage:
            >>> data, source = MarkdownParserUtility.load_bidirectional(
            ...     Path("/tmp/status.md")
            ... )
            >>> if source == "markdown":
            ...     subtask_status = {"status": data.get("status")}

        Note:
            Returns empty dict + "unknown" for missing files to enable graceful
            degradation in pipeline logic.
        """
        # Check if path exists
        if not path.exists():
            return {}, "unknown"

        # Determine source format by extension
        suffix = path.suffix.lower()

        try:
            if suffix == ".json":
                # Load JSON
                json_content = path.read_text(encoding="utf-8")
                data: dict[str, object] = json.loads(json_content)
                return data, "json"

            if suffix == ".md":
                # Parse markdown (simple key-value format)
                md_content = path.read_text(encoding="utf-8")
                data = MarkdownParserUtility._markdown_to_dict(md_content)
                return data, "markdown"
        except FileNotFoundError:
            return {}, "unknown"

        # Unknown format
        return {}, "unknown"

    @staticmethod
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

        Example:
            >>> record = ArtifactRecord(
            ...     artifact_id="test-1",
            ...     artifact_type="utility_class",
            ...     source_subtask="subtask_00"
            ... )
            >>> md = MarkdownParserUtility.artifact_record_to_markdown(record)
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

    @staticmethod
    def _dict_to_markdown(data: dict[str, object]) -> str:
        """Convert dictionary to simple markdown key-value format.

        Args:
            data: Dictionary with string keys and various value types

        Returns:
            Markdown formatted string with key-value pairs

        Format:
            - **Key**: value
            - **Nested Key**: nested_value
        """
        lines: list[str] = []

        for key, value in sorted(data.items()):
            if isinstance(value, dict):
                # Handle nested dictionaries recursively
                lines.append(f"- **{key}**:")
                for sub_key, sub_value in sorted(value.items()):
                    lines.append(f"  - **{sub_key}**: {sub_value}")
            elif isinstance(value, list):
                # Handle lists
                if value:
                    lines.append(f"- **{key}**: {', '.join(str(v) for v in value)}")
                else:
                    lines.append(f"- **{key}**: None")
            else:
                lines.append(f"- **{key}**: {value}")

        return "\n".join(lines)

    @staticmethod
    def _markdown_to_dict(md_content: str) -> dict[str, object]:
        """Convert simple markdown key-value format to dictionary.

        Args:
            md_content: Markdown text with "- **Key**: value" format

        Returns:
            Dictionary parsed from markdown content

        Parsing Rules:
            - Bullet points with bold keys are extracted as key-value pairs
            - Nested bullet points (indented) become nested dictionaries
            - Handles optional fields gracefully
        """
        data: dict[str, object] = {}
        lines = md_content.split("\n")

        for line in lines:
            # Match "- **Key**: value" pattern
            if line.strip().startswith("- **"):
                # Extract key and value using regex-like parsing
                try:
                    colon_pos = line.find("**:")
                    if colon_pos != -1:
                        key_end = line.find("**", colon_pos + 3)
                        if key_end != -1:
                            key = line[4:key_end].strip()
                            value = line[key_end + 2 :].strip()

                            # Check for nested content (indented lines following)
                            # Simple implementation for flat structure
                            data[key] = value
                except (ValueError, IndexError):
                    continue

        return data

    @staticmethod
    def parse_artifact_record_from_markdown(
        md_content: str,
    ) -> list[ArtifactRecord]:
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

        Markdown Parsing Rules:
            - Bullet point format: `- **Key:** value` or `- **Key:** *value*`
            - Extraction pattern uses regex to match bold keys and capture values
            - Examples:
                - Input: "- **subtask:** ST-03" → Output: {"subtask": "ST-03"}
                - Input: "- **status:** *COMPLETED*" → Output: {"status": "COMPLETED"} (strips italics)

        Example Usage:
            >>> md_content = \"\"\"#### ST-01/AC-01 (test_file)

            ... - **Source Subtask**: ST-01
            ... - **File Path**: src/test.py
            ... \"\"\"
            >>> records = MarkdownParserUtility.parse_artifact_record_from_markdown(md_content)
            >>> len(records) == 1
            True
        """
        import re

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

                    # Convert comma-separated dependency string to list for from_dict()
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
