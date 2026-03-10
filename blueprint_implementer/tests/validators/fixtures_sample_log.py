"""Sample IMPLEMENTATION-LOG for testing ImplementationLogParser."""

from pathlib import Path


def create_sample_implementation_log(log_path: Path) -> None:
    """Create a sample IMPLEMENTATION-LOG.md file for testing.

    Args:
        log_path: Path where to write the sample log file
    """
    # This format matches what actual implementation logs look like per spec
    sample_content = """# Sample Implementation Log

## 2026-03-07T14:30:00Z — ST-03.subtask_00

### Files Created/Modified

- `.opencode/pipelines/src/opencode_pipelines/core/models/artifact_record.py` (created)
- `.opencode/pipelines/src/opencode_pipelines/blueprint_implementer/tests/models/test_artifact_record.py` (created)
- `.opencode/pipelines/src/opencode_pipelines/core/utils/markdown_utils.py` (modified)

### Classes/Dataclasses/Enums Added

- `ArtifactRecord`

### Methods and Functions Added

- `to_dict()`
- `from_dict()`
- `with_validation_status()`
- `parse_artifact_record_from_markdown()`

### Tests Added

- `.opencode/pipelines/src/opencode_pipelines/blueprint_implementer/tests/models/test_artifact_record.py` (created)
    - `test_create_artifact_basic()`
    - `test_to_dict_roundtrip()`
    - `test_with_validation_status()`

## 2026-03-07T15:45:00Z — ST-03.subtask_01

### Files Created/Modified

- `.opencode/pipelines/src/opencode_pipelines/blueprint_implementer/validators/blueprint_parser.py` (created)
- `.opencode/pipelines/src/opencode_pipelines/blueprint_implementer/tests/validators/test_blueprint_parser.py` (created)

### Classes/Dataclasses/Enums Added

- `BlueprintParseResult`
- `BlueprintParser`

### Methods and Functions Added

- `parse()`
- `parse_ac_headers()`
- `_find_checkbox_in_progress_tracker()`

### Tests Added

- `.opencode/pipelines/src/opencode_pipelines/blueprint_implementer/tests/validators/test_blueprint_parser.py` (created)
    - `test_parse_returns_result()`
    - `test_parse_ac_headers_finds_all_aces()`
    - `test_find_checkbox_in_progress_tracker_with_checkmark()`
"""

    log_path.write_text(sample_content, encoding="utf-8")
