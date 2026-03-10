"""Blueprint parser for ST-* subtask blueprint markdown files."""

from dataclasses import dataclass, field
from pathlib import Path
import re

from opencode_pipelines.blueprint_implementer.models.data_classes import (
    BlueprintAC,
    CanonicalACID,
    ProgressTracker,
    SignoffItem,
    SignoffSection,
)

__all__ = [
    "BlueprintAC",
    "CanonicalACID",
    "SignoffItem",
    "SignoffSection",
]


@dataclass(frozen=False)
class BlueprintParseResult:
    """Complete parsed blueprint structure."""

    blueprint_path: Path
    """Path to source blueprint file."""

    acs: list[BlueprintAC]
    """All Acceptance Criteria with checkbox states.

    Order matches appearance in blueprint markdown.
    Each AC has marked_complete reflecting `[x]` vs `[ ]`.
    """

    progress_tracker: ProgressTracker
    """Progress Tracker section (same items as acs list)."""

    signoff_section: SignoffSection
    """Sign-off Checklist section with validation items."""

    dependencies: list[str] = field(default_factory=list)
    """Optional: Subtask dependencies from "Dependencies" section."""


class BlueprintParser:
    """Parses ST-* subtask blueprint markdown files."""

    def __init__(self, blueprint_path: Path) -> None:
        """Initialize parser with blueprint file path.

        Args:
            blueprint_path: Absolute path to .md blueprint file

        Raises:
            FileNotFoundError: If blueprint file does not exist
            UnicodeDecodeError: If file cannot be decoded as UTF-8
        """
        self.blueprint_path = blueprint_path
        self._markdown_text: str | None = None

    def parse(self) -> BlueprintParseResult:
        """Parse entire blueprint and return structured result.

        Returns:
            BlueprintParseResult containing all extracted sections

        Algorithm:
            1. Read markdown text from file
            2. Parse AC headers (### AC-XX.X:)
            3. Find checkbox states in Progress Tracker section
            4. Discover test files from "Required Test Files" table
            5. Parse Sign-off Checklist section
            6. Return complete parse result
        """
        if self._markdown_text is None:
            self._markdown_text = self.blueprint_path.read_text(encoding="utf-8")

        assert self._markdown_text is not None, "Markdown text should be loaded"

        acs = self.parse_ac_headers(self._markdown_text)
        signoffs = self.parse_signoff_section()

        return BlueprintParseResult(
            blueprint_path=self.blueprint_path,
            acs=acs,
            progress_tracker=ProgressTracker(items=acs),
            signoff_section=SignoffSection(items=signoffs),
        )

    def parse_ac_headers(self, markdown_text: str) -> list[BlueprintAC]:
        """Extract all AC headers from blueprint.

        Returns:
            List of BlueprintAC instances in header order

        See Section 2 for detailed parsing logic.
        """
        acs: list[BlueprintAC] = []

        # Pattern matches: "### AC-00.1:", "### AC-0.A:", etc.
        header_pattern = re.compile(r"^###\s+(AC-\d+[.\-]\w+):\s*(.+)$", re.MULTILINE)

        for match in header_pattern.finditer(markdown_text):
            ac_id_str = match.group(1)
            description = match.group(2).strip()

            try:
                canonical_id = CanonicalACID.from_string(ac_id_str)
            except ValueError:
                # Skip malformed AC IDs, log warning
                print(f"⚠️  Skipping invalid AC ID: {ac_id_str}")
                continue

            checkbox_state = self._find_checkbox_in_progress_tracker(
                markdown_text, ac_id_str
            )
            acs.append(
                BlueprintAC(
                    id=canonical_id,
                    description=description,
                    marked_complete=(checkbox_state == "[x]"),
                    raw_id=ac_id_str,
                )
            )

        return acs

    def _find_checkbox_in_progress_tracker(
        self, markdown_text: str, raw_id: str
    ) -> str:
        """Find checkbox state for AC in Progress Tracker section.

        Args:
            markdown_text: Full blueprint content
            raw_id: Original AC ID string from blueprint (e.g., "AC-00.1")

        Returns:
            "[x]" if marked complete, "[ ]" if not checked

        Algorithm:
            1. Find "## Progress Tracker" header
            2. Search for line matching "- [ ] **AC-XX.X**:" or "- [x] **AC-XX.X**:"
            3. Return checkbox string found
        """
        pattern = re.compile(
            rf"-\s+\[([ x])\]\s+\*\*{re.escape(raw_id)}\*\*",
            re.MULTILINE,
        )

        match = pattern.search(markdown_text)
        if not match:
            return "[ ]"

        checkbox_char = match.group(1)
        return f"[{checkbox_char}]"

    def _extract_referenced_ac_ids(self, text: str) -> list[CanonicalACID]:
        """Extract AC IDs mentioned in text description.

        Args:
            text: Text to search for AC ID references

        Returns:
            List of CanonicalACID instances found in text
        """
        ac_ids: list[CanonicalACID] = []

        pattern = re.compile(r"AC-(\d+)[.\-]([A-Z0-9]+)")

        for match in pattern.finditer(text):
            try:
                canonical = CanonicalACID.from_string(
                    f"AC-{match.group(1)}.{match.group(2)}"
                )
                ac_ids.append(canonical)
            except ValueError:
                continue

        return ac_ids

    def parse_signoff_section(self) -> list[SignoffItem]:
        """Extract Sign-off Checklist section from blueprint.

        Returns:
            List of SignoffItem instances with description, marked_complete status,
            and referenced_ac_ids populated from AC ID references in descriptions

        Algorithm:
            1. Find "## Sign-off Checklist" header
            2. Extract text until next ## header or end of file
            3. Parse checkbox items using pattern "- [ ]" or "- [x]"
            4. Extract referenced AC IDs from each item description
            5. Return list of SignoffItem instances

        Note: Returns empty list if no Sign-off Checklist section exists.
        """
        signoffs: list[SignoffItem] = []

        pattern = re.compile(r"^-\s+\[\s*([ x])?\s*\]\s+(.+)$", re.MULTILINE)

        if self._markdown_text is None:
            self._markdown_text = self.blueprint_path.read_text(encoding="utf-8")

        assert self._markdown_text is not None, "Markdown text should be loaded"

        signoff_section_start = self._markdown_text.find("## Sign-off Checklist")
        if signoff_section_start == -1:
            return []

        remaining_text = self._markdown_text[
            signoff_section_start + len("## Sign-off Checklist") :
        ].strip()

        for match in pattern.finditer(remaining_text):
            checkbox_char = match.group(1)
            description = match.group(2).strip()

            signoffs.append(
                SignoffItem(
                    description=description,
                    marked_complete=(checkbox_char == "x") if checkbox_char else False,
                    referenced_ac_ids=self._extract_referenced_ac_ids(description),
                )
            )

        return signoffs

    def discover_test_files(self, acs: list[BlueprintAC]) -> None:
        """Discover test file paths and function names for each AC.

        Args:
            acs: List of BlueprintAC instances to populate in-place

        Modifies BlueprintAC instances in-place to populate:
            - test_file_path: Path to test file
            - test_function_names: List of test function names

        Algorithm:
            1. Find "## Required Test Files" table section
            2. Parse markdown table rows (split by newlines, then pipe characters)
            3. Extract Component, Test File Location, AC References columns
            4. Map each row's AC references to BlueprintAC instances
            5. Populate test_file_path in-place
            6. Log warning if test file does not exist

        Note: This method modifies acs list in-place; no return value.
              Skips malformed rows with a warning message.
        """
        if self._markdown_text is None:
            return

        assert self._markdown_text is not None, "Markdown text should be loaded"

        table_start = self._markdown_text.find("## Required Test Files")
        if table_start == -1:
            return

        remaining_text = self._markdown_text[table_start:].strip()
        lines = remaining_text.split("\n")

        for line in lines[1:]:
            if not line.strip().startswith("|"):
                continue

            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) < 3:
                continue

            test_file_path_str = parts[1]
            ac_refs_str = parts[2]

            try:
                test_file_path = Path(test_file_path_str)
                ac_ids = [
                    CanonicalACID.from_string(ac.strip())
                    for ac in ac_refs_str.split(",")
                ]
            except ValueError as e:
                print(f"⚠️  Skipping malformed row: {e}")
                continue

            if not test_file_path.exists():
                print(f"⚠️  Test file not found for {test_file_path}: {test_file_path}")

            for ac in acs:
                if ac.id in ac_ids:
                    ac.test_file_path = test_file_path
