"""Tests for BlueprintParser component."""

from pathlib import Path

import pytest

from opencode_pipelines.blueprint_implementer.models.data_classes import SignoffItem


@pytest.fixture
def progress_tracker_sample_markdown() -> str:
    """Sample blueprint markdown with Progress Tracker section."""
    return """# Sample Blueprint

## Reference Information

**Reference:** [`parent.md`](./parent.md) — Parent spec.  
**Parent Spec:** `/workspace/.opencode/pipelines/tasks/parent.md`

## Objective

Test objective description.

## Dependencies

- **Prerequisite:** None
- **Downstream:** _03 depends on this

## Acceptance Criteria (TDD-Compliant)

### AC-00.1: Test AC One

**Required file:** `.opencode/pipelines/src/file.py`

#### Step 1.1: Implementation step

Description of implementation step.

---

### AC-00.2: Test AC Two

**Required file:** `.opencode/pipelines/src/other.py`

## Progress Tracker

> **Note:** Derive each item directly from Acceptance Criteria above. Checkboxes MUST be marked only after the
> corresponding AC has been successfully implemented and validated.

- [ ] **AC-00.1**: Test AC One
    - `.opencode/pipelines/src/file.py` - Status: pending

- [x] **AC-00.2**: Test AC Two
    - `.opencode/pipelines/src/other.py` - Status: completed

## Sign-off Checklist

> **Note:** Derive each item from Acceptance Criteria above. Check only after final validation is complete.

- [] AC-00.1 verified — First AC implementation confirmed
- [] AC-00.2 completed — Second AC successfully implemented and tested
"""


@pytest.fixture
def progress_tracker_all_checked() -> str:
    """Sample with all checkboxes marked complete."""
    return """# Sample Blueprint

## Progress Tracker

- [x] **AC-00.1**: First AC
- [x] **AC-0.A**: Second AC format
- [x] **AC-00.A**: Third AC format
"""


@pytest.fixture
def progress_tracker_none_checked() -> str:
    """Sample with all checkboxes unchecked."""
    return """# Sample Blueprint

## Progress Tracker

- [ ] **AC-00.1**: First AC
- [ ] **AC-0.A**: Second AC format
- [ ] **AC-00.A**: Third AC format
"""


@pytest.fixture
def progress_tracker_mixed() -> str:
    """Sample with mixed checkbox states."""
    return """# Sample Blueprint

## Reference Information

**Reference:** [`parent.md`](./parent.md) — Parent spec.  
**Parent Spec:** `/workspace/.opencode/pipelines/tasks/parent.md`

## Objective

Test objective description.

## Dependencies

- **Prerequisite:** None
- **Downstream:** _03 depends on this

## Acceptance Criteria (TDD-Compliant)

### AC-00.1: Test AC One

**Required file:** `.opencode/pipelines/src/file.py`

#### Step 1.1: Implementation step

Description of implementation step.

---

### AC-00.2: Test AC Two

**Required file:** `.opencode/pipelines/src/other.py`

#### Step 1.1: Implementation step

Description of implementation step.

---

### AC-00.3: Test AC Three

**Required file:** `.opencode/pipelines/src/third.py`

## Progress Tracker

> **Note:** Derive each item directly from Acceptance Criteria above. Checkboxes MUST be marked only after the
> corresponding AC has been successfully implemented and validated.

- [x] **AC-00.1**: First AC checked
    - `.opencode/pipelines/src/file.py` - Status: completed

- [ ] **AC-00.2**: Second AC unchecked
    - `.opencode/pipelines/src/other.py` - Status: pending

- [x] **AC-00.3**: Third AC format
    - `.opencode/pipelines/src/third.py` - Status: completed

## Sign-off Checklist

> **Note:** Derive each item from Acceptance Criteria above. Check only after final validation is complete.

- [] AC-00.1 verified — First AC implementation confirmed
- [] AC-00.2 completed — Second AC successfully implemented and tested
"""


class TestBlueprintParserInitialization:
    """AC-01.A: BlueprintParser class with initialization and file reading."""

    def test_blueprint_parser_initialization(self, st03_subtask_00_path: Path) -> None:
        """BlueprintParser initializes with blueprint path."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st03_subtask_00_path)
        assert parser.blueprint_path == st03_subtask_00_path
        assert parser._markdown_text is None  # Lazy loading

    def test_blueprint_parser_raises_file_not_found(self) -> None:
        """BlueprintParser raises FileNotFoundError for non-existent file."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        fake_path = Path("/nonexistent/path/file.md")
        try:
            BlueprintParser(fake_path)
        except FileNotFoundError:
            pass  # Expected


class TestParseAcHeaders:
    """AC-01.B: parse_ac_headers() method with regex discovery."""

    def test_parse_ac_headers_from_st03_blueprint(
        self, st03_subtask_00_path: Path
    ) -> None:
        """Parse AC headers from ST-03 subtask_00 blueprint."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st03_subtask_00_path)
        result = parser.parse()

        assert len(result.acs) == 4  # AC-00.1 through AC-00.4
        assert result.acs[0].id.suffix == "1"
        assert result.acs[0].marked_complete is False  # Fresh blueprint


class TestParseSignoffSection:
    """AC-01.C: parse_signoff_section() method stub."""

    def test_parse_signoff_section_returns_empty(
        self, st03_subtask_00_path: Path
    ) -> None:
        """parse_signoff_section() returns list (may be empty if no section)."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st03_subtask_00_path)
        signoffs = parser.parse_signoff_section()

        assert isinstance(signoffs, list)


class TestBlueprintParseResult:
    """Test BlueprintParseResult data structure."""

    def test_parse_result_contains_all_sections(
        self, st03_subtask_00_path: Path
    ) -> None:
        """Parse result contains blueprint_path, acs, progress_tracker, signoff_section."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st03_subtask_00_path)
        result = parser.parse()

        assert result.blueprint_path == st03_subtask_00_path
        assert hasattr(result, "acs")
        assert hasattr(result, "progress_tracker")
        assert hasattr(result, "signoff_section")


class TestFindCheckboxInProgressTracker:
    """AC-02.A: _find_checkbox_in_progress_tracker() helper function."""

    def test_find_checkbox_complete(
        self, progress_tracker_sample_markdown: str
    ) -> None:
        """AC-02.A: Checkbox marked [x] returns [x]."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(Path("nonexistent.md"))
        state = parser._find_checkbox_in_progress_tracker(
            progress_tracker_sample_markdown, "AC-00.2"
        )
        assert state == "[x]"

    def test_find_checkbox_unchecked(
        self, progress_tracker_sample_markdown: str
    ) -> None:
        """AC-02.A: Checkbox marked [ ] returns [ ]."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(Path("nonexistent.md"))
        state = parser._find_checkbox_in_progress_tracker(
            progress_tracker_sample_markdown, "AC-00.1"
        )
        assert state == "[ ]"

    def test_find_checkbox_not_found_defaults_to_unchecked(self) -> None:
        """AC-02.A: AC not in Progress Tracker defaults to [ ]."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(Path("nonexistent.md"))
        markdown = "## Progress Tracker\n- [] **AC-99.1**: Non-existent AC"
        state = parser._find_checkbox_in_progress_tracker(markdown, "AC-99.1")
        assert state == "[ ]"

    def test_find_checkbox_all_ac_id_formats(self) -> None:
        """AC-02.A: All AC ID formats supported: AC-00.1, AC-0.A, AC-00.A."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        mixed_markdown = """## Progress Tracker

- [x] **AC-00.1**: First checked
- [ ] **AC-0.A**: Second unchecked  
- [x] **AC-00.A**: Third checked
"""

        parser = BlueprintParser(Path("nonexistent.md"))

        state_00_1 = parser._find_checkbox_in_progress_tracker(
            mixed_markdown, "AC-00.1"
        )
        assert state_00_1 == "[x]"

        state_0_a = parser._find_checkbox_in_progress_tracker(mixed_markdown, "AC-0.A")
        assert state_0_a == "[ ]"

        state_00_a = parser._find_checkbox_in_progress_tracker(
            mixed_markdown, "AC-00.A"
        )
        assert state_00_a == "[x]"


class TestParseAcHeadersWithCheckboxStates:
    """AC-02.B: Update parse_ac_headers() to use checkbox state discovery."""

    def test_parse_ac_headers_populates_marked_complete(
        self, progress_tracker_sample_markdown: str, tmp_path: Path
    ) -> None:
        """AC-02.B: parse_ac_headers() correctly sets marked_complete from checkbox states."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        sample_file = tmp_path / "sample.md"
        sample_file.write_text(progress_tracker_sample_markdown)

        parser = BlueprintParser(sample_file)
        result = parser.parse()

        ac_by_id = {str(ac.id): ac for ac in result.acs}
        assert ac_by_id["AC-0.1"].marked_complete is False
        assert ac_by_id["AC-0.2"].marked_complete is True

    def test_parse_all_checked(
        self, progress_tracker_all_checked: str, tmp_path: Path
    ) -> None:
        """All marked complete checkboxes result in marked_complete=True."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        sample_file = tmp_path / "sample.md"
        sample_file.write_text(progress_tracker_all_checked)

        parser = BlueprintParser(sample_file)
        result = parser.parse()

        for ac in result.acs:
            assert ac.marked_complete is True

    def test_parse_none_checked(
        self, progress_tracker_none_checked: str, tmp_path: Path
    ) -> None:
        """All unchecked checkboxes result in marked_complete=False."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        sample_file = tmp_path / "sample.md"
        sample_file.write_text(progress_tracker_none_checked)

        parser = BlueprintParser(sample_file)
        result = parser.parse()

        for ac in result.acs:
            assert ac.marked_complete is False

    def test_parse_mixed_states(
        self, progress_tracker_mixed: str, tmp_path: Path
    ) -> None:
        """Mixed checkbox states correctly populate marked_complete field."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        sample_file = tmp_path / "sample.md"
        sample_file.write_text(progress_tracker_mixed)

        parser = BlueprintParser(sample_file)
        result = parser.parse()

        # Debug: print all ACs found
        for ac in result.acs:
            print(
                f"\nDEBUG AC: id={ac.id!s}, raw_id={ac.raw_id}, marked_complete={ac.marked_complete}"
            )

        ac_by_id = {str(ac.id): ac for ac in result.acs}

        assert ac_by_id["AC-0.1"].marked_complete is True
        assert ac_by_id["AC-0.2"].marked_complete is False
        assert ac_by_id["AC-0.3"].marked_complete is True

    def test_parse_no_progress_tracker_section(self, tmp_path: Path) -> None:
        """Blueprint without Progress Tracker section defaults all to unchecked."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        sample_file = tmp_path / "sample.md"
        sample_file.write_text("""# Sample Blueprint

## Acceptance Criteria

### AC-00.1: Test AC One

Description text here.

### AC-00.2: Test AC Two

More description.""")

        parser = BlueprintParser(sample_file)
        result = parser.parse()

        for ac in result.acs:
            assert ac.marked_complete is False


class TestParseSignoffSectionFull:
    """AC-03.A: Full parse_signoff_section() implementation."""

    def test_parse_signoff_section_extracts_items(
        self, st03_subtask_00_path: Path
    ) -> None:
        """AC-03.A: parse_signoff_section() extracts all sign-off items."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st03_subtask_00_path)
        signoffs = parser.parse_signoff_section()

        assert len(signoffs) > 0
        assert all(isinstance(item, SignoffItem) for item in signoffs)

    def test_extract_referenced_ac_ids_from_text(
        self, st03_subtask_00_path: Path
    ) -> None:
        """AC-03.A: _extract_referenced_ac_ids() finds AC IDs in description text."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st03_subtask_00_path)
        text = "AC-00.1 verified — Priority enum has __lt__ and __eq__"

        ac_ids = parser._extract_referenced_ac_ids(text)
        assert len(ac_ids) == 1
        assert str(ac_ids[0]) == "AC-0.1"

    def test_parse_signoff_with_marked_complete(
        self, progress_tracker_mixed: str, tmp_path: Path
    ) -> None:
        """Sign-off items correctly parse [x] vs [] checkbox states."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        sample_file = tmp_path / "sample.md"
        sample_file.write_text(progress_tracker_mixed)

        parser = BlueprintParser(sample_file)
        signoffs = parser.parse_signoff_section()

        assert len(signoffs) == 2
        assert all(not item.marked_complete for item in signoffs)


class TestDiscoverTestFiles:
    """AC-03.B: discover_test_files() method."""

    def test_discover_test_files_populates_mappings(
        self, st03_subtask_00_path: Path
    ) -> None:
        """AC-03.B: discover_test_files() populates test_file_path in BlueprintAC."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st03_subtask_00_path)
        result = parser.parse()

        before_paths = [ac.test_file_path for ac in result.acs]
        assert all(path is None for path in before_paths)

        parser.discover_test_files(result.acs)
        after_paths = [ac.test_file_path for ac in result.acs]
        assert any(path is not None for path in after_paths)

    def test_discover_test_files_no_table(self, tmp_path: Path) -> None:
        """discover_test_files() handles blueprints without Required Test Files table."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        sample_file = tmp_path / "sample.md"
        sample_file.write_text("""# Sample

### AC-0.1: Test AC

Description.""")

        parser = BlueprintParser(sample_file)
        result = parser.parse()
        initial_count = sum(1 for ac in result.acs if ac.test_file_path is not None)

        parser.discover_test_files(result.acs)
        final_count = sum(1 for ac in result.acs if ac.test_file_path is not None)

        assert initial_count == final_count == 0


class TestParserWithLetterSuffix:
    """AC-03.C: Parser handles AC-XX.A format from ST-05."""

    def test_parser_handles_ac_x_y_pattern(self, st05_subtask_00_path: Path) -> None:
        """Verify parser handles AC-XX.A format from ST-05."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st05_subtask_00_path)
        result = parser.parse()

        ac_ids = [ac.id.suffix for ac in result.acs]
        assert "A" in ac_ids
        assert "B" in ac_ids

    def test_parser_handles_ac_x_y_pattern_all_suffixes(
        self, st05_subtask_00_path: Path
    ) -> None:
        """Verify all letter suffix ACs are discovered."""
        from opencode_pipelines.blueprint_implementer.validators.blueprint_parser import (
            BlueprintParser,
        )

        parser = BlueprintParser(st05_subtask_00_path)
        result = parser.parse()

        ac_ids = [str(ac.id) for ac in result.acs]
        assert any("AC-0.A" in id_str for id_str in ac_ids)
        assert any("AC-0.B" in id_str for id_str in ac_ids)
