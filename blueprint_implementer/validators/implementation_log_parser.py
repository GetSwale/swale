"""Implementation log parser for {PARENT_STEM}-IMPLEMENTATION-LOG.md entries."""

from pathlib import Path
import re

from opencode_pipelines.blueprint_implementer.models.implementation_log import (
    ImplementationArtifactRecord,
)


class ImplementationLogParser:
    """Parses {PARENT_STEM}-IMPLEMENTATION-LOG.md entries and artifact records.

    This parser extracts timestamped implementation log entries from markdown files
    and converts them into structured ImplementationArtifactRecord instances for
    cross-spec dependency tracking.

    Attributes:
        log_path: Absolute path to IMPLEMENTATION-LOG.md file
        _markdown_text: Cached markdown content (lazy loaded)
    """

    def __init__(self, log_path: Path) -> None:
        """Initialize parser with IMPLEMENTATION-LOG path.

        Args:
            log_path: Absolute path to IMPLEMENTATION-LOG.md file
        """
        self.log_path = log_path
        self._markdown_text: str | None = None

    def parse(self) -> list[ImplementationArtifactRecord]:
        """Parse all artifact records from IMPLEMENTATION-LOG.

        Returns:
            List of ImplementationArtifactRecord instances in timestamp order (oldest first)

        Algorithm:
            1. Read markdown text from file
            2. Find all "## {timestamp} — {subtask_slug}" headers
            3. Extract Files Created/Modified, Classes Added, Methods Added, Tests Added sections
            4. Return list of ImplementationArtifactRecord instances

        Raises:
            FileNotFoundError: If log file does not exist
        """
        self._markdown_text = self.log_path.read_text(encoding="utf-8")

        assert self._markdown_text is not None, "Markdown text should be loaded"

        records: list[ImplementationArtifactRecord] = []

        # Pattern matches: "## 2026-03-07T14:30:00Z — ST-03.subtask_00"
        header_pattern: re.Pattern[str] = re.compile(
            r"^##\s+(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)\s—\s(.+?)$",
            re.MULTILINE,
        )

        for match in header_pattern.finditer(self._markdown_text):
            timestamp: str = match.group(1)
            subtask_slug: str = match.group(2).strip()

            # Extract sections below this header until next "##" header
            section_start: int = match.end()
            next_header_match: re.Match[str] | None = re.search(
                r"^##\s+", self._markdown_text[section_start:], re.MULTILINE
            )

            if next_header_match:
                section_text: str = self._markdown_text[
                    section_start : section_start + next_header_match.start()
                ]
            else:
                section_text = self._markdown_text[section_start:]

            # Parse artifact record from section text
            record: ImplementationArtifactRecord = (
                self._parse_artifact_record_from_section(
                    timestamp=timestamp,
                    subtask_slug=subtask_slug,
                    section_text=section_text,
                )
            )

            records.append(record)

        return records

    def _parse_artifact_record_from_section(
        self, timestamp: str, subtask_slug: str, section_text: str
    ) -> ImplementationArtifactRecord:
        """Parse single artifact record from markdown section.

        Args:
            timestamp: ISO-8601 timestamp from header
            subtask_slug: Subtask identifier from header
            section_text: Markdown text below header until next section

        Returns:
            ImplementationArtifactRecord with extracted fields populated

        Algorithm:
            1. Find "### Files Created/Modified" and extract bullet list
            2. Separate created vs modified by "(created)" or "(modified)" suffix
            3. Find "### Classes/Dataclasses/Enums Added" section
            4. Find "### Methods and Functions Added" section
            5. Find "### Tests Added" section and parse nested list structure
        """
        record: ImplementationArtifactRecord = ImplementationArtifactRecord(
            artifact_id="",
            artifact_type="implementation_log_entry",
            timestamp=timestamp,
            subtask_slug=subtask_slug,
        )

        # Extract Files Created/Modified - look for ### Files Created/Modified header
        files_section_pattern: re.Pattern[str] = re.compile(
            r"###\s*Files\s+Created/Modified\s*\n((?:-.*?\n)+)",
            re.MULTILINE,
        )
        files_match: re.Match[str] | None = files_section_pattern.search(section_text)

        if files_match:
            files_text: str = files_match.group(1)
            for line in files_text.strip().split("\n"):
                # Parse: "- `.path/to/file.py` (created)" or "- `.path/to/file.py` (modified)"
                file_match: re.Match[str] | None = re.match(
                    r"-\s+`(.+?)`\s+\((created|modified)\)", line
                )
                if file_match:
                    file_path: str = file_match.group(1)
                    action: str = file_match.group(2)

                    if action == "created":
                        record.files_created.append(file_path)
                    elif action == "modified":
                        record.files_modified.append(file_path)

        # Extract Classes Added - look for ### Classes/Dataclasses/Enums Added header
        classes_section_pattern: re.Pattern[str] = re.compile(
            r"###\s*Classes/Dataclasses/Enums\s+Added\s*\n((?:-.*?\n)+)",
            re.MULTILINE,
        )
        classes_match: re.Match[str] | None = classes_section_pattern.search(
            section_text
        )

        if classes_match:
            classes_text: str = classes_match.group(1)
            for line in classes_text.strip().split("\n"):
                # Parse: "- `ClassName`" or "- `ClassName` (with methods)"
                class_match: re.Match[str] | None = re.match(r"-\s+`(.+?)`", line)
                if class_match:
                    record.classes_added.append(class_match.group(1))

        # Extract Methods Added - look for ### Methods and Functions Added header
        methods_section_pattern: re.Pattern[str] = re.compile(
            r"###\s*Methods\s+and\s+Functions\s+Added\s*\n((?:-.*?\n)+)",
            re.MULTILINE,
        )
        methods_match: re.Match[str] | None = methods_section_pattern.search(
            section_text
        )

        if methods_match:
            methods_text: str = methods_match.group(1)
            for line in methods_text.strip().split("\n"):
                # Parse: "- `_function_name()`" or "- `ClassName.method_name()`"
                method_match: re.Match[str] | None = re.match(r"-\s+`(.+?)`", line)
                if method_match:
                    record.methods_added.append(method_match.group(1))

        # Extract Tests Added (nested list: file -> test functions)
        record.tests_added = self._extract_tests_added(section_text)

        return record

    def _extract_tests_added(self, text: str) -> list[dict[str, str]]:
        """Extract Tests Added section as list of {file, function} dicts.

        Args:
            text: Full markdown text to search

        Returns:
            List of dictionaries with "file" and "function" keys

        Algorithm:
            1. Find "### Tests Added" header
            2. Parse nested list structure (file -> test functions)
            3. Extract file path and function names from bullet points
        """
        tests: list[dict[str, str]] = []

        # Look for ### Tests Added header
        tests_section_pattern: re.Pattern[str] = re.compile(
            r"###\s*Tests\s+Added\s*\n((?:-.*?\n(?:\s+-.*?\n)*)*)",
            re.MULTILINE,
        )
        tests_match: re.Match[str] | None = tests_section_pattern.search(text)

        if not tests_match:
            return tests

        tests_text: str = tests_match.group(1)

        # Parse nested list structure (file -> test functions)
        file_pattern: re.Pattern[str] = re.compile(r"-\s+`(.+?)`\s+\((created|not)\)")
        func_pattern: re.Pattern[str] = re.compile(r"\s+-\s+`(.+?)`\(\)")

        for file_match in file_pattern.finditer(tests_text):
            test_file_path: str = file_match.group(1)

            # Find all function names under this file (indented with 2 spaces)
            file_start: int = file_match.end()
            file_section_end: int = tests_text.find(
                "\n-", file_start
            )  # Next top-level bullet

            if file_section_end == -1:
                file_section: str = tests_text[file_start:]
            else:
                file_section: str = tests_text[file_start:file_section_end]

            function_names: list[str] = []
            for func_match in func_pattern.finditer(file_section):
                function_names.append(func_match.group(1))

            if function_names:
                tests.append({"file": test_file_path, "function": function_names[0]})

        return tests

    def find_artifact_by_subtask(
        self,
        subtask_slug: str,
        records: list[ImplementationArtifactRecord] | None = None,
    ) -> ImplementationArtifactRecord | None:
        """Find artifact record for specific subtask.

        Args:
            subtask_slug: Subtask identifier to search for (e.g., "ST-03.subtask_00")
            records: Optional pre-parsed records list. If None, parses log file.

        Returns:
            ImplementationArtifactRecord if found, None otherwise
        """
        if records is None:
            records = self.parse()

        for record in records:
            if record.subtask_slug == subtask_slug:
                return record

        return None

    def get_all_created_files(self) -> list[str]:
        """Get all unique file paths created across all artifact records.

        Returns:
            List of unique file paths, sorted alphabetically

        Raises:
            FileNotFoundError: If log file does not exist
        """
        parser: ImplementationLogParser = self.__class__(log_path=self.log_path)
        records: list[ImplementationArtifactRecord] = parser.parse()

        all_files: set[str] = set()
        for record in records:
            all_files.update(record.files_created)

        return sorted(all_files)
